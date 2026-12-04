"""Herramientas MCP de cuenta (comunes a ambos proyectos).

Cada herramienta lee el JWT del encabezado Authorization de la peticion MCP y
valida al usuario en el servidor. Ninguna recibe un user_id como parametro:
solo pueden ver los datos del usuario autenticado (permisos minimos).
"""
from mcp.server.fastmcp import Context, FastMCP
from sqlalchemy import select

from app.db import SessionLocal
from app.guards import authenticate
from app.models import Subscription
from app.tool_meta import tool_meta

_ACCOUNT_ACCESS = {
    "authentication": "jwt",
    "profile_required": True,
    "role": None,
    "plans": ["free", "premium"],
}
_ACCOUNT_ERRORS = {
    "authentication_required": "Falta el JWT o es inválido o vencido.",
    "profile_unavailable": "No se pudo comprobar el perfil.",
}


def register(mcp: FastMCP) -> None:
    @mcp.tool(meta=tool_meta(_ACCOUNT_ACCESS, _ACCOUNT_ERRORS))
    def get_user_profile(ctx: Context) -> dict:
        """Devuelve el perfil del usuario autenticado: correo, rol (user/admin) y plan (free/premium)."""
        p = authenticate(ctx, create_profile=True)
        return {"user_id": p.user_id, "email": p.email, "role": p.role, "plan": p.plan}

    @mcp.tool(meta=tool_meta(_ACCOUNT_ACCESS, _ACCOUNT_ERRORS))
    def get_subscription_status(ctx: Context) -> dict:
        """Devuelve el plan del usuario autenticado y el estado de su suscripcion de pago
        (inactive si nunca ha contratado el plan premium)."""
        p = authenticate(ctx, create_profile=True)
        with SessionLocal() as db:
            sub = db.scalars(
                select(Subscription)
                .where(Subscription.user_id == p.user_id)
                .order_by(Subscription.id.desc())
            ).first()
            return {"plan": p.plan, "subscription_status": sub.status if sub else "inactive"}
