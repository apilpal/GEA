"""
Tests for main.py modules to improve test coverage.
"""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


class TestMainModule:
    """Test cases for the main module functionality."""

    def test_main_module_imports(self):
        """Test that main module properly imports and exports the app."""
        # Test backend/main.py
        import backend.main
        assert hasattr(backend.main, 'app')
        assert backend.main.app is not None

        # Test backend/src/main.py
        import backend.src.main
        assert hasattr(backend.src.main, 'app')
        assert hasattr(backend.src.main, 'create_app')
        assert backend.src.main.app is not None

    def test_create_app_functionality(self):
        """Test the create_app function creates a proper FastAPI app."""
        from src.main import create_app

        app = create_app()

        # Verify it's a FastAPI app
        assert hasattr(app, 'routes')
        assert hasattr(app, 'middleware')

        # Check that essential routes are included
        route_paths = [route.path for route in app.routes]
        assert '/api/health' in route_paths

    def test_app_configuration(self):
        """Test that the app is properly configured with middleware and settings."""
        from src.main import app

        # Test that CORS middleware is configured
        assert any(middleware.cls.__name__ == 'CORSMiddleware' for middleware in app.user_middleware)

        # Test that rate limiting middleware is configured
        assert any(middleware.cls.__name__ == 'SlowAPIMiddleware' for middleware in app.user_middleware)

    def test_health_check_endpoint(self):
        """Test the health check endpoint functionality."""
        from src.main import app

        client = TestClient(app)
        response = client.get("/api/health")

        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'ok'

    def test_error_handling(self):
        """Test global error handling in the application."""
        from src.main import app

        # Create a route that raises an exception to test error handling
        @app.get("/test-error")
        async def test_error():
            raise Exception("Test error")

        client = TestClient(app)
        response = client.get("/test-error")

        # Should return 500 with proper error format
        assert response.status_code == 500
        data = response.json()
        assert 'detail' in data
        assert data['detail'] == 'Internal server error'

    def test_middleware_configuration(self):
        """Test that middleware is properly configured."""
        from src.main import app

        # Test security headers middleware
        client = TestClient(app)
        response = client.get("/api/health")

        # Check security headers
        assert response.headers.get('X-Content-Type-Options') == 'nosniff'
        assert response.headers.get('X-Frame-Options') == 'DENY'
        assert response.headers.get('X-XSS-Protection') == '1; mode=block'
        csp = response.headers.get('Content-Security-Policy', '')
        for directive in (
            "default-src 'self'",
            "base-uri 'self'",
            "object-src 'none'",
            "frame-ancestors 'none'",
            "form-action 'self'",
            "script-src 'self'",
            "style-src 'self'",
            "img-src 'self' data: blob:",
            "connect-src 'self' ws: wss:",
            "worker-src 'self' blob:",
            "manifest-src 'self'",
        ):
            assert directive in csp
        assert "'unsafe-inline'" not in csp
        assert "'unsafe-eval'" not in csp

    def test_lifespan_events(self):
        """Test application lifespan event handling."""
        from src.main import app

        # The lifespan should be configured
        assert hasattr(app, 'router')
        assert app.router.lifespan_context is not None

    def test_rate_limiting_configuration(self):
        """Test that rate limiting is properly configured."""
        from src.main import app

        # Check that rate limiter is attached to app state
        assert hasattr(app.state, 'limiter')
        assert app.state.limiter is not None

    def test_static_files_mounting(self):
        """Test that static files are properly mounted."""
        from src.main import app

        # Check that static files are mounted
        mounted_routes = [route for route in app.routes if hasattr(route, 'app')]
        assert len(mounted_routes) > 0

    @patch('backend.src.main.config')
    def test_production_middleware_configuration(self, mock_config):
        """Test middleware configuration in production mode."""
        # Mock production configuration
        mock_config.is_production = True
        mock_config.SSL_CERT_PATH = '/path/to/cert'
        mock_config.SSL_KEY_PATH = '/path/to/key'
        mock_config.CORS_ORIGINS = ['https://example.com']

        from src.main import create_app

        app = create_app()

        # In production, should have trusted host middleware
        assert any(middleware.cls.__name__ == 'TrustedHostMiddleware' for middleware in app.user_middleware)


if __name__ == '__main__':
    pytest.main([__file__])
