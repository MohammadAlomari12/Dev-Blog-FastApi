from datetime import datetime, timedelta,timezone
from jose import JWTError, jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from app.core.config import settings

ACCESS_TOKEN_COOKIE_NAME = "access_token"

password_hasher = PasswordHash((Argon2Hasher(),))

def hash_password(password: str) -> str:
    return password_hasher.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    return password_hasher.verify(password, hashed_password)

def create_access_token(
        subject:str,
        expire_delta:timedelta|None = None,
        session_version: int = 0,
        )->str:
    expire=datetime.now(timezone.utc) + (
        expire_delta or timedelta(
            minutes=settings.access_token_expire_minutes
        )
    )
    payload = {
        "sub": subject,
        "session_version": session_version,
        "exp": expire
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
       
    except JWTError:
        raise ValueError("Invalid or expired access token")