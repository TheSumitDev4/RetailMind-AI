"""Continuous review with an order-up-to level and fixed supplier lead time."""

from math import ceil, isfinite, sqrt
from statistics import NormalDist


def plan(units, mean, deviation, lead, review, service):
    if (
        service not in (90, 95, 99)
        or min(lead, review) < 1
        or not all(isfinite(n) and n >= 0 for n in (units, mean, deviation))
    ):
        raise ValueError("Invalid inventory assumptions")
    buffer = ceil(NormalDist().inv_cdf(service / 100) * deviation * sqrt(lead))
    # Round out arithmetic noise when a 30-day average scales to whole units.
    point = buffer + ceil(round(mean * lead, 10))
    target = buffer + ceil(round(mean * (lead + review), 10))
    order = target - units if units <= point and mean > 0 else 0
    if units == 0:
        state = "Out of stock"
    elif mean == 0:
        state = "No recent sales"
    elif units <= point:
        state = "Stockout risk"
    elif units * 2 > 3 * target:
        state = "Overstock"
    else:
        state = "Healthy"
    return {
        "risk": state,
        "coverage": round(float(units / mean), 1) if mean else None,
        "point": point,
        "target": target,
        "safety": buffer,
        "reorder": order,
    }
