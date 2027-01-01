from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.services.memory.memory_service import MemoryService, MemoryValidationError
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class LearningRegistryIntegrityError(ValueError):
    pass


class LearningEvolutionService:
    """Persist user-approved proposals with revocable, durable evidence links.

    A user approval or verified memory reference does not establish that a skill
    is executable or that a free-text claim is factually correct.
    """

    MAX_RECORDS = 1000

    def __init__(self, file_path: str | Path = "data/learning_evolution.json", memory_service: MemoryService | None = None):
        self.store = AtomicJsonStore(Path(file_path))
        self.memory_service = memory_service

    @staticmethod
    def _default() -> dict[str, Any]:
        return {"schema_version": 1, "skills": [], "knowledge_updates": []}

    @staticmethod
    def _text(value: Any, label: str, maximum: int) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError(f"{label} must contain 1 to {maximum} characters")
        return MemoryService._safe_text(value.strip())

    @staticmethod
    def _reference_ids(value: list[str] | None) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list) or len(value) > 20 or any(
            not isinstance(item, str) or not item.strip() or len(item) > 128 for item in value
        ):
            raise ValueError("source_experience_ids must contain at most 20 bounded identifiers")
        return list(dict.fromkeys(item.strip() for item in value))

    @classmethod
    def _validate(cls, data: dict) -> dict:
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise LearningRegistryIntegrityError("learning registry schema is invalid")
        for collection, id_key, text_fields in (
            ("skills", "skill_id", {"name": 200}),
            ("knowledge_updates", "update_id", {"topic": 200, "observation": 5000, "source": 1000}),
        ):
            records = data.get(collection)
            if not isinstance(records, list) or len(records) > cls.MAX_RECORDS:
                raise LearningRegistryIntegrityError("learning registry collection is invalid")
            seen = set()
            for record in records:
                if not isinstance(record, dict) or type(record.get("approved")) is not bool:
                    raise LearningRegistryIntegrityError("learning record is invalid")
                record_id = record.get(id_key)
                if not isinstance(record_id, str) or not record_id or len(record_id) > 128 or record_id in seen:
                    raise LearningRegistryIntegrityError("learning record identifier is invalid")
                seen.add(record_id)
                if not isinstance(record.get("created_at"), str) or len(record["created_at"]) > 40:
                    raise LearningRegistryIntegrityError("learning timestamp is invalid")
                for key, maximum in text_fields.items():
                    value = record.get(key)
                    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
                        raise LearningRegistryIntegrityError("learning record text is invalid")
                if collection == "skills":
                    evidence = record.get("evidence")
                    if not isinstance(evidence, list) or not 1 <= len(evidence) <= 20 or any(
                        not isinstance(item, str) or not item.strip() or len(item) > 2000 for item in evidence
                    ):
                        raise LearningRegistryIntegrityError("skill evidence is invalid")
                try:
                    ids = cls._reference_ids(record.get("source_experience_ids"))
                except ValueError as exc:
                    raise LearningRegistryIntegrityError("learning evidence references are invalid") from exc
                fingerprints = record.get("source_fingerprints", {})
                if not isinstance(fingerprints, dict) or set(fingerprints) != set(ids) or any(
                    not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest)
                    for digest in fingerprints.values()
                ):
                    raise LearningRegistryIntegrityError("learning evidence fingerprints are invalid")
        return data

    def _verified_source_fingerprints(self) -> dict[str, str]:
        try:
            memory = self.memory_service or MemoryService()
            experiences = memory._read_cognitive_memory()["experiences"]
        except (MemoryValidationError, OSError) as exc:
            raise LearningRegistryIntegrityError("learning evidence store unavailable") from exc
        fingerprints = {}
        for item in experiences:
            identifier = item.get("experience_id")
            if not isinstance(identifier, str) or item.get("verified") is not True or item.get("archived"):
                continue
            fields = {key: item.get(key) for key in ("experience_id", "type", "summary", "outcome", "lessons", "project_id", "source_run")}
            fingerprints[identifier] = hashlib.sha256(
                json.dumps(fields, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
            ).hexdigest()
        return fingerprints

    def _capture_sources(self, source_experience_ids: list[str] | None) -> tuple[list[str], dict[str, str]]:
        ids = self._reference_ids(source_experience_ids)
        if not ids:
            return [], {}
        available = self._verified_source_fingerprints()
        if any(identifier not in available for identifier in ids):
            raise ValueError("each learning source must reference an active verified experience")
        return ids, {identifier: available[identifier] for identifier in ids}

    @staticmethod
    def _public_record(record: dict, available: dict[str, str]) -> dict:
        public = deepcopy(record)
        stored = public.pop("source_fingerprints", {})
        public.setdefault("source_experience_ids", [])
        if not stored:
            public["evidence_status"] = "unverified_claim"
        elif all(available.get(identifier) == digest for identifier, digest in stored.items()):
            public["evidence_status"] = "verified_memory_sources"
        else:
            public["evidence_status"] = "source_changed_or_unavailable"
        public["executable_skill_verified"] = False
        return public

    def register_skill(self, name: str, evidence: list[str], approved: bool = False, source_experience_ids: list[str] | None = None) -> dict[str, Any]:
        name = self._text(name, "skill name", 200)
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 20:
            raise ValueError("skill evidence must contain 1 to 20 items")
        evidence = list(dict.fromkeys(self._text(item, "skill evidence", 2000) for item in evidence))
        if type(approved) is not bool:
            raise ValueError("approved must be boolean")
        ids, fingerprints = self._capture_sources(source_experience_ids)
        record = {
            "skill_id": str(uuid4()), "name": name, "evidence": evidence,
            "approved": approved, "source_experience_ids": ids,
            "source_fingerprints": fingerprints, "created_at": datetime.now(UTC).isoformat(),
        }

        def append(data):
            self._validate(data)
            if any(item["name"].casefold() == name.casefold() for item in data["skills"]):
                raise ValueError("skill already exists")
            if len(data["skills"]) >= self.MAX_RECORDS:
                raise ValueError("skill registry retention limit reached")
            data["skills"].append(record)
            return self._public_record(record, fingerprints)

        try:
            return self.store.update(append, self._default())
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("learning registry integrity failure") from exc

    def improve_knowledge(self, topic: str, observation: str, source: str, approved: bool = False, source_experience_ids: list[str] | None = None) -> dict[str, Any]:
        topic = self._text(topic, "topic", 200)
        observation = self._text(observation, "observation", 5000)
        source = self._text(source, "source", 1000)
        if type(approved) is not bool:
            raise ValueError("approved must be boolean")
        ids, fingerprints = self._capture_sources(source_experience_ids)
        record = {
            "update_id": str(uuid4()), "topic": topic, "observation": observation,
            "source": source, "approved": approved, "source_experience_ids": ids,
            "source_fingerprints": fingerprints, "created_at": datetime.now(UTC).isoformat(),
        }

        def append(data):
            self._validate(data)
            for item in data["knowledge_updates"]:
                if all(item.get(key) == record[key] for key in ("topic", "observation", "source", "approved", "source_experience_ids", "source_fingerprints")):
                    return self._public_record(item, fingerprints)
            if len(data["knowledge_updates"]) >= self.MAX_RECORDS:
                raise ValueError("knowledge registry retention limit reached")
            data["knowledge_updates"].append(record)
            return self._public_record(record, fingerprints)

        try:
            return self.store.update(append, self._default())
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("learning registry integrity failure") from exc

    def review_knowledge(self, update_id: str, approved: bool) -> dict:
        if not isinstance(update_id, str) or not update_id or len(update_id) > 128 or type(approved) is not bool:
            raise ValueError("Invalid knowledge review")
        def review(data):
            self._validate(data)
            record = next((x for x in data["knowledge_updates"] if x["update_id"] == update_id), None)
            if record is None:
                raise KeyError("Knowledge proposal not found")
            available = self._verified_source_fingerprints() if record.get("source_experience_ids") else {}
            public = self._public_record(record, available)
            if approved and public["evidence_status"] != "verified_memory_sources":
                raise ValueError("Approval for reuse requires active verified memory references")
            record["approved"] = approved
            record["reviewed_at"] = datetime.now(UTC).isoformat()
            return self._public_record(record, available)
        try:
            return self.store.update(review, self._default())
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("learning registry integrity failure") from exc

    def search_reviewed_knowledge(self, query: str, limit: int = 20) -> dict:
        query = self._text(query, "knowledge query", 500).casefold()
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Invalid knowledge query limit")
        try:
            data = self._validate(self.store.read(self._default()))
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("learning registry integrity failure") from exc
        candidates = [x for x in reversed(data["knowledge_updates"]) if x["approved"] is True
                      and x.get("source_experience_ids") and query in (x["topic"] + "\\n" + x["observation"]).casefold()]
        available = self._verified_source_fingerprints() if candidates else {}
        matches = [self._public_record(x, available) for x in candidates]
        matches = [x for x in matches if x["evidence_status"] == "verified_memory_sources"]
        return {"success": True, "items": matches[:limit], "matching_count": len(matches),
                "basis": "user-approved observations with active verified memory references; not independently verified facts"}

    def review_skill(self, skill_id: str, approved: bool) -> dict:
        if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 128 or type(approved) is not bool:
            raise ValueError("Invalid skill review")
        def review(data):
            self._validate(data)
            record = next((x for x in data["skills"] if x["skill_id"] == skill_id), None)
            if record is None:
                raise KeyError("Skill not found")
            available = self._verified_source_fingerprints() if record.get("source_experience_ids") else {}
            if approved and self._public_record(record, available)["evidence_status"] != "verified_memory_sources":
                raise ValueError("Approval for reuse requires active verified memory references")
            record["approved"] = approved
            record["reviewed_at"] = datetime.now(UTC).isoformat()
            return self._public_record(record, available)
        try:
            return self.store.update(review, self._default())
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("Learning registry unavailable") from exc

    def search_reviewed_skills(self, query: str = "") -> dict:
        if not isinstance(query, str) or len(query) > 500:
            raise ValueError("Invalid skill query")
        try:
            data = self._validate(self.store.read(self._default()))
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("Learning registry unavailable") from exc
        candidates = [r for r in reversed(data["skills"]) if r["approved"] is True and r.get("source_experience_ids")
                      and query.casefold() in (r["name"]+" "+" ".join(r["evidence"])).casefold()]
        available = self._verified_source_fingerprints() if candidates else {}
        records = [self._public_record(r, available) for r in candidates]
        records = [r for r in records if r["evidence_status"] == "verified_memory_sources"]
        return {"success": True, "items": records[:50], "matching_count": len(records),
                "basis": "approved reference procedures; not executable skills"}

    def registry(self, limit: int = 100, offset: int = 0) -> dict[str, Any]:
        if type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or not 0 <= offset <= self.MAX_RECORDS:
            raise ValueError("invalid learning registry pagination")
        try:
            data = self._validate(self.store.read(self._default()))
        except PersistenceIntegrityError as exc:
            raise LearningRegistryIntegrityError("learning registry integrity failure") from exc
        pages = {
            key: list(reversed(data[key]))[offset:offset + limit]
            for key in ("skills", "knowledge_updates")
        }
        available = self._verified_source_fingerprints() if any(
            item.get("source_experience_ids") for page in pages.values() for item in page
        ) else {}
        return {
            "success": True,
            **{key: [self._public_record(item, available) for item in page] for key, page in pages.items()},
            "totals": {key: len(data[key]) for key in pages}, "limit": limit, "offset": offset,
        }
