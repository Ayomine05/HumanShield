import os
import tempfile
import unittest
from unittest.mock import patch


class TrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        env = patch.dict(os.environ, DATABASE_PATH=os.path.join(folder.name, "test.db"), VERCEL="")
        env.start()
        cls.addClassCleanup(env.stop)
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
                if "-case-" in key:
                    got, remaining, observed = self.api.grade_path(steps,path)
                    self.assertEqual(got[-1]["safe"],choice["safe"])
                    self.assertEqual(bool(remaining),bool(following))
                    if following:
                        visit(steps,following,feedback["step"],path,graded)
                    continue
                attempt = self.client.get(url+"?training=practice").json["attempt"]
                result = self.client.post(url + "/score", json=dict(answers=path, attempt=attempt))
                if following:
                    self.assertEqual(result.status_code, 400)
                    visit(steps, following, feedback["step"], path, graded)
                else:
                    self.assertIsNone(feedback["step"])
                    self.assertEqual(result.json["score"], self.api.scoring.weighted_score(graded))

        self.assertEqual(len(self.api.SCENARIOS), 135)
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
        self.assertEqual(finance(self.client)["difficulty"], "Advanced")
        self.assertEqual(self.client.get("/api/summary").json["testsCompleted"], 2)
        history = self.client.get("/api/history").json
        self.assertEqual(history[0]["mode"], self.api.SCENARIOS[category["scenarioId"]].get("mode","text").title())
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

    def post(self, path, **payload):
        return self.client.post("/api/"+path, json=payload, headers={"X-HumanShield":"1"})

    def complete(self, sid="finance-otp-1", mode="adaptive"):
        route="scenario/"+sid
        attempt=self.client.get("/api/"+route+"?training="+mode).json["attempt"]
        steps=self.api.SCENARIOS[sid]["steps"]
        answers=[next(c["id"] for c in step["choices"] if c["safe"]) for step in steps]
        result=self.post(route+"/score",attempt=attempt,answers=answers)
        self.assertEqual(result.json["score"],100)

    def register(self, email, migrate=False):
        self.client.get("/api/summary")
        password="isolated-test-phrase"
        result=self.post("account/register", email=email, name="Test Learner",
                         password=password,confirm=password,importGuest=migrate)
        self.assertEqual(result.status_code,200,result.json)
        return password

    def test_guest_import_and_account_session(self):
        self.complete()
        previous=self.client.get_cookie("hs_learner").value
        email="import@example.test"
        password=self.register(email,True)
        self.assertEqual(len(self.client.get("/api/history").json),1)
        other=self.api.app.test_client()
        other.set_cookie("hs_learner",previous)
        self.assertEqual(other.get("/api/history").json,[])
        with self.api.database.get_connection() as db:
            row=db.execute("SELECT password,learner FROM accounts WHERE email=?",(email,)).fetchone()
            self.assertNotEqual(row["password"],password)
            self.assertTrue(self.api.accounts.check_password_hash(row["password"],password))
            other.set_cookie("hs_learner",row["learner"])
            self.assertEqual(other.get("/api/history").json,[])
        db.close()
        self.assertEqual(self.post("account/logout").status_code,200)
        self.assertEqual(self.client.get("/api/history").json,[])
        self.assertEqual(self.post("account/login",email=email,password="wrong").status_code,401)
        self.assertEqual(self.post("account/login",email=email,password=password).status_code,200)
        self.assertEqual(len(self.client.get("/api/history").json),1)
        self.assertEqual(self.post("account/password",current=password,password=password+"2",confirm=password+"2").status_code,200)
        self.assertEqual(self.post("account/delete",current=password+"2").status_code,200)
        self.assertFalse(self.client.get("/api/summary").json["account"]["signedIn"])

    def test_practice_isolation_and_certificate(self):
        self.complete()
        self.register("practice@example.test")
        self.assertEqual(self.client.get("/api/history").json,[])
        self.complete(mode="practice")
        self.assertIsNone(self.client.get("/api/summary").json["readinessScore"])
        self.assertTrue(all(p["score"] is None for p in self.client.get("/api/profile").json))
        for sid in ["education-case-1","finance-case-1","work-case-1"]:
            self.assertEqual(self.client.get("/api/summary").json["certificates"],[])
            self.complete(sid)
        self.api.database.init_db()
        summary=self.client.get("/api/summary").json
        self.assertEqual(summary["certificates"][0]["title"],"Foundation")
        self.assertIn("First Steps",[b["title"] for b in summary["awards"]])
        self.assertEqual(summary["testsCompleted"],3)
        self.assertEqual(len(self.client.get("/api/history").json),4)
        other=self.api.app.test_client()
        self.assertEqual(other.get("/api/summary").json["certificates"],[])
        self.assertEqual(other.get("/api/history").json,[])

    def test_auth_guards(self):
        self.client.get("/api/summary")
        self.assertEqual(self.post("account/profile",name="Someone").status_code,401)
        self.assertEqual(self.client.post("/api/account/login",json={}).status_code,403)
        for _ in range(9):
            result=self.post("account/login",email="limit@example.test",password="wrong")
        self.assertEqual(result.status_code,429)

    def test_selection_and_call_states(self):
        lib=self.api.library
        self.assertEqual([lib.difficulty(n) for n in (None,49,50,74,75,100)],
                         ["Beginner","Beginner","Intermediate","Intermediate","Advanced","Advanced"])
        for category in self.client.get("/api/categories").json:
            for tier in lib.LEVELS:
                self.assertEqual(sum(o["difficulty"]==tier for o in category["options"]),5)
        pool=[{"id":k,"steps":[]} for k in ["old","new"]]
        self.assertEqual(lib.choose(pool,{"old":1})["id"],"new")
        url="/api/scenario/finance-adaptive-1"
        attempt=self.client.get(url+"?training=practice").json["attempt"]
        self.assertEqual(self.post("call",state="declined",attempt=attempt).status_code,200)
        self.assertEqual(self.post("call",state="accepted",attempt=attempt).status_code,409)
        self.assertEqual(self.post("scenario/finance-adaptive-1/score",attempt=attempt,answers=["c"]).status_code,409)
        self.assertEqual(self.client.get("/api/history").json,[])
