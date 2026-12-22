import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useApp } from "../context/AppContext.jsx";
import { cityLabel, regionDisplayName } from "../regionMeta.js";

const MAX_TREE_ICONS = 200;

export default function Trees() {
  const { lastRun } = useApp();
  const [repeatCount, setRepeatCount] = useState(1);

  const result = lastRun?.result;
  const decision = result?.decision;
  const trees = decision?.trees_to_offset || 0;

  const projection = useMemo(() => {
    if (!trees) return [];
    return [1, 5, 10, 25, 50].map((n) => ({
      label: `${n} workload${n > 1 ? "s" : ""}`,
      trees: trees * n,
    }));
  }, [trees]);

  if (!result || !decision || !trees) {
    return (
      <>
        <header className="header">
          <h1>Trees &amp; Offset</h1>
          <p className="subtitle">See the afforestation cost of a workload's carbon footprint.</p>
        </header>
        <div className="card placeholder">
          No offset to show yet. Run a scheduling request on the <Link to="/">Dashboard</Link>{" "}
          first — this page turns the resulting emissions into a tree-planting equivalent.
        </div>
      </>
    );
  }

  const iconCount = Math.min(trees, MAX_TREE_ICONS);
  const overflow = trees - iconCount;

  return (
    <>
      <header className="header">
        <h1>Trees &amp; Offset</h1>
        <p className="subtitle">
          Afforestation equivalent of workload <strong>{lastRun.form.workload_id}</strong> running
          in <strong>{regionDisplayName(decision.chosen_region)}</strong>.
        </p>
      </header>

      <div className="card tree-hero">
        <div className="tree-hero-number">{trees}</div>
        <div className="tree-hero-label">trees to plant to offset this workload's emissions</div>
        <p className="offset-basis">{decision.offset_basis}</p>
      </div>

      <div className="card">
        <h2>What that looks like</h2>
        <div className="tree-grid" aria-label={`${trees} trees`}>
          {Array.from({ length: iconCount }).map((_, i) => (
            <span key={i} className="tree-icon">🌳</span>
          ))}
          {overflow > 0 && <span className="tree-overflow">+{overflow} more</span>}
        </div>
      </div>

      <div className="card">
        <h2>If this pattern repeats</h2>
        <p className="map-disclaimer">
          Illustrative scaling: same per-workload emissions, repeated across more workloads
          migrating the same way.
        </p>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={projection}>
            <CartesianGrid stroke="var(--panel-border)" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: "var(--muted)", fontSize: 12 }} />
            <YAxis tick={{ fill: "var(--muted)", fontSize: 11 }} />
            <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--panel-border)", borderRadius: 8, fontSize: 12 }} />
            <Line type="monotone" dataKey="trees" name="Trees to plant" stroke="var(--accent)" strokeWidth={2} dot={{ r: 4 }} />
          </LineChart>
        </ResponsiveContainer>

        <label className="weight-row" style={{ marginTop: 12 }}>
          Custom repeat count ({repeatCount} workload{repeatCount > 1 ? "s" : ""} ≈{" "}
          {trees * repeatCount} trees)
          <input
            type="range"
            min="1"
            max="100"
            value={repeatCount}
            onChange={(e) => setRepeatCount(Number(e.target.value))}
          />
        </label>
      </div>
    </>
  );
}
