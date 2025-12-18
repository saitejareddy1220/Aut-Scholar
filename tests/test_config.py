"""Unit tests for configuration module (no Docker required)"""

import os
import pytest

pytestmark = pytest.mark.unit  # Mark all tests in this module as unit tests

from packages.core.config import Settings, get_settings


def test_settings_defaults():
    """Test that settings object can be created with defaults"""
    settings = Settings()

    assert settings.postgres_user == "autscholar"
    assert settings.postgres_port == 5432
    assert settings.api_port == 8000
    assert settings.environment == "development"


def test_database_url_construction():
    """Test database URL is constructed correctly"""
    settings = Settings(
        postgres_user="testuser",
        postgres_password="testpass",
        postgres_host="testhost",
        postgres_port=5432,
        postgres_db="testdb",
    )

    expected_url = "postgresql://testuser:testpass@testhost:5432/testdb"
    assert settings.database_url == expected_url


def test_redis_url_construction():
    """Test Redis URL is constructed correctly"""
    settings = Settings(
        redis_host="testredis",
        redis_port=6380,
    )

    expected_url = "redis://testredis:6380/0"
    assert settings.redis_url == expected_url


def test_get_settings_cached():
    """Test that get_settings returns cached instance"""
    settings1 = get_settings()
    settings2 = get_settings()

    assert settings1 is settings2
