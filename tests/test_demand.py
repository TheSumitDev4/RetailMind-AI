from datetime import date, timedelta

import numpy as np
import pytest

from api.demand import features, references, smape, training_rows
from api.stock import plan


def test_window_alignment():
    start = date(2025, 1, 2)
    data = np.arange(80)
    design, actual = training_rows(data, start)
    np.testing.assert_array_equal(actual, data[28:])
    for index, row in enumerate(design, 28):
        np.testing.assert_allclose(
            row, features(data[:index], start + timedelta(days=index))
        )
    data[28:] = 10000
    np.testing.assert_array_equal(training_rows(data, start)[0][0], design[0])


def test_reference_horizon():
    result = references(range(35), 10)
    assert result["Weekly naive"] == list(range(28, 35)) + [28, 29, 30]
    assert result["Historical mean"] == [17] * 10
    assert result["7-day mean"] == [31] * 10
    assert result["28-day mean"] == [20.5] * 10
    assert result["Last value"] == [34] * 10
    for bad in [[1] * 27, [1] * 28 + [np.nan], [1] * 30 + [-1]]:
        with pytest.raises(ValueError):
            references(bad)


def test_symmetric_error():
    assert smape([0, 0, 2], [0, 3, 2]) == 100
    assert smape([0], [0]) == 0
    assert smape([1], [3]) == smape([3], [1]) == 100
    with pytest.raises(ValueError):
        smape([1], [1, 1])


def test_thresholds():
    assert plan(6, 2, 0, 3, 2, 95)["reorder"] == 4
    assert plan(7, 2, 0, 3, 2, 95)["reorder"] == 0
    assert plan(15, 2, 0, 3, 2, 95)["risk"] == "Healthy"
    assert plan(16, 2, 0, 3, 2, 95)["risk"] == "Overstock"
    assert plan(0, 0, 0, 1, 1, 95)["coverage"] is None
    assert plan(0, 11 / 30, 0, 30, 1, 95)["point"] == 11
    with pytest.raises(ValueError):
        plan(-1, 3, 1, 1, 1, 90)
