import os
from functools import lru_cache

DEFAULT_DEV_SECRET = "dev-secret-change-me"


class Settings:
    """Settings come only from environment variables (12-factor).

    APP_ENV is one of dev, test, prod. Outside dev and test the app refuses to
    start with the default JWT secret, so a forgotten secret can't reach production.
    """

    def __init__(self) -> None:
        self.app_name = "GymFlow API"
        self.api_prefix = "/api/v1"
        self.app_env = os.getenv("APP_ENV", "dev")
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./gymflow.db")
        self.jwt_secret_key = os.getenv("JWT_SECRET_KEY", DEFAULT_DEV_SECRET)
        self.jwt_algorithm = "HS256"
        self.access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
        self.refresh_token_expire_days = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
        self.login_max_attempts = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
        self.login_window_seconds = int(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
        self.cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
        self.default_timezone = os.getenv("DEFAULT_TIMEZONE", "Asia/Kolkata")
        self.seed_demo = os.getenv("SEED_DEMO", "true" if self.app_env == "dev" else "false").lower() == "true"
        self.demo_password = os.getenv("DEMO_PASSWORD", "password123")
        # Browser sessions use httpOnly cookies. Secure (HTTPS-only) everywhere but local dev/test.
        self.cookie_secure = os.getenv("COOKIE_SECURE", "false" if self.app_env in {"dev", "test"} else "true").lower() == "true"
        self.cookie_domain = os.getenv("COOKIE_DOMAIN") or None
        # Where gyms pay their GymFlow subscription (UPI, zero fees). Empty = pay links hidden.
        self.platform_upi_id = os.getenv("PLATFORM_UPI_ID", "")
        self.platform_name = os.getenv("PLATFORM_NAME", "GymFlow")

    def validate(self) -> None:
        if self.app_env not in {"dev", "test"}:
            if self.jwt_secret_key == DEFAULT_DEV_SECRET or len(self.jwt_secret_key) < 32:
                raise RuntimeError("JWT_SECRET_KEY must be set to a random value of 32+ characters outside dev/test")


@lru_cache
def get_settings() -> Settings:
    return Settings()
