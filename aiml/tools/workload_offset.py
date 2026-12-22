"""
Afforestation offset for the carbon a workload actually adds to its
destination region (not a comparative saving vs. another region).

CO2_KG_PER_TREE_PER_YEAR = 21.77 kg is the commonly cited average
annual CO2 sequestration of a mature tree over ~40 years of growth
(U.S. EPA household-emissions-equivalence methodology, widely reused
by afforestation-offset calculators). It's a population average, not
species/India-specific - swap in an ICFRE or state forest department
figure for a real Indian afforestation species if you want a more
defensible number for the review.
"""

import math

CO2_KG_PER_TREE_PER_YEAR = 21.77
TREE_PLANTING_DENSITY_PER_HECTARE = 1000  # ~3m x 3m spacing, typical afforestation drive


def trees_for_workload_emissions(carbon_gco2_per_kwh: float, estimated_kwh: float,
                                  offset_years: int = 1):
    """
    carbon_gco2_per_kwh: the DESTINATION region's forecasted carbon
      intensity - i.e. what this workload will actually emit there.
    estimated_kwh: energy the workload is expected to draw.
    Returns (trees_needed, hectares_needed, basis_string).
    """
    if carbon_gco2_per_kwh is None or carbon_gco2_per_kwh <= 0 or estimated_kwh <= 0:
        return 0, 0.0, "No positive emissions to offset."

    co2_emitted_kg = (carbon_gco2_per_kwh * estimated_kwh) / 1000.0
    tree_years_needed = co2_emitted_kg / CO2_KG_PER_TREE_PER_YEAR
    trees = math.ceil(tree_years_needed / offset_years) if offset_years else math.ceil(tree_years_needed)
    hectares = round(trees / TREE_PLANTING_DENSITY_PER_HECTARE, 4)

    basis = (
        f"{co2_emitted_kg:.2f} kg CO2 emitted by this workload at the destination region "
        f"({carbon_gco2_per_kwh:.1f} gCO2/kWh x {estimated_kwh} kWh) / "
        f"{CO2_KG_PER_TREE_PER_YEAR} kg-CO2/tree/year (EPA avg, over {offset_years}yr) "
        f"= {trees} trees on ~{hectares} ha"
    )
    return trees, hectares, basis
