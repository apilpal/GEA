"""Transport route summaries (TRN-1, issue #114): the rules, with no database.

- A rider is an ACTIVE student whose route_id points at the route (the same rule as the fee analytics).
- The monthly fee summary is the route's monthly fee and the expected monthly total, riders x fee.
  What was actually invoiced or collected is not here: that waits for the invoice generator (ADM-2).
- Money is a whole-rupee integer. A missing or negative fee counts as 0.
"""
from typing import Dict, Iterable, List, Optional

NO_CLASS = "No class"
NO_DRIVER = "No driver assigned"


def expected_monthly_total(riders: int, monthly_fee: Optional[int]) -> int:
    """Riders x the route's monthly fee, in whole rupees. Never negative."""
    return max(riders or 0, 0) * max(monthly_fee or 0, 0)


def class_label(grade: Optional[str], section: Optional[str]) -> str:
    """'5-A' for a class, or 'No class' when the student has none yet."""
    if not grade:
        return NO_CLASS
    return f"{grade}-{section}" if section else str(grade)


def totals(rows: Iterable[Dict]) -> Dict[str, int]:
    """Routes, riders and expected monthly total over route summary rows."""
    rows: List[Dict] = list(rows)
    return {
        "routes": len(rows),
        "riders": sum(row["rider_count"] for row in rows),
        "expected_monthly_total": sum(row["expected_monthly_total"] for row in rows),
    }
