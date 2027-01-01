from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any
import os
import re
import uuid
import hashlib
import zipfile
import zlib
from io import BytesIO
from pathlib import PurePosixPath
from threading import RLock
import xml.etree.ElementTree as ET

from app.services.memory.memory_service import (
    MemoryService
)
from app.services.persistence.atomic_json_store import (
    AtomicJsonStore,
    PersistenceIntegrityError,
)

SUPPORTED_ARTIFACT_TYPES = {
    "audio",
    "transcripts",
    "summaries",
    "images",
    "diagrams",
    "blueprints",
    "schematics",
    "exports",
    "reports",
    "video",
    "pdf",
    "generated_files",
}


class ArtifactManagerService:

    _lifecycle_lock = RLock()
    MAX_CONTENT_LENGTH = 1_000_000
    MAX_BINARY_CONTENT_BYTES = 25_000_000
    MAX_ARTIFACTS = 10_000
    BINARY_FORMATS = {
        "audio": {"wav", "mp3", "m4a", "ogg", "webm"},
        "images": {"png", "jpg", "jpeg", "webp"},
        "video": {"mp4", "webm"},
        "pdf": {"pdf"},
        "generated_files": {"zip", "docx", "xlsx", "pptx"},
    }
    MAX_OFFICE_PACKAGE_FILES = 500
    MAX_OFFICE_UNCOMPRESSED_BYTES = 100_000_000
    OFFICE_PACKAGE_PARTS = {
        "docx": ("word/document.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"),
        "xlsx": ("xl/workbook.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"),
        "pptx": ("ppt/presentation.xml", "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"),
    }

    @classmethod
    def _is_valid_office_package(cls, content: bytes, extension: str) -> bool:
        expected = cls.OFFICE_PACKAGE_PARTS.get(extension)
        if expected is None:
            return False
        main_part, main_type = expected
        try:
            with zipfile.ZipFile(BytesIO(content), "r") as archive:
                infos = archive.infolist()
                if not infos or len(infos) > cls.MAX_OFFICE_PACKAGE_FILES:
                    return False
                total_uncompressed = 0
                names = set()
                for info in infos:
                    name = info.filename
                    if (
                        not isinstance(name, str)
                        or not name
                        or chr(0) in name
                        or chr(92) in name
                        or name.startswith("/")
                    ):
                        return False
                    path = PurePosixPath(name)
                    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
                        return False
                    if name in names or info.flag_bits & 0x1:
                        return False
                    names.add(name)
                    total_uncompressed += info.file_size
                    if info.file_size > cls.MAX_BINARY_CONTENT_BYTES or total_uncompressed > cls.MAX_OFFICE_UNCOMPRESSED_BYTES:
                        return False
                required = {"[Content_Types].xml", "_rels/.rels", main_part}
                if not required.issubset(names):
                    return False
                if archive.getinfo("[Content_Types].xml").file_size > 64_000:
                    return False
                content_types = archive.read("[Content_Types].xml")
                if b"<!DOCTYPE" in content_types.upper() or b"<!ENTITY" in content_types.upper():
                    return False
                root = ET.fromstring(content_types)
                if not root.tag.endswith("Types"):
                    return False
                office_override = any(
                    node.tag.endswith("Override")
                    and node.attrib.get("PartName") == f"/{main_part}"
                    and node.attrib.get("ContentType") == main_type
                    for node in root
                )
                if not office_override:
                    return False
                if archive.getinfo("_rels/.rels").file_size > 64_000:
                    return False
                rels = archive.read("_rels/.rels")
                if b"<!DOCTYPE" in rels.upper() or b"<!ENTITY" in rels.upper():
                    return False
                rel_root = ET.fromstring(rels)
                if not rel_root.tag.endswith("Relationships"):
                    return False
                office_relationship = False
                for node in rel_root:
                    if node.tag.endswith("Relationship") and node.attrib.get("Type", "").endswith("/officeDocument"):
                        target = node.attrib.get("Target", "")
                        if chr(92) not in target and target == main_part and node.attrib.get("TargetMode") != "External":
                            office_relationship = True
                            break
                if not office_relationship:
                    return False
                if not 0 < archive.getinfo(main_part).file_size <= 10_000_000:
                    return False
                main_xml = archive.read(main_part)
                if b"<!DOCTYPE" in main_xml.upper() or b"<!ENTITY" in main_xml.upper():
                    return False
                main_root = ET.fromstring(main_xml)
                expected_root = {"docx": "document", "xlsx": "workbook", "pptx": "presentation"}[extension]
                if not main_root.tag.endswith(expected_root):
                    return False
                return True
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError, RuntimeError, NotImplementedError, EOFError, zlib.error):
            return False

    @classmethod
    def _has_binary_signature(cls, artifact_type: str, content: bytes, extension: str) -> bool:
        if artifact_type == "images":
            return {
                "png": content.startswith(b"\x89PNG\r\n\x1a\n"),
                "jpg": content.startswith(b"\xff\xd8\xff"),
                "jpeg": content.startswith(b"\xff\xd8\xff"),
                "webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP",
            }.get(extension, False)
        if artifact_type == "audio":
            return {
                "wav": len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WAVE",
                "mp3": content.startswith(b"ID3") or (len(content) >= 2 and content[0] == 0xFF and content[1] & 0xE0 == 0xE0),
                "m4a": len(content) >= 12 and content[4:8] == b"ftyp" and content[8:12] in {b"M4A ", b"isom", b"mp42"},
                "ogg": content.startswith(b"OggS"),
                "webm": content.startswith(b"\x1aE\xdf\xa3"),
            }.get(extension, False)
        if artifact_type == "video":
            return (extension == "mp4" and len(content) >= 12 and content[4:8] == b"ftyp") or (extension == "webm" and content.startswith(b"\x1aE\xdf\xa3"))
        if artifact_type == "pdf":
            return content.startswith(b"%PDF-")
        if artifact_type == "generated_files":
            if not content.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
                return False
            if extension in {"docx", "xlsx", "pptx"}:
                return cls._is_valid_office_package(content, extension)
            return extension == "zip"
        return False

    def __init__(self, base_path: str | Path = "artifacts", index_path: str | Path = "memory/artifact_index.json"):

        self.base_path = Path(base_path)

        self.index_path = Path(index_path)
        self.store = AtomicJsonStore(self.index_path)

        self.memory = (
            MemoryService()
        )

        self._ensure_storage()

    def _ensure_storage(self):

        artifact_types = sorted(SUPPORTED_ARTIFACT_TYPES)

        self.base_path.mkdir(
            parents=True,
            exist_ok=True
        )

        for artifact_type in artifact_types:

            (
                self.base_path
                / artifact_type
            ).mkdir(
                parents=True,
                exist_ok=True
            )

        self.index_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if not self.index_path.exists():
            # Initialize under the same in-process lock as registration.
            self.store.update(self._validate_index, {"artifacts": []})

    def _load_index(self):
        return self._validate_index(self.store.read({"artifacts": []}))

    def _validate_index(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("artifacts"), list):
            raise PersistenceIntegrityError("Artifact index must contain an artifacts list")
        if len(data["artifacts"]) > ArtifactManagerService.MAX_ARTIFACTS:
            raise PersistenceIntegrityError("Artifact index exceeds the configured retention limit")
        required = {"artifact_id", "type", "source", "file", "timestamp"}
        seen_ids = set()
        for record in data["artifacts"]:
            if not isinstance(record, dict) or not required.issubset(record):
                raise PersistenceIntegrityError("Artifact index contains an incomplete record")
            try:
                record_size = len(__import__("json").dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8"))
            except (TypeError, ValueError, RecursionError) as exc:
                raise PersistenceIntegrityError("Artifact index record is not valid JSON") from exc
            if record_size > 20_000:
                raise PersistenceIntegrityError("Artifact index record exceeds the metadata size limit")
            if not isinstance(record["type"], str) or record["type"] not in SUPPORTED_ARTIFACT_TYPES:
                raise PersistenceIntegrityError("Artifact index contains an unsupported artifact type")
            if not all(isinstance(record[field], str) and record[field] for field in required):
                raise PersistenceIntegrityError("Artifact index contains invalid record fields")
            if (
                len(record["artifact_id"]) > 128
                or len(record["source"]) > 500
                or len(record["file"]) > 4096
                or len(record["timestamp"]) > 40
            ):
                raise PersistenceIntegrityError("Artifact index record fields exceed their limits")
            if record["artifact_id"] in seen_ids:
                raise PersistenceIntegrityError("Artifact index contains duplicate identifiers")
            seen_ids.add(record["artifact_id"])
            owner_id = record.get("owner_id", "local")
            if not isinstance(owner_id, str) or not owner_id or len(owner_id) > 128:
                raise PersistenceIntegrityError("Artifact owner identifier is invalid")
            if "memory_sync_pending" in record and type(record["memory_sync_pending"]) is not bool:
                raise PersistenceIntegrityError("Artifact memory sync state must be a boolean")
            if "archived" in record and not isinstance(record["archived"], bool):
                raise PersistenceIntegrityError("Artifact archive state must be a boolean")
            if "content_sha256" in record and (
                not isinstance(record["content_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", record["content_sha256"])
            ):
                raise PersistenceIntegrityError("Artifact content checksum is invalid")
            if "content_bytes" in record and (
                isinstance(record["content_bytes"], bool)
                or not isinstance(record["content_bytes"], int)
                or record["content_bytes"] < 0
                or record["content_bytes"] > self.MAX_BINARY_CONTENT_BYTES
            ):
                raise PersistenceIntegrityError("Artifact content size is invalid")
            for timestamp_field in ("archived_at", "restored_at"):
                if timestamp_field in record and (
                    not isinstance(record[timestamp_field], str)
                    or len(record[timestamp_field]) > 40
                ):
                    raise PersistenceIntegrityError("Artifact lifecycle timestamps are invalid")
        return data

    def _save_index(
        self,
        data
    ):

        self.store.write(self._validate_index(data))

    def create_artifact(
        self,
        artifact_type: str,
        content: str,
        source: str,
        extension: str = "txt"
    ) -> Dict[str, Any]:

        if artifact_type not in SUPPORTED_ARTIFACT_TYPES:
            raise ValueError(
                f"Unsupported artifact type: {artifact_type}"
            )
        if not re.fullmatch(r"[A-Za-z0-9]{1,12}", extension):
            raise ValueError("Artifact extension must be alphanumeric and 1-12 characters")
        extension = extension.lower()
        if artifact_type in {"audio", "video", "pdf", "generated_files"}:
            raise ValueError(f"{artifact_type} artifacts must be created from validated binary content")
        if artifact_type == "images" and extension != "json":
            raise ValueError("Image specifications may be text JSON; rendered images require validated binary content")
        if not isinstance(content, str) or len(content) > self.MAX_CONTENT_LENGTH:
            raise ValueError(f"Artifact content must be at most {self.MAX_CONTENT_LENGTH} characters")
        if not isinstance(source, str) or len(source) > 500:
            raise ValueError("Artifact source must be at most 500 characters")

        artifact_id = str(
            uuid.uuid4()
        )

        timestamp = datetime.now(timezone.utc).isoformat()

        filename = (
            f"{artifact_id}.{extension}"
        )

        artifact_path = (
            self.base_path
            / artifact_type
            / filename
        )

        temporary_path = artifact_path.with_name(f".{artifact_path.name}.tmp")
        # Write the exact bytes used for checksum calculation on all platforms.
        temporary_path.write_bytes(content.encode("utf-8"))
        os.replace(temporary_path, artifact_path)

        record = {

            "artifact_id":
            artifact_id,

            "owner_id":
            "local",

            "type":
            artifact_type,

            "source":
            source,

            "file":
            str(
                artifact_path
            ),

            "timestamp":
            timestamp,
            "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "content_bytes": len(content.encode("utf-8")),
        }

        try:
            return self.register_artifact(record)
        except Exception:
            artifact_path.unlink(missing_ok=True)
            raise

    def register_artifact(self, record: dict) -> dict:
        with self._lifecycle_lock:
            return self._register_artifact(record)

    def _register_artifact(self, record: dict) -> dict:
        record = dict(record)
        record.setdefault("owner_id", "local")
        record["source"] = self.memory._safe_text(record.get("source", ""))
        self._validate_index({"artifacts": [record]})
        path = Path(record["file"]).resolve()
        base = self.base_path.resolve()
        if path == base or base not in path.parents:
            raise ValueError("Artifact path is outside the artifact store")
        if not path.is_file():
            raise ValueError("Artifact content must exist inside the artifact store")

        def append_record(index):
            self._validate_index(index)
            if any(item["artifact_id"] == record["artifact_id"] for item in index["artifacts"]):
                raise PersistenceIntegrityError("Artifact identifier already exists")
            if len(index["artifacts"]) >= self.MAX_ARTIFACTS:
                raise PersistenceIntegrityError("Artifact index has reached its retention limit")
            index["artifacts"].append(record)

        # The index is authoritative. Keep a durable recovery marker until
        # the secondary memory write succeeds.
        record["memory_sync_pending"] = True
        self.store.update(append_record, {"artifacts": []})
        return self._sync_memory_record(record)

    def _sync_memory_record(self, record: dict) -> dict:
        clean = dict(record)
        clean.pop("memory_sync_pending", None)
        try:
            self.memory.add_artifact(clean)

            def clear_marker(index):
                self._validate_index(index)
                for item in index["artifacts"]:
                    if item["artifact_id"] == record["artifact_id"]:
                        item.pop("memory_sync_pending", None)
                        return

            self.store.update(clear_marker, {"artifacts": []})
            return clean
        except Exception:
            return {**record, "memory_sync_pending": True}

    def reconcile_pending_memory(self, limit: int = 100) -> dict:
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with self._lifecycle_lock:
            pending = [record for record in self.get_all_artifacts() if record.get("memory_sync_pending") is True]
            attempted = pending[:limit]
            synced = sum(self._sync_memory_record(record).get("memory_sync_pending") is not True for record in attempted)
            return {"attempted": len(attempted), "synced": synced, "remaining": len(pending) - synced}

    def create_binary_artifact(
        self,
        artifact_type: str,
        content: bytes,
        source: str,
        extension: str,
    ) -> dict:
        if artifact_type not in SUPPORTED_ARTIFACT_TYPES:
            raise ValueError(f"Unsupported artifact type: {artifact_type}")
        if not isinstance(content, bytes) or not content or len(content) > self.MAX_BINARY_CONTENT_BYTES:
            raise ValueError(f"Binary artifact content must contain 1 to {self.MAX_BINARY_CONTENT_BYTES} bytes")
        if not re.fullmatch(r"[A-Za-z0-9]{1,12}", extension):
            raise ValueError("Artifact extension must be alphanumeric and 1-12 characters")
        if not isinstance(source, str) or len(source) > 500:
            raise ValueError("Artifact source must be at most 500 characters")
        extension = extension.lower()
        allowed_extensions = self.BINARY_FORMATS.get(artifact_type)
        if allowed_extensions is None or extension not in allowed_extensions:
            raise ValueError("Binary artifact type and extension are not supported")
        if not self._has_binary_signature(artifact_type, content, extension):
            raise ValueError("Binary artifact content does not match its declared format signature")

        artifact_id = str(uuid.uuid4())
        artifact_path = self.base_path / artifact_type / f"{artifact_id}.{extension}"
        temporary_path = artifact_path.with_name(f".{artifact_path.name}.tmp")
        temporary_path.write_bytes(content)
        os.replace(temporary_path, artifact_path)
        record = {
            "artifact_id": artifact_id,
            "owner_id": "local",
            "type": artifact_type,
            "source": source,
            "file": str(artifact_path),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content_sha256": hashlib.sha256(content).hexdigest(),
            "content_bytes": len(content),
        }
        try:
            return self.register_artifact(record)
        except Exception:
            artifact_path.unlink(missing_ok=True)
            raise

    def get_artifact(
        self,
        artifact_id: str
    ):

        index = self._load_index()

        for artifact in index[
            "artifacts"
        ]:

            if artifact[
                "artifact_id"
            ] == artifact_id:

                return artifact

        return None

    def get_all_artifacts(
        self
    ):

        index = self._load_index()

        return index[
            "artifacts"
        ]

    def get_artifact_path(self, artifact_id: str) -> Path | None:
        artifact = self.get_artifact(artifact_id)
        if artifact is None:
            return None

        return self._path_for_record(artifact)

    def _path_for_record(self, artifact: dict) -> Path:
        path = Path(artifact["file"]).resolve()
        base = self.base_path.resolve()
        if path == base or base not in path.parents:
            raise ValueError("Artifact path is outside the artifact store")
        return path

    def verify_artifact_content(self, artifact_id: str) -> dict:
        artifact = self.get_artifact(artifact_id)
        if artifact is None:
            return {"success": False, "code": "artifact_not_found"}
        path = self.get_artifact_path(artifact_id)
        if path is None or not path.is_file():
            return {"success": False, "code": "artifact_content_missing"}
        expected = artifact.get("content_sha256")
        if not isinstance(expected, str):
            return {"success": False, "code": "artifact_checksum_unavailable"}
        expected_size = artifact.get("content_bytes")
        file_size = path.stat().st_size
        if file_size > self.MAX_BINARY_CONTENT_BYTES:
            return {"success": False, "code": "artifact_content_oversized"}
        if expected_size is not None and file_size != expected_size:
            return {
                "success": False,
                "code": "artifact_content_corrupt",
                "artifact_id": artifact_id,
            }

        digest = hashlib.sha256()
        bytes_read = 0
        with path.open("rb") as content_file:
            while True:
                chunk = content_file.read(1024 * 1024)
                if not chunk:
                    break
                bytes_read += len(chunk)
                if bytes_read > self.MAX_BINARY_CONTENT_BYTES:
                    return {"success": False, "code": "artifact_content_oversized"}
                digest.update(chunk)
        if bytes_read != file_size or digest.hexdigest() != expected:
            return {
                "success": False,
                "code": "artifact_content_corrupt",
                "artifact_id": artifact_id,
            }
        return {
            "success": True,
            "artifact_id": artifact_id,
            "content_bytes": path.stat().st_size,
        }

    def archive_artifact(self, artifact_id: str) -> bool:
        with self._lifecycle_lock:
            return self._archive_artifact(artifact_id)

    def _archive_artifact(self, artifact_id: str) -> bool:
        """Mark an indexed artifact archived without deleting its file or index record."""
        now = datetime.now(timezone.utc).isoformat()
        archived = {"value": False, "at": None}

        def mark(index):
            self._validate_index(index)
            artifact = next((item for item in index["artifacts"] if item.get("artifact_id") == artifact_id), None)
            if artifact is None:
                return False
            if not artifact.get("archived", False):
                artifact["archived"] = True
                artifact["archived_at"] = now
            if not isinstance(artifact.get("archived_at"), str):
                artifact["archived_at"] = now
            artifact["memory_sync_pending"] = True
            archived["record"] = dict(artifact)
            archived["value"] = True
            return True

        self.store.update(mark, {"artifacts": []})
        if archived["value"]:
            self._sync_memory_record(archived["record"])
        return archived["value"]

    def restore_artifact(self, artifact_id: str) -> bool:
        """Restore an archived artifact without changing its stored content."""
        with self._lifecycle_lock:
            now = datetime.now(timezone.utc).isoformat()
            restored = {}

            def mark(index):
                self._validate_index(index)
                artifact = next((item for item in index["artifacts"] if item.get("artifact_id") == artifact_id), None)
                if artifact is None:
                    return False
                if artifact.get("archived", False):
                    artifact["archived"] = False
                    artifact["restored_at"] = now
                if not isinstance(artifact.get("restored_at"), str):
                    artifact["restored_at"] = now
                artifact["memory_sync_pending"] = True
                restored["record"] = dict(artifact)
                return True

            found = self.store.update(mark, {"artifacts": []})
            if found:
                self._sync_memory_record(restored["record"])
            return found

    def delete_artifact(self, artifact_id: str) -> bool:
        with self._lifecycle_lock:
            return self._delete_artifact(artifact_id)

    def _delete_artifact(self, artifact_id: str) -> bool:
        removed = {}

        def remove_record(index):
            self._validate_index(index)
            artifacts = index["artifacts"]
            artifact = next((item for item in artifacts if item.get("artifact_id") == artifact_id), None)
            if artifact is None:
                return False
            path = Path(artifact["file"]).resolve()
            base = self.base_path.resolve()
            if path == base or base not in path.parents:
                raise ValueError("Artifact path is outside the artifact store")
            removed["path"] = path
            removed["artifact"] = artifact
            index["artifacts"] = [item for item in artifacts if item.get("artifact_id") != artifact_id]
            return True

        deleted = self.store.update(remove_record, {"artifacts": []})
        artifact = removed.get("artifact")
        if artifact is None:
            return False

        path = removed["path"]
        if path.exists():
            path.unlink()
        self.memory.remove_artifact(artifact_id)
        return deleted

    def availability_summary(self) -> dict:
        total = 0
        available = 0
        for item in self.get_all_artifacts():
            total += 1
            try:
                path = self._path_for_record(item)
                if path.is_file():
                    available += 1
            except (ValueError, KeyError):
                continue
        return {"total": total, "available": available, "unavailable": total - available}

    def integrity_report(self, limit: int = 1000) -> dict:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= self.MAX_ARTIFACTS:
            raise ValueError("limit is out of range")
        checked = 0
        missing = []
        invalid_paths = []
        records = self.get_all_artifacts()
        for item in (records[-limit:] if limit else []):
            checked += 1
            artifact_id = item.get("artifact_id", "")
            try:
                path = self._path_for_record(item)
                if not path.is_file():
                    missing.append(artifact_id)
            except (ValueError, KeyError):
                invalid_paths.append(artifact_id)
        return {
            "checked": checked,
            "missing_count": len(missing),
            "invalid_path_count": len(invalid_paths),
            "missing": missing[:100],
            "invalid_paths": invalid_paths[:100],
            "healthy": not missing and not invalid_paths,
        }

    def type_counts(self) -> dict:
        counts = {}
        for item in self.get_all_artifacts():
            key = item.get("type", "unknown")
            counts[key] = counts.get(key, 0) + 1
        return counts

    def recent_artifacts(self, limit: int = 20, include_archived: bool = False) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0 or limit > 100:
            raise ValueError("limit must be between 0 and 100")
        items = self.search(include_archived=include_archived)
        return sorted(items, key=lambda item: item.get("timestamp", ""), reverse=True)[:limit]

    def stats(self) -> dict:
        artifacts = self.get_all_artifacts()
        counts = {artifact_type: 0 for artifact_type in SUPPORTED_ARTIFACT_TYPES}
        active_counts = {artifact_type: 0 for artifact_type in SUPPORTED_ARTIFACT_TYPES}
        archived = 0
        for artifact in artifacts:
            artifact_type = artifact.get("type")
            if artifact_type in counts:
                counts[artifact_type] += 1
            if artifact.get("archived", False):
                archived += 1
            elif artifact_type in active_counts:
                active_counts[artifact_type] += 1
        return {
            "total": len(artifacts),
            "active": len(artifacts) - archived,
            "archived": archived,
            "by_type": counts,
            "active_by_type": active_counts,
            "memory_sync_pending": sum(item.get("memory_sync_pending") is True for item in artifacts),
        }

    def search(
        self,
        artifact_type: str = None,
        include_archived: bool = False,
    ):
        """Search active artifacts by default; include archived records only on request."""
        artifacts = self.get_all_artifacts()
        if not include_archived:
            artifacts = [item for item in artifacts if not item.get("archived", False)]

        if not artifact_type:
            return artifacts

        return [

            artifact

            for artifact
            in artifacts

            if artifact[
                "type"
            ] == artifact_type
        ]
