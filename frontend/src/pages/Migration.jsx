import React, { useMemo } from "react";
import { Link } from "react-router-dom";
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, Cell,
} from "recharts";
import { useApp } from "../context/AppContext.jsx";
import { cityLabel, regionDisplayName, distanceKm } from "../regionMeta.js";

function classifyRegion(region, walkLog, chosenRegion) {
  const line = (walkLog || []).find((l) => l.startsWith(`${region}:`));
  if (!line) return "unknown";
  if (region === chosenRegion && line.includes("SELECTED")) return "selected";
  if (line.includes("SKIPPED")) return "no-data";
  if (line.includes("threshold exceeded")) return "skipped";
  return "unknown";
}

export default function Migration() {
  const { lastRun } = useApp();
  const result = lastRun?.result;
  const form = lastRun?.form;
  const decision = result?.decision;

  // threshold-walk runs carry decision.walk_order; agentic runs never
  // set that field (they score all candidates at once instead of
  // hopping neighbor-by-neighbor), so we fall back to a synthetic
  // single-stage "walk" of [current_region, chosen_region] built from
  // whatever the agentic decision DOES give us (baseline_ranking /
  // agent_justification) rather than showing a placeholder.
  const isThresholdWalk = Boolean(decision?.walk_order);
  const isAgentic = Boolean(decision) && !isThresholdWalk && Boolean(decision?.baseline_ranking || decision?.agent_justification);

  const walkOrder = decision?.walk_order;
  const metrics = result?.region_metrics || {};

  const hops = useMemo(() => {
    if (!walkOrder) return [];
    return walkOrder.map((region, i) => {
      const prev = i === 0 ? null : walkOrder[i - 1];
      return {
        region,
        status: classifyRegion(region, result?.walk_log, decision?.chosen_region),
        distanceFromPrev: prev ? distanceKm(prev, region) : 0,
      };
    });
  }, [walkOrder, result, decision]);

  // Synthetic hop path for agentic runs: current region -> chosen region,
  // so the same hop-flow visual still communicates "it moved from A to B".
  const agenticHops = useMemo(() => {
    if (!isAgentic || !form || !decision) return [];
    const current = form.current_region;
    const chosen = decision.chosen_region;
    const path = current === chosen ? [current] : [current, chosen];
    return path.map((region, i) => ({
      region,
      status: region === chosen ? "selected" : "unknown",
      distanceFromPrev: i === 0 ? 0 : distanceKm(path[i - 1], region),
    }));
  }, [isAgentic, form, decision]);

  const displayHops = isThresholdWalk ? hops : agenticHops;

  const carbonCompareData = useMemo(() => {
    if (!form || !decision) return [];
    const before = metrics[form.current_region];
    const after = metrics[decision.chosen_region];
    return [
      {
        name: "Before (original region)",
        region: cityLabel(form.current_region),
        carbon: before?.carbon_gco2_per_kwh ?? null,
      },
      {
        name: "After (destination region)",
        region: cityLabel(decision.chosen_region),
        carbon: after?.carbon_gco2_per_kwh ?? null,
      },
    ];
  }, [form, decision, metrics]);

  const thresholdData = useMemo(() => {
    // carbon_threshold is only ever set by the threshold-walk algorithm
    // (see aiml/threshold_migration.py) - the agentic path has no
    // per-region threshold concept, so skip this chart for those runs
    // rather than showing a threshold bar that's always zero.
    if (!isThresholdWalk) return [];
    return Object.entries(metrics)
      .filter(([, m]) => m.carbon_gco2_per_kwh != null)
      .map(([region, m]) => ({
        region: cityLabel(region),
        actual: m.carbon_gco2_per_kwh,
        threshold: m.carbon_threshold ?? null,
      }));
  }, [metrics, isThresholdWalk]);

  const baselineRankingData = useMemo(() => {
    if (!decision?.baseline_ranking) return [];
    return decision.baseline_ranking.map((r) => ({
      region: cityLabel(r.region),
      fullRegion: r.region,
      score: r.score,
    }));
  }, [decision]);

  if (!result || !decision || (!isThresholdWalk && !isAgentic)) {
    return (
      <>
        <header className="header">
          <h1>Migration Simulation</h1>
          <p className="subtitle">Visualize a migration decision, hop by hop or agent-arbitrated.</p>
        </header>
        <div className="card placeholder">
          No simulation yet. Run either the <strong>Threshold walk</strong> or the{" "}
          <strong>Agentic</strong> algorithm on the <Link to="/">Dashboard</Link> first — this page
          visualizes the resulting migration path, carbon before/after, and migration log.
        </div>
      </>
    );
  }

  const carbonBefore = carbonCompareData[0]?.carbon;
  const carbonAfter = carbonCompareData[1]?.carbon;
  const carbonDelta =
    typeof carbonBefore === "number" && typeof carbonAfter === "number"
      ? carbonBefore - carbonAfter
      : null;

  return (
    <>
      <header className="header">
        <h1>Migration Simulation</h1>
        <p className="subtitle">
          {isThresholdWalk ? (
            <>
              Workload <strong>{form.workload_id}</strong> started in{" "}
              <strong>{regionDisplayName(form.current_region)}</strong> and the threshold walk
              hopped nearest-first until a region passed its own carbon &amp; water thresholds.
            </>
          ) : (
            <>
              Workload <strong>{form.workload_id}</strong> started in{" "}
              <strong>{regionDisplayName(form.current_region)}</strong> and the reasoning agent
              evaluated every feasible candidate at once, then chose{" "}
              <strong>{regionDisplayName(decision.chosen_region)}</strong>
              {decision.agent_overrode_baseline
                ? " — overriding the deterministic weighted baseline."
                : " — agreeing with the deterministic weighted baseline."}
            </>
          )}
        </p>
      </header>

      <div className="card">
        <h2>{isThresholdWalk ? "Hop-by-hop walk" : "Migration path"}</h2>
        <div className="hop-flow">
          {displayHops.map((h, i) => (
            <React.Fragment key={h.region}>
              <div className={`hop-node hop-${h.status}`}>
                <div className="hop-city">{cityLabel(h.region)}</div>
                <div className="hop-state">{h.region}</div>
                <div className="hop-status-label">
                  {h.status === "selected" && "Selected"}
                  {h.status === "skipped" && "Threshold exceeded"}
                  {h.status === "no-data" && "No data available"}
                  {h.status === "unknown" && (isThresholdWalk ? "Not reached" : "Starting region")}
                </div>
              </div>
              {i < displayHops.length - 1 && (
                <div className="hop-arrow">
                  →
                  {typeof displayHops[i + 1].distanceFromPrev === "number" && (
                    <span className="hop-distance">{Math.round(displayHops[i + 1].distanceFromPrev)} km</span>
                  )}
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </div>

      {isAgentic && decision.agent_justification && (
        <div className="card">
          <h2>Agent's justification</h2>
          <p className="monitor-line">{decision.agent_justification}</p>
        </div>
      )}

      {isAgentic && baselineRankingData.length > 0 && (
        <div className="card">
          <h2>Deterministic weighted baseline (what the agent could see)</h2>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={baselineRankingData}>
              <CartesianGrid stroke="var(--panel-border)" vertical={false} />
              <XAxis dataKey="region" tick={{ fill: "var(--muted)", fontSize: 12 }} />
              <YAxis tick={{ fill: "var(--muted)", fontSize: 11 }} />
              <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--panel-border)", borderRadius: 8, fontSize: 12 }} />
              <Bar dataKey="score" name="Weighted score" radius={[6, 6, 0, 0]}>
                {baselineRankingData.map((d) => (
                  <Cell key={d.region} fill={d.fullRegion === decision.chosen_region ? "var(--accent)" : "var(--blue)"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="card">
        <h2>Carbon impact — before vs. after migration</h2>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={carbonCompareData}>
            <CartesianGrid stroke="var(--panel-border)" vertical={false} />
            <XAxis dataKey="region" tick={{ fill: "var(--muted)", fontSize: 12 }} />
            <YAxis tick={{ fill: "var(--muted)", fontSize: 11 }} label={{ value: "gCO2/kWh", angle: -90, position: "insideLeft", fill: "var(--muted)", fontSize: 11 }} />
            <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--panel-border)", borderRadius: 8, fontSize: 12 }} />
            <Bar dataKey="carbon" radius={[6, 6, 0, 0]}>
              {carbonCompareData.map((d, i) => (
                <Cell key={d.name} fill={i === 0 ? "var(--blue)" : "var(--accent)"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
        {carbonDelta != null && (
          <p className="monitor-line">
            {carbonDelta >= 0
              ? `Carbon intensity dropped by ${carbonDelta.toFixed(1)} gCO2/kWh after migration.`
              : `Carbon intensity increased by ${Math.abs(carbonDelta).toFixed(1)} gCO2/kWh — this region was likely already the workload's only feasible option.`}
          </p>
        )}
      </div>

      {thresholdData.length > 0 && (
        <div className="card">
          <h2>Carbon vs. threshold across every region touched</h2>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={thresholdData}>
              <CartesianGrid stroke="var(--panel-border)" vertical={false} />
              <XAxis dataKey="region" tick={{ fill: "var(--muted)", fontSize: 11 }} />
              <YAxis tick={{ fill: "var(--muted)", fontSize: 11 }} />
              <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--panel-border)", borderRadius: 8, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line type="monotone" dataKey="actual" name="Forecasted carbon (gCO2/kWh)" stroke="var(--blue)" strokeWidth={2} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="threshold" name="Region's own threshold" stroke="var(--accent)" strokeWidth={2} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {result.migration_log?.length > 0 && (
        <div className="card">
          <h2>Migration log</h2>
          <ul className="log-list">
            {result.migration_log.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {decision?.trees_to_offset > 0 && (
        <div className="card">
          <h2>Offset from this migration</h2>
          <p>
            {decision.trees_to_offset} trees needed to offset this workload's emissions at its
            new region. <Link to="/trees">See the full trees &amp; offset view →</Link>
          </p>
        </div>
      )}
    </>
  );
}
