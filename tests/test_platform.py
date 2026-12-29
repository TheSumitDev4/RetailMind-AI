from io import BytesIO
from datetime import timedelta
from types import SimpleNamespace as Obj
import secrets
import pytest
from pydantic import ValidationError
from openpyxl import Workbook
from api.db import cfg
from api.seed import END
from api.imports import FIELDS
from api.models import scores, drift, demand
from api.demand import features, rollout, references
from api.analyst import Plan, calculate, graph
from api.analytics import overview


def test_guards(client):
    assert client.get("/api/catalog").status_code == 401
    assert client.post("/api/demo", headers={"X-RetailMind": "0"}).status_code == 403
    assert (
        client.post(
            "/api/login", json={"name": "admin", "password": secrets.token_urlsafe()}
        ).status_code
        == 401
    )
    assert client.get("/openapi.json").json()["paths"]["/api/forecast"]


def test_demo_limits(demo):
    assert demo.get("/api/admin").status_code == 403
    assert demo.post("/api/runs", json={}).status_code == 403
    assert demo.post("/api/ask", json={"question": "Sales by store"}).status_code == 503
    assert demo.post("/api/logout").is_success
    assert demo.get("/api/inventory").status_code == 401


def test_user_revocation(admin, client):
    name = "user" + secrets.token_hex(4)
    credentials = dict(name=name, password=secrets.token_urlsafe())
    assert admin.post("/api/admin/users", json=credentials).is_success
    token = admin.cookies.get("rm")
    assert client.post("/api/login", json=credentials).json()["role"] == "analyst"
    analyst = client.cookies.get("rm")
    assert client.get("/api/admin").status_code == 403
    client.cookies.clear()
    client.cookies.set("rm", token)
    assert admin.patch("/api/admin/users/" + name).json()["active"] is False
    client.cookies.clear()
    client.cookies.set("rm", analyst)
    assert client.get("/api/catalog").status_code == 401


def test_period(demo):
    path = f"/api/dashboard?start={END - timedelta(days=29)}&end={END}"
    r = demo.get(path).json()
    assert r["previous"][-1]["day"] == str(END - timedelta(days=30))
    assert sum(x["revenue"] for x in r["products"]) == pytest.approx(
        r["total"]["revenue"]
    )
    assert demo.get(path + "&store=Mumbai").json()["total"]["revenue"] == next(
        x["revenue"] for x in r["stores"] if x["name"] == "Mumbai"
    )
    assert demo.get(f"/api/dashboard?start={END}&end=2000-01-01").status_code == 422


def test_inventory_sensitivity(demo):
    low = demo.get("/api/inventory?lead=1&service=90").json()
    high = demo.get("/api/inventory?lead=14&service=99").json()
    assert sum(i["reorder"] for i in low) < sum(i["reorder"] for i in high)
    assert all(i["reorder"] >= 0 and i["point"] >= i["safety"] for i in high)
    assert demo.get("/api/inventory?service=93").status_code == 422


def test_segments(demo):
    d = demo.get("/api/customers").json()
    assert sum(x["count"] for x in d["segments"]) == d["count"]
    assert d["churn"] and all(0 <= x["churn"] <= 100 for x in d["segments"])


def test_math():
    assert scores([3, 4], [0, 0]) == dict(mae=3.5, rmse=3.536, wape=100)
    assert scores([0], [1])["wape"] is None
    assert features(range(28), END)[:5] == [27, 21, 14, 24, 13.5]
    assert drift([10] * 84 + [20] * 28)["flag"]


def test_recursive_uses_only_prior_predictions(db):
    class Spy:
        def __init__(self):
            self.inputs = []

        def predict(self, x):
            self.inputs.append(x[0])
            return [999]

    m = Spy()
    start, y = demand(db)
    rollout(m, y[:-14], start)
    values = references(y[:-14])
    assert m.inputs[0][0] == y[-15] and m.inputs[1][0] == 999
    assert values["Weekly naive"] == list(y[-21:-14]) * 2


