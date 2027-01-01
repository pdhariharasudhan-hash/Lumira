import pytest
from app.services.modes.ai_mode_service import AIModeService
from app.services.providers.provider_access_policy_service import ProviderAccessPolicyService
from app.services.multi_model.model_registry import ModelProfile, MultiModelRegistry
from app.services.multi_model.multi_model_orchestrator import MultiModelIntelligenceOrchestrator

class Worker:
    provider_scope = "local"
    def __init__(self,content): self.content=content
    def generate(self,**kwargs): return {"success":True,"content":self.content}

@pytest.fixture(autouse=True)
def isolated_mode(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

def setup_function(): MultiModelRegistry.clear()
def teardown_function(): MultiModelRegistry.clear()

def test_selects_best_deterministic_candidate():
    MultiModelRegistry.register(ModelProfile("a","local",frozenset({"reply"}),priority=1),Worker("short"))
    MultiModelRegistry.register(ModelProfile("b","local",frozenset({"reply"}),priority=2),Worker("Lumira robot project planning details "*20))
    result=MultiModelIntelligenceOrchestrator().run(prompt="Help with Lumira robot project",mode="compare")
    assert result["success"] is True
    assert result["selected_model"]=="b"

def test_offline_mode_filters_remote_workers():
    remote = Worker("remote answer")
    remote.provider_scope = "external"
    MultiModelRegistry.register(ModelProfile("remote","remote",frozenset({"reply"})),remote)
    MultiModelRegistry.register(ModelProfile("local","local",frozenset({"reply"})),Worker("local answer"))
    result=MultiModelIntelligenceOrchestrator().run(prompt="hello",mode="offline")
    assert result["success"] is True
    assert result["selected_model"]=="local"

def test_no_model_fails_explicitly():
    result=MultiModelIntelligenceOrchestrator().run(prompt="hello")
    assert result["success"] is False
    assert result["code"]=="no_model_available"


class CountingWorker(Worker):
    def __init__(self, response, scope='local'):
        self.response = response
        self.provider_scope = scope
        self.calls = 0
    def generate(self, **kwargs):
        self.calls += 1
        return self.response


def test_persisted_offline_mode_blocks_external_worker_even_with_local_label():
    AIModeService().set_cloud_enabled(True)
    AIModeService().set('offline')
    worker = CountingWorker({'success': True, 'content': 'unexpected'}, 'external')
    MultiModelRegistry.register(ModelProfile('mislabelled', 'local', frozenset({'reply'})), worker)
    result = MultiModelIntelligenceOrchestrator().run(prompt='hello', mode='smart')
    assert result['success'] is False
    assert result['candidates'][0]['code'] == 'external_provider_consent_required'
    assert worker.calls == 0


def test_unknown_scope_requires_explicit_cloud_consent():
    worker = CountingWorker({'success': True, 'content': 'unexpected'}, 'unknown')
    MultiModelRegistry.register(ModelProfile('unknown', 'local', frozenset({'reply'})), worker)
    result = MultiModelIntelligenceOrchestrator().run(prompt='hello')
    assert result['success'] is False
    assert worker.calls == 0


@pytest.mark.parametrize('response', [{'success': 'false', 'content': 'bad'}, {'content': 'missing success'}, {'success': True, 'content': 'x'*20001}, {'success': False, 'content': 'error body'}])
def test_malformed_provider_results_are_never_selected(response):
    worker = CountingWorker(response)
    MultiModelRegistry.register(ModelProfile('bad', 'local', frozenset({'reply'})), worker)
    result = MultiModelIntelligenceOrchestrator().run(prompt='hello')
    assert result['success'] is False
    assert 'content' not in result['candidates'][0]


def test_valid_local_candidate_survives_failed_provider():
    bad = CountingWorker({'success': False, 'content': 'error detail'})
    MultiModelRegistry.register(ModelProfile('bad', 'local', frozenset({'reply'})), bad)
    MultiModelRegistry.register(ModelProfile('good', 'local', frozenset({'reply'})), Worker('usable answer'))
    result = MultiModelIntelligenceOrchestrator().run(prompt='hello')
    assert result['success'] is True
    assert result['selected_model'] == 'good'
    assert result['selection']['candidate_count'] == 2


@pytest.mark.parametrize('context', [[], {'x': float('nan')}, {'x': 'a'*40001}])
def test_context_rejected_before_provider_invocation(context):
    worker = CountingWorker({'success': True, 'content': 'unexpected'})
    MultiModelRegistry.register(ModelProfile('local', 'local', frozenset({'reply'})), worker)
    with pytest.raises(ValueError):
        MultiModelIntelligenceOrchestrator().run(prompt='hello', context=context)
    assert worker.calls == 0


@pytest.mark.parametrize('profile', [ModelProfile('x', 'local', frozenset({'reply'}), enabled='false'), ModelProfile('x', 'local', frozenset({'reply'}), priority=True), ModelProfile('x', '', frozenset({'reply'})), ModelProfile('x', 'local', frozenset())])
def test_registry_rejects_malformed_profile(profile):
    with pytest.raises(ValueError):
        MultiModelRegistry.register(profile, Worker('unused'))
    assert MultiModelRegistry.list() == []
