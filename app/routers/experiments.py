from fastapi import APIRouter, Response

from app.schemas.experiments import (
    ConditionRead,
    ConditionUpdate,
    ExperimentCreate,
    ExperimentListItem,
    ExperimentRead,
    ExperimentUpdate,
    ProtocolIn,
)
from app.schemas.comparison import ComparisonRead
from app.services import comparison as comparison_service
from app.services import experiments as service
from app.services import export as export_service

router = APIRouter(tags=["experiments"])


@router.post("/experiments", status_code=201)
def create_experiment(data: ExperimentCreate) -> ExperimentRead:
    return service.create(data)


@router.get("/experiments")
def list_experiments() -> list[ExperimentListItem]:
    return service.list_all()


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: int) -> ExperimentRead:
    return service.get(experiment_id)


@router.get("/experiments/{experiment_id}/comparison")
def compare_conditions(experiment_id: int, include_deviated: bool = False) -> ComparisonRead:
    """Descriptive comparison of A and B. Excluded trials never count;
    deviated trials count only with include_deviated=true."""
    return comparison_service.get(experiment_id, include_deviated)


CSV_RESPONSE = {200: {"content": {"text/csv": {}}, "description": "CSV (UTF-8 with BOM, CRLF)"}}


def _csv_response(body: str, filename: str) -> Response:
    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/experiments/{experiment_id}/export/trials.csv", response_class=Response, responses=CSV_RESPONSE)
def export_trials(experiment_id: int) -> Response:
    """One row per trial, excluded and deviated trials included (with their flags)."""
    return _csv_response(export_service.trials_csv(experiment_id), f"experiment-{experiment_id}-trials.csv")


@router.get(
    "/experiments/{experiment_id}/export/tds-readings.csv", response_class=Response, responses=CSV_RESPONSE
)
def export_tds_readings(experiment_id: int) -> Response:
    """One row per TDS reading; join to trials.csv on trial_id."""
    return _csv_response(
        export_service.tds_readings_csv(experiment_id), f"experiment-{experiment_id}-tds-readings.csv"
    )


@router.patch("/experiments/{experiment_id}")
def update_experiment(experiment_id: int, data: ExperimentUpdate) -> ExperimentRead:
    return service.update(experiment_id, data)


@router.delete("/experiments/{experiment_id}", status_code=204)
def delete_experiment(experiment_id: int) -> Response:
    service.delete(experiment_id)
    return Response(status_code=204)


@router.patch("/conditions/{condition_id}")
def update_condition(condition_id: int, data: ConditionUpdate) -> ConditionRead:
    return service.update_condition(condition_id, data)


@router.put("/conditions/{condition_id}/protocol")
def replace_protocol(condition_id: int, data: ProtocolIn) -> ConditionRead:
    return service.replace_protocol(condition_id, data)
