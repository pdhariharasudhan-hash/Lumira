import unittest
from unittest.mock import patch

from app.services.creator.v11_game import Brief, Garage, Save, Track, design


class GameDesignTests(unittest.TestCase):
    def test_followup(self):
        original = design(Brief(instruction="Night city race with a blue car, 900 m, seed 42"))
        result = design(Brief(instruction="add rain and remove traffic", base=original["track"]))
        self.assertEqual(result["track"], dict(original["track"], weather="rain", traffic=False))
        self.assertEqual(result["track"]["distance"], 900)
        self.assertEqual(result["track"]["world"], "city")
        self.assertEqual(result["track"]["seed"], 42)
        self.assertEqual(len(result["options"]), 6)

    def test_rejections(self):
        for text in ("3D open world race", "race 5 meters", "upload files", "seed 0", " "):
            with self.assertRaises(ValueError):
                design(Brief(instruction=text))
        for config in ({"car":"<script>"},{"distance":True},{"code":"bad"},{"traffic":1}):
            with self.assertRaises(ValueError):
                Track(**config)

    def test_offline_does_not_use_model(self):
        with patch("app.services.creator.v11_game.local_design") as chat:
            self.assertEqual(design(Brief(instruction="Snowy forest"))["track"]["weather"],"snow")
            chat.assert_not_called()

    def test_opt_in(self):
        with patch("app.services.creator.v11_game.local_design",return_value=Track(car="mint")) as chat:
            self.assertEqual(design(Brief(instruction="change paint",use_model=True))["track"]["car"],"mint")
            chat.assert_called_once()

    def test_history(self):
        class Store:
            data = {"version":1,"items":[]}
            def read(self, default): return self.data
            def update(self, fn, default): return fn(self.data)
        g = Garage(Store())
        with self.assertRaises(ValueError):
            g.save(Save(name="Run",track=Track(),confirmed=False))
        a = g.save(Save(name="Run",track=Track(),confirmed=True))
        g.save(Save(name="Run",track=Track(weather="rain"),confirmed=True,parent=a["id"]))
        self.assertEqual(g.list()[1]["parent"],a["id"])
        self.assertEqual(g.list()[0]["track"]["weather"],"clear")
        with self.assertRaises(ValueError):
            g.save(Save(name="Run",track=Track(),confirmed=True,parent="0"*32))
        self.assertEqual(len(g.list()),2)
