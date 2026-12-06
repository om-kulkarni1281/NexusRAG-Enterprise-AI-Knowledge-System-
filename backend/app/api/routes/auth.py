from urllib.parse import urlparse

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models import RoleEnum, User
from app.db.postgres import get_db
from app.schemas.auth import (
    ChangePasswordRequest,
    ChangePasswordResponse,
    LoginRequest,
    SignupRequest,
    SignupResponse,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import (
    IncorrectCurrentPasswordError,
    authenticate_user,
    change_user_password,
    create_tokens,
    register_user,
    revoke_refresh_token,
    rotate_refresh_token,
)
from app.config import get_settings
from app.state import limiter

router = APIRouter(prefix="/auth", tags=["auth"])
_s = get_settings()


def _get_cookie_opts(request: Request) -> dict:
    is_secure = _s.app_env == "production" and (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto") == "https"
    )
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": is_secure,
    }


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
@router.post("/signup/", response_model=SignupResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
@limiter.limit("30/minute")
async def signup(request: Request, body: SignupRequest, db: AsyncSession = Depends(get_db)):
    if body.department in (RoleEnum.admin, RoleEnum.demo_admin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Public registration cannot grant administrative privileges.",
        )
    try:
        user = await register_user(
            db=db,
            email=body.email,
            password=body.password,
            role=body.department,
            full_name=body.full_name,
        )
        await db.commit()
    except ValueError as exc:
        err_msg = str(exc)
        if "already registered" in err_msg.lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    return SignupResponse(
        message="Account created successfully. You can now log in.",
        user=UserResponse(
            id=str(user.id),
            email=user.email,
            role=user.role,
            full_name=user.full_name,
            is_active=user.is_active,
        ),
    )


@router.post("/login", response_model=TokenResponse)
@router.post("/login/", response_model=TokenResponse, include_in_schema=False)
@limiter.limit("60/minute")
async def login(request: Request, body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    from app.security.token_blacklist import check_account_lockout, record_failed_login, record_successful_login
    is_locked, remaining_sec = check_account_lockout(body.email, client_ip)
    if is_locked:
        from app.security.audit_logger import log_account_lockout
        log_account_lockout(email=body.email, client_ip=client_ip, attempt_count=5)
        mins = max(1, remaining_sec // 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account is temporarily locked due to excessive failed attempts. Please try again in {mins} minutes.",
        )

    try:
        user = await authenticate_user(db, body.email, body.password)
        access, refresh = await create_tokens(db, user)
        await db.commit()
        record_successful_login(body.email, client_ip)
    except ValueError as exc:
        record_failed_login(body.email, client_ip)
        err_msg = str(exc).lower()
        if "inactive" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive or pending approval.",
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    cookie_opts = _get_cookie_opts(request)
    response.set_cookie("access_token", access, max_age=_s.jwt_access_token_expire_minutes * 60, **cookie_opts)
    response.set_cookie("refresh_token", refresh, max_age=_s.jwt_refresh_token_expire_days * 86400, **cookie_opts)
    return TokenResponse(
        access_token=access,
        user=UserResponse(
            id=str(user.id),
            email=user.email,
            role=user.role,
            full_name=user.full_name,
            is_active=user.is_active,
        ),
    )


@router.post("/refresh", response_model=TokenResponse)
@router.post("/refresh/", response_model=TokenResponse, include_in_schema=False)
async def refresh(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No refresh token")
    try:
        access, new_refresh, _ = await rotate_refresh_token(db, refresh_token)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid or expired")

    cookie_opts = _get_cookie_opts(request)
    response.set_cookie("access_token", access, max_age=_s.jwt_access_token_expire_minutes * 60, **cookie_opts)
    response.set_cookie("refresh_token", new_refresh, max_age=_s.jwt_refresh_token_expire_days * 86400, **cookie_opts)
    return TokenResponse(access_token=access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
@router.post("/logout/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def logout(
    request: Request,
    response: Response,
    access_token: str | None = Cookie(default=None),
    refresh_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    from app.security.token_blacklist import revoke_token
    token = None
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    elif access_token:
        token = access_token
    if token:
        revoke_token(token, reason="user_logout")
        from app.security.audit_logger import log_token_revocation
        client_ip = request.client.host if request.client else "unknown"
        log_token_revocation(user_email=_.email, reason="user_logout", client_ip=client_ip)

    if refresh_token:
        await revoke_refresh_token(db, refresh_token)
    cookie_opts = _get_cookie_opts(request)
    response.delete_cookie("access_token", httponly=cookie_opts["httponly"], samesite=cookie_opts["samesite"], secure=cookie_opts["secure"])
    response.delete_cookie("refresh_token", httponly=cookie_opts["httponly"], samesite=cookie_opts["samesite"], secure=cookie_opts["secure"])


def _extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return None


def _verify_csrf_origin(request: Request) -> None:
    """Validate Origin/Referer against allowed origins when cookie-based auth is used."""
    if _extract_bearer_token(request):
        return

    source = request.headers.get("origin") or request.headers.get("referer")
    if not source:
        return

    parsed = urlparse(source)
    if not parsed.scheme or not parsed.netloc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF verification failed.",
        )

    source_origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
    allowed = {o.strip().rstrip("/").lower() for o in _s.cors_origin.split(",") if o.strip()}
    host_header = (request.headers.get("host") or "").strip().lower()
    if host_header:
        allowed.add(f"{request.url.scheme.lower()}://{host_header}")
        allowed.add(f"https://{host_header}")
        allowed.add(f"http://{host_header}")
    if parsed.hostname in ("localhost", "127.0.0.1"):
        return

    if source_origin not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF verification failed: untrusted origin.",
        )


@router.get("/me", response_model=UserResponse)
@router.get("/me/", response_model=UserResponse, include_in_schema=False)
async def me(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        role=current_user.role,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
    )


@router.post("/change-password", response_model=ChangePasswordResponse)
@router.post("/change-password/", response_model=ChangePasswordResponse, include_in_schema=False)
@limiter.limit("60/minute")
async def change_password(
    request: Request,
    response: Response,
    body: ChangePasswordRequest,
    access_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.security.token_blacklist import (
        check_password_change_lockout,
        clear_password_change_attempts,
        record_failed_password_change,
        revoke_token,
    )
    from app.security.audit_logger import (
        log_password_change_failed,
        log_password_changed,
    )

    _verify_csrf_origin(request)
    client_ip = request.client.host if request.client else "unknown"
    user_id_str = str(current_user.id)

    is_locked, remaining_secs = check_password_change_lockout(user_id_str)
    if is_locked:
        log_password_change_failed(
            user_email=current_user.email,
            reason="rate_limited",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed password attempts. Please wait {max(1, remaining_secs // 60)} minutes and try again.",
            headers={"Retry-After": str(remaining_secs)},
        )

    try:
        updated_user = await change_user_password(
            db=db,
            user_id=current_user.id,
            current_password=body.current_password,
            new_password=body.new_password,
        )
    except IncorrectCurrentPasswordError:
        attempts = record_failed_password_change(user_id_str, client_ip=client_ip)
        log_password_change_failed(
            user_email=current_user.email,
            reason="incorrect_current_password",
            attempt_count=attempts,
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    except ValueError as exc:
        log_password_change_failed(
            user_email=current_user.email,
            reason="policy_validation_failed",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    clear_password_change_attempts(user_id_str)

    # Revoke active token by JTI immediately (DB refresh tokens deleted & token_version bumped above)
    active_token = _extract_bearer_token(request) or access_token
    if active_token:
        revoke_token(active_token, reason="password_changed")

    log_password_changed(
        user_email=updated_user.email,
        user_id=user_id_str,
        client_ip=client_ip,
    )

    cookie_opts = _get_cookie_opts(request)
    response.delete_cookie("access_token", httponly=cookie_opts["httponly"], samesite=cookie_opts["samesite"], secure=cookie_opts["secure"])
    response.delete_cookie("refresh_token", httponly=cookie_opts["httponly"], samesite=cookie_opts["samesite"], secure=cookie_opts["secure"])

    return ChangePasswordResponse(
        message="Password changed successfully. Please log in again with your new password."
    )
