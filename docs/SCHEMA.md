# Database schema

```mermaid
erDiagram
  users ||--o{ sessions : authenticates
  stores ||--o{ sales : records
  stores ||--o{ stock : counts
  products ||--o{ sales : identifies
  products ||--o{ stock : stocks
  customers o|--o{ sales : places
  batches ||--o{ sales : supplies
  batches ||--o{ runs : versions
  stores o|--o{ runs : scopes
  products o|--o{ runs : scopes
```

| Table | Key | Contents |
|---|---|---|
| users | name | Password digest, role, active flag. Demo has no password. |
| sessions | token | Digest, user FK, indexed expiry. Suspension removes sessions. |
| audit | id | UTC time, actor string, action. Failed names need no FK. |
| stores, products, customers | name, sku, code | Business dimensions. Product holds name and category. |
| batches | id | Processing time, source name and JSON counts or errors. |
| sales | line_id | Order ID, business day, store, SKU, optional customer, quantity, price, cost, batch. Day and store/SKU/day indexes. |
| stock | store, sku, day | Closing units and unit cost. Indexed by day. |
| runs | id | Optional store/SKU, training cutoff, batch, unique MLflow ID and JSON metrics, explanations and forecasts. |

Store integer minor units (paise or pence). The API returns major currency units. Multiple lines share a globally unique order identifier. Distinct orders may span categories. Dates are local sales dates. Audit timestamps are UTC in storage. See api/db.py and migrations/versions for exact types.

Apply migrations with `alembic upgrade head`. Generate a draft with `alembic revision --autogenerate -m change_name`, review it and test against a disposable copy before deployment.

Migration 325ea87c6943 adds facilities, keyed by store with integer capacity_l, and packaging, keyed by SKU with floating volume_l. These are current measurements. Occupied cubic metres equal the sum of units times litres per unit divided by 1,000.
