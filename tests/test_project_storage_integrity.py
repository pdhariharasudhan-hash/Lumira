import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.services.persistence.atomic_json_store import PersistenceIntegrityError
from app.services.project_context.project_context_service import ProjectContextService
from app.services.project_context.project_history_service import ProjectHistoryService
from app.services.projects.project_discovery_service import ProjectDiscoveryService
from app.services.projects.project_paths import resolve_project_path
from app.services.projects.project_writer import ProjectWriter


@pytest.fixture(autouse=True)
def isolated_workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def test_concurrent_project_creation_and_history_preserve_all_records():
    def create(index):
        return ProjectContextService().create_project(f"project_{index}", "A test goal")

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(create, range(20)))
    assert all(item["success"] for item in results)
    assert ProjectContextService().list_projects()["count"] == 20
    history = ProjectHistoryService()
    assert history.list_projects()["count"] == 20
    assert all(len(history.get_history(f"project_{i}")["history"]) == 1 for i in range(20))


def test_concurrent_duplicate_project_creation_records_one_event():
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: ProjectContextService().create_project("demo", "Goal"), range(12)))
    assert sum(result["success"] for result in results) == 1
    assert len(ProjectHistoryService().get_history("demo")["history"]) == 1


def test_concurrent_history_append_and_zero_limit():
    def log(index):
        ProjectHistoryService().log_event("demo", "test", {"index": index})

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(log, range(24)))
    service = ProjectHistoryService()
    assert {event["details"]["index"] for event in service.get_history("demo")["history"]} == set(range(24))
    assert service.get_latest_events("demo", 0)["events"] == []
    assert len(service.get_latest_events("demo", 3)["events"]) == 3


def test_project_update_does_not_mutate_input_or_drop_other_records():
    service = ProjectContextService()
    service.create_project("demo", "Goal")
    service.create_project("other", "Second goal")
    changes = {"status": "review"}
    assert service.update_project("demo", changes)["success"]
    assert changes == {"status": "review"}
    assert service.get_project("demo")["project"]["status"] == "review"
    assert service.get_project("other")["project"]["goal"] == "Second goal"


@pytest.mark.parametrize("raw", ["", "[]", '{"demo": []}', '{"demo": {}, "demo": {}}'])
def test_invalid_registry_is_preserved(raw):
    service = ProjectContextService()
    service.registry_file.write_text(raw, encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError):
        service.create_project("new", "Goal")
    assert service.registry_file.read_text(encoding="utf-8") == raw


@pytest.mark.parametrize("raw", ["", "[]", '{"demo": {}}', '{"demo": [1]}'])
def test_invalid_history_is_preserved(raw):
    service = ProjectHistoryService()
    service.history_file.write_text(raw, encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError):
        service.log_event("demo", "test", {})
    assert service.history_file.read_text(encoding="utf-8") == raw


def test_discovery_uses_actual_version_and_skips_inconsistent_metadata(tmp_path):
    root = tmp_path / "generated" / "demo"
    records = {"v1": {"idea": "Legacy"}, "v2": {"version": "v9"}, "v10": {"version": "v10"}}
    for version, metadata in records.items():
        folder = root / version
        folder.mkdir(parents=True)
        (folder / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    discovery = ProjectDiscoveryService()
    assert [item["version"] for item in discovery.get_versions("demo")] == ["v1", "v10"]
    assert discovery.get_project("demo")["versions"] == 2
    assert discovery.get_metadata("demo")["version"] == "v10"


def test_discovery_skips_duplicate_json_and_oversized_metadata(tmp_path):
    root = tmp_path / "generated" / "demo"
    for version, raw in (("v1", '{"version":"v1","version":"v1"}'), ("v2", " " * 100001)):
        folder = root / version
        folder.mkdir(parents=True)
        (folder / "metadata.json").write_text(raw, encoding="utf-8")
    assert ProjectDiscoveryService().get_versions("demo") == []


def test_redirected_generated_root_is_not_discovered_or_written(tmp_path):
    outside = tmp_path / "outside"
    (outside / "demo" / "v1").mkdir(parents=True)
    (outside / "demo" / "v1" / "metadata.json").write_text('{"version":"v1"}', encoding="utf-8")
    try:
        (tmp_path / "generated").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlink creation unavailable")
    assert resolve_project_path("demo") is None
    assert ProjectDiscoveryService().get_projects() == []
    assert ProjectDiscoveryService().get_versions("demo") == []
    with pytest.raises(ValueError):
        ProjectWriter().save("demo", {"README.md": "A note"}, {})
    assert not (outside / "demo" / "v2").exists()


@pytest.mark.parametrize("name", ["CON", "nul.txt", "LPT1.md", "report.", "file:stream", "../outside"])
def test_writer_refuses_unsafe_or_nonportable_file_names(name, tmp_path):
    assert resolve_project_path("demo", "v1", name) is None
    with pytest.raises(ValueError):
        ProjectWriter().save("demo", {name: "text"}, {})
    assert not (tmp_path / "generated").exists()


@pytest.mark.parametrize("files", [{"metadata.json": "{}"}, {"Metadata.JSON": "{}"}, {"README.md": "one", "readme.md": "two"}])
def test_writer_refuses_collisions_before_creating_project(files, tmp_path):
    with pytest.raises(ValueError, match="unique"):
        ProjectWriter().save("demo", files, {})
    assert not (tmp_path / "generated").exists()


def test_writer_rejects_oversized_metadata_before_staging(tmp_path):
    with pytest.raises(ValueError, match="metadata exceeds"):
        ProjectWriter().save("demo", {"README.md": "notes"}, {"description": "x" * 100001})
    assert not list((tmp_path / "generated" / "demo").glob("*"))


def test_writer_saves_exact_unicode_bytes_and_discoverable_metadata(tmp_path):
    ProjectContextService().create_project("demo", "Goal")
    text = "வணக்கம்\nHello\n"
    saved = ProjectWriter().save("demo", {"README.md": text}, {"idea": "Unicode test"})
    from pathlib import Path
    assert (Path(saved) / "README.md").read_bytes() == text.encode("utf-8")
    assert ProjectDiscoveryService().get_metadata("demo")["version"] == "v1"
    assert ProjectContextService().get_project("demo")["project"]["latest_version"] == "v1"


def test_writer_registers_first_save_without_existing_context():
    from pathlib import Path
    writer = ProjectWriter()
    first = Path(writer.save("demo", {"README.md": "one"}, {"idea": "Demo goal"}))
    second = Path(writer.save("demo", {"README.md": "two"}, {"idea": "Different idea"}))
    assert first.name == "v1"
    assert second.name == "v2"
    project = ProjectContextService().get_project("demo")["project"]
    assert project["goal"] == "Demo goal"
    assert project["latest_version"] == "v2"
    assert [event["details"]["version"] for event in ProjectHistoryService().get_history("demo")["history"]] == ["v1", "v2"]


def test_concurrent_writer_allocates_distinct_versions():
    from pathlib import Path

    def save(index):
        return Path(ProjectWriter().save("demo", {"README.md": str(index)}, {"idea": "Goal"}))

    with ThreadPoolExecutor(max_workers=4) as pool:
        paths = list(pool.map(save, range(12)))
    assert {path.name for path in paths} == {f"v{i}" for i in range(1, 13)}
    assert {path.joinpath("README.md").read_text(encoding="utf-8") for path in paths} == {str(i) for i in range(12)}
    assert ProjectContextService().get_project("demo")["project"]["latest_version"] == "v12"
    assert ProjectDiscoveryService().get_project("demo")["versions"] == 12


def test_writer_does_not_reuse_missing_earlier_versions(tmp_path):
    from pathlib import Path
    (tmp_path / "generated" / "demo" / "v3").mkdir(parents=True)
    saved = Path(ProjectWriter().save("demo", {"README.md": "new"}, {}))
    assert saved.name == "v4"


@pytest.mark.parametrize("filename", ["project_registry.json", "project_history.json"])
def test_writer_refuses_corrupt_index_before_publication(filename, tmp_path):
    memory = tmp_path / "memory"
    memory.mkdir()
    path = memory / filename
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError):
        ProjectWriter().save("demo", {"README.md": "note"}, {})
    assert not list((tmp_path / "generated" / "demo").iterdir())
    assert path.read_text(encoding="utf-8") == "{broken"


