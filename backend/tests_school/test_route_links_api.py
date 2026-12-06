"""Route, class and driver links are kept by the real workflows (TRN-1 follow-up, PR #206 review).

The Transport page and the route API read students.route_id, students.class_section_id and routes.driver_id.
These tests make everything through the same endpoints the app uses (add a route, add or edit a student, add
or edit a driver) and then read the route API, so a workflow that only filled in the old text columns fails here.
Only the repair test at the end writes old-style rows directly, because that is the data it repairs.

Run from backend/:   python -m pytest tests_school/test_route_links_api.py -q --noconftest
"""
from datetime import date

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from src.api.v1.routers import drivers, routes, students
from src.core.models import DBDriver, DBStudent, User, UserRole, get_db
from src.core.models.school_models import DBAcademicYear, DBClassSection, DBRoute
from src.services.csv_sync_service import CSVSyncer
from src.services.route_link_repair import relink_existing
from src.utils.auth_utils import get_current_active_user_from_any_source

from .helpers import async_url, migrate, run_with_session

ADMIN = User(id=1, username="admin", email="a@example.test", role=UserRole.ADMIN)
CLERK = User(id=4, username="clerk", email="c@example.test", role=UserRole.ACCOUNTANT)
TEACHER = User(id=2, username="ta", email="ta@example.test", role=UserRole.TEACHER)


@pytest.fixture
def env(tmp_path):
    db_file = tmp_path / "school.db"
    migrate(db_file)
    sync_engine = sa.create_engine(f"sqlite:///{db_file}")
    with Session(sync_engine) as s:
        year_id = s.scalar(sa.text("SELECT id FROM academic_years WHERE is_current = 1"))
        old_year = DBAcademicYear(name="2098-99", start_date=date(2098, 4, 1), end_date=date(2099, 3, 31), is_current=False)
        s.add(old_year)
        s.flush()
        s.add_all([
            DBClassSection(academic_year_id=year_id, grade="5", section="A"),
            DBClassSection(academic_year_id=year_id, grade="5", section="B"),     # grade 5 has two sections
            DBClassSection(academic_year_id=year_id, grade="6", section="A"),     # grade 6 has one
            DBClassSection(academic_year_id=old_year.id, grade="7", section="A"), # not the current year
        ])
        s.commit()
        sections = {f"{g}-{x}": i for i, g, x in s.execute(sa.text("SELECT id, grade, section FROM class_sections")).all()}

    async_engine = create_async_engine(async_url(db_file), poolclass=NullPool)
    maker = async_sessionmaker(async_engine)       # the app's default settings

    async def override_db():
        async with maker() as session:
            yield session

    app = FastAPI()
    app.state.limiter = students.limiter
    for module in (students, drivers, routes):
        app.include_router(module.router, prefix="/api")
    app.dependency_overrides[get_db] = override_db

    class Env:
        pass

    e = Env()
    e.app, e.db_file, e.sections = app, db_file, sections
    e.client = TestClient(app, raise_server_exceptions=False)
    e.as_user = lambda user: app.dependency_overrides.__setitem__(get_current_active_user_from_any_source, lambda: user)
    e.as_user(ADMIN)

    def rows(sql, **params):
        engine = sa.create_engine(f"sqlite:///{db_file}")
        try:
            with engine.connect() as conn:
                return conn.execute(sa.text(sql), params).all()
        finally:
            engine.dispose()

    e.rows = rows
    e.route = lambda name, fee=400: e.client.post("/api/routes", json={"name": name, "monthly_fee": fee})
    e.summary = lambda: {r["name"]: r for r in e.client.get("/api/routes/summary").json()["routes"]}
    e.riders = lambda route_id: e.client.get(f"/api/routes/{route_id}").json()["riders"]
    e.student = lambda **body: e.client.post("/api/students/", json={"name": "Test Student", **body})
    e.driver = lambda name, **body: e.client.post("/api/drivers/", json={"name": name, **body})
    e.count = lambda table: rows(f"SELECT COUNT(*) FROM {table}")[0][0]
    yield e
    sync_engine.dispose()


# ---- how a route's monthly fee is configured --------------------------------------------------

def test_the_admin_adds_a_route_with_its_fee_and_changes_it_later(env):
    created = env.route("North Route", 400)
    assert created.status_code == 201
    body = created.json()
    assert body["monthly_fee"] == 400 and body["rider_count"] == 0 and body["driver_name"] == "No driver assigned"
    changed = env.client.put(f"/api/routes/{body['route_id']}", json={"monthly_fee": 450})
    assert changed.status_code == 200 and changed.json()["monthly_fee"] == 450
    assert env.summary()["North Route"]["monthly_fee"] == 450


