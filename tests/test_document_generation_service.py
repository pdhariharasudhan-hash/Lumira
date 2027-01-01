from io import BytesIO
import zipfile

import pytest

from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.knowledge.document_generation_service import (
    DocumentGenerationService,
    GeneratedOfficeDocument,
    OfficeDocumentUnavailable,
)


def make_office_package(extension: str, *, extra_files: dict[str, bytes] | None = None) -> bytes:
    main_parts = {
        "docx": ("word/document.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml", b"<document/>"),
        "xlsx": ("xl/workbook.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml", b"<workbook/>"),
        "pptx": ("ppt/presentation.xml", "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml", b"<presentation/>"),
    }
    main_path, main_type, main_xml = main_parts[extension]
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f'<Override PartName="/{main_path}" ContentType="{main_type}"/>'
        '</Types>'
    ).encode()
    relationships = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="{main_path}"/>'
        '</Relationships>'
    ).encode()
    output = BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr(main_path, main_xml)
        for name, data in (extra_files or {}).items():
            archive.writestr(name, data)
    return output.getvalue()


@pytest.mark.parametrize("extension", ["docx", "xlsx", "pptx"])
def test_office_package_signature_requires_the_matching_openxml_structure(extension):
    content = make_office_package(extension)
    assert ArtifactManagerService._has_binary_signature("generated_files", content, extension)


@pytest.mark.parametrize("extension", ["docx", "xlsx", "pptx"])
def test_office_package_rejects_mismatched_format(extension):
    other = next(item for item in ("docx", "xlsx", "pptx") if item != extension)
    assert not ArtifactManagerService._has_binary_signature(
        "generated_files", make_office_package(other), extension
    )


def test_office_package_rejects_path_traversal_members():
    content = make_office_package("docx", extra_files={"../outside.txt": b"unsafe"})
    assert not ArtifactManagerService._has_binary_signature("generated_files", content, "docx")


def test_office_package_rejects_fake_zip_and_unknown_extension():
    assert not ArtifactManagerService._has_binary_signature("generated_files", b"PK\\x03\\x04not-a-zip", "docx")
    assert not ArtifactManagerService._has_binary_signature(
        "generated_files", make_office_package("docx"), "exe"
    )


def test_validated_office_artifact_is_saved_and_integrity_checked(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / "artifacts", tmp_path / "memory" / "artifact_index.json")
    content = make_office_package("docx")

    record = manager.create_binary_artifact("generated_files", content, "test", "docx")

    assert record["type"] == "generated_files"
    assert record["content_bytes"] == len(content)
    assert manager.get_artifact_path(record["artifact_id"]).read_bytes() == content
    assert manager.verify_artifact_content(record["artifact_id"])["success"] is True


def test_invalid_office_package_is_not_written_to_artifact_store(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / "artifacts", tmp_path / "memory" / "artifact_index.json")

    with pytest.raises(ValueError, match="signature"):
        manager.create_binary_artifact("generated_files", b"PK\\x03\\x04fake", "test", "docx")

    assert manager.get_all_artifacts() == []


def test_generation_rejects_unsupported_format_before_optional_imports():
    with pytest.raises(ValueError, match="format must be one of"):
        DocumentGenerationService().generate({"format": "pdf", "title": "Unsupported"})


def test_generation_sanitizes_download_filename():
    assert DocumentGenerationService._filename("../../unsafe title", "docx") == "unsafe_title.docx"


@pytest.mark.parametrize(
    ("format_name", "payload"),
    [
        ("docx", {"paragraphs": ["A short document."]}),
        ("xlsx", {"sheets": [{"name": "Sheet1", "rows": [["Item", "Value"], ["A", 1], ["B", {"formula": "=SUM(B2:B3)"}]]}]}),
        ("pptx", {"slides": [{"title": "Overview", "bullets": ["First point", "Second point"]}]}),
    ],
)
def test_optional_office_generators_create_reopenable_files(format_name, payload):
    module = {"docx": "docx", "xlsx": "openpyxl", "pptx": "pptx"}[format_name]
    pytest.importorskip(module)
    generated = DocumentGenerationService().generate(
        {"format": format_name, "title": "Lumira export", **payload}
    )
    assert generated.extension == format_name
    assert generated.filename.endswith(f".{format_name}")
    assert generated.content.startswith(b"PK")
    assert len(generated.content) < DocumentGenerationService.MAX_OUTPUT_BYTES

    if format_name == "docx":
        from docx import Document
        reopened = Document(BytesIO(generated.content))
        assert reopened.core_properties.title == "Lumira export"
        assert "A short document." in [item.text for item in reopened.paragraphs]
    elif format_name == "xlsx":
        from openpyxl import load_workbook
        reopened = load_workbook(BytesIO(generated.content), data_only=False)
        assert reopened["Sheet1"]["A2"].value == "A"
        assert reopened["Sheet1"]["B3"].value == "=SUM(B2:B3)"
    else:
        from pptx import Presentation
        reopened = Presentation(BytesIO(generated.content))
        assert len(reopened.slides) == 1
        assert reopened.slides[0].shapes.title.text == "Overview"
        assert "First point" in reopened.slides[0].placeholders[1].text


def test_missing_optional_library_is_reported_without_fake_success(monkeypatch):
    service = DocumentGenerationService()
    import builtins
    original_import = builtins.__import__

    def blocked_import(name, *args, **kwargs):
        if name == "docx":
            raise ImportError("blocked test dependency")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked_import)
    with pytest.raises(OfficeDocumentUnavailable):
        service.generate({"format": "docx", "title": "Unavailable export", "paragraphs": ["body"]})



def test_knowledge_generation_route_persists_document_as_downloadable_artifact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.routes import knowledge

    content = make_office_package("docx")
    generated = GeneratedOfficeDocument(
        filename="lumira_test.docx",
        extension="docx",
        content_type=DocumentGenerationService.CONTENT_TYPES["docx"],
        content=content,
    )
    monkeypatch.setattr(
        knowledge.DocumentGenerationService,
        "generate",
        lambda self, payload: generated,
    )
    request = knowledge.OfficeDocumentGenerationRequest(
        format="docx",
        title="Lumira test",
        paragraphs=["Generated by the test"],
    )

    result = knowledge.generate_office_document(request)

    assert result["success"] is True
    document = result["document"]
    assert document["filename"] == "lumira_test.docx"
    assert document["download_url"] == f"/artifacts/{document['artifact_id']}/content"
    manager = ArtifactManagerService()
    stored_path = manager.get_artifact_path(document["artifact_id"])
    assert stored_path is not None
    assert stored_path.read_bytes() == content
    assert manager.verify_artifact_content(document["artifact_id"])["success"] is True

    from pathlib import Path
    from app.routes.artifacts import get_artifact_content
    response = get_artifact_content(document["artifact_id"])
    assert Path(response.path) == stored_path
    assert stored_path.read_bytes() == content


def test_knowledge_generation_request_rejects_unknown_fields():
    from pydantic import ValidationError
    from app.routes.knowledge import OfficeDocumentGenerationRequest

    with pytest.raises(ValidationError):
        OfficeDocumentGenerationRequest(format="docx", title="Test", command="not allowed")
