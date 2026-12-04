"""
Transport route summaries (TRN-1, issue #114).

Endpoints (all under /api, read only, for the admin and the office clerk):
- GET /routes/summary: every route with its driver, rider count, monthly fee and expected monthly total
- GET /routes/{route_id}: one route with its list of riders

Everything comes from the database: the routes, drivers, students and class tables. Nothing is typed in
or made up here. A rider is an active student whose route_id is this route. The expected monthly total is
riders x the route's monthly fee, in whole rupees (src/services/route_rules.py); what was invoiced or
collected is not shown until the invoice generator exists (ADM-2).

A route summary and a rider list carry only: the student's id, name, admission number and class. No phone
number, address, parents' names or fees. Teachers, drivers, students and parents are refused: transport
data is for the office. The checks are made here on the server, not in the page.
"""

from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.routers.analytics import section_order
from src.core.models import DBDriver, DBStudent, User, UserRole, get_db
from src.core.models.school_models import DBClassSection, DBRoute
from src.services.route_rules import NO_CLASS, NO_DRIVER, class_label, expected_monthly_total, totals
from src.utils.auth_utils import check_permissions

router = APIRouter()

require_transport_staff = check_permissions([UserRole.ADMIN, UserRole.ACCOUNTANT])


def _route_row(route: DBRoute, driver_name, riders: int) -> Dict:
    return {
        "route_id": route.id,
        "name": route.name,
        "driver_id": route.driver_id,
        "driver_name": driver_name or NO_DRIVER,
        "rider_count": riders,
        "monthly_fee": route.monthly_fee or 0,
        "expected_monthly_total": expected_monthly_total(riders, route.monthly_fee),
    }


@router.get("/routes/summary")
async def route_summary(
    user: User = Depends(require_transport_staff),
    db: AsyncSession = Depends(get_db),
) -> Dict:
    """Every route with its driver, riders and fee, plus the totals."""
    riders = {
        route_id: count
        for route_id, count in (await db.execute(
            select(DBStudent.route_id, func.count())
            .where(DBStudent.status == "active", DBStudent.route_id.is_not(None))
            .group_by(DBStudent.route_id))).all()
    }
    rows = (await db.execute(
        select(DBRoute, DBDriver.name)
        .outerjoin(DBDriver, DBDriver.id == DBRoute.driver_id)
        .order_by(DBRoute.name, DBRoute.id))).all()
    routes: List[Dict] = [_route_row(route, driver_name, riders.get(route.id, 0)) for route, driver_name in rows]
    return {"routes": routes, "totals": totals(routes)}


@router.get("/routes/{route_id}")
async def route_detail(
    route_id: int,
    user: User = Depends(require_transport_staff),
    db: AsyncSession = Depends(get_db),
) -> Dict:
    """One route with its riders: id, name, admission number and class only."""
    found = (await db.execute(
        select(DBRoute, DBDriver.name)
        .outerjoin(DBDriver, DBDriver.id == DBRoute.driver_id)
        .where(DBRoute.id == route_id))).first()
    if found is None:
        raise HTTPException(status_code=404, detail="Route not found")
    route, driver_name = found

    people = (await db.execute(
        select(DBStudent.id, DBStudent.name, DBStudent.admission_no, DBClassSection)
        .outerjoin(DBClassSection, DBClassSection.id == DBStudent.class_section_id)
        .where(DBStudent.route_id == route_id, DBStudent.status == "active"))).all()

    def order(person):
        section = person[3]
        return (section_order(section) if section is not None else (5, 0, ""), person[1].lower(), person[0])

    riders = [
        {
            "id": student_id,
            "name": name,
            "admission_no": admission_no,
            "class_label": class_label(section.grade, section.section) if section is not None else NO_CLASS,
        }
        for student_id, name, admission_no, section in sorted(people, key=order)
    ]
    return {"route": _route_row(route, driver_name, len(riders)), "riders": riders}
