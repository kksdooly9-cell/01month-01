"""JSONL 내부 원본 저장소: 줄 단위 읽기, 원자적 파일 교체, 단일 실행 잠금.

JSON 타입(정수, 배열 등)과 거래 메타데이터를 보존한다. 단순한 CSV보다
필드 이름 반복으로 용량이 커질 수 있으며 수정·삭제 시 전체 파일을 재기록한다.
CSV 교환은 service.py에서 담당한다.
"""
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
import heapq
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from .models import Budget, LedgerError, Transaction, category_name

DEFAULT_CATEGORIES = ("food", "transport", "rent", "shopping", "health",
                      "leisure", "education", "salary", "allowance", "other")


@contextmanager
def atomic_text(path: Path, *, newline: str | None = None) -> Iterator[Any]:
    """검증과 쓰기가 모두 성공한 경우에만 같은 폴더의 임시 파일로 교체한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        Path(temp_name).unlink(missing_ok=True)


@contextmanager
def exclusive_access(data_dir: Path) -> Iterator[None]:
    """Windows/Linux 모두에서 동시 실행에 의한 덮어쓰기를 막는다."""
    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / ".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise LedgerError("다른 가계부 명령이 실행 중이다. 완료 후 다시 시도한다.") from None
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise LedgerError("다른 가계부 명령이 실행 중이다. 완료 후 다시 시도한다.") from None
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


class JsonlStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def rows(self) -> Iterator[dict[str, Any]]:
        """yield로 한 줄씩 읽고 손상된 행은 원인과 위치를 보고한다."""
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError("JSON 객체가 아님")
                except ValueError as exc:
                    raise LedgerError(f"{self.path.name} {number}행 손상: {exc}. 백업을 확인한다.") from None
                yield row

    def save(self, rows: Iterable[dict[str, Any]]) -> None:
        with atomic_text(self.path) as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")

    def initialize(self, rows: Iterable[dict[str, Any]] = ()) -> None:
        if not self.path.exists():
            self.save(rows)


class TransactionRepository(JsonlStore):
    def iter_transactions(self) -> Iterator[Transaction]:
        previous: tuple[str, str, str] | None = None
        for number, row in enumerate(self.rows(), 1):
            try:
                tx = Transaction.from_dict(row)
                if previous is not None and tx.sort_key > previous:
                    raise LedgerError("최신순 저장 순서가 올바르지 않다.")
            except (ValueError, TypeError, KeyError) as exc:
                raise LedgerError(f"{self.path.name} 레코드 {number}: {exc}. 백업을 확인한다.") from None
            previous = tx.sort_key
            yield tx

    def save_transactions(self, transactions: Iterable[Transaction]) -> None:
        self.save(tx.to_dict() for tx in transactions)

    def insert_many(self, items: Iterable[Transaction]) -> None:
        # 새 데이터만 정렬하고 기존 파일은 스트리밍 병합한다.
        recent = sorted(items, key=lambda tx: tx.sort_key, reverse=True)
        self.save_transactions(heapq.merge(self.iter_transactions(), recent,
                                          key=lambda tx: tx.sort_key, reverse=True))

    def find(self, tx_id: str) -> Transaction:
        for tx in self.iter_transactions():
            if tx.id == tx_id:
                return tx
        raise LedgerError(f"없는 거래 id: {tx_id}. list로 id를 확인한다.")

    def replace(self, tx_id: str, replacement: Transaction | None) -> None:
        self.find(tx_id)
        remaining = (tx for tx in self.iter_transactions() if tx.id != tx_id)
        new = [replacement] if replacement is not None else []
        self.save_transactions(heapq.merge(remaining, new,
                                          key=lambda tx: tx.sort_key, reverse=True))


class CategoryStore(JsonlStore):
    def initialize(self, rows: Iterable[dict[str, Any]] = ()) -> None:
        super().initialize({"name": name} for name in DEFAULT_CATEGORIES)

    def names(self) -> list[str]:
        names = []
        for row in self.rows():
            try:
                name = category_name(row["name"])
            except (ValueError, KeyError, TypeError) as exc:
                raise LedgerError(f"categories.jsonl 손상: {exc}. 백업을 확인한다.") from None
            if name in names:
                raise LedgerError("중복 카테고리가 저장되어 있다. 백업을 확인한다.")
            names.append(name)
        return names

    def save_names(self, names: Iterable[str]) -> None:
        self.save({"name": name} for name in names)


class BudgetStore(JsonlStore):
    def records(self) -> dict[str, Budget]:
        result: dict[str, Budget] = {}
        for row in self.rows():
            try:
                budget = Budget(**row)
                if budget.month in result:
                    raise LedgerError("중복 월 예산")
            except (ValueError, KeyError, TypeError) as exc:
                raise LedgerError(f"budgets.jsonl 손상: {exc}. 백업을 확인한다.") from None
            result[budget.month] = budget
        return result

    def set(self, budget: Budget) -> None:
        records = self.records()
        records[budget.month] = budget
        self.save(asdict(records[month]) for month in sorted(records))
