from datetime import date, timedelta

import pandas as pd

from api.retention import backtest, estimate, report, snapshot

START = date(2023, 1, 1)


def day(n):
    return START + timedelta(days=n)


def table(rows):
    return pd.DataFrame(rows, columns=["customer", "day", "order", "amount"])


def test_customer_features_and_short_history():
    df = table(
        [("A", day(0), "1", 125), ("A", day(0), "1", 175), ("B", day(5), "2", 250)]
    )
    assert snapshot(df, day(4)).loc["A"].to_dict() == {
        "frequency": 1,
        "monetary": 3,
        "recency": 4,
    }
    result = report(df, day(5))
    assert not result["churn"]
    assert result["validation"] == {"churn": None, "value": None}
    assert report(df.iloc[:0], day(0))["segments"] == []


def test_scoring_never_trains_on_holdout():
    df = table(
        [(i, day(0), "a", 100) for i in range(80)]
        + [(i, day(150), "b", 200) for i in range(40)]
        + [(i, day(200), "c", 300) for i in range(45)]
    )
    origin = day(180)
    before = estimate(df, START, origin)
    assert "risk" in before
    assert backtest(df, START, day(240))["churn"]["observed_pct"] == 43.8
    df.loc[df.day > origin, "customer"] = 999
    pd.testing.assert_frame_equal(estimate(df, START, origin), before)
    assert backtest(df, START, day(240))["churn"]["auc"] is None


def test_value_includes_nonreturners_and_excludes_new_accounts():
    df = table(
        [(i, day(0), "a", 36500) for i in range(30)]
        + [(0, day(365), "b", 36500), (31, day(450), "c", 5000000)]
    )
    check = backtest(df, START, day(729))["value"]
    assert check["customers"] == 30 and not check["adjusted"]
    assert check["mae"] == round(365 * 29 / 30, 2)
