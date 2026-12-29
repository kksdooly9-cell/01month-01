"""명령행 파서와 사용자 입출력. 표준 옵션은 -name, 호환용 --name도 지원."""
import argparse
from datetime import date
from itertools import islice
from pathlib import Path
from typing import Any, Callable, TypeVar

from .decorators import command_guard
from .formatters import print_transactions
from .models import LedgerError, category_name, parse_tags, positive_int, valid_date, valid_type
from .service import LedgerService
from .storage import exclusive_access


class LedgerParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["add_help"] = False
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)
        self.add_argument("-help", "--help", "-h", action="help", help="사용 방법 표시")


def option(parser: argparse.ArgumentParser, key: str, **kwargs: Any) -> None:
    parser.add_argument("-" + key, "--" + key, **kwargs)


def build_parser() -> argparse.ArgumentParser:
    parser = LedgerParser(prog="python -m budget_app", description="나만의 용돈기입장",
                          epilog="내부 원본: JSONL(정수·태그 배열·거래 ID·생성 시각 보존). "
                                 "외부 교환: CSV(Excel 등 표 데이터 호환). 원본 백업은 backup 사용.")
    option(parser, "data-dir", default="./data", type=Path, help="데이터 폴더 (명령 앞에 지정)")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=LedgerParser)
    sub.add_parser("add", help="거래 대화형 등록")
    listing = sub.add_parser("list", help="거래 최신순 목록")
    option(listing, "limit", default=20, type=int, help="최대 조회 건수")
    search = sub.add_parser("search", help="AND 조건 검색")
    for key in ("from", "to", "category", "type", "q", "tag"):
        option(search, key, dest="start" if key == "from" else "end" if key == "to" else key)
    option(search, "limit", type=int)
    summary = sub.add_parser("summary", help="월별 요약")
    option(summary, "month", required=True)
    option(summary, "top", default=5, type=int)
    update = sub.add_parser("update", help="거래 옵션 수정")
    option(update, "id", required=True)
    for key in ("date", "type", "category", "amount", "memo", "tags"):
        option(update, key)
    delete = sub.add_parser("delete", help="거래 삭제")
    option(delete, "id", required=True)
    imp = sub.add_parser("import", help="CSV 가져오기",
                         description="CSV 6열 교환 형식을 읽어 JSONL 신규 거래로 저장한다. "
                                     "새 ID와 생성 시각을 발급하며 원본 백업 복원은 아니다.")
    option(imp, "from", required=True, dest="source", type=Path)
    exp = sub.add_parser("export", help="CSV 내보내기",
                         description="JSONL 거래를 Excel 등에서 활용할 CSV 6열로 내보낸다. "
                                     "ID와 생성 시각은 제외한다. 원본 보존에는 backup을 사용한다.")
    option(exp, "out", required=True, type=Path)
    option(exp, "month")
    option(exp, "from", dest="start")
    option(exp, "to", dest="end")
    budget = sub.add_parser("budget", help="월 예산 관리")
    bsub = budget.add_subparsers(dest="action", required=True, parser_class=LedgerParser)
    bset = bsub.add_parser("set", help="예산 설정·변경")
    option(bset, "month", required=True)
    option(bset, "amount", required=True)
    blist = bsub.add_parser("list", help="설정 예산 목록")
    option(blist, "month")
    cat = sub.add_parser("category", help="카테고리 관리")
    csub = cat.add_subparsers(dest="action", required=True, parser_class=LedgerParser)
    csub.add_parser("list", help="카테고리 목록")
    for action in ("add", "remove"):
        cp = csub.add_parser(action, help="카테고리 " + ("추가" if action == "add" else "삭제"))
        option(cp, "name", help="이름 (생략 시 대화형 입력)")
    sub.add_parser("backup", help="타임스탬프 ZIP 백업")
    repeat = sub.add_parser("recurring", help="보너스: 반복 거래 규칙")
    rsub = repeat.add_subparsers(dest="action", required=True, parser_class=LedgerParser)
    radd = rsub.add_parser("add", help="반복 거래 규칙 등록")
    for key in ("day", "type", "category", "amount"):
        option(radd, key, required=True)
    option(radd, "memo", default="")
    option(radd, "tags", default="")
    rsub.add_parser("list", help="반복 규칙 목록")
    rremove = rsub.add_parser("remove", help="반복 규칙 삭제")
    option(rremove, "id", required=True)
    rgen = rsub.add_parser("generate", help="지정 월의 반복 거래 생성")
    option(rgen, "month", required=True)
    return parser


T = TypeVar("T")


def ask_validated(prompt: str, validate: Callable[[str], T]) -> T:
    """입력 오류가 있으면 해당 항목만 다시 입력한다."""
    while True:
        value = input(prompt)
        try:
            return validate(value)
        except LedgerError as exc:
            print(f"입력 오류: {exc} 다시 입력한다.")


def interactive_type(value: str) -> str:
    """대화형 선택값을 기존 저장 형식인 income/expense로 변환한다."""
    aliases = {
        "1": "income", "수입": "income", "income(수입)": "income",
        "2": "expense", "지출": "expense", "expense(지출)": "expense",
    }
    value = value.strip().lower()
    return valid_type(aliases.get(value, value))


