import os
from functools import lru_cache


class Settings:
    app_name = "GymFlow API"
    api_prefix = "/api/v1"
    database_url = os.getenv("DATABASE_URL", "sqlite:///./gymflow.db")
    jwt_secret_key = os.getenv("JWT_SECRET_KEY", "dev-secret-change-me")
    jwt_algorithm = "HS256"
    access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")


@lru_cache
def get_settings() -> Settings:
    return Settings()
