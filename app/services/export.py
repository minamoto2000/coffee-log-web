"""CSV export of one experiment's records (01b: CSV export).

Two files, so that the comparison statistics can be recomputed outside the
app: trials.csv (one row per trial: measured values, a few derived values
and the sensory evaluation) and tds-readings.csv (one row per TDS reading;
the pooled measurement SD needs the individual readings).

The plan (conditions and steps) is not exported, so plan-based warnings
such as MULTIPLE_VARIABLES_CHANGED cannot be recomputed from these files.

Format: UTF-8 with a BOM (spreadsheet apps detect the encoding), CRLF line
ends and RFC 4180 quoting. Empty cell = null, booleans are true / false.
Measured values are written as stored; derived values are rounded to 4
decimals. Read the columns by header: columns may be added later.
"""
import csv
import io
from contextlib import closing
from datetime import date, datetime, timezone

from app.config import APP_TIMEZONE
from app.db import get_connection
from app.domain.comparison import SENSORY_METRICS
from app.domain.trial import days_since_roast, trial_measures
from app.errors import NotFoundError
from app.repositories import experiments as repository
from app.services.experiments import EXPERIMENT_NOT_FOUND

DERIVED_DECIMALS = 4

TRIAL_COLUMNS = (
    "experiment_id",
    "condition_label",
    "condition_id",
    "trial_id",  # key: unlike trial_no, never reused after a delete
    "trial_no",
    "brewed_at",  # RFC 3339, UTC
    "dose_g_actual",
    "beverage_mass_g",
    "brew_time_s",
    "followed_plan",
    "deviation_note",
    "excluded",
    "exclusion_reason",
    "note",
    "tds_reading_count",
    "tds_mean_pct",
    "ey_pct",
    "ey_method",
    "days_since_roast",
    *SENSORY_METRICS,
    "blinded",
    "sensory_note",
)

TDS_READING_COLUMNS = ("reading_id", "trial_id", "tds_pct", "sample_temp_c")


def trials_csv(experiment_id: int) -> str:
    with closing(get_connection()) as conn:
        experiment = _experiment(conn, experiment_id)
        rows = repository.list_trials_for_experiment(conn, experiment_id)
        trial_ids = [row["id"] for row in rows]
        readings = repository.tds_readings_by_trial(conn, trial_ids)
        sensory = repository.sensory_by_trial(conn, trial_ids)

    roast_date = date.fromisoformat(experiment["roast_date"]) if experiment["roast_date"] else None
    records = []
    for row in rows:
        brewed_at = datetime.fromisoformat(row["brewed_at"])
        measures = trial_measures(readings[row["id"]], row["beverage_mass_g"], row["dose_g_actual"])
        evaluation = sensory.get(row["id"])
        records.append(
            {
                "experiment_id": experiment_id,
                "condition_label": row["condition_label"],
                "condition_id": row["condition_id"],
                "trial_id": row["id"],
                "trial_no": row["trial_no"],
                "brewed_at": brewed_at.astimezone(timezone.utc).isoformat(),
                "dose_g_actual": row["dose_g_actual"],
                "beverage_mass_g": row["beverage_mass_g"],
                "brew_time_s": row["brew_time_s"],
                "followed_plan": bool(row["followed_plan"]),
                "deviation_note": row["deviation_note"],
                "excluded": bool(row["excluded"]),
                "exclusion_reason": row["exclusion_reason"],
                "note": row["note"],
                "tds_reading_count": measures.tds.n,
                "tds_mean_pct": _round(measures.tds.mean),
                "ey_pct": _round(measures.ey.value),
                "ey_method": experiment["ey_method"],
                "days_since_roast": days_since_roast(roast_date, brewed_at, APP_TIMEZONE),
                **{name: evaluation[name] if evaluation else None for name in SENSORY_METRICS},
                "blinded": bool(evaluation["blinded"]) if evaluation else None,
                "sensory_note": evaluation["note"] if evaluation else None,
            }
        )
    return _csv(TRIAL_COLUMNS, records)


def tds_readings_csv(experiment_id: int) -> str:
    with closing(get_connection()) as conn:
        _experiment(conn, experiment_id)
        trial_ids = [row["id"] for row in repository.list_trials_for_experiment(conn, experiment_id)]
        rows = repository.list_tds_readings_for_trials(conn, trial_ids)

    # Trials in brewing order (as in trials.csv), readings oldest first.
    position = {trial_id: index for index, trial_id in enumerate(trial_ids)}
    ordered = sorted(rows, key=lambda row: (position[row["trial_id"]], row["id"]))
    records = [
        {
            "reading_id": row["id"],
            "trial_id": row["trial_id"],
            "tds_pct": row["tds_pct"],
            "sample_temp_c": row["sample_temp_c"],
        }
        for row in ordered
    ]
    return _csv(TDS_READING_COLUMNS, records)


def _experiment(conn, experiment_id: int):
    experiment = repository.find_experiment(conn, experiment_id)
    if experiment is None:
        raise NotFoundError(EXPERIMENT_NOT_FOUND)
    return experiment


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, DERIVED_DECIMALS)


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _csv(columns: tuple[str, ...], records: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(columns)
    for record in records:
        writer.writerow([_cell(record[column]) for column in columns])
    return "﻿" + buffer.getvalue()
