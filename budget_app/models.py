"""데이터 모델과 입력 검증: CLI/CSV/저장 파일에 동일한 규칙 적용."""
from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
import re
from typing import Any
from uuid import uuid4


class LedgerError(ValueError):
    """사용자가 원인을 확인하고 수정할 수 있는 오류."""


def valid_date(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise LedgerError("날짜는 YYYY-MM-DD 형식으로 입력한다.")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise LedgerError("달력에 존재하는 날짜를 입력한다.") from None
    return value


def valid_month(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise LedgerError("월은 YYYY-MM 형식으로 입력한다.")
    valid_date(value + "-01")
    return value


def positive_int(value: Any) -> int:
    if type(value) is int:
        amount = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
        try:
            amount = int(value.strip())
        except ValueError:
            raise LedgerError("금액이 너무 크다.") from None
    else:
        raise LedgerError("금액/개수는 양수 정수로 입력한다.")
    if amount <= 0:
        raise LedgerError("금액/개수는 0보다 커야 한다.")
    return amount


def valid_type(value: str) -> str:
    if value not in ("income", "expense"):
        raise LedgerError("거래 타입은 income(수입) 또는 expense(지출)이어야 한다.")
    return value


def category_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LedgerError("카테고리 이름은 비워둘 수 없다.")
    name = value.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise LedgerError("카테고리 이름에 제어 문자를 사용할 수 없다.")
    return name


def parse_tags(value: str | list[str]) -> list[str]:
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, list) and all(isinstance(item, str) for item in value):
        items = value
    else:
        raise LedgerError("태그는 쉼표로 구분한 문자열이어야 한다.")
    return list(dict.fromkeys(item.strip() for item in items if item.strip()))


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class Transaction:
    id: str
    type: str
    date: str
    amount: int
    category: str
    memo: str
    tags: list[str]
    created_at: str

    @classmethod
    def create(cls, *, date: str, type: str, category: str,
               amount: Any, memo: str = "", tags: str | list[str] = "",
               id: str | None = None, created_at: str | None = None) -> "Transaction":
        if not isinstance(memo, str):
            raise LedgerError("메모는 문자열이어야 한다.")
        if id is not None and (not isinstance(id, str) or not id.strip()):
            raise LedgerError("거래 id가 올바르지 않다.")
        if created_at is not None:
            if not isinstance(created_at, str):
                raise LedgerError("생성 시각이 올바르지 않다.")
            try:
                parsed = datetime.fromisoformat(created_at)
            except ValueError:
                raise LedgerError("생성 시각이 올바르지 않다.") from None
            if parsed.tzinfo is None:
                raise LedgerError("생성 시각에 시간대 정보가 필요하다.")
            created_at = parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")
        return cls(id or uuid4().hex, valid_type(type), valid_date(date),
                   positive_int(amount), category_name(category), memo,
                   parse_tags(tags), created_at or now_utc())

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> "Transaction":
        required = {"id", "created_at", "memo", "tags", "date", "type", "category", "amount"}
        if set(row) != required:
            raise LedgerError("거래 레코드 필드가 누락되었거나 불필요한 필드가 있다.")
        if not isinstance(row["id"], str) or not row["id"].strip():
            raise LedgerError("거래 id가 올바르지 않다.")
        if not isinstance(row["created_at"], str) or not isinstance(row["tags"], list) or type(row["amount"]) is not int:
            raise LedgerError("저장된 거래의 데이터 타입이 올바르지 않다.")
        return cls.create(**row)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def sort_key(self) -> tuple[str, str, str]:
        return (self.date, self.created_at, self.id)


@dataclass(frozen=True)
class Budget:
    month: str
    amount: int

    def __post_init__(self) -> None:
        valid_month(self.month)
        if type(self.amount) is not int:
            raise LedgerError("예산 저장값은 정수여야 한다.")
        positive_int(self.amount)
