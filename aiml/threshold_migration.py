"""
Sequential threshold-walk migration - implements this specific algorithm:

  1. Check the workload's CURRENT region against its own carbon/water
     thresholds.
  2. If within threshold, it stays - no migration.
  3. If any threshold is exceeded, don't scan every candidate at once -
     walk to the NEXT NEAREST region (real geographic distance, see
     tools/geo.py) and check ITS thresholds.
  4. Repeat until a region passes, or the candidate list is exhausted.
  5. On migration, PERSIST a tightened threshold for the destination
     region (tools/threshold_store.py) so the next workload's walk
     checks the updated bar, not the original one.
  6. Compute trees needed to offset the carbon this workload actually
     emits at wherever it lands (tools/workload_offset.py).

This is a different algorithm from graph.py's weighted-scoring /
LLM-arbitrated approach, which looks at all candidates at once. Use
whichever matches what your review actually asks for - see README.
"""

from typing import List

from .state import SchedulerState, RegionMetrics
from .tools.ml_tools import predict_carbon, get_water_stress
from .tools.renewable import get_renewable_share
from .tools.threshold_store import get_thresholds, tighten_after_migration
from .tools.geo import nearest_first
from .tools.workload_offset import trees_for_workload_emissions
from .tools.docker_migration import migrate_workload
from .tools.workload_ledger import record_workload, get_region_cumulative_today

from langgraph.graph import StateGraph, END


def _walk_order(current_region: str, candidate_regions: List[str]) -> List[str]:
    others = [r for r in candidate_regions if r != current_region]
    ordered_others = [r for r, _dist in nearest_first(current_region, others)]
    return [current_region] + ordered_others


def threshold_walk_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    metrics = state.get("region_metrics", {})
    walk_log = []
    chosen = None

    for region in _walk_order(req["current_region"], req["candidate_regions"]):
        carbon_pred, carbon_source = predict_carbon(region)
        water_val = get_water_stress(region)
        renew_val, renew_source = get_renewable_share(region)
        th = get_thresholds(region)

        metrics.setdefault(region, RegionMetrics(state=region))
        metrics[region].update({
            "carbon_gco2_per_kwh": carbon_pred, "carbon_source": carbon_source,
            "water_stress_score": water_val,
            "carbon_threshold": th["carbon"], "water_threshold": th["water"],
            "renewable_share_pct": renew_val, "renewable_source": renew_source,
        })

        if carbon_pred is None or th["carbon"] is None:
            walk_log.append(f"{region}: SKIPPED - no carbon data/threshold available for this state.")
            continue

        carbon_ok = carbon_pred <= th["carbon"]
        water_ok = (water_val is None) or (water_val <= th["water"])
        # renewable check is inert until tools/renewable.py returns real data
        renew_ok = True if renew_val is None else True

        if carbon_ok and water_ok and renew_ok:
            walk_log.append(
                f"{region}: OK — carbon {carbon_pred:.1f} <= threshold {th['carbon']:.1f} gCO2/kWh, "
                f"water {water_val if water_val is not None else 'n/a'} <= threshold {th['water']}. SELECTED."
            )
            metrics[region]["feasible"] = True
            chosen = region
            break
        else:
            reasons = []
            if not carbon_ok:
                reasons.append(f"carbon {carbon_pred:.1f} > threshold {th['carbon']:.1f}")
            if not water_ok:
                reasons.append(f"water {water_val:.2f} > threshold {th['water']}")
            metrics[region]["feasible"] = False
            walk_log.append(f"{region}: threshold exceeded ({'; '.join(reasons)}) — hopping to next nearest region.")

    if chosen is None:
        chosen = req["current_region"]
        walk_log.append(
            f"No region in the walk satisfied thresholds — staying at '{chosen}' "
            f"(may itself be over threshold; nothing better was found)."
        )
        reason = "Exhausted candidate list without finding a region under threshold."
    else:
        reason = f"First region under threshold walking nearest-first from '{req['current_region']}'."

    state["region_metrics"] = metrics
    state["walk_log"] = walk_log
    state["decision"] = {
        "chosen_region": chosen,
        "reason": reason,
        "walk_order": _walk_order(req["current_region"], req["candidate_regions"]),
    }
    return state


def offset_node(state: SchedulerState) -> SchedulerState:
    req = state["request"]
    decision = state["decision"]
    chosen_metrics = state["region_metrics"][decision["chosen_region"]]
    trees, hectares, basis = trees_for_workload_emissions(
        chosen_metrics.get("carbon_gco2_per_kwh"), req["estimated_kwh"]
    )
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
        log.append(f"No migration needed - workload stays in '{target}'.")
        state["migration_executed"] = False
    else:
        result = migrate_workload(
            req["workload_id"], target,
            image=req.get("workload_image"),
            docker_run_args=req.get("workload_docker_args"),
        )
        log.extend(result)
        migrated_ok = not any(l.startswith("ERROR") for l in result)
        state["migration_executed"] = migrated_ok
        if migrated_ok:
            # Persist the tightened threshold so the NEXT workload's walk
            # checks the updated bar for this region, not the original one.
            tighten_after_migration(target)
            log.append(f"Threshold for '{target}' tightened for future workloads "
                       f"(persisted to aiml/region_thresholds.json).")

    state["migration_log"] = log

    # Same persistent ledger used by the agentic /schedule path - so a
    # workload placed via either algorithm counts toward the same
    # region's cumulative load for whichever one runs next.
    target_metrics = state["region_metrics"].get(target, {})
    record_workload(
        workload_id=req["workload_id"],
        region=target,
        algorithm="threshold_walk",
        kwh=req["estimated_kwh"],
        carbon_gco2_per_kwh=target_metrics.get("carbon_gco2_per_kwh"),
        trees_offset=decision.get("trees_to_offset", 0),
    )
    decision["region_cumulative_load_after"] = get_region_cumulative_today(target)
    state["decision"] = decision
    return state


def build_threshold_walk_graph():
    graph = StateGraph(SchedulerState)
    graph.add_node("threshold_walk_node", threshold_walk_node)
    graph.add_node("offset_node", offset_node)
    graph.add_node("migration_node", migration_node)

    graph.set_entry_point("threshold_walk_node")
    graph.add_edge("threshold_walk_node", "offset_node")
    graph.add_edge("offset_node", "migration_node")
    graph.add_edge("migration_node", END)

    return graph.compile()


_compiled = None


def run_threshold_walk(request: dict) -> dict:
    global _compiled
    if _compiled is None:
        _compiled = build_threshold_walk_graph()
    initial_state: SchedulerState = {
        "request": request,
        "region_metrics": {},
        "migration_log": [],
    }
    return _compiled.invoke(initial_state)


if __name__ == "__main__":
    demo_request = {
        "workload_id": "demo-threshold-walk",
        "current_region": "Maharashtra",
        "candidate_regions": ["Gujarat", "Karnataka", "Telangana", "Tamil Nadu", "Madhya Pradesh"],
        "cpu_cores": 4, "memory_gb": 16, "estimated_kwh": 120.0,
        "max_cost_index": 1.5, "max_latency_ms": 200.0,
        "weights": {},
    }
    result = run_threshold_walk(demo_request)

    print("\n=== WALK LOG ===")
    for line in result["walk_log"]:
        print(f"  {line}")

    print("\n=== DECISION ===")
    print(result["decision"])

    print("\n=== MIGRATION LOG ===")
    for line in result["migration_log"]:
        print(f"  {line}")
