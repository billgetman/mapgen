from fastapi import APIRouter

from backend.services.geocoding_service import GeocodingService
from backend.services.models import GeocodeRequest, GeocodeResult


router = APIRouter(prefix="/api", tags=["geocode"])
service = GeocodingService()


@router.post("/geocode", response_model=GeocodeResult)
async def geocode(request: GeocodeRequest) -> GeocodeResult:
    return await service.geocode(request.query)
