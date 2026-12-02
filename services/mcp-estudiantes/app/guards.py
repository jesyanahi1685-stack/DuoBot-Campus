"""Controles de acceso para las herramientas MCP."""
from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from sqlalchemy.exc import SQLAlchemyError

from app.auth import AuthError, CurrentUser, get_or_create_profile, verify_token
from app.db import SessionLocal
from app.models import Profile


def authenticated_user(ctx: Context) -> CurrentUser:
    """Verifica el JWT de las herramientas que solo requieren identidad."""
    request = ctx.request_context.request
    authorization = request.headers.get("authorization") if request is not None else None
    try:
        return verify_token(authorization)
    except AuthError as exc:
        raise ToolError(f"authentication_required: {exc}") from None


def authenticate(ctx: Context, *, create_profile: bool = False) -> Profile:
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


def require_role(profile: Profile, role: str) -> None:
    if profile.role != role:
        raise ToolError(f"permission_denied: Se requiere el rol {role}.")


def require_premium(profile: Profile) -> None:
    if profile.plan != "premium":
        raise ToolError("premium_required: Se requiere el plan premium.")
