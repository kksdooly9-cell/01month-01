"""표준 라이브러리만으로 한글/영문 폭을 계산하는 스트리밍 콘솔 표."""
from collections.abc import Iterable
import unicodedata
from .models import Transaction


def clean(value: object) -> str:
    return "".join((" " if c in "\n\r\t" else "?" if unicodedata.category(c).startswith("C") else c)
                   for c in str(value))


def width(value: str) -> int:
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in value)


def cell(value: object, size: int, right: bool = False) -> str:
    text = clean(value)
    if width(text) > size:
        clipped = ""
        for char in text:
            if width(clipped + char) > size - 1:
                break
            clipped += char
        text = clipped + "…"
    padding = " " * max(0, size - width(text))
    return padding + text if right else text + padding


def print_transactions(transactions: Iterable[Transaction]) -> None:
    columns = (("날짜", 10), ("타입", 7), ("카테고리", 14), ("금액(원)", 15))
    print(" | ".join(cell(name, size) for name, size in columns) + " | 거래 ID / 메모 / 태그")
    print("-" * 108)
    count = 0
    for tx in transactions:
        values = (tx.date, tx.type, tx.category, f"{tx.amount:,}")
        # 금액은 큰 수라도 생략하지 않는다. ID도 복사할 수 있도록 항상 전부 출력한다.
        fields = [cell(value, size) for value, (_, size) in zip(values[:3], columns[:3])]
        fields.append(values[3].rjust(15))
        print(" | ".join(fields) + f" | {clean(tx.id)} / {clean(tx.memo)} / {clean(', '.join(tx.tags))}")
        count += 1
    if count == 0:
        print("데이터 없음")
    print(f"조회 건수: {count}건")
