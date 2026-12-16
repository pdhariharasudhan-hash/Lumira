from copy import deepcopy
from datetime import UTC, datetime
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class ResearchLibraryService:
    """Bounded local research records; storage does not verify source claims."""

    MAX_RECORDS = 1000

    @staticmethod
    def _default():
        return {"schema_version": 1, "items": []}

    def __init__(self, path="memory/research_library.json"):
        self.store = AtomicJsonStore(path)
        self.store.initialize_if_missing(self._default())

    @staticmethod
    def _text(value, field, maximum, *, allow_empty=False):
        if not isinstance(value, str) or len(value) > maximum or (not allow_empty and not value.strip()):
            raise ValueError(f"{field} must be bounded text (maximum {maximum} characters)")
        return value.strip()

    @classmethod
    def _fields(cls, *, title, source, summary, project_id, tags):
        if tags is None:
            tags = []
        if not isinstance(tags, list) or len(tags) > 20:
            raise ValueError("tags must be a list of at most 20 strings")
        normalized_tags = {}
        for tag in tags:
            tag = cls._text(tag, "tag", 64)
            normalized_tags.setdefault(tag.casefold(), tag)
        return {
            "title": cls._text(title, "title", 300),
            "source": cls._text(source, "source", 2000),
            "summary": cls._text(summary, "summary", 10000, allow_empty=True),
            "project_id": None if project_id is None else cls._text(project_id, "project_id", 200, allow_empty=True),
            "tags": list(normalized_tags.values()),
        }

    @classmethod
    def _validate(cls, document):
        if not isinstance(document, dict) or type(document.get("schema_version")) is not int or document["schema_version"] != 1:
            raise PersistenceIntegrityError("Research library schema is invalid")
        records = document.get("items")
        if not isinstance(records, list) or len(records) > cls.MAX_RECORDS:
            raise PersistenceIntegrityError("Research library collection is invalid")
        seen = set()
        for item in records:
            try:
                if not isinstance(item, dict):
                    raise ValueError("invalid record")
                identifier = cls._text(item.get("research_id"), "research_id", 200)
                if identifier in seen:
                    raise ValueError("duplicate record")
                seen.add(identifier)
                cls._fields(title=item.get("title"), source=item.get("source"), summary=item.get("summary", ""),
                            project_id=item.get("project_id"), tags=item.get("tags", []))
                for field in ("created_at", "updated_at"):
                    timestamp = item.get(field)
                    if not isinstance(timestamp, str) or len(timestamp) > 40:
                        raise ValueError("invalid timestamp")
                    parsed = datetime.fromisoformat(timestamp)
                    if parsed.tzinfo is not None:
                        parsed.astimezone(UTC)
            except (ValueError, TypeError, OverflowError) as exc:
                raise PersistenceIntegrityError("Research library contains an invalid record") from exc
        return records

    def _records(self):
        return self._validate(self.store.read(self._default()))

    @staticmethod
    def _limit(limit, maximum):
        if type(limit) is not int or not 0 <= limit <= maximum:
            raise ValueError(f"limit must be between 0 and {maximum}")
        return limit

    def get(self, research_id):
        target = self._text(research_id, "research_id", 200)
        return next((item for item in self._records() if item["research_id"] == target), None)

    def update(self, research_id, title=None, source=None, summary=None, project_id=None, tags=None):
        target = self._text(research_id, "research_id", 200)
        changes = {key: value for key, value in dict(title=title, source=source, summary=summary,
                                                     project_id=project_id, tags=tags).items() if value is not None}
        if not changes:
            raise ValueError("at least one field must be supplied")

        def mutate(document):
            for item in self._validate(document):
                if item["research_id"] == target:
                    fields = {key: item.get(key, default) for key, default in
                              (("title", ""), ("source", ""), ("summary", ""), ("project_id", None), ("tags", []))}
                    fields.update(changes)
                    item.update(self._fields(**fields))
                    item["updated_at"] = datetime.now(UTC).isoformat()
                    return deepcopy(item)
            raise KeyError(target)
        return self.store.update(mutate, self._default())

    def remove(self, research_id):
        target = self._text(research_id, "research_id", 200)
        def mutate(document):
            records = self._validate(document)
            before = len(records)
            records[:] = [item for item in records if item["research_id"] != target]
            return before != len(records)
        return self.store.update(mutate, self._default())

    def add(self, title, source, summary="", project_id=None, tags=None):
        fields = self._fields(title=title, source=source, summary=summary, project_id=project_id, tags=tags)
        now = datetime.now(UTC).isoformat()
        item = {"research_id": str(uuid4()), **fields, "created_at": now, "updated_at": now}
        def mutate(document):
            records = self._validate(document)
            if len(records) >= self.MAX_RECORDS:
                raise ValueError("Research library retention limit reached; existing records are preserved")
            records.append(item)
            return deepcopy(item)
        return self.store.update(mutate, self._default())

    def _recent(self, limit, maximum):
        self._limit(limit, maximum)
        records = self._records()
        return records[-limit:] if limit else []

    def list_recent(self, limit=20):
        return list(reversed(self._recent(limit, 100)))

    def tag_counts(self):
        counts = {}
        for item in self._records():
            for tag in {value.strip().casefold() for value in item.get("tags", [])}:
                counts[tag] = counts.get(tag, 0) + 1
        return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:100])

    def summary(self):
        records = self._records()
        projects = {item.get("project_id") for item in records if item.get("project_id")}
        tags = {tag.strip().casefold() for item in records for tag in item.get("tags", [])}
        return {"total": len(records), "linked_projects": len(projects), "unique_tags": len(tags)}

    def _analytics_records(self, limit, tag=None, project_id=None):
        self._limit(limit, self.MAX_RECORDS)
        tag = None if tag is None else self._text(tag, "tag", 64).casefold()
        project_id = None if project_id is None else self._text(project_id, "project_id", 200)
        records = self._records()
        matching = [
            item for item in records
            if (tag is None or tag in {value.strip().casefold() for value in item.get("tags", [])})
            and (project_id is None or project_id == item.get("project_id"))
        ]
        return (matching[-limit:] if limit else []), len(matching)

    def trend_analysis(self, limit=1000, *, tag=None, project_id=None):
        records, matching = self._analytics_records(limit, tag, project_id)
        buckets = {}
        for item in records:
            timestamp = datetime.fromisoformat(item["created_at"])
            # Legacy records with no offset are treated as UTC.
            timestamp = timestamp.replace(tzinfo=UTC) if timestamp.tzinfo is None else timestamp.astimezone(UTC)
            bucket = f"{timestamp.year:04d}-{timestamp.month:02d}"
            entry = buckets.setdefault(bucket, {"record_count": 0, "tags": {}})
            entry["record_count"] += 1
            for value in {tag.strip().casefold() for tag in item.get("tags", [])}:
                entry["tags"][value] = entry["tags"].get(value, 0) + 1
        periods = []
        for period, entry in sorted(buckets.items()):
            top_tags = sorted(entry["tags"].items(), key=lambda pair: (-pair[1], pair[0]))[:10]
            periods.append({"period": period, "record_count": entry["record_count"],
                            "top_tags": [{"tag": value, "count": count} for value, count in top_tags]})
        return {"basis": "persisted research records only", "timezone": "UTC",
                "total_records": len(records), "matching_records": matching,
                "truncated": len(records) < matching, "periods": periods}

    def knowledge_graph(self, limit=1000, *, tag=None, project_id=None):
        records, matching = self._analytics_records(limit, tag, project_id)
        nodes, edges = {}, set()
        # Preserve existing research IDs, including legacy ones. Allocate
        # separate graph IDs for metadata nodes if their names collide.
        for item in records:
            identifier = item["research_id"]
            nodes[identifier] = {"id": identifier, "type": "research", "title": item["title"]}
        metadata = {}
        def metadata_node(kind, value):
            key = (kind, value)
            if key not in metadata:
                candidate = f"{kind}:{value}"
                while candidate in nodes:
                    candidate = "_" + candidate
                metadata[key] = candidate
                nodes[candidate] = {"id": candidate, "type": kind, "label": value}
            return metadata[key]
        for item in records:
            identifier = item["research_id"]
            for value in sorted({value.strip().casefold() for value in item.get("tags", [])}):
                edges.add((identifier, metadata_node("tag", value), "tagged_with"))
            if item.get("project_id"):
                edges.add((identifier, metadata_node("project", item["project_id"]), "linked_project"))
        return {"basis": "persisted research records and explicit metadata only",
                "total_records": len(records), "matching_records": matching,
                "truncated": len(records) < matching, "nodes": list(nodes.values()),
                "edges": [{"from": source, "to": target, "relation": relation} for source, target, relation in sorted(edges)]}

    def export(self, limit=1000):
        items = self._recent(limit, self.MAX_RECORDS)
        return {"schema_version": 1, "exported_count": len(items), "items": items}

    def search(self, query, limit=50):
        self._limit(limit, 100)
        if not isinstance(query, str) or len(query) > 10000:
            raise ValueError("query must be bounded text")
        terms = query.casefold().split()[:10]
        if not terms or not limit:
            return []
        matches = []
        for item in reversed(self._records()):
            searchable = " ".join([item["title"], item.get("summary", ""), " ".join(item.get("tags", []))]).casefold()
            if all(term in searchable for term in terms):
                matches.append(item)
                if len(matches) >= limit:
                    break
        return matches
