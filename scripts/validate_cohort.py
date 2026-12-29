"""Run the UCI II CSV parts through the real API in a disposable GBP workspace."""

import csv
import json
import os
import secrets
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


def check(folder):
    paths = sorted(folder.glob("part-*.csv"))
    if not paths:
        raise SystemExit("Run python scripts/uci_cohort.py first.")
    password = secrets.token_hex(24)
    with tempfile.TemporaryDirectory() as work:
        os.environ.update(
            SEED_DEMO="false",
            DEMO_ACCESS="false",
            ADMIN_PASSWORD=password,
            CURRENCY="GBP",
            SECURE_COOKIE="false",
            GEMINI_API_KEY="",
            DATABASE_URL=f"sqlite:///{work}/cohort.db",
            DATA_DIR=work,
        )
        from api.db import engine
        from api.init import initialize
        from api.main import app

        if engine.url.database != f"{work}/cohort.db":
            raise RuntimeError("Validation needs an isolated process")
        initialize()
        count = 0
        with TestClient(app, headers={"X-RetailMind": "1"}) as session:
            session.post(
                "/api/login", json={"name": "admin", "password": password}
            ).raise_for_status()
            for file in paths:
                with file.open(encoding="utf8", newline="") as stream:
                    expected = sum(1 for _ in csv.reader(stream)) - 1
                body = file.read_bytes()
                for field in ("accepted", "duplicates"):
                    stats = (
                        session.post(
                            "/api/imports",
                            files={"file": (file.name, body, "text/csv")},
                        )
                        .raise_for_status()
                        .json()
                    )
                    if (
                        stats[field] != expected
                        or stats["rejected"]
                        or stats.get("failed")
                    ):
                        raise RuntimeError(
                            f"Unexpected {field} count for {file.name}: {stats[field]} of {expected}"
                        )
                count += expected
            customers = session.get("/api/customers").raise_for_status().json()
            forecast = session.get("/api/forecast").raise_for_status().json()
            if session.get("/api/inventory").raise_for_status().json():
                raise RuntimeError("No closing balances are available in UCI II")
            print(
                json.dumps(
                    {
                        "lines": count,
                        "customers": customers["count"],
                        "validation": customers["validation"],
                        "forecast": forecast["metrics"],
                    },
                    indent=2,
                )
            )
        engine.dispose()


if __name__ == "__main__":
    check(Path("data/uci-ii"))
