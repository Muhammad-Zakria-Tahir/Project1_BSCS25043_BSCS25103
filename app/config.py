import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
    DB_NAME: str = os.getenv("DB_NAME", "fixfit_db")
    DB_USER: str = os.getenv("DB_USER", "fixfit_user")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

    VM_LAB_IP: str = os.getenv("VM_LAB_IP", "192.168.43.20")

    JWT_SECRET: str = os.getenv("JWT_SECRET", "")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

    FIELD_ENCRYPTION_KEY: str = os.getenv("FIELD_ENCRYPTION_KEY", "")
    COOKIE_NAME: str = os.getenv("COOKIE_NAME", "fixfit_token")


settings = Settings()