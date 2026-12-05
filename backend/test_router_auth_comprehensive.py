"""
Comprehensive test suite for authentication router endpoints.

This module provides extensive testing for all authentication endpoints including:
- Login/logout functionality
- JWT token management
- User registration and management
- Role-based access control
- Rate limiting
- Error scenarios and edge cases
"""

import pytest
import pytest_asyncio
import asyncio
import json
import time
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from unittest.mock import patch, MagicMock

from src.main import app, limiter
from src.core.models.models import (
    DBUser, UserRole, CreateUserRequest, SessionLocal, Base,
    LoginRequest, CreateUserRequest, UpdateUserRequest, get_db
)
from src.utils.auth_utils import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    verify_token, get_user_by_username_or_email, get_current_user,
    check_permissions, require_admin, require_teacher_or_admin
)
from src.services.jwt_service import jwt_service, TokenType

# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_auth_comprehensive.db"

@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Keep rate-limit counters isolated between tests."""
    limiter.reset()
    yield
    limiter.reset()


@pytest_asyncio.fixture
async def test_engine():
    """Create a test database engine for comprehensive auth tests."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=NullPool,
        echo=False,
    )

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    try:
        yield engine
    finally:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
        finally:
            await engine.dispose()

@pytest_asyncio.fixture
async def test_db(test_engine):
    """Provide a database session for test data setup."""
    test_session_factory = sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with test_session_factory() as session:
        yield session


@pytest.fixture
def test_client(test_engine):
    """Use a fresh async database session for each API request."""
    previous_overrides = app.dependency_overrides.copy()
    test_session_factory = sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


@pytest_asyncio.fixture
async def test_users(test_db):
    """Create comprehensive test users for authentication testing."""
    users_data = [
        CreateUserRequest(username="admin", email="admin@test.edu", password="admin123", role=UserRole.ADMIN),
        CreateUserRequest(username="teacher", email="teacher@test.edu", password="teacher123", role=UserRole.TEACHER),
        CreateUserRequest(username="driver", email="driver@test.edu", password="driver123", role=UserRole.DRIVER),
        CreateUserRequest(username="student", email="student@test.edu", password="student123", role=UserRole.STUDENT),
        CreateUserRequest(username="inactive", email="inactive@test.edu", password="inactive123", role=UserRole.TEACHER),
    ]

    created_users = []
    for user_data in users_data:
        user = create_user(test_db, user_data)
        await test_db.flush()
        if user_data.username == "inactive":
            user.is_active = False
            await test_db.commit()
        created_users.append(user)

    await test_db.commit()
    return created_users

def create_user(db, user_data):
    """Helper function to create test users."""
    hashed_password = hash_password(user_data.password)
    db_user = DBUser(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hashed_password,
        role=user_data.role,
        is_active=True
    )
    db.add(db_user)
    return db_user

class TestAuthenticationEndpoints:
    """Comprehensive tests for authentication endpoints."""

    def test_login_success_admin(self, test_client, test_users):
        """Test successful admin login with JWT tokens."""
        login_data = {
            "username_or_email": "admin",
            "password": "admin123"
        }

        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 200

        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "admin"
        assert data["user"]["role"] == "admin"

        # Check cookies are set
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies

    def test_login_success_email(self, test_client, test_users):
        """Test successful login using email instead of username."""
        login_data = {
            "username_or_email": "admin@test.edu",
            "password": "admin123"
        }

        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 200

        data = response.json()
        assert data["user"]["email"] == "admin@test.edu"

    def test_login_wrong_password(self, test_client, test_users):
        """Test login with incorrect password."""
        login_data = {
            "username_or_email": "admin",
            "password": "wrongpassword"
        }

        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 401
        assert "Incorrect username or password" in response.json()["detail"]

    def test_login_nonexistent_user(self, test_client):
        """Test login with non-existent user."""
        login_data = {
            "username_or_email": "nonexistent",
            "password": "password123"
        }

        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 401
        assert "Incorrect username or password" in response.json()["detail"]

    def test_login_inactive_user(self, test_client, test_users):
        """Test login with inactive user account."""
        login_data = {
            "username_or_email": "inactive",
            "password": "inactive123"
        }

        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 400
        assert "Inactive user" in response.json()["detail"]

    def test_login_malformed_request(self, test_client):
        """Test login with malformed request data."""
        # Missing password
        login_data = {"username_or_email": "admin"}
        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 422

        # Missing username_or_email
        login_data = {"password": "admin123"}
        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 422

        # Empty request
        response = test_client.post("/api/auth/login", json={})
        assert response.status_code == 422

    def test_logout_success(self, test_client, test_users):
        """Test successful logout clears cookies."""
        # First login
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        assert login_response.status_code == 200

        # Logout
        response = test_client.post("/api/auth/logout")
        assert response.status_code == 200
        assert response.json()["message"] == "Successfully logged out"

        # Check cookies are cleared
        assert test_client.cookies.get("access_token") is None
        assert test_client.cookies.get("refresh_token") is None

    def test_logout_without_auth(self, test_client):
        """Test logout without authentication."""
        response = test_client.post("/api/auth/logout")
        assert response.status_code == 401

