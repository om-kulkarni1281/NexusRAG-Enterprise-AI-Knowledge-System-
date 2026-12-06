import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt_handler import create_access_token, create_refresh_token, decode_token, hash_token
from app.auth.password import hash_password, verify_password
from app.db.models import RefreshToken, RoleEnum, User
from app.utils.logger import get_logger
from app.config import get_settings

logger = get_logger(__name__)
_s = get_settings()


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    role: RoleEnum,
    full_name: str | None = None,
) -> User:
    if role in (RoleEnum.admin, RoleEnum.demo_admin):
        raise ValueError("Public registration cannot grant administrative privileges.")

    clean_email = email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise ValueError(f"Email already registered: {email}")

    user = User(
        email=clean_email,
        hashed_password=hash_password(password),
        role=role,
        full_name=full_name.strip() if full_name else None,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    logger.info("Registered user %s with role %s", clean_email, role)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    clean_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == clean_email))
    if not user or not verify_password(password, user.hashed_password):
        raise ValueError("Invalid email or password")
    if not user.is_active:
        raise ValueError("Account is inactive")

    user.last_login_at = datetime.now(timezone.utc)
    logger.info("Authenticated user %s", clean_email)
    return user


async def create_tokens(db: AsyncSession, user: User) -> tuple[str, str]:
    tv = user.token_version or 0
    access = create_access_token(str(user.id), user.role.value, token_version=tv)
    refresh = create_refresh_token(str(user.id), token_version=tv)

    token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=_s.jwt_refresh_token_expire_days),
    )
    db.add(token_record)
    logger.info("Issued tokens for user %s", user.id)
    return access, refresh


async def rotate_refresh_token(db: AsyncSession, raw_refresh: str) -> tuple[str, str, User]:
    payload = decode_token(raw_refresh, "refresh")
    user_id = payload["sub"]

    stored = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
    )
    if not stored or stored.expires_at < datetime.now(timezone.utc):
        raise ValueError("Refresh token invalid or expired")

    await db.execute(delete(RefreshToken).where(RefreshToken.id == stored.id))

    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise ValueError("User not found or inactive")
    if payload.get("tv", 0) != (user.token_version or 0):
        raise ValueError("Refresh token invalid or expired")

    access, refresh = await create_tokens(db, user)
    logger.info("Rotated refresh token for user %s", user_id)
    return access, refresh, user


class IncorrectCurrentPasswordError(ValueError):
    """Raised when current password verification fails during password change."""


_COMMON_WEAK_PASSWORDS = frozenset({
    "password",
    "password123",
    "password123!",
    "password@123",
    "password1234",
    "p@ssword1234",
    "p@ssw0rd1234",
    "123456789012",
    "1234567890123",
    "qwerty123456",
    "qwerty@12345",
    "qwertyuiop12",
    "letmein12345",
    "welcome12345",
    "welcome@1234",
    "changeme1234",
    "changeme@123",
    "admin1234567",
    "admin@123456",
    "nexusrag1234",
    "enterpriserag",
    "hr-demo-2026",
    "eng-demo-2026",
    "fin-demo-2026",
    "admin-demo-2026",
})

_WEAK_BASE_STEMS = (
    "password",
    "qwerty",
    "letmein",
    "welcome",
    "changeme",
    "12345678",
    "abcdefgh",
    "iloveyou",
    "admin123",
    "trustno1",
)

_LEET_TRANS = str.maketrans({"@": "a", "0": "o", "1": "i", "3": "e", "$": "s", "!": "i"})


def validate_new_password(
    new_password: str,
    current_password: str | None = None,
    email: str | None = None,
) -> None:
    """Enforce strong, non-compromised password policy for NexusRAG accounts."""
    if not new_password or len(new_password) < 12:
        raise ValueError("New password must be at least 12 characters long.")
    if len(new_password) > 128:
        raise ValueError("New password must not exceed 128 characters.")
    if current_password is not None and new_password == current_password:
        raise ValueError("New password must be different from your current password.")

    has_upper = any(c.isupper() for c in new_password)
    has_lower = any(c.islower() for c in new_password)
    has_digit = any(c.isdigit() for c in new_password)
    has_special = any(not c.isalnum() and not c.isspace() for c in new_password)
    if not (has_upper and has_lower and has_digit and has_special):
        raise ValueError(
            "New password must include uppercase, lowercase, a number, and a special character."
        )

    if re.search(r"(.)\1{3,}", new_password, re.IGNORECASE):
        raise ValueError("New password must not contain 4 or more identical characters in a row.")

    lowered = new_password.strip().lower()
    normalized = lowered.translate(_LEET_TRANS)
    alnum_only = re.sub(r"[^a-z0-9]", "", normalized)
    if lowered in _COMMON_WEAK_PASSWORDS or any(stem in alnum_only for stem in _WEAK_BASE_STEMS):
        raise ValueError("This password is too common or easily guessed. Please choose a stronger password.")

    if email and "@" in email:
        local_part = email.split("@", 1)[0].strip().lower()
        if len(local_part) >= 4 and local_part in lowered:
            raise ValueError("New password must not contain your email username.")


async def change_user_password(
    db: AsyncSession,
    user_id,
    current_password: str,
    new_password: str,
) -> User:
    """Verify current password, persist new hash, bump token_version, and revoke all refresh tokens."""
    user = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if not user or not user.is_active:
        raise ValueError("User not found or inactive.")

    if not verify_password(current_password, user.hashed_password):
        raise IncorrectCurrentPasswordError("Current password is incorrect.")

    validate_new_password(new_password, current_password=current_password, email=user.email)

    now = datetime.now(timezone.utc)
    user.hashed_password = hash_password(new_password)
    user.password_changed_at = now
    user.token_version = (user.token_version or 0) + 1

    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    await db.flush()
    logger.info("Updated password hash and revoked all sessions for user_id=%s", user.id)
    return user


async def revoke_refresh_token(db: AsyncSession, raw_refresh: str) -> None:
    await db.execute(
        delete(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
    )
    logger.info("Revoked refresh token")
