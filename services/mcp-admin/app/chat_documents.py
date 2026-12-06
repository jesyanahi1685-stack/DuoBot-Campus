"""Genera los archivos solicitados dentro de la respuesta autenticada del chat."""
import base64
import logging
from io import BytesIO
from typing import Literal

from docx import Document
from docx.shared import Inches
from openpyxl import Workbook
from pydantic import BaseModel, ConfigDict, Field

from app.charts import ChartSpec

DOCUMENT_TOOL_NAME = "generar_documento"
WORD_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
log = logging.getLogger(__name__)


class ChatAttachment(BaseModel):
    filename: str
    content_type: Literal[WORD_MIME, EXCEL_MIME]
    content_base64: str


class DocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    format: Literal["docx", "xlsx"]
    title: str = Field(min_length=1, max_length=120)
    paragraphs: list[str] = Field(default_factory=list, max_length=100)
    rows: list[list[str | int | float | bool | None]] = Field(default_factory=list, max_length=500)


DOCUMENT_TOOL = {
    "name": DOCUMENT_TOOL_NAME,
    "description": (
        "Adjunta un archivo solicitado por el usuario. Para docx, usa title y paragraphs "
        "con texto llano. Para xlsx, usa title y rows, con encabezados en la primera fila "
        "y números como valores numéricos. Obtén primero los datos reales con las "
        "herramientas autorizadas. No incluyas datos que no pudiste consultar."
    ),
    "input_schema": DocumentRequest.model_json_schema(),
}


def build_attachment(payload: dict, charts: list[ChartSpec] | None = None) -> ChatAttachment:
    request = DocumentRequest.model_validate(payload)
    title = request.title.strip()
    if not title:
        raise ValueError("Falta el título.")

    target = BytesIO()
    if request.format == "docx":
        if not any(paragraph.strip() for paragraph in request.paragraphs):
            raise ValueError("Falta el contenido del documento.")
        document = Document()
        document.add_heading(title, level=0)
        for paragraph in request.paragraphs:
            document.add_paragraph(paragraph)
        if charts:
            from app.document_charts import render_chart

            for chart in charts[:4]:
                try:
                    image = render_chart(chart)
                except (ArithmeticError, RuntimeError, TypeError, ValueError) as exc:
                    log.warning("Se omitió una gráfica del archivo Word: %s", type(exc).__name__)
                    continue
                if image is not None:
                    picture = document.add_picture(image, width=Inches(6))
                    picture._inline.docPr.set("descr", chart.title)
        document.save(target)
        filename = "documento.docx"
        content_type = WORD_MIME
    else:
        if not request.rows or not any(request.rows) or any(len(row) > 40 for row in request.rows):
            raise ValueError("Se necesitan filas de hasta 40 columnas.")
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Reporte"
        for row_index, row in enumerate(request.rows, start=1):
            for column_index, value in enumerate(row, start=1):
                cell = sheet.cell(row_index, column_index, value)
                if isinstance(value, str):
                    cell.data_type = "s"
        workbook.properties.title = title
        workbook.save(target)
        filename = "reporte.xlsx"
        content_type = EXCEL_MIME

    return ChatAttachment(
        filename=filename,
        content_type=content_type,
        content_base64=base64.b64encode(target.getvalue()).decode("ascii"),
    )
