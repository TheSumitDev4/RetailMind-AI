# Data guide

## Indian demo

Run python -m api.init with SEED_DEMO=true and CURRENCY=INR on an empty database. The generator uses Python Random seed 731, daily demand variation, weekday effects, discounts and event windows. Customer and order references are invented. Daily stock levels are simulated observations independent of the till ledger. No public dataset was used to fabricate Indian prices. Initialisation skips generation when a batch already exists.

## Importing your own files

Use a fresh database, set both demo flags false, select INR or GBP once and sign in as admin. Under Data imports download the template. The first row must contain the following headers. Use UTF-8 CSV or the first worksheet of an XLSX workbook.

```csv
line_id,order_id,day,store,sku,product,category,customer,qty,unit_price,unit_cost,on_hand,currency
AC-100-1,AC-100,2025-02-17,Pune,KT-9,Cotton Kurta,Fashion,C-005,2,1299.00,760.00,38,INR
```

- Use stable globally unique line IDs. Replaying a line skips it, even if amounts change. Reuse an order ID only for lines of the same basket. Keep SKU names and categories stable. Use pseudonymous customer codes.
- Dates must fall between 2000 and the server date. Supply positive whole units up to 200 and prices up to 100,000 with at most two decimal places. Cost may be zero. Use a consistent tax basis for price and cost. Returns and cancellations should be separated upstream.
- A blank customer counts toward sales only. A blank on_hand supplies no snapshot. Provide a consistent closing count and cost for each store, date and SKU. Missing stock observations are never silently turned into zero stock. The headline inventory value sums snapshots actually reported on the final day. Supply all locations for complete comparisons.
- Whitespace is trimmed. Required blanks, mismatched currency, invalid amounts, formulas and metadata conflicts are rejected. Maximum 5 MiB per file, 32 MiB expanded XLSX, 20,000 data rows. Valid rows are appended in one transaction. Reports retain the first ten row errors. Review issues and resubmit corrections using the rejected line IDs.
- Repeated uploads can create audit batches with zero additional sales. Refresh forecasts after an import. Recheck the new data period and stock coverage before making decisions.

## Optional public data

[Daqing Chen, Online Retail, UCI Machine Learning Repository (2015)](https://doi.org/10.24432/C5BW33) is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve attribution and identify transformations when redistributing an extract.

Run `python scripts/uci.py` with the project environment activated. The script downloads the archive, verifies its SHA-256 digest and produces data/uci.csv. To supply the archive yourself use `python scripts/uci.py path/to/online-retail.zip`. Upload the output into an **isolated GBP database** with both demo switches off. Set DATABASE_URL and DATA_DIR separately from the India workspace.

The converter selects positive UK orders, the first 25 eligible product codes, at most 750 lines per code, and one consistent label per SKU. It rounds prices to pennies, assigns UK Online and Gifts labels, and estimates cost as 65% of price. The public source includes neither actual costs nor closing stock. Profit is illustrative and inventory remains empty. The verified sample has 9,305 lines, including 1,584 without customer identifiers. The public archive and generated CSV are excluded from Git.

## Two-year customer validation

The [Online Retail II dataset](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen (UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) covers a UK retailer. Keep GBP and INR data in separate workspaces. From the repository root with the Python 3.12 environment active, run the following commands.

```sh
python scripts/uci_cohort.py
python -m scripts.validate_cohort
```

The converter verifies the source archive checksum and reads both worksheets in streaming mode. An existing archive can be supplied as the first argument. It uses the second worksheet from 1 December 2010 to avoid the overlapping dates. It samples UK customers whose numeric ID is divisible by eight, gives them local codes and retains sales with numeric invoice IDs, product codes starting with a digit, a description, 1–200 units and positive prices within the import limit. The first description per SKU is retained. The store and category are assigned labels. Unit cost is assumed to be 65% of price. There is no inventory data. Returns and cancellations are excluded.

The files under `data/uci-ii/` contain at most 18,000 rows each. The second command runs in a fresh process and uses a temporary SQLite database, generated admin credentials and the actual upload API. It imports every part twice, checks duplicate counts and confirms the absence of fabricated stock. It prints only aggregate forecast and customer results. Keep the local files private. For interactive use, load the parts in order in a new GBP workspace with both demo flags disabled.

### Observed results

The sample yielded 82,945 lines and 661 identified customers. On 10 October 2011 the 60-day inactivity backtest covered 619 customers. Observed inactivity was 64.3%, ROC AUC was 0.746 and Brier score was 0.1964. At the 9 December 2010 cutoff, 478 customers were eligible for the annual value check. The retention-adjusted sales estimate had mean absolute error of £801.16 per customer. The lowest validation MAE for aggregate daily units was 908.755 for random forest (44.83% WAPE). These substantial errors warrant further validation before purchase or marketing decisions. Results apply to this UK sample only.

## India retail prices

Open **India prices** for actual monthly retail observations from the [World Food Programme India food prices dataset](https://data.humdata.org/dataset/wfp-food-prices-for-india), published via HDX under [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/). The source credits include the Government of India’s Department of Consumer Affairs and FAO. WFP does not endorse this application.

RetailMind includes 4,799 observations across 38 commodities and five zones from August 2023 through October 2026. Some products have shorter histories. These are historical INR/kg prices, independent of the workspace currency, stock and sales. The snapshot contains no order, customer, margin or demand data. It cannot validate Indian sales predictions. The dashboard’s shop transactions are still synthetic until you set up a separate workspace with your own records.

Run `python scripts/india_prices.py` to rebuild the local snapshot from HDX, or supply the path to the original CSV. The converter selects actual retail INR/kg entries for five named zones, checks uniqueness by commodity, region and month and converts prices to whole paise. The source file’s SHA-256 is recorded in `api/india_prices.json`. Review the dataset and date range before replacing the pinned snapshot, update the snapshot tests, and restart the API or rebuild the image. No network access is required to browse the bundled data.

Each chart shows up to the selected number of months. The comparison table uses the last recorded month for the selected commodity. Changes use the exact previous month and the same month one year earlier. A missing observation leaves a gap. CSV exports include units, source, attribution and licence.
