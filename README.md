# MapGen

A lightweight local web app for generating clean, layered SVG maps for pen plotting, cutting, laser engraving, Inkscape, Silhouette Studio, and print workflows.

This first version implements the requested app shape end to end:

- React/Vite frontend with address search, map type, size, style, linework, layer, preview, warning, and export controls.
- FastAPI backend with `/health`, `/api/geocode`, `/api/presets`, `/api/preview`, and `/api/export`.
- Named SVG groups for `frame`, `contours-minor`, `contours-index`, `water-outline`, `water-fill`, `roads-major`, `roads-minor`, `paths-trails`, `railroads`, and `attribution`.
- SVG metadata with generator, generated date, settings, data source notes, and license notes.
- Local cache directories for geocoding, DEM, OSM, processed data, and SVGs.
- Plotter-oriented stats and warnings for path count, point count, tiny segments, and estimated complexity.

## Current MVP Behavior

The app includes cached geocoding through Nominatim when network access is available, seed results for the target demos, and deterministic offline fallback coordinates. Preview/export now uses real vector data when services are reachable:

- Topo contours: USGS The National Map / 3DEP contour service
- Roads: OpenStreetMap via Overpass
- Water/coastline: OpenStreetMap via Overpass

Each source is cached under `data/cache`, and every layer falls back to deterministic generated linework if live data is unavailable or a service returns no usable features. Set `MAPGEN_DISABLE_LIVE_DATA=1` to force deterministic fallback rendering for tests or offline work.

Longer-term production data sources from the spec remain valid architecture targets:

- Elevation raster processing: USGS National Map / 3DEP DEM tiles
- Broad coastline: Natural Earth
- Detailed water: USGS hydrography or attributed OSM water
- Streets: OpenStreetMap contributors

## Run Locally

From this project directory:

```bash
python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5174
```

## API

```text
GET  /health
POST /api/geocode
GET  /api/presets
POST /api/preview
POST /api/export
```

Example preview body:

```json
{
  "location": {
    "query": "Sterling, MA",
    "display_name": "Sterling, Worcester County, Massachusetts, United States",
    "lat": 42.4376,
    "lon": -71.7606,
    "bounding_box": [42.37, 42.51, -71.86, -71.66]
  },
  "bbox": [42.37, 42.51, -71.86, -71.66],
  "map_type": "topo",
  "size": {
    "preset": "8x10",
    "width": 8,
    "height": 10,
    "units": "in"
  },
  "orientation": "portrait",
  "style": "pen_plotter",
  "settings": {
    "margin": 0.25,
    "contour_interval": 20,
    "index_every": 5,
    "simplification": 0.55,
    "smoothing": 0.35,
    "min_path_length": 0.15,
    "detail": "medium",
    "road_detail": "none",
    "include_trails": false,
    "include_railroads": false,
    "include_coastline": true,
    "include_lakes": true,
    "include_rivers": true,
    "include_ponds": false,
    "water_outline_only": true,
    "include_frame": true,
    "transparent_background": true,
    "include_attribution": true,
    "visible_attribution": true,
    "include_title": false,
    "title": "",
    "include_coordinates": false
  }
}
```

## Next Implementation Steps

1. Add true DEM raster processing for areas where custom intervals are required beyond the USGS contour service.
2. Add Natural Earth coastline ingestion and a local vector cache for broad coastline posters.
3. Add USGS hydrography ingestion for US water maps that should avoid OSM-derived water.
4. Add crop handles and drag-to-pan preview interaction.
5. Add export presets for Silhouette-friendly, laser-friendly, and print-friendly SVG variants.
6. Add visual browser tests once browser automation is available in the runtime.

## Commercial Notes

The app tracks data source notes in exported SVG metadata from day one. Before selling generated maps at scale, verify licensing and service terms for each configured data source and provider. OpenStreetMap street exports should preserve attribution, typically `© OpenStreetMap contributors`.
