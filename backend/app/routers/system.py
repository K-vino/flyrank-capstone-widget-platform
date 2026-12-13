from fastapi import APIRouter, Depends, HTTPException, status

from app.config import get_settings
from app.dependencies import get_current_user
from app.middleware.rate_limiter import rate_limiter
from app.models import User
from app.schemas import ProviderToggleRequest
from app.services.geo_service import runtime_provider_state

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/providers")
def get_provider_status(current_user: User = Depends(get_current_user)):
    return {
        "geo_provider_a_mode": runtime_provider_state.geo_provider_a_mode,
        "geo_provider_b_mode": runtime_provider_state.geo_provider_b_mode,
        "email_mode": runtime_provider_state.email_mode,
        "test_controls_enabled": get_settings().ENABLE_TEST_CONTROLS,
    }


@router.post("/providers")
def update_provider_status(
    payload: ProviderToggleRequest,
    current_user: User = Depends(get_current_user),
):
    if not get_settings().ENABLE_TEST_CONTROLS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Runtime provider controls are disabled in this environment",
        )
    if payload.geo_provider_a_mode is not None:
        runtime_provider_state.geo_provider_a_mode = payload.geo_provider_a_mode
    if payload.geo_provider_b_mode is not None:
        runtime_provider_state.geo_provider_b_mode = payload.geo_provider_b_mode
    if payload.email_mode is not None:
        runtime_provider_state.email_mode = payload.email_mode

    return {
        "geo_provider_a_mode": runtime_provider_state.geo_provider_a_mode,
        "geo_provider_b_mode": runtime_provider_state.geo_provider_b_mode,
        "email_mode": runtime_provider_state.email_mode,
    }


@router.post("/rate-limit/reset")
def reset_rate_limit(current_user: User = Depends(get_current_user)):
    if not get_settings().ENABLE_TEST_CONTROLS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Runtime test controls are disabled",
        )
    rate_limiter.reset()
    return {"status": "reset"}
