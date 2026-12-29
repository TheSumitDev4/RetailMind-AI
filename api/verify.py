"""Check an installation in a disposable database. Run with python -m api.verify."""

import argparse
import json
import os
import secrets
import tempfile
from pathlib import Path
from time import perf_counter


def run(live):
    started = perf_counter()
    with tempfile.TemporaryDirectory() as temp:
        password = secrets.token_hex(20)
        dbfile = Path(temp) / "check.db"
        os.environ.update(
            DATABASE_URL=f"sqlite:///{dbfile}",
            DATA_DIR=temp,
            SEED_DEMO="true",
            DEMO_ACCESS="false",
            ADMIN_PASSWORD=password,
            SECURE_COOKIE="false",
            CURRENCY="INR",
        )
        if not live:
            os.environ["GEMINI_API_KEY"] = ""
        from .db import cfg, engine

        if engine.url.database != str(dbfile):
            raise SystemExit("Check must run in a fresh Python process")
        if live and not cfg.gemini_api_key:
            raise SystemExit("GEMINI_API_KEY is missing. No live request was sent.")

        from fastapi.testclient import TestClient

        from .init import initialize
        from .main import app

        initialize()
        summary = {"setup_seconds": round(perf_counter() - started, 3)}
        with TestClient(
            app, headers={"X-RetailMind": "1"}, raise_server_exceptions=False
        ) as c:
            c.post(
                "/api/login", json={"name": "admin", "password": password}
            ).raise_for_status()
            for route in (
                "dashboard?start=2026-11-01&end=2026-11-30",
                "markets",
                "inventory",
                "customers",
                "operations",
                "forecast",
                "forecast?store=Mumbai&sku=RM-1001",
                "runs",
            ):
                start = perf_counter()
                r = c.get("/api/" + route).raise_for_status().json()
                if not r:
                    raise SystemExit(f"Empty report for {route}")
                summary[route + "_seconds"] = round(perf_counter() - start, 3)
            plan = {"tool": "sales", "metric": "revenue", "group": "store", "days": 30}
            actual = c.post("/api/reports", json=plan).raise_for_status().json()
            summary["local_stores"] = len(actual["evidence"]["rows"])
            if live:
                answer = c.post(
                    "/api/ask",
                    json={
                        "question": "Show revenue by store over the last 30 days for all stores and all products."
                    },
                )
                if not answer.is_success:
                    raise SystemExit(
                        f"Gemini verification failed (HTTP {answer.status_code}). Check key, model, quota and network."
                    )
                result = answer.json()
                if (
                    result["evidence"] != actual["evidence"]
                    or not result["advice"].strip()
                ):
                    raise SystemExit(
                        "Gemini did not return the requested store report with advice."
                    )
            summary["gemini"] = "verified" if live else "not requested"
        engine.dispose()
        if Path("/proc/self/status").exists():
            import resource

            summary["peak_python_mib"] = round(
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
            )
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gemini",
        action="store_true",
        help="Send the generated demo catalog and store aggregates to Gemini. Provider charges may apply.",
    )
    run(parser.parse_args().gemini)
