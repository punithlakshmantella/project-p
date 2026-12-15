"""Application configuration via environment variables with production safety checks."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "dev-only-change-me-in-production-32chars"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    jwt_secret_key: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=60, ge=1, le=1440)

    admin_email: str = "admin@example.com"
    admin_password: str = "AdminPass123!"
    admin_username: str = "Admin"

    frontend_origin: str = "http://localhost:5173"
    cors_allow_origins: str = "http://localhost:5173,http://localhost:3000"
    vercel_url: str | None = None
    vercel_project_production_url: str | None = None

    aws_region: str = "us-east-1"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    aws_endpoint_url: str | None = None

    s3_bucket_name: str = "imgmod-uploads-dev"
    s3_presign_expiry_seconds: int = Field(default=300, ge=30, le=3600)

    dynamodb_table_prefix: str = "imgmod_"
    auto_create_resources: bool = True

    moderation_mock: bool = True
    rekognition_min_confidence: float = Field(default=50.0, ge=0.0, le=100.0)

    max_upload_size_mb: int = Field(default=10, ge=1, le=50)
    max_files_per_upload: int = Field(default=20, ge=1, le=50)

    cloudwatch_logs_enabled: bool = False
    cloudwatch_log_group: str = "/imgmod/backend"

    ses_enabled: bool = False
    ses_sender_email: str = "noreply@example.com"

    rate_limit_default_per_minute: int = Field(default=120, ge=1)
    rate_limit_auth_per_minute: int = Field(default=10, ge=1)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]
        if self.frontend_origin and self.frontend_origin not in origins:
            origins.append(self.frontend_origin)
        for host in (self.vercel_url, self.vercel_project_production_url):
            if host:
                clean = host.strip().removeprefix("https://").removeprefix("http://")
                url = f"https://{clean}"
                if clean and url not in origins:
                    origins.append(url)
        return origins

    @property
    def users_table_name(self) -> str:
        return f"{self.dynamodb_table_prefix}users"

    @property
    def images_table_name(self) -> str:
        return f"{self.dynamodb_table_prefix}images"

    @property
    def audit_table_name(self) -> str:
        return f"{self.dynamodb_table_prefix}audit"

    @property
    def notifications_table_name(self) -> str:
        return f"{self.dynamodb_table_prefix}notifications"

    def validate_production_guards(self) -> None:
        """Refuse to boot in production with an insecure or default JWT secret."""
        if not self.is_production:
            return
        if self.jwt_secret_key == DEFAULT_JWT_SECRET or len(self.jwt_secret_key) < 32:
            raise RuntimeError(
                "Refusing to start in production with default or short JWT_SECRET_KEY "
                "(must be >= 32 characters and not the example value)."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
