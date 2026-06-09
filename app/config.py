from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "HHC Attendance System"
    SECRET_KEY: str = "change-this-secret-key-in-production-use-long-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480  # 8 hours

    DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/face_attendance"

    FACE_RECOGNITION_TOLERANCE: float = 0.55
    FACE_RECOGNITION_MODEL: str = "hog"  # "hog" (CPU) or "cnn" (GPU, slower)

    UPLOAD_DIR: str = "uploads/faces"
    LOG_DIR: str = "logs"

    DUPLICATE_SCAN_COOLDOWN_SECONDS: int = 30
    MIN_TIMEOUT_MINUTES: int = 60  # Minimum minutes between time-in and time-out

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
