"""CSV export: format, content and reproduction of the comparison statistics."""

import csv
import io
import math
import statistics

import pytest
from fastapi.testclient import TestClient

from app import db as database
from app.main import app
from app.services.export import TDS_READING_COLUMNS, TRIAL_COLUMNS


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.init_db()
    with TestClient(app) as test_client:
        yield test_client


def steps(first_pour_temp):
    return [
        {"step_type": "pour", "start_s": 0, "water_g": 30, "kettle_temp_c": first_pour_temp},
        {"step_type": "pour", "start_s": 120, "water_g": 220, "kettle_temp_c": 93},
    ]


# (condition, TDS readings, followed_plan, sensory)
BREWS = [
    ("A", [1.30, 1.32], True, {"overall_score": 6, "blinded": True}),
    ("B", [1.40], True, {"overall_score": 7, "acidity": 4, "blinded": False}),
    ("A", [1.34, 1.34, 1.36], True, None),
    ("B", [1.44, 1.46], False, {"overall_score": 8, "blinded": True}),
]


@pytest.fixture
def experiment(client):
    equipment = client.post(
        "/equipment-sets",
        json={
            "name": "Set",
            "filter_label": "Paper",
            "brewer_label": "V60",
            "grinder_label": "Grinder",
            "grind_setting_unit": "click",
            "note": None,
        },
    ).json()
    created = client.post(
        "/experiments",
        json={
            "title": "Bloom temperature",
            "hypothesis": "h",
            "changed_variable": "c",
            "bean_label": "Ethiopia",
            "roast_date": "2026-10-28",
            "equipment_set_id": equipment["id"],
            "extraction_style": "percolation",
            "planned_trials_per_condition": 3,
            "conditions": [
                {"label": "A", "name": "50 C", "dose_g": 15, "grind_setting_value": 20, "steps": steps(50)},
                {"label": "B", "name": "93 C", "dose_g": 15, "grind_setting_value": 20, "steps": steps(93)},
            ],
        },
    ).json()
    condition_ids = {c["label"]: c["id"] for c in created["conditions"]}
    trial_ids = []
    for hour, (label, readings, followed, sensory) in enumerate(BREWS):
        response = client.post(
            f"/conditions/{condition_ids[label]}/trials",
            json={
                "brewed_at": f"2026-11-05T{8 + hour:02d}:00:00+09:00",
                "dose_g_actual": 15.0,
                "beverage_mass_g": 212,
                "brew_time_s": 200,
                "followed_plan": followed,
                "deviation_note": None if followed else 'spilled, "a bit"\nthen stopped',
                "tds_readings": [
                    {"tds_pct": value, "sample_temp_c": 25 if index == 0 else None}
                    for index, value in enumerate(readings)
                ],
                "sensory": sensory,
            },
        )
        assert response.status_code == 201
        trial_ids.append(response.json()["id"])
    return {"id": created["id"], "trial_ids": trial_ids}


def read_csv(response):
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    text = response.content.decode("utf-8")
    assert text.startswith("﻿")  # BOM, so that spreadsheet apps detect UTF-8
    assert "\r\n" in text
    return list(csv.DictReader(io.StringIO(text.removeprefix("﻿"), newline="")))


def test_trials_csv_has_one_row_per_trial_in_brewing_order(client, experiment):
    response = client.get(f"/experiments/{experiment['id']}/export/trials.csv")
    rows = read_csv(response)

    assert response.headers["content-disposition"] == (
        f'attachment; filename="experiment-{experiment["id"]}-trials.csv"'
    )
    assert list(rows[0]) == list(TRIAL_COLUMNS)
    assert [int(row["trial_id"]) for row in rows] == experiment["trial_ids"]
    assert [row["condition_label"] for row in rows] == ["A", "B", "A", "B"]
    assert [row["trial_no"] for row in rows] == ["1", "1", "2", "2"]


def test_trials_csv_values(client, experiment):
    first, second, third, fourth = read_csv(client.get(f"/experiments/{experiment['id']}/export/trials.csv"))

    assert first["brewed_at"] == "2026-11-04T23:00:00+00:00"  # 08:00 +09:00 in UTC
    assert first["dose_g_actual"] == "15.0"
    assert first["tds_reading_count"] == "2"
    assert first["tds_mean_pct"] == "1.31"
    # EY = 1.31 * 212 / 15, rounded to 4 decimals
    assert first["ey_pct"] == str(round(1.31 * 212 / 15, 4)) == "18.5147"
    assert first["ey_method"] == "BEVERAGE_MASS_V1"
    assert first["days_since_roast"] == "8"
    assert (first["followed_plan"], first["excluded"]) == ("true", "false")
    assert (first["overall_score"], first["acidity"], first["blinded"]) == ("6", "", "true")

    assert (second["acidity"], second["blinded"]) == ("4", "false")
    assert third["tds_mean_pct"] == str(round((1.34 + 1.34 + 1.36) / 3, 4))
    # No sensory evaluation: every sensory cell is empty, blinded included.
    assert all(third[name] == "" for name in ("overall_score", "acidity", "blinded", "sensory_note"))
    # Deviated trials are exported with their flag and note; quoting keeps the
    # comma, the quotes and the newline inside one cell.
    assert fourth["followed_plan"] == "false"
    assert fourth["deviation_note"] == 'spilled, "a bit"\nthen stopped'


