import pytest
from psycopg.conninfo import conninfo_to_dict
from pydantic import ValidationError

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool


@pytest.fixture
def config_values():
    return {
        "app_env": "development",
        "db_host": "localhost",
        "db_port": 5433,
        "db_name": "test_database",
        "db_user": "mcp_reader",
        "db_password": "test-password",
        "db_sslmode": "prefer",
        "db_sslrootcert": None,
        "db_statement_timeout": 10000,
        "db_lock_timeout": 3000,
        "db_idle_transaction_timeout": 30000,
    }


def test_development_configuration(config_values):
    settings = Settings(_env_file=None, **config_values)

    assert settings.app_env == "development"
    assert settings.db_sslmode == "prefer"


@pytest.mark.parametrize(
    "sslmode",
    ["disable", "allow", "prefer", "require", "verify-ca", "verify-full"],
)
def test_valid_ssl_modes(config_values, sslmode):
    config_values["db_sslmode"] = sslmode

    settings = Settings(_env_file=None, **config_values)

    assert settings.db_sslmode == sslmode


def test_invalid_ssl_mode(config_values):
    config_values["db_sslmode"] = "invalid"

    with pytest.raises(ValidationError):
        Settings(_env_file=None, **config_values)


def test_invalid_application_environment(config_values):
    config_values["app_env"] = "invalid"

    with pytest.raises(ValidationError):
        Settings(_env_file=None, **config_values)


@pytest.mark.parametrize(
    "sslmode",
    ["disable", "allow", "prefer", "require", "verify-ca"],
)
def test_production_rejects_insecure_ssl(config_values, sslmode):
    config_values.update(
        app_env="production",
        db_sslmode=sslmode,
    )

    with pytest.raises(ValidationError, match="verify-full"):
        Settings(_env_file=None, **config_values)


def test_production_requires_dedicated_role(config_values):
    config_values.update(
        app_env="production",
        db_sslmode="verify-full",
        db_sslrootcert="/certs/ca.pem",
        db_user="postgres",
    )

    with pytest.raises(ValidationError, match="dedicated"):
        Settings(_env_file=None, **config_values)


def test_production_requires_root_certificate(config_values):
    config_values.update(
        app_env="production",
        db_sslmode="verify-full",
    )

    with pytest.raises(ValidationError, match="certificate"):
        Settings(_env_file=None, **config_values)


def test_valid_production_configuration(config_values, tmp_path):
    certificate = tmp_path / "ca.pem"
    certificate.write_text("test certificate")
    config_values.update(
        app_env="production",
        db_sslmode="verify-full",
        db_sslrootcert=str(certificate),
    )

    settings = Settings(_env_file=None, **config_values)

    assert settings.app_env == "production"
    assert settings.db_sslmode == "verify-full"


@pytest.mark.parametrize("password", ["", " ", "   "])
def test_empty_password_rejected(config_values, password):
    config_values["db_password"] = password

    with pytest.raises(ValidationError, match="password"):
        Settings(_env_file=None, **config_values)


def test_password_not_exposed(config_values):
    settings = Settings(_env_file=None, **config_values)

    assert "test-password" not in repr(settings)
    assert "test-password" not in settings.model_dump_json()


@pytest.mark.parametrize(
    "field",
    [
        "db_connect_timeout",
        "db_statement_timeout",
        "db_lock_timeout",
        "db_idle_transaction_timeout",
    ],
)
def test_invalid_timeout(config_values, field):
    config_values[field] = 0

    with pytest.raises(ValidationError):
        Settings(_env_file=None, **config_values)


def test_lock_timeout_cannot_exceed_statement_timeout(config_values):
    config_values.update(
        db_statement_timeout=1000,
        db_lock_timeout=3000,
    )

    with pytest.raises(ValidationError, match="db_lock_timeout"):
        Settings(_env_file=None, **config_values)


def test_connection_pool_configuration(config_values):
    settings = Settings(_env_file=None, **config_values)
    pool = create_pool(settings)

    try:
        connection = conninfo_to_dict(pool.conninfo)

        assert connection["sslmode"] == "prefer"
        assert connection["application_name"] == "database-intelligence-mcp"

        options = connection["options"]

        assert "default_transaction_read_only=on" in options
        assert "statement_timeout=10000" in options
        assert "lock_timeout=3000" in options
        assert "idle_in_transaction_session_timeout=30000" in options
        assert "search_path=pg_catalog,public" in options

    finally:
        pool.close()


def test_connection_pool_ssl_certificate(config_values, tmp_path):
    certificate = tmp_path / "ca.pem"
    certificate.write_text("test certificate")
    config_values.update(
        app_env="production",
        db_sslmode="verify-full",
        db_sslrootcert=str(certificate),
    )

    settings = Settings(_env_file=None, **config_values)
    pool = create_pool(settings)

    try:
        connection = conninfo_to_dict(pool.conninfo)

        assert connection["sslmode"] == "verify-full"
        assert connection["sslrootcert"] == str(certificate)

    finally:
        pool.close()
