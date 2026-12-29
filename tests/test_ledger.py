"""실제 파일과 별도 프로세스를 이용한 기능/실패/재실행 검증."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from budget_app.models import LedgerError, Transaction
from budget_app.service import LedgerService
from budget_app.storage import atomic_text

ROOT = Path(__file__).resolve().parents[1]


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.data = self.base / "data"

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, stdin=None, ok=True):
        result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir", str(self.data), *args],
                                input=stdin, encoding="utf-8", capture_output=True,
                                cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, timeout=15)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def add(self, day="2026-12-04", kind="expense", cat="food", amount="12000", memo="점심", tags="외식,식사"):
        text = self.cli("add", stdin="\n".join([day, kind, cat, amount, memo, tags]) + "\n")
        return text.split("거래 id: ")[1].split()[0]

    def seed(self):
        return self.cli("import", "-from", str(ROOT / "examples/sample.csv"))

    def test_01_initialization_and_alternate_data_dir(self):
        self.assertIn("food", self.cli("category", "list"))
        for name in ("transactions", "categories", "budgets"):
            self.assertTrue((self.data / f"{name}.jsonl").is_file())
        self.assertFalse((self.data / "recurring.jsonl").exists())
        self.assertIn("데이터 없음", self.cli("list"))

    def test_02_add_then_persist_across_processes(self):
        tx_id = self.add()
        self.assertIn(tx_id, self.cli("list"))
        row = json.loads((self.data / "transactions.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(row["amount"], 12000)
        self.assertEqual(row["tags"], ["외식", "식사"])

    def test_03_list_latest_order_and_limit(self):
        a = self.add(day="2026-12-01")
        b = self.add(day="2026-12-06")
        c = self.add(day="2026-12-03")
        text = self.cli("list", "-limit", "2")
        self.assertLess(text.index(b), text.index(c))
        self.assertNotIn(a, text)
        self.assertIn("조회 건수: 2건", text)

    def test_04_search_all_filters_and_empty(self):
        a = self.add(day="2026-12-04", memo="학교 점심")
        b = self.add(day="2026-12-05", memo="학교 저녁", tags="식사")
        c = self.add(day="2026-12-09", memo="학교 점심")
        self.add(kind="income", cat="salary")
        text = self.cli("search", "-from", "2026-12-01", "-to", "2026-12-06",
                        "-category", "food", "-type", "expense", "-q", "점심", "-tag", "외식")
        self.assertIn(a, text)
        self.assertNotIn(b, text)
        self.assertNotIn(c, text)
        self.assertIn("데이터 없음", self.cli("search", "-q", "없음"))

    def test_05_monthly_summary_and_budget_over(self):
        self.seed()
        self.cli("budget", "set", "-month", "2026-12", "-amount", "50000")
        text = self.cli("summary", "-month", "2026-12", "-top", "2")
        for expected in ("300,000원", "67,000원", "233,000원", "shopping: 32,000원",
                         "food: 20,000원", "134.00%", "예산 초과"):
            self.assertIn(expected, text)
        self.assertNotIn("transport:", text)
        self.assertIn("데이터 없음", self.cli("summary", "-month", "2026-11"))
        self.cli("budget", "set", "-month", "2026-12", "-amount", "67000")
        self.assertIn("예산 이내", self.cli("summary", "-month", "2026-12"))
        self.assertIn("67,000원", self.cli("budget", "list", "-month", "2026-12"))

    def test_06_category_management_used_and_duplicate(self):
        self.cli("category", "add", "-name", "문화")
        self.assertIn("문화", self.cli("category", "list"))
        self.cli("category", "add", "-name", "문화", ok=False)
        tx_id = self.add(cat="문화")
        self.assertIn("사용 중인 카테고리", self.cli("category", "remove", "-name", "문화", ok=False))
        self.cli("delete", "-id", tx_id)
        self.cli("category", "remove", "-name", "문화")
        self.assertNotIn("문화", self.cli("category", "list"))

    def test_07_update_moved_order_and_optional_clear(self):
        a = self.add(day="2026-12-01")
        b = self.add(day="2026-12-05")
        self.cli("update", "-id", a, "-date", "2026-12-10", "-amount", "5000", "-memo", "", "-tags", "")
        text = self.cli("list")
        self.assertLess(text.index(a), text.index(b))
        tx = LedgerService(self.data).transactions.find(a)
        self.assertEqual((tx.amount, tx.memo, tx.tags), (5000, "", []))

    def test_08_delete_and_missing_ids(self):
        a = self.add()
        self.cli("delete", "-id", a)
        self.assertNotIn(a, self.cli("list"))
        self.assertIn("없는 거래", self.cli("delete", "-id", a, ok=False))
        self.assertIn("없는 거래", self.cli("update", "-id", a, "-amount", "1", ok=False))

    def test_09_csv_roundtrip_month_and_date_range(self):
        self.seed()
        target = self.base / "export.csv"
        self.assertIn("5건", self.cli("export", "-out", str(target), "-month", "2026-12"))
        with target.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["date"], "2026-12-07")
        self.assertIn("식사,외식", [r["tags"] for r in rows])
        self.assertIn("5건", self.cli("import", "-from", str(target)))
        target2 = self.base / "range.csv"
        self.assertIn("4건", self.cli("export", "-out", str(target2), "-from", "2026-12-03", "-to", "2026-12-04"))

    def test_10_invalid_add_inputs_preserve_data(self):
        self.add()
        original = (self.data / "transactions.jsonl").read_bytes()
        # 잘못된 항목에서 입력이 끝나면(EOF) 저장하지 않는다.
        for inputs in [
            ["2026-02-30"],
            ["2026-2-03"],
            ["2026-12-01", "wrong"],
            ["2026-12-01", "expense", "unknown"],
            ["2026-12-01", "expense", "food", "-1"],
            ["2026-12-01", "expense", "food", "0"],
            ["2026-12-01", "expense", "food", "1.5"],
        ]:
            with self.subTest(inputs=inputs):
                text = self.cli("add", stdin="\n".join(inputs) + "\n", ok=False)
                self.assertIn("입력 오류:", text)
                self.assertIn("종료 코드 2", text)
                self.assertEqual((self.data / "transactions.jsonl").read_bytes(), original)

    def test_11_import_bad_row_rolls_back_all(self):
        self.add()
        path = self.data / "transactions.jsonl"
        original = path.read_bytes()
        bad = self.base / "bad.csv"
        bad.write_text("date,type,category,amount\n2026-12-01,expense,food,50\n2026-12-02,expense,food,-10\n", encoding="utf-8")
        self.assertIn("CSV 3행", self.cli("import", "-from", str(bad), ok=False))
        self.assertEqual(path.read_bytes(), original)

    def test_12_invalid_options_no_export_file(self):
        target = self.base / "missing.csv"
        self.cli("export", "-out", str(target), ok=False)
        self.cli("export", "-out", str(target), "-from", "2026-12-02", ok=False)
        self.cli("export", "-out", str(target), "-month", "2026-13", ok=False)
        self.cli("search", "-from", "2026-12-03", "-to", "2026-12-01", ok=False)
        self.cli("list", "-limit", "0", ok=False)
        self.cli("budget", "set", "-month", "2026-12", "-amount", "0", ok=False)
        self.assertFalse(target.exists())

    def test_13_atomic_write_failure_keeps_original(self):
        path = self.base / "test.jsonl"
        path.write_text("original", encoding="utf-8")
        with self.assertRaises(OSError):
            with patch("budget_app.storage.os.replace", side_effect=OSError("simulated")):
                with atomic_text(path) as stream:
                    stream.write("changed")
        self.assertEqual(path.read_text(encoding="utf-8"), "original")
        self.assertEqual(list(self.base.iterdir()), [path])

    def test_14_corrupt_storage_is_not_overwritten(self):
        self.add()
        path = self.data / "transactions.jsonl"
        with path.open("a", encoding="utf-8") as stream:
            stream.write("broken\n")
        original = path.read_bytes()
        self.cli("add", stdin="2026-12-01\nexpense\nfood\n1\n\n\n", ok=False)
        self.assertEqual(path.read_bytes(), original)

    def test_15_backup_zip_exact_content(self):
        self.seed()
        self.cli("budget", "set", "-month", "2026-12", "-amount", "100000")
        self.cli("backup")
        target, = list((self.data / "backups").glob("ledger-*.zip"))
        with zipfile.ZipFile(target) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"transactions.jsonl", "categories.jsonl", "budgets.jsonl"})
            for name in archive.namelist():
                self.assertEqual(archive.read(name), (self.data / name).read_bytes())

    def test_16_recurring_short_month_and_idempotence(self):
        self.cli("recurring", "add", "-day", "31", "-type", "expense", "-category", "rent", "-amount", "50000")
        self.assertIn("1건", self.cli("recurring", "generate", "-month", "2027-02"))
        self.assertIn("0건", self.cli("recurring", "generate", "-month", "2027-02"))
        self.assertIn("2027-02-28", self.cli("list"))
        self.cli("category", "remove", "-name", "rent", ok=False)

    def test_17_help_all_commands_and_double_dash_alias(self):
        self.cli("-help")
        for args in [("add",), ("list",), ("search",), ("summary",), ("update",), ("delete",),
                     ("import",), ("export",), ("budget",), ("budget", "set"), ("budget", "list"),
                     ("category",), ("category", "add"), ("category", "list"), ("category", "remove"),
                     ("backup",), ("recurring",), ("recurring", "add"), ("recurring", "list"),
                     ("recurring", "remove"), ("recurring", "generate")]:
            self.assertIn("usage:", self.cli(*args, "-help"))
        self.cli("budget", "set", "--month", "2026-12", "--amount", "1000")

    def test_18_streaming_reads_only_needed_rows(self):
        service = LedgerService(self.data)
        service.initialize()
        repo = service.transactions
        tx = Transaction.create(date="2026-12-01", type="expense", category="food", amount=1)
        # 후속 행의 오류가 한 건만 출력하는 list에 영향을 주지 않음: 전체 로드하지 않는 증거.
        with repo.path.open("w", encoding="utf-8") as stream:
            stream.write(json.dumps(tx.to_dict()) + "\ninvalid\n")
        self.assertIn(tx.id, self.cli("list", "-limit", "1"))
        self.cli("list", "-limit", "2", ok=False)

    def test_19_empty_category_policy_and_registration(self):
        self.cli("category", "list")
        (self.data / "categories.jsonl").write_text("", encoding="utf-8")
        self.assertIn("먼저 등록", self.cli("add", stdin="", ok=False))
        self.cli("category", "add", "-name", "식비")
        self.assertIn("식비", self.cli("category", "list"))
        self.add(cat="식비")

    def test_20_export_prevents_overwrite(self):
        self.seed()
        target = self.base / "out.csv"
        target.write_text("keep", encoding="utf-8")
        self.cli("export", "-out", str(target), "-month", "2026-12", ok=False)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_21_update_validation_is_atomic(self):
        tx_id = self.add()
        path = self.data / "transactions.jsonl"
        original = path.read_bytes()
        self.cli("update", "-id", tx_id, "-amount", "-1", ok=False)
        self.cli("update", "-id", tx_id, "-category", "missing", ok=False)
        self.assertEqual(path.read_bytes(), original)


    def test_22_jsonl_csv_format_tradeoffs(self):
        memo = '점심, "간식"'
        original_id = self.add(memo=memo, tags="식사,외식")
        path = self.data / "transactions.jsonl"
        original_bytes = path.read_bytes()
        internal = json.loads(original_bytes.decode("utf-8"))
        self.assertIs(type(internal["amount"]), int)
        self.assertEqual(internal["tags"], ["식사", "외식"])
        self.assertEqual(internal["id"], original_id)
        self.assertTrue(internal["created_at"])

        target = self.base / "format.csv"
        self.cli("export", "-out", str(target), "-month", "2026-12")
        with target.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, ["date", "type", "category", "amount", "memo", "tags"])
            exported, = list(reader)
        self.assertEqual(exported["amount"], "12000")
        self.assertEqual(exported["tags"], "식사,외식")
        self.assertEqual(exported["memo"], memo)
        self.assertNotIn("id", exported)
        self.assertNotIn("created_at", exported)
        self.assertEqual(path.read_bytes(), original_bytes)

        self.assertIn("1건", self.cli("import", "-from", str(target)))
        entries = list(LedgerService(self.data).transactions.iter_transactions())
        self.assertEqual(len(entries), 2)
        original = next(tx for tx in entries if tx.id == original_id)
        imported = next(tx for tx in entries if tx.id != original_id)
        self.assertEqual(original.to_dict(), internal)
        self.assertEqual(imported.amount, 12000)
        self.assertEqual(imported.memo, memo)
        self.assertEqual(imported.tags, ["식사", "외식"])
        self.assertTrue(imported.created_at)
        self.assertIn("JSONL", self.cli("-help"))
        self.assertIn("신규 거래", self.cli("import", "-help"))
        self.assertIn("backup", self.cli("export", "-help"))

    def test_23_add_retries_only_invalid_field(self):
        text = self.cli("add", stdin="\n".join([
            "2026-02-30", "2026-2-03", "2026-12-29",
            "wrong", "3", "2", "", "unknown", "food",
            "0", "-1", "1.5", "12000", "점심", "점심,외식,점심",
        ]) + "\n")
        self.assertEqual(text.count("입력 오류:"), 9)
        self.assertEqual(text.count("날짜 YYYY-MM-DD"), 3)
        self.assertEqual(text.count("타입 ["), 3)
        self.assertEqual(text.count("카테고리: ") - text.count("등록 카테고리: "), 3)
        self.assertEqual(text.count("금액(원, 양수 정수): "), 4)
        self.assertEqual(text.count("메모(선택): "), 1)
        self.assertEqual(text.count("태그(쉼표 구분, 선택): "), 1)
        tx, = LedgerService(self.data).transactions.iter_transactions()
        self.assertEqual((tx.date, tx.type, tx.category, tx.amount, tx.memo, tx.tags),
                         ("2026-12-29", "expense", "food", 12000, "점심", ["점심", "외식"]))

    def test_24_add_type_shortcuts_and_legacy_inputs(self):
        for value, expected in [
            ("1", "income"), ("2", "expense"),
            ("income", "income"), ("expense", "expense"),
            ("income(수입)", "income"), ("expense(지출)", "expense"),
            ("수입", "income"), ("지출", "expense"),
            (" EXPENSE ", "expense"),
        ]:
            with self.subTest(value=value):
                tx_id = self.add(kind=value, memo="", tags="")
                tx = LedgerService(self.data).transactions.find(tx_id)
                self.assertEqual((tx.type, tx.memo, tx.tags), (expected, "", []))

    def test_25_add_cancel_during_retry_and_optional_fields(self):
        self.add()
        path = self.data / "transactions.jsonl"
        original = path.read_bytes()
        for stdin in [
            "2026-12-29\nwrong\n",
            "2026-12-29\n2\nfood\n12000\n",
            "2026-12-29\n2\nfood\n12000\n점심\n",
        ]:
            with self.subTest(stdin=stdin):
                text = self.cli("add", stdin=stdin, ok=False)
                self.assertIn("종료 코드 2", text)
                self.assertEqual(path.read_bytes(), original)
        # Ctrl+C도 기존 명령 데코레이터가 처리하고 저장하지 않는다.
        from budget_app.cli import main
        with patch("builtins.input", side_effect=["2026-12-29", "wrong", KeyboardInterrupt]):
            self.assertEqual(main(["-data-dir", str(self.data), "add"]), 130)
        self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
