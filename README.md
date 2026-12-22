
<img width="1568" height="754" alt="image" src="https://github.com/user-attachments/assets/19b99ae6-b1f4-483a-8fe2-75d503aff1c7" />

# 🌱 AI-Driven Sustainable Cloud Deployment

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agentic%20scheduling-1C3C3C)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

A carbon- and water-aware workload scheduler for Indian cloud regions.
A **deterministic safety layer** filters out any region that breaks
hard cost/latency limits — then a **tool-calling LLM agent** picks the
final region from what's left, and has to justify agreeing with or
overriding the computed baseline. Nothing is guessed: every metric on
the dashboard is tagged with exactly where it came from, so an
estimate can never be mistaken for a measurement.

> Built as a class project. Every "real data" claim below is backed by
> a cited source in the relevant file's docstring — see
> [Cost data](#-cost-data-real-not-a-placeholder) and
> [Threshold walk](#threshold-walk--the-actual-algorithm) for the two
> most load-bearing examples.

![Agent decision panel showing the reasoning agent's justification](docs/screenshots/agent-decision.png)
*The agentic path (`/schedule`): the LLM inspects the deterministic
baseline and each region's live metrics, then explains its decision in
its own words — citing the actual numbers, not generic reasoning.*

---

## Contents

- [Repo layout](#repo-layout)
- [How a request flows through the graph](#how-a-request-flows-through-the-graph)
- [Why there's an LLM agent, not just a formula](#why-theres-an-llm-agent-not-just-a-formula)
- [Running it](#running-it)
- [Two scheduling algorithms, pick one per request](#two-scheduling-algorithms-pick-one-per-request)
- [Every metric is source-tagged](#every-metric-is-source-tagged)
- [Cost data (real, not a placeholder)](#-cost-data-real-not-a-placeholder)
- [Workload ledger (persistent, cumulative load tracking)](#workload-ledger-persistent-cumulative-load-tracking)
- [The agentic layer, extended](#the-agentic-layer-extended)

---

## Repo layout

Three independent folders:

```
aiml/       <- ML model (RF/XGBoost) + LangGraph agentic scheduling layer
backend/    <- FastAPI wrapping the aiml graph as an HTTP API
frontend/   <- React (Vite) dashboard
```

**What's inside `aiml/`:**

| Path | What it does |
|---|---|
| `models/` | Trained model artifacts (`rf_carbon_model.pkl`, `xgb_carbon_model.json`, `label_encoders.pkl`, `feature_cols.pkl`) plus the two CSVs the agent needs at inference time |
| `tools/ml_tools.py` | Loads those artifacts, exposes `predict_carbon(region)` / `get_water_stress(region)` |
| `config/cost_table.py`, `config/latency_table.py`, `config/offset_table.py` | Clearly-labeled lookup tables — real where a citable source exists, honestly flagged `estimated`/`unavailable` where it doesn't (see docstrings) |
| `tools/docker_migration.py` | Runs a real `docker run` if Docker is installed, otherwise logs a simulated migration |
| `scoring.py` | Deterministic multi-objective weighted scoring (min-max normalized carbon/water/cost/latency) |
| `graph.py` | The LangGraph graph — see flow diagram below |
| `threshold_migration.py` | The alternate, stateful "threshold walk" algorithm — see [below](#two-scheduling-algorithms-pick-one-per-request) |
| `run_demo.py` | CLI demo, no backend needed |

## How a request flows through the graph

```mermaid
flowchart LR
    A[forecasting] --> B[water]
    B --> C[cost]
    C --> D[latency]
    D --> E{constraint_filter}
    E -->|feasible regions only| F[reasoning_agent]
    F --> G[offset]
    G --> H[migration]
    H --> I{monitor}
    I -->|carbon spike detected| A
    I -->|no spike| J[END]
```

`constraint_filter` is the only hard gate in the whole graph — a
region that breaks the cost/latency limits never even reaches
`reasoning_agent` as an option. Everything downstream of the filter
is either deterministic bookkeeping (`offset`, `migration`) or the
agent itself.

## Why there's an LLM agent, not just a formula

`constraint_filter_node` is a **deterministic, non-negotiable** safety
check — a region that breaks the cost/latency limits is never even
offered to the agent as a choice. Everything after that goes to
`reasoning_agent_node`: a tool-calling LLM agent (Groq) that can call
`get_region_metrics`, `get_weighted_baseline`, and
`get_region_cumulative_load` as many times as it wants, then must call
`submit_decision` — itself a real tool, not a hand-parsed text blob —
with its chosen region **and a written justification**. It may agree
with the deterministic baseline or override it, but never silently.
That's the actual agentic layer; the math underneath it is there so
the agent's autonomy can never violate a hard constraint.

## Running it

**1. Backend**
```bash
cd backend
pip install -r ../aiml/requirements.txt
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Swagger docs at http://localhost:8000/docs

- `POST /schedule-threshold-walk` works immediately, no setup needed —
  it's fully deterministic, no LLM involved.
- `POST /schedule` (the agentic, LLM-arbitrated path) needs a free Groq
  key: copy `aiml/.env.example` to `aiml/.env` and paste in a real key
  from https://console.groq.com/keys. Without it, `/schedule` returns a
  clear 500 error explaining what's missing rather than a stack trace.

**2. Frontend**
```bash
cd frontend
npm install
npm run dev
```
Opens at http://localhost:5173 and proxies `/api/*` to the backend on
port 8000 (see `vite.config.js`).

**3. Quick sanity check without the frontend** — useful to verify the
backend is actually working before wiring up a key:
```bash
curl -X POST http://localhost:8000/schedule-threshold-walk \
  -H "Content-Type: application/json" \
  -d '{"workload_id":"test-1","current_region":"Maharashtra",
       "candidate_regions":["Gujarat","Karnataka","Telangana","Tamil Nadu","Madhya Pradesh"],
       "cpu_cores":4,"memory_gb":16,"estimated_kwh":120.0,
       "max_cost_index":1.5,"max_latency_ms":200.0,"weights":{}}'

curl http://localhost:8000/region-load
```
Run the same request twice with different `workload_id`s and you
should see `region_cumulative_load_after` and `/region-load` reflect
both workloads — confirming the persistent ledger is actually
accumulating across requests, not resetting each time.

## Two scheduling algorithms, pick one per request

`graph.py` (weighted / agentic) and `threshold_migration.py`
(threshold walk) are two DIFFERENT algorithms sitting on the same ML
model and tools. They answer different questions:

| | `graph.py` → `POST /schedule` | `threshold_migration.py` → `POST /schedule-threshold-walk` |
|---|---|---|
| Looks at | All candidate regions at once | One region at a time, nearest-first |
| Picks by | Weighted multi-objective score, LLM may override | First region whose carbon/water is within its own threshold |
| State across requests | None — stateless | **Stateful** — `aiml/region_thresholds.json` persists and tightens after every migration |
| Needs Groq API key | Yes | No |

### Threshold walk — the actual algorithm

1. Check the workload's **current** region against its own carbon and
   water thresholds.
2. Within threshold → stays, no migration.
3. Over threshold → don't scan everything at once — hop to the
   **nearest** candidate region (real geographic distance between
   state capitals, `tools/geo.py`) and check its thresholds.
4. Repeat until one region passes, or the list runs out.
5. On migration, that region's carbon threshold is **tightened by 3%**
   and persisted to `aiml/region_thresholds.json` — the next
   workload's walk checks the updated, stricter bar, not the
   original one.
6. Trees to offset = the carbon this workload actually **emits at its
   new region** (`carbon_intensity × its own kWh`), not a comparative
   saving vs. anywhere else.

Thresholds start from real data, not arbitrary numbers:
- carbon threshold = that region's own historical mean
  `carbon_intensity_est` (from `master_timeseries.csv`)
- water threshold = 3.0 for every region — WRI Aqueduct's own
  published boundary between "Medium-High" and "High" water-stress
  risk bands

Reset the learned thresholds back to the statistical defaults with:
```python
from aiml.tools.threshold_store import reset_thresholds
reset_thresholds()
```

## Every metric is source-tagged

Every number in `region_metrics` carries a `*_source` field:

| Tag | Meaning |
|---|---|
| `ml_model` | Came from the trained RF model |
| `measured` | A real, cited external data point (see [Cost data](#-cost-data-real-not-a-placeholder)) |
| `estimated_table` | An illustrative placeholder table (latency, tree-offset constants) — see each config file's docstring for what real data source should replace it |
| `unavailable` | No data existed for that state at all |

This means the dashboard/ESG report can never present an estimate as a
measurement, matching the same honesty principle already used in
`02_train_model.py`.

## 💰 Cost data (real, not a placeholder)

`config/cost_table.py` used to return a flat `1.0` for every state —
cost could never actually affect a decision. It now uses AWS's own
published on-demand pricing for `m6i.xlarge` (a standard general-
purpose instance) in the only two Indian states that actually contain
a real cloud region: **Maharashtra** (AWS ap-south-1, Mumbai) and
**Telangana** (AWS ap-south-2, Hyderabad), both ~5% above AWS's
cheapest baseline region. Source and snapshot date are in the file's
docstring — re-pull it periodically, pricing changes.

Every other state has no real per-state cloud pricing to report (no
provider has a region there), so `get_cost_index` honestly returns the
neutral default tagged `unavailable` rather than a guess. Do not
replace that default with an invented number — extend
`COST_INDEX_OVERRIDES` only when you have a citable source.

## Workload ledger (persistent, cumulative load tracking)

Previously, every `/schedule` and `/schedule-threshold-walk` call was
almost fully stateless — the only persisted state was a single
tightened carbon-threshold number per region
(`region_thresholds.json`). There was no way to know that, say, four
workloads had already landed in Maharashtra this morning before a
fifth was scheduled this evening, and `trees_to_offset` was computed
per-workload only, with no running total.

`aiml/tools/workload_ledger.py` (SQLite, `aiml/workload_ledger.db`)
fixes this: every workload that is actually scheduled — by either
algorithm, whether it migrates or stays put — is logged with its
region, kWh, CO2 emitted, and trees owed. `get_region_cumulative_today`
gives real running totals per region, exposed two ways:

- **As an agent tool** (`get_region_cumulative_load`) — the reasoning
  agent in `graph.py` can query how loaded a candidate region already
  is today before committing more workload to it, and is instructed to
  do so before finalizing a decision.
- **As an API endpoint** — `GET /region-load/<region>` and
  `GET /region-load` (all regions, busiest first) for a dashboard.

This intentionally tracks **carbon/kWh only, not water**. No real
per-state Indian water-usage dataset exists to convert kWh into liters
honestly (see `tools/renewable.py` and the project's own research —
CEEW's 2025 report on India's data centres notes most state policies
don't even publish a WUE standard). Faking that conversion would be
worse than not having the feature. The real, static, per-state WRI
Aqueduct `water_stress_score` continues to be used as-is in every
scoring decision; only the *cumulative* layer is carbon/kWh-only, and
that's an honest reflection of available data, not an oversight.

## The agentic layer, extended

The reasoning agent could previously only inspect a region's
instantaneous metrics (`get_region_metrics`) and the deterministic
weighted baseline (`get_weighted_baseline`). It now also has
`get_region_cumulative_load`, giving it access to information the
deterministic baseline has no way to consider: a region can look ideal
on instantaneous carbon/water/cost/latency while already carrying
several workloads' worth of load today. The agent is explicitly
instructed to check this before finalizing a decision, and its
required justification is expected to cite the actual numbers the
tools returned — not generic reasoning.
