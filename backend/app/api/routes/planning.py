"""Compatibility route for the retired planning forecast endpoint."""

from fastapi import APIRouter, HTTPException

from ...schemas.planning import PredictRequest


router = APIRouter(tags=["compatibility"])

RETIRED_PLANNING_DETAIL = (
    "The Model A planning pipeline has been retired. "
    "Use /api/forecast/live or /api/forecast/monthly."
)


@router.post(
    "/predict",
    deprecated=True,
    summary="Retired planning forecast compatibility endpoint",
    responses={
        410: {
            "description": (
                "The legacy planning model is not packaged or loaded. "
                "Use one of the BTX forecast endpoints."
            )
        }
    },
)
def predict(_request: PredictRequest):
    """Keep the old request contract visible without loading a retired model."""
    raise HTTPException(status_code=410, detail=RETIRED_PLANNING_DETAIL)
