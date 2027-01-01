from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import math
import re
from typing import Any


@dataclass(frozen=True)
class GeneratedOfficeDocument:
    filename: str
    extension: str
    content_type: str
    content: bytes


class OfficeDocumentUnavailable(RuntimeError):
    """Raised when the optional generator dependency is not installed."""


class DocumentGenerationService:
    """Create bounded DOCX, XLSX and PPTX documents in memory.

    Optional office libraries are imported only by the selected format method.
    The service never writes directly to disk; callers persist bytes through the
    existing Artifact Manager.
    """

    MAX_TITLE_CHARS = 200
    MAX_TEXT_CHARS = 100_000
    MAX_PARAGRAPHS = 500
    MAX_TABLES = 20
    MAX_ROWS_PER_TABLE = 500
    MAX_COLUMNS_PER_TABLE = 50
    MAX_SHEETS = 10
    MAX_ROWS_PER_SHEET = 2_000
    MAX_COLUMNS_PER_SHEET = 50
    MAX_SPREADSHEET_CELLS = 50_000
    MAX_SLIDES = 100
    MAX_BULLETS_PER_SLIDE = 30
    MAX_OUTPUT_BYTES = 25_000_000

    CONTENT_TYPES = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    }

    _SAFE_FORMULAS = (
        re.compile(
            r"^=(?:SUM|AVERAGE|MIN|MAX|COUNT|COUNTA)\(\$?[A-Z]{1,3}\$?[1-9][0-9]*(?::\$?[A-Z]{1,3}\$?[1-9][0-9]*)?\)$",
            re.IGNORECASE,
        ),
        re.compile(
            r"^=\$?[A-Z]{1,3}\$?[1-9][0-9]*(?:\s*[+\-*/]\s*(?:\$?[A-Z]{1,3}\$?[1-9][0-9]*|[0-9]+(?:\.[0-9]+)?))$",
            re.IGNORECASE,
        ),
    )

    @classmethod
    def _text(cls, value: Any, field: str, *, max_length: int | None = None) -> str:
        limit = max_length or cls.MAX_TEXT_CHARS
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string")
        if len(value) > limit:
            raise ValueError(f"{field} exceeds the {limit}-character limit")
        return value.strip()

    @staticmethod
    def _filename(title: str, extension: str) -> str:
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_-")[:80]
        return f"{stem or 'lumira_document'}.{extension}"

    @classmethod
    def _check_output(cls, content: bytes) -> bytes:
        if not content or len(content) > cls.MAX_OUTPUT_BYTES:
            raise ValueError("Generated office document exceeds the 25 MB output limit")
        return content

    def generate(self, payload: dict[str, Any]) -> GeneratedOfficeDocument:
        if not isinstance(payload, dict):
            raise ValueError("Document request must be an object")
        extension = payload.get("format")
        if extension not in self.CONTENT_TYPES:
            raise ValueError("format must be one of: docx, xlsx, pptx")
        title = self._text(payload.get("title"), "title", max_length=self.MAX_TITLE_CHARS)

        if extension == "docx":
            content = self._create_docx(title, payload)
        elif extension == "xlsx":
            content = self._create_xlsx(title, payload)
        else:
            content = self._create_pptx(title, payload)

        content = self._check_output(content)
        return GeneratedOfficeDocument(
            filename=self._filename(title, extension),
            extension=extension,
            content_type=self.CONTENT_TYPES[extension],
            content=content,
        )

    def _create_docx(self, title: str, payload: dict[str, Any]) -> bytes:
        try:
            from docx import Document
        except ImportError as exc:
            raise OfficeDocumentUnavailable("Word generation requires the optional office dependencies") from exc

        paragraphs = payload.get("paragraphs", [])
        tables = payload.get("tables", [])
        if not isinstance(paragraphs, list) or len(paragraphs) > self.MAX_PARAGRAPHS:
            raise ValueError("paragraphs must be a list with at most 500 entries")
        if not isinstance(tables, list) or len(tables) > self.MAX_TABLES:
            raise ValueError("tables must be a list with at most 20 entries")

        document = Document()
        document.core_properties.title = title
        document.add_heading(title, level=0)
        total_chars = len(title)
        for item in paragraphs:
            text = self._text(item, "paragraph")
            total_chars += len(text)
            if total_chars > self.MAX_TEXT_CHARS:
                raise ValueError("Word document text exceeds the 100,000-character limit")
            document.add_paragraph(text)
        for table_data in tables:
            if (
                not isinstance(table_data, list)
                or not table_data
                or len(table_data) > self.MAX_ROWS_PER_TABLE
                or not isinstance(table_data[0], list)
                or not table_data[0]
                or len(table_data[0]) > self.MAX_COLUMNS_PER_TABLE
            ):
                raise ValueError("each Word table must contain 1-500 rows and 1-50 columns")
            columns = len(table_data[0])
            table = document.add_table(rows=0, cols=columns)
            table.style = "Table Grid"
            for row_index, row in enumerate(table_data):
                if not isinstance(row, list) or len(row) != columns:
                    raise ValueError("Word table rows must have a consistent column count")
                cells = table.add_row().cells
                for column_index, value in enumerate(row):
                    if not isinstance(value, str) or len(value) > 10_000:
                        raise ValueError("table cells must be text no longer than 10,000 characters")
                    total_chars += len(value)
                    if total_chars > self.MAX_TEXT_CHARS:
                        raise ValueError("Word document text exceeds the 100,000-character limit")
                    cells[column_index].text = value
                    if row_index == 0:
                        for run in cells[column_index].paragraphs[0].runs:
                            run.bold = True

        output = BytesIO()
        document.save(output)
        return output.getvalue()

    def _create_xlsx(self, title: str, payload: dict[str, Any]) -> bytes:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font
        except ImportError as exc:
            raise OfficeDocumentUnavailable("Excel generation requires the optional office dependencies") from exc

        sheets = payload.get("sheets", [])
        if not isinstance(sheets, list) or not 1 <= len(sheets) <= self.MAX_SHEETS:
            raise ValueError("sheets must contain between 1 and 10 worksheets")

        workbook = Workbook()
        active_sheet = workbook.active
        if active_sheet is not None:
            workbook.remove(active_sheet)
        total_cells = 0
        total_text_chars = 0
        used_names: set[str] = set()
        for sheet_data in sheets:
            if not isinstance(sheet_data, dict):
                raise ValueError("each spreadsheet sheet must be an object")
            name = self._text(sheet_data.get("name"), "sheet name", max_length=31)
            if any(char in name for char in r"\\/*?:[]") or name.casefold() in used_names:
                raise ValueError("worksheet names must be unique and cannot contain \\ / * ? : [ ]")
            used_names.add(name.casefold())
            rows = sheet_data.get("rows")
            if (
                not isinstance(rows, list)
                or not rows
                or len(rows) > self.MAX_ROWS_PER_SHEET
                or not all(isinstance(row, list) for row in rows)
            ):
                raise ValueError("each worksheet must contain 1-2,000 rows")
            width = max((len(row) for row in rows), default=0)
            if width < 1 or width > self.MAX_COLUMNS_PER_SHEET:
                raise ValueError("worksheets must contain 1-50 columns")
            if any(len(row) > self.MAX_COLUMNS_PER_SHEET for row in rows):
                raise ValueError("worksheet row exceeds the 50-column limit")
            total_cells += sum(len(row) for row in rows)
            if total_cells > self.MAX_SPREADSHEET_CELLS:
                raise ValueError("spreadsheet exceeds the 50,000-cell limit")

            worksheet = workbook.create_sheet(title=name)
            worksheet.freeze_panes = "A2"
            worksheet.sheet_view.showGridLines = True
            for row_index, row in enumerate(rows, start=1):
                for column_index, raw_value in enumerate(row, start=1):
                    cell = worksheet.cell(row=row_index, column=column_index)
                    if raw_value is None:
                        continue
                    if isinstance(raw_value, dict):
                        if set(raw_value) != {"formula"}:
                            raise ValueError("formula cells must contain only a formula field")
                        formula = raw_value["formula"]
                        if not isinstance(formula, str) or len(formula) > 200 or not any(
                            pattern.fullmatch(formula) for pattern in self._SAFE_FORMULAS
                        ):
                            raise ValueError("formula is outside the supported safe formula subset")
                        cell.value = formula
                        cell.data_type = "f"
                    elif isinstance(raw_value, bool):
                        cell.value = raw_value
                    elif isinstance(raw_value, int):
                        cell.value = raw_value
                    elif isinstance(raw_value, float):
                        if not math.isfinite(raw_value):
                            raise ValueError("spreadsheet numbers must be finite")
                        cell.value = raw_value
                    elif isinstance(raw_value, str):
                        if len(raw_value) > 10_000:
                            raise ValueError("spreadsheet cell exceeds the 10,000-character limit")
                        total_text_chars += len(raw_value)
                        if total_text_chars > self.MAX_TEXT_CHARS:
                            raise ValueError("spreadsheet text exceeds the 100,000-character limit")
                        cell.value = raw_value
                        # User-provided text is always literal, even when it begins with '='.
                        cell.data_type = "s"
                    else:
                        raise ValueError("spreadsheet cells must be text, numbers, booleans, formulas or null")
                    if row_index == 1:
                        cell.font = Font(bold=True)

        workbook.properties.title = title
        output = BytesIO()
        workbook.save(output)
        return output.getvalue()

    def _create_pptx(self, title: str, payload: dict[str, Any]) -> bytes:
        try:
            from pptx import Presentation
        except ImportError as exc:
            raise OfficeDocumentUnavailable("PowerPoint generation requires the optional office dependencies") from exc

        slides = payload.get("slides", [])
        if not isinstance(slides, list) or not 1 <= len(slides) <= self.MAX_SLIDES:
            raise ValueError("slides must contain between 1 and 100 slides")
        presentation = Presentation()
        presentation.core_properties.title = title
        total_chars = len(title)
        for slide_index, slide_data in enumerate(slides):
            if not isinstance(slide_data, dict):
                raise ValueError("each slide must be an object")
            slide_title = self._text(slide_data.get("title"), "slide title", max_length=200)
            bullets = slide_data.get("bullets", [])
            if not isinstance(bullets, list) or len(bullets) > self.MAX_BULLETS_PER_SLIDE:
                raise ValueError("each slide may contain at most 30 bullet points")
            total_chars += len(slide_title)
            slide = presentation.slides.add_slide(presentation.slide_layouts[1])
            slide.shapes.title.text = slide_title
            body = slide.placeholders[1].text_frame
            body.clear()
            for bullet_index, raw_bullet in enumerate(bullets):
                bullet = self._text(raw_bullet, "slide bullet", max_length=4_000)
                total_chars += len(bullet)
                if total_chars > self.MAX_TEXT_CHARS:
                    raise ValueError("PowerPoint text exceeds the 100,000-character limit")
                paragraph = body.paragraphs[0] if bullet_index == 0 else body.add_paragraph()
                paragraph.text = bullet
                paragraph.level = 0
        output = BytesIO()
        presentation.save(output)
        return output.getvalue()
