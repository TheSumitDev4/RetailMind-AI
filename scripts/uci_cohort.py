"""Build a two-year customer sample from Chen's UCI Online Retail II (CC BY 4.0)."""

import csv
import hashlib
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from itertools import batched
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

from openpyxl import load_workbook

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
DIGEST = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
BOUNDARY = date(2010, 12, 1)


def transactions(book):
    names = {}
    customers = {}
    for year, sheet in enumerate(book):
        for row, fields in enumerate(sheet.iter_rows(min_row=2, values_only=True), 2):
            order, item, title, qty, stamp, price, buyer, country = fields
            if not buyer or int(buyer) % 8 or country != "United Kingdom":
                continue
            day = stamp.date()
            if (day >= BOUNDARY) != bool(year):
                continue
            sku = str(item).strip()
            if not (
                str(order).isdigit()
                and sku[:1].isdigit()
                and title
                and 1 <= qty <= 200
                and 0 < price <= 100000
            ):
                continue
            name = names.setdefault(sku, str(title).strip()[:120])
            code = customers.setdefault(buyer, f"B{len(customers) + 1:04d}")
            retail = Decimal(str(price)).quantize(
                Decimal(".01"), rounding=ROUND_HALF_UP
            )
            cost = (retail * Decimal(".65")).quantize(
                Decimal(".01"), rounding=ROUND_HALF_UP
            )
            yield (
                f"II-{year}-{row}",
                order,
                day.isoformat(),
                "UK Online",
                sku,
                name,
                "Gifts",
                code,
                qty,
                retail,
                cost,
                "",
                "GBP",
            )


def main():
    folder = Path("data")
    folder.mkdir(exist_ok=True)
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "online_retail_ii.zip"
    if len(sys.argv) == 1 and not path.exists():
        urlretrieve(URL, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Archive checksum changed. Review the source before import.")
    with ZipFile(path) as source:
        book = load_workbook(
            BytesIO(source.read("online_retail_II.xlsx")), read_only=True
        )
    output = folder / "uci-ii"
    output.mkdir(exist_ok=True)
    total = 0
    for part, rows in enumerate(batched(transactions(book), 18000), 1):
        with (output / f"part-{part:02}.csv").open(
            "w", encoding="utf8", newline=""
        ) as out:
            writer = csv.writer(out)
            writer.writerow(
                [
                    "line_id",
                    "order_id",
                    "day",
                    "store",
                    "sku",
                    "product",
                    "category",
                    "customer",
                    "qty",
                    "unit_price",
                    "unit_cost",
                    "on_hand",
                    "currency",
                ]
            )
            writer.writerows(rows)
        total += len(rows)
    book.close()
    print(
        f"{total} rows saved to {output}. Use an empty GBP database. Costs are assumptions."
    )


if __name__ == "__main__":
    main()
