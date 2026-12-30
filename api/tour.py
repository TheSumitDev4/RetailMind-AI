"""Export public reports only from a fresh, isolated synthetic workspace."""

import json
import os
import secrets
import shutil
import tempfile
from datetime import date, timedelta
from itertools import product
from pathlib import Path
from urllib.parse import urlencode


def export(folder):
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile("LICENSE", folder.parent / "LICENSE.txt")
    with tempfile.TemporaryDirectory() as temp:
        db = Path(temp) / "tour.db"
        os.environ.update(
            DATABASE_URL=f"sqlite:///{db}",
            DATA_DIR=temp,
            SEED_DEMO="true",
            DEMO_ACCESS="true",
            ADMIN_PASSWORD=secrets.token_hex(20),
            SECURE_COOKIE="false",
            CURRENCY="INR",
            GEMINI_API_KEY="",
        )
        from fastapi.testclient import TestClient
        from .db import engine
        from .init import initialize
        from .main import app

        if engine.url.database != str(db):
            raise RuntimeError("Use a fresh Python process to export the tour")
        initialize()
        with TestClient(app, headers={"X-RetailMind": "1"}) as client:
            client.post("/api/demo", json={}).raise_for_status()

            def report(route, **params):
                query = urlencode({k: v for k, v in params.items() if v != ""})
                result = client.get(f"/api/{route}?{query}").raise_for_status().json()
                if not result:
                    raise ValueError(f"Empty {route} report")
                groups.setdefault(route, {})[query] = result
                return result

            groups = {}
            cat = report("catalog")
            if not cat["synthetic"] or len(cat["stores"]) != 5:
                raise ValueError("Expected the synthetic India dataset")
            last = date.fromisoformat(cat["last"])
            report("customers")
            for item in client.get("/api/markets").raise_for_status().json()["options"]:
                report("markets", commodity=item)
            for lead, review, service in product(
                (3, 7, 14, 30), (7, 14, 30), (90, 95, 99)
            ):
                report("inventory", lead=lead, review=review, service=service)
            for store in ["", *cat["stores"]]:
                for days in (7, 30, 90, 365):
                    report(
                        "dashboard",
                        start=last - timedelta(days=days - 1),
                        end=last,
                        store=store,
                    )
                report("operations", store=store)
                for sku in ["", *[p["sku"] for p in cat["products"]]]:
                    report("forecast", store=store, sku=sku)
            for route, reports in groups.items():
                print(route, len(reports))
                (folder / f"{route}.json").write_text(
                    json.dumps(reports, separators=(",", ":"), allow_nan=False)
                )
        engine.dispose()


if __name__ == "__main__":
    export(Path("web/tour/dist/reports"))
