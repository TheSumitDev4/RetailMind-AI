# Analytics and model evaluation

## Demand

Daily unit sales are grouped at the requested store and SKU scope. The series starts at the first observed sale in that scope and ends at the last business date in the dataset. Missing days are filled with zero. This assumes complete daily feeds. A minimum of 112 calendar days and a maximum of 730 are used.

Two expanding-window folds reserve the last 28 days. Each fold trains only through its origin and predicts the next 14 days. For the second fold the first 14 actuals are now historical. XGBoost uses lags 1, 7 and 14, trailing 7- and 28-day averages, and weekday. All lag and rolling inputs precede the target. Within a fold predicted units are appended recursively, with negative predictions clipped at zero. Baselines use the historical mean, last value, weekly repetition, and 7- and 28-day means. A 40-tree random forest with maximum depth 10 uses the same lag features and recursive horizon as XGBoost. The model uses 72 histogram trees, depth 3, learning rate 0.08, one CPU thread and seed 7.

sMAPE averages twice the absolute error divided by the sum of absolute values, excluding pairs of zeros. An all-zero match scores zero. MAE is mean absolute unit error, RMSE is the square root of mean squared unit error, and WAPE is 100 times the sum of absolute errors divided by total actual units. WAPE is unavailable if actual volume is zero. Metrics pool both folds. The lowest MAE determines the default forecast. The same folds select and compare methods, so these scores are validation estimates, not independent estimates of future generalisation.

The following results came from a fresh synthetic India run at 30 November 2026, aggregated across all stores and products.

| Method | MAE | RMSE | WAPE |
|---|---:|---:|---:|
| Last value | 37.571 | 49.479 | 18.26% |
| 7-day mean | 40.980 | 53.095 | 19.91% |
| Historical mean | 67.657 | 75.325 | 32.88% |
| Random forest | 43.787 | 52.832 | 21.28% |
| Weekly naive | 40.714 | 51.437 | 19.78% |
| 28-day mean | 43.013 | 56.953 | 20.90% |
| XGBoost | 46.190 | 54.506 | 22.45% |

The application computes metrics afresh for each scope. The final XGBoost fit uses all available history. TreeSHAP shows mean absolute contributions across the next 14 input rows, in model output units before clipping. Feature importance is descriptive. Festival and promotion inputs are absent from the estimator.

## Tracking

An admin retrain logs parameters, validation metrics, winner, tree artifacts (demand.ubj and forest.joblib) and evaluation.json with MLflow under DATA_DIR/mlruns. The SQL run ID versions the report. A saved result is reused only for its scope, pipeline revision and latest batch. Other scopes are calculated on demand with a bounded 32-entry memory cache. The API serves computed results, without deserialising uploaded models. File-based MLflow is pinned for a lightweight local workflow. Back up both stores.

The drift signal compares the last 28 days with the preceding 84. The absolute mean change is divided by the larger of one unit and the reference population standard deviation. A result of 0.5 or more prompts review. This heuristic does not identify causes or trigger retraining. Inspect seasonality and missing feeds first.

## Inventory

The latest 30 days drive the simulation. Daily mean demand is μ, daily sample standard deviation is σ, lead days are L and review days are R. At 90%, 95% and 99% service the normal quantiles used are 1.282, 1.645 and 2.326.

- Safety stock = ceil(z × σ × √L). Reorder point = ceil(μ × L) + safety stock.
- Target = ceil(μ × (L + R)) + safety stock. At or below the point, order max(0, target minus latest units). Flag overstock above 1.5 times target. Zero units are out of stock.
- Turnover = 30-day cost of sales divided by mean reported stock value at cost, with at least two observations and a nonzero denominator.

The rule assumes independent daily demand and fixed lead time. Inbound commitments, minimum order sizes and lost sales are excluded.

## Customer intelligence

RFM features are days since last purchase, distinct order count and cumulative sales. Log-transform and standardise before K-means with up to four unique groups, ten starts and seed 7. Cluster labels and actions use recency, frequency and spend thresholds. Different clusters can share an action. Anonymous sales are excluded.

If history spans at least 180 days, compute historical RFM at a cutoff 60 days before the end. Label customers inactive if they made no purchase in the following 60 days. Fit logistic regression only when each class has at least 30 examples, then score current RFM. The UI displays cluster averages. Only transactions with customer IDs set the start of the customer history.

The 12-month value proxy annualises customer sales over the observed dataset length and multiplies by one minus predicted inactivity risk when available. This simplified estimate ignores margins, acquisition dates, repeated survival and discounting. Use it for exploration only.

### Historical checks

Every assessment reconstructs the information available on the scoring date. The churn check moves the scoring date back 60 days, fits on customers known another 60 days earlier and evaluates inactivity on the final 60 days. The Brier score is the mean squared probability error (lower is better). ROC AUC describes ranking, with 0.5 equivalent to chance. It is absent for single-class outcomes. At least 240 days of elapsed history and 30 examples in each training class are required.

The value check moves the scoring date back 365 days. At least 180 prior days and 30 known customers are required. The API reports mean absolute error in the workspace currency and whether the estimate used a risk adjustment. Customers who never return count as zero. Customers first seen in the following year are excluded. This is a revenue proxy with one historical test period. It does not measure lifetime profit. Incomplete feeds and filtered samples can distort both outcomes.

## Operations

The 14 most recent dates are scored using up to 120 calendar days. Within each observed store and SKU pair, require 30 previous daily observations. Use a trailing 30-day Z-score (threshold 3 in either direction) with a one-unit standard deviation floor and a 1.5 IQR fence. Train the 64-tree Isolation Forest on earlier rows only when at least 100 eligible examples exist. Its features are Z-score and signed deviation divided by one plus the prior mean. The forest sets its threshold at 2% contamination. Flag at least two votes. These signals identify unusual demand for investigation. They have no fraud or causal interpretation.

Product and store K-means use the latest 28 days of observed history, total revenue, mean daily demand, coefficient of variation and zero-sales frequency. Gaps after first observation within the window are treated as zero. For each segment type, select k from 2 through 5 as sample size permits by silhouette score. For large selections, evaluate silhouettes on 1,000 seeded rows plus a representative of each group. A single fallback group has no silhouette score. IDs increase with revenue for products and stores, logged spend for customers and occupancy for facilities. Capacity groups use utilisation, quantity and distinct SKU count. Only sites with a configured capacity and package volumes for all reported closing items appear. Above 80% utilisation is high, 50–80% is medium. These are policy thresholds.

![Operations](operations.png)
