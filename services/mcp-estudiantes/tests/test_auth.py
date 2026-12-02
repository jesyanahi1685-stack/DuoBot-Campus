import json
import time
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from jwt import PyJWKClient
from jwt.algorithms import ECAlgorithm
from fastapi.testclient import TestClient
from sqlalchemy import update

from app import auth as auth_module
from app.config import settings
from app.db import SessionLocal
from app.main import app
from app.models import Profile

client = TestClient(app)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_me_sin_token_es_401():
    assert client.get("/me").status_code == 401


def test_me_token_invalido_es_401():
    assert client.get("/me", headers=auth("no-es-un-jwt")).status_code == 401


def test_me_token_expirado_es_401(make_token):
    assert client.get("/me", headers=auth(make_token(expires_in=-10))).status_code == 401


def test_me_crea_perfil_en_primer_login(make_token):
    r = client.get("/me", headers=auth(make_token(sub="nuevo", email="nuevo@campus.test")))
    assert r.status_code == 200
    assert r.json() == {"user_id": "nuevo", "email": "nuevo@campus.test", "role": "user", "plan": "free"}


def test_ruta_admin_requiere_rol(make_token):
    token = make_token(sub="rol-test", email="rol@campus.test")
    assert client.get("/admin/ping", headers=auth(token)).status_code == 403
    with SessionLocal() as db:
        db.execute(update(Profile).where(Profile.user_id == "rol-test").values(role="admin"))
        db.commit()
    assert client.get("/admin/ping", headers=auth(token)).status_code == 200


def test_chat_sin_token_es_401():
    r = client.post("/chat", json={"messages": [{"role": "user", "content": "hola"}]})
    assert r.status_code == 401


def test_chat_valida_entrada(make_token):
    r = client.post("/chat", headers=auth(make_token()), json={"messages": [{"role": "system", "content": "x"}]})
    assert r.status_code == 422



@pytest.mark.parametrize("algorithm", ["HS256", "ES256"])
@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("valid", None),
        ("missing_issuer", "Claim requerido ausente: iss"),
        ("foreign_issuer", "InvalidIssuerError"),
        ("issuer_prefix", "InvalidIssuerError"),
        ("wrong_audience", "InvalidAudienceError"),
        ("audience_list", "InvalidAudienceError"),
        ("expired", "ExpiredSignatureError"),
    ],
)
def test_claims_for_both_signing_algorithms(algorithm, case, reason, monkeypatch, caplog):
    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    claims = {"sub": "issuer-test", "iss": issuer, "aud": "authenticated", "exp": int(time.time()) + 60}
    if case == "missing_issuer":
        del claims["iss"]
    elif case == "foreign_issuer":
        claims["iss"] = "https://foreign.example.test/auth/v1"
    elif case == "issuer_prefix":
        claims["iss"] = settings.supabase_url.rstrip("/")
    elif case == "wrong_audience":
        claims["aud"] = "anon"
    elif case == "audience_list":
        claims["aud"] = ["authenticated", "anon"]
    elif case == "expired":
        claims["exp"] = int(time.time()) - 60

    if algorithm == "ES256":
        key = ec.generate_private_key(ec.SECP256R1())
        jwks_client = PyJWKClient(f"{issuer}/.well-known/jwks.json")
        signing_key = json.loads(ECAlgorithm.to_jwk(key.public_key()))
        signing_key["kid"] = "local-test-key"
        fetch = Mock(return_value={"keys": [signing_key]})
        monkeypatch.setattr(jwks_client, "fetch_data", fetch)
        factory = Mock(return_value=jwks_client)
        monkeypatch.setattr(auth_module, "_jwks_client", None)
        monkeypatch.setattr(auth_module, "PyJWKClient", factory)
    else:
        key = settings.supabase_jwt_secret

    token = jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "local-test-key"})
    headers = auth(token)
    me = client.get("/me", headers=headers)
    conversations = client.get("/conversations", headers=headers)
    if algorithm == "ES256":
        factory.assert_called_once_with(f"{issuer}/.well-known/jwks.json")
        assert fetch.called
    if reason is None:
        assert me.status_code == 200
        assert conversations.status_code == 200
    else:
        chat = client.post("/chat", headers=headers, json={"messages": [{"role": "user", "content": "hola"}]})
        for response in (me, conversations, chat):
            assert response.status_code == 401
            assert response.json() == {"code": "authentication_required", "message": "Se requiere autenticación."}
            assert response.headers["WWW-Authenticate"] == "Bearer"
        assert reason in caplog.text
        assert token not in caplog.text
        assert "foreign.example.test" not in caplog.text


def test_hs256_requires_configured_supabase_url(make_token, monkeypatch, caplog):
    token = make_token()
    monkeypatch.setattr(settings, "supabase_url", "")
    response = client.get("/me", headers=auth(token))
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    assert "SUPABASE_URL" not in response.text
    assert "SUPABASE_URL sin configurar" in caplog.text
