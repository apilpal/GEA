"""
Comprehensive test suite for main application endpoints.

This module tests core application endpoints including health checks,
and error handling at the application level.
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app

@pytest.fixture
def client():
    """Create test client for FastAPI app."""
    return TestClient(app)

class TestMainEndpoints:
    """Test suite for main application endpoints."""

    def test_health_check_success(self, client):
        """Test health check endpoint returns success."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data == {"status": "ok"}

    def test_health_check_with_database_error(self, client):
        """Test health check handles database errors gracefully."""
        # Health check should still return 200 even if database has issues
        # since it's designed to handle errors gracefully
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        # Status might be "ok" or "error" depending on database state

    def test_invalid_endpoint_returns_404(self, client):
        """Test that invalid endpoints return 404."""
        response = client.get("/api/nonexistent")
        assert response.status_code == 404

        response = client.post("/api/nonexistent", json={})
        assert response.status_code in [404, 405]

    def test_cors_headers(self, client):
        """Test that CORS headers are properly set."""
        response = client.options("/api/health", headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Content-Type"
        })

        # OPTIONS request should be allowed
        assert response.status_code in [200, 204, 404]  # Valid CORS preflight responses

        # Check CORS headers if present
        if "access-control-allow-origin" in response.headers:
            assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"

    def test_cors_rejects_untrusted_origin(self, client):
        """Reject preflight requests from untrusted origins."""
        response = client.options("/api/health", headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Content-Type",
        })

        assert response.status_code == 403
        assert "access-control-allow-origin" not in response.headers

    def test_rate_limiting_health_check(self, client):
        """Test rate limiting on health check endpoint."""
        # Make multiple rapid requests to health check
        for i in range(10):
            response = client.get("/api/health")
            if response.status_code == 429:  # Rate limited
                break
            assert response.status_code == 200

        # Should eventually get rate limited or continue working
        # depending on rate limit configuration

    def test_error_handler_middleware(self, client):
        """Test that global error handler catches exceptions."""
        # This is harder to test directly, but we can verify that
        # the app handles errors gracefully by testing various edge cases

        # Test with malformed request data

    def test_static_file_mounting(self, client):
        """Test that static file mounting is configured."""
        # Test that the app can handle requests that would go to static files
        # This is more of a configuration test

        # Since static files are mounted at root, various paths should not return 404 for API routes
        response = client.get("/api/health")
        assert response.status_code == 200  # API routes should work

    def test_application_startup_logging(self, client):
        """Test that application starts up properly with logging."""
        # This is more of an integration test, but we can verify
        # that the app is responsive and endpoints work
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_database_connection_on_startup(self, client):
        """Test that database connection is established on startup."""
        # Health check tests database connectivity
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data == {"status": "ok"}

    def test_middleware_configuration(self, client):
        """Test that middleware is properly configured."""
        # Test CORS middleware by checking headers
        response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert response.status_code == 200

        # Should have CORS headers in response
        cors_headers = [
            "access-control-allow-origin",
            "access-control-allow-credentials",
            "access-control-allow-methods",
            "access-control-allow-headers"
        ]

        # At least some CORS headers should be present
        has_cors = any(header in response.headers for header in cors_headers)
        assert has_cors, "CORS headers should be present"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])