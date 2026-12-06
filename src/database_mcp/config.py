from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5433, ge=1, le=65535)
    db_name: str
    db_user: str
    db_password: SecretStr

    db_pool_min_size: int = Field(default=1, ge=1)
    db_pool_max_size: int = Field(default=5, ge=1)
    db_connect_timeout: int = Field(default=5, ge=1)
    db_statement_timeout: int = Field(default=10000, ge=1)

    query_default_limit: int = Field(default=100, ge=1, le=1000)
    query_max_rows: int = Field(default=1000, ge=1, le=10000)
    query_max_length: int = Field(default=10000, ge=1)

    @model_validator(mode="after")
    def validate_limits(self) -> "Settings":
        if self.query_default_limit > self.query_max_rows:
            raise ValueError("query_default_limit cannot exceed query_max_rows")

        if self.db_pool_min_size > self.db_pool_max_size:
            raise ValueError("db_pool_min_size cannot exceed db_pool_max_size")

        return self