def test_a_fee_is_whole_rupees_only(env):
    route_id = env.route("North Route").json()["route_id"]
    for bad in (400.5, -1, "400", None):
        assert env.route("Bad Fee", bad).status_code == 422, bad
        assert env.client.put(f"/api/routes/{route_id}", json={"monthly_fee": bad if bad is not None else "x"}).status_code == 422
    assert env.client.put(f"/api/routes/{route_id}", json={"monthly_fee": 0}).status_code == 200   # a free route is allowed
    assert env.count("routes") == 1                                                                 # nothing bad was added


def test_route_names_are_unique_and_a_change_needs_something_to_change(env):
    first = env.route("North Route").json()["route_id"]
    assert env.route("North Route").status_code == 409
    assert env.route("   ").status_code == 422
    other = env.route("East Route").json()["route_id"]
    assert env.client.put(f"/api/routes/{other}", json={"name": "North Route"}).status_code == 409
    assert env.client.put(f"/api/routes/{first}", json={}).status_code == 400
    assert env.client.put("/api/routes/9999", json={"monthly_fee": 1}).status_code == 404


def test_only_the_admin_may_add_or_change_routes(env):
    route_id = env.route("North Route").json()["route_id"]
    for user in (CLERK, TEACHER):
        env.as_user(user)
        assert env.route("Another").status_code == 403, user.role
        assert env.client.put(f"/api/routes/{route_id}", json={"monthly_fee": 1}).status_code == 403, user.role
    assert env.count("routes") == 1 and env.rows("SELECT monthly_fee FROM routes")[0][0] == 400


def test_renaming_a_route_keeps_its_students_and_driver_linked(env):
    route_id = env.route("North Route").json()["route_id"]
    env.driver("Test Driver One", route="North Route")
    env.student(name="Asha", class_="6", route="North Route")
    assert env.client.put(f"/api/routes/{route_id}", json={"name": "Hill Route"}).status_code == 200
    assert env.rows("SELECT route, route_id FROM students") == [("Hill Route", route_id)]
    assert env.rows("SELECT route FROM drivers") == [("Hill Route",)]
    row = env.summary()["Hill Route"]
    assert row["rider_count"] == 1 and row["driver_name"] == "Test Driver One"


# ---- a student's route and class, from the student workflow -----------------------------------

def test_a_new_student_is_linked_to_their_route_and_class_and_shows_up_on_the_route(env):
    route_id = env.route("North Route", 400).json()["route_id"]
    response = env.student(name="Asha", class_="6", route="North Route", mobile="9000000001")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["route_id"] == route_id and body["class_section_id"] == env.sections["6-A"]
    assert body["route"] == "North Route" and body["class_"] == "6"
    row = env.summary()["North Route"]
    assert row["rider_count"] == 1 and row["expected_monthly_total"] == 400
    assert [(r["name"], r["class_label"]) for r in env.riders(route_id)] == [("Asha", "6-A")]


def test_a_grade_with_two_sections_needs_a_section_and_nothing_is_guessed(env):
    env.route("North Route")
    refused = env.student(class_="5", route="North Route")
    assert refused.status_code == 400 and "Choose a section" in refused.json()["detail"]
    assert env.count("students") == 0
    chosen = env.student(class_="5", class_section_id=env.sections["5-B"], route="North Route")
    assert chosen.status_code == 200 and chosen.json()["class_section_id"] == env.sections["5-B"]
    assert env.riders(env.summary()["North Route"]["route_id"])[0]["class_label"] == "5-B"


def test_a_section_alone_sets_the_class_text_too(env):
    body = env.student(class_section_id=env.sections["5-A"]).json()
    assert body["class_"] == "5" and body["class_section_id"] == env.sections["5-A"]


def test_bad_routes_and_classes_are_refused_and_nothing_is_saved(env):
    env.route("North Route")
    cases = [
        {"route": "No Such Route"},                                          # a route that does not exist
        {"class_": "9"},                                                     # a class that does not exist this year
        {"class_": "6", "class_section_id": env.sections["5-A"]},            # grade and section disagree
        {"class_section_id": env.sections["7-A"]},                           # a section of another academic year
        {"class_section_id": 9999},
        {"route": "North Route", "route_id": 9999},
        {"route_id": 9999},
    ]
    for body in cases:
        response = env.student(**body)
        assert response.status_code == 400, (body, response.text)
    assert env.count("students") == 0


