"""India retail prices, never joined to sales or inventory."""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from .auth import current

router = APIRouter()


@lru_cache(maxsize=1)
def prices():
    return json.loads(
        Path(__file__).with_name("india_prices.json").read_text(encoding="utf8")
    )


@router.get("/markets")
def markets(commodity: str = "Rice", u=Depends(current)):  # noqa: B008
    snapshot = prices()
    items = snapshot["items"]
    if commodity not in items:
        raise HTTPException(422, "Choose an available commodity.")
    series = items[commodity]
    first, last = min(series), max(series)

    def index(key):
        year, month = map(int, key.split("-"))
        return year * 12 + month - 1

    rows = []
    for i in range(index(first), index(last) + 1):
        month = f"{i // 12}-{i % 12 + 1:02d}"
        values = series.get(month, [None] * len(snapshot["zones"]))
        rows.append(
            {
                "month": month,
                **{
                    zone: p / 100 if p is not None else None
                    for zone, p in zip(snapshot["zones"], values, strict=True)
                },
            }
        )
    return {
        "commodity": commodity,
        "options": sorted(items),
        "zones": snapshot["zones"],
        "series": rows,
        "source": snapshot["source"],
        "license": snapshot["license"],
        "credit": snapshot["credit"],
    }
