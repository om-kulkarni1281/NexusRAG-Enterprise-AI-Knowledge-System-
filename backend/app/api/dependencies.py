from fastapi import Cookie, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.auth.jwt_handler import decode_token
from app.db.models import RoleEnum, User
from app.db.postgres import get_read_db

_bearer_security = HTTPBearer(auto_error=False)


async def get_current_user(
    auth_header: HTTPAuthorizationCredentials | None = Depends(_bearer_security),
    access_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_read_db),
) -> User:
    token = None
    if auth_header and auth_header.credentials:
        token = auth_header.credentials
    elif access_token:
        token = access_token

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(token, "access")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    from app.security.token_blacklist import is_token_revoked
    if is_token_revoked(token, payload=payload):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked or logged out. Please log in again.",
        )

    user = await db.scalar(select(User).where(User.id == payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    if payload.get("tv", 0) != (user.token_version or 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been invalidated due to a password change. Please log in again.",
        )
    return user


def require_role(*roles: RoleEnum):
    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this department. Please contact your administrator if you need access.",
            )
        return current_user
    return _check