def test_the_route_can_be_given_by_id_or_name_and_both_must_agree(env):
    north = env.route("North Route").json()["route_id"]
    east = env.route("East Route").json()["route_id"]
    assert env.student(name="By Id", route_id=east).json()["route"] == "East Route"
    assert env.student(name="Agree", route="North Route", route_id=north).status_code == 200
    assert env.student(name="Disagree", route="North Route", route_id=east).status_code == 400


def test_a_blank_route_means_no_route(env):
    env.route("North Route")
    body = env.student(route="  ", class_="6").json()
    assert body["route"] is None and body["route_id"] is None


def test_editing_a_student_moves_them_between_routes_and_back_out(env):
    north = env.route("North Route", 400).json()["route_id"]
    east = env.route("East Route", 450).json()["route_id"]
    student_id = env.student(name="Asha", class_="6", route="North Route").json()["id"]
    assert env.client.put(f"/api/students/{student_id}", json={"route": "East Route"}).status_code == 200
    summary = env.summary()
    assert summary["North Route"]["rider_count"] == 0 and summary["East Route"]["rider_count"] == 1
    assert env.riders(east)[0]["name"] == "Asha" and env.riders(north) == []
    cleared = env.client.put(f"/api/students/{student_id}", json={"route": ""})
    assert cleared.status_code == 200 and cleared.json()["route_id"] is None and cleared.json()["route"] is None
    assert env.summary()["East Route"]["rider_count"] == 0


def test_editing_a_students_class_keeps_the_section_link_in_step(env):
    student_id = env.student(name="Asha", class_="6").json()["id"]
    moved = env.client.put(f"/api/students/{student_id}", json={"class_": "5", "class_section_id": env.sections["5-B"]})
    assert moved.status_code == 200 and moved.json()["class_section_id"] == env.sections["5-B"]
    assert env.rows("SELECT class_, class_section_id FROM students") == [("5", env.sections["5-B"])]
    ambiguous = env.client.put(f"/api/students/{student_id}", json={"class_": "5"})
    assert ambiguous.status_code == 400
    assert env.rows("SELECT class_section_id FROM students") == [(env.sections["5-B"],)]     # unchanged


def test_a_refused_edit_changes_nothing_and_an_unrelated_edit_keeps_the_links(env):
    north = env.route("North Route").json()["route_id"]
    student_id = env.student(name="Asha", class_="6", route="North Route").json()["id"]
    refused = env.client.put(f"/api/students/{student_id}", json={"name": "Renamed", "route": "No Such Route"})
    assert refused.status_code == 400
    assert env.rows("SELECT name, route_id FROM students") == [("Asha", north)]
    assert env.client.put(f"/api/students/{student_id}", json={"mobile": "9000000002"}).status_code == 200
    assert env.rows("SELECT route_id, class_section_id FROM students") == [(north, env.sections["6-A"])]


def test_only_active_students_are_riders(env):
    env.route("North Route")
    student_id = env.student(name="Asha", class_="6", route="North Route").json()["id"]
    assert env.client.put(f"/api/students/{student_id}", json={"status": "inactive"}).status_code == 200
    assert env.summary()["North Route"]["rider_count"] == 0


# ---- a driver's route, from the driver workflow -----------------------------------------------

def test_a_new_driver_is_linked_to_their_route_and_counts_its_riders(env):
    route_id = env.route("North Route", 400).json()["route_id"]
    env.student(name="Asha", class_="6", route="North Route")
    env.student(name="Bina", class_="6", route="North Route")
    response = env.driver("Test Driver One", route="North Route")
    assert response.status_code == 200, response.text
    assert response.json()["route"] == "North Route" and response.json()["total_students"] == 2
    assert env.rows("SELECT driver_id FROM routes") == [(env.rows("SELECT id FROM drivers")[0][0],)]
    assert env.summary()["North Route"]["driver_name"] == "Test Driver One"
    listed = env.client.get("/api/drivers/").json()["drivers"]
    assert [(d["name"], d["total_students"]) for d in listed] == [("Test Driver One", 2)]
    assert route_id


def test_a_driver_with_an_unknown_route_is_refused_and_not_created(env):
    env.route("North Route")
    response = env.driver("Test Driver One", route="No Such Route")
    assert response.status_code == 400 and "does not exist" in response.json()["detail"]
    assert env.count("drivers") == 0


