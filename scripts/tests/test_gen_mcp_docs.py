"""Pruebas del catálogo automático con registros MCP reales y sintéticos."""

import asyncio
from copy import deepcopy
from textwrap import dedent
from unittest.mock import AsyncMock

import pytest
from mcp.types import ListToolsResult, Tool

from scripts import gen_mcp_docs as generator


EXPECTED_TOOLS = {
    "mcp-admin": {
        "ping", "get_user_profile", "get_subscription_status", "query_admin_indicators",
        "generate_chart", "forecast_demand", "detect_anomalies",
    },
    "mcp-estudiantes": {
        "ping", "get_user_profile", "get_subscription_status", "query_dataset_summary",
        "generate_chart", "run_clustering", "predict_risk",
    },
}
METADATA = {
    "version": 1,
    "access": {"authentication": "jwt", "profile_required": True, "role": "admin", "plans": ["premium"]},
    "errors": [{"code": "premium_required", "description": "Se requiere un plan Premium."}],
}
SCHEMA = {
    "type": "object",
    "properties": {
        "months": {"type": "integer", "minimum": 1, "maximum": 12},
        "career": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None,
                   "description": "Código | nombre oficial"},
    },
    "required": ["months"],
    "additionalProperties": False,
}


def tool(name, metadata=METADATA, *, schema=SCHEMA, description="Descripción del registro."):
    return Tool(
        name=name,
        description=description,
        inputSchema=deepcopy(schema),
        _meta=None if metadata is None else {"duobot": deepcopy(metadata)},
    )


@pytest.fixture
def catalog_root(tmp_path):
    (tmp_path / "docs").mkdir()
    return tmp_path


@pytest.fixture
def registry():
    return {"mcp-estudiantes": [tool("zulu"), tool("alfa")], "mcp-admin": [tool("media")]}


def test_discovers_seven_registered_tools_per_service():
    catalog = asyncio.run(generator.discover(generator.ROOT))
    actual = {service: {tool.name for tool in tools} for service, tools in catalog.items()}
    assert actual == EXPECTED_TOOLS
    valid, pending = generator.inspect_metadata(catalog)
    assert {("mcp-admin", name) for name in ("generate_chart", "forecast_demand", "detect_anomalies")} <= valid.keys()
    assert len(valid) + len(pending) == 14
    admin_chart = next(tool for tool in catalog["mcp-admin"] if tool.name == "generate_chart")
    student_chart = next(tool for tool in catalog["mcp-estudiantes"] if tool.name == "generate_chart")
    assert "indicator" in admin_chart.inputSchema["properties"]
    assert "indicador" in student_chart.inputSchema["properties"]


def test_paginates_before_generating():
    first = tool("first")
    second = tool("second")

    class Session:
        async def list_tools(self, *, params):
            if params is None:
                return ListToolsResult(tools=[first], nextCursor="second")
            assert params.cursor == "second"
            return ListToolsResult(tools=[second])

    assert asyncio.run(generator._list_tools(Session())) == [first, second]


@pytest.mark.parametrize(("shape", "state", "field"), [
    (None, "ausente", "_meta.duobot"),
    ("not-an-object", "inválido", "versión"),
    ({**METADATA, "version": 2}, "incompatible", "Versión 2"),
    ({**METADATA, "version": True}, "inválido", "versión"),
    ({**METADATA, "access": {"authentication": "jwt"}}, "inválido", "access.profile_required"),
    ({**METADATA, "access": {**METADATA["access"], "profile_required": "true"}}, "inválido", "access.profile_required"),
    ({**METADATA, "access": {**METADATA["access"], "authentication": "none"}}, "inválido", "access"),
    ({**METADATA, "access": {**METADATA["access"], "profile_required": False}}, "inválido", "access"),
    ({**METADATA, "access": {**METADATA["access"], "role": ["admin"]}}, "inválido", "access.role"),
    ({**METADATA, "access": {**METADATA["access"], "plans": []}}, "inválido", "access.plans"),
    ({**METADATA, "access": {**METADATA["access"], "plans": ["premium", "premium"]}}, "inválido", "access"),
    ({**METADATA, "errors": [{"code": "Bad code", "description": "Ejemplo"}]}, "inválido", "errors.0.code"),
    ({**METADATA, "errors": [{"code": " premium_required", "description": "Ejemplo"}]}, "inválido", "errors.0.code"),
    ({**METADATA, "errors": [{"code": "blocked", "description": "   "}]}, "inválido", "errors.0.description"),
    ({**METADATA, "errors": METADATA["errors"] * 2}, "inválido", "_meta.duobot"),
])
def test_reports_invalid_absent_and_incompatible_metadata(shape, state, field):
    valid, pending = generator.inspect_metadata({"mcp-admin": [tool("example", shape)]})
    assert valid == {}
    entry, = pending
    assert (entry.service, entry.tool, entry.state) == ("mcp-admin", "example", state)
    assert field in entry.detail


