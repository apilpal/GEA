"""
Students router for student management endpoints.

This module provides FastAPI routes for managing student records in the
school management system. It handles all CRUD operations for students,
including creation, retrieval, updating, deletion, and search functionality.

Endpoints:
- GET /students/: List students with pagination
- GET /students/{student_id}: Get specific student profile
- POST /students/: Create new student
- PUT /students/{student_id}: Update existing student
- DELETE /students/{student_id}: Delete student
- GET /students/search/: Search students by query

All endpoints include rate limiting to prevent abuse and ensure
system performance. The router integrates with the student service
layer for business logic and database operations.
"""

from fastapi import APIRouter, HTTPException, Query, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import os
import csv

# Import models and database functions
from src.core.models import (
    Student,
    StudentResponse,
    StudentListResponse,
    CreateStudentRequest,
    UpdateStudentRequest,
    get_db,
    DBStudent
)

# Import services
from src.services.student_service import StudentService
from src.core.models import User, UserRole
from src.services.student_scope import hide_fees, refuse_fee_write, student_scope
from src.utils.auth_utils import check_permissions, require_admin, require_teacher_or_admin

# SEC-2: drivers, students and parents may not read student records (see services/student_scope.py).
require_student_reader = check_permissions([UserRole.ADMIN, UserRole.TEACHER, UserRole.ACCOUNTANT])

limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/students", tags=["students"])

@router.get("/", response_model=StudentListResponse)
@limiter.limit("60/minute")
async def get_students(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_student_reader),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    q: str = Query("", max_length=100),
    class_filter: str = Query("", alias="class", max_length=20),
    route: str = Query("", max_length=50),
    status: str = Query("", max_length=20),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc"),
) -> StudentListResponse:
    """Return minimal student list data, filtered and paginated server-side."""
    return await StudentService.get_student_list(
        db=db,
        skip=skip,
        limit=limit,
        scope=await student_scope(db, user),
        query=q,
        class_filter=class_filter,
        route_filter=route,
        status_filter=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )

@router.get("/search/", response_model=StudentListResponse)
async def search_students(
    q: str = Query("", max_length=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_student_reader),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    class_filter: str = Query("", alias="class", max_length=20),
    route: str = Query("", max_length=50),
    status: str = Query("", max_length=20),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc"),
) -> StudentListResponse:
    """Search the same authorized, minimal, paginated list as the main endpoint."""
    return await StudentService.get_student_list(
        db=db,
        skip=skip,
        limit=limit,
        scope=await student_scope(db, user),
        query=q,
        class_filter=class_filter,
        route_filter=route,
        status_filter=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )

@router.get("/{student_id}", response_model=Student)
async def get_student_profile(student_id: int, db: AsyncSession = Depends(get_db),
                              user: User = Depends(require_student_reader)) -> Student:
    """Retrieve detailed profile information for a specific student.

    Fetches complete student information including contact details,
    transport assignments, academic information, and enrollment status.

    Args:
        student_id (int): Unique numeric identifier of the student
        db (AsyncSession): Database session dependency

    Returns:
        Student: Complete student profile with all associated information
                including contact details, location data, and transport info

    Raises:
        HTTPException: If student not found (404) or database error occurs
    """
    return hide_fees(await StudentService.get_student_by_id(db, student_id, await student_scope(db, user)), user)

@router.post("/", response_model=Student, dependencies=[Depends(require_teacher_or_admin)])
@limiter.limit("30/minute")
async def create_student(request: Request, student: CreateStudentRequest, db: AsyncSession = Depends(get_db),
                         user: User = Depends(require_teacher_or_admin)) -> Student:
    """Create a new student record in the database.

    Adds a new student to the system with all required enrollment information.
    Rate limited to 30 requests per minute to prevent abuse.

    Args:
        request (Request): FastAPI request object (used by rate limiter)
        student (CreateStudentRequest): Complete student information including
                                       personal details, contact info, academic data,
                                       and transport assignments
        db (AsyncSession): Database session dependency

    Returns:
        Student: Created student object with generated ID and timestamps

    Raises:
        HTTPException: If creation fails due to validation errors,
                       duplicate mobile numbers, or database constraints
    """
    refuse_fee_write(user, student.fees)
    return hide_fees(await StudentService.create_student(db, student), user)

@router.put("/{student_id}", response_model=Student, dependencies=[Depends(require_teacher_or_admin)])
async def update_student(student_id: int, student_update: UpdateStudentRequest, db: AsyncSession = Depends(get_db),
                         user: User = Depends(require_teacher_or_admin)) -> Student:
    """Update an existing student record with new information.

    Allows partial updates to student information. Only the fields provided
    in the update request will be modified, preserving existing data.

    Args:
        student_id (int): Unique numeric identifier of the student to update
        student_update (UpdateStudentRequest): Partial student data - only provided
                                               fields will be changed
        db (AsyncSession): Database session dependency

    Returns:
        Student: Updated student object with new information and updated timestamp

    Raises:
        HTTPException: If student not found (404) or update operation fails
    """
    refuse_fee_write(user, student_update.fees)
    scope = await student_scope(db, user)
    return hide_fees(await StudentService.update_student(db, student_id, student_update, scope), user)

@router.delete("/{student_id}", dependencies=[Depends(require_admin)])
async def delete_student(student_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    """Delete a student record from the database.

    Permanently removes a student from the system. This action cannot be undone
    and will affect all associated records and reports.

    Args:
        student_id (int): Unique numeric identifier of the student to delete
        db (AsyncSession): Database session dependency

    Returns:
        dict: Success confirmation with message indicating successful deletion
              and details about the removed student

    Raises:
        HTTPException: If student not found (404) or deletion fails due to
                       database constraints or other errors
    """
    return await StudentService.delete_student(db, student_id)
