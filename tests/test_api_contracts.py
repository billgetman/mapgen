from fastapi.testclient import TestClient

from backend.main import app


def preview_payload(map_type="hybrid"):
    return {
        "location": {
            "query": "Sterling, MA",
            "display_name": "Sterling, Worcester County, Massachusetts, United States",
            "lat": 42.4376,
            "lon": -71.7606,
            "bounding_box": [42.37, 42.51, -71.86, -71.66],
        },
        "bbox": [42.37, 42.51, -71.86, -71.66],
        "map_type": map_type,
        "size": {"preset": "8x10", "width": 8, "height": 10, "units": "in"},
        "orientation": "portrait",
        "style": "pen_plotter",
        "settings": {
            "road_detail": "major",
            "include_title": True,
            "title": "Sterling",
            "include_coordinates": True,
        },
    }


def test_preview_contract_and_svg_layers(monkeypatch):
    monkeypatch.setenv("MAPGEN_DISABLE_LIVE_DATA", "1")
    client = TestClient(app)
    response = client.post("/api/preview", json=preview_payload())
    assert response.status_code == 200
    payload = response.json()
    svg = payload["preview_svg"]
    stats = payload["stats"]
    assert '<g id="frame">' in svg
    assert '<g id="contours-minor"' in svg
    assert '<g id="water-outline"' in svg
    assert '<g id="roads-major"' in svg
    assert '<g id="labels">' in svg
    assert '<g id="coordinates">' in svg
    assert stats["path_count"] > 0
    assert stats["estimated_plot_complexity"] in {"Low", "Medium", "High", "Extreme"}


def test_export_returns_svg(monkeypatch):
    monkeypatch.setenv("MAPGEN_DISABLE_LIVE_DATA", "1")
    client = TestClient(app)
    response = client.post("/api/export", json=preview_payload("topo"))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert response.text.startswith("<svg")
    assert "<metadata>" in response.text
