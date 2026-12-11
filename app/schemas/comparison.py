"""Response schema of GET /experiments/{id}/comparison (01b 7.4)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, field_validator

from app.schemas.common import normalize_stored_datetime
from app.schemas.experiments import ConditionLabel


class MetricValueRead(BaseModel):
    trial_id: int
    trial_no: int
    brewed_at: datetime
    value: float

    @field_validator("brewed_at")
    @classmethod
    def normalize_brewed_at(cls, value: datetime) -> datetime:
        return normalize_stored_datetime(value)


class MetricRead(BaseModel):
    scale: Literal["ratio", "ordinal"]  # ordinal: mean and sd are for reference only
    n: int
    values: list[MetricValueRead]
    mean: float | None
    sd: float | None
    median: float | None  # with an even n, the mean of the two middle values
    median_low: float | None
    median_high: float | None
    min: float | None
    max: float | None


class DayRangeRead(BaseModel):
    min: int
    max: int


class ConditionComparisonRead(BaseModel):
    label: ConditionLabel
    condition_id: int
    name: str
    included_trial_count: int
    days_since_roast: DayRangeRead | None  # over the included trials; null without a roast date
    metrics: dict[str, MetricRead]


class PooledSdRead(BaseModel):
    value: float | None
    groups_used: int
    degrees_of_freedom: int


class SpreadRead(BaseModel):
    value: float | None
    n: int


class TdsVariabilityRead(BaseModel):
    measurement_sd: PooledSdRead  # repeated readings of the same beverage (one reading)
    between_trial_sd: SpreadRead  # spread of per-trial TDS means
    # measurement error left in a per-trial mean: the measurement part of
    # between_trial_sd, on the same scale; n = trials with at least one reading
    trial_mean_measurement_sd: SpreadRead


class WarningRead(BaseModel):
    code: str
    level: Literal["validity", "premise"]
    count: int | None = None


class DifferenceRead(BaseModel):
    mean_b_minus_a: float | None  # null when either condition has no value


class ComparisonRead(BaseModel):
    experiment_id: int
    include_deviated: bool
    conditions: list[ConditionComparisonRead]
    tds_variability: dict[ConditionLabel, TdsVariabilityRead]
    differences: dict[str, DifferenceRead]  # ratio-scale metrics only
    warnings: list[WarningRead]
