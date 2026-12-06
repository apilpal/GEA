"""One-time repair: link records made before the links were kept in step (see services/route_links.py).

Older student and driver records have the route or class only as text. This fills in the real links, but only
where the answer is exact and unambiguous. Anything else is reported and left alone, never guessed:
- a student's route text is linked when a route has exactly that name;
- a student's class text (a grade) is linked when the current academic year has exactly one section of it;
- a route gets its driver when exactly one driver has that route's name as their route text, and the
  route has no driver yet.
It does not create routes, sections or drivers, and it never changes a link that points at a real row.
A link that points at a row that no longer exists (the database does not enforce the link, so deleting a
driver, route or class left them behind) is first cleared, because it is wrong; a student's route or class
text then links again by the same exact rules.
"""
from collections import Counter, defaultdict
from typing import Dict

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.core.models.models import DBDriver, DBStudent
from src.core.models.school_models import DBAcademicYear, DBClassSection, DBRoute


def relink_existing(session: Session, apply: bool = False) -> Dict:
    """Return a report of what was (or, without ``apply``, would be) linked and what could not be."""
    report: Dict = {
        "students_route_linked": 0, "students_route_unmatched": Counter(),
        "students_class_linked": 0, "students_class_unmatched": Counter(),
        "routes_driver_linked": 0, "routes_driver_unmatched": {},
        "drivers_route_unmatched": Counter(),
        "routes_driver_dangling_cleared": 0, "students_route_dangling_cleared": 0,
        "students_class_dangling_cleared": 0,
    }

    report["routes_driver_dangling_cleared"] = session.execute(
        update(DBRoute).where(DBRoute.driver_id.is_not(None), DBRoute.driver_id.not_in(select(DBDriver.id)))
        .values(driver_id=None)).rowcount
    report["students_route_dangling_cleared"] = session.execute(
        update(DBStudent).where(DBStudent.route_id.is_not(None), DBStudent.route_id.not_in(select(DBRoute.id)))
        .values(route_id=None)).rowcount
    report["students_class_dangling_cleared"] = session.execute(
        update(DBStudent).where(DBStudent.class_section_id.is_not(None),
                                DBStudent.class_section_id.not_in(select(DBClassSection.id)))
        .values(class_section_id=None)).rowcount

    routes = {route.name: route for route in session.scalars(select(DBRoute))}
    for student in session.scalars(select(DBStudent).where(DBStudent.route_id.is_(None), DBStudent.route.is_not(None))):
        name = (student.route or "").strip()
        if not name:
            continue
        route = routes.get(name)
        if route is None:
            report["students_route_unmatched"][name] += 1
            continue
        student.route_id, student.route = route.id, route.name
        report["students_route_linked"] += 1

    year_id = session.scalar(select(DBAcademicYear.id).where(DBAcademicYear.is_current.is_(True)).limit(1))
    by_grade = defaultdict(list)
    if year_id is not None:
        for section in session.scalars(select(DBClassSection).where(DBClassSection.academic_year_id == year_id)
                                       .order_by(DBClassSection.section)):
            by_grade[section.grade].append(section)
    for student in session.scalars(select(DBStudent).where(DBStudent.class_section_id.is_(None),
                                                           DBStudent.class_.is_not(None))):
        grade = (student.class_ or "").strip()
        if not grade:
            continue
        options = by_grade.get(grade, [])
        if len(options) == 1:
            student.class_section_id, student.class_ = options[0].id, options[0].grade
            report["students_class_linked"] += 1
        elif not options:
            report["students_class_unmatched"][f"{grade}: no such class in the current year"] += 1
        else:
            letters = ", ".join(section.section for section in options)
            report["students_class_unmatched"][f"{grade}: several sections ({letters}), choose one per student"] += 1

    claims = defaultdict(list)
    for driver in session.scalars(select(DBDriver).where(DBDriver.route.is_not(None))):
        name = (driver.route or "").strip()
        if name:
            claims[name].append(driver)
    driving = {route.driver_id for route in routes.values() if route.driver_id is not None}
    for name, claimants in claims.items():
        route = routes.get(name)
        if route is None:
            report["drivers_route_unmatched"][f"{name}: no such route"] += len(claimants)
        elif route.driver_id is not None:
            if route.driver_id not in {driver.id for driver in claimants}:
                report["routes_driver_unmatched"][name] = "already has a different driver"
        elif len(claimants) > 1:
            report["routes_driver_unmatched"][name] = "several drivers name this route: " + ", ".join(
                sorted(driver.name for driver in claimants))
        elif claimants[0].id in driving:
            report["routes_driver_unmatched"][name] = f"{claimants[0].name} already drives another route"
        else:
            route.driver_id = claimants[0].id
            driving.add(claimants[0].id)
            report["routes_driver_linked"] += 1

    if apply:
        session.commit()
    else:
        session.rollback()
    return report
