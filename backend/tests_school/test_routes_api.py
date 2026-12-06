"""Transport route summaries (TRN-1, issue #114): rules and API.

Run from backend/:   python -m pytest tests_school/test_routes_api.py -q --noconftest

The rows below live in a throwaway test database made for each test. The endpoints themselves read only
the real tables (routes, drivers, students, class sections).
"""
import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from src.api.v1.routers import routes
from src.core.models import DBDriver, DBStudent, User, UserRole, get_db
from src.core.models.school_models import DBClassSection, DBRoute
from src.services.route_rules import class_label, expected_monthly_total, totals
from src.utils.auth_utils import get_current_active_user_from_any_source

from .helpers import async_url, migrate

ADMIN = User(id=1, username="admin", email="a@example.test", role=UserRole.ADMIN)
CLERK = User(id=4, username="clerk", email="c@example.test", role=UserRole.ACCOUNTANT)
TEACHER = User(id=2, username="ta", email="ta@example.test", role=UserRole.TEACHER)
DRIVER = User(id=6, username="drv", email="d@example.test", role=UserRole.DRIVER)
STUDENT = User(id=7, username="stu", email="s@example.test", role=UserRole.STUDENT)
PARENT = User(id=8, username="par", email="p@example.test", role=UserRole.PARENT)

SUMMARY_KEYS = {"route_id", "name", "driver_id", "driver_name", "rider_count", "monthly_fee", "expected_monthly_total"}
RIDER_KEYS = {"id", "name", "admission_no", "class_label"}


# ---- the rules on their own ----------------------------------------------------------------

def test_expected_monthly_total_is_whole_rupees_and_never_negative():
    assert expected_monthly_total(3, 400) == 1200
    assert expected_monthly_total(0, 400) == 0           # an empty route expects nothing
    assert expected_monthly_total(5, 0) == 0             # a free route expects nothing
    assert expected_monthly_total(5, None) == 0          # a missing fee counts as 0
    assert expected_monthly_total(-2, 400) == 0
    assert expected_monthly_total(2, -400) == 0


def test_class_label():
    assert class_label("5", "A") == "5-A"
    assert class_label("LKG", "B") == "LKG-B"
    assert class_label("5", None) == "5"
    assert class_label(None, None) == "No class"


def test_totals():
    rows = [{"rider_count": 2, "expected_monthly_total": 800}, {"rider_count": 1, "expected_monthly_total": 450}]
    assert totals(rows) == {"routes": 2, "riders": 3, "expected_monthly_total": 1250}
    assert totals([]) == {"routes": 0, "riders": 0, "expected_monthly_total": 0}


# ---- the API --------------------------------------------------------------------------------

@pytest.fixture
def env(tmp_path):
    db_file = tmp_path / "school.db"
    migrate(db_file)
    sync_engine = sa.create_engine(f"sqlite:///{db_file}")
    with Session(sync_engine) as s:
        year_id = s.scalar(sa.text("SELECT id FROM academic_years WHERE is_current = 1"))
        sec5 = DBClassSection(academic_year_id=year_id, grade="5", section="A")
        sec6 = DBClassSection(academic_year_id=year_id, grade="6", section="A")
        driver = DBDriver(name="Test Driver One", created_at=0, updated_at=0)
        s.add_all([sec5, sec6, driver])
        s.flush()
        north = DBRoute(name="North Route", monthly_fee=400, driver_id=driver.id)
        east = DBRoute(name="East Route", monthly_fee=450)            # no driver
        empty = DBRoute(name="Empty Route", monthly_fee=300)          # no riders
        s.add_all([north, east, empty])
        s.flush()

        def person(name, section=None, route=None, status="active"):
            student = DBStudent(name=name, class_section_id=section.id if section else None,
                                route_id=route.id if route else None, status=status,
                                mobile="9000000000", father_name=f"Father of {name}", address="1 Test Lane",
                                fees=500.0, admission_no=f"S-{name}", created_at=0, updated_at=0)
            s.add(student)
            s.flush()
            return student

        person("Dev", sec6, north)
        person("Asha", sec5, north)
        person("Bina", sec5, north)
        person("Esha", sec6, north, status="inactive")                 # left school: not a rider
        person("Chitra", sec5)                                         # no route: not a rider
        person("Gita", None, east)                                     # rides East, no class yet
        s.commit()
        ids = {"north": north.id, "east": east.id, "empty": empty.id, "driver": driver.id}

    async_engine = create_async_engine(async_url(db_file), poolclass=NullPool)
    maker = async_sessionmaker(async_engine)      # the app's default settings

    async def override_db():
        async with maker() as session:
            yield session

    app = FastAPI()
    app.include_router(routes.router, prefix="/api")
    app.dependency_overrides[get_db] = override_db

    class Env:
        pass

    e = Env()
    e.app, e.ids, e.db_file = app, ids, db_file
    e.as_user = lambda user: app.dependency_overrides.__setitem__(get_current_active_user_from_any_source, lambda: user)
    e.client = TestClient(app, raise_server_exceptions=False)
    e.summary = lambda: e.client.get("/api/routes/summary")
    e.detail = lambda route_id: e.client.get(f"/api/routes/{route_id}")
    e.as_user(CLERK)
    yield e
    sync_engine.dispose()


