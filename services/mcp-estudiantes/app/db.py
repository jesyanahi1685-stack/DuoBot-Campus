"""Acceso a las dos bases de datos del proyecto.

BD 1: Postgres via SQLAlchemy (usuarios, roles, suscripciones, historial).
BD 2: MongoDB via PyMongo (datos analiticos y resultados de modelos).
Las conexiones son perezosas: no fallan al importar si la base no esta arriba.
"""
from pymongo import MongoClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import settings

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=_connect_args)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

_mongo_client: MongoClient | None = None


def get_db():
    """Dependencia de FastAPI: una sesion de Postgres por peticion."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_mongo_db():
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=3000)
    return _mongo_client.get_default_database()
