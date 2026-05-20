from fastapi import APIRouter

from backend.services.models import MapRequest, PreviewResponse
from backend.services.svg_service import SvgService


router = APIRouter(prefix="/api", tags=["preview"])
service = SvgService()


@router.post("/preview", response_model=PreviewResponse)
def preview(request: MapRequest) -> PreviewResponse:
    svg, stats = service.preview(request)
    return PreviewResponse(preview_svg=svg, stats=stats)
