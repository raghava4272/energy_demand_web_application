"""Backend-only meter-history ingestion and readiness routes."""

from fastapi import APIRouter, HTTPException

from ...core.errors import MeterHistoryError, MeterHistoryNotFoundError
from ...schemas.meter_history import (
    MeterHistoryReplaceRequest,
    MeterHistoryStatusResponse,
)
from ...services.meter_history import MeterReading, meter_history_store


router = APIRouter(prefix="/api/meter-history", tags=["meter history"])


def _response(status) -> MeterHistoryStatusResponse:
    return MeterHistoryStatusResponse(**status.__dict__)


@router.put(
    "/{building_id}",
    response_model=MeterHistoryStatusResponse,
    summary="Replace one building's runtime meter history",
)
def replace_meter_history(
    building_id: str,
    request: MeterHistoryReplaceRequest,
) -> MeterHistoryStatusResponse:
    """Store a validated, continuous hourly kWh series for this process."""

    readings = [
        MeterReading(
            timestamp=reading.timestamp,
            kwh=reading.electricity_consumption_kwh,
        )
        for reading in request.readings
    ]
    try:
        status = meter_history_store.replace(
            building_id=building_id,
            site_timezone=request.site_timezone,
            readings=readings,
        )
    except MeterHistoryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _response(status)


@router.get(
    "/{building_id}/status",
    response_model=MeterHistoryStatusResponse,
    summary="Read PatchTST history readiness for one building",
)
def meter_history_status(building_id: str) -> MeterHistoryStatusResponse:
    try:
        status = meter_history_store.status(building_id)
    except MeterHistoryNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MeterHistoryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _response(status)
