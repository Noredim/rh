from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://app_runtime:dev_runtime_change_me_in_prod@db:5432/wars_escalas"
    migration_database_url: str = "postgresql+psycopg://wars_migrator:dev_migrator_change_me_in_prod@db:5432/wars_escalas"
    app_db_user: str = "app_runtime"
    app_db_password: str = "dev_runtime_change_me_in_prod"

    redis_url: str = "redis://redis:6379/0"

    jwt_secret_key: str = "dev_jwt_secret_change_me_to_at_least_32_chars_in_prod"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    cors_origins: str = "http://localhost,http://localhost:5173"
    public_sim_rate_limit_per_min: int = 30

    run_seed: bool = True
    platform_admin_email: str = "admin@warslab.example.com"
    platform_admin_password: str = "WarsLab@2026!"
    master_admin_email: str = "ricardo.noredim@stelmat.com.br"
    master_admin_password: str = "099088"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
