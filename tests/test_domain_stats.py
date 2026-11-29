import math

import pytest

from app.domain.stats import pooled_sd, summarize, trial_mean_measurement_sd


def test_summarize_empty_returns_all_none():
    summary = summarize([])

    assert summary.n == 0
    assert (summary.mean, summary.sd, summary.median, summary.min, summary.max) == (None,) * 5
    assert (summary.median_low, summary.median_high) == (None, None)


def test_summarize_single_value_has_no_sd():
    summary = summarize([1.4])

    assert summary.n == 1
    assert summary.mean == 1.4
    assert summary.sd is None
    assert summary.median == 1.4


def test_summarize_uses_sample_sd_and_median():
    summary = summarize([3, 1, 2])

    assert summary.n == 3
    assert summary.mean == 2
    assert summary.sd == pytest.approx(1.0)  # sample SD (n - 1), not population
    assert summary.median == 2
    assert (summary.median_low, summary.median_high) == (2, 2)  # odd n: one middle value
    assert (summary.min, summary.max) == (1, 3)


def test_summarize_even_n_reports_both_middle_values():
    summary = summarize([9, 6, 8, 7])

    assert summary.median == 7.5
    assert (summary.median_low, summary.median_high) == (7, 8)


def test_summarize_two_tds_readings():
    summary = summarize([1.38, 1.40])

    assert summary.mean == pytest.approx(1.39)
    assert summary.sd == pytest.approx(0.02 / math.sqrt(2))


def test_pooled_sd_ignores_groups_with_one_value():
    result = pooled_sd([[1.38, 1.40], [1.40, 1.44], [1.50]])

    # (1 * 0.0002 + 1 * 0.0008) / 2 = 0.0005
    assert result.value == pytest.approx(math.sqrt(0.0005))
    assert result.groups_used == 2
    assert result.degrees_of_freedom == 2


def test_pooled_sd_weights_by_degrees_of_freedom():
    result = pooled_sd([[1, 2, 3], [5, 7]])

    # variances 1 (df 2) and 2 (df 1): (2 * 1 + 1 * 2) / 3
    assert result.value == pytest.approx(math.sqrt(4 / 3))
    assert result.degrees_of_freedom == 3


def test_pooled_sd_without_repeats_is_none():
    result = pooled_sd([[1.4], [1.5], []])

    assert result.value is None
    assert result.groups_used == 0


# ---- measurement error left in a per-trial mean ----------------------------


def test_trial_mean_measurement_sd_with_equal_reading_counts_is_sd_over_root_k():
    assert trial_mean_measurement_sd(0.02, [2, 2, 2]) == pytest.approx(0.02 / math.sqrt(2))


def test_trial_mean_measurement_sd_averages_variance_over_different_counts():
    # (1/1 + 1/2 + 1/4) / 3 of the single-reading variance.
    expected = math.sqrt(0.02**2 * (1 + 0.5 + 0.25) / 3)
    assert trial_mean_measurement_sd(0.02, [1, 2, 4]) == pytest.approx(expected)


def test_trial_mean_measurement_sd_ignores_trials_without_readings():
    assert trial_mean_measurement_sd(0.02, [0, 2, 0]) == pytest.approx(0.02 / math.sqrt(2))


def test_trial_mean_measurement_sd_is_none_without_a_measurement_sd_or_readings():
    assert trial_mean_measurement_sd(None, [2, 2]) is None
    assert trial_mean_measurement_sd(0.02, []) is None
    assert trial_mean_measurement_sd(0.02, [0]) is None
