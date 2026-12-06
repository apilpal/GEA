"""Keeps a student's route and class, and a driver's route, linked to the real rows.

The links are what the rest of the app reads:
- students.route_id        -> routes.id
- students.class_section_id -> class_sections.id (a grade plus a section, in the current academic year)
- routes.driver_id         -> drivers.id

The older text columns (students.route, students.class_, drivers.route) are kept equal to the linked row's
name or grade, so the older screens keep working. Nothing here guesses:
- a route name that matches no route is refused (a route is added first, under Routes);
- a class given as a grade is linked only when the current year has exactly one section of that grade,
  otherwise the person must choose a section (a grade with sections A and B is refused until one is chosen);
- a route that already has another driver is refused (409) until it is released from that driver. A route whose
  driver no longer exists (a left-over link) counts as having no driver.
Every refusal is a clear message, and nothing is written.
"""
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.models.models import DBDriver
from src.core.models.school_models import DBAcademicYear, DBClassSection, DBRoute


def _refuse(detail: str, status_code: int = 400):
    raise HTTPException(status_code=status_code, detail=detail)


async def current_year_id(db: AsyncSession) -> Optional[int]:
    return await db.scalar(select(DBAcademicYear.id).where(DBAcademicYear.is_current.is_(True)).limit(1))


async def resolve_route(db: AsyncSession, name: Optional[str], route_id: Optional[int]) -> Optional[DBRoute]:
    """The route a student is given, or None when the route is being cleared (a blank name).

    ``route_id`` wins when given; a name that disagrees with it is refused. An unknown route is refused.
    """
    if route_id is not None:
        route = await db.get(DBRoute, route_id)
        if route is None:
            _refuse(f"Route {route_id} does not exist")
        if name is not None and name.strip() and name.strip() != route.name:
            _refuse(f"Route name '{name.strip()}' does not match route {route_id} ('{route.name}')")
        return route
    cleaned = (name or "").strip()
    if not cleaned:
        return None
    route = await db.scalar(select(DBRoute).where(DBRoute.name == cleaned))
    if route is None:
        _refuse(f"Route '{cleaned}' does not exist. Add it under Routes first.")
    return route


async def resolve_class_section(db: AsyncSession, grade: Optional[str],
                                class_section_id: Optional[int]) -> Optional[DBClassSection]:
    """The class (grade plus section, current academic year) a student is given, or None when cleared."""
    if class_section_id is None and not grade:
        return None
    year_id = await current_year_id(db)
    if year_id is None:
        _refuse("No current academic year is set, so a class cannot be assigned")
    if class_section_id is not None:
        section = await db.get(DBClassSection, class_section_id)
        if section is None:
            _refuse(f"Class section {class_section_id} does not exist")
        if section.academic_year_id != year_id:
            _refuse(f"Class section {class_section_id} is not in the current academic year")
        if grade and grade != section.grade:
            _refuse(f"Class '{grade}' does not match class section {class_section_id} ('{section.grade}-{section.section}')")
        return section
    sections = (await db.scalars(select(DBClassSection).where(
        DBClassSection.academic_year_id == year_id, DBClassSection.grade == grade)
        .order_by(DBClassSection.section))).all()
    if not sections:
        _refuse(f"There is no class '{grade}' in the current academic year")
    if len(sections) > 1:
        letters = ", ".join(section.section for section in sections)
        _refuse(f"Choose a section for class '{grade}' ({letters}): send class_section_id")
    return sections[0]


async def assign_driver_route(db: AsyncSession, driver: DBDriver, route_name: Optional[str]) -> None:
    """Make ``route_name`` this driver's route (routes.driver_id), release the driver's other routes.

    A blank name releases every route of the driver. ``driver`` must already have an id (flush first).
    """
    cleaned = (route_name or "").strip()
    if not cleaned:
        await db.execute(update(DBRoute).where(DBRoute.driver_id == driver.id).values(driver_id=None))
        driver.route = None
        return
    route = await resolve_route(db, cleaned, None)
    if route.driver_id is not None and route.driver_id != driver.id:
        other = await db.get(DBDriver, route.driver_id)
        if other is not None:
            _refuse(f"Route '{route.name}' already has driver '{other.name}'. Release it from that driver first.", 409)
        # else: the old driver no longer exists (the database does not enforce the link), so the route is free
    await db.execute(update(DBRoute).where(DBRoute.driver_id == driver.id, DBRoute.id != route.id)
                     .values(driver_id=None))
    route.driver_id = driver.id
    driver.route = route.name
