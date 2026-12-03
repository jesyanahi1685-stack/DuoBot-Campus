import os
import socket
import tempfile
import threading
import time

import jwt
import pytest
import uvicorn

# Configuracion de prueba ANTES de importar la app (SQLite en un archivo temporal)
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["SUPABASE_JWT_SECRET"] = "test-secret-test-secret-test-secret-12345"
os.environ["SUPABASE_URL"] = "https://supabase.example.test/"
os.environ["MCP_ALLOWED_HOSTS"] = "127.0.0.1:*,localhost:*,testserver"

from app.db import engine  # noqa: E402
from app.models import Base  # noqa: E402

Base.metadata.create_all(engine)


@pytest.fixture
def make_token():
    def _make(sub="user-1", email="ana@campus.test", expires_in=3600, **extra_claims):
        claims = {"sub": sub, "email": email, "aud": "authenticated", "iss": f"{os.environ['SUPABASE_URL'].rstrip('/')}/auth/v1", "exp": int(time.time()) + expires_in, **extra_claims}
        return jwt.encode(claims, os.environ["SUPABASE_JWT_SECRET"], algorithm="HS256")

    return _make


@pytest.fixture(scope="session")
def live_server():
    from app.main import app

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started, "El servidor MCP de pruebas no inició"
            yield f"http://127.0.0.1:{port}/mcp"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
