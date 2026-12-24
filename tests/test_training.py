import os
import tempfile
import unittest
from unittest.mock import patch


class TrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        with patch.dict(os.environ, DATABASE_PATH=os.path.join(folder.name, "test.db")):
            from backend import app
            cls.api = app
            app.database.init_db()
            app.app.testing = True

    def setUp(self):
        self.client = self.api.app.test_client()

    def test_all_paths(self):
        def visit(steps, step, public, answers, choices):
            for choice in step["choices"]:
                self.assertIn({"id": choice["id"], "text": choice["text"]}, public["choices"])
                path = answers + [choice["id"]]
                graded = choices + [choice]
                feedback = self.client.post(url + "/feedback", json={"answers": path}).json
                self.assertEqual(feedback["safe"], choice["safe"])
                self.assertIn(choice["skill"], self.api.SKILLS)
                if isinstance(steps, list):
                    following = steps[len(path)] if len(path) < len(steps) else None
                else:
                    following = steps[choice["next"]] if choice.get("next") else None
                attempt = self.client.get(url).json["attempt"]
                result = self.client.post(url + "/score", json=dict(answers=path, attempt=attempt))
                if following:
                    self.assertEqual(result.status_code, 400)
                    visit(steps, following, feedback["step"], path, graded)
                else:
                    self.assertIsNone(feedback["step"])
                    self.assertEqual(result.json["score"], self.api.scoring.weighted_score(graded))

        self.assertEqual(len(self.api.SCENARIOS), 27)
        for key, case in self.api.SCENARIOS.items():
            url = "/api/scenario/" + key
            steps = case["steps"]
            first = steps["start"] if isinstance(steps, dict) else steps[0]
            visit(steps, first, self.client.get(url).json["step"], [], [])

    def test_isolation_progress_and_retry(self):
        def finance(client):
            return next(c for c in client.get("/api/categories").json if c["id"] == "finance")

        for tier in ("Beginner", "Advanced"):
            category = finance(self.client)
            self.assertEqual(category["difficulty"], tier)
            url = "/api/scenario/" + category["scenarioId"]
            steps = self.api.SCENARIOS[category["scenarioId"]]["steps"]
            answers = [next(c["id"] for c in step["choices"] if c["safe"]) for step in steps]
            payload = dict(answers=answers, attempt=self.client.get(url).json["attempt"])
            for _ in range(2):
                self.assertEqual(self.client.post(url + "/score", json=payload).json["score"], 100)
        self.assertEqual(finance(self.client)["difficulty"], "Expert")
        self.assertEqual(self.client.get("/api/summary").json["testsCompleted"], 2)
        history = self.client.get("/api/history").json
        self.assertEqual(history[0]["mode"], "Voice")
        self.assertEqual(history[0]["difficulty"], "Advanced")
        other = self.api.app.test_client()
        self.assertIsNone(finance(other)["lastScore"])
        self.assertEqual(other.get("/api/history").json, [])
        self.assertIsNone(other.get("/api/recommendation").json["skill"])
        self.assertTrue(all(s["score"] is None for s in other.get("/api/profile").json))

    def test_invalid_submissions(self):
        url = "/api/scenario/finance-adaptive-1"
        attempt = self.client.get(url).json["attempt"]
        for answers in ([], [{"safe": True}], ["bad"], ["c", "a"]):
            result = self.client.post(url + "/score", json=dict(attempt=attempt, answers=answers))
            self.assertEqual(result.status_code, 400)
        self.assertEqual(self.client.get("/api/history").json, [])

    def test_weighting_and_retest(self):
        grade = self.api.scoring.weighted_score
        self.assertEqual(grade([dict(skill="verification", safe=True),
                                dict(skill="decision", safe=False),
                                dict(skill="decision", safe=False)]), 67)
        url = "/api/scenario/finance-otp-1"
        for answers, change in [(["a", "b"], None), (["c", "a"], 100)]:
            attempt = self.client.get(url).json["attempt"]
            result = self.client.post(url + "/score", json=dict(attempt=attempt, answers=answers))
            self.assertEqual(result.json["change"], change)
        target = self.client.get("/api/recommendation").json
        self.assertIn(target["scenarioId"], self.api.SCENARIOS)
        self.assertEqual(self.client.get("/api/summary").json["coverage"], 1)
