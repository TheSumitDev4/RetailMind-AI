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
