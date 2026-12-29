# Architecture

```mermaid
flowchart LR
    Browser["React · TypeScript · Tailwind · Recharts"] -->|HTTPS| API["FastAPI · sessions and RBAC"]
    API -->|SQLAlchemy| DB[(PostgreSQL)]
    API --> ETL["CSV and XLSX validation"]
    ETL --> DB
    API --> Models["Demand · customers · stock"]
    Models --> DB
    Models --> Tracking["MLflow local artifacts"]
    API --> Graph["LangGraph"]
    Graph <-->|structured request| Gemini["Gemini · optional"]
    Graph --> Tools["Validated report tools"]
    Tools --> Models
    Tools -->|bounded SELECT| DB
```

One same-origin application serves the Vite bundle and REST API. PostgreSQL and the application are the only Compose services. For a private laptop demo the SQLAlchemy engine can also use SQLite. Alembic manages both schemas. The runtime has one Uvicorn worker and uses a CPU-only, single-thread XGBoost estimator. K-means runs with limited BLAS threads. There is no scheduler, model server or queue to administer.

## Request boundaries

- Session cookies contain random opaque tokens. The database stores their SHA-256 digests, expiry and account names. Passwords are Argon2id hashes. State changes require an explicit custom header. Cross-origin access is disabled by default. Analysts cannot create users, ingest files or persist model versions.
- The Gemini endpoint accepts a question and provides the model with up to 100 stores and 100 product labels. LangGraph validates one declared tool call. Pydantic rejects extra fields. The application maps enums to SQLAlchemy expressions and binds values. Generated text never reaches a SQL execution interface. A second call sees aggregate evidence only and has no tools. The browser renders plain text separately from the computed chart.
- Model input can carry misleading instructions. The controls limit report privileges, but cannot guarantee correct interpretation or sound advice. Gemini may receive business-sensitive information. The AI graph has no access to customer records, account administration or raw SQL. Treat questions, catalog text and aggregate results as data shared with Google's service when enabled.
- Admin writes commit with audit events. A database constraint failure rolls back the request. Model artifacts are written before the run row, so an interrupted database commit can leave an unreferenced MLflow run. Reconcile by run ID before cleanup.

## Code map

| Directory | Responsibility |
|---|---|
| api/main.py, auth.py, db.py | ASGI app, role enforcement, sessions and persistence |
| api/seed.py, imports.py | Synthetic history and validated ingestion |
| api/analytics.py, models.py | SQL reporting, simulations, segmentation and model tracking |
| api/demand.py, api/stock.py | Forecast features, rolling predictions, reference methods and replenishment policy |
| api/alerts.py, api/groups.py, api/operations.py | Prior-only demand alerts, clustering, capacity and observation calendars |
| api/retention.py | Customer cohorts, 60-day risk and annual sales backtests |
| api/analyst.py | Local reports, Gemini plans, trusted computation and recommendations |
| api/markets.py, scripts/india_prices.py | Read-only WFP prices and the offline snapshot generator |
| api/verify.py | Disposable installation and opt-in Gemini checks |
| web/src | Shell, dashboard, science, management and shared controls |
| migrations, tests, scripts | Schema evolution, regression coverage and reproducibility |

For larger workloads, separate training from HTTP requests, centralise throttling and migrate artifacts to shared storage. Track organisation membership before offering multi-tenant access.
