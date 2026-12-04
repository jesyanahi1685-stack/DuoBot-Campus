"""Genera el catálogo MCP de ambos servicios a partir de tools/list."""

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from datetime import timedelta
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Annotated, Literal

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import PaginatedRequestParams, Tool
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, model_validator


ROOT = Path(__file__).resolve().parents[1]
SERVICES = ("mcp-admin", "mcp-estudiantes")
CATALOG = Path("docs/HERRAMIENTAS_MCP.md")
METADATA_VERSION = 1
DISCOVERY_TIMEOUT = timedelta(seconds=30)
_START_SERVICE = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "from app.main import mcp\n"
    "mcp.run(transport='stdio')\n"
)
_SYNTHETIC_ENV = {
    "DATABASE_URL": "sqlite:///:memory:",
    "MONGO_URL": "mongodb://127.0.0.1:27017/duobot_catalog",
    "SUPABASE_URL": "https://supabase.example.test",
    "SUPABASE_JWT_SECRET": "",
    "ANTHROPIC_API_KEY": "",
    "STRIPE_SECRET_KEY": "",
    "STRIPE_WEBHOOK_SECRET": "",
    "STRIPE_PRICE_ID_PREMIUM": "",
    "MCP_INTERNAL_URL": "",
}
Plan = Literal["free", "premium"]
ErrorCode = Annotated[str, Field(pattern=r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")]
Description = Annotated[str, Field(pattern=r"\S")]


class Access(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    authentication: Literal["none", "jwt"]
    profile_required: StrictBool
    role: Literal["user", "admin"] | None
    plans: Annotated[list[Plan], Field(min_length=1)] | None

    @model_validator(mode="after")
    def check_permissions(self):
        if self.profile_required and self.authentication != "jwt":
            raise ValueError("Un perfil requerido necesita autenticación JWT.")
        if not self.profile_required and (self.role is not None or self.plans is not None):
            raise ValueError("Los requisitos de rol o plan necesitan un perfil.")
        if self.plans is not None and len(self.plans) != len(set(self.plans)):
            raise ValueError("Los planes deben ser únicos.")
        return self


class DeclaredError(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    code: ErrorCode
    description: Description


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    access: Access
    errors: list[DeclaredError]

    @model_validator(mode="after")
    def check_error_codes(self):
        if len(self.errors) != len({item.code for item in self.errors}):
            raise ValueError("Los códigos de error deben ser únicos.")
        return self


@dataclass(frozen=True, slots=True)
class Pending:
    service: str
    tool: str
    state: str
    detail: str


class DiscoveryError(Exception):
    """El registro de un servicio no pudo consultarse de forma completa."""


async def _list_tools(session: ClientSession) -> list[Tool]:
    results = []
    cursors = set()
    params = None
    while True:
        page = await session.list_tools(params=params)
        results.extend(page.tools)
        cursor = page.nextCursor
        if cursor is None:
            break
        if cursor in cursors:
            raise DiscoveryError("El servidor repitió un cursor de paginación.")
        cursors.add(cursor)
        params = PaginatedRequestParams(cursor=cursor)
    if not results or len({tool.name for tool in results}) != len(results):
        raise DiscoveryError("El registro está vacío o contiene nombres duplicados.")
    return results


async def discover(root: Path) -> dict[str, list[Tool]]:
    """Inicia los servidores en procesos separados y consulta solo su registro MCP."""
    services = {}
    for service in SERVICES:
        service_path = root.resolve() / "services" / service
        if not (service_path / "app/main.py").is_file():
            raise DiscoveryError(f"No se encontró el registro de {service}.")
        try:
            with TemporaryDirectory(prefix="duobot-mcp-docs-") as cwd:
                settings = StdioServerParameters(
                    command=sys.executable, args=["-I", "-B", "-c", _START_SERVICE, str(service_path)],
                    env=_SYNTHETIC_ENV, cwd=cwd,
                )
                async with asyncio.timeout(DISCOVERY_TIMEOUT.total_seconds()):
                    async with stdio_client(settings, errlog=sys.stderr) as (read, write):
                        async with ClientSession(read, write, read_timeout_seconds=DISCOVERY_TIMEOUT) as session:
                            await session.initialize()
                            services[service] = await _list_tools(session)
        except Exception as exc:
            raise DiscoveryError(f"{service}: falló tools/list ({type(exc).__name__}).") from exc
    return services


def inspect_metadata(registry: dict[str, list[Tool]]) -> tuple[dict[tuple[str, str], Metadata], list[Pending]]:
    valid = {}
    pending = []
    for service, tools in sorted(registry.items()):
        for tool in sorted(tools, key=lambda entry: entry.name):
            key = (service, tool.name)
            if tool.meta is None or "duobot" not in tool.meta:
                pending.append(Pending(*key, "ausente", "Falta _meta.duobot."))
                continue
            data = tool.meta["duobot"]
            if not isinstance(data, dict) or type(data.get("version")) is not int:
                pending.append(Pending(*key, "inválido", "La versión debe ser un entero dentro de un objeto."))
                continue
            if data["version"] != METADATA_VERSION:
                pending.append(Pending(*key, "incompatible", f"Versión {data['version']}; se admite la versión 1."))
                continue
            try:
                valid[key] = Metadata.model_validate(data)
            except ValidationError as exc:
                locations = sorted({
                    ".".join(map(str, error["loc"])) or "_meta.duobot"
                    for error in exc.errors(include_input=False, include_context=False, include_url=False)
                })
                pending.append(Pending(*key, "inválido", f"Campos inválidos: {', '.join(locations)}."))
    return valid, pending


def _cell(value: str) -> str:
    return escape(value, quote=False).replace("|", r"\|").replace("\r\n", "\n").replace("\n", "<br>")


def _type_name(schema: dict | bool) -> str:
    if isinstance(schema, bool):
        return "Cualquier tipo" if schema else "Ningún valor admitido"
    if "$ref" in schema:
        return schema["$ref"]
    for keyword, separator in (("anyOf", " | "), ("oneOf", " | "), ("allOf", " & ")):
        if keyword in schema:
            return separator.join(_type_name(option) for option in schema[keyword])
    kind = schema.get("type")
    if isinstance(kind, list):
        return " | ".join(kind)
    if kind == "array" and isinstance(schema.get("items"), (dict, bool)):
        return f"array<{_type_name(schema['items'])}>"
    return kind or "—"


def _document_tool(tool: Tool, metadata: Metadata) -> list[str]:
    access = metadata.access
    schema = tool.inputSchema
    required = set(schema.get("required", []))
    role = f"`{access.role}`" if access.role is not None else "Sin restricción"
    plans = ", ".join(f"`{plan}`" for plan in sorted(access.plans)) if access.plans else "Sin restricción"
    lines = [f"### `{tool.name}`", ""]
    if tool.description:
        lines.extend([escape(tool.description.strip(), quote=False), ""])
    lines.extend([
        "| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |",
        "|---|---|---|---|",
        f"| `{access.authentication}` | {'Sí' if access.profile_required else 'No'} | {role} | {plans} |",
        "", "#### Parámetros de entrada", "",
    ])
    properties = schema.get("properties", {})
    if properties:
        lines.extend(["| Parámetro | Tipo | Obligatorio | Descripción |", "|---|---|---|---|"])
        for name, parameter in sorted(properties.items()):
            label = _cell(_type_name(parameter))
            description = _cell(parameter.get("description", "—")) if isinstance(parameter, dict) else "—"
            lines.append(f"| `{_cell(name)}` | {label} | {'Sí' if name in required else 'No'} | {description} |")
    else:
        lines.append("Sin parámetros declarados.")
    lines.extend([
        "", "<details>", "<summary>Esquema de entrada y restricciones</summary>", "",
        "```json", json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False),
        "```", "", "</details>", "", "#### Errores declarados", "",
    ])
    if metadata.errors:
        lines.extend(["| Código | Descripción |", "|---|---|"])
        for item in sorted(metadata.errors, key=lambda entry: entry.code):
            lines.append(f"| `{item.code}` | {_cell(item.description)} |")
    else:
        lines.append("Sin códigos de error declarados.")
    return [*lines, ""]


def render(registry: dict[str, list[Tool]], metadata: dict[tuple[str, str], Metadata]) -> bytes:
    lines = [
        "# Herramientas MCP de DuoBot Campus", "",
        "Generado por `scripts/gen_mcp_docs.py` a partir de `tools/list` y `_meta.duobot` v1.", "",
    ]
    for service, tools in sorted(registry.items()):
        lines.extend([f"## {service}", ""])
        for tool in sorted(tools, key=lambda entry: entry.name):
            lines.extend(_document_tool(tool, metadata[service, tool.name]))
    return "\n".join(lines).encode("utf-8")


def _report_pending(registry: dict[str, list[Tool]], pending: list[Pending], *, out) -> None:
    for service, tools in sorted(registry.items()):
        pending_count = sum(item.service == service for item in pending)
        print(f"{service}: total={len(tools)}, válidas={len(tools) - pending_count}, pendientes={pending_count}", file=out)
    for item in pending:
        print(f"{item.service}/{item.tool}\t{item.state}\t{item.detail}", file=out)


def _write_catalog(destination: Path, content: bytes) -> None:
    temporary = NamedTemporaryFile(dir=destination.parent, prefix=".mcp-docs-", delete=False)
    pending = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content)
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list-pending", action="store_true", help="Diagnostica metadatos pendientes sin escribir.")
    modes.add_argument("--check", action="store_true", help="Compara el catálogo existente sin escribir.")
    args = parser.parse_args(argv)
    try:
        registry = asyncio.run(discover(root))
        valid, pending = inspect_metadata(registry)
        if args.list_pending or pending:
            _report_pending(registry, pending, out=sys.stdout if args.list_pending else sys.stderr)
            return 0 if args.list_pending else 1
        content = render(registry, valid)
        destination = root / CATALOG
        if args.check:
            if not destination.is_file() or destination.read_bytes() != content:
                print(f"{CATALOG}: falta o difiere del catálogo generado.", file=sys.stderr)
                return 1
            print(f"{CATALOG}: actualizado.")
        else:
            _write_catalog(destination, content)
            print(f"{CATALOG}: generado.")
    except (DiscoveryError, OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
