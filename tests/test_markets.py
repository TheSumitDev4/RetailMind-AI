from datetime import timedelta
from decimal import InvalidOperation

import pytest

from api.analytics import overview
from api.seed import END
from scripts.india_prices import extract


def test_price_permissions(client):
    assert client.get("/api/markets").status_code == 401
    assert client.post("/api/reports", json={"tool": "inventory"}).status_code == 401


def test_snapshot(demo):
    data = demo.get("/api/markets").json()
    assert data["commodity"] == "Rice" and len(data["options"]) == 38
    assert len(data["zones"]) == 5
    assert data["series"][-1]["month"] == "2026-10"
    assert data["series"][-1]["South Zone"] == 63.93
    assert data["series"][-1]["East Zone"] == 41.70
    assert demo.get("/api/markets?commodity=unknown").status_code == 422
    r = demo.get("/api/markets", params={"commodity": "Lentils (masur)"}).json()
    assert sum(row[z] is None for row in r["series"] for z in r["zones"]) == 1


def test_price_extract():
    row = {
        "market": "South Zone",
        "commodity": "Rice",
        "date": "2025-01-15",
        "price": "43.26",
        "currency": "INR",
        "pricetype": "Retail",
        "unit": "KG",
        "priceflag": "actual",
    }
    result = extract(
        [
            row,
            dict(row, pricetype="Wholesale"),
            dict(row, currency="USD"),
            dict(row, priceflag="estimated"),
        ]
    )
    assert result["Rice"]["2025-01"] == [None, None, None, 4326, None]
    with pytest.raises(ValueError):
        extract([row, row])
    for price in ("-1", "0", "999.001", "NaN", "oops"):
        with pytest.raises((ValueError, InvalidOperation)):
            extract([dict(row, price=price)])


def test_local_report(db, demo):
    payload = {
        "tool": "sales",
        "group": "category",
        "metric": "profit",
        "store": "Mumbai",
        "days": 7,
    }
    report = demo.post("/api/reports", json=payload).json()
    assert set(report) == {"plan", "evidence"}
    assert sum(row["value"] for row in report["evidence"]["rows"]) == pytest.approx(
        overview(db, END - timedelta(days=6), END, "Mumbai")["total"]["profit"]
    )
    assert (
        demo.post("/api/reports", json={**payload, "sql": "select 1"}).status_code
        == 422
    )
    assert (
        demo.post(
            "/api/reports", json={"tool": "customers", "store": "Mumbai"}
        ).status_code
        == 422
    )
    assert (
        demo.post(
            "/api/reports", json={"tool": "forecast", "sku": "unknown"}
        ).status_code
        == 422
    )
    for tool in ["inventory", "forecast", "customers"]:
        assert demo.post("/api/reports", json={"tool": tool}).json()["evidence"]["rows"]
