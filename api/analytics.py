from datetime import date, timedelta
from fastapi import HTTPException
from sqlalchemy import select, func, distinct, BigInteger
import pandas as pd
import numpy as np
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
        ss = int(
            np.ceil(
                {90: 1.282, 95: 1.645, 99: 2.326}[service]
                * units.std(ddof=1)
                * np.sqrt(lead)
            )
        )
        point = int(np.ceil(lead * mean)) + ss
        target = int(np.ceil((lead + review) * mean)) + ss
        avg = np.mean([s.units * s.cost for s, _ in samples])
        risk = (
            "Out of stock"
            if not x.units
            else "Stockout risk"
            if x.units <= point
            else "Overstock"
            if x.units > target * 1.5
            else "Healthy"
        )
        result.append(
            dict(
                name=name,
                store=x.store,
                sku=x.sku,
                as_of=x.day,
                units=x.units,
                safety=ss,
                point=point,
                reorder=max(0, target - x.units) if x.units <= point else 0,
                risk=risk,
                turnover=round(float(cost.sum() / avg), 2)
                if avg and len(samples) > 1
                else None,
            )
        )
    return sorted(result, key=lambda r: (-r["reorder"], r["name"]))


def rfm(data, end):
    df = data.groupby("customer").agg(
        recency=("day", lambda x: (end - x.max()).days),
        frequency=("order", "nunique"),
        monetary=("amount", "sum"),
    )
    return df


def customers(db):
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    start, end = bounds(db)
    data = pd.DataFrame(
        db.execute(
            select(Sale.customer, Sale.day, Sale.order_id, Sale.qty * Sale.price).where(
                Sale.customer.is_not(None)
            )
        ).all(),
        columns=["customer", "day", "order", "amount"],
    )
    if data.empty:
        return dict(segments=[], count=0, churn=False)
    data.amount = data.amount / 100
    df = rfm(data, end)
    x = StandardScaler().fit_transform(np.log1p(df))
    n = min(4, len(np.unique(x, axis=0)))
    with threadpool_limits(limits=1):
        km = KMeans(n_clusters=n, n_init=10, random_state=7).fit(x)
    df["group"] = km.labels_
    cutoff = end - timedelta(days=60)
    churn = False
    if (end - start).days >= 180:
        past = rfm(data[data.day <= cutoff], cutoff)
        y = ~past.index.isin(data.loc[data.day > cutoff, "customer"])
        if min(y.sum(), len(y) - y.sum()) >= 30:
            model = LogisticRegression().fit(np.log1p(past), y)
            df["risk"] = model.predict_proba(np.log1p(df[past.columns]))[:, 1]
            churn = True
    segments = []
    daily = df.monetary / ((end - start).days + 1)
    df["value"] = daily * 365 * (1 - df.risk if churn else 1)
    for i, group in df.groupby("group"):
        rec, freq, money = (
            group.recency.mean(),
            group.frequency.mean(),
            group.monetary.mean(),
        )
        if rec > max(30, df.recency.median() * 2):
            name, tip = "At risk", "Send a win-back offer and measure repeat purchases."
        elif money >= df.monetary.quantile(0.75):
            name, tip = (
                "Champions",
                "Offer early access to new arrivals and referral rewards.",
            )
        elif freq >= df.frequency.median():
            name, tip = "Loyal", "Test bundles with complementary products."
        else:
            name, tip = (
                "Occasional",
                "Invite customers back with a second-order incentive.",
            )
        segments.append(
            dict(
                id=int(i) + 1,
                name=name,
                count=len(group),
                recency=round(rec, 1),
                frequency=round(freq, 1),
                monetary=round(money, 2),
                value=round(group.value.mean(), 2),
                churn=round(group.risk.mean() * 100, 1) if churn else None,
                tip=tip,
            )
        )
    return dict(
        count=len(df),
        churn=churn,
        segments=sorted(segments, key=lambda x: -x["monetary"]),
    )