def test_registry_saved_version_never_rolls_back_latest_context():
    service = ProjectContextService()
    service.create_project("demo", "Keep this goal", "work")
    service.update_project("demo", {"features": ["notes"], "status": "review"})
    service.record_saved_version("demo", "v10")
    service.record_saved_version("demo", "v2", goal="Ignore replacement")
    record = service.get_project("demo")["project"]
    assert record["latest_version"] == "v10"
    assert record["goal"] == "Keep this goal"
    assert record["workspace"] == "work"
    assert record["status"] == "review"
    assert record["features"] == ["notes"]


def test_lifecycle_reads_saved_project_exactly_and_excludes_runtime_credentials(tmp_path):
    from app.services.lifecycle.project_lifecycle_service import ProjectLifecycleService
    from pathlib import Path
    content = "வணக்கம்\r\nHello\n"
    saved = Path(ProjectWriter().save("demo", {"README.md": content, ".env.example": "NAME=sample"}, {}))
    (saved / ".env").write_text("LOCAL_TEST_VALUE=not-for-preview", encoding="utf-8")
    (saved / "credentials.json").write_text("{}", encoding="utf-8")
    service = ProjectLifecycleService()
    result = service.get_project_version("demo", "v1")
    assert result["success"] is True
    assert result["data"]["metadata"]["version"] == "v1"
    assert result["data"]["files"] == {"README.md": content, ".env.example": "NAME=sample"}


@pytest.mark.parametrize("raw", ['{"version":"v2"}', '{"version":"v1","version":"v1"}', '[]', '{broken'])
def test_lifecycle_reports_invalid_metadata_without_raising(raw, tmp_path):
    from app.services.lifecycle.project_lifecycle_service import ProjectLifecycleService
    folder = tmp_path / "generated" / "demo" / "v1"
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text(raw, encoding="utf-8")
    result = ProjectLifecycleService().get_project_version("demo", "v1")
    assert result["success"] is False
    assert (folder / "metadata.json").read_text(encoding="utf-8") == raw


def test_lifecycle_reports_invalid_file_encoding(tmp_path):
    from app.services.lifecycle.project_lifecycle_service import ProjectLifecycleService
    folder = tmp_path / "generated" / "demo" / "v1"
    folder.mkdir(parents=True)
    (folder / "metadata.json").write_text('{"version":"v1"}', encoding="utf-8")
    (folder / "README.md").write_bytes(b'\xff')
    result = ProjectLifecycleService().get_project_version("demo", "v1")
    assert result["success"] is False


def test_lifecycle_limits_number_of_source_files(tmp_path):
    from app.services.lifecycle.project_lifecycle_service import ProjectLifecycleService
    folder = tmp_path / "generated" / "demo" / "v1"
    folder.mkdir(parents=True)
    for index in range(101):
        (folder / f"note_{index}.txt").write_text("x", encoding="utf-8")
    result = ProjectLifecycleService().get_project_version("demo", "v1")
    assert result["success"] is False
    assert "read limit" in result["message"]
