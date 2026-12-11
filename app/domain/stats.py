"""Descriptive statistics used by trial-derived values and comparisons (01b 7.3, 7.4)."""

import math
from dataclasses import dataclass
from statistics import mean, median, median_high, median_low, stdev


@dataclass(frozen=True)
class Summary:
    n: int
    mean: float | None
    sd: float | None  # sample SD (n - 1); None when n < 2
    median: float | None  # with an even n, the mean of the two middle values
    median_low: float | None  # the lower / upper of the two middle values;
    median_high: float | None  # equal to median when n is odd
    min: float | None
    max: float | None


def summarize(values: list[float]) -> Summary:
    if not values:
        return Summary(n=0, mean=None, sd=None, median=None, median_low=None, median_high=None, min=None, max=None)
    return Summary(
        n=len(values),
        mean=mean(values),
        sd=stdev(values) if len(values) >= 2 else None,
        median=median(values),
        median_low=median_low(values),
        median_high=median_high(values),
        min=min(values),
        max=max(values),
    )


@dataclass(frozen=True)
class PooledSd:
    value: float | None
    groups_used: int  # groups with at least 2 values
    degrees_of_freedom: int


def pooled_sd(groups: list[list[float]]) -> PooledSd:
    """Within-group SD pooled across groups, weighted by degrees of freedom.

    Used for measurement repeatability: each group is the repeated TDS
    readings of one beverage. Groups with fewer than 2 values carry no
    information about within-group spread and are ignored.

    sqrt( sum((k_i - 1) * s_i^2) / sum(k_i - 1) )
    """
    usable = [group for group in groups if len(group) >= 2]
    degrees_of_freedom = sum(len(group) - 1 for group in usable)
    if degrees_of_freedom == 0:
        return PooledSd(value=None, groups_used=0, degrees_of_freedom=0)
    weighted = sum((len(group) - 1) * stdev(group) ** 2 for group in usable)
    return PooledSd(
        value=math.sqrt(weighted / degrees_of_freedom),
        groups_used=len(usable),
        degrees_of_freedom=degrees_of_freedom,
    )


def trial_mean_measurement_sd(measurement_sd: float | None, reading_counts: list[int]) -> float | None:
    """Measurement error left in a per-trial TDS mean, on the scale of the
    between-trial SD.

    measurement_sd is the SD of a single reading. A mean of k readings keeps
    s_m^2 / k of measurement variance, so comparing the between-trial SD
    with s_m itself overstates the measurement part by sqrt(k). Averaged
    over the trials, which may have different k:

        s_m * sqrt( mean(1 / k_i) )

    Assumes the measurement SD is the same for every trial, including trials
    with a single reading. Trials without readings are ignored. Not
    subtracted from the between-trial SD: with a handful of trials the
    difference of two variance estimates is unstable and often clips to 0.
    """
    counts = [k for k in reading_counts if k >= 1]
    if measurement_sd is None or not counts:
        return None
    return measurement_sd * math.sqrt(sum(1 / k for k in counts) / len(counts))
