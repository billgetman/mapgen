from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import requests

from backend.cache.cache_manager import JsonCache
from backend.config import CACHE_DIR, DEFAULT_USER_AGENT


USGS_CONTOUR_URL = "https://carto.nationalmap.gov/arcgis/rest/services/contours/MapServer"
USGS_GEOMETRY_PRECISION = 5
USGS_MAX_ALLOWABLE_OFFSET_DIVISOR = 6000
USGS_MAX_INDEX_FEATURES_PER_LAYER = 60
USGS_MAX_FEATURES_PER_LAYER = 180


@dataclass
class ContourLine:
    coordinates: list[tuple[float, float]]
    elevation: float | None = None


@dataclass
class ContourFetchResult:
    index: list[ContourLine] = field(default_factory=list)
    minor: list[ContourLine] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    live: bool = False


class ContourService:
    def __init__(self) -> None:
        self.cache = JsonCache(CACHE_DIR / "dem")

    def fetch(self, bbox: list[float], max_features: int) -> ContourFetchResult:
        result = ContourFetchResult()
        index_layers, minor_layers = self._layer_plan(bbox)
        index_limit = min(USGS_MAX_INDEX_FEATURES_PER_LAYER, max(20, max_features // 3))
        try:
            result.index = self._fetch_layers(index_layers, bbox, max_features=index_limit)
        except Exception as exc:
            result.warnings.append(f"USGS index contours unavailable: {exc}.")

        remaining = max(20, max_features - len(result.index))
        try:
            result.minor = self._fetch_layers(minor_layers, bbox, max_features=remaining)
        except Exception as exc:
            result.warnings.append(f"USGS intermediate contours unavailable: {exc}.")

        if result.index or result.minor:
            result.live = True
            result.sources.append("Elevation contours: USGS The National Map / 3DEP")
            if len(result.index) + len(result.minor) >= max_features:
                result.warnings.append("USGS contour result was capped by the current detail/path limit.")
            return result

        if result.warnings:
            result.warnings.append("Using generated contour fallback.")
        else:
            result.warnings.append("No USGS contour lines were returned for this bbox. Using generated contour fallback.")
        return result

    def _layer_plan(self, bbox: list[float]) -> tuple[list[int], list[int]]:
        south, north, west, east = bbox
        span = max(abs(north - south), abs(east - west))
        if span <= 0.35:
            return [16], [18]
        if span <= 1.25:
            return [25], [26]
        return [11], [13]

    def _fetch_layers(self, layer_ids: list[int], bbox: list[float], max_features: int) -> list[ContourLine]:
        lines: list[ContourLine] = []
        for layer_id in layer_ids:
            if len(lines) >= max_features:
                break
            layer_lines = self._fetch_layer(layer_id, bbox, max_features - len(lines))
            lines.extend(layer_lines)
        return lines[:max_features]

    def _fetch_layer(self, layer_id: int, bbox: list[float], max_features: int) -> list[ContourLine]:
        record_count = min(USGS_MAX_FEATURES_PER_LAYER, max_features)
        geometry_offset = max_allowable_offset(bbox)
        cache_key = {
            "service": "usgs-contours-v4",
            "layer_id": layer_id,
            "bbox": [round(value, 6) for value in bbox],
            "record_count": record_count,
            "geometry_precision": USGS_GEOMETRY_PRECISION,
            "max_allowable_offset": geometry_offset,
        }
        cached = self.cache.get("contours", cache_key)
        if cached and cached.get("lines"):
            return [ContourLine(**item) for item in cached["lines"]]

        south, north, west, east = bbox
        params = {
            "f": "geojson",
            "where": "1=1",
            "geometry": f"{west},{south},{east},{north}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "outSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "*",
            "returnGeometry": "true",
            "resultRecordCount": str(record_count),
            "geometryPrecision": str(USGS_GEOMETRY_PRECISION),
            "maxAllowableOffset": f"{geometry_offset:.8f}",
        }
        response = requests.get(
            f"{USGS_CONTOUR_URL}/{layer_id}/query",
            params=params,
            headers={"User-Agent": DEFAULT_USER_AGENT},
            timeout=8,
        )
        response.raise_for_status()
        payload = response.json()
        lines = parse_contour_geojson(payload)[:max_features]
        if lines:
            self.cache.set("contours", cache_key, {"lines": [line.__dict__ for line in lines]})
        return lines


def parse_contour_geojson(payload: dict[str, Any]) -> list[ContourLine]:
    lines: list[ContourLine] = []
    for feature in payload.get("features", []):
        geometry = feature.get("geometry") or {}
        properties = feature.get("properties") or {}
        elevation = properties.get("contourelevation", properties.get("ContourElevation"))
        if geometry.get("type") == "LineString":
            coords = parse_line_coordinates(geometry.get("coordinates") or [])
            if len(coords) >= 2:
                lines.append(ContourLine(coords, elevation=elevation))
        elif geometry.get("type") == "MultiLineString":
            for part in geometry.get("coordinates") or []:
                coords = parse_line_coordinates(part)
                if len(coords) >= 2:
                    lines.append(ContourLine(coords, elevation=elevation))
    return lines


def parse_line_coordinates(raw: list) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = []
    for item in raw:
        if len(item) >= 2:
            coords.append((float(item[0]), float(item[1])))
    return coords


def max_allowable_offset(bbox: list[float]) -> float:
    south, north, west, east = bbox
    span = max(abs(north - south), abs(east - west))
    return max(0.00001, min(0.00015, span / USGS_MAX_ALLOWABLE_OFFSET_DIVISOR))
