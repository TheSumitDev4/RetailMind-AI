"""Convert a bounded sample of UCI Online Retail (Chen, 2015, CC BY 4.0) to the upload schema."""

import csv
import sys
import hashlib
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from collections import Counter
from decimal import Decimal
from urllib.request import urlretrieve
from openpyxl import load_workbook

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
root = Path("data")
root.mkdir(exist_ok=True)
path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "retail.zip"
if not path.exists():
    urlretrieve(URL, path)
if (
    hashlib.sha256(path.read_bytes()).hexdigest()
    != "f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
):
    raise SystemExit("Source changed. Verify the new archive before importing.")
with ZipFile(path) as archive:
    workbook = load_workbook(
        BytesIO(archive.read("Online Retail.xlsx")), read_only=True
    )
    names = {}
    rows = []
    counts = Counter()
    for i, line in enumerate(workbook.active.iter_rows(min_row=2, values_only=True), 2):
        invoice, sku, description, qty, day, price, customer, country = line
        if not (
            country == "United Kingdom"
            and description
            and str(invoice).isdigit()
            and 0 < qty <= 200
            and 0 < price <= 100000
        ):
            continue
        sku = str(sku)
        if len(sku) < 5 or not sku[0].isdigit():
            continue
        if sku not in names and len(names) >= 25:
            continue
        if counts[sku] >= 750:
            continue
        names.setdefault(sku, description.strip())
        counts[sku] += 1
        amount = Decimal(str(price)).quantize(Decimal(".01"))
        rows.append(
            [
                f"UCI-{i}",
                invoice,
                day.date().isoformat(),
                "UK Online",
                sku,
                names[sku],
                "Gifts",
                int(customer) if customer else "",
                qty,
                amount,
                (amount * Decimal(".65")).quantize(Decimal(".01")),
                "",
                "GBP",
            ]
        )
with (root / "uci.csv").open("w", newline="", encoding="utf8") as out:
    w = csv.writer(out)
    w.writerow(
        "line_id order_id day store sku product category customer qty unit_price unit_cost on_hand currency".split()
    )
    w.writerows(rows)
print(
    len(rows),
    "UK lines saved in data/uci.csv. Assumed cost is 65% of price. Only import in an empty GBP workspace.",
)
