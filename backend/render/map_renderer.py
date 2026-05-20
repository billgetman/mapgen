from __future__ import annotations

import html
import json
import math
import os
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from backend.config import APP_NAME
from backend.processing.contours import contour_grid, synthetic_dem
from backend.processing.geometry import Path, Viewport, cleanup_paths, complexity_label, path_length, project_lonlat_paths
from backend.render.styles import DETAIL_FACTORS, STYLE_PRESETS
from backend.services.contour_service import ContourService
from backend.services.models import MapRequest
from backend.services.osm_service import OsmFeature, OsmService


@dataclass
class SvgStats:
    path_count: int = 0
    point_count: int = 0
    total_path_length: float = 0.0
    tiny_segment_count: int = 0

    def add_paths(self, paths: Iterable[Path]) -> None:
        for path in paths:
            self.add_path(path)

    def add_path(self, points: Path) -> None:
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


class MapRenderer:
    def __init__(self) -> None:
        self.contour_service = ContourService()
        self.osm_service = OsmService()

    def render(self, request: MapRequest, preview: bool = True) -> tuple[str, dict]:
        style = STYLE_PRESETS.get(request.style, STYLE_PRESETS["pen_plotter"])
        detail = DETAIL_FACTORS.get(request.settings.detail, DETAIL_FACTORS["medium"])
        width_in, height_in = self._physical_size(request)
        canvas_w = 1000
        canvas_h = max(1, int(canvas_w * (height_in / width_in)))
        margin_px = self._margin_px(request, canvas_w, width_in)
        viewport = Viewport(canvas_w, canvas_h, margin_px)
        bbox = request.bbox or request.location.bounding_box or self._default_bbox(request)
        title = request.settings.title or request.location.display_name or request.location.query or "Untitled map"
        stats = SvgStats()
        warnings: list[str] = []
        sources: list[str] = []
        body: list[str] = []

        body.append('<g id="svg-root">')
        background = "none" if request.settings.transparent_background else style["background"]
        if background != "none":
            body.append(f'<g id="background"><rect width="{canvas_w}" height="{canvas_h}" fill="{background}"/></g>')
        if request.settings.include_frame:
            body.append(self._frame(canvas_w, canvas_h, margin_px, style))

        if request.map_type in {"topo", "hybrid"}:
            groups, group_sources, group_warnings = self._render_contours(request, bbox, viewport, style, detail, stats, preview)
            body.extend(groups)
            sources.extend(group_sources)
            warnings.extend(group_warnings)

        if request.map_type in {"water", "hybrid"}:
            groups, group_sources, group_warnings = self._render_water(request, bbox, viewport, style, detail, stats)
            body.extend(groups)
            sources.extend(group_sources)
            warnings.extend(group_warnings)

        if request.map_type in {"streets", "hybrid"} or self._roads_enabled(request):
            groups, group_sources, group_warnings = self._render_roads(request, bbox, viewport, style, detail, stats)
            body.extend(groups)
            sources.extend(group_sources)
            warnings.extend(group_warnings)

        if request.settings.include_title:
            body.append(self._title(title, canvas_w, canvas_h, margin_px, style))
        if request.settings.include_coordinates and request.location.lat and request.location.lon:
            body.append(self._coordinates(request.location.lat, request.location.lon, canvas_w, canvas_h, margin_px, style))

        sources = unique_sources(sources) or ["Generated procedural preview data"]
        if request.settings.include_attribution:
            body.append(self._attribution(sources, canvas_w, canvas_h, margin_px, style, request.settings.visible_attribution))
        body.append("</g>")

        complexity = complexity_label(stats.path_count, stats.point_count, stats.tiny_segment_count)
        warnings.extend(self._base_warnings(request, detail, complexity, stats, sources))
        metadata = self._metadata(request, sources)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_in}in" height="{height_in}in" '
            f'viewBox="0 0 {canvas_w} {canvas_h}" role="img" aria-label="{html.escape(title)}">\n'
            f"<metadata>{html.escape(json.dumps(metadata, sort_keys=True))}</metadata>\n"
            + "\n".join(body)
            + "\n</svg>\n"
        )
        stats_payload = {
            "path_count": stats.path_count,
            "point_count": stats.point_count,
            "total_path_length": round(stats.total_path_length, 1),
            "tiny_segment_count": stats.tiny_segment_count,
            "estimated_plot_complexity": complexity,
            "data_sources_used": sources,
            "warnings": unique_sources(warnings),
            "bbox": bbox,
            "physical_size": {"width": width_in, "height": height_in, "units": "in"},
            "preview": preview,
        }
        return svg, stats_payload

    def _render_contours(
        self,
        request: MapRequest,
        bbox: list[float],
        viewport: Viewport,
        style: dict,
        detail: dict,
        stats: SvgStats,
        preview: bool,
    ) -> tuple[list[str], list[str], list[str]]:
        path_limit = self._path_limit(request, preview)
        min_length = self._min_path_length_px(request, viewport.width)
        sources: list[str] = []
        warnings: list[str] = []
        minor_paths: list[Path] = []
        index_paths: list[Path] = []

        if self._live_data_enabled():
            result = self.contour_service.fetch(bbox, max_features=path_limit)
            sources.extend(result.sources)
            warnings.extend(result.warnings)
            if result.minor or result.index:
                minor_paths = self._project_and_clean(
                    [line.coordinates for line in result.minor],
                    bbox,
                    viewport,
                    request,
                    min_length,
                    path_limit,
                )
                index_paths = self._project_and_clean(
                    [line.coordinates for line in result.index],
                    bbox,
                    viewport,
                    request,
                    min_length,
                    max(20, path_limit // 3),
                )

        if not minor_paths and not index_paths:
            seed = self._seed(request, bbox)
            grid_w = max(42, int(82 * detail["points"]))
            grid_h = max(52, int(grid_w * (viewport.height / viewport.width)))
            grid = synthetic_dem(grid_w, grid_h, seed)
            generated_minor, generated_index = contour_grid(
                grid,
                request.settings.contour_interval,
                request.settings.index_every,
                viewport.width - int(viewport.margin * 2),
                viewport.height - int(viewport.margin * 2),
            )
            minor_paths = offset_paths(generated_minor, viewport.margin, viewport.margin)
            index_paths = offset_paths(generated_index, viewport.margin, viewport.margin)
            minor_paths = cleanup_paths(
                minor_paths,
                simplification=request.settings.simplification,
                smoothing=request.settings.smoothing,
                min_length=min_length,
                path_limit=path_limit,
            )
            index_paths = cleanup_paths(
                index_paths,
                simplification=request.settings.simplification,
                smoothing=request.settings.smoothing,
                min_length=min_length,
                path_limit=max(20, path_limit // 3),
            )
            sources.append("Generated procedural contours")

        stats.add_paths(minor_paths)
        stats.add_paths(index_paths)
        return [
            self._path_group("contours-minor", minor_paths, style["stroke"], style["minor_contour"]),
            self._path_group("contours-index", index_paths, style["stroke"], style["index_contour"]),
        ], sources, warnings

    def _render_water(
        self,
        request: MapRequest,
        bbox: list[float],
        viewport: Viewport,
        style: dict,
        detail: dict,
        stats: SvgStats,
    ) -> tuple[list[str], list[str], list[str]]:
        sources: list[str] = []
        warnings: list[str] = []
        grouped: dict[str, list[Path]] = {"coastline": [], "lakes": [], "rivers": [], "ponds": []}
        path_limit = self._path_limit(request, preview=True)
        min_length = self._min_path_length_px(request, viewport.width)

        if self._live_data_enabled():
            result = self.osm_service.fetch_water(bbox)
            sources.extend(result.sources)
            warnings.extend(result.warnings)
            include = {
                "coastline": request.settings.include_coastline,
                "lakes": request.settings.include_lakes,
                "rivers": request.settings.include_rivers,
                "ponds": request.settings.include_ponds,
            }
            for group, features in result.water.items():
                if include.get(group, True):
                    grouped[group] = self._project_and_clean(
                        [feature.coordinates for feature in features],
                        bbox,
                        viewport,
                        request,
                        min_length,
                        max(20, path_limit // 2),
                    )

        if not any(grouped.values()):
            grouped = self._fallback_water(request, viewport, detail)
            sources.append("Generated procedural water")

        outline_parts: list[str] = []
        fill_parts: list[str] = []
        for group, paths in grouped.items():
            if not paths:
                continue
            stats.add_paths(paths)
            outline_parts.append(self._nested_path_group(group, paths))
            if group in {"lakes", "ponds"} and not request.settings.water_outline_only and style["fills"]:
                fill_parts.extend(f'<path d="{self._polyline_path(path)} Z" />' for path in paths if is_closed(path))

        fill = ""
        if fill_parts:
            fill = f'<g id="water-fill" fill="#d9eef2" stroke="none">{"".join(fill_parts)}</g>'
        else:
            fill = '<g id="water-fill"></g>'
        outline = (
            f'<g id="water-outline" fill="none" stroke="{style["stroke"]}" stroke-width="{style["water"]}" '
            f'stroke-linecap="round" stroke-linejoin="round">{"".join(outline_parts)}</g>'
        )
        return [fill, outline], sources, warnings

    def _render_roads(
        self,
        request: MapRequest,
        bbox: list[float],
        viewport: Viewport,
        style: dict,
        detail: dict,
        stats: SvgStats,
    ) -> tuple[list[str], list[str], list[str]]:
        sources: list[str] = []
        warnings: list[str] = []
        grouped: dict[str, list[Path]] = {
            "roads-major": [],
            "roads-secondary": [],
            "roads-residential": [],
            "paths-trails": [],
            "railroads": [],
        }
        road_detail = request.settings.road_detail
        if request.map_type == "streets" and road_detail == "none":
            road_detail = "town"
        enabled = road_groups_for(road_detail, request.settings.include_trails, request.settings.include_railroads)
        path_limit = self._path_limit(request, preview=True)
        min_length = self._min_path_length_px(request, viewport.width)

        if self._live_data_enabled():
            result = self.osm_service.fetch_roads(bbox)
            sources.extend(result.sources)
            warnings.extend(result.warnings)
            mapping = {
                "major": "roads-major",
                "secondary": "roads-secondary",
                "residential": "roads-residential",
                "trails": "paths-trails",
                "railroads": "railroads",
            }
            for source_group, target_group in mapping.items():
                if target_group not in enabled:
                    continue
                features = result.roads[source_group]
                grouped[target_group] = self._project_and_clean(
                    [feature.coordinates for feature in features],
                    bbox,
                    viewport,
                    request,
                    min_length,
                    max(20, path_limit // max(1, len(enabled))),
                )

        if not any(grouped.values()):
            grouped = self._fallback_roads(request, viewport, detail, enabled)
            sources.append("Generated procedural roads")

        stats.add_paths(path for paths in grouped.values() for path in paths)
        return [
            self._path_group("roads-major", grouped["roads-major"], style["stroke"], style["road_major"]),
            self._path_group("roads-secondary", grouped["roads-secondary"], style["stroke"], max(0.35, style["road_minor"] * 1.25)),
            self._path_group("roads-residential", grouped["roads-residential"], style["stroke"], style["road_minor"]),
            self._path_group("paths-trails", grouped["paths-trails"], style["stroke"], 0.45, dash="4 5"),
            self._path_group("railroads", grouped["railroads"], style["stroke"], 0.55, dash="10 7"),
        ], sources, warnings

    def _project_and_clean(
        self,
        raw_paths: Iterable[list[tuple[float, float]]],
        bbox: list[float],
        viewport: Viewport,
        request: MapRequest,
        min_length: float,
        path_limit: int,
    ) -> list[Path]:
        projected = [
            projected_path
            for path in raw_paths
            if len(path) >= 2
            for projected_path in project_lonlat_paths(path, bbox, viewport)
        ]
        return cleanup_paths(
            projected,
            simplification=request.settings.simplification,
            smoothing=request.settings.smoothing,
            min_length=min_length,
            path_limit=path_limit,
        )

    def _fallback_water(self, request: MapRequest, viewport: Viewport, detail: dict) -> dict[str, list[Path]]:
        rng = random.Random(self._seed(request, [viewport.width, viewport.height, viewport.margin, 7]))
        min_x, max_x = viewport.min_x, viewport.max_x
        min_y, max_y = viewport.min_y, viewport.max_y
        coastline: Path = []
        count = max(34, int(92 * detail["points"]))
        side = "right" if rng.random() > 0.35 else "left"
        for index in range(count):
            t = index / (count - 1)
            y = min_y + (max_y - min_y) * t
            x_base = max_x - (max_x - min_x) * 0.18 if side == "right" else min_x + (max_x - min_x) * 0.18
            x = x_base + math.sin(t * math.tau * 2.0) * 34 + math.sin(t * math.tau * 6.0) * 12
            coastline.append((x, y))
        lakes: list[Path] = []
        if request.settings.include_lakes:
            for _ in range(max(1, int(4 * detail["paths"]))):
                lakes.append(self._blob(rng.uniform(min_x + 120, max_x - 120), rng.uniform(min_y + 140, max_y - 140), rng))
        rivers: list[Path] = []
        if request.settings.include_rivers:
            for i in range(max(1, int(2 * detail["paths"]))):
                base = rng.uniform(min_y + 60, max_y - 60)
                river = []
                for point_index in range(42):
                    t = point_index / 41
                    river.append((min_x + (max_x - min_x) * t, base + math.sin(t * math.tau * 2 + i) * 48))
                rivers.append(river)
        return {"coastline": [coastline] if request.settings.include_coastline else [], "lakes": lakes, "rivers": rivers, "ponds": []}

    def _fallback_roads(self, request: MapRequest, viewport: Viewport, detail: dict, enabled: set[str]) -> dict[str, list[Path]]:
        rng = random.Random(self._seed(request, [viewport.width, viewport.height, viewport.margin, 13]))
        grouped = {"roads-major": [], "roads-secondary": [], "roads-residential": [], "paths-trails": [], "railroads": []}
        counts = {"roads-major": 5, "roads-secondary": 8, "roads-residential": 16, "paths-trails": 6, "railroads": 1}
        for group, count in counts.items():
            if group not in enabled:
                continue
            for i in range(max(1, int(count * detail["paths"]))):
                grouped[group].append(self._road_path(viewport, i % 2 == 0, rng, int(34 * detail["points"])))
        return grouped

    def _road_path(self, viewport: Viewport, horizontal: bool, rng: random.Random, point_count: int) -> Path:
        point_count = max(6, point_count)
        base = rng.uniform(viewport.min_y, viewport.max_y) if horizontal else rng.uniform(viewport.min_x, viewport.max_x)
        points: Path = []
        for index in range(point_count):
            t = index / (point_count - 1)
            offset = math.sin(t * math.tau * rng.uniform(0.7, 1.4) + rng.random()) * rng.uniform(10, 34)
            if horizontal:
                points.append((viewport.min_x + (viewport.max_x - viewport.min_x) * t, min(viewport.max_y, max(viewport.min_y, base + offset))))
            else:
                points.append((min(viewport.max_x, max(viewport.min_x, base + offset)), viewport.min_y + (viewport.max_y - viewport.min_y) * t))
        return points

    def _blob(self, cx: float, cy: float, rng: random.Random) -> Path:
        rx = rng.uniform(24, 68)
        ry = rng.uniform(14, 46)
        points: Path = []
        for index in range(24):
            angle = (index / 24) * math.tau
            wobble = 0.78 + rng.random() * 0.42
            points.append((cx + math.cos(angle) * rx * wobble, cy + math.sin(angle) * ry * wobble))
        points.append(points[0])
        return points

    def _path_group(self, layer_id: str, paths: list[Path], stroke: str, width: float, dash: str | None = None) -> str:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        return (
            f'<g id="{layer_id}" fill="none" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"{dash_attr}>'
            + "".join(f'<path d="{self._polyline_path(path)}" />' for path in paths)
            + "</g>"
        )

    def _nested_path_group(self, layer_id: str, paths: list[Path]) -> str:
        return f'<g id="{layer_id}">' + "".join(f'<path d="{self._polyline_path(path)}" />' for path in paths) + "</g>"

    def _frame(self, width: int, height: int, margin: float, style: dict) -> str:
        return (
            '<g id="frame">'
            f'<rect x="{margin:.2f}" y="{margin:.2f}" width="{width - margin * 2:.2f}" height="{height - margin * 2:.2f}" '
            f'fill="none" stroke="{style["stroke"]}" stroke-width="{style["frame"]}" />'
            "</g>"
        )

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

    def _polyline_path(self, points: Path) -> str:
        if not points:
            return ""
        first = points[0]
        chunks = [f"M {first[0]:.2f} {first[1]:.2f}"]
        chunks.extend(f"L {x:.2f} {y:.2f}" for x, y in points[1:])
        return " ".join(chunks)

    def _metadata(self, request: MapRequest, sources: list[str]) -> dict:
        license_notes = []
        if any("OpenStreetMap" in source for source in sources):
            license_notes.append("OpenStreetMap data is available under the Open Database License; preserve attribution.")
        if any("USGS" in source for source in sources):
            license_notes.append("USGS The National Map / 3DEP data is public domain unless otherwise noted by the source service.")
        if any("Generated procedural" in source for source in sources):
            license_notes.append("Generated fallback linework is procedural and not survey-grade geographic data.")
        return {
            "generator": APP_NAME,
            "generated": datetime.now(timezone.utc).isoformat(),
            "map_type": request.map_type,
            "style": request.style,
            "settings": request.settings.model_dump(),
            "data_sources": sources,
            "license_notes": license_notes,
        }

    def _base_warnings(self, request: MapRequest, detail: dict, complexity: str, stats: SvgStats, sources: list[str]) -> list[str]:
        warnings: list[str] = []
        if detail.get("warning"):
            warnings.append(detail["warning"])
        if not self._live_data_enabled():
            warnings.append("Live data fetching is disabled; using cached or generated fallback data.")
        if any("OpenStreetMap" in source for source in sources):
            warnings.append("OpenStreetMap data is used. Attribution should be included if exported or sold.")
        if request.settings.contour_interval <= 10 and request.map_type in {"topo", "hybrid"}:
            warnings.append("Dense contour intervals can create high path counts for pen plotting.")
        if complexity in {"High", "Extreme"}:
            warnings.append("This SVG has a high path/point count and may be slow in Silhouette Studio.")
        if stats.path_count > 400:
            warnings.append("Consider Low detail or a larger contour interval to reduce path count.")
        return warnings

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

    def _seed(self, request: MapRequest, bbox: list[float] | list[int | float]) -> int:
        text = f"{request.location.display_name or request.location.query}-{bbox}-{request.map_type}-{request.style}"
        return sum((index + 1) * ord(char) for index, char in enumerate(text))

    def _min_path_length_px(self, request: MapRequest, canvas_w: int) -> float:
        width_in, _height_in = self._physical_size(request)
        return max(1.0, request.settings.min_path_length * (canvas_w / width_in))

    def _path_limit(self, request: MapRequest, preview: bool) -> int:
        base = {"low": 180, "medium": 520, "high": 1100, "ultra": 1900}.get(request.settings.detail, 520)
        if preview:
            base = int(base * 0.8)
        return max(40, base)

    def _roads_enabled(self, request: MapRequest) -> bool:
        return request.settings.road_detail != "none"

    def _live_data_enabled(self) -> bool:
        return os.getenv("MAPGEN_DISABLE_LIVE_DATA", "").lower() not in {"1", "true", "yes"}


def road_groups_for(road_detail: str, include_trails: bool, include_railroads: bool) -> set[str]:
    if road_detail == "none":
        groups: set[str] = set()
    elif road_detail == "major":
        groups = {"roads-major"}
    elif road_detail == "town":
        groups = {"roads-major", "roads-secondary", "roads-residential"}
    else:
        groups = {"roads-major", "roads-secondary", "roads-residential"}
    if road_detail in {"dense", "all"} and include_trails:
        groups.add("paths-trails")
    if include_railroads:
        groups.add("railroads")
    return groups


def offset_paths(paths: list[Path], x_offset: float, y_offset: float) -> list[Path]:
    return [[(x + x_offset, y + y_offset) for x, y in path] for path in paths]


def is_closed(path: Path) -> bool:
    return len(path) > 3 and math.dist(path[0], path[-1]) < 2.0


def unique_sources(values: Iterable[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
