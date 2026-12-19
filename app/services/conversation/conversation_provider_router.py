from __future__ import annotations

from app.services.modes.ai_mode_service import AIModeService
from app.services.providers.ollama_chat_provider import OllamaChatProvider
from app.services.providers.openai_compatible_chat_provider import OpenAICompatibleChatProvider
from app.services.providers.provider_access_policy_service import ProviderAccessDenied, ProviderAccessPolicyService
from app.services.resources.local_inference_gate import LocalInferenceDeferred
from app.services.resources.resource_budget_service import ResourceBudgetService


class ConversationProviderUnavailable(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.user_message = message


class ConversationProviderRouter:
    """Apply the persisted local/cloud policy to normal assistant conversations."""

    def __init__(
        self,
        *,
        mode_service=None,
        local_provider_factory=None,
        cloud_provider_factory=None,
        provider_policy=None,
    ):
        self.mode_service = mode_service or AIModeService()
        self.local_provider_factory = local_provider_factory or self._configured_local
        self.cloud_provider_factory = cloud_provider_factory or OpenAICompatibleChatProvider
        self.provider_policy = provider_policy or ProviderAccessPolicyService(self.mode_service)

    @staticmethod
    def _configured_local():
        from app.services.personal.v9_model_selection import Selection,FixedLocalChat
        try:data=Selection().current()
        except (ValueError,OSError):
            raise ConversationProviderUnavailable("local_selection_invalid","Review the local model selection before continuing.") from None
        return OllamaChatProvider() if data["provider"] is None else FixedLocalChat(data["provider"],data["model"])

    @staticmethod
    def _local_unavailable_message(provider=None) -> str:
        """Return an actionable local-provider status without exposing internals."""
        health = getattr(provider, "health", None)
        if callable(health):
            try:
                status = health()
            except Exception:
                status = None
            if isinstance(status, dict):
                if status.get("reachable") is False:
                    return (
                        "The local Ollama server is not reachable at 127.0.0.1:11434. "
                        "Lumira Desktop attempts to start its managed Ollama server when it launches. "
                        "Restart Lumira and check its startup log if the server still does not appear."
                    )
                if status.get("reachable") is True and status.get("model_available") is False:
                    model = status.get("model")
                    model_label = str(model)[:160] if isinstance(model, str) else "the configured chat model"
                    return (
                        "Ollama is running, but the configured model " + model_label +
                        " is not installed. Install that model in Ollama or select an installed model "
                        "in Lumira's local model settings. Lumira does not download models automatically."
                    )

        selected_provider = getattr(provider, "provider", None)
        selected_model = getattr(provider, "model", None)
        if selected_provider in {"ollama", "lm_studio"} and isinstance(selected_model, str):
            try:
                from app.services.personal.v9_local_readiness import model_readiness
                readiness = model_readiness(selected_provider, selected_model)
                if readiness.get("model_listed") is False:
                    label = "Ollama" if selected_provider == "ollama" else "LM Studio"
                    return (
                        label + " is not reachable with the selected model " + selected_model[:160] +
                        ". Check that the local server is running and that the model is installed. "
                        "Lumira will not silently switch to a cloud provider."
                    )
            except Exception:
                pass

        return (
            "The configured local model did not produce a response. Check local provider health, "
            "the selected model and available system memory. Cloud use remains disabled unless you "
            "explicitly enable it in Lumira settings."
        )

    @staticmethod
    def _local_inference_deferred_message(error: LocalInferenceDeferred) -> str:
        reason = str(error).lower()
        if "paused by the user" in reason:
            return "Local AI inference is paused in Lumira's resource controls. Resume local inference in settings to continue."
        if "another local model request" in reason:
            return "Another local model request is already running. Wait for it to finish, then retry your message."

        try:
            snapshot = ResourceBudgetService().snapshot()
            pressure = snapshot.get("resource_pressure")
            memory = snapshot.get("memory", {})
            available = memory.get("available_gib") if isinstance(memory, dict) else None
            if pressure in {"critical", "constrained"}:
                if isinstance(available, (int, float)):
                    return (
                        "Lumira found the local model, but is temporarily protecting Windows from memory exhaustion. "
                        "Only " + str(round(available, 2)) + " GiB of RAM is currently available and memory pressure is "
                        + str(pressure) + ". Close unused applications or choose a smaller local model, then retry. "
                        "Lumira did not send your message to a cloud provider."
                    )
                return (
                    "Lumira found the local model, but is protecting Windows because system memory pressure is "
                    + str(pressure) + ". Free some memory or choose a smaller local model, then retry. "
                    "No cloud provider was used."
                )
        except Exception:
            pass

        return (
            "Local inference was deferred by Lumira's safety/resource controls. Check available RAM and local inference "
            "settings, then retry. No cloud provider was used."
        )

    def chat(self, message: str, history=None, context: str | None = None) -> str:
        try:
            policy = self.mode_service.get()
        except ValueError:
            raise ConversationProviderUnavailable("provider_policy_invalid", "Provider access is blocked because AI mode settings are invalid.") from None
        except Exception:
            raise ConversationProviderUnavailable("provider_policy_unavailable", "Provider access is blocked because AI mode settings could not be read safely.") from None
        mode = policy["mode"]
        cloud_enabled = policy["cloud_enabled"]

        if mode == "cloud":
            if not cloud_enabled:
                raise ConversationProviderUnavailable(
                    "cloud_consent_required",
                    "Cloud mode is selected, but cloud providers are disabled. Enable cloud use explicitly in Lumira settings first.",
                )
            return self._validated_chat(self._cloud_chat(message, history, context))

        local_provider = None
        try:
            local_provider = self.local_provider_factory()
            self.provider_policy.authorize(local_provider, "chat")
            return self._validated_chat(self._provider_chat(local_provider, message, history, context))
        except ProviderAccessDenied as error:
            raise ConversationProviderUnavailable(error.code, error.user_message) from None
        except ConversationProviderUnavailable:
            raise
        except LocalInferenceDeferred as error:
            raise ConversationProviderUnavailable(
                "local_inference_deferred",
                self._local_inference_deferred_message(error),
            ) from None
        except Exception:
            if mode == "hybrid" and cloud_enabled:
                return self._validated_chat(self._cloud_chat(message, history, context))
            raise ConversationProviderUnavailable(
                "local_provider_unavailable",
                self._local_unavailable_message(local_provider),
            ) from None

    @staticmethod
    def _provider_chat(provider, message: str, history=None, context: str | None = None) -> str:
        kwargs = {"history": history}
        if isinstance(context, str) and context.strip():
            kwargs["context"] = context
        return provider.chat(message, **kwargs)

    @staticmethod
    def _validated_chat(response) -> str:
        if not isinstance(response, str) or not response.strip():
            raise ConversationProviderUnavailable(
                "provider_invalid_response",
                "The configured chat provider returned no usable text response.",
            )
        return response.strip()

    def _cloud_chat(self, message: str, history=None, context: str | None = None) -> str:
        try:
            provider = self.cloud_provider_factory()
            self.provider_policy.authorize(provider, "cloud chat")
            return self._validated_chat(self._provider_chat(provider, message, history, context))
        except ProviderAccessDenied as error:
            raise ConversationProviderUnavailable(error.code, error.user_message) from None
        except ConversationProviderUnavailable:
            raise
        except Exception:
            raise ConversationProviderUnavailable(
                "cloud_provider_unavailable",
                "Cloud use is enabled, but the configured cloud chat provider is unavailable. Check its endpoint, model and credentials.",
            ) from None
