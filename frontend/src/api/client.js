const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed: ${response.status}`);
  }

  return response;
}

export async function getPresets() {
  const response = await request("/api/presets");
  return response.json();
}

export async function geocode(query) {
  const response = await request("/api/geocode", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
  return response.json();
}

export async function previewMap(payload) {
  const response = await request("/api/preview", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return response.json();
}

export async function exportMap(payload) {
  const response = await fetch(`${API_BASE}/api/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Export failed: ${response.status}`);
  }

  return response.blob();
}
