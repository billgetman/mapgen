import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import AddressSearch from "./components/AddressSearch.jsx";
import ExportButton from "./components/ExportButton.jsx";
import PreviewPane from "./components/PreviewPane.jsx";
import SettingsPanel from "./components/SettingsPanel.jsx";
import { exportMap, geocode, getPresets, previewMap } from "./api/client.js";

const DEFAULT_SETTINGS = {
  margin: 0.25,
  contour_interval: 20,
  index_every: 5,
  simplification: 0.55,
  smoothing: 0.35,
  min_path_length: 0.15,
  detail: "medium",
  road_detail: "none",
  include_trails: false,
  include_railroads: false,
  include_coastline: true,
  include_lakes: true,
  include_rivers: true,
  include_ponds: false,
  water_outline_only: true,
  include_frame: true,
  transparent_background: true,
  include_attribution: true,
  visible_attribution: true,
  include_title: false,
  title: "",
  include_coordinates: false,
};

const DEFAULT_LOCATION = {
  query: "Sterling, MA",
  display_name: "Sterling, Worcester County, Massachusetts, United States",
  lat: 42.4376,
  lon: -71.7606,
  bounding_box: [42.37, 42.51, -71.86, -71.66],
};

const DEFAULT_LAYERS = {
  frame: true,
  "contours-minor": true,
  "contours-index": true,
  "water-outline": true,
  "water-fill": true,
  coastline: true,
  lakes: true,
  rivers: true,
  ponds: true,
  "roads-major": true,
  "roads-secondary": true,
  "roads-residential": true,
  "paths-trails": true,
  railroads: true,
  labels: true,
  coordinates: true,
  attribution: true,
};

export default function App() {
  const [presets, setPresets] = useState(null);
  const [query, setQuery] = useState("Sterling, MA");
  const [location, setLocation] = useState(DEFAULT_LOCATION);
  const [mapType, setMapType] = useState("topo");
  const [style, setStyle] = useState("pen_plotter");
  const [orientation, setOrientation] = useState("portrait");
  const [size, setSize] = useState({ preset: "8x10", width: 8, height: 10, units: "in" });
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [svg, setSvg] = useState("");
  const [stats, setStats] = useState(null);
  const [layerVisibility, setLayerVisibility] = useState(DEFAULT_LAYERS);
  const [busy, setBusy] = useState({ presets: true, search: false, preview: false, export: false });
  const [error, setError] = useState("");

  const payload = useMemo(
    () => ({
      location,
      bbox: location.bounding_box,
      map_type: mapType,
      size,
      orientation,
      settings,
      style,
    }),
    [location, mapType, orientation, settings, size, style],
  );

  useEffect(() => {
    getPresets()
      .then(setPresets)
      .catch((err) => setError(err.message))
      .finally(() => setBusy((current) => ({ ...current, presets: false })));
  }, []);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      generatePreview(payload);
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [payload]);

  async function handleSearch(event) {
    event.preventDefault();
    if (!query.trim()) {
      return;
    }
    setBusy((current) => ({ ...current, search: true }));
    setError("");
    try {
      const result = await geocode(query.trim());
      setLocation({ ...result, query: query.trim() });
      if (result.warnings?.length) {
        setStats((current) => ({
          ...(current ?? {}),
          warnings: result.warnings,
        }));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy((current) => ({ ...current, search: false }));
    }
  }

  async function generatePreview(nextPayload = payload) {
    setBusy((current) => ({ ...current, preview: true }));
    setError("");
    try {
      const result = await previewMap(nextPayload);
      setSvg(result.preview_svg);
      setStats(result.stats);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy((current) => ({ ...current, preview: false }));
    }
  }

  async function handleExport() {
    setBusy((current) => ({ ...current, export: true }));
    setError("");
    try {
      const blob = await exportMap(payload);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${slugify(location.display_name || query)}.svg`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy((current) => ({ ...current, export: false }));
    }
  }

  function handleLayerVisibility(id, checked) {
    setLayerVisibility((current) => ({ ...current, [id]: checked }));
  }

  function handleMapTypeChange(nextMapType) {
    setMapType(nextMapType);
    if ((nextMapType === "streets" || nextMapType === "hybrid") && settings.road_detail === "none") {
      setSettings((current) => ({ ...current, road_detail: "major" }));
    }
  }

  const warnings = [...(stats?.warnings ?? [])];
  if (error) {
    warnings.unshift(error);
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="mark" aria-hidden="true" />
          <div>
            <strong>MapGen</strong>
            <span>SVG maps for plotters, cutters, laser, and print</span>
          </div>
        </div>
        <AddressSearch
          query={query}
          onQueryChange={setQuery}
          onSearch={handleSearch}
          location={location}
          busy={busy.search}
        />
        <ExportButton onExport={handleExport} busy={busy.export} disabled={!svg} />
      </header>

      <div className="workspace">
        <SettingsPanel
          presets={presets}
          mapType={mapType}
          setMapType={handleMapTypeChange}
          style={style}
          setStyle={setStyle}
          size={size}
          setSize={setSize}
          orientation={orientation}
          setOrientation={setOrientation}
          settings={settings}
          setSettings={setSettings}
          location={location}
          setLocation={setLocation}
        />
        <PreviewPane
          svg={svg}
          stats={stats}
          loading={busy.preview || busy.presets}
          onRegenerate={() => generatePreview(payload)}
          layerVisibility={layerVisibility}
          onLayerVisibility={handleLayerVisibility}
        />
        <aside className="output-panel">
          <button className="secondary-button" type="button" onClick={() => generatePreview(payload)} disabled={busy.preview}>
            <RefreshCw size={17} aria-hidden="true" />
            <span>Regenerate</span>
          </button>
          <div className="summary-card">
            <span className="panel-kicker">Output</span>
            <dl>
              <div>
                <dt>Size</dt>
                <dd>
                  {size.width}x{size.height} {size.units}
                </dd>
              </div>
              <div>
                <dt>Style</dt>
                <dd>{style.replaceAll("_", " ")}</dd>
              </div>
              <div>
                <dt>Map type</dt>
                <dd>{mapType}</dd>
              </div>
              <div>
                <dt>Complexity</dt>
                <dd>{stats?.estimated_plot_complexity ?? "-"}</dd>
              </div>
            </dl>
          </div>
          <div className="warnings-panel">
            <div className="warning-title">
              <AlertTriangle size={17} aria-hidden="true" />
              <span>Warnings</span>
            </div>
            {warnings.length ? (
              <ul>
                {warnings.map((warning, index) => (
                  <li key={`${warning}-${index}`}>{warning}</li>
                ))}
              </ul>
            ) : (
              <p>No warnings for the current export.</p>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}

function slugify(value) {
  return (value || "mapgen-export").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
