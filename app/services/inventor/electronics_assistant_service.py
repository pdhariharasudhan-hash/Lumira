from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


class ElectronicsAssistantService:
    """Deterministic planning aid for the user's electronics and invention projects."""

    CATEGORIES = {"robotics", "microcontroller", "iot", "power", "pcb", "sensor", "audio", "other"}

    def create_plan(self, title: str, category: str, objective: str, components: list[str] | None = None) -> dict:
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 300:
            raise ValueError("title must contain 1 to 300 characters")
        if category not in self.CATEGORIES:
            raise ValueError("unsupported electronics category")
        if not isinstance(objective, str) or not objective.strip() or len(objective.strip()) > 5000:
            raise ValueError("objective must contain 1 to 5000 characters")
        components = components or []
        if not isinstance(components, list) or len(components) > 100 or any(not isinstance(item, str) or not item.strip() or len(item) > 200 for item in components):
            raise ValueError("components must contain at most 100 valid names")
        stages = ["define requirements", "research constraints", "select components", "design interfaces", "build prototype", "test and document"]
        return {
            "plan_id": str(uuid4()), "title": title.strip(), "category": category,
            "objective": objective.strip(), "components": [item.strip() for item in components],
            "stages": stages, "status": "planned", "created_at": datetime.now(UTC).isoformat(),
            "safety_note": "Validate voltage, current, thermal limits and manufacturer documentation before physical construction.",
        }

    def component_stock(self, components: list[str], inventory: dict[str, int]) -> list[dict]:
        """Count repeated parts, keeping part numbers and units case-sensitive."""
        from collections import Counter

        if not isinstance(inventory, dict) or len(inventory) > 100:
            raise ValueError("inventory must contain at most 100 distinct parts")
        stock = {}
        for name, count in inventory.items():
            if not isinstance(name, str) or not name.strip() or len(name) > 200:
                raise ValueError("invalid inventory part name")
            if type(count) is not int or not 0 <= count <= 1_000_000:
                raise ValueError("stock must be a whole number from 0 to 1000000")
            key = name.strip()
            if key in stock:
                raise ValueError("duplicate inventory part after trimming")
            stock[key] = count
        if not isinstance(components, list) or len(components) > 100 or any(
            not isinstance(part, str) or not part.strip() or len(part) > 200 for part in components
        ):
            raise ValueError("expected up to 100 nonblank component names")
        required = Counter(part.strip() for part in components)
        return [
            {"component": key, "required": qty, "available": stock.get(key, 0),
             "missing": max(0, qty - stock.get(key, 0))}
            for key, qty in required.items()
        ]

    def bom_template(self, components: list[str]) -> list[dict]:
        if not isinstance(components, list) or len(components) > 100:
            raise ValueError("components must contain at most 100 entries")
        return [{"component": item.strip(), "quantity": 1, "specification": "", "source": "", "status": "to_verify"} for item in components if isinstance(item, str) and item.strip()]