def test_editing_a_driver_moves_the_route_and_releases_the_old_one(env):
    env.route("North Route")
    env.route("East Route")
    env.driver("Test Driver One", route="North Route")
    assert env.client.put("/api/drivers/Test Driver One", json={"route": "East Route"}).status_code == 200
    summary = env.summary()
    assert summary["North Route"]["driver_name"] == "No driver assigned"
    assert summary["East Route"]["driver_name"] == "Test Driver One"
    assert env.rows("SELECT route FROM drivers") == [("East Route",)]
    assert env.client.put("/api/drivers/Test Driver One", json={"route": ""}).status_code == 200
    assert env.summary()["East Route"]["driver_name"] == "No driver assigned"
    assert env.rows("SELECT route FROM drivers") == [(None,)]


def test_a_route_that_already_has_a_driver_is_not_taken_silently(env):
    env.route("North Route")
    env.driver("Test Driver One", route="North Route")
    env.driver("Test Driver Two")
    response = env.client.put("/api/drivers/Test Driver Two", json={"route": "North Route"})
    assert response.status_code == 409 and "Test Driver One" in response.json()["detail"]
    assert env.summary()["North Route"]["driver_name"] == "Test Driver One"
    assert env.rows("SELECT route FROM drivers WHERE name = 'Test Driver Two'") == [(None,)]
    taken = env.driver("Test Driver Three", route="North Route")
    assert taken.status_code == 409 and env.count("drivers") == 2


def test_editing_a_drivers_phone_does_not_touch_their_route(env):
    env.route("North Route")
    env.driver("Test Driver One", route="North Route")
    assert env.client.put("/api/drivers/Test Driver One", json={"contact_number": "9000000009"}).status_code == 200
    assert env.summary()["North Route"]["driver_name"] == "Test Driver One"


# ---- the CSV driver import ---------------------------------------------------------------------

def test_the_csv_driver_import_links_a_known_route_and_warns_about_an_unknown_one(env):
    env.route("North Route")
    record = dict(status="active", created_at=1, updated_at=1)

    async def work(session):
        return await CSVSyncer().sync_driver_batch(
            [dict(name="Csv Driver One", route="North Route", **record),
             dict(name="Csv Driver Two", route="No Such Route", **record)], session)

    result = run_with_session(env.db_file, work)
    assert result.success and result.success_count == 2
    assert any("Csv Driver Two" in w and "does not exist" in w for w in result.warnings)
    assert env.summary()["North Route"]["driver_name"] == "Csv Driver One"
    assert env.rows("SELECT name, route FROM drivers ORDER BY name") == [("Csv Driver One", "North Route"),
                                                                         ("Csv Driver Two", "No Such Route")]


# ---- repairing records made before the links were kept ----------------------------------------

