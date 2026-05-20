from __future__ import annotations

from backend.render.map_renderer import MapRenderer
from backend.services.models import MapRequest


class SvgService:
    def __init__(self) -> None:
        self.renderer = MapRenderer()

    def preview(self, request: MapRequest) -> tuple[str, dict]:
        return self.renderer.render(request, preview=True)

    def export(self, request: MapRequest) -> tuple[str, dict]:
        return self.renderer.render(request, preview=False)
