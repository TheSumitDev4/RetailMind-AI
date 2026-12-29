"""RetailSync AI business_metrics/reorder.py and kpi.py, MIT. Adapted to local stock."""

import numpy as np
from .utils import safe_num


def _compute_safety_stock(
    avg_demand: float,
    demand_std: float,
    lead_time_days: int,
    z_score: float,
) -> float:
    """Compute safety stock using the standard statistical formula.

    safety_stock = z * std_demand * sqrt(lead_time)

    If demand_std is zero, safety_stock is zero.
    """
    if demand_std <= 0 or lead_time_days <= 0:
        return 0.0
    return safe_num(z_score * demand_std * np.sqrt(lead_time_days), default=0.0)


def _compute_lead_time_demand(avg_demand: float, lead_time_days: int) -> float:
    """Compute expected demand during lead time."""
    if avg_demand <= 0 or lead_time_days <= 0:
        return 0.0
    return safe_num(avg_demand * lead_time_days, default=0.0)


def plan(units, mean, std, lead, review, service):
    z = {90: 1.282, 95: 1.645, 99: 2.326}[service]
    ss = int(np.ceil(_compute_safety_stock(mean, std, lead, z)))
    point = int(np.ceil(_compute_lead_time_demand(mean, lead))) + ss
    target = int(np.ceil(_compute_lead_time_demand(mean, lead + review))) + ss
    coverage = round(float(units / mean), 1) if mean > 0 else None
    if not units:
        risk = "Out of stock"
    elif not mean:
        risk = "No recent sales"
    elif units <= point:
        risk = "Stockout risk"
    elif units > target * 1.5:
        risk = "Overstock"
    else:
        risk = "Healthy"
    return dict(
        safety=ss,
        point=point,
        target=target,
        coverage=coverage,
        risk=risk,
        reorder=max(0, target - units) if units <= point else 0,
    )


def excess(df):
    df = df.rename(columns={"units": "quantity_on_hand", "target": "max_stock_level"})
    threshold = 1.0
    df["excess_units"] = (
        df["quantity_on_hand"] - df["max_stock_level"] * threshold
    ).clip(lower=0)
    df["overstock_value"] = df["excess_units"] * df["cost_price"]

    return (df["overstock_value"] / 100).round(2).tolist()
