import { Download } from "lucide-react";

export default function ExportButton({ onExport, busy, disabled }) {
  return (
    <button className="export-button" type="button" onClick={onExport} disabled={busy || disabled}>
      <Download size={19} aria-hidden="true" />
      <span>{busy ? "Exporting" : "Export SVG"}</span>
    </button>
  );
}
