"""SEC-3 (#83): teachers may not see or change fee data.

Run from backend/:   python -m pytest tests_school/test_fee_privacy.py -q --noconftest
"""
import re
from pathlib import Path

import pytest
import sqlalchemy as sa
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from src.api.v1.routers import students
from src.core.models import DBStudent, User, UserRole, get_db
from src.core.models.school_models import DBClassSection, DBTeacher
from src.utils.auth_utils import get_current_active_user_from_any_source, require_finance

from .helpers import async_url, migrate

BACKEND = Path(__file__).resolve().parent.parent


def user(uid, role, name):
    return User(id=uid, username=name, email=f"{name}@example.test", role=role)


ADMIN = user(1, UserRole.ADMIN, "admin")
CLERK = user(2, UserRole.ACCOUNTANT, "clerk")
TEACHER = user(10, UserRole.TEACHER, "teacher")
DRIVER = user(20, UserRole.DRIVER, "drv")


# ---- revenue endpoints (reports, charts, dashboard) -----------------------------------------

def test_finance_dependency_is_office_only():
    app = FastAPI()
    router = APIRouter()

    @router.get("/money")
    async def money():
        return {"ok": True}

    app.include_router(router, dependencies=[Depends(require_finance)])
    client = TestClient(app, raise_server_exceptions=False)
    expected = {ADMIN: 200, CLERK: 200, TEACHER: 403, DRIVER: 403,
                user(21, UserRole.STUDENT, "s"): 403, user(22, UserRole.PARENT, "p"): 403}
    for who, code in expected.items():
        app.dependency_overrides[get_current_active_user_from_any_source] = lambda who=who: who
        assert client.get("/money").status_code == code, who.role


def test_main_protects_money_routers_with_require_finance():
    source = (BACKEND / "src" / "main.py").read_text()
    for name in ("reports", "charts", "dashboard"):
        line = next(l for l in source.splitlines() if f"include_router({name}.router" in l)
        assert "Depends(require_finance)" in line, name
    # main.py must use the shared dependency, not a private copy that could allow teachers again
    assert not re.search(r"^require_finance\s*=", source, re.M)


# ---- the fees field on students --------------------------------------------------------------

@pytest.fixture
def env(tmp_path):
    db_file = tmp_path / "school.db"
    migrate(db_file)
    engine = sa.create_engine(f"sqlite:///{db_file}")
    with Session(engine) as s:
        year_id = s.scalar(sa.text("SELECT id FROM academic_years WHERE is_current = 1"))
        teacher = DBTeacher(user_id=TEACHER.id, name="Teacher")
        s.add(teacher)
        s.flush()
        section = DBClassSection(academic_year_id=year_id, grade="5", section="A", class_teacher_id=teacher.id)
        s.add(section)
        s.flush()
        s.add(DBStudent(name="Asha", class_section_id=section.id, admission_no="S-1", fees=1200.0,
                        created_at=0, updated_at=0))
        s.commit()
        student_id = s.scalar(sa.text("SELECT id FROM students"))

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
    e.student_id = student_id
    e.as_user = lambda u: app.dependency_overrides.__setitem__(get_current_active_user_from_any_source, lambda: u)
    e.client = TestClient(app, raise_server_exceptions=False)
    yield e
    e.client.close()


def test_office_sees_fees_teacher_does_not(env):
    for who in (ADMIN, CLERK):
        env.as_user(who)
        assert env.client.get("/api/students/").json()["students"][0]["fees"] == 1200.0
        assert env.client.get(f"/api/students/{env.student_id}").json()["fees"] == 1200.0
        assert env.client.get("/api/students/search/?q=Asha").json()["students"][0]["fees"] == 1200.0
    env.as_user(TEACHER)
    assert env.client.get("/api/students/").json()["students"][0]["fees"] is None
    assert env.client.get(f"/api/students/{env.student_id}").json()["fees"] is None
    assert env.client.get("/api/students/search/?q=Asha").json()["students"][0]["fees"] is None
    assert "1200" not in env.client.get("/api/students/").text


def test_teacher_cannot_change_fees(env):
    env.as_user(TEACHER)
    response = env.client.put(f"/api/students/{env.student_id}", json={"fees": 1})
    assert response.status_code == 403
    env.as_user(ADMIN)
    assert env.client.get(f"/api/students/{env.student_id}").json()["fees"] == 1200.0   # unchanged


def test_teacher_can_still_edit_other_fields_and_the_fee_stays(env):
    env.as_user(TEACHER)
    response = env.client.put(f"/api/students/{env.student_id}", json={"address": "Ward 4"})
    assert response.status_code == 200
    assert response.json()["fees"] is None              # the answer to a teacher has no fees
    env.as_user(ADMIN)
    assert env.client.get(f"/api/students/{env.student_id}").json()["fees"] == 1200.0   # still stored


def test_teacher_cannot_create_a_student_with_fees(env):
    env.as_user(TEACHER)
    body = {"name": "New Pupil", "fees": 500}
    assert env.client.post("/api/students/", json=body).status_code == 403
