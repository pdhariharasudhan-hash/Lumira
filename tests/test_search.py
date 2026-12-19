import json

from app.services.search.unified_search_service import UnifiedSearchService


def test_unified_search_matches_natural_language_across_projects_files_and_docs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    version = tmp_path / "generated" / "expense_api" / "v1"
    version.mkdir(parents=True)
    (version / "metadata.json").write_text(json.dumps({"idea": "expense API", "version": "v1"}), encoding="utf-8")
    (version / "main.py").write_text("# expense API\napp = True\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "expense.md").write_text("Expense API implementation guide", encoding="utf-8")

    results = UnifiedSearchService().search_all("Find everything related to my expense API")
    assert results["projects"][0]["project"] == "expense_api"
    assert results["project_versions"][0]["version"] == "v1"
    assert results["code"][0]["path"].endswith("main.py")
    assert results["documentation"][0]["path"].endswith("expense.md")


def test_empty_unified_search_does_not_return_memory_dump(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    results = UnifiedSearchService().search_all("  ")
    assert all(value == [] for value in results.values())


def test_unified_search_finds_text_artifact_content(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service = UnifiedSearchService()
    artifact = service.artifacts.create_artifact("transcripts", "Expense API meeting notes", "voice", "txt")
    results = service.search_all("Find my expense API")
    assert any(item["artifact_id"] == artifact["artifact_id"] for item in results["voice_ideas"])


def test_search_api_never_returns_internal_artifact_paths(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.chdir(tmp_path)
    service = UnifiedSearchService()
    artifact = service.artifacts.create_artifact(
        "transcripts", "Public meeting notes", "voice", "txt"
    )
    response = TestClient(app).get("/search", params={"q": "Public meeting"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    serialized = json.dumps(body)
    assert artifact["file"] not in serialized
    assert '"file":' not in serialized


def test_search_api_treats_whitespace_only_query_as_empty(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.chdir(tmp_path)
    response = TestClient(app).get("/search", params={"q": "   "})
    assert response.status_code == 200
    assert response.json() == {"success": True, "query": "", "results": []}


def test_unified_artifact_search_does_not_match_or_return_internal_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service = UnifiedSearchService()
    service.artifacts.get_all_artifacts = lambda: [{
        "artifact_id": "public-artifact",
        "type": "transcripts",
        "source": "voice capture",
        "timestamp": "2026-10-25T00:00:00+00:00",
        "file": "private-secret-folder/hidden.txt",
    }]
    service.artifacts.get_artifact_path = lambda artifact_id: None

    private_path_match = service.search_artifacts("private-secret-folder")
    public_metadata_match = service.search_artifacts("voice capture")

    assert private_path_match == []
    assert len(public_metadata_match) == 1
    assert public_metadata_match[0]["artifact_id"] == "public-artifact"
    assert "file" not in public_metadata_match[0]



def test_unified_search_finds_workspace_source_code_and_excludes_backups(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "app" / "services" / "planner.py"
    source.parent.mkdir(parents=True)
    source.write_text("def build_bounded_plan():\n    return 'lumira planner feature'\n", encoding="utf-8")
    backup = source.with_name("planner.py.backup")
    backup.write_text("secret marker lumira planner feature", encoding="utf-8")

    results = UnifiedSearchService().search_all("lumira planner feature")

    assert any(item["path"] == "app/services/planner.py" for item in results["source_files"])
    assert any(item["path"] == "app/services/planner.py" for item in results["code"])
    assert all("backup" not in item["path"] for item in results["source_files"])


def test_workspace_search_ignores_hidden_runtime_folders(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    hidden = tmp_path / "app" / ".private"
    hidden.mkdir(parents=True)
    (hidden / "secrets.py").write_text("lumira unique-private-marker", encoding="utf-8")
    (tmp_path / "app" / "visible.py").write_text("lumira ordinary source", encoding="utf-8")

    results = UnifiedSearchService().search_all("lumira unique-private-marker")

    assert results["source_files"] == []


def test_empty_unified_search_keeps_research_category_shape():
    from app.services.search.unified_search_service import UnifiedSearchService

    results = UnifiedSearchService.__new__(UnifiedSearchService).search_all("   ")

    assert "research" in results
    assert results["research"] == []
    assert all(isinstance(value, list) for value in results.values())


def test_unified_search_uses_one_memory_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service = UnifiedSearchService.__new__(UnifiedSearchService)

    class Memory:
        reads = 0

        def get_all(self):
            self.reads += 1
            return {
                "goals": [{"title": "marker goal"}],
                "decisions": [],
                "experiences": [],
                "learning_records": [],
                "memory_links": [],
            }

    memory = Memory()
    service.memory = memory
    for method_name in (
        "search_artifacts",
        "search_project_files",
        "search_workspace_files",
        "search_projects",
        "search_project_versions",
        "search_documentation",
        "search_feature_history",
        "search_pipeline_history",
        "search_sessions",
        "search_conversations",
        "search_notes",
        "search_workflows",
        "search_research",
        "search_devices",
    ):
        setattr(service, method_name, lambda query: [])

    result = service.search_all("marker")

    assert memory.reads == 1
    assert result["goals"] == [{"title": "marker goal"}]
    assert result["memory"]["goals"] == [{"title": "marker goal"}]


def test_search_matches_canonically_equivalent_tamil_text():
    import unicodedata
    original = 'கோவில்'
    decomposed = unicodedata.normalize('NFD', original)
    assert original != decomposed
    assert UnifiedSearchService._matches(decomposed, original)
    assert UnifiedSearchService._matches(original, decomposed)


def test_search_notes_accepts_natural_language_queries(tmp_path, monkeypatch):
    from app.services.notepad_service import NotepadService
    monkeypatch.chdir(tmp_path)
    note = NotepadService().create_note('Tamil class', 'Lesson plan')
    service = UnifiedSearchService.__new__(UnifiedSearchService)
    assert service.search_notes('Find my Tamil class')[0]['note_id'] == note['note_id']


def test_search_does_not_read_workspace_roots_redirected_outside(tmp_path, monkeypatch):
    import pytest
    outside = tmp_path / 'external'
    outside.mkdir()
    (outside / 'marker.md').write_text('unique outside marker', encoding='utf-8')
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    try:
        (workspace / 'docs').symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip('directory symlinks unavailable')
    monkeypatch.chdir(workspace)
    service = UnifiedSearchService.__new__(UnifiedSearchService)
    assert service.search_documentation('unique outside marker') == []
    assert service.search_workspace_files('unique outside marker') == []


def test_search_read_limit_enforced_even_if_file_grows_after_stat(tmp_path):
    from io import BytesIO
    from types import SimpleNamespace
    class GrowingFile:
        def is_file(self):
            return True
        def stat(self):
            return SimpleNamespace(st_size=1)
        def open(self, mode):
            assert mode == 'rb'
            return BytesIO(b'abcde')
    assert UnifiedSearchService._read_text(GrowingFile(), max_bytes=4) is None


def test_search_snippet_redaction_still_respects_output_limit():
    snippet = UnifiedSearchService._safe_snippet('password=hidden-test-value', limit=12)
    assert len(snippet) <= 12
    assert 'hidden' not in snippet


def test_flat_search_results_preserve_note_and_device_references():
    items = UnifiedSearchService._build_unified_items({'notes': [{'note_id': 'note-1', 'title': 'marker note'}], 'devices': [{'device_id': 'device-1', 'name': 'marker device'}]}, 'marker')
    assert {item['reference'] for item in items} == {'note-1', 'device-1'}


def test_generated_root_link_is_rejected_before_project_discovery(tmp_path, monkeypatch):
    import pytest
    outside = tmp_path / 'external'
    outside.mkdir()
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    try:
        (workspace / 'generated').symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip('directory symlinks unavailable')
    monkeypatch.chdir(workspace)
    service = UnifiedSearchService.__new__(UnifiedSearchService)
    assert service.search_projects('marker') == []
    assert service.search_project_versions('marker') == []
    assert service.search_project_files('marker') == []


def test_memory_search_returns_only_matching_records_in_collection():
    memory = {'goals': [{'title': 'Tamil lesson plan'}, {'title': 'Unrelated private note'}], 'decisions': [{'title': 'Separate topic'}], 'settings': {'description': 'Tamil lesson preference'}}
    matches = UnifiedSearchService._filter_memory(memory, 'Tamil lesson')
    assert matches == {'goals': [{'title': 'Tamil lesson plan'}], 'settings': {'description': 'Tamil lesson preference'}}


def test_memory_search_terms_must_match_the_same_record():
    memory = {'goals': [{'title': 'Tamil'}, {'title': 'lesson'}]}
    assert UnifiedSearchService._filter_memory(memory, 'Tamil lesson') == {}


def test_memory_search_caps_matching_collection_results():
    memory = {'goals': [{'title': 'marker', 'id': i} for i in range(250)]}
    result = UnifiedSearchService._filter_memory(memory, 'marker')
    assert len(result['goals']) == 200
    assert result['goals'][0]['id'] == 0
    assert result['goals'][-1]['id'] == 199
