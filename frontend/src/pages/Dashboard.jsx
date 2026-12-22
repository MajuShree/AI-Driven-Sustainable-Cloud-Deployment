import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchRegions, runSchedule, runThresholdWalk } from "../api";
import { useApp } from "../context/AppContext.jsx";
import { regionDisplayName, badgesFor } from "../regionMeta.js";

const DEFAULT_WEIGHTS = { carbon: 0.45, water: 0.2, cost: 0.2, latency: 0.15 };

function SourceTag({ source }) {
  if (!source) return null;
  const label =
    source === "ml_model" ? "ML model" :
    source === "estimated_table" ? "estimated" :
    source === "measured" ? "measured (real)" :
    source === "unavailable" ? "no data" :
    source;
  return <span className={`tag tag-${source}`}>{label}</span>;
}

function RegionLabel({ state }) {
  const badges = badgesFor(state);
  return (
    <span className="region-label">
      {regionDisplayName(state)}
      {badges.map((b) => (
        <span key={b} className="cloud-badge" title="Real hyperscaler region hosted in this state">
          {b}
        </span>
      ))}
    </span>
  );
}

export default function Dashboard() {
  const { regions, setRegions, lastRun, setLastRun } = useApp();
  const [form, setForm] = useState(
    lastRun?.form || {
      workload_id: "demo-workload-1",
      current_region: "Maharashtra",
      candidate_regions: ["Karnataka", "Tamil Nadu", "Gujarat", "Telangana"],
      cpu_cores: 4,
      memory_gb: 16,
      estimated_kwh: 120,
      max_cost_index: 1.5,
      max_latency_ms: 200,
      weights: DEFAULT_WEIGHTS,
      workload_image: "",
      workload_docker_args_text: "",
    }
  );
  const [result, setResult] = useState(lastRun?.result || null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [algorithm, setAlgorithm] = useState(lastRun?.algorithm || "threshold-walk");

  useEffect(() => {
    fetchRegions()
      .then(setRegions)
      .catch((e) => setError(e.message));
  }, [setRegions]);

  function toggleCandidate(region) {
    setForm((f) => {
      const has = f.candidate_regions.includes(region);
      return {
        ...f,
        candidate_regions: has
          ? f.candidate_regions.filter((r) => r !== region)
          : [...f.candidate_regions, region],
      };
    });
  }

  function updateWeight(key, value) {
    setForm((f) => ({ ...f, weights: { ...f.weights, [key]: Number(value) } }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    const payload = {
      ...form,
      workload_image: form.workload_image?.trim() || undefined,
      workload_docker_args: form.workload_docker_args_text?.trim()
        ? form.workload_docker_args_text.trim().split(/\s+/)
        : undefined,
    };
    delete payload.workload_docker_args_text;
    try {
      const data = algorithm === "threshold-walk"
        ? await runThresholdWalk(payload)
        : await runSchedule(payload);
      setResult(data);
      setLastRun({ form, algorithm, result: data });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const decision = result?.decision;
  const metrics = result?.region_metrics || {};

  return (
    <>
      <header className="header">
        <h1>Sustainable Cloud Scheduler</h1>
        <p className="subtitle">
          Carbon + water aware workload placement across Indian cloud regions
        </p>
      </header>

      <div className="layout">
        <form className="card form-card" onSubmit={handleSubmit}>
          <h2>Workload request</h2>

          <fieldset>
            <legend>Scheduling algorithm</legend>
            <div className="algo-toggle">
              <label className={`algo-option ${algorithm === "threshold-walk" ? "active" : ""}`}>
                <input
                  type="radio" name="algorithm" value="threshold-walk"
                  checked={algorithm === "threshold-walk"}
                  onChange={() => setAlgorithm("threshold-walk")}
                />
                Threshold walk (nearest-first, adaptive)
              </label>
              <label className={`algo-option ${algorithm === "weighted" ? "active" : ""}`}>
                <input
                  type="radio" name="algorithm" value="weighted"
                  checked={algorithm === "weighted"}
                  onChange={() => setAlgorithm("weighted")}
                />
                Weighted / agent (all candidates at once)
              </label>
            </div>
          </fieldset>

          <label>
            Workload ID
            <input
              value={form.workload_id}
              onChange={(e) => setForm({ ...form, workload_id: e.target.value })}
            />
          </label>

          <label>
            Docker image (optional)
            <input
              placeholder="hello-world (default demo image)"
              value={form.workload_image}
              onChange={(e) => setForm({ ...form, workload_image: e.target.value })}
            />
          </label>

          <label>
            Extra `docker run` flags (optional, space-separated)
            <input
              placeholder="-p 8080:80 --restart unless-stopped"
              value={form.workload_docker_args_text}
              onChange={(e) => setForm({ ...form, workload_docker_args_text: e.target.value })}
            />
          </label>

          <label>
            Current region
            <select
              value={form.current_region}
              onChange={(e) => setForm({ ...form, current_region: e.target.value })}
            >
              {regions.map((r) => (
                <option key={r} value={r}>{regionDisplayName(r)}</option>
              ))}
            </select>
          </label>

          <fieldset>
            <legend>Candidate regions</legend>
            <div className="region-grid">
              {regions.map((r) => (
                <label key={r} className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={form.candidate_regions.includes(r)}
                    onChange={() => toggleCandidate(r)}
                  />
                  {regionDisplayName(r)}
                </label>
              ))}
            </div>
          </fieldset>

          <div className="grid-2">
            <label>
              CPU cores
              <input
                type="number"
                value={form.cpu_cores}
                onChange={(e) => setForm({ ...form, cpu_cores: Number(e.target.value) })}
              />
            </label>
            <label>
              Memory (GB)
              <input
                type="number"
                value={form.memory_gb}
                onChange={(e) => setForm({ ...form, memory_gb: Number(e.target.value) })}
              />
            </label>
            <label>
              Estimated kWh
              <input
                type="number"
                value={form.estimated_kwh}
                onChange={(e) => setForm({ ...form, estimated_kwh: Number(e.target.value) })}
              />
            </label>
            <label>
              Max cost index
              <input
                type="number"
                step="0.05"
                value={form.max_cost_index}
                onChange={(e) => setForm({ ...form, max_cost_index: Number(e.target.value) })}
              />
            </label>
            <label>
              Max latency (ms)
              <input
                type="number"
                value={form.max_latency_ms}
                onChange={(e) => setForm({ ...form, max_latency_ms: Number(e.target.value) })}
              />
            </label>
          </div>

          <fieldset>
            <legend>Objective weights</legend>
            {Object.keys(DEFAULT_WEIGHTS).map((key) => (
              <label key={key} className="weight-row">
                {key} ({form.weights[key].toFixed(2)})
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={form.weights[key]}
                  onChange={(e) => updateWeight(key, e.target.value)}
                />
              </label>
            ))}
          </fieldset>

          <button type="submit" disabled={loading || form.candidate_regions.length === 0}>
            {loading ? "Running agentic graph..." : "Run scheduler"}
          </button>

          {error && <p className="error">{error}</p>}
        </form>

        <div className="results">
          {!result && !loading && (
            <div className="card placeholder">
              Submit a workload request to see the agent's decision, region metrics,
              migration log, and afforestation offset. Once you have a result, check
              the <Link to="/migration">Migration Simulation</Link> and{" "}
              <Link to="/trees">Trees &amp; Offset</Link> pages for visualizations.
            </div>
          )}

          {decision && (
            <div className="card decision-card">
              <h2>Decision</h2>
              <p className="chosen-region"><RegionLabel state={decision.chosen_region} /></p>
              <p>{decision.reason}</p>

              {decision.agent_justification && (
                <div className="agent-box">
                  <div className="agent-box-header">
                    Agent reasoning
                    {decision.agent_overrode_baseline && (
                      <span className="tag tag-override">overrode baseline</span>
                    )}
                  </div>
                  <p>{decision.agent_justification}</p>
                </div>
              )}

              {decision.baseline_ranking && (
                <div className="baseline-ranking">
                  <strong>Deterministic baseline ranking:</strong>
                  <ol>
                    {decision.baseline_ranking.map((b) => (
                      <li key={b.region}><RegionLabel state={b.region} /> — score {b.score}</li>
                    ))}
                  </ol>
                </div>
              )}

              {typeof decision.carbon_saved_gco2_per_kwh === "number" && (
                <p>Carbon saved: {decision.carbon_saved_gco2_per_kwh.toFixed(1)} gCO2/kWh</p>
              )}

              {decision.trees_to_offset > 0 && (
                <p>
                  Afforestation offset: <strong>{decision.trees_to_offset} trees</strong> —{" "}
                  {decision.offset_basis} · see the <Link to="/trees">Trees &amp; Offset</Link> page
                </p>
              )}

              {decision.rejected_regions && Object.keys(decision.rejected_regions).length > 0 && (
                <div className="rejected-box">
                  <strong>Rejected candidates:</strong>
                  <ul>
                    {Object.entries(decision.rejected_regions).map(([region, reason]) => (
                      <li key={region}><strong><RegionLabel state={region} />:</strong> {reason}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {Object.keys(metrics).length > 0 && (
            <div className="card">
              <h2>Region metrics</h2>
              <table>
                <thead>
                  <tr>
                    <th>Region</th>
                    <th>Carbon (gCO2/kWh)</th>
                    <th>Water stress</th>
                    <th>Cost index</th>
                    <th>Latency (ms)</th>
                    <th>Score</th>
                    <th>Feasible</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(metrics).map(([region, m]) => (
                    <tr key={region} className={region === decision?.chosen_region ? "row-chosen" : ""}>
                      <td><RegionLabel state={region} /></td>
                      <td>
                        {m.carbon_gco2_per_kwh?.toFixed(1) ?? "—"} <SourceTag source={m.carbon_source} />
                      </td>
                      <td>{m.water_stress_score?.toFixed(2) ?? "—"}</td>
                      <td>
                        {m.cost_index?.toFixed(2) ?? "—"} <SourceTag source={m.cost_source} />
                      </td>
                      <td>
                        {m.latency_ms?.toFixed(1) ?? "—"} <SourceTag source={m.latency_source} />
                      </td>
                      <td>{m.sustainability_score ?? "—"}</td>
                      <td>{m.feasible ? "✓" : "✗"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {result?.walk_log?.length > 0 && (
            <div className="card">
              <h2>Threshold walk (nearest-first)</h2>
              <ul className="log-list">
                {result.walk_log.map((line, i) => (
                  <li key={i} className={line.includes("SELECTED") ? "walk-selected" : line.includes("exceeded") ? "walk-skipped" : ""}>
                    {line}
                  </li>
                ))}
              </ul>
              {result.decision?.walk_order && (
                <p className="monitor-line">
                  Walk order (nearest to farthest):{" "}
                  {result.decision.walk_order.map(regionDisplayName).join(" → ")}
                </p>
              )}
              <p className="monitor-line">
                <Link to="/migration">See this walk as a visual simulation →</Link>
              </p>
            </div>
          )}

          {result?.migration_log?.length > 0 && (
            <div className="card">
              <h2>Migration log</h2>
              <ul className="log-list">
                {result.migration_log.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
              <p className="monitor-line">
                Monitor iterations: {result.monitor_iterations} · Spike detected:{" "}
                {result.spike_detected ? "yes" : "no"}
              </p>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