def test_log_version(admin):
    scope = dict(store="Bengaluru", sku="RM-1001")
    version = admin.post("/api/runs", json=scope).json()["version"]
    result = admin.get("/api/forecast", params=scope).json()
    assert result["version"] == version and len(result["future"]) == 14
    assert len(result["shap"]) == 6
    assert result["winner"] == min(
        result["metrics"], key=lambda k: result["metrics"][k]["mae"]
    )
    rid = admin.get("/api/runs").json()["runs"][0]["mlflow_id"]
    assert list(cfg.data_dir.glob(f"mlruns/*/{rid}/artifacts/demand.ubj"))


def test_checked_plan(db):
    with pytest.raises(ValidationError):
        Plan(tool="sales", sql="SELECT * FROM users")
    with pytest.raises(ValidationError):
        Plan(tool="sales", group="users")
    with pytest.raises(ValidationError):
        Plan(tool="sales", days=500)
    report = calculate(db, Plan(tool="sales", metric="profit", days=7))
    assert sum(x["value"] for x in report["rows"]) == pytest.approx(
        overview(db, END - timedelta(days=6), END)["total"]["profit"]
    )
    for t in ["forecast", "customers", "inventory"]:
        assert calculate(db, Plan(tool=t))["rows"]


def test_graph_with_mocked_provider(db):
    def generate_content(**kw):
        if kw["config"].tools:
            return Obj(
                function_calls=[
                    Obj(
                        name="retail_report",
                        args={"tool": "sales", "group": "category"},
                    )
                ]
            )
        return Obj(text="mock")

    answer = graph(db, Obj(models=Obj(generate_content=generate_content))).invoke(
        {"question": "Revenue by category?"}
    )
    assert answer["advice"] == "mock" and len(answer["evidence"]["rows"]) == 5


def test_csv_and_excel(admin):
    ref = secrets.token_hex(6)
    row = [
        ref,
        ref,
        "2025-12-01",
        "Kochi",
        "EXT-1",
        "Pot",
        "Kitchen",
        "",
        2,
        23.50,
        10,
        11,
        "INR",
    ]
    line = ",".join(map(str, row))
    content = "\n".join(
        [",".join(FIELDS), line, line, line.replace(ref, "bad").replace("INR", "GBP")]
    )
    req = admin.post("/api/imports", files={"file": ("file.csv", content)})
    r = req.json()
    assert (r["accepted"], r["duplicates"], r["rejected"], r["anonymous"]) == (
        1,
        1,
        1,
        1,
    )
    wb = Workbook()
    wb.active.append(FIELDS)
    wb.active.append(row)
    buf = BytesIO()
    wb.save(buf)
    assert (
        admin.post(
            "/api/imports", files={"file": ("file.xlsx", buf.getvalue())}
        ).json()["duplicates"]
        == 1
    )
    assert admin.get(
        "/api/dashboard?start=2025-12-01&end=2025-12-01&store=Kochi"
    ).json()["total"] == {"revenue": 47, "inventory": 110, "orders": 1, "profit": 27}


def test_invalid_import(admin):
    assert admin.post(
        "/api/imports", files={"file": ("bad.xlsx", b"not a workbook")}
    ).json()["failed"]


def test_embedding_is_scoped_to_private_preview(client, monkeypatch):
    from api.main import app
    from api.serve import preview_app

    assert client.get("/api/health").headers["x-frame-options"] == "DENY"
    assert "Partitioned" not in client.post("/api/demo").headers["set-cookie"]
    monkeypatch.setattr(app.state, "embedded_demo", False, raising=False)
    assert preview_app().state.embedded_demo
    response = client.post("/api/demo", headers={"X-Forwarded-Proto": "https"})
    assert "https://chatgpt.com" in response.headers["content-security-policy"]
    assert "x-frame-options" not in response.headers
    for attr in ("HttpOnly", "Secure", "SameSite=None", "Partitioned"):
        assert attr in response.headers["set-cookie"]
