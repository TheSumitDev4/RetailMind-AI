"""Score daily surprises against prior sales of the same item at the same site."""

import numpy as np
from sklearn.ensemble import IsolationForest


def detect(daily, cutoff):
    # Rows arrive as a complete, zero-filled calendar for each trading pair.
    keys = ["store_id", "product_id"]
    frame = daily.sort_values([*keys, "date"]).reset_index(drop=True)
    past = frame.groupby(keys, sort=False).quantity_sold.shift()
    windows = past.rolling(30)
    # The shift introduces NaN at each boundary, preventing cross-pair windows.
    center = windows.mean()
    scale = windows.std().clip(lower=1)
    q1, q3 = windows.quantile(0.25), windows.quantile(0.75)
    gap = frame.quantity_sold - center
    z = gap / scale
    frame["expected"] = center
    frame["z"] = z
    frame["relative"] = gap / (center + 1)
    frame["outside"] = (frame.quantity_sold < q1 - 1.5 * (q3 - q1)) | (
        frame.quantity_sold > q3 + 1.5 * (q3 - q1)
    )
    usable = frame.loc[center.notna()]
    sample = usable.loc[usable.date >= cutoff]
    if sample.empty:
        return []
    cols = ["z", "relative"]
    prior = usable.loc[usable.date < cutoff, cols]
    unusual = np.zeros(len(sample), dtype=bool)
    if len(prior) >= 100:
        detector = IsolationForest(
            n_estimators=64, contamination=0.02, random_state=17, n_jobs=1
        )
        detector.fit(prior.to_numpy())
        unusual = detector.predict(sample[cols].to_numpy()) == -1
    events = []
    for row, rare in zip(sample.itertuples(index=False), unusual):
        votes = [
            label
            for label, hit in (
                ("Z-score", abs(row.z) >= 3),
                ("IQR", row.outside),
                ("Isolation Forest", rare),
            )
            if hit
        ]
        if len(votes) >= 2 and row.z != 0:
            events.append(
                {
                    "day": row.date.isoformat()[:10],
                    "store": row.store_id,
                    "sku": row.product_id,
                    "units": int(row.quantity_sold),
                    "expected": round(row.expected, 2),
                    "score": round(row.z, 2),
                    "signal": "Spike" if row.z > 0 else "Drop",
                    "methods": ", ".join(votes),
                }
            )
    return sorted(events, key=lambda r: (r["day"], abs(r["score"])), reverse=True)
