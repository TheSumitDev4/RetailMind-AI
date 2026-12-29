"""Reduce the WFP India price file to an offline monthly retail index."""

import csv
import hashlib
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve

SOURCE = "https://data.humdata.org/dataset/wfp-food-prices-for-india"
DOWNLOAD = "https://data.humdata.org/dataset/dc663585-4b6f-46ae-a6d6-b2f3e4ea32b5/resource/3b1ff071-6b01-4998-aa62-2f3efb5d4888/download/wfp_food_prices_ind.csv"
ZONES = ("East Zone", "North Zone", "North-East Zone", "South Zone", "West Zone")


def extract(rows):
    result = {}
    for row in rows:
        if row["market"] not in ZONES or (
            row["currency"],
            row["unit"],
            row["pricetype"],
            row["priceflag"],
        ) != ("INR", "KG", "Retail", "actual"):
            continue
        month = date.fromisoformat(row["date"]).strftime("%Y-%m")
        name = row["commodity"].strip()
        price = Decimal(row["price"]) * 100
        if not name or not price.is_finite() or price <= 0 or price != int(price):
            raise ValueError(
                "Expected an identified item and a positive price in whole paise."
            )
        values = result.setdefault(name, {}).setdefault(month, [None] * len(ZONES))
        idx = ZONES.index(row["market"])
        if values[idx] is not None:
            raise ValueError(
                f"Duplicate monthly price for {name}, {month}, {row['market']}"
            )
        values[idx] = int(price)
    if not result:
        raise ValueError("No usable retail prices")
    return result


def main():
    with TemporaryDirectory() as temp:
        path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(temp) / "prices.csv"
        if len(sys.argv) == 1:
            urlretrieve(DOWNLOAD, path)
        with path.open(encoding="utf-8-sig", newline="") as source:
            items = extract(csv.DictReader(source))
        report = {
            "source": SOURCE,
            "license": "https://creativecommons.org/licenses/by/3.0/igo/",
            "credit": "World Food Programme, India food prices via HDX. Monthly regional subset converted to paise per kg.",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "zones": ZONES,
            "items": items,
        }
        target = Path(__file__).resolve().parents[1] / "api" / "india_prices.json"
        target.write_text(
            json.dumps(report, sort_keys=True, indent=1) + "\n", encoding="utf-8"
        )
        print(f"Wrote {len(items)} commodities to {target}")


if __name__ == "__main__":
    main()