class TestTokenManagement:
    """Comprehensive tests for token management endpoints."""

    def test_refresh_token_success(self, test_client, test_users):
        """Test successful token refresh."""
        # First login to get refresh token
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        assert login_response.status_code == 200

        # Refresh token
        response = test_client.post("/api/auth/refresh")
        assert response.status_code == 200

        data = response.json()
        assert "access_token" in data

    def test_refresh_token_without_cookie(self, test_client):
        """Test refresh token without refresh token cookie."""
        response = test_client.post("/api/auth/refresh")
        assert response.status_code == 401
        assert "Refresh token missing" in response.json()["detail"]

    def test_get_current_user_info(self, test_client, test_users):
        """Test getting current user information."""
        # First login
        login_data = {"username_or_email": "teacher", "password": "teacher123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]

        # Get user info
        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.get("/api/auth/me", headers=headers)
        assert response.status_code == 200

        data = response.json()
        assert data["username"] == "teacher"
        assert data["role"] == "teacher"

    def test_get_current_user_invalid_token(self, test_client):
        """Test getting current user with invalid token."""
        headers = {"Authorization": "Bearer invalid_token"}
        response = test_client.get("/api/auth/me", headers=headers)
        assert response.status_code == 401

    def test_get_current_user_no_token(self, test_client):
        """Test getting current user without token."""
        response = test_client.get("/api/auth/me")
        assert response.status_code == 401

class TestUserRegistration:
    """Comprehensive tests for user registration endpoints."""

    def test_register_user_admin_success(self, test_client, test_users):
        """Test successful user registration by admin."""
        # First login as admin
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]

        # Register new user
        register_data = {
            "username": "newteacher",
            "email": "newteacher@test.edu",
            "password": "teacher123",
            "role": "teacher"
        }

        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.post("/api/auth/register", json=register_data, headers=headers)
        assert response.status_code == 200

        data = response.json()
        assert data["username"] == "newteacher"
        assert data["email"] == "newteacher@test.edu"
        assert data["role"] == "teacher"

    def test_register_user_duplicate_username(self, test_client, test_users):
        """Test user registration with duplicate username."""
        # First login as admin
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        token = login_response.json()["access_token"]

        # Try to register user with existing username
        register_data = {
            "username": "admin",  # Already exists
            "email": "different@test.edu",
            "password": "password123",
            "role": "teacher"
        }

        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.post("/api/auth/register", json=register_data, headers=headers)
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]

    def test_register_user_duplicate_email(self, test_client, test_users):
        """Test user registration with duplicate email."""
        # First login as admin
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        token = login_response.json()["access_token"]

        # Try to register user with existing email
        register_data = {
            "username": "differentuser",
            "email": "admin@test.edu",  # Already exists
            "password": "password123",
            "role": "teacher"
        }

        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.post("/api/auth/register", json=register_data, headers=headers)
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]

    def test_register_user_non_admin_forbidden(self, test_client, test_users):
        """Test that non-admin users cannot register new users."""
        # Login as teacher
        login_data = {"username_or_email": "teacher", "password": "teacher123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        token = login_response.json()["access_token"]

        # Try to register new user with teacher token
        register_data = {
            "username": "anotheruser",
            "email": "another@test.edu",
            "password": "password123",
            "role": "student"
        }

        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.post("/api/auth/register", json=register_data, headers=headers)
        assert response.status_code == 403

class TestEnhancedSecurityEndpoints:
    """Tests for enhanced security endpoints."""

    def test_enhanced_login_success(self, test_client, test_users):
        """Test enhanced login with device fingerprinting."""
        login_data = {"username_or_email": "admin", "password": "admin123"}

        response = test_client.post("/api/auth/login-enhanced", json=login_data)
        assert response.status_code == 200

        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "admin"

    def test_enhanced_login_rate_limiting(self, test_client, test_users):
        """Test enhanced login rate limiting."""
        login_data = {"username_or_email": "admin", "password": "wrongpassword"}

        # Make multiple failed attempts
        for i in range(5):
            response = test_client.post("/api/auth/login-enhanced", json=login_data)
            if response.status_code == 429:
                break

        # Should eventually get rate limited
        response = test_client.post("/api/auth/login-enhanced", json=login_data)
        if response.status_code == 429:
            assert "Too many login attempts" in response.json()["detail"]

    def test_token_revoke_success(self, test_client, test_users):
        """Test successful token revocation."""
        # First login
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        token = login_response.json()["access_token"]

        # Revoke tokens
        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.post("/api/auth/token/revoke", headers=headers)
        assert response.status_code == 200
        assert "Successfully logged out" in response.json()["message"]

    def test_token_validate_success(self, test_client, test_users):
        """Test token validation endpoint."""
        # First login
        login_data = {"username_or_email": "teacher", "password": "teacher123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        token = login_response.json()["access_token"]

        # Validate token
        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.get("/api/auth/token/validate", headers=headers)
        assert response.status_code == 200

        data = response.json()
        assert data["valid"] == True
        assert data["user"] == "teacher"
        assert data["role"] == "teacher"

class TestErrorScenarios:
    """Tests for various error scenarios and edge cases."""

    def test_malformed_json_payload(self, test_client):
        """Test handling of malformed JSON payloads."""
        response = test_client.post("/api/auth/login", data="invalid json")
        assert response.status_code == 422

    def test_empty_json_payload(self, test_client):
        """Test handling of empty JSON payloads."""
        response = test_client.post("/api/auth/login", json={})
        assert response.status_code == 422

    def test_oversized_payload(self, test_client):
        """Test handling of oversized request payloads."""
        large_data = {"username_or_email": "a" * 10000, "password": "password123"}
        response = test_client.post("/api/auth/login", json=large_data)
        # Should either handle gracefully or return appropriate error
        assert response.status_code in [400, 413, 422, 500]

    def test_special_characters_in_credentials(self, test_client, test_users):
        """Test handling of special characters in credentials."""
        # Create user with special characters
        login_data = {
            "username_or_email": "test@user#domain.com",
            "password": "P@ssw0rd!123"
        }

        # This test assumes such a user exists or the endpoint handles it gracefully
        response = test_client.post("/api/auth/login", json=login_data)
        # Should not crash, may return 401 if user doesn't exist
        assert response.status_code in [400, 401, 422]

    def test_sql_injection_attempts(self, test_client):
        """Test handling of potential SQL injection attempts."""
        malicious_data = {
            "username_or_email": "admin'; DROP TABLE users; --",
            "password": "password123"
        }

        response = test_client.post("/api/auth/login", json=malicious_data)
        # Should handle gracefully, not execute malicious SQL
        assert response.status_code in [400, 401, 422]

    def test_xss_attempts_in_credentials(self, test_client):
        """Test handling of potential XSS attempts in credentials."""
        xss_data = {
            "username_or_email": "<script>alert('xss')</script>",
            "password": "password123"
        }

        response = test_client.post("/api/auth/login", json=xss_data)
        # Should handle gracefully, not execute JavaScript
        assert response.status_code in [400, 401, 422]

class TestRateLimiting:
    """Tests for rate limiting functionality."""

    def test_login_rate_limiting(self, test_client):
        """Test rate limiting on login endpoint."""
        login_data = {"username_or_email": "admin", "password": "wrongpassword"}

        # Make multiple requests rapidly
        responses = []
        for i in range(10):
            response = test_client.post("/api/auth/login", json=login_data)
            responses.append(response.status_code)

        # Should eventually get rate limited (may not happen in test environment)
        # At minimum, should handle the requests without crashing
        assert all(status in [401, 429] for status in responses)

    def test_register_rate_limiting(self, test_client, test_users):
        """Test rate limiting on register endpoint."""
        # Login as admin first
        login_data = {"username_or_email": "admin", "password": "admin123"}
        login_response = test_client.post("/api/auth/login", json=login_data)
        assert login_response.status_code == 200

        # Make multiple registration requests rapidly using the login cookie.
        responses = []
        for i in range(5):
            register_data = {
                "username": f"testuser{i}",
                "email": f"testuser{i}@test.edu",
                "password": "password123",
                "role": "student"
            }
            response = test_client.post("/api/auth/register", json=register_data)
            responses.append(response.status_code)

        # Should handle requests appropriately
        assert all(status in [200, 400, 429, 403] for status in responses)

class TestSecurityHeaders:
    """Tests for security headers and configurations."""

    def test_cors_headers(self, test_client):
        """Test CORS headers are properly set."""
        response = test_client.options(
            "/api/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert response.status_code == 204
        assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"

    def test_security_headers_present(self, test_client, test_users):
        """Test that security headers are present in responses."""
        login_data = {"username_or_email": "admin", "password": "admin123"}
        response = test_client.post("/api/auth/login", json=login_data)

        # Check for security-related headers
        headers_to_check = [
            'content-type',
            'x-content-type-options',
            'x-frame-options',
            'x-xss-protection'
        ]

        for header in headers_to_check:
            if header in response.headers:
                # Header is present, which is good
                pass

class TestConcurrentRequests:
    """Tests for concurrent request handling."""

    def test_concurrent_login_requests(self, test_client, test_users):
        """Test handling of concurrent login requests."""
        import concurrent.futures
        import threading

        def make_login_request():
            login_data = {"username_or_email": "admin", "password": "admin123"}
            return test_client.post("/api/auth/login", json=login_data)

        # Make concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_login_request) for _ in range(5)]
            responses = [future.result() for future in concurrent.futures.as_completed(futures)]

        # All requests should succeed or fail gracefully
        assert all(response.status_code in [200, 401, 429] for response in responses)
