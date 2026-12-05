import pytest
from pydantic import ValidationError

from database_mcp.config import Settings


def test_valid_settings() -> None:
    settings = Settings(
        _env_file=None,
        db_name="test_db",
        db_user="test_user",
        db_password="test_password",
        db_port=5433,
    )

    assert settings.db_name == "test_db"
    assert settings.db_port == 5433
    assert settings.db_password.get_secret_value() == "test_password"
    assert "test_password" not in repr(settings)


def test_invalid_port() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            db_name="test_db",
            db_user="test_user",
            db_password="test_password",
            db_port=70000,
        )
