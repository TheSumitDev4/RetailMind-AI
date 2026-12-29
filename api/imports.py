from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from csv import reader
from zipfile import ZipFile
from pathlib import Path
from fastapi import APIRouter, Depends, UploadFile, HTTPException
from sqlalchemy import select, insert
from .db import Sale, Product, Store, Customer, Stock, Batch, cfg, database
from .auth import admin, current, audit

router = APIRouter()
FIELDS = "line_id,order_id,day,store,sku,product,category,customer,qty,unit_price,unit_cost,on_hand,currency".split(
    ","
)
MAX_ROWS = 20000
MAX_BYTES = 5 * 1024 * 1024


def decode(filename, blob):
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        rows = reader(StringIO(blob.decode("utf-8-sig")), strict=True)
    elif suffix == ".xlsx":
        from openpyxl import load_workbook

        with ZipFile(BytesIO(blob)) as book:
            if sum(i.file_size for i in book.infolist()) > 32 * 1024 * 1024:
                raise ValueError("Workbook exceeds 32 MiB expanded.")
        workbook = load_workbook(BytesIO(blob), read_only=True, keep_links=False)
        rows = workbook.worksheets[0].iter_rows(
            values_only=True, max_col=len(FIELDS) + 1, max_row=MAX_ROWS + 2
        )
    else:
        raise ValueError("Upload CSV or XLSX.")
    header = [str(v).strip().lower() for v in next(rows, []) if v is not None]
    if sorted(header) != sorted(FIELDS):
        raise ValueError("Use the exact column names from the template.")
    for i, row in enumerate(rows, 2):
        if not any(v is not None and str(v).strip() for v in row):
            continue
        if i > MAX_ROWS + 1:
            raise ValueError("Split files into at most 20,000 rows.")
        if len(row) > len(header) and row[len(header)] is not None:
            raise ValueError("Unexpected extra column.")
        yield i, dict(zip(header, ("" if v is None else str(v).strip() for v in row)))


def cents(value):
    n = Decimal(value)
    if not n.is_finite() or not 0 <= n <= 100000 or n.as_tuple().exponent < -2:
        raise ValueError("Price or cost outside supported range.")
    return int(n * 100)


def ingest(db, filename, blob):
    report = dict(accepted=0, rejected=0, duplicates=0, anonymous=0, issues=[])
    batch = Batch(filename=filename[:180], report={})
    db.add(batch)
    db.flush()
    try:
        rows = list(decode(filename, blob))
    except Exception as exc:
        report["issues"] = [
            str(exc)[:200]
            if type(exc) is ValueError
            else "Cannot parse file. Check format and encoding."
        ]
        report["failed"] = True
        batch.report = report
        return report
    existing = {}
    seen = set()
    stocks = []
    for i in range(0, len(rows), 500):
        ids = [x.get("line_id", "") for _, x in rows[i : i + 500]]
        seen.update(db.scalars(select(Sale.line_id).where(Sale.line_id.in_(ids))))
    stores = set(db.scalars(select(Store.name)))
    customers = set(db.scalars(select(Customer.code)))
    products = {p.sku: (p.name, p.category) for p in db.scalars(select(Product))}
    sales = []
    for i, r in rows:
        try:
            if any(not r.get(k) for k in FIELDS if k not in ["customer", "on_hand"]):
                raise ValueError("Missing required field.")
            if any(
                len(v) > 120 or "\x00" in v or v[0:1] in ("=", "+", "@")
                for v in r.values()
            ):
                raise ValueError("Invalid text or formula.")
            if r["currency"] != cfg.currency:
                raise ValueError("Currency must be " + cfg.currency)
            lid = r["line_id"]
            if lid in seen:
                report["duplicates"] += 1
                continue
            day = date.fromisoformat(r["day"].removesuffix(" 00:00:00"))
            if day.year < 2000 or day > date.today():
                raise ValueError("Date outside supported range.")
            cost, price = cents(r["unit_cost"]), cents(r["unit_price"])
            qty = int(r["qty"])
            if not 1 <= qty <= 200 or price <= 0:
                raise ValueError("Require positive price and quantity from 1 to 200.")
            s, k, c = r["store"], r["sku"], r.get("customer") or None
            name, category = r["product"], r["category"]
            if products.get(k, (name, category)) != (name, category):
                raise ValueError("Product definition conflicts with SKU.")
            if r.get("on_hand"):
                units = int(r["on_hand"])
                if not 0 <= units <= 100000:
                    raise ValueError("Invalid closing stock.")
                key = (s, k, day)
                snapshot = (units, cost)
                if key not in existing:
                    previous = db.get(Stock, key)
                    if previous:
                        existing[key] = (previous.units, previous.cost)
                    else:
                        stocks.append(
                            dict(store=s, sku=k, day=day, units=units, cost=cost)
                        )
                if existing.get(key, snapshot) != snapshot:
                    raise ValueError("Conflicting stock snapshot.")
                existing[key] = snapshot
            if s not in stores:
                db.add(Store(name=s))
                stores.add(s)
            if k not in products:
                db.add(Product(sku=k, name=name, category=category))
                products[k] = (name, category)
            if c and c not in customers:
                db.add(Customer(code=c))
                customers.add(c)
            if not c:
                report["anonymous"] += 1
            seen.add(lid)
            sales.append(
                dict(
                    line_id=lid,
                    order_id=r["order_id"],
                    day=day,
                    store=s,
                    sku=k,
                    customer=c,
                    qty=qty,
                    price=price,
                    cost=cost,
                    batch_id=batch.id,
                )
            )
        except (ValueError, InvalidOperation, OverflowError) as e:
            report["rejected"] += 1
            if len(report["issues"]) < 10:
                report["issues"].append(
                    f"Row {i} · "
                    + (str(e)[:100] if isinstance(e, ValueError) else "Invalid number.")
                )
    db.flush()
    for i in range(0, len(stocks), 500):
        db.execute(insert(Stock), stocks[i : i + 500])
    for i in range(0, len(sales), 500):
        db.execute(insert(Sale), sales[i : i + 500])
    report["accepted"] = len(sales)
    batch.report = report
    return report


@router.get("/imports")
def batches(u=Depends(current), db=Depends(database)):
    return dict(
        fields=FIELDS,
        batches=list(db.scalars(select(Batch).order_by(Batch.id.desc()).limit(50))),
    )


@router.post("/imports")
def upload(file: UploadFile, u=Depends(admin), db=Depends(database)):
    blob = file.file.read(MAX_BYTES + 1)
    if len(blob) > MAX_BYTES:
        raise HTTPException(413, "Maximum upload size is 5 MiB.")
    report = ingest(db, Path(file.filename or "upload").name, blob)
    audit(
        db,
        u.name,
        f"Import · {report['accepted']} accepted, {report['rejected']} rejected",
    )
    return report
