# REST API

FastAPI publishes Swagger at /docs and the full machine-readable contract at /openapi.json. All operations below use /api. Send JSON unless specified, include the rm session cookie, and set the header `X-RetailMind: 1` for every write including authentication. For an isolated demo running locally, try this with Python and httpx.

```python
import httpx
with httpx.Client(base_url='http://localhost:8100/api/', headers={'X-RetailMind': '1'}) as c:
    c.post('demo').raise_for_status()
    r = c.get('dashboard', params={'start':'2026-11-01','end':'2026-11-30','store':'Mumbai'})
    r.raise_for_status()
    print(r.json()['total'])
    c.post('logout')
```

| Method and path | Access | Input and result |
|---|---|---|
| GET /health | Public | Process liveness |
| GET /session | Public | Current profile or null and demo availability |
| POST /login | Public | name, password. Returns profile and sets 8-hour HTTP-only cookie |
| POST /demo | Configured demo | Creates read-only demo session |
| POST /logout | Signed in | Revokes token and clears cookie |
| GET /catalog | Analyst or admin | Dataset dates, stores, products, synthetic flag |
| GET /dashboard | Analyst or admin | Inclusive start/end ISO dates, optional store. Current and prior totals, daily series, grouped sales. Maximum 730 days |
| GET /markets | Analyst or admin | Optional commodity (default Rice). Returns available items, five zones, monthly INR/kg series with gaps, source and licence |
| POST /reports | Analyst or admin | Local calculated report. Supply tool (sales, inventory, forecast or customers). Sales supports metric, group and days. Optional store and sku for all except customers. No generated advice |
| GET /inventory | Analyst or admin | Optional lead 1–60, review 1–90, service 90/95/99 and store. Returns stock, risk, turnover and replenishment |
| GET /customers | Analyst or admin | Aggregate RFM clusters, value and churn availability, plus nullable validation.churn and validation.value backtests |
| GET /forecast | Analyst or admin | Optional store and sku. Returns observations, forecasts, metrics and SHAP |
| GET /runs | Analyst or admin | Portfolio demand drift and latest 50 saved runs |
| POST /runs | Admin | Optional store and sku fields in JSON, or {}. Returns new version |
| GET /imports | Analyst or admin | Expected fields and last 50 processing reports |
| POST /imports | Admin | Multipart file field. Inspect failed, issues, duplicates, accepted and rejected in the result |
| POST /ask | Named user, configured Gemini | question from 4 to 600 characters. Returns validated plan, calculated evidence and separate advice |
| GET /admin | Admin | Accounts and latest 100 audit events |
| POST /admin/users | Admin | name (2–40 letters, digits, underscore, dot or dash), password (12–128 characters). Creates analyst |
| PATCH /admin/users/{name} | Admin | Toggles analyst access and revokes sessions |

Errors use a detail message. Codes include 401 for missing or invalid credentials, 403 for role or header failures, 409 for conflicts, 413 for upload size, 422 for invalid inputs or insufficient data, 429 for login throttling, 502 for provider failures and 503 for disabled AI. A processed import can contain rejected rows even with HTTP 200.

GET /api/operations returns demand alerts, product and store groups and facility utilisation. An optional store filters both sales and facility data. Facility reports show nonnegative available_capacity_m3 and overflow_m3 separately. The laptop configuration caps the analysis at 3,000 observed product-store pairs per selection.

PUT /api/operations/size is admin-only. Send kind (capacity or volume), code (store name or SKU respectively), and litres (positive, whole for capacity). The supplied measurement replaces the prior one and creates an audit entry.
