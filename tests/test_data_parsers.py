import requests
import pytest

from backend.services.contour_service import ContourService, max_allowable_offset, parse_contour_geojson
from backend.services.osm_service import OsmService, build_overpass_query, parse_overpass


class FakeCache:
    def __init__(self, cached=None):
        self.cached = cached
        self.saved = None

    def get(self, prefix, value):
        return self.cached

    def set(self, prefix, value, payload):
        self.saved = payload
        return payload


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeErrorResponse:
    def raise_for_status(self):
        raise requests.HTTPError("504 Server Error: Gateway Timeout")


def test_parse_usgs_contour_geojson_linestring():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-71.8, 42.4], [-71.7, 42.5]]},
                "properties": {"contourelevation": 900},
            }
        ],
    }
    lines = parse_contour_geojson(payload)
    assert len(lines) == 1
    assert lines[0].elevation == 900
    assert lines[0].coordinates[0] == (-71.8, 42.4)


def test_parse_usgs_contour_geojson_accepts_pascal_case_elevation():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-70.4, 41.7], [-70.3, 41.8]]},
                "properties": {"ContourElevation": 40},
            }
        ],
    }

    lines = parse_contour_geojson(payload)

    assert lines[0].elevation == 40


def test_contour_layer_plan_uses_fast_large_scale_layers_for_poster_bbox():
    service = ContourService()

    assert service._layer_plan([41.50, 42.08, -70.70, -69.88]) == ([25], [26])


def test_contour_layer_plan_uses_even_medium_layers_for_local_bbox():
    service = ContourService()

    assert service._layer_plan([42.37, 42.51, -71.86, -71.66]) == ([16], [18])


def test_contour_max_allowable_offset_scales_with_bbox():
    assert max_allowable_offset([42.37, 42.51, -71.86, -71.66]) == pytest.approx(0.00003333333333333333)
    assert max_allowable_offset([42.0, 42.01, -71.0, -70.99]) == 0.00001
    assert max_allowable_offset([41.0, 43.0, -72.0, -69.0]) == 0.00015


def test_contour_fetch_ignores_empty_cache(monkeypatch):
    service = ContourService()
    cache = FakeCache(cached={"lines": []})
    service.cache = cache

    def fake_get(*args, **kwargs):
        assert kwargs["params"]["outFields"] == "*"
        assert kwargs["params"]["geometryPrecision"] == "5"
        assert kwargs["params"]["maxAllowableOffset"] == "0.00013667"
        assert kwargs["params"]["resultRecordCount"] == "5"
        return FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "LineString", "coordinates": [[-70.4, 41.7], [-70.3, 41.8]]},
                        "properties": {"contourelevation": 40},
                    }
                ],
            }
        )

    monkeypatch.setattr("backend.services.contour_service.requests.get", fake_get)

    lines = service._fetch_layer(18, [41.5, 42.08, -70.70, -69.88], 5)

    assert len(lines) == 1
    assert lines[0].coordinates[0] == (-70.4, 41.7)
    assert cache.saved["lines"]


def test_contour_fetch_does_not_cache_empty_live_response(monkeypatch):
    service = ContourService()
    cache = FakeCache()
    service.cache = cache

    def fake_get(*args, **kwargs):
        return FakeResponse({"type": "FeatureCollection", "features": []})

    monkeypatch.setattr("backend.services.contour_service.requests.get", fake_get)

    assert service._fetch_layer(18, [41.5, 42.08, -70.70, -69.88], 5) == []
    assert cache.saved is None


def test_parse_overpass_classifies_roads_and_water():
    roads_payload = {
        "elements": [
            {
                "type": "way",
                "tags": {"highway": "primary"},
                "geometry": [{"lat": 42.4, "lon": -71.8}, {"lat": 42.41, "lon": -71.79}],
            },
            {
                "type": "way",
                "tags": {"railway": "rail"},
                "geometry": [{"lat": 42.4, "lon": -71.7}, {"lat": 42.42, "lon": -71.72}],
            },
        ]
    }
    roads = parse_overpass(roads_payload, "roads")
    assert len(roads.roads["major"]) == 1
    assert len(roads.roads["railroads"]) == 1

    water_payload = {
        "elements": [
            {
                "type": "way",
                "tags": {"waterway": "river"},
                "geometry": [{"lat": 42.4, "lon": -71.8}, {"lat": 42.41, "lon": -71.79}],
            },
            {
                "type": "way",
                "tags": {"natural": "water", "water": "pond"},
                "geometry": [{"lat": 42.4, "lon": -71.7}, {"lat": 42.42, "lon": -71.72}],
            },
        ]
    }
    water = parse_overpass(water_payload, "water")
    assert len(water.water["rivers"]) == 1
    assert len(water.water["ponds"]) == 1


def test_build_overpass_roads_query_filters_to_rendered_highway_types():
    query = build_overpass_query("roads", [42.37, 42.51, -71.86, -71.66])

    assert 'way["highway"~"^(' in query
    assert "motorway|trunk|primary|secondary" in query
    assert 'way["highway"]' not in query


def test_osm_fetch_tries_next_overpass_endpoint(monkeypatch):
    service = OsmService()
    cache = FakeCache()
    service.cache = cache
    calls = []
    monkeypatch.delenv("MAPGEN_OVERPASS_URLS", raising=False)

    def fake_post(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return FakeErrorResponse()
        return FakeResponse(
            {
                "elements": [
                    {
                        "type": "way",
                        "tags": {"highway": "primary"},
                        "geometry": [{"lat": 42.4, "lon": -71.8}, {"lat": 42.41, "lon": -71.79}],
                    }
                ]
            }
        )

    monkeypatch.setattr(
        "backend.services.osm_service.DEFAULT_OVERPASS_URLS",
        ["https://primary.example/api/interpreter", "https://backup.example/api/interpreter"],
    )
    monkeypatch.setattr("backend.services.osm_service.requests.post", fake_post)

    result = service.fetch_roads([42.37, 42.51, -71.86, -71.66])

    assert calls == ["https://primary.example/api/interpreter", "https://backup.example/api/interpreter"]
    assert len(result.roads["major"]) == 1
    assert result.warnings == []
    assert cache.saved["elements"]
