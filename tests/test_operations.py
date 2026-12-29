from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from api.alerts import detect
from api.groups import capacity, cluster, segment


def test_new_store_does_not_inherit_other_store_history():
    first = date(2025, 1, 1)
    rows = [
        (store, "a", first + timedelta(days=i), 0 if i == count - 1 else 50)
        for store, count in [("A", 50), ("B", 30)]
        for i in range(count)
    ]
    df = pd.DataFrame(rows, columns=["store_id", "product_id", "date", "quantity_sold"])
    result = detect(df.iloc[::-1], first)
    assert [(r["store"], r["signal"], r["expected"]) for r in result] == [
        ("A", "Drop", 50)
    ]


def test_grouping():
    ids, score = cluster([[10, 10], [10, 10], [0, 0], [0, 0]])
    assert ids.tolist() == [2, 2, 1, 1]
    assert score == 1
    assert cluster(np.ones((2, 1)))[1] is None
    assert capacity([]) == []
    df = pd.DataFrame(
        {
            "product_id": ["P"] * 3,
            "date": [1, 1, 2],
            "quantity_sold": [2, 4, 0],
            "revenue": [5, 10, 0],
        }
    )
    r = segment(df, "product_id")["rows"][0]
    assert (r["avg_demand"], r["zero_demand_pct"], r["total_revenue"]) == (3, 50, 15)


def test_overflow():
    sites = [
        {
            "store": str(i),
            "capacity_m3": 10,
            "occupied_volume_m3": i,
            "total_quantity": 10,
            "distinct_products": 1,
        }
        for i in [4, 5, 8, 11]
    ]
    rows = capacity(sites)
    assert [r["capacity_risk"] for r in rows] == ["HIGH", "MEDIUM", "MEDIUM", "LOW"]
    assert rows[0]["available_capacity_m3"] == 0 and rows[0]["overflow_m3"] == 1
    with pytest.raises(ValueError):
        capacity([{**sites[0], "capacity_m3": 0}])


def test_store_scope(demo):
    report = demo.get("/api/operations", params={"store": "Pune"}).json()
    assert [x["store"] for x in report["facilities"]] == ["Pune"]
    assert all(x["store"] == "Pune" for x in report["alerts"])
