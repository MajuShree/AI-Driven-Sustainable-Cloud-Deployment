"""
Sustainable Cloud Scheduler - LangGraph agentic layer.

Maps the review PPT's algorithm designs onto real graph nodes:
  - "Algorithm for Carbon Prediction"            -> forecasting_node (real RF model)
  - "Algorithm for Sustainable Scheduling"        -> water_node, cost_node,
                                                     latency_node, constraint_filter_node,
                                                     reasoning_agent_node
  - "Algorithm for Dynamic Carbon-Aware Migration"-> monitor_node + conditional
                                                     edge back into scheduling
  - afforestation offset (Proposed System)        -> offset_node
  - actual deployment                              -> migration_node (real Docker,
                                                       falls back to simulation)

Why there's an actual LLM agent here (not just a weighted formula):
`constraint_filter_node` is a deterministic, non-negotiable safety
check - a region that violates the cost/latency limits is never even
offered to the agent as a legal choice. Everything after that is
handed to `reasoning_agent_node`, an LLM agent (via Groq)
that decides the final region itself: it is given every feasible
region's metrics and today's load, plus the deterministic weighted-score
baseline as a reference point, and can agree with it or override it - but it must
always produce a written justification. That's the actual "agentic"
layer; the deterministic math is there so the agent's autonomy can
never violate a hard constraint, only choose among safe options.

Every metric on the state carries its own `*_source` label
(ml_model / estimated_table / unavailable) so nothing downstream
(backend, dashboard, ESG report) can accidentally present an estimate
as a measurement.
"""

import json
import os
from typing import List, Tuple

from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_groq import ChatGroq

from .state import SchedulerState, RegionMetrics
from .scoring import weighted_ranking
from .tools.ml_tools import predict_carbon, get_water_stress
from .config.cost_table import get_cost_index
from .config.latency_table import estimate_latency_ms
from .config.offset_table import trees_and_land_for_offset
from .tools.docker_migration import migrate_workload
from .tools.workload_ledger import record_workload, get_region_cumulative_today

load_dotenv(override=True)

CARBON_SPIKE_THRESHOLD_PCT = 15   # slide 39: "If threshold exceeded"
MAX_AGENT_ATTEMPTS = 3             # retries if the model's reply is unusable
MAX_MONITOR_ITERATIONS = 3        # cap re-scheduling loops so a demo run can't loop forever

_llm = None


def _get_llm() -> ChatGroq:
    """Lazily construct the LLM so importing this module never requires a key -
    only actually running the reasoning agent does."""
    global _llm
    if _llm is None:
        if not os.environ.get("GROQ_API_KEY"):
            raise RuntimeError(
                "GROQ_API_KEY not found. Get a free key at "
                "https://console.groq.com/keys, then put it in a .env file "
                "next to this package (see .env.example)."
            )
        _llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2,
                        reasoning_effort="low")
    return _llm


# ---------------------------------------------------------------------------
# Deterministic data-gathering nodes
# ---------------------------------------------------------------------------

def forecasting_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    metrics = state.get("region_metrics", {})
    for s in req["candidate_regions"] + [req["current_region"]]:
        pred, source = predict_carbon(s)
        metrics.setdefault(s, RegionMetrics(state=s))
        metrics[s]["carbon_gco2_per_kwh"] = pred
        metrics[s]["carbon_source"] = source
    state["region_metrics"] = metrics
    return state


def water_node(state: SchedulerState) -> SchedulerState:
    metrics = state["region_metrics"]
    for s, m in metrics.items():
        m["water_stress_score"] = get_water_stress(s)
    return state


def cost_node(state: SchedulerState) -> SchedulerState:
    metrics = state["region_metrics"]
    for s, m in metrics.items():
        idx, source = get_cost_index(s)
        m["cost_index"] = idx
        m["cost_source"] = source
    return state


def latency_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    metrics = state["region_metrics"]
    for s, m in metrics.items():
        lat, source = estimate_latency_ms(req["current_region"], s)
        m["latency_ms"] = lat
        m["latency_source"] = source
    return state


