import React, { useEffect, useMemo, useState } from "react";
import { ScatterChart, Scatter, XAxis, YAxis, ZAxis, Tooltip, CartesianGrid, ResponsiveContainer, Cell } from "recharts";
import { fetchRegions } from "../api";
import { useApp } from "../context/AppContext.jsx";
import { STATE_COORDS, regionDisplayName, cityLabel, badgesFor } from "../regionMeta.js";

export default function Regions() {
  const { regions, setRegions } = useApp();
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    if (regions.length === 0) {
      fetchRegions().then(setRegions).catch((e) => setError(e.message));
    }
  }, [regions.length, setRegions]);

  const scatterData = useMemo(
    () =>
      regions
        .filter((r) => STATE_COORDS[r])
        .map((r) => ({
          state: r,
          city: cityLabel(r),
          // lon on x, lat on y so the scatter roughly mirrors India's shape
          x: STATE_COORDS[r][1],
          y: STATE_COORDS[r][0],
          hub: badgesFor(r).length > 0,
        })),
    [regions]
  );

  const filtered = regions.filter((r) => {
    const q = filter.toLowerCase();
    return r.toLowerCase().includes(q) || cityLabel(r).toLowerCase().includes(q);
  });

  return (
    <>
      <header className="header">
        <h1>Available Regions</h1>
        <p className="subtitle">
          Every region the trained model can forecast for, labeled the way a cloud console
          would show it. Regions with a badge host a real, named AWS / Azure / GCP data-center
          region today — everything else is shown by its capital city for readability, since the
          underlying model works at the Indian-state level.
        </p>
      </header>

      {error && <p className="error">{error}</p>}

      <div className="card">
        <h2>Region map (approximate)</h2>
        <p className="map-disclaimer">
          Illustrative scatter of state-capital coordinates, not a precise geographic map.
        </p>
        <ResponsiveContainer width="100%" height={360}>
          <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
            <CartesianGrid stroke="var(--panel-border)" />
            <XAxis type="number" dataKey="x" domain={["auto", "auto"]} tick={{ fill: "var(--muted)", fontSize: 11 }} name="Longitude" />
            <YAxis type="number" dataKey="y" domain={["auto", "auto"]} tick={{ fill: "var(--muted)", fontSize: 11 }} name="Latitude" />
            <ZAxis range={[80, 80]} />
            <Tooltip
  cursor={{ strokeDasharray: "3 3" }}
  contentStyle={{
    background: "var(--panel)",
    border: "1px solid var(--panel-border)",
    borderRadius: 8,
    fontSize: 12,
    color: "var(--text)",
  }}
  labelStyle={{ color: "var(--text)" }}
  itemStyle={{ color: "var(--text)" }}
  content={({ payload }) => {
    if (!payload || !payload.length) return null;

    const data = payload[0].payload;

    return (
      <div
        style={{
          background: "var(--panel)",
          border: "1px solid var(--panel-border)",
          borderRadius: "8px",
          padding: "10px 12px",
          color: "var(--text)",
          fontSize: "12px",
        }}
      >
        <div>{data.city}, {data.state}</div>
      </div>
    );
  }}
/>
            <Scatter data={scatterData} fill="var(--blue)">
              {scatterData.map((d) => (
                <Cell key={d.state} fill={d.hub ? "var(--accent)" : "var(--blue)"} />
              ))}
            </Scatter>
          </ScatterChart>
        </ResponsiveContainer>
        <div className="legend-row">
          <span><span className="dot dot-green" /> Real cloud-hub region</span>
          <span><span className="dot dot-blue" /> Modeled region (no named hyperscaler region yet)</span>
        </div>
      </div>

      <div className="card">
        <h2>Browse regions</h2>
        <input
          className="search-input"
          placeholder="Search by state or city (e.g. Mumbai)"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
        <div className="region-cards">
          {filtered.map((r) => {
            const badges = badgesFor(r);
            return (
              <div key={r} className={`region-card ${badges.length ? "region-card-hub" : ""}`}>
                <div className="region-card-city">{cityLabel(r)}</div>
                <div className="region-card-state">{r}</div>
                {STATE_COORDS[r] && (
                  <div className="region-card-coords">
                    {STATE_COORDS[r][0].toFixed(2)}°, {STATE_COORDS[r][1].toFixed(2)}°
                  </div>
                )}
                {badges.length > 0 && (
                  <div className="badge-row">
                    {badges.map((b) => (
                      <span key={b} className="cloud-badge">{b}</span>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
          {filtered.length === 0 && <p className="placeholder">No regions match "{filter}".</p>}
        </div>
      </div>
    </>
  );
}
