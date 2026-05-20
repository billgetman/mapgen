from __future__ import annotations

import os
from dataclasses import dataclass, field
from urllib.parse import urlparse
from typing import Any, Literal

import requests

from backend.cache.cache_manager import JsonCache
from backend.config import CACHE_DIR, DEFAULT_USER_AGENT


DEFAULT_OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.osm.ch/api/interpreter",
]
OVERPASS_REQUEST_TIMEOUT = (5, 16)
RoadGroup = Literal["major", "secondary", "residential", "trails", "railroads"]
WaterGroup = Literal["coastline", "lakes", "rivers", "ponds"]


@dataclass
class OsmFeature:
    coordinates: list[tuple[float, float]]
    tags: dict[str, str] = field(default_factory=dict)


@dataclass
class OsmFetchResult:
    roads: dict[RoadGroup, list[OsmFeature]] = field(default_factory=lambda: {
        "major": [],
        "secondary": [],
        "residential": [],
        "trails": [],
        "railroads": [],
    })
    water: dict[WaterGroup, list[OsmFeature]] = field(default_factory=lambda: {
        "coastline": [],
        "lakes": [],
        "rivers": [],
        "ponds": [],
    })
    sources: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    live: bool = False


class OsmService:
    def __init__(self) -> None:
        self.cache = JsonCache(CACHE_DIR / "osm")

    def fetch_roads(self, bbox: list[float]) -> OsmFetchResult:
        return self._fetch("roads", bbox)

    def fetch_water(self, bbox: list[float]) -> OsmFetchResult:
        return self._fetch("water", bbox)

    def _fetch(self, dataset: Literal["roads", "water"], bbox: list[float]) -> OsmFetchResult:
        cache_key = {
            "service": "overpass-v3",
            "dataset": dataset,
            "bbox": [round(value, 6) for value in bbox],
        }
        cached = self.cache.get(dataset, cache_key)
        if cached:
            result = parse_overpass(cached, dataset)
            result.sources.append("OpenStreetMap contributors")
            result.live = True
            return result

        result = OsmFetchResult()
        query = build_overpass_query(dataset, bbox)
        payload, errors = fetch_overpass_payload(query)
        if payload is None:
            result.warnings.append(
                f"OpenStreetMap data unavailable from Overpass endpoints: {format_endpoint_errors(errors)}. "
                "Using generated fallback linework."
            )
            return result

        self.cache.set(dataset, cache_key, payload)
        result = parse_overpass(payload, dataset)
        result.live = True
        result.sources.append("OpenStreetMap contributors")
        return result


def overpass_urls() -> list[str]:
    configured = os.getenv("MAPGEN_OVERPASS_URLS", "")
    if configured:
        return [url.strip() for url in configured.split(",") if url.strip()]
    return DEFAULT_OVERPASS_URLS


def fetch_overpass_payload(query: str) -> tuple[dict[str, Any] | None, list[tuple[str, str]]]:
    errors: list[tuple[str, str]] = []
    for url in overpass_urls():
        try:
            response = requests.post(
                url,
                data={"data": query},
                headers={"User-Agent": DEFAULT_USER_AGENT},
                timeout=OVERPASS_REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return response.json(), errors
        except Exception as exc:
            errors.append((url, str(exc)))
    return None, errors


def format_endpoint_errors(errors: list[tuple[str, str]]) -> str:
    if not errors:
        return "no endpoints configured"
    messages = []
    for url, message in errors:
        host = urlparse(url).netloc or url
        messages.append(f"{host}: {message}")
    return "; ".join(messages)


def build_overpass_query(dataset: str, bbox: list[float]) -> str:
    south, north, west, east = bbox
    if dataset == "roads":
        selectors = [
            'way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|path|footway|cycleway|track|bridleway|steps)$"]',
            'way["railway"~"rail|light_rail|subway|narrow_gauge"]',
        ]
    else:
        selectors = [
            'way["natural"="coastline"]',
            'way["natural"="water"]',
            'way["water"]',
            'way["waterway"~"river|stream|canal"]',
        ]
    body = "\n".join(f"{selector}({south},{west},{north},{east});" for selector in selectors)
    return f"[out:json][timeout:20];({body});out tags geom qt;"


def parse_overpass(payload: dict[str, Any], dataset: str) -> OsmFetchResult:
    result = OsmFetchResult()
    for element in payload.get("elements", []):
        geometry = element.get("geometry") or []
        coords = [(float(node["lon"]), float(node["lat"])) for node in geometry if "lon" in node and "lat" in node]
        if len(coords) < 2:
            continue
        tags = {str(key): str(value) for key, value in (element.get("tags") or {}).items()}
        feature = OsmFeature(coords, tags)
        if dataset == "roads":
            group = classify_road(tags)
            if group:
                result.roads[group].append(feature)
        else:
            group = classify_water(tags)
            if group:
                result.water[group].append(feature)
    return result


def classify_road(tags: dict[str, str]) -> RoadGroup | None:
    railway = tags.get("railway")
    if railway in {"rail", "light_rail", "subway", "narrow_gauge"}:
        return "railroads"
    highway = tags.get("highway")
    if highway in {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}:
        return "major"
    if highway in {"tertiary", "unclassified", "tertiary_link"}:
        return "secondary"
    if highway in {"residential", "living_street", "service"}:
        return "residential"
    if highway in {"path", "footway", "cycleway", "track", "bridleway", "steps"}:
        return "trails"
    return None


def classify_water(tags: dict[str, str]) -> WaterGroup | None:
    if tags.get("natural") == "coastline":
        return "coastline"
    waterway = tags.get("waterway")
    if waterway in {"river", "stream", "canal"}:
        return "rivers"
    water = tags.get("water")
    if water == "pond":
        return "ponds"
    if tags.get("natural") == "water" or water in {"lake", "reservoir", "basin"}:
        return "lakes"
    return None
