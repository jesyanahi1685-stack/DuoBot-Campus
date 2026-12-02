"""Autenticacion y roles. El servidor NUNCA confia en lo que diga el chat.

- verify_token: valida el JWT de Supabase (HS256 con secreto, o ES256/RS256 con JWKS).
- get_or_create_profile: crea el perfil local en el primer login (rol 'user', plan 'free').
- current_profile / require_role: dependencias de FastAPI.
El rol y el plan se leen SIEMPRE de nuestra base (no del token). Para volver admin
a alguien: UPDATE profiles SET role = 'admin' WHERE email = '...'.
"""
import logging
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from jwt import PyJWKClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import Profile


log = logging.getLogger(__name__)
AUTHENTICATION_CODE = "authentication_required"
AUTHENTICATION_MESSAGE = "Se requiere autenticación."


class AuthError(Exception):
    """Fallo de autenticación. El motivo se registra exclusivamente en el servidor."""

    def __init__(self, reason: str):
        log.warning("Autenticación rechazada: %s", reason)
        super().__init__(AUTHENTICATION_MESSAGE)


async def authentication_required(_: Request, __: AuthError) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"code": AUTHENTICATION_CODE, "message": AUTHENTICATION_MESSAGE},
        headers={"WWW-Authenticate": "Bearer"},
    )


@dataclass
class CurrentUser:
    user_id: str
    email: str | None


_jwks_client: PyJWKClient | None = None


def _signing_key(token: str, issuer: str):
    global _jwks_client
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError as exc:
        raise AuthError(type(exc).__name__) from None
    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise AuthError("El servidor no tiene configurado el secreto JWT")
        return settings.supabase_jwt_secret, ["HS256"]
    if alg in ("ES256", "RS256"):
        jwks_url = f"{issuer}/.well-known/jwks.json"
        if _jwks_client is None or _jwks_client.uri != jwks_url:
            _jwks_client = PyJWKClient(jwks_url)
        try:
            return _jwks_client.get_signing_key_from_jwt(token).key, [alg]
        except jwt.PyJWTError as exc:
            raise AuthError(type(exc).__name__) from None
    raise AuthError("Algoritmo de token no soportado")


def verify_token(authorization: str | None) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("Falta el token de autorizacion")
    token = authorization.split(" ", 1)[1].strip()
    supabase_url = settings.supabase_url.rstrip("/")
    if not supabase_url:
        raise AuthError("SUPABASE_URL sin configurar")
    issuer = f"{supabase_url}/auth/v1"
    key, algorithms = _signing_key(token, issuer)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=algorithms,
            audience="authenticated",
            issuer=(issuer,),
            options={"strict_aud": True},
        )
    except jwt.MissingRequiredClaimError as exc:
        raise AuthError(f"Claim requerido ausente: {exc.claim}") from None
    except (jwt.PyJWTError, TypeError, ValueError) as exc:
        raise AuthError(type(exc).__name__) from None
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise AuthError("Token sin usuario")
    return CurrentUser(user_id=claims["sub"], email=claims.get("email"))


def get_or_create_profile(db: Session, user: CurrentUser) -> Profile:
    profile = db.get(Profile, user.user_id)
    if profile is None:
        profile = Profile(
            user_id=user.user_id,
            email=user.email or f"{user.user_id}@sin-correo.local",
            role="user",
            plan="free",
        )
        db.add(profile)
        try:
            db.commit()
        except IntegrityError:
            # Otra solicitud del mismo usuario puede haber creado el perfil.
            db.rollback()
            profile = db.get(Profile, user.user_id)
            if profile is None:
                raise
        else:
            db.refresh(profile)
    return profile


def current_profile(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Profile:
    user = verify_token(authorization)
    return get_or_create_profile(db, user)


def require_role(*roles: str):
    def dependency(profile: Profile = Depends(current_profile)) -> Profile:
        if profile.role not in roles:
            raise HTTPException(status_code=403, detail="Permisos insuficientes")
        return profile

    return dependency
