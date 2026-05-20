import { Eye, Layers, RotateCcw, ZoomIn, ZoomOut } from "lucide-react";

export default function PreviewPane({ svg, stats, loading, onRegenerate, layerVisibility, onLayerVisibility }) {
  return (
    <main className="preview-shell">
      <div className="preview-toolbar">
        <div>
          <span className="panel-kicker">Preview</span>
          <h1>Layered SVG Map</h1>
        </div>
        <div className="tool-buttons" aria-label="Preview tools">
          <button type="button" title="Zoom out">
            <ZoomOut size={18} aria-hidden="true" />
          </button>
          <button type="button" title="Fit artboard">
            <Eye size={18} aria-hidden="true" />
          </button>
          <button type="button" title="Zoom in">
            <ZoomIn size={18} aria-hidden="true" />
          </button>
          <button type="button" title="Regenerate preview" onClick={onRegenerate}>
            <RotateCcw size={18} aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="preview-stage" aria-busy={loading}>
        {loading ? <div className="preview-loading">Generating preview</div> : null}
        {svg ? (
          <div
            className="svg-preview"
            dangerouslySetInnerHTML={{
              __html: applyLayerVisibility(svg, layerVisibility),
            }}
          />
        ) : (
          <div className="empty-preview">Enter a place to generate a map.</div>
        )}
      </div>

      <section className="preview-footer">
        <div className="stats-strip">
          <Stat label="Paths" value={stats?.path_count ?? "-"} />
          <Stat label="Points" value={stats?.point_count ?? "-"} />
          <Stat label="Complexity" value={stats?.estimated_plot_complexity ?? "-"} />
        </div>
        <div className="layer-card">
          <div className="layer-card-title">
            <Layers size={16} aria-hidden="true" />
            <span>Layers</span>
          </div>
          {Object.entries(layerVisibility).map(([id, checked]) => (
            <label key={id} className="layer-chip">
              <input type="checkbox" checked={checked} onChange={(event) => onLayerVisibility(id, event.target.checked)} />
              <span>{id.replaceAll("-", " ")}</span>
            </label>
          ))}
        </div>
      </section>
    </main>
  );
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function applyLayerVisibility(svg, visibility) {
  let next = svg;
  Object.entries(visibility).forEach(([id, visible]) => {
    if (visible) {
      return;
    }
    const pattern = new RegExp(`<g id="${id}"`, "g");
    next = next.replace(pattern, `<g id="${id}" style="display:none"`);
  });
  return next;
}
