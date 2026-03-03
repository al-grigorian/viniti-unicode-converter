# scripts/normalize_uni_code.py
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_CSV = ROOT / "data" / "raw" / "ABC_CONVERT_UNICODE_VIEW1.csv"
DST_CSV = ROOT / "data" / "raw" / "ABC_CONVERT_UNICODE_VIEW1_normalized.csv"


def normalize_uni_code(value: str) -> str:
    v = value.strip()
    if not v:
        return v

    # если уже HTML-entity или что-то похожее — не трогаем
    if v.startswith("&") or v.startswith("#") or v.startswith("&#"):
        return v

    # если только цифры — оборачиваем в десятичную entity
    if v.isdigit():
        return f"&#{int(v)};"

    # на всякий случай — оставляем как есть
    return v


def main() -> None:
    text = SRC_CSV.read_text(encoding="utf-8")
    # определяем разделитель так же, как в mapping
    dialect = csv.Sniffer().sniff(text[:8192], delimiters=";,")
    reader = csv.DictReader(text.splitlines(), delimiter=dialect.delimiter)

    fieldnames = reader.fieldnames
    if fieldnames is None or "uni_code" not in fieldnames:
        raise SystemExit("CSV must have 'uni_code' column")

    rows = []
    for row in reader:
        row = dict(row)
        row["uni_code"] = normalize_uni_code(row.get("uni_code", ""))
        rows.append(row)

    with DST_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=dialect.delimiter)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Written normalized CSV to: {DST_CSV}")


if __name__ == "__main__":
    main()