def ask_add(service: LedgerService) -> None:
    categories = service.categories.names()
    if not categories:
        raise LedgerError("등록된 카테고리가 없다. category add로 먼저 등록한다.")

    def registered_category(value: str) -> str:
        name = category_name(value)
        if name not in categories:
            raise LedgerError(f"미등록 카테고리: {name}. 위 목록에서 선택한다.")
        return name

    print("=== 거래 추가 ===")
    today = date.today().isoformat()
    day = ask_validated(f"날짜 YYYY-MM-DD (Enter: {today}): ",
                        lambda value: valid_date(value.strip() or today))
    tx_type = ask_validated("타입 [1=수입(income), 2=지출(expense)]: ", interactive_type)
    print("등록 카테고리: " + ", ".join(categories))
    category = ask_validated("카테고리: ", registered_category)
    amount = ask_validated("금액(원, 양수 정수): ", positive_int)
    memo = input("메모(선택): ")
    tags = ask_validated("태그(쉼표 구분, 선택): ", parse_tags)
    # 모든 항목의 입력이 완료된 후에만 저장한다.
    # 서비스와 모델의 최종 검증도 유지한다.
    tx = service.add(date=day, type=tx_type, category=category, amount=amount, memo=memo, tags=tags)
    print(f"저장 성공! 거래 id: {tx.id}")


def print_summary(service: LedgerService, month: str, top: int) -> None:
    result = service.summary(month, top)
    print(f"=== {month} 월별 요약 ===")
    if not result["count"]:
        print("데이터 없음")
    print(f"총수입: {result['income']:,}원\n총지출: {result['expense']:,}원\n잔액: {result['balance']:,}원")
    print(f"카테고리별 지출 TOP {top}")
    for name, amount in result["top"]:
        print(f"  {name}: {amount:,}원")
    if not result["top"]:
        print("  지출 없음")
    if result["budget"] is None:
        print("예산: 미설정")
    else:
        print(f"예산: {result['budget']:,}원 | 사용률: {result['usage']:.2f}%")
        print("경고: 예산 초과!" if result["over"] else "예산 이내")


def dispatch(args: argparse.Namespace, service: LedgerService) -> int:
    cmd = args.command
    if cmd == "add":
        ask_add(service)
    elif cmd == "list":
        print_transactions(islice(service.transactions.iter_transactions(), positive_int(args.limit)))
    elif cmd == "search":
        items = service.search(start=args.start, end=args.end, category=args.category,
                               type=args.type, q=args.q, tag=args.tag)
        print_transactions(islice(items, positive_int(args.limit)) if args.limit is not None else items)
    elif cmd == "summary":
        print_summary(service, args.month, args.top)
    elif cmd == "update":
        fields = {key: getattr(args, key) for key in ("date", "type", "category", "amount", "memo", "tags")
                  if getattr(args, key) is not None}
        tx = service.update(args.id, **fields)
        print(f"수정 성공! 거래 id: {tx.id}")
    elif cmd == "delete":
        service.delete(args.id)
        print(f"삭제 성공! 거래 id: {args.id}")
    elif cmd == "import":
        print(f"가져오기 완료: {service.import_csv(args.source)}건")
    elif cmd == "export":
        count = service.export_csv(args.out, month=args.month, start=args.start, end=args.end)
        print(f"내보내기 완료: {count}건 | {args.out.resolve()}")
    elif cmd == "budget":
        if args.action == "set":
            b = service.set_budget(args.month, args.amount)
            print(f"예산 저장 성공: {b.month} | {b.amount:,}원")
        else:
            from .models import valid_month
            records = service.budgets.records()
            if args.month is not None:
                valid_month(args.month)
                records = {m: b for m, b in records.items() if m == args.month}
            for month, b in sorted(records.items()):
                print(f"{month} | {b.amount:,}원")
            if not records:
                print("설정 예산 없음")
    elif cmd == "category":
        if args.action == "list":
            names = service.categories.names()
            print("\n".join(names) if names else "등록 카테고리 없음: category add로 등록한다.")
        else:
            name = args.name if args.name is not None else input("카테고리 이름: ")
            if args.action == "add":
                service.add_category(name)
                print(f"카테고리 추가 성공: {name}")
            else:
                service.remove_category(name)
                print(f"카테고리 삭제 성공: {name}")
    elif cmd == "backup":
        print(f"백업 완료: {service.backup()}")
    elif cmd == "recurring":
        if args.action == "add":
            rule = service.add_rule(day=args.day, type=args.type, category=args.category,
                                    amount=args.amount, memo=args.memo, tags=args.tags)
            print(f"반복 규칙 등록 성공: {rule}")
        elif args.action == "remove":
            service.remove_rule(args.id)
            print(f"반복 규칙 삭제 성공: {args.id}")
        elif args.action == "generate":
            print(f"반복 생성 완료: {service.generate_rules(args.month)}건")
        else:
            rules = list(service.rules.rows())
            for rule in rules:
                print(f"{rule['id']} | 매월 {rule['day']}일 | {rule['type']} | {rule['category']} | {rule['amount']:,}원")
            if not rules:
                print("반복 규칙 없음")
    return 0


@command_guard
def run_command(args: argparse.Namespace) -> int:
    with exclusive_access(args.data_dir):
        service = LedgerService(args.data_dir)
        service.initialize()
        return dispatch(args, service)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run_command(args)
