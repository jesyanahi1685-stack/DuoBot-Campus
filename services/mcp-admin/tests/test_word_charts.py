import asyncio
from base64 import b64decode
from contextlib import asynccontextmanager
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from docx import Document
from mcp.types import CallToolResult

from app import chat
from app.charts import ChartSpec
from app.chat_documents import build_attachment
from app.document_charts import render_chart


@pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "pie"])
def test_render_chart_types_as_png(chart_type):
    chart = ChartSpec.model_validate({
        "type": chart_type,
        "title": "Avance por materia ($)",
        "x": {"label": "Materia", "values": [1, 3]},
        "series": [{"name": "Avance", "values": [10, 14]}],
    })
    image = render_chart(chart)
    assert image is not None
    assert image.read(8) == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("tool_error", [False, True])
def test_word_embeds_only_authorized_charts_from_same_batch(monkeypatch, tool_error):
    payload = {"format": "docx", "title": "Reporte", "paragraphs": ["Resultados por materia."]}
    raw_chart = {
        "type": "bar",
        "title": "Avance por materia",
        "x": {"label": "Materia", "values": ["Matemáticas", "Física"]},
        "series": [{"name": "Avance", "values": [10, 14]}],
    }

    class Session:
        async def initialize(self):
            pass

        async def list_tools(self):
            return SimpleNamespace(tools=[])

        async def call_tool(self, name, arguments):
            assert name == "avance"
            return CallToolResult(content=[], structuredContent={"chart": raw_chart}, isError=tool_error)

    @asynccontextmanager
    async def transport(*args, **kwargs):
        yield None, None, None

    @asynccontextmanager
    async def session(*args):
        yield Session()

    async def create(**kwargs):
        messages = kwargs["messages"]
        if len(messages) == 1:
            # El modelo puede pedir el documento antes de la gráfica en el mismo lote.
            return SimpleNamespace(stop_reason="tool_use", content=[
                SimpleNamespace(type="tool_use", id="doc", name="generar_documento", input=payload),
                SimpleNamespace(type="tool_use", id="chart", name="avance", input={}),
            ])
        results = messages[-1]["content"]
        assert [result["tool_use_id"] for result in results] == ["doc", "chart"]
        assert not results[0]["is_error"]
        return SimpleNamespace(stop_reason="end_turn", content=[])

    monkeypatch.setattr(chat, "streamablehttp_client", transport)
    monkeypatch.setattr(chat, "ClientSession", session)
    llm = SimpleNamespace(messages=SimpleNamespace(create=create))
    result = asyncio.run(chat.run_chat([{"role": "user", "content": "Quiero un reporte en Word."}], "", llm=llm))
    assert result.attachment is not None
    content = b64decode(result.attachment.content_base64)
    document = Document(BytesIO(content))
    assert [paragraph.text for paragraph in document.paragraphs][:2] == ["Reporte", "Resultados por materia."]
    with ZipFile(BytesIO(content)) as archive:
        pictures = [entry for entry in archive.namelist() if entry.startswith("word/media/")]
        if tool_error:
            assert pictures == []
            assert result.charts == []
        else:
            assert pictures == ["word/media/image1.png"]
            assert archive.read(pictures[0]).startswith(b"\x89PNG")
            assert document.inline_shapes[0]._inline.docPr.get("descr") == raw_chart["title"]


def test_word_without_charts_retains_document_content():
    result = build_attachment({"format": "docx", "title": "Resumen", "paragraphs": ["Contenido"]})
    document = Document(BytesIO(b64decode(result.content_base64)))
    assert [paragraph.text for paragraph in document.paragraphs] == ["Resumen", "Contenido"]
    assert not document.inline_shapes


def test_word_skips_a_chart_that_cannot_be_rendered():
    chart = ChartSpec.model_validate({
        "type": "bar",
        "title": "Avance",
        "x": {"label": "Materia", "values": ["A", "B"]},
        "series": [{"name": "Avance", "values": [10**400, 14]}],
    })
    valid = chart.model_copy(update={"series": [chart.series[0].model_copy(update={"values": [1, 2]})]})
    result = build_attachment({"format": "docx", "title": "Resumen", "paragraphs": ["Contenido"]}, [chart, valid])
    document = Document(BytesIO(b64decode(result.content_base64)))
    assert document.paragraphs[1].text == "Contenido"
    assert len(document.inline_shapes) == 1
