# Foundation and contributions

RetailMind AI incorporates [RetailSync AI V2 by ARJUN-0402](https://github.com/ARJUN-0402/RetailSync-AI/tree/8df28829d8dac760f640046e65cc8894637845c1). The original [MIT license](../LICENSE) and copyright (c) 2026 RetailSync AI are unchanged.

The India dashboard and API checkpoint preceded the request to incorporate RetailSync. The upstream commit and history were imported into the working repository as retailsync-upstream, joined at 22f3de5. The merge kept the existing web and API tree and selectively copied and adapted source. The original checkout remains separate. A source ZIP contains the active implementation, license and reproduction scripts. Git history is available separately in the project bundle.

## Audit and baseline

The original application runs Streamlit with Plotly pages, pandas CSV artifacts, SQLAlchemy over SQLite, joblib models, scikit-learn, XGBoost, SHAP, and an optional provider-based analyst. Its CI generates data before testing. Requirements specify minimum versions. The checked-out database, processed CSVs and four saved models were Git LFS pointers. This evaluation regenerated the artifacts from code and loaded only the locally trained models.

The original Python stages ran in an isolated directory on Python 3.12 with CPU XGBoost and Streamlit 1.49.1. To fit the machine, generation used 12 products, the original ten stores and five warehouses, and 365 days ending 9 August 2025. All stages completed, spanning 43,800 sales rows, 6,360 stock snapshots, 68 training inputs and 1,680 future predictions. The selected random forest logged test MAE 4.9151 and RMSE 8.0153. These describe the original one-day task and cannot be compared directly with the new multi-step India results.

The original server loaded in Chromium. Despite a successful data integration validator, the overview displayed zero revenue and units because dashboard/app.py omitted sales from its data dictionary. After loading sales.csv, the same browser displayed $94,320,130 of synthetic revenue. The unmodified suite passed 215 of 217 cases. Two checks assumed 50 products and 7,000 forecasts. The compatibility script uses independent catalog and feature keys, checks every 14-day horizon and corrects the separate end-to-end product count. After applying it, 217 tests and the standalone dashboard test passed. Seven sklearn warnings concerned feature names. The unmodified checkout was left intact.

### Reproduce separately

Use a separate virtual environment with the upstream dependencies. On a CPU-only Linux laptop, substitute xgboost-cpu for xgboost and use pandas 2.x. From the upstream checkout at the pinned commit, run the following with the RetailMind directory as a sibling. The isolated output directory must be new.

```sh
bash ../retailmind/scripts/baseline.sh ../baseline
cd ../baseline
python -m pytest tests -q
# After observing the original size assumptions
python ../retailmind/scripts/compatibility.py
python -m pytest tests -q
python tests/test_dashboard_e2e.py
python -m streamlit run dashboard/app.py --global.developmentMode=false
```

## Current implementation

The original RetailSync history remains in Git. The table below describes the **earlier integration** at b3a6eda. The analytics revision replaces the six files that were in `api/retailsync`. RetailMind retains its MIT notices, upstream credit, API contracts and the business rules and methods described below. This is a rewrite within the existing project, which was developed with access to the original sources.

| Current implementation | What changed |
|---|---|
| `api/demand.py` | Builds aligned training windows from a daily array and generates forecasts using per-model recursive paths and fixed-origin references. |
| `api/stock.py` and `api/analytics.py` | Use inverse normal probabilities for safety stock and calculate excess in minor units per snapshot. |
| `api/alerts.py` | Scores deviations from each pair’s trailing 30 days. The forest learns from standardised and relative deviations before the evaluation window. |
| `api/groups.py` | Assigns ordered segment IDs, bounds silhouette computation and separates spare capacity from overflow. |
| `api/retention.py` | Groups customers by purchase history and validates risk and annual sales at separate historical cutoffs. |

For the same seeded Indian stores, all seven aggregate forecasts, their validation metrics and all 100 default inventory rows matched b3a6eda. Demand alerts changed from 53 to 26 on the same 14 dates. This measures sensitivity only. The demo has no labelled ground truth for unusual demand.

## Historical attribution by module

| Original contribution | RetailMind adaptation |
|---|---|
| src/models/baselines.py and src/forecasting | Reused the three predictor classes in api/retailsync/baselines.py. Missing named columns raise errors instead of silently yielding zero. Retained random forest and XGBoost, reworked date splits and recursive forecasting. |
| src/business_metrics/reorder.py, utils.py and kpi.py | Reused safety stock, lead demand, excess value and symmetric percentage error functions. Added service scenarios, review periods, stock-at-cost turnover and missing coverage handling. |
| src/anomaly/anomaly_detection.py | Retained the two-vote Z-score, IQR and Isolation Forest detector. Replaced full-group quantiles with shifted rolling windows. Replaced full-series outlier labels copied to every day with daily scoring against an earlier training window. |
| src/clustering/segmentation.py | Reused scaled K-means, silhouette selection and cluster profiles. Bounded candidate counts by distinct observations and added small-sample fallback. |
| src/clustering/warehouse_optimization.py | Reused volume, utilisation thresholds and recommendations. Joined one closing snapshot to measured package volume and facility capacity. Removed the quantity-to-average-quantity turnover proxy. |
| Original dashboard and analyst | Replaced file-backed views with React and authorised FastAPI reports. Replaced provider text parsing and offline fallback with Gemini structured calls, a LangGraph workflow and an explicit disabled state. |

Upstream feature generation fills numeric missing values before dropping unobserved future targets. Multi-step generation also holds several lag fields constant. The port builds supervised rows only from observed targets, then rolls predictions forward within each fold. Inventory uses observed unit demand rather than historical averages of shifted target columns.

New contributions include the Indian store and festival simulation, integer money storage, PostgreSQL migrations, sessions, audit trail, CSV and Excel imports, public UCI conversion, customer RFM, churn and CLV, MLflow versioning, demand drift, operational controls, browser checks and release workflow.
