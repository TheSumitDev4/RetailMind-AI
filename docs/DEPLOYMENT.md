# Deployment and operations

## Private laptop

Follow the [README](../README.md). The native process with SQLite is the smallest setup. For PostgreSQL use Docker Compose v2 with BuildKit and Linux x86-64. Reserve a few GB of free disk for image layers and dependencies. The first pipeline run can take longer than subsequent launches. Allow only one application process to initialise a database at a time.

## Managed host

1. Provision PostgreSQL 16, a persistent writable data directory, a TLS reverse proxy and a secrets manager. Keep database traffic private. Use a least-privilege runtime role and a separate migration role for production. The bundled Compose user is for development.
2. Set SEED_DEMO=false, DEMO_ACCESS=false, SECURE_COOKIE=true and CURRENCY=INR before the first start. Use a fresh database. Disabling seeding does not erase existing data. Generate strong credentials. Store DATABASE_URL and ADMIN_PASSWORD as secrets. The Compose template builds the database URL from its generated hexadecimal password. URL-encode credentials when configuring an external database.
3. Build with `docker build -t retailmind:local .`. The container runs as retail on port 8100, migrates via api.init and serves the web bundle. For split permissions run initialization with migration credentials, then override the runtime command with `uvicorn api.main:app --host 0.0.0.0 --port 8100` using the runtime role. Remove the bootstrap password from runtime settings once provisioned.
4. Route HTTPS to the private service. Limit body size upstream, allow multipart overhead for 5 MiB files, restrict /docs, enforce sign-in rate limits and monitor /api/health plus a signed-in read. The built-in login throttle is process-wide. Set an explicit request timeout for cold forecasts. Create named analyst accounts and verify access boundaries.
5. For optional Gemini access configure GEMINI_API_KEY and a supported GEMINI_MODEL on the server only. Test with approved data, review provider retention and set quota alerts. Disable it by removing the key and restarting. No paid Gemini traffic is required for the analytics modules.

Back up PostgreSQL with pg_dump and the artifact volume together. Test restores in isolation. Before upgrading, snapshot both, review migrations and image versions, then smoke-test sign-in, reports and a controlled retrain. For rollback restore a matching database and artifact snapshot and redeploy the prior image. Do not load untrusted model files. Preserve audit logs and redact credentials and customer data in monitoring.

## Verification boundary

The India prices revision passed 36 backend tests on each of SQLite and PostgreSQL 16, four Vitest cases, a production frontend build and Chromium checks at 375, 768, 1140 and 1280 pixels. The embedded preview check also exercised sign-in, logout, filtering and frame restrictions. See the branch’s **Verify and package** action for the Compose build, startup and browser test result. To wait for both services locally, use `docker compose up -d --build --wait --wait-timeout 180` with recent Docker Compose v2. Diagnose failures with `docker compose ps` and `docker compose logs app`.

Live Gemini calls require a configured server key and approval to share the selected aggregates. Automated tests exercise the graph with an isolated test double. No provider call is required to run the demo. The 12 GB laptop target guided design. Measurements on a physical i3 are still needed.

## Private Cloud preview

Run `python -m api.serve` with both `SEED_DEMO=true` and `DEMO_ACCESS=true` only on a private synthetic dataset. This entry point permits ChatGPT to embed the dashboard and uses partitioned session cookies over HTTPS. The regular `api.main:app` deployment denies embedding. With the preview running on port 3000 and Playwright Chromium installed, run `node web/check-preview.mjs` to test embedded sign-in, filtering, sign-out and blocking unrelated sites.

## Laptop and Gemini checks

Run `docker compose exec -T app python -m api.verify` on a running installation or `python -m api.verify` in the native environment. This creates an isolated temporary SQLite database, generates test stores, runs forecasts, exercises authentication and reports elapsed times and peak Python memory on Linux. The figures exclude the browser and other processes. Use `docker stats --no-stream` for a point-in-time container reading. No provider or production database is used by this default check.

For live recommendations, put a valid Gemini API key in the private server `.env` as GEMINI_API_KEY and set GEMINI_MODEL to an available function-calling model. Keep the key out of chat, Git, the browser and shell history. Run `docker compose up -d --force-recreate --no-deps app` against the running database. A native install needs a server restart. Sign in again using a named account. The automatic demo user cannot send Gemini requests.

To verify the integration, run `docker compose exec -T app python -m api.verify --gemini` or `python -m api.verify --gemini` natively. This optional command makes billable requests using only generated demo labels and aggregate results. It requires a valid report plan, exact agreement with the local report and a nonempty recommendation. A missing key stops it before any provider call. The check cannot establish recommendation quality. Removing the key and recreating the app disables live requests.

## Public tour

[Open the tour](https://retailmind-india.goldenhobby128.chatgpt.site). The six public screens share React components with the application. Each report loads a static JSON file. All files are public. The build contains no login, user administration, financial write actions, training interface or AI access.

To reproduce the export, install the native dependencies and run these commands from the repository root in a fresh shell with the Python environment activated.

```sh
npm --prefix web run tour
python -m api.tour
python -m http.server 8125 --bind 127.0.0.1 --directory web/tour/dist
```

Open http://127.0.0.1:8125 and run `node web/check-tour.mjs` in another terminal with Playwright Chromium installed. Building the frontend clears the output folder. Always regenerate reports afterwards. The exporter uses a temporary SQLite database with generated orders and the bundled WFP price series. It disables Gemini and checks that the database points to its temporary file. Publish only the resulting `web/tour/dist` directory, including its licence notices. A new GitHub commit does not update the hosted snapshot automatically.

## Free Render demo

[Deploy to Render](https://render.com/deploy?repo=https://github.com/TheSumitDev4/RetailMind-AI) with the [Blueprint](../render.yaml). Select a Hobby workspace without a payment method. Review the plan before applying. It should show exactly one free Docker web service in Singapore. Stop if Render requests payment or adds another resource.

FastAPI serves the React bundle and calculates reports on demand. Only the synthetic demo account is created. Leave administrator credentials and Gemini keys unset. The service uses temporary SQLite storage and rebuilds the demo when the filesystem resets. Never upload private records to this instance.

The free service can sleep after 15 minutes without traffic. Allow time for startup on the next visit. The health endpoint is `/api/health`. Automatic application deploys are disabled. Deploy the latest verified main commit manually in Render when needed. The [static tour](https://retailmind-india.goldenhobby128.chatgpt.site) remains available independently.