def constraint_filter_node(state: SchedulerState) -> SchedulerState:
    """
    Hard safety check (non-negotiable, not left to the LLM): rejects any
    candidate that has no carbon forecast at all, or violates the
    request's cost/latency ceilings. Only regions marked feasible=True
    are ever offered to the reasoning agent as legal choices.
    """
    req = state["request"]
    metrics = state["region_metrics"]
    rejected = {}

    for s in req["candidate_regions"]:
        m = metrics[s]
        if m["carbon_gco2_per_kwh"] is None:
            rejected[s] = "No carbon forecast available for this state (no ML input row)."
            m["feasible"] = False
            continue
        if m["cost_index"] is not None and m["cost_index"] > req["max_cost_index"]:
            rejected[s] = f"cost_index {m['cost_index']} exceeds max_cost_index {req['max_cost_index']}"
            m["feasible"] = False
            continue
        if m["latency_ms"] is not None and m["latency_ms"] > req["max_latency_ms"]:
            rejected[s] = f"latency_ms {m['latency_ms']} exceeds max_latency_ms {req['max_latency_ms']}"
            m["feasible"] = False
            continue
        m["feasible"] = True

    state["decision"] = {"rejected_regions": rejected}
    return state


# ---------------------------------------------------------------------------
# The agentic reasoning node - a real tool-calling LLM agent
# ---------------------------------------------------------------------------

def _parse_agent_reply(text: str, feasible: list) -> dict:
    """Read the agent's JSON reply; raise if it is empty or invalid."""
    parsed = json.loads(text)
    if parsed.get("chosen_region") not in feasible:
        raise ValueError(f"invalid region: {parsed.get('chosen_region')}")
    if not parsed.get("justification"):
        raise ValueError("no justification")
    return parsed


def reasoning_agent_node(state: SchedulerState) -> SchedulerState:
    """
    Sustainable Scheduling Decision Agent. The LLM receives every feasible
    region's metrics, today's load and the weighted baseline, then replies
    with a chosen region and a justification as JSON.
    """
    req = state["request"]
    metrics = state["region_metrics"]
    decision = state.get("decision", {})
    rejected = decision.get("rejected_regions", {})

    feasible = [s for s in req["candidate_regions"] if metrics.get(s, {}).get("feasible")]

    if not feasible:
        state["decision"] = {
            "chosen_region": req["current_region"],
            "reason": "No candidate region satisfied the cost/latency constraints - staying put.",
            "rejected_regions": rejected,
            "agent_justification": "No feasible candidates were offered to the agent.",
            "agent_overrode_baseline": False,
        }
        return state

    baseline = weighted_ranking(metrics, feasible, req["weights"])

    fallback_region = baseline[0][0]

    region_lines = []
    for region, score in baseline:
        m = metrics[region]
        load = get_region_cumulative_today(region)
        region_lines.append(
            f"{region}: carbon {m['carbon_gco2_per_kwh']} gCO2/kWh, "
            f"water stress {m['water_stress_score']}, "
            f"cost index {m['cost_index']}, latency {m['latency_ms']} ms, "
            f"baseline score {score:.4f} (lower is better), "
            f"already today: {load['workload_count']} workload(s), "
            f"{load['total_kwh']:.1f} kWh"
        )

    system = SystemMessage(content=(
        "You are a sustainable cloud scheduling agent. Pick one region for "
        "the workload, balancing carbon, water stress, cost, latency and the "
        "load each region already has today. You may override the baseline. "
        "Reply only with a JSON object with these keys: chosen_region (exactly "
        f"one of {feasible}), agrees_with_baseline (true or false), "
        "justification (1-2 short sentences citing numbers)."
    ))
    human = HumanMessage(content=(
        f"Workload: {req['workload_id']} ({req['cpu_cores']} cores, "
        f"{req['memory_gb']}GB RAM, ~{req['estimated_kwh']}kWh). "
        f"Current region: {req['current_region']}. "
        f"Weights: {req['weights']}.\n"
        "Regions:\n" + "\n".join(region_lines)
    ))

    llm = _get_llm().bind(response_format={"type": "json_object"})
    parsed = None
    error_text = None
    for attempt in range(MAX_AGENT_ATTEMPTS):
        try:
            reply = llm.invoke([system, human])
            parsed = _parse_agent_reply(reply.content, feasible)
            break
        except Exception as e:
            error_text = repr(e)
            print(f"Agent attempt {attempt + 1} failed: {error_text}")

    if parsed is None:
        parsed = {
            "chosen_region": fallback_region,
            "agrees_with_baseline": True,
            "justification": f"Agent failed, used the baseline. Error: {error_text[:300]}",
        }
    chosen = parsed["chosen_region"]

    current = req["current_region"]
    current_carbon = metrics.get(current, {}).get("carbon_gco2_per_kwh")
    chosen_carbon = metrics[chosen]["carbon_gco2_per_kwh"]
    carbon_saved = (
        current_carbon - chosen_carbon
        if (current_carbon is not None and chosen_carbon is not None)
        else None
    )

    state["decision"] = {
        "chosen_region": chosen,
        "reason": f"Agent decision (deterministic baseline top pick was '{fallback_region}').",
        "rejected_regions": rejected,
        "carbon_saved_gco2_per_kwh": carbon_saved,
        "agent_justification": parsed["justification"],
        "agent_overrode_baseline": chosen != fallback_region,
        "baseline_ranking": [{"region": s, "score": round(score, 4)} for s, score in baseline],
    }
    return state


