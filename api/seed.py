"""Deterministic, entirely synthetic retail history. Prices are paise."""

from datetime import date, timedelta
from random import Random
from math import sin
from sqlalchemy import select, insert
from .db import Store, Customer, Product, Batch, Sale, Stock

CATALOG = {
    "Electronics": [
        ("Wireless Headphones", 2499),
        ("Smart Watch Pro", 3499),
        ("Bluetooth Speaker", 1799),
        ("USB-C Hub", 999),
    ],
    "Fashion": [
        ("Classic Sneakers", 1999),
        ("Cotton Kurta", 1299),
        ("Cotton T-Shirt", 599),
        ("Chanderi Saree", 2399),
    ],
    "Home & Kitchen": [
        ("Brass Diya Set", 649),
        ("Mixer Grinder", 2299),
        ("Jaipur Cotton Throw", 1499),
        ("Steel Lunch Box", 799),
    ],
    "Beauty": [
        ("Kumkumadi Serum", 999),
        ("Neem Face Wash", 349),
        ("Mineral SPF", 699),
        ("Kajal Pencil", 299),
    ],
    "Sports": [
        ("Yoga Mat", 899),
        ("Steel Bottle", 499),
        ("Cricket Bat", 1699),
        ("Badminton Set", 699),
    ],
}
STORES = ["Mumbai", "Bengaluru", "New Delhi", "Hyderabad", "Pune"]
END = date(2026, 11, 30)


def seed(db):
    if db.scalar(select(Batch.id).limit(1)):
        return
    rng = Random(731)
    batch = Batch(filename="India demo", report={})
    db.add(batch)
    products = {}
    for cat, items in CATALOG.items():
        for name, price in items:
            sku = f"RM-{1001 + len(products)}"
            db.add(Product(sku=sku, name=name, category=cat))
            products[sku] = (price * 100, int(price * rng.uniform(48, 76)))
    customers = [f"C-{i:05d}" for i in range(3200)]
    db.add_all([Store(name=x) for x in STORES] + [Customer(code=x) for x in customers])
    db.flush()
    sales, stock = [], []
    for i in range(420):
        day = END - timedelta(days=419 - i)
        trend = (
            (0.77 + 0.0008 * i)
            * (1 + 0.09 * sin(i / 9) + 0.06 * sin(i / 2.8))
            * (1.14 if i >= 390 else 1)
        )
        # Simulate increased footfall around Diwali and the Independence Day sale.
        for festival in (date(2025, 10, 20), date(2026, 11, 8), date(2026, 8, 15)):
            distance = abs((day - festival).days)
            trend *= 1 + max(0, 6 - distance) * 0.065
        count = int(
            116
            * trend
            * [0.92, 0.89, 1, 0.97, 1.06, 1.2, 1.1][day.weekday()]
            * rng.uniform(0.91, 1.09)
        )
        for j in range(count):
            location = rng.choices(STORES, [31, 24, 19, 15, 11])[0]
            sku = rng.choices(
                list(products),
                [9, 5, 4, 3, 9, 5, 4, 4, 5, 5, 4, 3, 6, 4, 4, 3, 4, 6, 4, 4],
            )[0]
            price, cost = products[sku]
            c = rng.randrange(3200 if i < 359 else 2870)
            if rng.random() < 0.3:
                c = rng.randrange(520)
            ref = f"D{i:03d}-{j:03d}"
            sales.append(
                dict(
                    order_id=ref,
                    line_id=ref,
                    day=day,
                    store=location,
                    sku=sku,
                    customer=customers[c],
                    qty=rng.choices([1, 2, 3], [80, 16, 4])[0],
                    price=round(price * rng.choice([1, 1, 1, 0.9, 0.85])),
                    cost=cost,
                    batch_id=batch.id,
                )
            )
        for s, location in enumerate(STORES):
            for k, (sku, (_, cost)) in enumerate(products.items()):
                units = int(
                    (3.4 - 0.5 * s) * (16 + 8 * sin(i / 6 + k) + rng.uniform(-2, 2))
                )
                if (k + 3 * s) % 11 == 0:
                    units = rng.randrange(6)
                if (k + 2 * s) % 13 == 2:
                    units += 105
                stock.append(
                    dict(day=day, store=location, sku=sku, units=units, cost=cost)
                )
    for model, rows in [(Sale, sales), (Stock, stock)]:
        for start in range(0, len(rows), 3000):
            db.execute(insert(model), rows[start : start + 3000])
    batch.report = dict(accepted=len(sales), duplicates=0, rejected=0, issues=[])
    db.commit()


def seed_capacity(db):
    from .db import Facility, Packaging

    if not db.scalar(
        select(Batch.id).where(Batch.filename == "India demo")
    ) or db.scalar(select(Facility.store).limit(1)):
        return
    db.add_all(
        [
            Facility(store=s, capacity_l=v)
            for s, v in zip(STORES, [4100, 6300, 3800, 3400, 4200])
        ]
    )
    volumes = [
        2.4,
        0.6,
        2,
        0.4,
        8.8,
        1.5,
        1,
        2.6,
        2,
        12,
        10,
        2.2,
        0.18,
        0.25,
        0.18,
        0.04,
        14,
        1.6,
        6,
        9,
    ]
    db.add_all(
        [Packaging(sku=f"RM-{1001 + i}", volume_l=v) for i, v in enumerate(volumes)]
    )
    db.commit()
