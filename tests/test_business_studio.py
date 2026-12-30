import pytest

from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.business.business_studio_service import BusinessStudioService


@pytest.fixture
def service(tmp_path):
    artifacts = ArtifactManagerService(
        base_path=tmp_path / "artifacts",
        index_path=tmp_path / "artifact_index.json",
    )
    return BusinessStudioService(
        artifacts=artifacts,
        store_path=str(tmp_path / "business" / "projects.json"),
    )


def test_methods_catalogue_has_16_implemented_plus_reserved(service):
    methods = service.methods()
    assert len(methods) == 17
    implemented = [m for m in methods if m["implemented"]]
    reserved = [m for m in methods if m.get("reserved")]
    assert len(implemented) == 16
    assert len(reserved) == 1
    assert reserved[0]["id"] == "method_17"
    assert "Not disclosed" in reserved[0]["title"]


def test_every_method_generates_real_artifacts(service):
    failures = []
    for meta in service.methods():
        if not meta["implemented"]:
            continue
        try:
            result = service.generate(
                method=meta["id"],
                title=f"Test {meta['title']}",
                brief="A small business helping customers with scheduling and follow-up automation for local service providers.",
                audience="Small business owners",
            )
            assert result["success"] is True
            assert result["project"]["deliverables"], meta["id"]
            for d in result["project"]["deliverables"]:
                assert d["artifact_id"], meta["id"]
                assert d["content"], meta["id"]
        except Exception as exc:  # pragma: no cover - diagnostic
            failures.append(f"{meta['id']}: {exc}")
    assert not failures, "\n".join(failures)


def test_reserved_method_17_rejected(service):
    with pytest.raises(ValueError, match="reserved"):
        service.generate(method="method_17", title="X", brief="test")


def test_unknown_method_rejected(service):
    with pytest.raises(ValueError, match="unknown"):
        service.generate(method="crypto_mining", title="X", brief="test")


def test_project_persists_across_instances(service, tmp_path):
    created = service.generate(
        method="website_builder",
        title="Corner Bakery Site",
        brief="A bakery website with online order form and opening hours.",
        audience="Local customers",
    )["project"]
    fresh = BusinessStudioService(
        artifacts=ArtifactManagerService(
            base_path=tmp_path / "artifacts",
            index_path=tmp_path / "artifact_index.json",
        ),
        store_path=str(tmp_path / "business" / "projects.json"),
    )
    loaded = fresh.get_project(created["project_id"])
    assert loaded["title"] == "Corner Bakery Site"
    assert loaded["status"] == "draft"
    assert any(d["name"] == "website.html" for d in loaded["deliverables"])


def test_approval_gate_requires_confirmation(service):
    project = service.generate(
        method="website_builder", title="Site", brief="brief text here"
    )["project"]
    with pytest.raises(ValueError, match="confirmed"):
        service.approve(project["project_id"], "publish", confirmed=False)
    with pytest.raises(ValueError, match="not an approval gate"):
        service.approve(project["project_id"], "delete_everything", confirmed=True)
    result = service.approve(project["project_id"], "publish", confirmed=True)
    assert result["success"] is True
    assert result["project"]["approved_actions"][0]["action"] == "publish"


def test_approval_does_not_publish_externally(service):
    project = service.generate(
        method="lead_gen", title="Prospecting", brief="Find accounting firms needing automation"
    )["project"]
    result = service.approve(project["project_id"], "send_outreach", confirmed=True)
    # Approval is recorded only; no external send is performed by this service.
    assert result["project"]["status"] == "draft"


def test_export_project_bundles_deliverables(service):
    project = service.generate(
        method="ghostwriting", title="Launch Post", brief="Announce our new booking tool"
    )["project"]
    result = service.export_project(project["project_id"])
    assert result["success"] is True
    assert result["export"]["artifact_id"]


def test_evaluator_triple_check(service):
    result = service.evaluate(
        "AI content and support automation for customers who buy scheduling software"
    )
    assert result["success"] is True
    assert set(result["triple_check"]) == {"existing_demand", "ai_advantage", "upfront_risk"}
    assert result["verdict"] in {"promising", "needs_validation"}
    assert "never guarantees" in result["disclaimer"].lower()


def test_avatar_real_person_requires_authorization(service):
    with pytest.raises(ValueError, match="authorization"):
        service.generate(
            method="avatar_creator",
            title="Celebrity Clone",
            brief="Create an avatar of a real celebrity for content",
        )
    ok = service.generate(
        method="avatar_creator",
        title="Fictional Guide",
        brief="Original cartoon guide character for a gardening channel",
        extra={"authorization_confirmed": True},
    )
    assert ok["success"] is True


def test_website_html_is_responsive_and_has_seo(service):
    project = service.generate(
        method="website_builder",
        title="Pet Grooming",
        brief="Mobile grooming service with booking contact form",
        audience="Pet owners",
    )["project"]
    html = next(d["content"] for d in project["deliverables"] if d["name"] == "website.html")
    assert "viewport" in html and "<form" in html and "meta name=\"description\"" in html