def test_summary_counts_come_from_the_records(env):
    body = env.summary().json()
    by_name = {r["name"]: r for r in body["routes"]}
    assert [r["name"] for r in body["routes"]] == ["East Route", "Empty Route", "North Route"]
    north = by_name["North Route"]
    assert north["rider_count"] == 3 and north["monthly_fee"] == 400 and north["expected_monthly_total"] == 1200
    assert north["driver_name"] == "Test Driver One" and north["driver_id"] == env.ids["driver"]
    east = by_name["East Route"]
    assert east["rider_count"] == 1 and east["expected_monthly_total"] == 450
    assert east["driver_name"] == "No driver assigned" and east["driver_id"] is None
    empty = by_name["Empty Route"]
    assert empty["rider_count"] == 0 and empty["expected_monthly_total"] == 0
    assert body["totals"] == {"routes": 3, "riders": 4, "expected_monthly_total": 1650}


def test_summary_rows_carry_only_the_agreed_fields(env):
    for row in env.summary().json()["routes"]:
        assert set(row) == SUMMARY_KEYS


def test_detail_lists_riders_in_class_then_name_order_with_only_safe_fields(env):
    body = env.detail(env.ids["north"]).json()
    assert body["route"]["rider_count"] == 3 and body["route"]["name"] == "North Route"
    assert [(r["name"], r["class_label"]) for r in body["riders"]] == [
        ("Asha", "5-A"), ("Bina", "5-A"), ("Dev", "6-A")]       # Esha left the school and is not listed
    for rider in body["riders"]:
        assert set(rider) == RIDER_KEYS                          # no phone, address, parents or fees
    assert "9000000000" not in env.detail(env.ids["north"]).text
    assert "Test Lane" not in env.detail(env.ids["north"]).text


def test_a_rider_without_a_class_is_listed_as_no_class(env):
    riders = env.detail(env.ids["east"]).json()["riders"]
    assert riders == [{"id": riders[0]["id"], "name": "Gita", "admission_no": "S-Gita", "class_label": "No class"}]


def test_an_empty_route_has_no_riders(env):
    body = env.detail(env.ids["empty"]).json()
    assert body["riders"] == [] and body["route"]["rider_count"] == 0


def test_unknown_route_is_404(env):
    assert env.detail(9999).status_code == 404


def test_counts_follow_the_database_when_it_changes(env):
    engine = sa.create_engine(f"sqlite:///{env.db_file}")
    with engine.begin() as conn:
        conn.execute(sa.text("UPDATE students SET status = 'inactive' WHERE name = 'Asha'"))
        conn.execute(sa.text("UPDATE routes SET monthly_fee = 500 WHERE name = 'North Route'"))
    engine.dispose()
    north = {r["name"]: r for r in env.summary().json()["routes"]}["North Route"]
    assert north["rider_count"] == 2 and north["expected_monthly_total"] == 1000


def test_no_routes_gives_an_empty_summary(env):
    engine = sa.create_engine(f"sqlite:///{env.db_file}")
    with engine.begin() as conn:
        conn.execute(sa.text("DELETE FROM routes"))
    engine.dispose()
    assert env.summary().json() == {"routes": [], "totals": {"routes": 0, "riders": 0, "expected_monthly_total": 0}}


def test_only_the_office_may_read_routes(env):
    for user in (ADMIN, CLERK):
        env.as_user(user)
        assert env.summary().status_code == 200 and env.detail(env.ids["north"]).status_code == 200, user.role
    for user in (TEACHER, DRIVER, STUDENT, PARENT):
        env.as_user(user)
        assert env.summary().status_code == 403 and env.detail(env.ids["north"]).status_code == 403, user.role
    del env.app.dependency_overrides[get_current_active_user_from_any_source]
    assert env.summary().status_code in (401, 403) and env.detail(env.ids["north"]).status_code in (401, 403)


def test_the_summary_and_detail_endpoints_only_read(env):
    # Adding and changing routes is admin-only and lives in test_route_links_api.py; these two never write.
    for method in ("post", "patch", "delete"):
        assert getattr(env.client, method)("/api/routes/summary").status_code in (404, 405)
        assert getattr(env.client, method)(f"/api/routes/{env.ids['north']}").status_code in (404, 405)
