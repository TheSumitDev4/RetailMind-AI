"""Fixed-origin recursive forecasting. No future actuals enter a validation window."""

import os
from datetime import timedelta
from functools import lru_cache
from threading import Lock
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
from .demand import FEATURES, PARAMS, WINDOW, candidates, smape
from fastapi import HTTPException, APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, func
from .db import Batch, Run, Sale, cfg, database
from .analytics import scoped, bounds
from .auth import current, admin, audit

router = APIRouter()
gate = Lock()
REVISION = 3


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    store: str | None = None
    sku: str | None = None


def demand(db, store=None, sku=None):
    _, end = bounds(db)
    q = scoped(
        select(Sale.day, func.sum(Sale.qty)).group_by(Sale.day).order_by(Sale.day),
        store,
        sku,
    )
    series = dict(db.execute(q).all())
    if not series or (end - min(series)).days < 111:
        raise HTTPException(
            422, "At least 112 days of history are required for this selection."
        )
    first = max(min(series), end - timedelta(days=729))
    return first, tuple(
        int(series.get(first + timedelta(days=i), 0))
        for i in range((end - first).days + 1)
    )


def scores(actual, pred):
    actual = np.asarray(actual)
    e = np.abs(actual - pred)
    return dict(
        mae=round(float(e.mean()), 3),
        rmse=round(float(np.sqrt((e**2).mean())), 3),
        wape=round(float(e.sum() / actual.sum() * 100), 2) if actual.sum() else None,
    )


def drift(y):
    base, live = np.array(y[-112:-28]), np.array(y[-28:])
    shift = float(abs(live.mean() - base.mean()) / max(1, base.std()))
    return dict(
        reference=round(float(base.mean()), 2),
        recent=round(float(live.mean()), 2),
        shift=round(shift, 3),
        flag=shift >= 0.5,
    )


def benchmark(start, y):
    errors = {}
    for stop in [len(y) - 28, len(y) - 14]:
        train = y[:stop]
        for name, values in candidates(start, train)[0].items():
            errors.setdefault(name, []).extend(values)
    metrics = {k: scores(y[-28:], v) for k, v in errors.items()}
    winner = min(metrics, key=lambda k: metrics[k]["mae"])
    values, x, model, forest = candidates(start, y)
    import shap

    impact = np.abs(shap.TreeExplainer(model).shap_values(np.asarray(x))).mean(axis=0)
    history = [
        dict(day=str(start + timedelta(days=i)), actual=y[i])
        for i in range(len(y) - 28, len(y))
    ]
    future = [
        dict(
            day=str(start + timedelta(days=len(y) + i)),
            **{k: round(v[i], 2) for k, v in values.items()},
        )
        for i in range(WINDOW)
    ]
    result = dict(
        metrics=metrics,
        revision=REVISION,
        smape={k: smape(y[-28:], v) for k, v in errors.items()},
        winner=winner,
        history=history,
        future=future,
        drift=drift(y),
        shap={name: round(float(v), 3) for name, v in zip(FEATURES, impact)},
    )
    return result, (model, forest)


@lru_cache(maxsize=32)
def cached(start, y):
    return benchmark(start, y)[0]


def forecast(db, store=None, sku=None):
    latest = db.scalar(select(func.max(Batch.id)))
    saved = db.scalar(
        select(Run)
        .where(Run.store == store, Run.sku == sku, Run.batch_id == latest)
        .order_by(Run.id.desc())
        .limit(1)
    )
    if saved and saved.result.get("revision") == REVISION:
        return dict(saved.result, version=saved.id)
    first, y = demand(db, store, sku)
    with gate:
        return dict(cached(first, y), version=None)


def track(result, model, scope, batch_id):
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    os.environ.setdefault("MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR", "false")
    from mlflow.tracking import MlflowClient

    client = MlflowClient(tracking_uri=(cfg.data_dir.resolve() / "mlruns").as_uri())
    exp = client.get_experiment_by_name("RetailMind")
    exp_id = exp.experiment_id if exp else client.create_experiment("RetailMind")
    rid = client.create_run(exp_id, tags={"winner": result["winner"]}).info.run_id
    try:
        for key, value in {
            **PARAMS,
            **scope.model_dump(),
            "batch": batch_id,
            "revision": REVISION,
            "horizon": WINDOW,
        }.items():
            client.log_param(rid, key, str(value))
        for model_name, metrics in result["metrics"].items():
            for key, value in metrics.items():
                if value is not None:
                    client.log_metric(
                        rid, model_name.replace(" ", "_") + "." + key, value
                    )
        with TemporaryDirectory(dir=cfg.data_dir) as tmp:
            path = Path(tmp) / "demand.ubj"
            xgb, forest = model
            xgb.save_model(path)
            import joblib

            rf_path = Path(tmp) / "forest.joblib"
            joblib.dump(forest, rf_path)
            client.log_artifact(rid, str(rf_path))
            for key, val in forest.get_params().items():
                client.log_param(rid, "rf." + key, str(val))
            for key, val in result["smape"].items():
                client.log_metric(rid, key.replace(" ", "_") + ".smape", val)
            client.log_artifact(rid, str(path))
        client.log_dict(rid, result, "evaluation.json")
        client.set_terminated(rid)
    except Exception:
        client.set_terminated(rid, status="FAILED")
        raise
    return rid


def train(db, scope, user):
    if not gate.acquire(blocking=False):
        raise HTTPException(409, "A model is running. Try again shortly.")
    try:
        latest = db.scalar(select(func.max(Batch.id)))
        start, y = demand(db, scope.store, scope.sku)
        result, model = benchmark(start, y)
        rid = track(result, model, scope, latest)
        run = Run(
            **scope.model_dump(),
            batch_id=latest,
            mlflow_id=rid,
            cutoff=start + timedelta(days=len(y) - 1),
            result=result,
        )
        db.add(run)
        audit(db, user, "Trained demand model " + rid)
        return run.id
    finally:
        gate.release()


@router.get("/forecast")
def get_forecast(
    store: str | None = None,
    sku: str | None = None,
    db=Depends(database),
    u=Depends(current),
):
    return forecast(db, store, sku)


@router.post("/runs")
def retrain(scope: Scope, db=Depends(database), u=Depends(admin)):
    return {"version": train(db, scope, u.name)}


@router.get("/runs")
def history(db=Depends(database), u=Depends(current)):
    try:
        current_drift = drift(demand(db)[1])
    except HTTPException:
        current_drift = None
    return dict(
        drift=current_drift,
        runs=list(db.scalars(select(Run).order_by(Run.id.desc()).limit(50))),
    )
