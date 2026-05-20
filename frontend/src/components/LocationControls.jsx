import { useState } from "react";

export default function LocationControls({ location, onLocationChange }) {
  const bbox = location?.bounding_box ?? [42.37, 42.51, -71.86, -71.66];
  const [radius, setRadius] = useState(6);

  function updateBbox(index, value) {
    const next = [...bbox];
    next[index] = Number(value);
    onLocationChange({ ...location, bounding_box: next });
  }

  function updateCenter(field, value) {
    onLocationChange({ ...location, [field]: Number(value) });
  }

  function recenter() {
    const lat = Number(location?.lat);
    const lon = Number(location?.lon);
    const miles = Number(radius);
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || !Number.isFinite(miles)) {
      return;
    }
    const latDelta = miles / 69;
    const lonDelta = miles / Math.max(1, 69 * Math.cos((lat * Math.PI) / 180));
    onLocationChange({
      ...location,
      bounding_box: [lat - latDelta, lat + latDelta, lon - lonDelta, lon + lonDelta],
    });
  }

  return (
    <div className="location-controls">
      <div className="two-col">
        <label className="field">
          <span>Center lat</span>
          <input type="number" step="0.0001" value={location?.lat ?? ""} onChange={(event) => updateCenter("lat", event.target.value)} />
        </label>
        <label className="field">
          <span>Center lon</span>
          <input type="number" step="0.0001" value={location?.lon ?? ""} onChange={(event) => updateCenter("lon", event.target.value)} />
        </label>
      </div>
      <div className="recenter-row">
        <label className="field">
          <span>Radius mi</span>
          <input type="number" min="1" max="100" step="1" value={radius} onChange={(event) => setRadius(event.target.value)} />
        </label>
        <button className="small-command" type="button" onClick={recenter}>
          Recenter
        </button>
      </div>
      <div className="two-col">
        <label className="field">
          <span>South</span>
          <input type="number" step="0.0001" value={bbox[0]} onChange={(event) => updateBbox(0, event.target.value)} />
        </label>
        <label className="field">
          <span>North</span>
          <input type="number" step="0.0001" value={bbox[1]} onChange={(event) => updateBbox(1, event.target.value)} />
        </label>
      </div>
      <div className="two-col">
        <label className="field">
          <span>West</span>
          <input type="number" step="0.0001" value={bbox[2]} onChange={(event) => updateBbox(2, event.target.value)} />
        </label>
        <label className="field">
          <span>East</span>
          <input type="number" step="0.0001" value={bbox[3]} onChange={(event) => updateBbox(3, event.target.value)} />
        </label>
      </div>
    </div>
  );
}
