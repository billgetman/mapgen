from __future__ import annotations

import html
import json
import math
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from backend.config import APP_NAME
from backend.render.styles import DETAIL_FACTORS, STYLE_PRESETS
from backend.services.models import MapRequest


@dataclass
class SvgStats:
    path_count: int = 0
    point_count: int = 0
    total_path_length: float = 0.0
    tiny_segment_count: int = 0

    def add_path(self, points: list[tuple[float, float]]) -> None:
        if len(points) < 2:
            return
        self.path_count += 1
        self.point_count += len(points)
        length = 0.0
        for start, end in zip(points, points[1:]):
            segment = math.dist(start, end)
            length += segment
            if segment < 1.5:
                self.tiny_segment_count += 1
        self.total_path_length += length


class SvgRenderer:
    def render(self, request: MapRequest, preview: bool = True) -> tuple[str, dict]:
        style = STYLE_PRESETS.get(request.style, STYLE_PRESETS["pen_plotter"])
        detail = DETAIL_FACTORS.get(request.settings.detail, DETAIL_FACTORS["medium"])
        width_in, height_in = self._physical_size(request)
        canvas_w = 1000
        canvas_h = max(1, int(canvas_w * (height_in / width_in)))
        margin_px = self._margin_px(request, canvas_w, width_in)
        bbox = request.bbox or request.location.bounding_box or self._default_bbox(request)
        seed = self._seed(request, bbox)
        rng = random.Random(seed)
        stats = SvgStats()
        warnings = self._base_warnings(request, detail)
        source_notes = self._source_notes(request)
        title = request.settings.title or request.location.display_name or request.location.query or "Untitled map"

        body: list[str] = []
        metadata = {
            "generator": APP_NAME,
            "generated": datetime.now(timezone.utc).isoformat(),
            "map_type": request.map_type,
            "style": request.style,
            "settings": request.settings.model_dump(),
            "data_sources": source_notes,
            "license_notes": [
                "Procedural fallback linework is generated locally for MVP preview.",
                "Use configured USGS, Natural Earth, and OpenStreetMap fetchers for real data exports.",
            ],
        }

        body.append(f"<metadata>{html.escape(json.dumps(metadata, sort_keys=True))}</metadata>")
        body.append('<g id="svg-root">')
        background = "none" if request.settings.transparent_background else style["background"]
        if background != "none":
            body.append(f'<g id="background"><rect width="{canvas_w}" height="{canvas_h}" fill="{background}"/></g>')
        if request.settings.include_frame:
            body.append(self._frame(canvas_w, canvas_h, margin_px, style))

        if request.map_type in {"topo", "hybrid"}:
            body.extend(self._contours(canvas_w, canvas_h, margin_px, request, style, detail, rng, stats))

        if request.map_type in {"water", "hybrid"} or self._water_enabled(request):
            body.extend(self._water(canvas_w, canvas_h, margin_px, request, style, detail, rng, stats))

        if request.map_type in {"streets", "hybrid"} or self._roads_enabled(request):
            body.extend(self._roads(canvas_w, canvas_h, margin_px, request, style, detail, rng, stats))

        if request.settings.include_title:
            body.append(self._title(title, canvas_w, canvas_h, margin_px, style))

        if request.settings.include_coordinates and request.location.lat and request.location.lon:
            body.append(self._coordinates(request.location.lat, request.location.lon, canvas_w, canvas_h, margin_px, style))

        if request.settings.include_attribution:
            body.append(self._attribution(source_notes, canvas_w, canvas_h, margin_px, style, request.settings.visible_attribution))

        body.append("</g>")

        complexity = self._complexity(stats)
        warnings.extend(self._complexity_warnings(complexity, stats, request))
        stats_payload = {
            "path_count": stats.path_count,
            "point_count": stats.point_count,
            "total_path_length": round(stats.total_path_length, 1),
            "tiny_segment_count": stats.tiny_segment_count,
            "estimated_plot_complexity": complexity,
            "data_sources_used": source_notes,
            "warnings": warnings,
            "bbox": bbox,
            "physical_size": {"width": width_in, "height": height_in, "units": "in"},
            "preview": preview,
        }

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_in}in" height="{height_in}in" '
            f'viewBox="0 0 {canvas_w} {canvas_h}" role="img" aria-label="{html.escape(title)}">\n'
            + "\n".join(body)
            + "\n</svg>\n"
        )
        return svg, stats_payload

    def _physical_size(self, request: MapRequest) -> tuple[float, float]:
        width = request.size.width
        height = request.size.height
        if request.size.units == "mm":
            width /= 25.4
            height /= 25.4
        if request.orientation == "landscape" and height > width:
            width, height = height, width
        elif request.orientation == "portrait" and width > height:
            width, height = height, width
        elif request.orientation == "square":
            side = min(width, height)
            width = side
            height = side
        return width, height

    def _margin_px(self, request: MapRequest, canvas_w: int, width_in: float) -> float:
        margin_in = request.settings.margin
        if request.size.units == "mm":
            margin_in = margin_in / 25.4
        return max(8, margin_in / width_in * canvas_w)

    def _default_bbox(self, request: MapRequest) -> list[float]:
        lat = request.location.lat or 42.4376
        lon = request.location.lon or -71.7606
        return [lat - 0.08, lat + 0.08, lon - 0.1, lon + 0.1]

    def _seed(self, request: MapRequest, bbox: list[float]) -> int:
        text = f"{request.location.display_name or request.location.query}-{bbox}-{request.map_type}-{request.style}"
        return sum((index + 1) * ord(char) for index, char in enumerate(text))

    def _base_warnings(self, request: MapRequest, detail: dict) -> list[str]:
        warnings = [
            "MVP renderer uses deterministic procedural geometry until live GIS data fetchers are configured."
        ]
        if detail.get("warning"):
            warnings.append(detail["warning"])
        if request.map_type in {"streets", "hybrid"} or self._roads_enabled(request):
            warnings.append("OpenStreetMap-style road layers require attribution when real OSM data is used.")
        if request.settings.contour_interval <= 10 and request.map_type in {"topo", "hybrid"}:
            warnings.append("Dense contour intervals can create high path counts for pen plotting.")
        return warnings

    def _source_notes(self, request: MapRequest) -> list[str]:
        sources = []
        if request.map_type in {"topo", "hybrid"}:
            sources.append("Elevation: USGS National Map / 3DEP planned; MVP procedural contours")
        if request.map_type in {"water", "hybrid"}:
            sources.append("Water: Natural Earth / USGS hydrography planned; MVP procedural water")
        if request.map_type in {"streets", "hybrid"} or self._roads_enabled(request):
            sources.append("Streets: OpenStreetMap contributors")
        if not sources:
            sources.append("MVP procedural preview")
        return sources

    def _frame(self, width: int, height: int, margin: float, style: dict) -> str:
        inner_w = width - margin * 2
        inner_h = height - margin * 2
        return (
            '<g id="frame">'
            f'<rect x="{margin:.2f}" y="{margin:.2f}" width="{inner_w:.2f}" height="{inner_h:.2f}" '
            f'fill="none" stroke="{style["stroke"]}" stroke-width="{style["frame"]}" />'
            "</g>"
        )

    def _contours(
        self,
        width: int,
        height: int,
        margin: float,
        request: MapRequest,
        style: dict,
        detail: dict,
        rng: random.Random,
        stats: SvgStats,
    ) -> list[str]:
        line_count = max(8, int((34 if request.style != "minimal" else 18) * detail["paths"]))
        point_count = max(24, int(90 * detail["points"]))
        min_x, max_x = margin, width - margin
        min_y, max_y = margin, height - margin
        usable_h = max_y - min_y
        amplitude = usable_h * (0.018 + request.settings.smoothing * 0.018)
        spacing = usable_h / (line_count + 1)
        minor_paths: list[str] = []
        index_paths: list[str] = []
        for index in range(line_count):
            base_y = min_y + spacing * (index + 1)
            phase = rng.random() * math.tau
            drift = rng.uniform(-amplitude * 0.5, amplitude * 0.5)
            points: list[tuple[float, float]] = []
            for point_index in range(point_count):
                t = point_index / (point_count - 1)
                x = min_x + (max_x - min_x) * t
                y = (
                    base_y
                    + math.sin(t * math.tau * (1.15 + index * 0.035) + phase) * amplitude
                    + math.sin(t * math.tau * 3.0 + phase * 0.4) * amplitude * 0.42
                    + drift
                )
                if min_y <= y <= max_y:
                    points.append((x, y))
            if len(points) < 2:
                continue
            stats.add_path(points)
            path = self._polyline_path(points)
            if index % max(1, request.settings.index_every) == 0:
                index_paths.append(path)
            else:
                minor_paths.append(path)
        return [
            '<g id="contours-minor" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"],
                width=style["minor_contour"],
                paths="".join(f'<path d="{path}" />' for path in minor_paths),
            ),
            '<g id="contours-index" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"],
                width=style["index_contour"],
                paths="".join(f'<path d="{path}" />' for path in index_paths),
            ),
        ]

    def _water(
        self,
        width: int,
        height: int,
        margin: float,
        request: MapRequest,
        style: dict,
        detail: dict,
        rng: random.Random,
        stats: SvgStats,
    ) -> list[str]:
        min_x, max_x = margin, width - margin
        min_y, max_y = margin, height - margin
        points = []
        side = "right" if rng.random() > 0.35 else "left"
        coastline_points = max(36, int(110 * detail["points"]))
        for index in range(coastline_points):
            t = index / (coastline_points - 1)
            y = min_y + (max_y - min_y) * t
            wave = math.sin(t * math.tau * 2.0 + rng.random() * 0.05) * 34
            inlet = math.sin(t * math.tau * 6.0) * 12
            x_base = max_x - (max_x - min_x) * 0.18 if side == "right" else min_x + (max_x - min_x) * 0.18
            x = x_base + wave + inlet
            points.append((x, y))
        stats.add_path(points)
        outline = self._polyline_path(points)
        fill_path = ""
        if side == "right":
            fill_points = points + [(max_x, max_y), (max_x, min_y), points[0]]
        else:
            fill_points = points + [(min_x, max_y), (min_x, min_y), points[0]]
        if not request.settings.water_outline_only and style["fills"]:
            fill_path = f'<path d="{self._polyline_path(fill_points)} Z" fill="#d9eef2" stroke="none" />'

        lake_paths = []
        if request.settings.include_lakes:
            for lake_index in range(max(1, int(4 * detail["paths"]))):
                cx = rng.uniform(min_x + 120, max_x - 120)
                cy = rng.uniform(min_y + 140, max_y - 140)
                rx = rng.uniform(24, 68)
                ry = rng.uniform(14, 46)
                lake = self._blob(cx, cy, rx, ry, 24, rng)
                stats.add_path(lake)
                lake_paths.append(f'<path d="{self._polyline_path(lake)} Z" />')

        river_paths = []
        if request.settings.include_rivers:
            for river_index in range(max(1, int(2 * detail["paths"]))):
                start_y = rng.uniform(min_y + 60, max_y - 60)
                river = []
                for point_index in range(max(24, int(60 * detail["points"]))):
                    t = point_index / max(1, int(60 * detail["points"]) - 1)
                    x = min_x + (max_x - min_x) * t
                    y = start_y + math.sin(t * math.tau * 2 + river_index) * 48 + math.sin(t * math.tau * 5) * 13
                    if min_y <= y <= max_y:
                        river.append((x, y))
                stats.add_path(river)
                river_paths.append(f'<path d="{self._polyline_path(river)}" />')

        return [
            '<g id="water-fill">{fill}</g>'.format(fill=fill_path),
            '<g id="water-outline" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"><path d="{outline}" />{lakes}{rivers}</g>'.format(
                stroke=style["stroke"],
                width=style["water"],
                outline=outline,
                lakes="".join(lake_paths),
                rivers="".join(river_paths),
            ),
        ]

    def _roads(
        self,
        width: int,
        height: int,
        margin: float,
        request: MapRequest,
        style: dict,
        detail: dict,
        rng: random.Random,
        stats: SvgStats,
    ) -> list[str]:
        min_x, max_x = margin, width - margin
        min_y, max_y = margin, height - margin
        major_count = max(2, int(5 * detail["paths"]))
        minor_multiplier = {"none": 0, "major": 0, "town": 1.0, "dense": 1.8, "all": 2.4}.get(
            request.settings.road_detail, 1.0
        )
        if request.map_type == "streets" and request.settings.road_detail == "none":
            minor_multiplier = 1.0
        minor_count = int(14 * detail["paths"] * minor_multiplier)

        major_paths = []
        for road_index in range(major_count):
            horizontal = road_index % 2 == 0
            points = self._road_path(min_x, max_x, min_y, max_y, horizontal, rng, int(34 * detail["points"]))
            stats.add_path(points)
            major_paths.append(f'<path d="{self._polyline_path(points)}" />')

        minor_paths = []
        for road_index in range(minor_count):
            horizontal = rng.random() > 0.45
            points = self._road_path(min_x, max_x, min_y, max_y, horizontal, rng, int(18 * detail["points"]))
            stats.add_path(points)
            minor_paths.append(f'<path d="{self._polyline_path(points)}" />')

        trail_paths = []
        if request.settings.include_trails:
            for trail_index in range(max(2, int(6 * detail["paths"]))):
                points = self._road_path(min_x, max_x, min_y, max_y, rng.random() > 0.5, rng, int(24 * detail["points"]))
                stats.add_path(points)
                trail_paths.append(f'<path d="{self._polyline_path(points)}" stroke-dasharray="4 5" />')

        rail_paths = []
        if request.settings.include_railroads:
            points = self._road_path(min_x, max_x, min_y, max_y, True, rng, int(44 * detail["points"]))
            stats.add_path(points)
            rail_paths.append(f'<path d="{self._polyline_path(points)}" stroke-dasharray="10 7" />')

        return [
            '<g id="roads-major" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"], width=style["road_major"], paths="".join(major_paths)
            ),
            '<g id="roads-minor" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"], width=style["road_minor"], paths="".join(minor_paths)
            ),
            '<g id="paths-trails" fill="none" stroke="{stroke}" stroke-width="0.45" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"], paths="".join(trail_paths)
            ),
            '<g id="railroads" fill="none" stroke="{stroke}" stroke-width="0.55" stroke-linecap="round" stroke-linejoin="round">{paths}</g>'.format(
                stroke=style["stroke"], paths="".join(rail_paths)
            ),
        ]

    def _road_path(
        self,
        min_x: float,
        max_x: float,
        min_y: float,
        max_y: float,
        horizontal: bool,
        rng: random.Random,
        point_count: int,
    ) -> list[tuple[float, float]]:
        point_count = max(6, point_count)
        base = rng.uniform(min_y, max_y) if horizontal else rng.uniform(min_x, max_x)
        points = []
        for index in range(point_count):
            t = index / (point_count - 1)
            offset = math.sin(t * math.tau * rng.uniform(0.7, 1.4) + rng.random()) * rng.uniform(10, 34)
            if horizontal:
                points.append((min_x + (max_x - min_x) * t, min(max_y, max(min_y, base + offset))))
            else:
                points.append((min(max_x, max(min_x, base + offset)), min_y + (max_y - min_y) * t))
        return points

    def _blob(
        self, cx: float, cy: float, rx: float, ry: float, point_count: int, rng: random.Random
    ) -> list[tuple[float, float]]:
        points = []
        for index in range(point_count):
            angle = (index / point_count) * math.tau
            wobble = 0.78 + rng.random() * 0.42
            points.append((cx + math.cos(angle) * rx * wobble, cy + math.sin(angle) * ry * wobble))
        points.append(points[0])
        return points

    def _title(self, title: str, width: int, height: int, margin: float, style: dict) -> str:
        return (
            f'<g id="labels"><text x="{width / 2:.2f}" y="{margin * 0.62:.2f}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="24" fill="{style["stroke"]}">{html.escape(title)}</text></g>'
        )

    def _coordinates(self, lat: float, lon: float, width: int, height: int, margin: float, style: dict) -> str:
        label = f"{lat:.4f}, {lon:.4f}"
        return (
            f'<g id="coordinates"><text x="{width / 2:.2f}" y="{height - margin * 0.42:.2f}" text-anchor="middle" '
            f'font-family="Arial, sans-serif" font-size="12" fill="{style["stroke"]}">{html.escape(label)}</text></g>'
        )

    def _attribution(self, sources: Iterable[str], width: int, height: int, margin: float, style: dict, visible: bool) -> str:
        text = " | ".join(sources)
        visible_text = ""
        if visible:
            visible_text = (
                f'<text x="{width - margin:.2f}" y="{height - margin * 0.35:.2f}" text-anchor="end" '
                f'font-family="Arial, sans-serif" font-size="9" fill="{style["stroke"]}">{html.escape(text)}</text>'
            )
        return f'<g id="attribution"><desc>{html.escape(text)}</desc>{visible_text}</g>'

    def _polyline_path(self, points: list[tuple[float, float]]) -> str:
        if not points:
            return ""
        first = points[0]
        chunks = [f"M {first[0]:.2f} {first[1]:.2f}"]
        chunks.extend(f"L {x:.2f} {y:.2f}" for x, y in points[1:])
        return " ".join(chunks)

    def _water_enabled(self, request: MapRequest) -> bool:
        return request.settings.include_coastline and request.map_type == "water"

    def _roads_enabled(self, request: MapRequest) -> bool:
        return request.settings.road_detail != "none"

    def _complexity(self, stats: SvgStats) -> str:
        score = stats.path_count * 5 + stats.point_count * 0.25 + stats.tiny_segment_count * 0.5
        if score < 550:
            return "Low"
        if score < 1500:
            return "Medium"
        if score < 3200:
            return "High"
        return "Extreme"

    def _complexity_warnings(self, complexity: str, stats: SvgStats, request: MapRequest) -> list[str]:
        warnings = []
        if complexity in {"High", "Extreme"}:
            warnings.append("This SVG has a high path/point count and may be slow in Silhouette Studio.")
        if stats.path_count > 400:
            warnings.append("Consider Low detail or a larger contour interval to reduce path count.")
        return warnings
