"""Who may see which students (SEC-2, issue #82).

One rule for every student endpoint, applied inside the database query so that paging, counts,
search and direct-ID lookups all see the same set of students.

- admin and accountant (Office Clerk): every student.
- teacher: students in the classes of the CURRENT session where the teacher is the class teacher
  or teaches at least one subject. The two paths are one set, so nobody appears twice.
- everyone else (driver, student, parent): nothing. A driver cannot be tied to a route until
  accounts are linked to drivers (TRN-2), so drivers are denied rather than shown everyone.

A teacher without an active teacher profile gets no students, never all of them.
"""
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.models import DBStudent, User, UserRole
from src.core.models.school_models import DBAcademicYear, DBClassSection, DBClassSubject, DBTeacher

SEES_ALL = (UserRole.ADMIN, UserRole.ACCOUNTANT)


def access_for(role) -> str:
    """'all', 'classes' or 'none' for a role. Unknown roles get 'none'."""
    if role in SEES_ALL:
        return "all"
    if role == UserRole.TEACHER:
        return "classes"
    return "none"


async def student_scope(db: AsyncSession, user: User):
    """An SQL condition for DBStudent, or None when the user may see every student.

    Raises 403 for a role that may not read students at all.
    """
    access = access_for(user.role)
    if access == "all":
        return None
    if access == "none":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")

    teacher_id: Optional[int] = await db.scalar(
        select(DBTeacher.id).where(DBTeacher.user_id == user.id, DBTeacher.is_active.is_(True)))
    if teacher_id is None:
        return false()

    current = select(DBAcademicYear.id).where(DBAcademicYear.is_current.is_(True))
    own_class = select(DBClassSection.id).where(
        DBClassSection.class_teacher_id == teacher_id, DBClassSection.academic_year_id.in_(current))
    taught = select(DBClassSubject.class_section_id).join(
        DBClassSection, DBClassSection.id == DBClassSubject.class_section_id
    ).where(DBClassSubject.teacher_id == teacher_id, DBClassSection.academic_year_id.in_(current))
    return or_(DBStudent.class_section_id.in_(own_class), DBStudent.class_section_id.in_(taught))


def may_see_fees(user: User) -> bool:
    """Fee data is for the admin and the Office Clerk only (SEC-3, issue #83)."""
    return user.role in SEES_ALL


def hide_fees(student, user: User):
    """The student with its fees removed unless the user may see fees."""
    return student if may_see_fees(user) else student.model_copy(update={"fees": None})


def refuse_fee_write(user: User, fees) -> None:
    """403 when someone who may not handle fees sends a fees value."""
    if fees is not None and not may_see_fees(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the office can change fees")
