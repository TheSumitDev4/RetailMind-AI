"""Port of RetailSync clustering/segmentation and warehouse_optimization, MIT."""

import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def find_optimal_k(X_scaled, k_range=range(2, 11)):
    """Find optimal K using elbow method and silhouette scores."""
    inertias = []
    silhouettes = []
    for k in k_range:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10, max_iter=300)
        labels = kmeans.fit_predict(X_scaled)
        inertias.append(kmeans.inertia_)
        silhouettes.append(
            silhouette_score(X_scaled, labels, sample_size=2000, random_state=42)
        )
    best_k = list(k_range)[np.argmax(silhouettes)]
    return best_k, inertias, silhouettes


def cluster(X):
    if len(X) < 3 or len(np.unique(X, axis=0)) < 2:
        return np.zeros(len(X), dtype=int), None
    with threadpool_limits(limits=1):
        scaled = StandardScaler().fit_transform(X)
        limit = min(len(X) - 1, len(np.unique(X, axis=0)), 5)
        best_k, _, scores = find_optimal_k(scaled, range(2, limit + 1))
        labels = KMeans(
            n_clusters=best_k, random_state=42, n_init=10, max_iter=300
        ).fit_predict(scaled)
    return labels, round(float(max(scores)), 3)


def segment(df, key):
    daily = df.groupby([key, "date"], as_index=False).agg(
        quantity_sold=("quantity_sold", "sum"), revenue=("revenue", "sum")
    )
    features = (
        daily.groupby(key)
        .agg(
            total_revenue=("revenue", "sum"),
            avg_demand=("quantity_sold", "mean"),
            std=("quantity_sold", "std"),
            zero_demand_pct=("quantity_sold", lambda x: (x == 0).mean()),
        )
        .reset_index()
    )
    features["demand_cv"] = (
        features["std"] / features.avg_demand.replace(0, np.nan)
    ).fillna(0)
    cols = ["total_revenue", "avg_demand", "demand_cv", "zero_demand_pct"]
    features["cluster"], score = cluster(features[cols].values)
    labels = {}
    for k, group in features.groupby("cluster"):
        avg_rev = group.total_revenue.mean()
        avg_cv = group.demand_cv.mean()
        if avg_rev > features.total_revenue.median() and avg_cv < 1:
            label = "High performance"
        elif avg_cv > 1.5:
            label = "High variability"
        elif avg_cv <= 0.5:
            label = "Stable demand"
        else:
            label = "Moderate variability"
        labels[k] = label
    features["label"] = features.cluster.map(labels)
    features["cluster"] += 1
    features["zero_demand_pct"] *= 100
    return dict(
        score=score,
        rows=features.drop(columns="std")
        .sort_values("total_revenue", ascending=False)
        .round(3)
        .to_dict("records"),
    )


def capacity(rows):
    if not rows:
        return []
    warehouse_util = pd.DataFrame(rows)
    warehouse_util["utilization_pct"] = (
        warehouse_util["occupied_volume_m3"] / warehouse_util["capacity_m3"] * 100
    ).round(2)
    warehouse_util["available_capacity_m3"] = (
        warehouse_util["capacity_m3"] - warehouse_util["occupied_volume_m3"]
    )
    warehouse_util["capacity_risk"] = "LOW"
    warehouse_util["capacity_risk_reason"] = ""

    high_util = warehouse_util["utilization_pct"] > 80
    medium_util = (warehouse_util["utilization_pct"] >= 50) & (
        warehouse_util["utilization_pct"] <= 80
    )
    low_util = warehouse_util["utilization_pct"] < 50

    warehouse_util.loc[high_util, "capacity_risk"] = "HIGH"
    warehouse_util.loc[high_util, "capacity_risk_reason"] = "Near or at capacity"
    warehouse_util.loc[medium_util, "capacity_risk"] = "MEDIUM"
    warehouse_util.loc[medium_util, "capacity_risk_reason"] = "Moderate utilization"
    warehouse_util.loc[low_util, "capacity_risk"] = "LOW"
    warehouse_util.loc[low_util, "capacity_risk_reason"] = (
        "Plenty of capacity available"
    )

    warehouse_util["recommendation"] = warehouse_util.apply(
        lambda row: (
            "Expand capacity or redistribute inventory"
            if row["utilization_pct"] > 80
            else (
                "Consider consolidation"
                if row["utilization_pct"] < 50
                else "Maintain current operations"
            )
        ),
        axis=1,
    )

    columns = ["utilization_pct", "total_quantity", "distinct_products"]
    warehouse_util["cluster"] = cluster(warehouse_util[columns].values)[0] + 1
    return (
        warehouse_util.round(3)
        .sort_values("utilization_pct", ascending=False)
        .to_dict("records")
    )
