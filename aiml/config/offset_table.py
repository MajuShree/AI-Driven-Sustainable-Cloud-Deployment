"""
Afforestation offset estimate (Proposed System slide: "Calculates
afforestation offsets - trees & land required").

CO2_KG_PER_TREE_PER_YEAR = 21.77 kg is the commonly cited average
annual CO2 sequestration of a mature tree over ~40 years of growth
(U.S. EPA household-emissions-equivalence methodology, widely reused
by afforestation-offset calculators). It's a population average, not
species/India-specific - swap in an ICFRE or state forest department
figure for a real Indian afforestation species if you want a more
defensible number for the review.

This constant is intentionally the same one used in
workload_offset.py (the threshold-walk offset path) so that offset
figures from both scheduling algorithms are directly comparable.

Both this constant and the planting density below are placeholders
labeled "estimated_table" - swap in cited, region-specific figures
before using this for an actual ESG report.
"""

import math
from typing import Optional, Tuple

TREE_ABSORPTION_KG_CO2_PER_YEAR = 21.77   # was 21.0 — now matches workload_offset.py (EPA avg)
TREES_PER_HECTARE = 1000                  # was 1600 — now matches ~3m x 3m afforestation spacing


def trees_and_land_for_offset(
    carbon_saved_gco2_per_kwh: Optional[float],
    estimated_kwh: float,
) -> Tuple[int, float, str]:
    """
    Returns (trees_needed, hectares_needed, basis_string).
    If there's no net carbon saving vs. the current region, no offset
    is needed - returns (0, 0.0, explanation).
    """
    if carbon_saved_gco2_per_kwh is None or carbon_saved_gco2_per_kwh <= 0:
        return 0, 0.0, "No net carbon saving vs. the current region - no offset required."

    total_co2_saved_kg = (carbon_saved_gco2_per_kwh * estimated_kwh) / 1000.0
    trees = math.ceil(total_co2_saved_kg / TREE_ABSORPTION_KG_CO2_PER_YEAR)
    hectares = round(trees / TREES_PER_HECTARE, 3)
    basis = (
        f"{total_co2_saved_kg:.2f} kg CO2 saved for this run vs. the current region, "
        f"offset at ~{TREE_ABSORPTION_KG_CO2_PER_YEAR:.0f} kg CO2/tree/year "
        f"(estimated_table, commonly-cited average)"
    )
    return trees, hectares, basis
