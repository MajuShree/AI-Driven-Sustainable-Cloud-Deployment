"""
Relative cloud compute cost index per Indian state - REAL published
pricing where it exists, honestly flagged as unavailable everywhere it
doesn't.

WHERE THE REAL NUMBERS COME FROM
--------------------------------
Only two Indian states actually contain a public cloud region with
published, per-region pricing: Maharashtra (AWS ap-south-1 / Mumbai)
and Telangana (AWS ap-south-2 / Hyderabad). Every other Indian state
has no cloud provider region physically in it, so there is no real
per-state pricing to report for them - not "close to zero", genuinely
none. Inventing a number for those states would be exactly the kind of
dressed-up guess this file used to contain (see the old
COST_INDEX_OVERRIDES comment) and was removed for.

For the two real states, this uses AWS's own published on-demand
hourly pricing for `m6i.xlarge` (a standard general-purpose instance,
available in both Indian regions and used here purely as a consistent
yardstick - not because every workload is assumed to be this exact
instance type), pulled from AWS's public price list via
https://aws-pricing.com/m6i.xlarge.html (data snapshot: 22 Aug 2026;
mirrors AWS's own Price List API, CC BY-SA per that site's footer).

    us-east-1  (baseline, AWS's cheapest large region): $0.192/hr
    ap-south-1 (Mumbai / Maharashtra):                  $0.202/hr
    ap-south-2 (Hyderabad / Telangana):                 $0.202/hr

cost_index = region_price / us-east-1_price, so 1.0 means "same as
AWS's cheapest baseline region", not "free" or "average".

    Maharashtra: 0.202 / 0.192 = 1.05
    Telangana:   0.202 / 0.192 = 1.05

(The two Indian AWS regions price essentially identically for this
instance family - that's a real finding, not a modeling shortcut.
Re-pull the source URL above periodically; AWS pricing changes.)

Every other state returns `DEFAULT_COST_INDEX` (neutral, "no cost
differentiation modeled") tagged source="unavailable" - this is
NOT a claim that cost is average there, only that no real figure
exists to report. Do not replace this default with an invented
per-state number; extend COST_INDEX_OVERRIDES only with a citable
source (Retail Price API pull, a signed colocation contract rate,
etc.), following the same (value, source, citation) shape below.
"""

from typing import Optional, Tuple

DEFAULT_COST_INDEX = 1.0

# region -> (relative_cost_index, source_citation)
COST_INDEX_OVERRIDES: dict = {
    "Maharashtra": (1.05, "AWS ap-south-1 (Mumbai) m6i.xlarge on-demand, "
                          "vs us-east-1 baseline, aws-pricing.com snapshot 2026-08-22"),
    "Telangana": (1.05, "AWS ap-south-2 (Hyderabad) m6i.xlarge on-demand, "
                        "vs us-east-1 baseline, aws-pricing.com snapshot 2026-08-22"),
}


def get_cost_index(region: str) -> Tuple[Optional[float], str]:
    """Returns (relative_cost_index, source). 'measured' only for states
    with a real, citable cloud-region price point on record."""
    if region in COST_INDEX_OVERRIDES:
        value, _citation = COST_INDEX_OVERRIDES[region]
        return value, "measured"
    return DEFAULT_COST_INDEX, "unavailable"


def get_cost_citation(region: str) -> Optional[str]:
    """Returns the human-readable source citation for a measured region,
    or None if this region has no real data on record."""
    if region in COST_INDEX_OVERRIDES:
        return COST_INDEX_OVERRIDES[region][1]
    return None