def test_render_uses_schema_descriptions_and_stable_order(registry):
    valid, pending = generator.inspect_metadata(registry)
    assert not pending
    rendered = generator.render(registry, valid)
    inverted = {service: list(reversed(tools)) for service, tools in reversed(list(registry.items()))}
    next_valid, _ = generator.inspect_metadata(inverted)
    assert rendered == generator.render(inverted, next_valid)
    document = rendered.decode("utf-8")
    assert document.index("## mcp-admin") < document.index("## mcp-estudiantes")
    assert document.index("### `alfa`") < document.index("### `zulu`")
    assert "| `months` | integer | Sí | — |" in document
    assert r"| `career` | string \| null | No | Código \| nombre oficial |" in document
    assert '"minimum": 1' in document and '"maximum": 12' in document
    assert '"additionalProperties": false' in document and '"default": null' in document
    assert "| `jwt` | Sí | `admin` | `premium` |" in document
    assert "| `premium_required` | Se requiere un plan Premium. |" in document
    assert "Descripción del registro." in document


def test_diagnosis_categorizes_pending_without_writing(catalog_root, capsys, monkeypatch):
    registry = {
        "mcp-admin": [tool("missing", None), tool("ready")],
        "mcp-estudiantes": [
            tool("invalid", {**METADATA, "errors": ["Error"]}),
            tool("future", {**METADATA, "version": 2}),
        ],
    }
    monkeypatch.setattr(generator, "discover", AsyncMock(return_value=registry))
    assert generator.main(["--list-pending"], root=catalog_root) == 0
    output = capsys.readouterr().out
    assert "mcp-admin: total=2, válidas=1, pendientes=1" in output
    assert "mcp-admin/missing\tausente" in output
    assert "mcp-estudiantes/future\tincompatible" in output
    assert "mcp-estudiantes/invalid\tinválido" in output
    assert list((catalog_root / "docs").iterdir()) == []


@pytest.mark.parametrize("argv", [[], ["--check"], ["--list-pending"]])
def test_pending_preserves_existing_document(argv, catalog_root, registry, monkeypatch, capsys):
    registry["mcp-estudiantes"].append(tool("missing_metadata", None))
    monkeypatch.setattr(generator, "discover", AsyncMock(return_value=registry))
    destination = catalog_root / generator.CATALOG
    destination.write_bytes(b"Contenido existente\r\n")
    before = destination.stat().st_mtime_ns
    assert generator.main(argv, root=catalog_root) == (0 if argv == ["--list-pending"] else 1)
    messages = capsys.readouterr()
    assert "missing_metadata" in messages.out + messages.err
    assert destination.read_bytes() == b"Contenido existente\r\n" and destination.stat().st_mtime_ns == before


def test_check_detects_missing_current_and_stale_catalog(catalog_root, registry, monkeypatch, capsys):
    monkeypatch.setattr(generator, "discover", AsyncMock(return_value=registry))
    destination = catalog_root / generator.CATALOG
    assert generator.main(["--check"], root=catalog_root) == 1
    assert not destination.exists()
    assert generator.main([], root=catalog_root) == 0
    assert generator.main(["--check"], root=catalog_root) == 0
    assert "actualizado" in capsys.readouterr().out
    destination.write_bytes(destination.read_bytes() + b"manual edit")
    assert generator.main(["--check"], root=catalog_root) == 1
    assert destination.read_bytes().endswith(b"manual edit")


def test_discovery_failure_preserves_existing_catalog(catalog_root, monkeypatch, capsys):
    destination = catalog_root / generator.CATALOG
    destination.write_text("Previo", encoding="utf-8")
    monkeypatch.setattr(generator, "discover", AsyncMock(side_effect=generator.DiscoveryError("Registro no disponible.")))
    assert generator.main([], root=catalog_root) == 1
    assert "Registro no disponible" in capsys.readouterr().err
    assert destination.read_text(encoding="utf-8") == "Previo"


def test_generates_complete_reproducible_markdown_over_stdio(catalog_root, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "ambient-test-value")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ambient-test-value")
    monkeypatch.setenv("DUOBOT_CATALOG_TEST", "ambient-test-value")
    for service in generator.SERVICES:
        app = catalog_root / "services" / service / "app"
        app.mkdir(parents=True)
        (app.parent / ".env").write_text("DUOBOT_CATALOG_TEST=ambient-test-value\n", encoding="utf-8")
        (app / "main.py").write_text(dedent(f"""\
            from os import environ
            from pathlib import Path
            from typing import Annotated

            from mcp.server.fastmcp import FastMCP
            from pydantic import Field

            assert environ["DATABASE_URL"] == "sqlite:///:memory:"
            assert not environ["ANTHROPIC_API_KEY"]
            assert "DUOBOT_CATALOG_TEST" not in environ and not Path(".env").exists()
            mcp = FastMCP({service!r})

            @mcp.tool(meta={{"duobot": {METADATA!r}}})
            def example(months: Annotated[int, Field(ge=1, le=12)], career: str | None = None) -> str:
                \"\"\"Descripción declarada por {service}.\"\"\"
                raise AssertionError("La generación solo debe consultar list_tools.")
            """), encoding="utf-8")

    destination = catalog_root / generator.CATALOG
    assert generator.main([], root=catalog_root) == 0
    first = destination.read_bytes()
    assert generator.main([], root=catalog_root) == 0
    assert destination.read_bytes() == first
    document = first.decode("utf-8")
    assert document.count("### `example`") == 2
    assert "Descripción declarada por mcp-admin." in document
    assert "Descripción declarada por mcp-estudiantes." in document
    assert document.count('"maximum": 12') == 2
    assert document.count("| `months` | integer | Sí |") == 2
    assert document.count("| `career` | string") == 2
