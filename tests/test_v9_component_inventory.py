import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routes import electronics_assistant as route


class InventoryTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(route.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        gate = patch.object(route, "run_through_main_brain", return_value={"authorized": True})
        self.gate = gate.start()
        self.addCleanup(gate.stop)

    def post(self, **data):
        return self.client.post("/electronics/bom-template", json=data)

    def test_legacy(self):
        response = self.post(components=["LED", "LED"])
        self.assertEqual(set(response.json()), {"success", "items"})
        self.assertEqual(len(response.json()["items"]), 2)

    def test_stock(self):
        response = self.post(components=[" LED", "LED", "1m", "1M"],
                             inventory={"LED ": 1, "1M": 5, "other": 2})
        self.assertEqual(response.json()["stock"], [
            {"component": "LED", "required": 2, "available": 1, "missing": 1},
            {"component": "1m", "required": 1, "available": 0, "missing": 1},
            {"component": "1M", "required": 1, "available": 5, "missing": 0},
        ])

    def test_invalid(self):
        for item in [-1, 1.5, True, "1", 1000001]:
            self.assertEqual(self.post(inventory={"A": item}).status_code, 422)
        for inventory in [{" ": 1}, {"A": 1, " A": 2}, {str(i): 1 for i in range(101)}]:
            self.assertEqual(self.post(inventory=inventory).status_code, 422)
        self.assertEqual(self.post(components=[" "], inventory={}).status_code, 422)

    def test_empty_stock(self):
        self.assertEqual(self.post(components=["X"], inventory={}).json()["stock"][0]["missing"], 1)

    def test_permission(self):
        self.gate.return_value = {"authorized": False, "brain": {}}
        self.assertEqual(self.post(components=["X"], inventory={"X": 2}).status_code, 409)