# ---------------------------------------------------------------------------
# Offset / migration / monitoring nodes
# ---------------------------------------------------------------------------

def offset_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    decision = state["decision"]
    saved = decision.get("carbon_saved_gco2_per_kwh")
    trees, hectares, basis = trees_and_land_for_offset(saved, req["estimated_kwh"])
    decision["trees_to_offset"] = trees
    decision["offset_basis"] = basis + (f" (~{hectares} ha)" if trees else "")
    state["decision"] = decision
    return state


def migration_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    decision = state["decision"]
    target = decision["chosen_region"]
    log = state.get("migration_log", [])

    if target == req["current_region"]:
        log.append(f"No migration needed - '{target}' is already the deployment region.")
        state["migration_executed"] = False
    else:
        result = migrate_workload(
            req["workload_id"], target,
            image=req.get("workload_image"),
            docker_run_args=req.get("workload_docker_args"),
        )
        log.extend(result)
        state["migration_executed"] = not any(l.startswith("ERROR") for l in result)

    state["migration_log"] = log

    # Record this workload into the persistent ledger regardless of
    # whether it migrated or stayed - staying still consumes energy at
    # `target`, and the next workload's decision (agent or threshold
    # walk) needs to see that this one already happened today.
    target_metrics = state["region_metrics"].get(target, {})
    record_workload(
        workload_id=req["workload_id"],
        region=target,
        algorithm="weighted_agentic",
        kwh=req["estimated_kwh"],
        carbon_gco2_per_kwh=target_metrics.get("carbon_gco2_per_kwh"),
        trees_offset=decision.get("trees_to_offset", 0),
    )
    decision["region_cumulative_load_after"] = get_region_cumulative_today(target)
    state["decision"] = decision
    return state


def monitor_node(state: SchedulerState) -> SchedulerState:
    """
    Re-checks carbon in the currently deployed region against its value
    at scheduling time ("Monitor real-time carbon intensity / Detect
    carbon spike", slide 39). This demo has no live feed, so it re-runs
    the same deterministic forecast - wire a real polling interval + live
    weather feed here for an actual production loop.
    """
    target = state["decision"]["chosen_region"]
    pred, _ = predict_carbon(target)
    baseline = state["region_metrics"][target]["carbon_gco2_per_kwh"]

    iterations = state.get("monitor_iterations", 0) + 1
    state["monitor_iterations"] = iterations

    if baseline and pred and pred > baseline * (1 + CARBON_SPIKE_THRESHOLD_PCT / 100):
        state["spike_detected"] = True
    else:
        state["spike_detected"] = False
    return state


def _route_after_monitor(state: SchedulerState):
    if state.get("spike_detected") and state.get("monitor_iterations", 0) < MAX_MONITOR_ITERATIONS:
        return "forecasting_node"
    return END


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

def build_graph():
    graph = StateGraph(SchedulerState)

    graph.add_node("forecasting_node", forecasting_node)
    graph.add_node("water_node", water_node)
    graph.add_node("cost_node", cost_node)
    graph.add_node("latency_node", latency_node)
    graph.add_node("constraint_filter_node", constraint_filter_node)
    graph.add_node("reasoning_agent_node", reasoning_agent_node)
    graph.add_node("offset_node", offset_node)
    graph.add_node("migration_node", migration_node)
    graph.add_node("monitor_node", monitor_node)

    graph.set_entry_point("forecasting_node")
    graph.add_edge("forecasting_node", "water_node")
    graph.add_edge("water_node", "cost_node")
    graph.add_edge("cost_node", "latency_node")
    graph.add_edge("latency_node", "constraint_filter_node")
    graph.add_edge("constraint_filter_node", "reasoning_agent_node")
    graph.add_edge("reasoning_agent_node", "offset_node")
    graph.add_edge("offset_node", "migration_node")
    graph.add_edge("migration_node", "monitor_node")
    graph.add_conditional_edges(
        "monitor_node", _route_after_monitor,
        {"forecasting_node": "forecasting_node", END: END},
    )

    return graph.compile()