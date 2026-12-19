from app.services.research.research_library_service import ResearchLibraryService


def test_add_and_search_research(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    service.add("ESP32 guide", "https://example.com", "WiFi microcontroller", tags=["esp32", "iot"])
    results = service.search("esp32")
    assert len(results) == 1
    assert results[0]["title"] == "ESP32 guide"


def test_empty_research_query_returns_no_matches(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    assert service.search("") == []


def test_get_and_remove_research(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    item = service.add("Test", "https://example.com")
    assert service.get(item["research_id"])["title"] == "Test"
    assert service.remove(item["research_id"]) is True
    assert service.get(item["research_id"]) is None


def test_trends_and_graph_use_only_persisted_records_and_tags(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    first = service.add("ESP32 guide", "https://example.com/esp32", tags=["ESP32", "iot"])
    second = service.add("Pi guide", "https://example.com/pi", tags=["iot", "linux"])

    trends = service.trend_analysis()
    graph = service.knowledge_graph()

    assert trends["total_records"] == 2
    assert sum(item["record_count"] for item in trends["periods"]) == 2
    assert {node["id"] for node in graph["nodes"]} >= {
        first["research_id"], second["research_id"], "tag:iot"
    }
    assert {
        (edge["from"], edge["to"], edge["relation"])
        for edge in graph["edges"]
    } >= {
        (first["research_id"], "tag:esp32", "tagged_with"),
        (second["research_id"], "tag:iot", "tagged_with"),
    }


def test_zero_limits_return_no_research(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    service.add("test", "https://example.com", tags=["Test"])
    assert service.list_recent(0) == []
    assert service.search("test", limit=0) == []
    assert service.export(0)["exported_count"] == 0
    assert service.trend_analysis(0)["total_records"] == 0
    assert service.knowledge_graph(0)["nodes"] == []


def test_research_capacity_preserves_previous_records(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(ResearchLibraryService, "MAX_RECORDS", 2)
    service = ResearchLibraryService(tmp_path / "research.json")
    a = service.add("First", "source one")
    b = service.add("Second", "source two")
    with pytest.raises(ValueError, match="retention"):
        service.add("Third", "source three")
    assert {item["research_id"] for item in service.list_recent()} == {a["research_id"], b["research_id"]}


def test_research_corruption_does_not_get_overwritten(tmp_path):
    import pytest
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    path = tmp_path / "research.json"
    raw = '{"schema_version":1,"items":[false]}'
    path.write_text(raw, encoding="utf-8")
    service = ResearchLibraryService(path)
    with pytest.raises(PersistenceIntegrityError):
        service.add("New", "source")
    assert path.read_text(encoding="utf-8") == raw


def test_research_concurrent_initialization_and_add(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path / "research.json"
    def add(i):
        return ResearchLibraryService(path).add(f"Record {i}", "source")["research_id"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(add, range(24)))
    assert len(set(ids)) == 24
    assert ResearchLibraryService(path).summary()["total"] == 24


def test_research_tag_counts_and_strict_validation(tmp_path):
    import pytest
    service = ResearchLibraryService(tmp_path / "research.json")
    item = service.add("Test", "source", tags=["IoT", "iot", "IOT"])
    assert item["tags"] == ["IoT"]
    assert service.tag_counts() == {"iot": 1}
    with pytest.raises(ValueError):
        service.update(item["research_id"], tags=[123])
    with pytest.raises(ValueError):
        service.update(item["research_id"], summary={"invalid": "object"})
    assert service.get(item["research_id"]) == item
    with pytest.raises(ValueError):
        service.search("Test", limit=True)


def test_comparison_rejects_normalized_duplicate_or_malformed_ids(tmp_path):
    import pytest
    from app.services.research.research_comparison_service import ResearchComparisonService
    library = ResearchLibraryService(tmp_path / "research.json")
    a = library.add("First", "source one")
    b = library.add("Second", "source two")
    comparison = ResearchComparisonService(library)
    with pytest.raises(ValueError, match="unique"):
        comparison.compare([a["research_id"], " " + a["research_id"]])
    with pytest.raises(ValueError, match="each research ID"):
        comparison.compare([a["research_id"], {}])
    result = comparison.compare([a["research_id"], b["research_id"]])
    assert result["found_count"] == 2
    assert result["missing_ids"] == []


def test_knowledge_graph_preserves_legacy_identifier_on_metadata_collision(tmp_path):
    service = ResearchLibraryService(tmp_path / "research.json")
    service.add("Legacy research", "local source", tags=["energy"], project_id="p1")
    def legacy(document):
        document["items"][0]["research_id"] = "tag:energy"
    service.store.update(legacy)
    result = service.knowledge_graph()
    nodes = {item["id"]: item for item in result["nodes"]}
    assert len(nodes) == 3
    assert nodes["tag:energy"]["type"] == "research"
    assert nodes["_tag:energy"]["type"] == "tag"
    assert {"from": "tag:energy", "to": "_tag:energy", "relation": "tagged_with"} in result["edges"]
    assert all(edge["from"] in nodes and edge["to"] in nodes for edge in result["edges"])


def test_analytics_rejects_timestamp_that_cannot_be_normalized(tmp_path):
    import pytest
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    service = ResearchLibraryService(tmp_path / "research.json")
    service.add("Legacy research", "local source")
    def invalid(document):
        document["items"][0]["created_at"] = "0001-01-01T00:00:00+05:30"
    service.store.update(invalid)
    before = service.store.read()
    with pytest.raises(PersistenceIntegrityError):
        service.trend_analysis()
    assert service.store.read() == before
