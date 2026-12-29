from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from fastapi import FastAPI, Depends, Request, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from . import auth, analytics, models, imports, analyst, operations
from .db import Session, cfg, database
from .seed import seed, seed_capacity


@asynccontextmanager
async def lifespan(app):
    with Session() as db:
        auth.bootstrap(db)
        if cfg.seed_demo:
            seed(db)
            seed_capacity(db)
    yield


app = FastAPI(title="RetailMind AI", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def guard(request: Request, call_next):
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("x-retailmind") != "1"
    ):
        return JSONResponse({"detail": "Missing request header."}, 403)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    e = exc.errors()[0]
    return JSONResponse({"detail": str(e["loc"][-1]) + ": " + e["msg"]}, 422)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Data conflict. Refresh and try again."}, 409)


@app.get("/api/health")
def health():
    return {"ok": True}


app.include_router(auth.router, prefix="/api")
for router in (models.router, imports.router, analyst.router, operations.router):
    app.include_router(router, prefix="/api")


@app.get("/api/catalog")
def catalog(u=Depends(auth.current), db=Depends(database)):
    return analytics.catalog(db)


@app.get("/api/dashboard")
def dashboard(
    start: date,
    end: date,
    store: str | None = None,
    u=Depends(auth.current),
    db=Depends(database),
):
    return analytics.overview(db, start, end, store)


@app.get("/api/inventory")
def inventory(
    lead: int = Query(7, ge=1, le=60),
    review: int = Query(14, ge=1, le=90),
    service: int = Query(95, ge=90, le=99),
    store: str | None = None,
    u=Depends(auth.current),
    db=Depends(database),
):
    from fastapi import HTTPException

    if service not in (90, 95, 99):
        raise HTTPException(422, "Use 90, 95 or 99%.")
    return analytics.inventory(db, lead, review, service, store)


@app.get("/api/customers")
def customers(u=Depends(auth.current), db=Depends(database)):
    return analytics.customers(db)


if Path("web/dist").is_dir():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
