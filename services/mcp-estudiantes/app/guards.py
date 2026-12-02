"""Controles de acceso para herramientas MCP y rutas de historial."""
from fastapi import HTTPException, Request
from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from sqlalchemy.exc import SQLAlchemyError

from app.auth import AUTHENTICATION_CODE, AuthError, CurrentUser, get_or_create_profile, verify_token
from app.db import SessionLocal
from app.models import Profile


def authenticated_user(ctx: Context | Request) -> CurrentUser:
    """Verifica el JWT de las herramientas que solo requieren identidad."""
    request = ctx if isinstance(ctx, Request) else ctx.request_context.request
    authorization = request.headers.get("authorization") if request is not None else None
    try:
        return verify_token(authorization)
    except AuthError as exc:
        if isinstance(ctx, Request):
            raise
        raise ToolError(f"{AUTHENTICATION_CODE}: {exc}") from None


def authenticate(ctx: Context | Request, *, create_profile: bool = False) -> Profile:
    """Verifica el JWT y recupera el perfil local."""
    user = authenticated_user(ctx)
    try:
        with SessionLocal() as db:
            profile = get_or_create_profile(db, user) if create_profile else db.get(Profile, user.user_id)
    except SQLAlchemyError:
        raise ToolError("profile_unavailable: No se pudieron comprobar los permisos.") from None

    if profile is None:
        raise ToolError("permission_denied: No se encontró el perfil del usuario.")
    return profile


def current_http_profile(request: Request) -> Profile:
    try:
        return authenticate(request, create_profile=True)
    except ToolError as exc:
        code, _, message = str(exc).partition(": ")
        status = 403 if code == "permission_denied" else 503
        raise HTTPException(status_code=status, detail=message) from None


def require_role(profile: Profile, role: str) -> None:
    if profile.role != role:
        raise ToolError(f"permission_denied: Se requiere el rol {role}.")


def require_premium(profile: Profile) -> None:
    if profile.plan != "premium":
        raise ToolError("premium_required: Se requiere el plan premium.")
