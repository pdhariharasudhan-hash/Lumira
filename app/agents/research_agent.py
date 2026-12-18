import re

from app.agents.base_agent import BaseAgent
from app.services.research.research_capability_service import ResearchCapabilityService


class ResearchAgent(BaseAgent):
    """Route research requests to the matching bounded local or provider capability."""

    _ROUTES = (
        (("knowledge extraction", "extract knowledge", "extract facts"), "knowledge_extraction"),
        (("evidence gathering", "gather evidence", "evidence for"), "evidence_gathering"),
        (("research summary", "summarize research", "summarise research"), "research_summaries"),
        (("compare", "comparison", "versus", "vs"), "comparison"),
        (("market research", "market analysis", "industry research"), "market_research"),
        (("technical research", "technical investigation", "engineering research"), "technical_research"),
        (("document research", "search documents", "find in documents"), "document_research"),
        (
            (
                "search my memory",
                "find in my memory",
                "in my memory",
                "in my notes",
                "in my documents",
                "in my files",
                "in my workspace",
                "in my project files",
                "search my notes",
                "find in my notes",
                "search my documents",
                "find in my documents",
                "search my files",
                "find in my files",
                "search my workspace",
                "find in my workspace",
                "search my project files",
                "find in my project files",
                "from my notes",
                "from my documents",
                "from my files",
                "from my workspace",
                "from my memory",
                "in my knowledge base",
                "saved files",
                "local documents",
                "local notes",
                "workspace documents",
                "project files",
            ),
            "knowledge_retrieval",
        ),
    )

    def __init__(self, research: ResearchCapabilityService | None = None):
        super().__init__(
            name="research_agent",
            description="Research tasks across local knowledge and configured research providers",
            capabilities=[
                "research",
                "web_research",
                "document_research",
                "knowledge_retrieval",
                "technical_research",
                "market_research",
                "comparison",
                "evidence_gathering",
                "research_summaries",
                "knowledge_extraction",
            ],
        )
        self.research = research or ResearchCapabilityService()

    @staticmethod
    def _select_route(task: str) -> str:
        normalized = " " + " ".join(re.findall(r"[a-z0-9]+", task.casefold())) + " "
        for phrases, route in ResearchAgent._ROUTES:
            for phrase in phrases:
                # Match complete phrases so words such as "vs" or "compare"
                # do not accidentally match inside unrelated words.
                if f" {phrase} " in normalized:
                    return route
        return "web_research"

    MAX_TASK_LENGTH = 10_000

    def execute(self, task: str):
        if (
            not isinstance(task, str)
            or not task.strip()
            or len(task.strip()) > self.MAX_TASK_LENGTH
        ):
            return {
                "success": False,
                "status": "rejected",
                "code": "invalid_research_request",
                "message": "Research task must contain 1 to 10000 characters.",
            }

        task = task.strip()
        route = self._select_route(task)
        capability = getattr(self.research, route, None)
        if not callable(capability):
            return {
                "success": False,
                "status": "unavailable",
                "code": "research_capability_unavailable",
                "research_type": route,
                "message": "The selected research capability is not available.",
                "task": task,
            }

        try:
            result = capability(task)
        except Exception:
            # Keep provider paths, credentials and exception details out of
            # user-visible research responses and agent activity feeds.
            return {
                "success": False,
                "status": "failed",
                "code": "research_execution_failed",
                "research_type": route,
                "message": "The selected research capability failed before returning a result.",
                "task": task,
            }

        if not isinstance(result, dict):
            return {
                "success": False,
                "status": "failed",
                "code": "invalid_research_result",
                "research_type": route,
                "message": "Research capability returned an invalid result.",
            }
        return {
            **result,
            "research_type": result.get("research_type", route),
            "task": task,
        }
