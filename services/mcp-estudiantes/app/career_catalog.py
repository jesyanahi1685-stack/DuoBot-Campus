"""Resuelve filtros de carrera con el catálogo empaquetado."""

import json
from pathlib import Path
from typing import Annotated, Literal, get_args
from unicodedata import combining, normalize

from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field


CareerId = Literal["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]
CareerName = Annotated[str, Field(strict=True)]


def _normalize_name(name: str) -> str:
    unaccented = "".join(char for char in normalize("NFD", name.casefold()) if not combining(char))
    return " ".join(unaccented.split())


def _load_catalog() -> dict[str, CareerId]:
    path = Path(__file__).with_name("carreras.json")
    entries = json.loads(path.read_text(encoding="utf-8"))
    valid_ids = set(get_args(CareerId))
    seen_ids = set()
    ids_by_name = {}
    for entry in entries:
        career_id = entry["career_id"]
        name = _normalize_name(entry["career"])
        if career_id not in valid_ids or career_id in seen_ids or not name or name in ids_by_name:
            raise ValueError("El catálogo de carreras contiene un código o nombre inválido o duplicado.")
        seen_ids.add(career_id)
        ids_by_name[name] = career_id
    if seen_ids != valid_ids:
        raise ValueError("El catálogo de carreras no coincide con los códigos del esquema MCP.")
    return ids_by_name


_IDS_BY_NAME = _load_catalog()


def resolve_career_id(career_id: CareerId | None, career_name: str | None) -> CareerId | None:
    if career_name is None:
        return career_id

    resolved_id = _IDS_BY_NAME.get(_normalize_name(career_name))
    if resolved_id is None:
        raise ToolError("career_not_found: Indica el nombre oficial completo de la carrera o su código.")
    if career_id is not None and career_id != resolved_id:
        raise ToolError("career_mismatch: El nombre y el código corresponden a carreras distintas.")
    return resolved_id