def test_the_repair_links_only_exact_matches_and_reports_the_rest(env):
    engine = sa.create_engine(f"sqlite:///{env.db_file}")
    with Session(engine) as s:
        north = DBRoute(name="North Route", monthly_fee=400)
        east = DBRoute(name="East Route", monthly_fee=450)
        s.add_all([north, east])
        s.flush()

        def old_student(name, route, grade):          # as the old workflow saved them: text only
            s.add(DBStudent(name=name, route=route, class_=grade, created_at=0, updated_at=0))

        old_student("Exact", "North Route", "6")      # route and class both link
        old_student("No Route", "Lost Route", "6")    # the route name matches nothing
        old_student("Two Sections", "East Route", "5")   # grade 5 has two sections: not guessed
        old_student("No Class", None, "11")           # no such class
        s.add(DBStudent(name="Done", route_id=north.id, route="North Route", class_="6",
                        class_section_id=env.sections["6-A"], created_at=0, updated_at=0))   # already linked
        s.add_all([DBDriver(name="Driver One", route="North Route", created_at=0, updated_at=0),
                   DBDriver(name="Driver Two", route="East Route", created_at=0, updated_at=0),
                   DBDriver(name="Driver Three", route="East Route", created_at=0, updated_at=0),   # claims East too
                   DBDriver(name="Driver Four", route="Lost Route", created_at=0, updated_at=0)])
        s.commit()

    def students_now():
        return dict(env.rows("SELECT name, route_id IS NOT NULL || '/' || (class_section_id IS NOT NULL) FROM students"))

    with Session(engine) as s:
        dry = relink_existing(s, apply=False)
    assert dry["students_route_linked"] == 2 and dry["students_class_linked"] == 2   # "Exact" and "No Route" (grade 6)
    assert env.rows("SELECT COUNT(*) FROM students WHERE route_id IS NOT NULL AND name != 'Done'")[0][0] == 0   # dry run wrote nothing
    assert env.rows("SELECT COUNT(*) FROM routes WHERE driver_id IS NOT NULL")[0][0] == 0

    with Session(engine) as s:
        report = relink_existing(s, apply=True)
    assert report["students_route_linked"] == 2                     # Exact, Two Sections
    assert dict(report["students_route_unmatched"]) == {"Lost Route": 1}
    assert report["students_class_linked"] == 2                     # Exact, No Route (grade 6 has one section)
    assert any(k.startswith("5:") and "several sections (A, B)" in k for k in report["students_class_unmatched"])
    assert any(k.startswith("11:") for k in report["students_class_unmatched"])
    assert report["routes_driver_linked"] == 1                      # North Route -> Driver One only
    assert "East Route" in report["routes_driver_unmatched"] and "several drivers" in report["routes_driver_unmatched"]["East Route"]
    assert any("Lost Route" in k for k in report["drivers_route_unmatched"])

    linked = dict(env.rows("SELECT name, route_id FROM students"))
    assert linked["Exact"] is not None and linked["Two Sections"] is not None and linked["No Route"] is None
    sections = dict(env.rows("SELECT name, class_section_id FROM students"))
    assert sections["Exact"] == env.sections["6-A"] and sections["Two Sections"] is None and sections["No Class"] is None
    assert env.summary()["North Route"]["driver_name"] == "Driver One"
    assert env.summary()["East Route"]["driver_name"] == "No driver assigned"
    with Session(engine) as s:
        again = relink_existing(s, apply=True)
    assert again["students_route_linked"] == 0 and again["students_class_linked"] == 0 and again["routes_driver_linked"] == 0
    engine.dispose()


def test_a_route_whose_driver_no_longer_exists_can_be_given_to_a_new_driver(env):
    # Old data: the route still holds the id of a driver that was removed (the database does not enforce it).
    env.route("North Route")
    engine = sa.create_engine(f"sqlite:///{env.db_file}")
    with engine.begin() as conn:
        conn.execute(sa.text("UPDATE routes SET driver_id = 999"))
    engine.dispose()
    assert env.summary()["North Route"]["driver_name"] == "No driver assigned"
    response = env.driver("Test Driver One", route="North Route")
    assert response.status_code == 200, response.text
    assert env.summary()["North Route"]["driver_name"] == "Test Driver One"
    # a real second driver is still refused
    assert env.driver("Test Driver Two", route="North Route").status_code == 409


def test_the_repair_clears_links_to_rows_that_no_longer_exist_and_relinks_by_text(env):
    engine = sa.create_engine(f"sqlite:///{env.db_file}")
    with Session(engine) as s:
        north = DBRoute(name="North Route", monthly_fee=400, driver_id=999)             # driver 999 does not exist
        s.add(north)
        s.flush()
        s.add_all([
            DBStudent(name="Lost Link", route="North Route", route_id=999, class_="6", class_section_id=998,
                      created_at=0, updated_at=0),                                      # route 999, class 998 gone
            DBStudent(name="Good Link", route="North Route", route_id=north.id, class_="6",
                      class_section_id=env.sections["6-A"], created_at=0, updated_at=0)])
        s.commit()
    with Session(engine) as s:
        dry = relink_existing(s, apply=False)
    assert dry["routes_driver_dangling_cleared"] == 1 and dry["students_route_dangling_cleared"] == 1
    assert dry["students_class_dangling_cleared"] == 1
    assert env.rows("SELECT driver_id FROM routes") == [(999,)]                         # a dry run writes nothing
    with Session(engine) as s:
        report = relink_existing(s, apply=True)
    assert report["students_route_linked"] == 1 and report["students_class_linked"] == 1   # relinked by exact text
    assert env.rows("SELECT driver_id FROM routes") == [(None,)]
    rows = dict(env.rows("SELECT name, route_id FROM students"))
    north_id = env.rows("SELECT id FROM routes")[0][0]
    assert rows == {"Lost Link": north_id, "Good Link": north_id}
    assert env.rows("SELECT class_section_id FROM students WHERE name = 'Lost Link'") == [(env.sections["6-A"],)]
    with Session(engine) as s:
        again = relink_existing(s, apply=True)
    assert again["routes_driver_dangling_cleared"] == 0 and again["students_route_dangling_cleared"] == 0
    engine.dispose()
