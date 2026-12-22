const BASE = "/api";

export async function fetchRegions() {
  const res = await fetch(`${BASE}/regions`);
  if (!res.ok) throw new Error(`Failed to load regions (${res.status})`);
  const data = await res.json();
  return data.regions;
}

export async function runSchedule(payload) {
  const res = await fetch(`${BASE}/schedule`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export async function runThresholdWalk(payload) {
  const res = await fetch(`${BASE}/schedule-threshold-walk`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${res.status})`);
  }
  return res.json();
}
