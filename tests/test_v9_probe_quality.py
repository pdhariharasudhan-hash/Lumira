import unittest
from unittest.mock import patch, Mock

from app.services.personal import v9_model_probe as probe
from app.services.personal.v9_usage_history import Usage


class ProbeQualityTests(unittest.TestCase):
    def run_probe(self, text, finish="stop", **message):
        reply = {"choices": [{"message": {"content": text, **message}, "finish_reason": finish}]}
        with patch.object(probe.ProviderAccessPolicyService, "authorize"), \
             patch.object(probe.ResourceBudgetService, "execution_guidance", return_value={}), \
             patch.object(probe, "model_readiness", return_value={"model_listed": True}), \
             patch.object(probe.LocalInferenceGate, "run", side_effect=lambda op, name, fn: fn()), \
             patch.object(probe, "_request", return_value=reply):
            return probe.probe("ollama", "fixture")

    def test_expected_reply(self):
        for text in ["ready", " Ready. ", "READY"]:
            self.assertTrue(self.run_probe(text)["inference_verified"])

    def test_reject_unexpected_content(self):
        for response in [self.run_probe("secret reply"), self.run_probe("not ready"),
                         self.run_probe("ready", "length"), self.run_probe("ready", role="user"),
                         self.run_probe("ready", refusal="refused")]:
            self.assertFalse(response["inference_verified"])
            self.assertEqual(response["status"], "unexpected_probe_reply")
            self.assertNotIn("secret reply", str(response))

    def test_bad_content(self):
        for content in [None, "", [], 1]:
            self.assertFalse(self.run_probe(content)["inference_verified"])

    def test_separate_providers(self):
        rows = [{"provider": provider, "status": status, "duration_ms": ms,
                 "usage": {"total_tokens": count}, "at": "2026-01-01T00:00:00+00:00"}
                for provider, status, ms, count in [
                    ("ollama", "responded", 4, 0), ("ollama", "responded", 10, 2),
                    ("ollama", "unexpected_probe_reply", 1000, 900),
                    ("lm_studio", "busy", None, 1)]]
        history = Usage.__new__(Usage)
        history.store = Mock()
        history.store.read.return_value = {"schema_version": 1, "items": rows}
        with patch("app.services.personal.v9_usage_history.LocalInferenceGate.status",
                   return_value=dict(active=False, sample_count=0, outcome_counts={}, median_completed_ms=None)):
            report = history.review()
        self.assertEqual(report["median_probe_ms"], 7)
        self.assertEqual(report["tokens"]["total_tokens"], {"sum": 2, "samples": 2})
        self.assertEqual(report["by_provider"]["ollama"]["unexpected_replies"], 1)
        self.assertIsNone(report["by_provider"]["lm_studio"]["median_probe_ms"])
        self.assertEqual(report["by_provider"]["lm_studio"]["responded"], 0)

    def test_empty_history(self):
        stats = Usage.summarize([])
        self.assertEqual(stats["timed_responses"], 0)
        self.assertIsNone(stats["tokens"]["total_tokens"]["sum"])
