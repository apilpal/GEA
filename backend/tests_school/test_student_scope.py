"""SEC-2 (#82): who may see which students.

Run from backend/:   python -m pytest tests_school/test_student_scope.py -q --noconftest
"""
from datetime import date

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from src.api.v1.routers import students
from src.core.models import DBStudent, User, UserRole, get_db
from src.core.models.school_models import (DBAcademicYear, DBClassSection, DBClassSubject, DBSubject,
                                           DBTeacher)
from src.services.student_scope import access_for
from src.utils.auth_utils import get_current_active_user_from_any_source

from .helpers import async_url, migrate


def user(uid, role, name):
    return User(id=uid, username=name, email=f"{name}@example.test", role=role)


ADMIN = user(1, UserRole.ADMIN, "admin")
CLERK = user(2, UserRole.ACCOUNTANT, "clerk")
T_CLASS = user(10, UserRole.TEACHER, "tclass")        # class teacher of 5-A
T_BOTH = user(11, UserRole.TEACHER, "tboth")          # class teacher of 6-A and teaches maths in 5-A and 6-A
T_SUBJECT = user(12, UserRole.TEACHER, "tsubject")    # teaches English in 7-A only
T_NONE = user(13, UserRole.TEACHER, "tnone")          # has a teacher profile, no class
T_NOPROFILE = user(14, UserRole.TEACHER, "tnoprofile")  # no teacher profile at all
T_INACTIVE = user(15, UserRole.TEACHER, "tinactive")  # class teacher of 7-A but switched off
T_OLD = user(16, UserRole.TEACHER, "told")            # class teacher of a past session only
DRIVER = user(20, UserRole.DRIVER, "drv")
PUPIL = user(21, UserRole.STUDENT, "pupil")
PARENT = user(22, UserRole.PARENT, "parent")


def test_access_for_roles():
    assert access_for(UserRole.ADMIN) == "all"
    assert access_for(UserRole.ACCOUNTANT) == "all"
    assert access_for(UserRole.TEACHER) == "classes"
    for role in (UserRole.DRIVER, UserRole.STUDENT, UserRole.PARENT, "nonsense", None):
        assert access_for(role) == "none"


