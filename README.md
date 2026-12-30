# RetailMind AI

[![Verify and package](https://github.com/TheSumitDev4/RetailMind-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/TheSumitDev4/RetailMind-AI/actions/workflows/ci.yml)

**What should a Mumbai store reorder if its supplier takes an extra week?** Explore sales, compare demand forecasts and export the items that need replenishment.

**[Live app on Render](https://retailmind-ai-india.onrender.com)** · [Backup demo](https://retailmind-india.goldenhobby128.chatgpt.site) · [Architecture](ARCHITECTURE.md) · [Model evaluation](docs/ML.md)

The live app calculates reports on demand and may take a minute to wake up after inactivity. The backup demo opens saved reports immediately. Neither requires sign-in.

![RetailMind tour showing sales filters, forecasts, stock, customer segments and demand alerts](docs/tour.gif)

Both demos use synthetic store transactions and a separate WFP price dataset. In **Inventory**, choose **Mumbai**, keep the 14-day review period and 95% service level, then change lead time from 7 to 14 days. The suggested order increases from **374 to 920 units**. This example illustrates the policy on simulated sales.

## Inside the application

| Area | Implementation |
|---|---|
| Store analytics | React, TypeScript, Tailwind and Recharts with INR formatting, city filters and CSV exports |
| Data and access | FastAPI, SQLAlchemy, Alembic, PostgreSQL, role checks and validated CSV/XLSX imports |
| Machine learning | Seven forecast methods, rolling validation, anomaly alerts, segmentation, churn risk, MLflow and demand drift |
| Business analyst | Local reports and optional LangGraph tools with Gemini. The API calculates the evidence. |
| Delivery | Docker Compose, GitHub Actions, pytest, Vitest and Chromium checks |

[Data and results](docs/DATA.md) distinguish three sources. Five Indian stores use synthetic transactions. The market view contains 4,799 WFP price observations. A separate UK retail evaluation measured 60-day inactivity ranking at ROC AUC 0.746 across 619 customers.

RetailMind builds on [RetailSync AI V2](docs/FOUNDATION.md), copyright (c) 2026 RetailSync AI, under the [MIT license](LICENSE). The foundation report documents the upstream baseline, reuse and new work.

<details>
<summary>Dashboard, inventory operations and customer screenshots</summary>

![Sales dashboard](docs/dashboard.png)
![Demand alerts](docs/operations.png)
![Customer intelligence](docs/customers.png)

</details>

## Start the private demo

For the verified local route, see Native setup below. For the container option use Docker with Compose v2, Python 3 for the configuration helper and a 64-bit x86 machine. Run commands at the repository root.

```sh
python3 scripts/configure.py
docker compose up --build
```

Open **http://localhost:8100** after the API starts. The first build downloads Python and Node packages. Startup migrates PostgreSQL, generates sample transactions and tracks the initial forecast. Allow several minutes for the first build on a laptop. Use `docker compose down` to stop without deleting volumes.

The generated local configuration starts a read-only demo session automatically. Open the profile in the top right, sign out and use username **admin** with the random **ADMIN_PASSWORD** in your private `.env` file. The password seeds a new account once. Keep this file private. The hosted preview uses its own private credentials. A fresh checkout generates different credentials.

**Never enable DEMO_ACCESS for private data.** Follow [deployment and security](docs/DEPLOYMENT.md) before inviting other users.

### Native setup

Use Python 3.12, Node.js 22.12+ and npm. The CPU-only XGBoost wheel targets Linux x86-64. Use WSL2 or Docker on Windows. Install libgomp1 on Debian if necessary. The following uses SQLite in data/india.db. To use a running PostgreSQL instance, set DATABASE_URL as shown in .env.example before initialising.

```sh
python3 scripts/configure.py   # skip if .env already exists
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python -m api.init
python -m uvicorn api.main:app --port 8100
```

During development, run `npm --prefix web run dev` alongside the API. Vite proxies /api to port 8100. API documentation lives at /docs and /openapi.json.

### Explore the India workspace

The seeded history is **synthetic**. It contains 47,990 single-line orders for 20 products in Mumbai, Bengaluru, New Delhi, Hyderabad and Pune. The 420 business days run from 7 October 2025 through 30 November 2026. Deterministic traffic increases near Diwali and Independence Day are simulation inputs. Prices are INR. The UI uses lakh and crore grouping, local date conventions and IST audit timestamps.

1. Compare Mumbai revenue with the previous 30 days. Toggle the comparison series, click a category and export product results.
2. In Demand forecast, select a product and compare five baselines with random forest and XGBoost. Check the validation table before changing methods.
3. In Operations, inspect unusual demand, product and store groups and warehouse capacity. Raise lead time and service level in Inventory. Filter to stockout risk and export the calculated quantities.
4. Review RFM segments, inactivity risk and historical checks in Customers. Open Model monitoring for drift, metrics and the MLflow run identifier.
5. Sign in as admin to train a version, add an analyst or load CSV/XLSX. [Data contracts and public dataset](docs/DATA.md) describe two reproducible UK examples with isolated GBP storage.
6. In **India prices**, compare actual WFP retail prices across five zones for 38 commodities and download monthly observations. These historical market prices are separate from the demo transactions.
7. In **AI analyst**, run a local report and export the calculated evidence. This works without Gemini and sends no business data to a provider.
8. Optional Gemini access requires GEMINI_API_KEY on the server, a named account and a restart. Review the data-sharing details in [architecture](ARCHITECTURE.md).

![Demand forecast and validation](docs/forecast.png)

[Mobile screenshot](docs/mobile.png) · [API](docs/API.md) · [Schema](docs/SCHEMA.md) · [ML methodology](docs/ML.md) · [Deployment](docs/DEPLOYMENT.md) · [Attribution](docs/NOTICE.md)

## Verification

To check performance in a running Compose installation, use `docker compose exec -T app python -m api.verify`. See [laptop and Gemini checks](docs/DEPLOYMENT.md#laptop-and-gemini-checks) for the optional live test.

Run in an activated environment. Tests use a fresh temporary SQLite database unless TEST_DATABASE_URL points at an empty, disposable PostgreSQL database. Tests create accounts and import fixtures. Never point them at production.

```sh
python -m pytest -q
npm --prefix web test
npm --prefix web run build
# With the seeded app listening on 8100, from repository root
(cd web && npx playwright install chromium)
node web/check.mjs
```

The browser check also exercises admin navigation if ADMIN_PASSWORD is present in the shell environment. Set CHROMIUM_PATH to use an installed Chromium. The check saves synthetic forecast and operations screenshots. GitHub Actions tests PostgreSQL, checks the embedded SQLite preview, starts the Docker Compose stack and runs browser tests against the container. It also packages a Docker image for v-prefixed tags. No external deployment runs automatically.

## Scope

This is a single-organisation, single-currency application suited to a small team. The in-process training lock, local MLflow storage and login throttle assume one API worker. Uploads are bounded. Demand is observed sales, and unavailable stock can censor the training signal. Estimated churn and future value need business validation. Orders and purchase orders are never placed by the simulator. No actual retailer performance, GST filing or future returns are implied. The Gemini flow is optional and is tested with a simulated provider.
