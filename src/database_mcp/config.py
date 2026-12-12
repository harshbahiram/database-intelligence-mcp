from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "testing", "production"] = "development"

    db_host: str = Field(default="127.0.0.1", min_length=1)
    db_port: int = Field(default=5433, ge=1, le=65535)
    db_name: str = Field(min_length=1)
    db_user: str = Field(min_length=1)
    db_password: SecretStr

    db_sslmode: Literal[
        "disable",
        "allow",
        "prefer",
        "require",
        "verify-ca",
        "verify-full",
    ] = "prefer"

    db_sslrootcert: str | None = None

    db_pool_min_size: int = Field(default=1, ge=1)
    db_pool_max_size: int = Field(default=5, ge=1, le=64)

    db_connect_timeout: int = Field(default=5, ge=1)
    db_statement_timeout: int = Field(default=10000, ge=1)
    db_lock_timeout: int = Field(default=3000, ge=1)
    db_idle_transaction_timeout: int = Field(default=30000, ge=1)

    query_default_limit: int = Field(default=100, ge=1, le=1000)
    query_max_rows: int = Field(default=1000, ge=1, le=10000)
    query_max_length: int = Field(default=10000, ge=1, le=100000)
    field_max_bytes: int = Field(default=65536, ge=1, le=1048576)
    response_max_bytes: int = Field(default=1048576, ge=256, le=16777216)
    request_timeout_seconds: int = Field(default=30, ge=1, le=300)
    requests_per_minute: int = Field(default=120, ge=1, le=10000)
    max_in_flight: int = Field(default=5, ge=1, le=64)

    @model_validator(mode="after")
    def validate_limits(self) -> "Settings":
        if self.query_default_limit > self.query_max_rows:
            raise ValueError("query_default_limit cannot exceed query_max_rows")

        if self.db_pool_min_size > self.db_pool_max_size:
            raise ValueError("db_pool_min_size cannot exceed db_pool_max_size")

        if not self.db_password.get_secret_value().strip():
            raise ValueError("Database password cannot be empty")

        if self.db_lock_timeout > self.db_statement_timeout:
            raise ValueError("db_lock_timeout cannot exceed db_statement_timeout")

        if self.app_env == "production":
            self.validate_production()

        return self

    def validate_production(self) -> None:
        if self.db_sslmode != "verify-full":
            raise ValueError("Production requires db_sslmode=verify-full")

        if self.db_user.strip().lower() == "postgres":
            raise ValueError("Production requires a dedicated database role")

        if not self.db_sslrootcert:
            raise ValueError("Production requires a trusted SSL root certificate")

        try:
            path = Path(self.db_sslrootcert)
            if not path.is_file():
                raise ValueError("Production requires a readable SSL root certificate file")
            with path.open("rb") as certificate:
                if not certificate.read(1):
                    raise ValueError("Production requires a nonempty SSL root certificate")
        except OSError:
            raise ValueError("Production requires a readable SSL root certificate") from None
