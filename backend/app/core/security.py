import hashlib
import hmac
import secrets
import time

from app.core.config import Settings
from app.core.exceptions import AppError

_ITERATIONS = 600_000
_ALGORITHM = "pbkdf2_sha256"


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _derive(password, salt)
    return f"{_ALGORITHM}${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        name, rounds, salt_hex, digest_hex = password_hash.split("$")
        if name != _ALGORITHM or rounds != str(_ITERATIONS):
            return False
        salt, digest = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
    except ValueError:
        return False
    return len(salt) == 16 and hmac.compare_digest(_derive(password, salt), digest)


def _signature(payload: str, settings: Settings) -> str:
    return hmac.digest(settings.secret_key.encode(), payload.encode(), "sha256").hex()


def create_access_token(user_id: int, settings: Settings) -> str:
    expires = int(time.time()) + settings.access_token_expire_minutes * 60
    payload = f"{user_id}.{expires}.{secrets.token_hex(16)}"
    return f"{payload}.{_signature(payload, settings)}"


def decode_access_token(token: str, settings: Settings) -> int:
    invalid = AppError(401, "登录凭证无效或已过期")
    if len(token) > 256 or not token.isascii():
        raise invalid
    payload, _, signature = token.rpartition(".")
    if not hmac.compare_digest(signature, _signature(payload, settings)):
        raise invalid
    try:
        subject, expires, _ = payload.split(".")
        user_id = int(subject)
        if user_id <= 0 or int(expires) <= time.time():
            raise invalid
    except ValueError as exc:
        raise invalid from exc
    return user_id
