"""Cluster profiles and assign repeatable IDs by increasing business volume."""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def cluster(values, *, fixed=None, order_by=0):
    points = np.asarray(values, dtype=float)
    if not len(points):
        return np.array([], dtype=int), None
    if points.ndim != 2 or not np.isfinite(points).all():
        raise ValueError("Expected a finite feature matrix")
    x = StandardScaler().fit_transform(points)
    distinct = len(np.unique(x, axis=0))
    sizes = (
        [min(fixed, distinct)] if fixed else range(2, min(5, distinct, len(x) - 1) + 1)
    )
    selected = np.zeros(len(x), dtype=int)
    quality = None
    with threadpool_limits(limits=1):
        for k in sizes:
            if k < 2:
                continue
            ids = KMeans(n_clusters=k, n_init=10, random_state=7).fit_predict(x)
            if fixed:
                selected = ids
                break
            if len(np.unique(ids)) < 2:
                continue
            # Keep pairwise distances bounded while retaining every cluster.
            if len(x) > 1000:
                keep = np.unique(
                    np.r_[
                        np.random.default_rng(7).choice(len(x), 1000, replace=False),
                        np.unique(ids, return_index=True)[1],
                    ]
                )
            else:
                keep = slice(None)
            value = float(silhouette_score(x[keep], ids[keep]))
            if quality is None or value > quality:
                quality, selected = value, ids
    rank = sorted(
        np.unique(selected), key=lambda i: points[selected == i, order_by].mean()
    )
    mapping = {label: n for n, label in enumerate(rank, 1)}
    return np.array([mapping[i] for i in selected]), None if quality is None else round(
        quality, 4
    )


def segment(daily, key):
    if daily.empty:
        return None
    totals = daily.groupby([key, "date"])[["quantity_sold", "revenue"]].sum()
    daily_units = totals.quantity_sold.groupby(level=0)
    summary = daily_units.mean().to_frame("avg_demand")
    summary["total_revenue"] = totals.revenue.groupby(level=0).sum()
    summary["demand_cv"] = (
        daily_units.std(ddof=0).div(summary.avg_demand.replace(0, np.nan)).fillna(0)
    )
    summary["zero_demand_pct"] = (
        100 * totals.quantity_sold.eq(0).groupby(level=0).mean()
    )
    ids, score = cluster(summary, order_by=1)
    summary["cluster"] = ids
    names = {}
    for i, group in summary.groupby("cluster"):
        level = group.avg_demand.mean()
        if not level:
            name = "No sales"
        elif group.zero_demand_pct.mean() >= 30:
            name = "Intermittent"
        elif group.demand_cv.mean() >= 0.75:
            name = "Variable demand"
        elif level > summary.avg_demand.median():
            name = "High volume"
        else:
            name = "Regular demand"
        names[i] = name
    summary["label"] = summary.cluster.map(names)
    rows = summary.round(
        {"avg_demand": 3, "total_revenue": 2, "demand_cv": 3, "zero_demand_pct": 2}
    ).sort_values("total_revenue", ascending=False, kind="stable")
    return {"score": score, "rows": rows.reset_index().to_dict("records")}


def capacity(sites):
    if not sites:
        return []
    features = []
    for site in sites:
        space = site["capacity_m3"]
        used = site["occupied_volume_m3"]
        if space <= 0 or used < 0:
            raise ValueError("Invalid warehouse dimensions")
        features.append(
            [used / space, site["total_quantity"], site["distinct_products"]]
        )
    labels, _ = cluster(features)
    results = []
    for site, group, (ratio, _, _) in zip(sites, labels, features):
        room = site["capacity_m3"]
        used = site["occupied_volume_m3"]
        if ratio > 0.8:
            risk = "HIGH"
            reason = "Over capacity" if ratio > 1 else "Over 80% occupied"
            action = f"Free {used - 0.8 * room:.3f} m³ to reach 80% occupancy."
        elif ratio >= 0.5:
            risk, reason, action = (
                "MEDIUM",
                "50–80% occupied",
                "Check inbound volume before replenishing.",
            )
        else:
            risk, reason, action = (
                "LOW",
                "Under 50% occupied",
                "Check whether this site can accept transfers.",
            )
        results.append(
            dict(
                **site,
                cluster=int(group),
                capacity_risk=risk,
                capacity_risk_reason=reason,
                recommendation=action,
                available_capacity_m3=round(max(0, room - used), 6),
                overflow_m3=round(max(0, used - room), 6),
                utilization_pct=round(100 * ratio, 2),
            )
        )
    return sorted(results, key=lambda r: (-r["utilization_pct"], r["store"]))
