"""Link older student and driver records to their real route and class rows.

Run from the repo root:
    pnpm relink            # dry run: shows what would be linked and what could not be, writes nothing
    pnpm relink --apply    # does it (take a backup first: pnpm backup)

Only exact, unambiguous matches are linked. Everything else is listed so you can fix it by hand
(add the missing route under Routes, or open the student and choose the section). See
src/services/route_link_repair.py for the exact rules.
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from src.core.models.models import sync_engine  # noqa: E402
from src.services.route_link_repair import relink_existing  # noqa: E402


def show(title: str, items) -> None:
    if not items:
        return
    print(f"\n{title}")
    rows = items.items() if hasattr(items, "items") else items
    for key, value in rows:
        print(f"  - {key}: {value}")


def main() -> None:
    apply = "--apply" in sys.argv[1:]
    with Session(sync_engine) as session:
        report = relink_existing(session, apply=apply)
    print("APPLIED" if apply else "DRY RUN (nothing written; add --apply to do it)")
    print(f"  students linked to a route:  {report['students_route_linked']}")
    print(f"  students linked to a class:  {report['students_class_linked']}")
    print(f"  routes linked to a driver:   {report['routes_driver_linked']}")
    for key, label in (("routes_driver_dangling_cleared", "routes whose driver no longer exists (link cleared)"),
                       ("students_route_dangling_cleared", "students whose route no longer exists (link cleared)"),
                       ("students_class_dangling_cleared", "students whose class no longer exists (link cleared)")):
        if report[key]:
            print(f"  {label}: {report[key]}")
    show("Students whose route name matches no route (add the route, then rerun):", report["students_route_unmatched"])
    show("Students whose class could not be linked:", report["students_class_unmatched"])
    show("Drivers whose route name matches no route:", report["drivers_route_unmatched"])
    show("Routes whose driver could not be linked:", report["routes_driver_unmatched"])


if __name__ == "__main__":
    main()
