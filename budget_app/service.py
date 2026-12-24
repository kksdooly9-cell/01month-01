"""업무 규칙: 거래 CRUD, 조건 검색, 요약, CSV, 백업, 반복 거래."""
import calendar
import csv
from collections import defaultdict
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import tempfile
from uuid import uuid4, uuid5, NAMESPACE_URL
import os
import zipfile
from typing import Any

from .models import (Budget, LedgerError, Transaction, category_name,
                     valid_date, valid_month, valid_type, positive_int)
from .storage import (BudgetStore, CategoryStore, JsonlStore,
                      TransactionRepository, atomic_text)

# CSV는 외부 교환용 6열 스키마이며 원본 복원 형식이 아니다.
# JSONL의 id/created_at은 제외하고, tags 배열을 쉼표 구분 문자열로 변환한다.
CSV_FIELDS = ["date", "type", "category", "amount", "memo", "tags"]
CSV_REQUIRED = set(CSV_FIELDS[:4])


class LedgerService:
    def __init__(self, directory: Path) -> None:
        self.directory = directory.resolve()
        self.transactions = TransactionRepository(self.directory / "transactions.jsonl")
        self.categories = CategoryStore(self.directory / "categories.jsonl")
        self.budgets = BudgetStore(self.directory / "budgets.jsonl")
        # 선택 보너스: 반복 규칙은 등록할 때만 별도의 파일을 생성한다.
        self.rules = JsonlStore(self.directory / "recurring.jsonl")

    def initialize(self) -> None:
        self.transactions.initialize()
        self.categories.initialize()
        self.budgets.initialize()

    def require_category(self, name: str) -> str:
        name = category_name(name)
        if name not in self.categories.names():
            raise LedgerError(f"미등록 카테고리: {name}. category list 또는 category add를 사용한다.")
        return name

    def add(self, **fields: Any) -> Transaction:
        tx = Transaction.create(**fields)
        self.require_category(tx.category)
        self.transactions.insert_many([tx])
        return tx

    def update(self, tx_id: str, **fields: Any) -> Transaction:
        if not fields:
            raise LedgerError("수정할 옵션이 없다. update -help를 확인한다.")
        old = self.transactions.find(tx_id)
        values = old.to_dict()
        values.update(fields)
        new = Transaction.create(**values)
        self.require_category(new.category)
        self.transactions.replace(tx_id, new)
        return new

    def delete(self, tx_id: str) -> None:
        self.transactions.replace(tx_id, None)

    def search(self, *, start: str | None = None, end: str | None = None,
               category: str | None = None, type: str | None = None,
               q: str | None = None, tag: str | None = None,
               month: str | None = None) -> Iterator[Transaction]:
        if start is not None:
            valid_date(start)
        if end is not None:
            valid_date(end)
        if start and end and start > end:
            raise LedgerError("시작일이 종료일보다 늦다.")
        if month is not None:
            valid_month(month)
        if category is not None:
            category = self.require_category(category)
        if type is not None:
            valid_type(type)
        for tx in self.transactions.iter_transactions():
            if start and tx.date < start:
                # 파일이 날짜 내림차순이므로 이후 거래도 범위 밖이다.
                break
            if end and tx.date > end:
                continue
            if month and not tx.date.startswith(month + "-"):
                continue
            if category is not None and tx.category != category:
                continue
            if type is not None and tx.type != type:
                continue
            if q is not None and q.casefold() not in tx.memo.casefold():
                continue
            if tag is not None and tag.casefold() not in [t.casefold() for t in tx.tags]:
                continue
            yield tx

    def summary(self, month: str, top: int) -> dict[str, Any]:
        valid_month(month)
        top = positive_int(top)
        income = expense = count = 0
        breakdown: dict[str, int] = defaultdict(int)
        for tx in self.search(month=month):
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                breakdown[tx.category] += tx.amount
        budget = self.budgets.records().get(month)
        return {"month": month, "count": count, "income": income, "expense": expense,
                "balance": income - expense,
                "top": sorted(breakdown.items(), key=lambda pair: (-pair[1], pair[0]))[:top],
                "budget": budget.amount if budget else None,
                "usage": Decimal(expense) * 100 / budget.amount if budget else None,
                "over": budget is not None and expense > budget.amount}

    def set_budget(self, month: str, amount: Any) -> Budget:
        budget = Budget(valid_month(month), positive_int(amount))
        self.budgets.set(budget)
        return budget

    def add_category(self, name: str) -> None:
        name = category_name(name)
        categories = self.categories.names()
        if name in categories:
            raise LedgerError(f"이미 등록된 카테고리: {name}")
        self.categories.save_names([*categories, name])

    def remove_category(self, name: str) -> None:
        name = self.require_category(name)
        if any(tx.category == name for tx in self.transactions.iter_transactions()):
            raise LedgerError("사용 중인 카테고리: 거래를 다른 카테고리로 수정하거나 삭제한 후 다시 시도한다.")
        if any(rule.get("category") == name for rule in self.rules.rows()):
            raise LedgerError("반복 규칙이 사용하는 카테고리: recurring remove를 먼저 실행한다.")
        self.categories.save_names(n for n in self.categories.names() if n != name)

    def import_csv(self, source: Path) -> int:
        """CSV 문자열을 검증해 JSONL의 정수·배열로 변환하고 새 거래 ID를 발급한다."""
        # 모든 행을 먼저 검증한다. 한 행이라도 틀리면 기존 거래는 전혀 변경하지 않는다.
        registered = set(self.categories.names())
        pending: list[Transaction] = []
        with source.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            header = reader.fieldnames or []
            if len(header) != len(set(header)) or not CSV_REQUIRED.issubset(header):
                raise LedgerError("CSV 헤더가 잘못되었다. date,type,category,amount 필수 (UTF-8).")
            if any(name not in CSV_FIELDS for name in header):
                raise LedgerError("지원하지 않는 CSV 열이 있다. README의 CSV 스키마를 확인한다.")
            for row in reader:
                try:
                    if None in row or any(row.get(key) is None for key in CSV_REQUIRED):
                        raise LedgerError("필수 열이 누락되었거나 열 수가 맞지 않는다.")
                    tx = Transaction.create(date=row["date"], type=row["type"],
                                            category=row["category"], amount=row["amount"],
                                            memo=row.get("memo") or "", tags=row.get("tags") or "")
                    if tx.category not in registered:
                        raise LedgerError(f"미등록 카테고리: {tx.category}")
                except (ValueError, TypeError, KeyError) as exc:
                    raise LedgerError(f"CSV {reader.line_num}행: {exc}. 전체 가져오기를 취소한다.") from None
                pending.append(tx)
        if pending:
            self.transactions.insert_many(pending)
        return len(pending)

    def export_csv(self, target: Path, *, month: str | None,
                   start: str | None, end: str | None) -> int:
        """외부 표 형식으로 내보낸다. 원본 ID·생성 시각을 보존하려면 backup을 사용한다."""
        if month is None and (start is None or end is None):
            raise LedgerError("export는 -month 또는 -from과 -to를 모두 지정한다.")
        if month is not None and (start is not None or end is not None):
            raise LedgerError("-month와 날짜 범위 중 하나만 지정한다.")
        if target.suffix.lower() != ".csv":
            raise LedgerError("내보낼 파일은 .csv 확장자를 사용한다.")
        protected = {p.path.resolve() for p in
                     (self.transactions, self.categories, self.budgets, self.rules)}
        if target.resolve() in protected or target.resolve() == (self.directory / ".lock").resolve():
            raise LedgerError("저장 파일에는 내보낼 수 없다.")
        if target.exists():
            raise LedgerError("출력 파일이 이미 있다. 다른 파일명을 지정한다.")
        count = 0
        with atomic_text(target, newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for tx in self.search(month=month, start=start, end=end):
                writer.writerow({"date": tx.date, "type": tx.type, "category": tx.category,
                                 "amount": tx.amount, "memo": tx.memo, "tags": ",".join(tx.tags)})
                count += 1
        return count

    def backup(self) -> Path:
        dest = self.directory / "backups"
        dest.mkdir(exist_ok=True)
        filename = f"ledger-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
        target = dest / filename
        fd, tmp = tempfile.mkstemp(prefix=".backup-", suffix=".zip", dir=dest)
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for store in (self.transactions, self.categories, self.budgets, self.rules):
                    if store.path.exists():
                        archive.write(store.path, store.path.name)
            with zipfile.ZipFile(tmp) as archive:
                if archive.testzip() is not None:
                    raise LedgerError("백업 검증에 실패했다.")
            os.replace(tmp, target)
        finally:
            Path(tmp).unlink(missing_ok=True)
        return target

    def add_rule(self, *, day: int, type: str, category: str,
                 amount: int, memo: str, tags: str) -> str:
        day = positive_int(day)
        if day > 31:
            raise LedgerError("반복일은 1~31일로 입력한다.")
        tx = Transaction.create(date="2000-01-01", type=type, category=category,
                                amount=amount, memo=memo, tags=tags)
        self.require_category(tx.category)
        rule = {"id": uuid4().hex, "day": day, "type": tx.type, "category": tx.category,
                "amount": tx.amount, "memo": tx.memo, "tags": tx.tags}
        self.rules.save([*self.rules.rows(), rule])
        return rule["id"]

    def remove_rule(self, rule_id: str) -> None:
        rules = list(self.rules.rows())
        if not any(rule["id"] == rule_id for rule in rules):
            raise LedgerError(f"없는 반복 규칙 id: {rule_id}")
        self.rules.save(rule for rule in rules if rule["id"] != rule_id)

    def generate_rules(self, month: str) -> int:
        valid_month(month)
        year, mon = map(int, month.split("-"))
        last_day = calendar.monthrange(year, mon)[1]
        planned = []
        for rule in self.rules.rows():
            day = positive_int(rule["day"])
            if day > 31:
                raise LedgerError("잘못된 반복일: 반복 규칙 파일을 확인한다.")
            tx_id = uuid5(NAMESPACE_URL, f"budget_app:{rule['id']}:{month}").hex
            tx = Transaction.create(id=tx_id, date=f"{month}-{min(day, last_day):02d}",
                                    type=rule["type"], category=rule["category"],
                                    amount=rule["amount"], memo=rule["memo"], tags=rule["tags"])
            self.require_category(tx.category)
            planned.append(tx)
        planned_ids = {tx.id for tx in planned}
        if len(planned_ids) != len(planned):
            raise LedgerError("반복 규칙 id가 중복되었다.")
        exists = {tx.id for tx in self.transactions.iter_transactions() if tx.id in planned_ids}
        pending = [tx for tx in planned if tx.id not in exists]
        if pending:
            self.transactions.insert_many(pending)
        return len(pending)
