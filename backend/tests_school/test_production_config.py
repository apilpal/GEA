import pytest

from src.core.config.config import Config


def make_config(environment="production", cors='["https://school.example.com"]',
                bypass=False):
    config = Config.__new__(Config)
    config.ENVIRONMENT = environment
    config.CORS_ORIGINS_STR = cors
    config.LOGIN_BYPASS_ENABLED = bypass
    config.CORS_ORIGINS = []
    return config


def test_production_accepts_explicit_https_origins():
    config = make_config(
        cors='["https://school.example.com", "https://www.school.example.com"]'
    )
    config._parse_cors_origins()
    config._validate_production_settings()
    assert config.CORS_ORIGINS == [
        "https://school.example.com",
        "https://www.school.example.com",
    ]


@pytest.mark.parametrize("cors", [
    "not-valid-json",
    "[]",
    '["*"]',
    '["null"]',
    '["http://school.example.com"]',
    '["https://localhost:5173"]',
    '["https://127.0.0.1"]',
    '["https://192.168.1.10"]',
    '["https://169.254.1.2"]',
    '["https://school.example.com/admin"]',
    '["https://user:pass@school.example.com"]',
])
def test_production_rejects_unsafe_cors_origins(cors):
    config = make_config(cors=cors)
    with pytest.raises(ValueError):
        config._parse_cors_origins()
        config._validate_production_settings()


def test_production_rejects_login_bypass():
    config = make_config(bypass=True)
    config._parse_cors_origins()
    with pytest.raises(ValueError, match="LOGIN_BYPASS_ENABLED"):
        config._validate_production_settings()


def test_development_keeps_localhost_fallback_for_invalid_cors():
    config = make_config(environment="development", cors="invalid")
    config._parse_cors_origins()
    assert config.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
