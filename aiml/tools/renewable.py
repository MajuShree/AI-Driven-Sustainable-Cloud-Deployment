"""
Renewable-energy-share lookup per region - NOT YET WIRED.

No renewable-energy dataset has been supplied for this project yet.
Once you share one (e.g. a state-wise renewable capacity/generation
CSV), implement `get_renewable_share()` below to actually read it,
following the same (value, source) contract every other tool in this
package uses. threshold_store.py and threshold_migration.py already
call this function and treat a None return as "not modeled" - once
this returns real numbers, the renewable threshold check activates
automatically with no other code changes required.
"""

from typing import Optional, Tuple


def get_renewable_share(region: str) -> Tuple[Optional[float], str]:
    """Returns (renewable_share_pct | None, source_label)."""
    return None, "unavailable"
