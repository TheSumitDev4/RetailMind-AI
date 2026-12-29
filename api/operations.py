"""Observation calendars and warehouse reports."""

from datetime import timedelta
from functools import lru_cache
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
import pandas as pd
from .auth import admin, current, audit
from .db import Facility, Packaging, Sale, Stock, Product, Store, database
from .analytics import bounds
from . import groups, alerts

router = APIRouter()


@lru_cache(maxsize=4)
def signals(first, end, rows):
    frame = pd.DataFrame(
        rows, columns=["product_id", "store_id", "date", "quantity_sold", "revenue"]
    )
    if frame.empty:
        return dict(alerts=[], products=None, stores=None)
    # Only expand observed product/store combinations. Do not add days before launch.
    pairs = frame.groupby(["product_id", "store_id"]).date.min()
    if len(pairs) > 3000:
        raise HTTPException(
            422, "More than 3,000 active product-store pairs. Filter by store."
        )
    days = [first + timedelta(days=i) for i in range((end - first).days + 1)]
    index = pd.MultiIndex.from_tuples(
        [
            (sku, store, d)
            for (sku, store), start in pairs.items()
            for d in days
            if d >= start
        ],
        names=["product_id", "store_id", "date"],
    )
    df = frame.set_index(index.names).reindex(index, fill_value=0).reset_index()
    df["revenue"] = df.revenue / 100
    cutoff = end - timedelta(days=13)
    recent = df.loc[df.date >= end - timedelta(days=27)]
    return dict(
        alerts=alerts.detect(df, cutoff),
        products=groups.segment(recent, "product_id"),
        stores=groups.segment(recent, "store_id"),
    )


def facilities(db, end, store=None):
    q = (
        select(
            Stock.store,
            Facility.capacity_l,
            func.sum(Stock.units),
            func.count(Stock.sku),
            func.count(Packaging.sku),
            func.sum(Stock.units * Packaging.volume_l),
        )
        .select_from(Stock)
        .join(Facility, Stock.store == Facility.store)
        .outerjoin(Packaging, Stock.sku == Packaging.sku)
        .where(Stock.day == end)
        .group_by(Stock.store, Facility.capacity_l)
    )
    if store:
        q = q.where(Stock.store == store)
    return groups.capacity(
        [
            dict(
                store=s,
                capacity_m3=limit / 1000,
                total_quantity=units,
                distinct_products=count,
                occupied_volume_m3=volume / 1000,
            )
            for s, limit, units, count, known, volume in db.execute(q)
            if known == count
        ]
    )


@router.get("/operations")
def operations(store: str | None = None, db=Depends(database), u=Depends(current)):
    start, end = bounds(db)
    if not end:
        return dict(alerts=[], products=None, stores=None, facilities=[], end=None)
    first = max(start, end - timedelta(days=119))
    q = (
        select(
            Sale.sku,
            Sale.store,
            Sale.day,
            func.sum(Sale.qty),
            func.sum(Sale.qty * Sale.price),
        )
        .where(Sale.day >= first)
        .group_by(Sale.sku, Sale.store, Sale.day)
        .order_by(Sale.sku, Sale.store, Sale.day)
    )
    if store:
        q = q.where(Sale.store == store)
    result = signals(first, end, tuple(tuple(r) for r in db.execute(q)))
    return dict(**result, facilities=facilities(db, end, store), end=end)


class Dimension(BaseModel):
    kind: Literal["capacity", "volume"]
    code: str = Field(min_length=1, max_length=120)
    litres: float = Field(gt=0, le=100000000, allow_inf_nan=False)


@router.put("/operations/size")
def measure(d: Dimension, db=Depends(database), u=Depends(admin)):
    if d.kind == "capacity":
        if not d.litres.is_integer() or not db.get(Store, d.code):
            raise HTTPException(422, "Choose a store and enter whole litres.")
        db.merge(Facility(store=d.code, capacity_l=int(d.litres)))
    else:
        if not db.get(Product, d.code):
            raise HTTPException(422, "Select a valid SKU.")
        db.merge(Packaging(sku=d.code, volume_l=d.litres))
    audit(db, u.name, f"Updated {d.kind} for {d.code} to {d.litres} L")
    return {"ok": True}
