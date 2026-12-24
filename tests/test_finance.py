from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from finance import load, main, operation, parse_amount, parse_month, rubles, summarize


class FinanceTests(unittest.TestCase):
    def test_exact_kopecks(self):
        self.assertEqual(parse_amount("19,99"), 1999)
        self.assertEqual(parse_amount("1.2"), 120)
        self.assertEqual(parse_amount("0,01"), 1)

    def test_invalid_amounts(self):
        for value in ("0", "-1", "5.009", "1e2", "NaN"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_amount(value)

    def test_calendar_and_category(self):
        self.assertEqual(parse_month("2026-02"), "2026-02")
        with self.assertRaises(ValueError):
            operation("2026-02-29", "income", "5", "Оплата")
        with self.assertRaises(ValueError):
            operation("2026-02-28", "income", "5", " ")

    def test_month_filter_and_grouping(self):
        data = [operation("2026-02-01", "income", "10", "Оплата"),
                operation("2026-02-10", "expense", "2,05", "Сумма"),
                operation("2026-02-28", "expense", "1,95", "Сумма"),
                operation("2026-03-01", "expense", "99", "Сумма")]
        self.assertEqual(summarize(data, "2026-02"), (1000, 400, 600, {"Сумма": 400}))
        self.assertEqual(summarize(data, "2026-01"), (0, 0, 0, {}))

    def test_negative_balance_display(self):
        self.assertEqual(rubles(-1), "-0,01 руб.")

    def test_cli_writes_and_invalid_does_not_change_file(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "data" / "test.json"
            args = ["--db", str(path), "add", "--date", "2026-02-28",
                    "--type", "expense", "--amount"]
            with redirect_stdout(StringIO()):
                self.assertEqual(main(args + ["2,50", "--category", "Тест"]), 0)
            original = path.read_bytes()
            with redirect_stderr(StringIO()):
                self.assertEqual(main(args + ["2,501", "--category", "Тест"]), 2)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(load(path)[0]["kopecks"], 250)

    def test_corrupt_storage_is_not_overwritten(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "broken.json"
            path.write_text("[", encoding="utf-8")
            with redirect_stderr(StringIO()):
                self.assertEqual(main(["--db", str(path), "add", "--date",
                                       "2026-02-28", "--type", "income", "--amount",
                                       "2", "--category", "Тест"]), 2)
            self.assertEqual(path.read_text(encoding="utf-8"), "[")


if __name__ == "__main__":
    unittest.main()