@pytest.fixture
def env(tmp_path):
    db_file = tmp_path / "school.db"
    migrate(db_file)
    engine = sa.create_engine(f"sqlite:///{db_file}")
    with Session(engine) as s:
        year_id = s.scalar(sa.text("SELECT id FROM academic_years WHERE is_current = 1"))
        old = DBAcademicYear(name="2024-25", start_date=date(2024, 4, 1), end_date=date(2025, 3, 31),
                             is_current=False)
        s.add(old)
        teachers = {}
        for u in (T_CLASS, T_BOTH, T_SUBJECT, T_NONE, T_OLD):
            teachers[u.username] = DBTeacher(user_id=u.id, name=u.username)
        teachers["tinactive"] = DBTeacher(user_id=T_INACTIVE.id, name="tinactive", is_active=False)
        s.add_all(teachers.values())
        s.flush()
        sec5 = DBClassSection(academic_year_id=year_id, grade="5", section="A",
                              class_teacher_id=teachers["tclass"].id)
        sec6 = DBClassSection(academic_year_id=year_id, grade="6", section="A",
                              class_teacher_id=teachers["tboth"].id)
        sec7 = DBClassSection(academic_year_id=year_id, grade="7", section="A",
                              class_teacher_id=teachers["tinactive"].id)
        sec_old = DBClassSection(academic_year_id=old.id, grade="8", section="A",
                                 class_teacher_id=teachers["told"].id)
        s.add_all([sec5, sec6, sec7, sec_old])
        maths = s.scalar(sa.select(DBSubject).where(DBSubject.name == "Mathematics")) or DBSubject(name="Mathematics")
        english = s.scalar(sa.select(DBSubject).where(DBSubject.name == "English")) or DBSubject(name="English")
        s.add_all([maths, english])
        s.flush()
        s.add_all([
            DBClassSubject(class_section_id=sec5.id, subject_id=maths.id, teacher_id=teachers["tboth"].id),
            DBClassSubject(class_section_id=sec6.id, subject_id=maths.id, teacher_id=teachers["tboth"].id),
            DBClassSubject(class_section_id=sec7.id, subject_id=english.id, teacher_id=teachers["tsubject"].id),
        ])

        def person(name, section, n):
            routes = {1: "North", 2: "North", 3: "South", 4: "East", 5: "East", 6: "South"}
            s.add(DBStudent(
                name=name,
                class_section_id=section.id if section else None,
                admission_no=f"S-{n}",
                class_=section.grade if section else None,
                route=routes[n],
                status="inactive" if n == 4 else "active",
                mobile=f"555000{n}",
                address=f"Private address {n}",
                fees=1000 + n,
                created_at=0,
                updated_at=0,
            ))

        person("Asha", sec5, 1)
        person("Bina", sec5, 2)
        person("Dev", sec6, 3)
        person("Eka", sec7, 4)
        person("Old Olga", sec_old, 5)
        person("Loose Leo", None, 6)        # no class yet: only admin and clerk see this one
        s.commit()
        ids = {n: i for i, n in s.execute(sa.text("SELECT id, name FROM students")).all()}

    async_engine = create_async_engine(async_url(db_file), poolclass=NullPool)
    maker = async_sessionmaker(async_engine)

    async def override_db():
        async with maker() as session:
            yield session

    app = FastAPI()
    app.state.limiter = students.limiter
    app.include_router(students.router, prefix="/api")
    app.dependency_overrides[get_db] = override_db

    class Env:
        pass

    e = Env()
    e.ids = ids
    e.as_user = lambda u: app.dependency_overrides.__setitem__(get_current_active_user_from_any_source, lambda: u)
    e.client = TestClient(app, raise_server_exceptions=False)

    def names(response):
        assert response.status_code == 200, response.text
        return sorted(row["name"] for row in response.json()["students"])

    e.names = names
    yield e
    e.client.close()


def test_admin_and_clerk_see_everyone(env):
    for who in (ADMIN, CLERK):
        env.as_user(who)
        body = env.client.get("/api/students/").json()
        assert body["total_count"] == 6 and len(body["students"]) == 6
        assert len(env.names(env.client.get("/api/students/search/?q="))) == 6


def test_class_teacher_sees_only_their_class(env):
    env.as_user(T_CLASS)
    response = env.client.get("/api/students/")
    assert env.names(response) == ["Asha", "Bina"]
    assert response.json()["total_count"] == 2          # the count must not leak other classes


def test_teacher_with_both_roles_sees_each_student_once(env):
    env.as_user(T_BOTH)                                 # class teacher of 6-A, maths teacher of 5-A and 6-A
    response = env.client.get("/api/students/")
    assert env.names(response) == ["Asha", "Bina", "Dev"]
    assert response.json()["total_count"] == 3


def test_subject_only_teacher_sees_that_class(env):
    env.as_user(T_SUBJECT)
    assert env.names(env.client.get("/api/students/")) == ["Eka"]


@pytest.mark.parametrize("who", [T_NONE, T_NOPROFILE, T_INACTIVE, T_OLD])
def test_teacher_without_a_current_class_sees_nobody(env, who):
    env.as_user(who)
    response = env.client.get("/api/students/")
    assert response.status_code == 200
    assert response.json() == {"students": [], "total_count": 0}
    assert env.names(env.client.get("/api/students/search/?q=")) == []
    for pupil_id in env.ids.values():
        assert env.client.get(f"/api/students/{pupil_id}").status_code == 404


def test_direct_id_outside_scope_is_not_found(env):
    env.as_user(T_CLASS)
    assert env.client.get(f"/api/students/{env.ids['Asha']}").status_code == 200
    other = env.client.get(f"/api/students/{env.ids['Dev']}")
    missing = env.client.get("/api/students/999999")
    assert other.status_code == 404 and missing.status_code == 404
    assert other.json()["detail"].replace(str(env.ids["Dev"]), "N") == missing.json()["detail"].replace("999999", "N")


