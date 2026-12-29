"""RetailSync anomaly/anomaly_detection.py adapted to forward-only daily scoring."""

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


def detect(df, cutoff):
    df = (
        df.sort_values(["product_id", "store_id", "date"]).reset_index(drop=True).copy()
    )
    # All four reference statistics are as of the previous close.
    prior = df.groupby(["product_id", "store_id"])["quantity_sold"]
    for output, fn in [
        ("mean", "mean"),
        ("std", "std"),
        ("q1", lambda w: w.quantile(0.25)),
        ("q3", lambda w: w.quantile(0.75)),
    ]:
        df[output] = prior.transform(
            lambda x: (
                x.shift(1).rolling(window=30, min_periods=30).agg(fn)
                if isinstance(fn, str)
                else fn(x.shift(1).rolling(30, min_periods=30))
            )
        )
    df = df.dropna(subset=["mean"]).copy()
    if df.empty:
        return []
    iqr = df.q3 - df.q1
    df["iqr_lower"] = df.q1 - 1.5 * iqr
    df["iqr_upper"] = df.q3 + 1.5 * iqr
    # A one-unit floor protects sparse product series from tiny denominators.
    df["z_score"] = (df.quantity_sold - df["mean"]) / df["std"].clip(lower=1.0)
    df["anomaly_zscore"] = df.z_score.abs() > 2
    df["anomaly_iqr"] = (df.quantity_sold > df.iqr_upper) | (
        df.quantity_sold < df.iqr_lower
    )
    df["deviation"] = df.quantity_sold - df["mean"]
    columns = ["z_score", "deviation", "quantity_sold", "mean", "std"]
    historical = df.loc[df.date < cutoff, columns]
    df = df[df.date >= cutoff].copy()
    if df.empty:
        return []
    df["anomaly_iso"] = False
    if len(historical) >= 100:
        scaler = StandardScaler()
        iso = IsolationForest(
            n_estimators=64, contamination=0.05, random_state=42, n_jobs=1
        )
        iso.fit(scaler.fit_transform(historical))
        df["anomaly_iso"] = iso.predict(scaler.transform(df[columns])) == -1
    flags = {
        "anomaly_zscore": "Z-score",
        "anomaly_iqr": "IQR",
        "anomaly_iso": "Isolation Forest",
    }
    df["anomaly_votes"] = df[list(flags)].sum(axis=1)
    anomalies = df[df.anomaly_votes >= 2].copy()
    anomalies["magnitude"] = anomalies.z_score.abs()
    anomalies = anomalies.sort_values(["date", "magnitude"], ascending=False)
    return [
        dict(
            day=r.date,
            store=r.store_id,
            sku=r.product_id,
            units=r.quantity_sold,
            expected=round(r.mean, 2),
            score=round(r.z_score, 2),
            signal="Spike" if r.deviation > 0 else "Drop",
            methods=", ".join(name for col, name in flags.items() if getattr(r, col)),
        )
        for r in anomalies.itertuples()
    ]
