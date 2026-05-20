from __future__ import annotations

import re

from fastapi import APIRouter, Response

from backend.services.models import MapRequest
from backend.services.svg_service import SvgService


router = APIRouter(prefix="/api", tags=["export"])
service = SvgService()


@router.post("/export")
def export_svg(request: MapRequest) -> Response:
    svg, _stats = service.export(request)
    name_source = request.settings.title or request.location.display_name or request.location.query or "mapgen-export"
    filename = re.sub(r"[^a-zA-Z0-9]+", "-", name_source.strip().lower()).strip("-") or "mapgen-export"
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="{filename}.svg"'},
    )