def test_excluded_trials_are_exported_with_their_flag(client, experiment):
    trial_id = experiment["trial_ids"][0]
    assert (
        client.patch(f"/trials/{trial_id}", json={"excluded": True, "exclusion_reason": "wrong grinder"}).status_code
        == 200
    )

    rows = read_csv(client.get(f"/experiments/{experiment['id']}/export/trials.csv"))

    assert len(rows) == 4
    assert (rows[0]["excluded"], rows[0]["exclusion_reason"]) == ("true", "wrong grinder")


def test_tds_readings_csv_has_one_row_per_reading(client, experiment):
    response = client.get(f"/experiments/{experiment['id']}/export/tds-readings.csv")
    rows = read_csv(response)

    assert response.headers["content-disposition"] == (
        f'attachment; filename="experiment-{experiment["id"]}-tds-readings.csv"'
    )
    assert list(rows[0]) == list(TDS_READING_COLUMNS)
    assert len(rows) == 2 + 1 + 3 + 2
    assert [int(row["trial_id"]) for row in rows[:3]] == [experiment["trial_ids"][0]] * 2 + [experiment["trial_ids"][1]]
    assert [float(row["tds_pct"]) for row in rows[:2]] == [1.30, 1.32]
    assert (rows[0]["sample_temp_c"], rows[1]["sample_temp_c"]) == ("25.0", "")


def pooled_sd(groups):
    usable = [group for group in groups if len(group) >= 2]
    degrees_of_freedom = sum(len(group) - 1 for group in usable)
    if degrees_of_freedom == 0:
        return None
    return math.sqrt(sum((len(group) - 1) * statistics.stdev(group) ** 2 for group in usable) / degrees_of_freedom)


@pytest.mark.parametrize("include_deviated", [False, True])
def test_comparison_statistics_can_be_recomputed_from_the_csv_files(client, experiment, include_deviated):
    trials = read_csv(client.get(f"/experiments/{experiment['id']}/export/trials.csv"))
    readings = read_csv(client.get(f"/experiments/{experiment['id']}/export/tds-readings.csv"))
    comparison = client.get(
        f"/experiments/{experiment['id']}/comparison", params={"include_deviated": include_deviated}
    ).json()

    for label in ("A", "B"):
        included = [
            row
            for row in trials
            if row["condition_label"] == label
            and row["excluded"] == "false"
            and (include_deviated or row["followed_plan"] == "true")
        ]
        groups = [[float(r["tds_pct"]) for r in readings if r["trial_id"] == row["trial_id"]] for row in included]
        means = [float(row["tds_mean_pct"]) for row in included if row["tds_mean_pct"]]
        variability = comparison["tds_variability"][label]

        expected_pooled = pooled_sd(groups)
        if expected_pooled is None:
            assert variability["measurement_sd"]["value"] is None
        else:
            assert variability["measurement_sd"]["value"] == pytest.approx(expected_pooled)
        # tds_mean_pct is rounded to 4 decimals in the CSV
        tds = next(c for c in comparison["conditions"] if c["label"] == label)["metrics"]["tds_pct"]
        assert tds["mean"] == pytest.approx(statistics.mean(means), abs=1e-4)


def test_export_of_a_missing_experiment_is_404(client):
    assert client.get("/experiments/999/export/trials.csv").status_code == 404
    assert client.get("/experiments/999/export/tds-readings.csv").status_code == 404


def test_export_of_an_experiment_without_trials_has_only_headers(client, experiment):
    other = client.post(
        "/experiments",
        json={
            "title": "empty",
            "hypothesis": "h",
            "changed_variable": "c",
            "bean_label": "b",
            "equipment_set_id": 1,
            "extraction_style": "percolation",
            "planned_trials_per_condition": 3,
            "conditions": [
                {"label": "A", "name": "a", "dose_g": 15, "steps": steps(50)},
                {"label": "B", "name": "b", "dose_g": 15, "steps": steps(93)},
            ],
        },
    )
    assert other.status_code == 201

    for name, columns in (("trials.csv", TRIAL_COLUMNS), ("tds-readings.csv", TDS_READING_COLUMNS)):
        response = client.get(f"/experiments/{other.json()['id']}/export/{name}")
        assert response.status_code == 200
        assert response.content.decode("utf-8") == "﻿" + ",".join(columns) + "\r\n"
