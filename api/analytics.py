from datetime import date, timedelta
from fastapi import HTTPException
from sqlalchemy import select, func, distinct, BigInteger
import pandas as pd
import numpy as np
from .stock import plan
from .db import Product, Store, Sale, Stock, Batch


def bounds(db):
    return db.execute(select(func.min(Sale.day), func.max(Sale.day))).one()


def catalog(db):
    a, b = bounds(db)
    return dict(
        first=a,
        last=b,
        stores=list(db.scalars(select(Store.name).order_by(Store.name))),
        products=list(db.scalars(select(Product).order_by(Product.name))),
        synthetic=bool(
            db.scalar(select(Batch.id).where(Batch.filename == "India demo"))
        ),
    )


def scoped(q, store=None, sku=None, model=Sale):
    if store:
        q = q.where(model.store == store)
    if sku:
        q = q.where(model.sku == sku)
    return q


def overview(db, start: date, end: date, store=None):
    days = (end - start).days + 1
    if not 1 <= days <= 730 or start.year < 1900:
        raise HTTPException(422, "Select between 1 and 730 days.")
    prior = start - timedelta(days=days)
    revenue = func.sum(Sale.price * Sale.qty)
    profit = func.sum((Sale.price - Sale.cost) * Sale.qty)
    orders = func.count(distinct(Sale.order_id))
    sales = scoped(
        select(Sale.day, revenue, profit, orders).where(Sale.day.between(prior, end)),
        store,
    )
    daily = {
        d: (r / 100, p / 100, n) for d, r, p, n in db.execute(sales.group_by(Sale.day))
    }
    stock = scoped(
        select(Stock.day, func.sum(Stock.units.cast(BigInteger) * Stock.cost)).where(
            Stock.day.between(prior, end)
        ),
        store,
        model=Stock,
    )
    inventory = {d: n / 100 for d, n in db.execute(stock.group_by(Stock.day))}

    def series(first):
        rows = []
        for i in range(days):
            d = first + timedelta(days=i)
            r, p, n = daily.get(d, (0, 0, 0))
            rows.append(
                dict(day=d, revenue=r, profit=p, orders=n, inventory=inventory.get(d))
            )
        return rows

    def totals(data):
        total = {
            key: round(sum(day[key] for day in data), 2)
            for key in ("revenue", "profit")
        }
        total["orders"] = db.scalar(
            scoped(
                select(orders).where(Sale.day.between(data[0]["day"], data[-1]["day"])),
                store,
            )
        )
        total["inventory"] = data[-1]["inventory"]
        return total

    current, previous = series(start), series(prior)

    def group(*columns):
        q = scoped(
            select(
                *columns,
                revenue.label("revenue"),
                profit.label("profit"),
                func.sum(Sale.qty).label("units"),
                orders.label("orders"),
            )
            .join(Product, Sale.sku == Product.sku)
            .where(Sale.day.between(start, end)),
            store,
        )
        return [
            dict(row, revenue=row.revenue / 100, profit=row.profit / 100)
            for row in db.execute(
                q.group_by(*columns).order_by(revenue.desc())
            ).mappings()
        ]

    return dict(
        series=current,
        previous=previous,
        total=totals(current),
        prior=totals(previous),
        products=group(Product.name, Product.category, Product.sku),
        stores=group(Sale.store.label("name")),
        categories=group(Product.category.label("name")),
    )


def inventory(db, lead=7, review=14, service=95, store=None):
    end = bounds(db)[1]
    if not end:
        return []
    first = end - timedelta(days=29)
    q = scoped(
        select(
            Sale.store,
            Sale.sku,
            Sale.day,
            func.sum(Sale.qty),
            func.sum(Sale.cost * Sale.qty),
        )
        .where(Sale.day.between(first, end))
        .group_by(Sale.store, Sale.sku, Sale.day),
        store,
    )
    history = {}
    for s, k, d, n, cost in db.execute(q):
        units, amounts = history.setdefault((s, k), (np.zeros(30), np.zeros(30)))
        units[(d - first).days] = n
        amounts[(d - first).days] = cost
    q = scoped(
        select(Stock, Product.name)
        .join(Product)
        .where(Stock.day.between(first, end))
        .order_by(Stock.day),
        store,
        model=Stock,
    )
    rows = {}
    for x, name in db.execute(q):
        if (x.store, x.sku) not in rows:
            rows[x.store, x.sku] = []
        rows[x.store, x.sku].append((x, name))
    result = []
    for key, samples in rows.items():
        x, name = samples[-1]
        units, cost = history.get(key, (np.zeros(30), np.zeros(30)))
        mean = units.mean()
        decision = plan(x.units, mean, units.std(ddof=1), lead, review, service)
        avg = np.mean([s.units * s.cost for s, _ in samples])
        result.append(
            dict(
                name=name,
                store=x.store,
                sku=x.sku,
                as_of=x.day,
                units=x.units,
                **decision,
                excess=max(x.units - decision["target"], 0) * x.cost / 100,
                turnover=round(float(cost.sum() / avg), 2)
                if avg and len(samples) > 1
                else None,
            )
        )
    return sorted(result, key=lambda r: (-r["reorder"], r["name"]))


def customers(db):
    from .retention import report

    _, end = bounds(db)
    data = pd.DataFrame(
        db.execute(
            select(Sale.customer, Sale.day, Sale.order_id, Sale.qty * Sale.price).where(
                Sale.customer.is_not(None)
            )
        ).all(),
        columns=["customer", "day", "order", "amount"],
    )
    return report(data, end)
