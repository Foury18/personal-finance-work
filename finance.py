"""Личный учет доходов и расходов. Все суммы хранятся в копейках."""

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
import tempfile


def parse_amount(value):
    """Преобразовать положительную сумму в копейки без float."""
    if not re.fullmatch(r"[0-9]{1,9}(?:[.,][0-9]{1,2})?", value):
        raise ValueError("Введите сумму с не более чем двумя знаками после запятой.")
    whole, _, fraction = value.replace(",", ".").partition(".")
    kopecks = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if kopecks <= 0:
        raise ValueError("Сумма должна быть больше нуля.")
    return kopecks


def parse_date(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Дата: ГГГГ-ММ-ДД.")
    return date.fromisoformat(value).isoformat()


def parse_month(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("Месяц: ГГГГ-ММ.")
    parse_date(value + "-01")
    return value


def operation(day, kind, amount, category):
    if kind not in {"income", "expense"}:
        raise ValueError("Неизвестный тип операции.")
    category = " ".join(category.split())
    if not 1 <= len(category) <= 64:
        raise ValueError("Категория должна содержать от 1 до 64 символов.")
    return dict(date=parse_date(day), type=kind, kopecks=parse_amount(amount),
                category=category)


def load(path):
    if not path.exists():
        return []
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Некорректный формат журнала.")
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"date", "type", "kopecks", "category"}:
            raise ValueError("Некорректная запись в журнале.")
        if (row["type"] not in ("income", "expense")
                or type(row["kopecks"]) is not int or row["kopecks"] <= 0
                or not isinstance(row["date"], str)
                or not isinstance(row["category"], str)
                or not 1 <= len(row["category"].strip()) <= 64):
            raise ValueError("Некорректная запись в журнале.")
        parse_date(row["date"])
    return entries


def save(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=path.parent, delete=False) as handle:
            tmp = Path(handle.name)
            json.dump(entries, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def summarize(entries, month):
    parse_month(month)
    income = expense = 0
    categories = {}
    for row in entries:
        if row["date"][:7] != month:
            continue
        amount = row["kopecks"]
        if row["type"] == "income":
            income += amount
        else:
            expense += amount
            category = row["category"]
            categories[category] = categories.get(category, 0) + amount
    return income, expense, income - expense, categories


def rubles(kopecks):
    rub, rem = divmod(abs(kopecks), 100)
    sign = "-" if kopecks < 0 else ""
    return f"{sign}{rub:,}".replace(",", " ") + f",{rem:02d} руб."


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", type=Path, default=Path("data/operations.json"))
    cmds = cli.add_subparsers(dest="cmd", required=True)
    add = cmds.add_parser("add", help="добавить операцию")
    add.add_argument("--date", required=True)
    add.add_argument("--type", choices=("income", "expense"), required=True)
    add.add_argument("--amount", required=True)
    add.add_argument("--category", required=True)
    ls = cmds.add_parser("list", help="показать операции")
    ls.add_argument("--month")
    summary = cmds.add_parser("summary", help="сводка за месяц")
    summary.add_argument("--month", required=True)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        entries = load(args.db)
        if args.cmd == "add":
            row = operation(args.date, args.type, args.amount, args.category)
            save(args.db, entries + [row])
            print("Операция сохранена.")
        elif args.cmd == "list":
            if args.month:
                parse_month(args.month)
            for x in sorted(entries, key=lambda row: row["date"]):
                if not args.month or x["date"][:7] == args.month:
                    label = "Доход" if x["type"] == "income" else "Расход"
                    print(f"{x['date']} | {label} | {x['category']} | {rubles(x['kopecks'])}")
        else:
            income, expense, balance, categories = summarize(entries, args.month)
            print(f"Месяц: {args.month}")
            print(f"Доходы: {rubles(income)}")
            print(f"Расходы: {rubles(expense)}")
            print(f"Сальдо: {rubles(balance)}")
            for key, amount in sorted(categories.items(), key=lambda x: (-x[1], x[0])):
                print(f"{key}: {rubles(amount)}")
    except (OSError, ValueError, TypeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
