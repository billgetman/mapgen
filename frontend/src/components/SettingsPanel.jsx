import { FileText, MapPinned, Mountain, Ruler, SlidersHorizontal, Waves } from "lucide-react";
import LayerToggle from "./LayerToggle.jsx";
import LocationControls from "./LocationControls.jsx";

export default function SettingsPanel({
  presets,
  mapType,
  setMapType,
  style,
  setStyle,
  size,
  setSize,
  orientation,
  setOrientation,
  settings,
  setSettings,
  location,
  setLocation,
}) {
  const selectedSize = presets?.sizes?.find((item) => item.id === size.preset) ?? presets?.sizes?.[1];

  function patchSettings(patch) {
    setSettings((current) => ({ ...current, ...patch }));
  }

  function selectSize(id) {
    const next = presets.sizes.find((item) => item.id === id);
    if (!next) {
      return;
    }
    setSize({
      preset: next.id,
      width: next.width,
      height: next.height,
      units: next.units,
    });
  }

  return (
    <aside className="settings-panel">
      <section className="panel-section">
        <div className="section-title">
          <Mountain size={17} aria-hidden="true" />
          <h2>Map</h2>
        </div>
        <SegmentedControl
          value={mapType}
          onChange={setMapType}
          options={presets?.map_types ?? []}
          name="map-type"
        />
        <label className="field">
          <span>Style preset</span>
          <select value={style} onChange={(event) => setStyle(event.target.value)}>
            {(presets?.styles ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Detail</span>
          <select value={settings.detail} onChange={(event) => patchSettings({ detail: event.target.value })}>
            {(presets?.detail_levels ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
      </section>

      <section className="panel-section">
        <div className="section-title">
          <MapPinned size={17} aria-hidden="true" />
          <h2>Place</h2>
        </div>
        <LocationControls location={location} onLocationChange={setLocation} />
      </section>

      <section className="panel-section">
        <div className="section-title">
          <Ruler size={17} aria-hidden="true" />
          <h2>Size</h2>
        </div>
        <div className="size-grid">
          {(presets?.sizes ?? []).map((item) => (
            <button
              key={item.id}
              type="button"
              className={size.preset === item.id ? "size-pill active" : "size-pill"}
              onClick={() => selectSize(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div className="two-col">
          <label className="field">
            <span>Width</span>
            <input
              type="number"
              min="1"
              step="0.25"
              value={size.width}
              disabled={selectedSize?.id !== "custom"}
              onChange={(event) => setSize((current) => ({ ...current, width: Number(event.target.value) }))}
            />
          </label>
          <label className="field">
            <span>Height</span>
            <input
              type="number"
              min="1"
              step="0.25"
              value={size.height}
              disabled={selectedSize?.id !== "custom"}
              onChange={(event) => setSize((current) => ({ ...current, height: Number(event.target.value) }))}
            />
          </label>
        </div>
        <div className="two-col">
          <label className="field">
            <span>Orientation</span>
            <select value={orientation} onChange={(event) => setOrientation(event.target.value)}>
              <option value="portrait">Portrait</option>
              <option value="landscape">Landscape</option>
              <option value="square">Square</option>
            </select>
          </label>
          <label className="field">
            <span>Units</span>
            <select value={size.units} onChange={(event) => setSize((current) => ({ ...current, units: event.target.value }))}>
              <option value="in">inches</option>
              <option value="mm">millimeters</option>
            </select>
          </label>
        </div>
        <label className="range-field">
          <span>Margins {settings.margin}</span>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={settings.margin}
            onChange={(event) => patchSettings({ margin: Number(event.target.value) })}
          />
        </label>
      </section>

      <section className="panel-section">
        <div className="section-title">
          <SlidersHorizontal size={17} aria-hidden="true" />
          <h2>Linework</h2>
        </div>
        <div className="two-col">
          <label className="field">
            <span>Contour ft</span>
            <select
              value={settings.contour_interval}
              onChange={(event) => patchSettings({ contour_interval: Number(event.target.value) })}
            >
              {(presets?.contour_intervals ?? []).map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Index every</span>
            <input
              type="number"
              min="2"
              max="10"
              value={settings.index_every}
              onChange={(event) => patchSettings({ index_every: Number(event.target.value) })}
            />
          </label>
        </div>
        <label className="range-field">
          <span>Simplification {settings.simplification.toFixed(2)}</span>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={settings.simplification}
            onChange={(event) => patchSettings({ simplification: Number(event.target.value) })}
          />
        </label>
        <label className="range-field">
          <span>Smoothing {settings.smoothing.toFixed(2)}</span>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={settings.smoothing}
            onChange={(event) => patchSettings({ smoothing: Number(event.target.value) })}
          />
        </label>
        <label className="field">
          <span>Road detail</span>
          <select value={settings.road_detail} onChange={(event) => patchSettings({ road_detail: event.target.value })}>
            {(presets?.road_presets ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
      </section>

      <section className="panel-section">
        <div className="section-title">
          <Waves size={17} aria-hidden="true" />
          <h2>Layers</h2>
        </div>
        <LayerToggle
          id="include-coastline"
          label="Coastline"
          checked={settings.include_coastline}
          onChange={(value) => patchSettings({ include_coastline: value })}
        />
        <LayerToggle
          id="include-lakes"
          label="Lakes"
          checked={settings.include_lakes}
          onChange={(value) => patchSettings({ include_lakes: value })}
        />
        <LayerToggle
          id="include-rivers"
          label="Rivers"
          checked={settings.include_rivers}
          onChange={(value) => patchSettings({ include_rivers: value })}
        />
        <LayerToggle
          id="include-trails"
          label="Trails"
          checked={settings.include_trails}
          onChange={(value) => patchSettings({ include_trails: value })}
        />
        <LayerToggle
          id="include-railroads"
          label="Railroads"
          checked={settings.include_railroads}
          onChange={(value) => patchSettings({ include_railroads: value })}
        />
        <LayerToggle
          id="water-outline-only"
          label="Water outline only"
          checked={settings.water_outline_only}
          onChange={(value) => patchSettings({ water_outline_only: value })}
        />
        <LayerToggle
          id="include-frame"
          label="Frame"
          checked={settings.include_frame}
          onChange={(value) => patchSettings({ include_frame: value })}
        />
        <LayerToggle
          id="transparent-background"
          label="Transparent"
          checked={settings.transparent_background}
          onChange={(value) => patchSettings({ transparent_background: value })}
        />
        <LayerToggle
          id="include-attribution"
          label="Attribution"
          checked={settings.include_attribution}
          onChange={(value) => patchSettings({ include_attribution: value })}
        />
        <LayerToggle
          id="visible-attribution"
          label="Visible attribution"
          checked={settings.visible_attribution}
          onChange={(value) => patchSettings({ visible_attribution: value })}
        />
      </section>

      <section className="panel-section">
        <div className="section-title">
          <FileText size={17} aria-hidden="true" />
          <h2>Export Text</h2>
        </div>
        <LayerToggle
          id="include-title"
          label="Title"
          checked={settings.include_title}
          onChange={(value) => patchSettings({ include_title: value })}
        />
        <label className="field">
          <span>Title text</span>
          <input
            type="text"
            value={settings.title ?? ""}
            onChange={(event) => patchSettings({ title: event.target.value })}
            placeholder="Sterling, MA"
          />
        </label>
        <LayerToggle
          id="include-coordinates"
          label="Coordinates"
          checked={settings.include_coordinates}
          onChange={(value) => patchSettings({ include_coordinates: value })}
        />
      </section>
    </aside>
  );
}

function SegmentedControl({ value, onChange, options, name }) {
  return (
    <div className="segmented-control" role="radiogroup" aria-label={name}>
      {options.map((option) => (
        <button
          key={option.id}
          type="button"
          className={value === option.id ? "active" : ""}
          onClick={() => onChange(option.id)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
