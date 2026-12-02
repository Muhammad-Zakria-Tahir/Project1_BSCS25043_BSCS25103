from datetime import datetime, timedelta, timezone
import bcrypt
from cryptography.fernet import Fernet, InvalidToken
import jwt
from app.config import settings

_fernet = Fernet(settings.FIELD_ENCRYPTION_KEY.encode("utf-8"))


def hash_password(plain_password: str) -> str:
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def encrypt_phone(phone: str) -> str:
    token = _fernet.encrypt(phone.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_phone(encrypted_phone: str) -> str:
    try:
        plain = _fernet.decrypt(encrypted_phone.encode("utf-8"))
        return plain.decode("utf-8")
    except InvalidToken:
        return "[unreadable]"


def create_access_token(user_id: int, username: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError:
        return None