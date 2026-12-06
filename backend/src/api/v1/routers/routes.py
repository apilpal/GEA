"""
Transport route summaries (TRN-1, issue #114).

Endpoints (all under /api):
- GET /routes/summary: every route with its driver, rider count, monthly fee and expected monthly total
  (admin and office clerk)
- GET /routes/{route_id}: one route with its list of riders (admin and office clerk)
- POST /routes: add a route with its monthly fee (admin only)
- PUT /routes/{route_id}: change a route's monthly fee and/or name (admin only)

How a route's monthly fee is set: by the admin, here, in whole rupees (0 or more, never a fraction). It is
the one place the fee lives; the summary and the expected monthly total read it. A route's driver is set
from the driver workflow (POST/PUT /drivers with a route name), and a student's route from the student
workflow, so each link is written in one place only.

Everything comes from the database: the routes, drivers, students and class tables. Nothing is typed in
or made up here. A rider is an active student whose route_id is this route. The expected monthly total is
riders x the route's monthly fee, in whole rupees (src/services/route_rules.py); what was invoiced or
collected is not shown until the invoice generator exists (ADM-2).

A route summary and a rider list carry only: the student's id, name, admission number and class. No phone
number, address, parents' names or fees. Teachers, drivers, students and parents are refused: transport
data is for the office. The checks are made here on the server, not in the page.
"""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.routers.analytics import section_order
from src.core.models import DBDriver, DBStudent, User, UserRole, get_db
from src.core.models.school_models import DBClassSection, DBRoute
from src.services.route_rules import NO_CLASS, NO_DRIVER, class_label, expected_monthly_total, totals
from src.utils.auth_utils import check_permissions, require_admin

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


class RouteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    monthly_fee: int = Field(default=0, ge=0, strict=True)   # whole rupees

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Route name cannot be blank")
        return value


class RouteUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    monthly_fee: Optional[int] = Field(default=None, ge=0, strict=True)   # whole rupees

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value):
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Route name cannot be blank")
        return value


async def _route_row_by_id(db: AsyncSession, route_id: int) -> Dict:
    route, driver_name = (await db.execute(
        select(DBRoute, DBDriver.name).outerjoin(DBDriver, DBDriver.id == DBRoute.driver_id)
        .where(DBRoute.id == route_id))).one()
    riders = await db.scalar(select(func.count()).select_from(DBStudent).where(
        DBStudent.route_id == route_id, DBStudent.status == "active")) or 0
    return _route_row(route, driver_name, riders)


@router.post("/routes", status_code=201)
async def create_route(
    body: RouteCreate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict:
    """Add a route with its monthly fee (whole rupees). The name must be new."""
    if await db.scalar(select(DBRoute.id).where(DBRoute.name == body.name)) is not None:
        raise HTTPException(status_code=409, detail=f"Route '{body.name}' already exists")
    route = DBRoute(name=body.name, monthly_fee=body.monthly_fee)
    db.add(route)
    try:
        await db.flush()
        route_id = route.id
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=500, detail="Could not add the route")
    return await _route_row_by_id(db, route_id)


@router.put("/routes/{route_id}")
async def update_route(
    route_id: int,
    body: RouteUpdate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict:
    """Change a route's monthly fee and/or name. A new name also updates the text copies on its students and driver."""
    changes = body.model_dump(exclude_unset=True)
    if not changes or all(value is None for value in changes.values()):
        raise HTTPException(status_code=400, detail="Nothing to change: send monthly_fee and/or name")
    route = await db.get(DBRoute, route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Route not found")
    new_name = changes.get("name")
    if new_name is not None and new_name != route.name:
        if await db.scalar(select(DBRoute.id).where(DBRoute.name == new_name, DBRoute.id != route_id)) is not None:
            raise HTTPException(status_code=409, detail=f"Route '{new_name}' already exists")
        await db.execute(update(DBStudent).where(DBStudent.route_id == route_id).values(route=new_name))
        if route.driver_id is not None:
            await db.execute(update(DBDriver).where(DBDriver.id == route.driver_id).values(route=new_name))
        route.name = new_name
    if changes.get("monthly_fee") is not None:
        route.monthly_fee = changes["monthly_fee"]
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=500, detail="Could not update the route")
    return await _route_row_by_id(db, route_id)
