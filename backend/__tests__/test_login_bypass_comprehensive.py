"""Regression tests ensuring the insecure login-bypass endpoint is removed."""

from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.api.v1.routers.auth import router


def test_bypass_login_endpoint_is_removed():
    """The removed bypass-login route must not be registered."""
    app = FastAPI()
    app.include_router(router)

    response = TestClient(app).post("/auth/bypass-login")

    assert response.status_code == 404
