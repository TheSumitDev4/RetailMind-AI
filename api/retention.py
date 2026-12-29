"""Customer cohorts with time-separated outcome windows. Input amounts in minor units."""

from datetime import timedelta

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score

from .groups import cluster

PERIOD = timedelta(days=60)
MIN_WINDOW = timedelta(days=180)


def snapshot(data, day):
    rows = data.loc[data.day <= day]
    groups = rows.groupby("customer")
    frame = groups.agg(
        last=("day", "max"), frequency=("order", "nunique"), monetary=("amount", "sum")
    )
    frame["recency"] = frame.pop("last").map(lambda value: (day - value).days)
    frame.monetary = frame.monetary / 100
    return frame[["recency", "frequency", "monetary"]]


def inactive(data, ids, day):
    returned = data.loc[(data.day > day) & (data.day <= day + PERIOD), "customer"]
    return ~ids.isin(returned)


def estimate(data, start, day):
    """At day D, train on D-60 customers with outcomes through D only."""
    now = snapshot(data, day)
    if now.empty or day - start < MIN_WINDOW:
        return now
    cohort = snapshot(data, day - PERIOD)
    y = inactive(data, cohort.index, day - PERIOD)
    if min(y.sum(), len(y) - y.sum()) < 30:
        return now
    classifier = LogisticRegression(max_iter=300).fit(np.log1p(cohort), y)
    now["risk"] = classifier.predict_proba(np.log1p(now))[:, 1]
    return now


def projection(frame, start, day):
    revenue = frame.monetary * (365 / ((day - start).days + 1))
    return revenue * (1 - frame.risk) if "risk" in frame else revenue


def backtest(data, start, end):
    """Use only customers known at each origin and count non-returners as zero spend."""
    result = {"churn": None, "value": None}
    day = end - PERIOD
    if day - start >= MIN_WINDOW:
        base = estimate(data, start, day)
        if "risk" in base:
            y = inactive(data, base.index, day)
            result["churn"] = {
                "origin": day.isoformat(),
                "customers": len(base),
                "observed_pct": round(float(y.mean() * 100), 1),
                "brier": round(float(brier_score_loss(y, base.risk)), 4),
                "auc": round(float(roc_auc_score(y, base.risk)), 3)
                if y.any() and not y.all()
                else None,
            }
    day = end - timedelta(days=365)
    if day - start >= MIN_WINDOW:
        base = estimate(data, start, day)
        if len(base) >= 30:
            observed = (
                data.loc[(data.day > day) & (data.day <= end)]
                .groupby("customer")
                .amount.sum()
                .reindex(base.index, fill_value=0)
                / 100
            )
            error = projection(base, start, day) - observed
            result["value"] = {
                "origin": day.isoformat(),
                "customers": len(base),
                "adjusted": "risk" in base,
                "mae": round(float(error.abs().mean()), 2),
            }
    return result


def report(data, end):
    if data.empty:
        return {
            "segments": [],
            "count": 0,
            "churn": False,
            "validation": {"churn": None, "value": None},
        }
    start = data.day.min()
    frame = estimate(data, start, end)
    ids, _ = cluster(
        np.log1p(frame[["recency", "frequency", "monetary"]]), fixed=4, order_by=2
    )
    frame["value"] = projection(frame, start, end)
    frame["group"] = ids
    profiles = []
    for number, subset in frame.groupby("group"):
        means = subset.mean()
        if means.recency > max(30, 2 * frame.recency.median()):
            name, tip = "At risk", "Test a win-back offer and track repeat orders."
        elif means.monetary >= frame.monetary.quantile(0.75):
            name, tip = "Champions", "Offer early access to new products."
        elif means.frequency >= frame.frequency.median():
            name, tip = "Loyal", "Try a bundle based on past purchases."
        else:
            name, tip = "Occasional", "Test a discount on the next order."
        profiles.append(
            {
                "id": int(number),
                "name": name,
                "tip": tip,
                "count": len(subset),
                "recency": round(float(means.recency), 1),
                "frequency": round(float(means.frequency), 1),
                "monetary": round(float(means.monetary), 2),
                "value": round(float(means.value), 2),
                "churn": round(float(means.risk) * 100, 1) if "risk" in frame else None,
            }
        )
    return {
        "count": len(frame),
        "segments": sorted(profiles, key=lambda p: -p["monetary"]),
        "churn": "risk" in frame,
        "validation": backtest(data, start, end),
    }
