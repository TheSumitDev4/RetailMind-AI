"""Daily demand estimators. Each forecast gets a single immutable observation cutoff."""

from datetime import timedelta

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

WINDOW = 14
LOOKBACK = 28
FEATURES = [
    "Yesterday",
    "One week ago",
    "Two weeks ago",
    "7-day mean",
    "28-day mean",
    "Weekday",
]
PARAMS = {
    "n_estimators": 72,
    "max_depth": 3,
    "learning_rate": 0.08,
    "n_jobs": 1,
    "random_state": 7,
    "tree_method": "hist",
}


def history(values):
    series = np.asarray(values, dtype=float)
    if (
        series.ndim != 1
        or len(series) < LOOKBACK
        or not np.isfinite(series).all()
        or (series < 0).any()
    ):
        raise ValueError("Expected at least 28 finite, nonnegative daily totals")
    return series


def references(values, horizon=WINDOW):
    """Fixed-origin estimates use only data available at the start of the horizon."""
    observed = history(values)
    if horizon < 1:
        raise ValueError("Forecast horizon must be positive")
    periods = {
        "28-day mean": 28,
        "Historical mean": len(observed),
        "Last value": 1,
        "7-day mean": 7,
    }
    return {
        "Weekly naive": np.resize(observed[-7:], horizon).tolist(),
        **{
            name: [float(observed[-n:].mean())] * horizon for name, n in periods.items()
        },
    }


def design(windows, weekdays):
    return np.column_stack(
        (
            windows[:, -1],
            windows[:, -7],
            windows[:, -14],
            windows[:, -7:].mean(axis=1),
            windows.mean(axis=1),
            weekdays,
        )
    )


def features(y, day):
    return design(history(y)[None, -LOOKBACK:], [day.weekday()])[0].tolist()


def training_rows(y, start):
    series = history(y)
    if len(series) == LOOKBACK:
        raise ValueError("At least one observed forecast target is required")
    # Last element of each window is a target, never a predictor.
    samples = sliding_window_view(series, LOOKBACK + 1)
    weekdays = (start.weekday() + np.arange(LOOKBACK, len(series))) % 7
    return design(samples[:, :-1], weekdays), samples[:, -1].copy()


def rollout(model, y, start):
    tail = history(y)[-LOOKBACK:].tolist()
    future = start + timedelta(days=len(y))
    matrix = np.empty((WINDOW, len(FEATURES)))
    for i in range(WINDOW):
        matrix[i] = features(tail, future + timedelta(days=i))
        value = float(model.predict(matrix[i : i + 1])[0])
        if not np.isfinite(value):
            raise ValueError("Non-finite model estimate")
        tail.append(max(0.0, value))
    return tail[-WINDOW:], matrix


def candidates(start, y):
    from sklearn.ensemble import RandomForestRegressor
    from xgboost import XGBRegressor

    x, target = training_rows(y, start)
    boosted = XGBRegressor(**PARAMS).fit(x, target)
    forest = RandomForestRegressor(
        n_estimators=40,
        max_depth=10,
        min_samples_split=10,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=1,
    ).fit(x, target)
    paths = references(y)
    paths["XGBoost"], explain = rollout(boosted, y, start)
    paths["Random forest"], _ = rollout(forest, y, start)
    return paths, explain, boosted, forest


def smape(actual, estimated):
    a, b = np.asarray(actual, float), np.asarray(estimated, float)
    if a.shape != b.shape or a.ndim != 1 or not len(a) or not np.isfinite([a, b]).all():
        raise ValueError("Expected matching finite series")
    volume = np.abs(a) + np.abs(b)
    nonzero = volume > 0
    if not nonzero.any():
        return 0.0
    return round(float(200 * np.mean(np.abs(a - b)[nonzero] / volume[nonzero])), 2)
