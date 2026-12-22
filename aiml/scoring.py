"""
Deterministic multi-objective scoring (PPT: "Apply multi-objective
optimization"). Kept separate from the agent so the same math backs
two different roles:
  1. constraint_filter_node - a hard safety check the LLM agent cannot
     override (an infeasible region is never even offered as a choice).
  2. the agent's `get_weighted_baseline` tool - a transparent starting
     point the agent may accept or reason its way past, but always with
     a stated justification.
"""

from typing import Dict, List, Optional, Tuple


def normalize(values: Dict[str, Optional[float]]) -> Dict[str, float]:
    """Min-max normalize a dict of {region: value} to [0, 1], ignoring None."""
    valid = {k: v for k, v in values.items() if v is not None}
    if not valid:
        return {k: 0.5 for k in values}
    lo, hi = min(valid.values()), max(valid.values())
    if hi == lo:
        return {k: (0.0 if v is not None else 0.5) for k, v in values.items()}
    return {k: ((v - lo) / (hi - lo) if v is not None else 0.5) for k, v in values.items()}


def weighted_ranking(
    metrics: dict, feasible: List[str], weights: Dict[str, float]
) -> List[Tuple[str, float]]:
    """
    Scores each feasible region (0 = best, 1 = worst per objective,
    combined with `weights`) and returns [(region, score), ...] sorted
    best-first. Also writes `sustainability_score` back onto each
    region's metrics dict as a side effect, same as before.
    """
    carbon_n = normalize({s: metrics[s]["carbon_gco2_per_kwh"] for s in feasible})
    water_n = normalize({s: metrics[s]["water_stress_score"] for s in feasible})
    cost_n = normalize({s: metrics[s]["cost_index"] for s in feasible})
    latency_n = normalize({s: metrics[s]["latency_ms"] for s in feasible})

    scores = {}
    for s in feasible:
        score = (
            weights.get("carbon", 0.4) * carbon_n[s]
            + weights.get("water", 0.2) * water_n[s]
            + weights.get("cost", 0.2) * cost_n[s]
            + weights.get("latency", 0.2) * latency_n[s]
        )
        scores[s] = score
        metrics[s]["sustainability_score"] = round(score, 4)

    return sorted(scores.items(), key=lambda kv: kv[1])
