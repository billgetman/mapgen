from __future__ import annotations

import math
import re
from typing import Any

import httpx

from backend.cache.cache_manager import JsonCache
from backend.config import DEFAULT_USER_AGENT, GEOCODE_CACHE_DIR
from backend.services.models import GeocodeResult


KNOWN_PLACES: dict[str, tuple[str, float, float, list[float]]] = {
    "sterling, ma": (
        "Sterling, Worcester County, Massachusetts, United States",
        42.4376,
        -71.7606,
        [42.37, 42.51, -71.86, -71.66],
    ),
    "mount wachusett": (
        "Mount Wachusett, Princeton, Massachusetts, United States",
        42.4889,
        -71.8873,
        [42.45, 42.53, -71.94, -71.82],
    ),
    "mount wachusett, ma": (
        "Mount Wachusett, Princeton, Massachusetts, United States",
        42.4889,
        -71.8873,
        [42.45, 42.53, -71.94, -71.82],
    ),
    "acadia national park": (
        "Acadia National Park, Hancock County, Maine, United States",
        44.3386,
        -68.2733,
        [44.18, 44.43, -68.45, -68.16],
    ),
    "cape cod": (
        "Cape Cod, Barnstable County, Massachusetts, United States",
        41.6688,
        -70.2962,
        [41.50, 42.08, -70.70, -69.88],
    ),
    "cape cod, ma": (
        "Cape Cod, Barnstable County, Massachusetts, United States",
        41.6688,
        -70.2962,
        [41.50, 42.08, -70.70, -69.88],
    ),
    "bar harbor, me": (
        "Bar Harbor, Hancock County, Maine, United States",
        44.3876,
        -68.2039,
        [44.31, 44.45, -68.31, -68.12],
    ),
    "hudson, ma": (
        "Hudson, Middlesex County, Massachusetts, United States",
        42.3918,
        -71.5662,
        [42.34, 42.44, -71.64, -71.50],
    ),
}


class GeocodingService:
    def __init__(self) -> None:
        self.cache = JsonCache(GEOCODE_CACHE_DIR)

    async def geocode(self, query: str) -> GeocodeResult:
        clean_query = query.strip()
        cached = self.cache.get("query", clean_query.lower())
        if cached:
            return GeocodeResult(**cached)

        coordinate_result = self._parse_coordinates(clean_query)
        if coordinate_result:
            payload = coordinate_result.model_dump()
            return GeocodeResult(**self.cache.set("query", clean_query.lower(), payload))

        known = self._known_place(clean_query)
        if known:
            payload = known.model_dump()
            return GeocodeResult(**self.cache.set("query", clean_query.lower(), payload))

        try:
            result = await self._nominatim(clean_query)
            payload = result.model_dump()
            return GeocodeResult(**self.cache.set("query", clean_query.lower(), payload))
        except Exception as exc:
            fallback = self._fallback(clean_query, str(exc))
            payload = fallback.model_dump()
            return GeocodeResult(**self.cache.set("query", clean_query.lower(), payload))

    def _parse_coordinates(self, query: str) -> GeocodeResult | None:
        match = re.match(
            r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$",
            query,
        )
        if not match:
            return None
        lat = float(match.group(1))
        lon = float(match.group(2))
        return GeocodeResult(
            display_name=f"{lat:.5f}, {lon:.5f}",
            lat=lat,
            lon=lon,
            bounding_box=self._bbox_around(lat, lon, miles=6),
            source="manual coordinates",
        )

    def _known_place(self, query: str) -> GeocodeResult | None:
        key = query.lower()
        if key not in KNOWN_PLACES:
            return None
        display_name, lat, lon, bbox = KNOWN_PLACES[key]
        return GeocodeResult(
            display_name=display_name,
            lat=lat,
            lon=lon,
            bounding_box=bbox,
            source="local seed geocoder",
        )

    async def _nominatim(self, query: str) -> GeocodeResult:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "jsonv2", "limit": 1},
                headers={"User-Agent": DEFAULT_USER_AGENT},
            )
            response.raise_for_status()
            results: list[dict[str, Any]] = response.json()
        if not results:
            raise ValueError("No geocoding result")
        item = results[0]
        raw_bbox = item.get("boundingbox")
        if raw_bbox and len(raw_bbox) == 4:
            bbox = [float(raw_bbox[0]), float(raw_bbox[1]), float(raw_bbox[2]), float(raw_bbox[3])]
        else:
            bbox = self._bbox_around(float(item["lat"]), float(item["lon"]), miles=6)
        return GeocodeResult(
            display_name=item.get("display_name", query),
            lat=float(item["lat"]),
            lon=float(item["lon"]),
            bounding_box=bbox,
            source="Nominatim / OpenStreetMap",
            warnings=[
                "Nominatim is suitable for local MVP testing; use paid or self-hosted geocoding for production commercial use."
            ],
        )

    def _fallback(self, query: str, reason: str) -> GeocodeResult:
        seed = sum(ord(char) for char in query)
        lat = 42.2 + (seed % 60) / 100
        lon = -72.1 + (seed % 80) / 100
        return GeocodeResult(
            display_name=f"{query} (offline fallback)",
            lat=lat,
            lon=lon,
            bounding_box=self._bbox_around(lat, lon, miles=6),
            source="offline fallback",
            warnings=[f"Live geocoding unavailable: {reason}. Using deterministic fallback coordinates."],
        )

    def _bbox_around(self, lat: float, lon: float, miles: float) -> list[float]:
        lat_delta = miles / 69.0
        lon_delta = miles / max(1.0, 69.0 * math.cos(math.radians(lat)))
        return [lat - lat_delta, lat + lat_delta, lon - lon_delta, lon + lon_delta]
