"""Regression cases from RetailSync V2 and the RetailMind port."""

from datetime import timedelta
import pandas as pd
import pytest
from sqlalchemy import select, func
from api.db import Sale
from api.seed import END
from api.retailsync.detection import detect
from api.retailsync.segments import cluster
from api.retailsync.reorder import plan
from api.retailsync.baselines import NaivePredictor
import numpy as np


def test_dashboard_wiring(db, demo):
    start = END - timedelta(days=29)
    units, value = db.execute(
        select(func.sum(Sale.qty), func.sum(Sale.price * Sale.qty)).where(
            Sale.day.between(start, END)
        )
    ).one()
    result = demo.get("/api/dashboard", params={"start": start, "end": END}).json()
    assert sum(x["units"] for x in result["products"]) == units > 0
    assert result["total"]["revenue"] == pytest.approx(value / 100)
    assert value > 0


def test_comparable_horizons(demo):
    result = demo.get("/api/forecast").json()
    assert set(result["metrics"]) == {
        "Last value",
        "Historical mean",
        "Weekly naive",
        "28-day mean",
        "7-day mean",
        "XGBoost",
        "Random forest",
    }
    assert len(result["future"]) == 14
    for day in result["future"]:
        assert day["Last value"] == result["history"][-1]["actual"]
        assert all(day[k] >= 0 for k in result["metrics"])
    with pytest.raises(TypeError):
        NaivePredictor().predict(np.zeros((5, 3)))


def test_anomalies_never_see_later_days():
    dates = pd.date_range("2025-01-01", periods=150)
    df = pd.DataFrame(
        {"date": dates, "quantity_sold": 5, "product_id": "A", "store_id": "Delhi"}
    )
    df.loc[140, "quantity_sold"] = 50
    flags = detect(df, dates[136])
    assert len(flags) == 1 and flags[0]["expected"] == 5
    df.loc[141:, "quantity_sold"] = 80
    assert flags[0] == detect(df, dates[136])[-1]


def test_inventory_policy():
    assert plan(100, 0, 0, 10, 15, 95)["risk"] == "No recent sales"
    decision = plan(4, 2, 1, 4, 10, 95)
    assert decision == dict(
        risk="Stockout risk", coverage=2.0, point=12, target=32, safety=4, reorder=28
    )


def test_groups(demo):
    data = demo.get("/api/operations").json()
    assert len(data["stores"]["rows"]) == 5
    assert len(data["products"]["rows"]) == 20
    assert {x["store"] for x in data["facilities"]} == {
        "New Delhi",
        "Mumbai",
        "Bengaluru",
        "Hyderabad",
        "Pune",
    }
    for x in data["facilities"]:
        assert x["utilization_pct"] == pytest.approx(
            100 * x["occupied_volume_m3"] / x["capacity_m3"], abs=0.02
        )
    assert all(len(x["methods"].split(",")) >= 2 for x in data["alerts"])
    assert cluster(np.ones((5, 3)))[1] is None
    assert (
        demo.put(
            "/api/operations/size",
            json={"kind": "volume", "litres": 10, "code": "RM-1001"},
        ).status_code
        == 403
    )


def test_missing_facility(admin):
    assert (
        admin.put(
            "/api/operations/size",
            json={"kind": "capacity", "litres": 10, "code": "absent"},
        ).status_code
        == 422
    )
    assert admin.put(
        "/api/operations/size",
        json={"kind": "capacity", "litres": 4100, "code": "Mumbai"},
    ).is_success