def test_search_is_limited_to_scope(env):
    env.as_user(T_CLASS)
    assert env.names(env.client.get("/api/students/search/?q=Dev")) == []
    assert env.names(env.client.get("/api/students/search/?q=A")) == ["Asha", "Bina"]  # not Dev, Eka, ...


def test_paging_counts_only_scoped_students(env):
    env.as_user(T_BOTH)
    first = env.client.get("/api/students/?skip=0&limit=2").json()
    second = env.client.get("/api/students/?skip=2&limit=2").json()
    assert first["total_count"] == second["total_count"] == 3
    assert len(first["students"]) == 2 and len(second["students"]) == 1
    seen = [row["name"] for row in first["students"] + second["students"]]
    assert sorted(seen) == ["Asha", "Bina", "Dev"]


@pytest.mark.parametrize("who", [DRIVER, PUPIL, PARENT])
def test_other_roles_are_denied(env, who):
    env.as_user(who)
    assert env.client.get("/api/students/").status_code == 403
    assert env.client.get("/api/students/search/?q=a").status_code == 403
    assert env.client.get(f"/api/students/{env.ids['Asha']}").status_code == 403


def test_teacher_can_only_edit_students_in_scope(env):
    env.as_user(T_CLASS)
    outside = env.client.put(f"/api/students/{env.ids['Dev']}", json={"name": "Hacked"})
    assert outside.status_code == 404
    inside = env.client.put(f"/api/students/{env.ids['Asha']}", json={"name": "Asha K"})
    assert inside.status_code == 200 and inside.json()["name"] == "Asha K"
    env.as_user(ADMIN)
    assert env.client.get(f"/api/students/{env.ids['Dev']}").json()["name"] == "Dev"   # untouched


def test_driver_cannot_edit(env):
    env.as_user(DRIVER)
    assert env.client.put(f"/api/students/{env.ids['Asha']}", json={"name": "X"}).status_code == 403



def test_student_list_filters_search_and_returns_minimal_fields(env):
    env.as_user(ADMIN)

    filtered = env.client.get(
        "/api/students/?class=5&route=North&status=active"
    )
    assert env.names(filtered) == ["Asha", "Bina"]
    assert filtered.json()["total_count"] == 2

    class_value = filtered.json()["students"][0]["class"]
    assert class_value == "5"

    searched = env.client.get("/api/students/?q=Asha")
    assert env.names(searched) == ["Asha"]
    assert searched.json()["total_count"] == 1

    # Contact/address data must not be searchable through the list endpoint.
    private_search = env.client.get("/api/students/?q=5550001")
    assert private_search.status_code == 200
    assert private_search.json()["students"] == []

    row = searched.json()["students"][0]
    assert set(row) == {"id", "name", "father_name", "class", "route", "status"}
    assert not {"mobile", "address", "fees"}.intersection(row)


def test_student_list_pagination_and_sorting(env):
    env.as_user(ADMIN)

    first = env.client.get(
        "/api/students/?skip=0&limit=2&sort_by=name&sort_order=desc"
    )
    second = env.client.get(
        "/api/students/?skip=2&limit=2&sort_by=name&sort_order=desc"
    )

    assert first.status_code == second.status_code == 200
    assert first.json()["total_count"] == second.json()["total_count"] == 6
    assert [r["name"] for r in first.json()["students"]] == ["Old Olga", "Loose Leo"]
    assert [r["name"] for r in second.json()["students"]] == ["Eka", "Dev"]


def test_student_list_status_filter_and_teacher_scope(env):
    env.as_user(ADMIN)
    inactive = env.client.get("/api/students/?status=inactive")
    assert env.names(inactive) == ["Eka"]
    assert inactive.json()["total_count"] == 1

    env.as_user(T_CLASS)
    scoped = env.client.get("/api/students/?route=North")
    assert env.names(scoped) == ["Asha", "Bina"]
    assert scoped.json()["total_count"] == 2
