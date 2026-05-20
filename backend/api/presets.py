from fastapi import APIRouter

from backend.services.presets_service import get_presets


router = APIRouter(prefix="/api", tags=["presets"])


@router.get("/presets")
def presets() -> dict:
    return get_presets()
