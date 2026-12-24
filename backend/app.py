import os
import sys
import secrets
import re
from datetime import datetime, timezone

# Make sibling modules (database.py, scenarios.py) importable no matter how
# this file is loaded: `python app.py`, gunicorn, or a host that imports it
# as `backend.app`.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, g, jsonify, request, send_from_directory

import database
import scenarios
import scoring

# Static files (the web page, CSS, JS) live in public/. Vercel serves that
# folder from its CDN; locally and on other hosts, Flask serves it itself.
FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public")
)

# The frontend is served by this same app, so the page and the API share
# one address and no cross-origin (CORS) setup is needed.
app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")

database.init_db()

SKILLS = {
    "verification": "Verification",
    "credential": "Credential protection",
    "manipulation": "Manipulation detection",
    "pressure": "Pressure resistance",
    "redflag": "Red-flag recognition",
    "decision": "Safe decision-making",
    "reasoning": "Reasoning"
}

RECOMMENDATIONS = {
    "verification": (
        "Before acting on any unexpected message, verify through a "
        "channel you already trust \u2014 the bank's app, a number on "
        "your card, or a website you typed yourself."
    ),
    "credential": (
        "Never enter passwords, OTPs, or card details through a link "
        "someone sent you. Type the official website address yourself "
        "instead."
    ),
    "manipulation": (
        "Watch for scarcity, authority, and urgency language stacked "
        "together \u2014 that combination is a strong signal of "
        "manipulation, even if the sender looks legitimate."
    ),
    "pressure": (
        "When a message pushes you to act immediately, that urgency "
        "is the attack. Slow down and give yourself time before "
        "responding."
    ),
    "redflag": (
        "Practice pausing on small inconsistencies \u2014 shortened "
        "links, slightly-off sender names, unexpected requests \u2014 "
        "rather than dismissing them."
    ),
    "decision": (
        "After identifying a suspicious message, follow through: "
        "report it and delete it, rather than just ignoring it."
    ),
    "reasoning": (
        "Before replying to anything suspicious, ask what the sender "
        "gains from your response \u2014 even a simple reply can "
        "confirm your number or account is active."
    )
}


@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "storage": "temporary" if database.is_temporary() else "persistent"
    })


@app.before_request
def identify_learner():
    if not request.path.startswith("/api/"):
        return
    g.learner = request.cookies.get("hs_learner", "")
    if not re.fullmatch("[0-9a-f]{64}", g.learner):
        if request.method == "POST":
            return jsonify(error="Reload the page to start a session."), 409
        g.learner = secrets.token_hex(32)
        g.new_learner = True


@app.after_request
def protect_progress(response):
    if hasattr(g, "learner"):
        response.cache_control.no_store = True
        if g.get("new_learner"):
            response.set_cookie("hs_learner", g.learner, max_age=31536000,
                                httponly=True, samesite="Lax",
                                secure=request.is_secure or bool(os.getenv("VERCEL")))
    return response


def learner_categories(conn):
    return conn.execute("""
        SELECT c.id, c.name, c.sub, c.difficulty, t.score AS last_score, t.scenario_id
        FROM categories c LEFT JOIN test_results t ON t.id = (
            SELECT MAX(id) FROM test_results WHERE learner = ? AND category_id = c.id
        )
    """, (g.learner,)).fetchall()


@app.route("/api/summary")
def summary():
    conn = database.get_connection()
    categories = learner_categories(conn)
    tests_completed = conn.execute("SELECT COUNT(*) FROM test_results WHERE learner = ?", (g.learner,)).fetchone()[0]
    conn.close()

    scored = [c for c in categories if c["last_score"] is not None]

    if scored:
        readiness_score = round(sum(c["last_score"] for c in scored) / len(scored))
        weakest = min(scored, key=lambda c: c["last_score"])
        weak_skill = weakest["name"]
        _, next_difficulty = scenarios.pick_scenario_for_category(
            weakest["id"], weakest["last_score"], weakest["scenario_id"]
        )
        next_test = f'{weakest["name"]} \u00b7 {next_difficulty or weakest["difficulty"]}'

        level = scoring.level(readiness_score)
    else:
        readiness_score = None
        weak_skill = "Not enough data"
        next_test = "Take your first test"
        level = "Not assessed yet"

    return jsonify({
        "readinessScore": readiness_score,
        "readinessLevel": level,
        "weakSkill": weak_skill,
        "testsCompleted": tests_completed,
        "coverage": len(scored),
        "nextTest": next_test
    })


@app.route("/api/categories")
def categories():
    conn = database.get_connection()
    rows = learner_categories(conn)
    conn.close()

    data = []
    for row in rows:
        scenario_id, adaptive_difficulty = scenarios.pick_scenario_for_category(row["id"], row["last_score"], row["scenario_id"])
        data.append({
            "id": row["id"],
            "name": row["name"],
            "sub": row["sub"],
            "difficulty": adaptive_difficulty if adaptive_difficulty else row["difficulty"],
            "lastScore": row["last_score"],
            "scenarioId": scenario_id
        })

    return jsonify(data)


@app.route("/api/history")
def history():
    conn = database.get_connection()
    rows = conn.execute("""
        SELECT test_results.completed_at, test_results.score,
               categories.name AS category_name, test_results.scenario_id
        FROM test_results
        JOIN categories ON test_results.category_id = categories.id
        WHERE test_results.learner = ?
        ORDER BY test_results.id DESC
    """, (g.learner,)).fetchall()
    conn.close()

    data = [
        {
            "date": row["completed_at"][:10],
            "category": row["category_name"],
            "mode": SCENARIOS.get(row["scenario_id"], {}).get("mode", "text").title(),
            "difficulty": SCENARIOS.get(row["scenario_id"], {}).get("difficulty", "Unknown"),
            "score": row["score"]
        }
        for row in rows
    ]
    return jsonify(data)


@app.route("/api/profile")
def profile():
    conn = database.get_connection()
    rows = conn.execute("""
        SELECT skill_id, AVG(safe) * 100 AS pct
        FROM skill_results WHERE learner = ?
        GROUP BY skill_id
    """, (g.learner,)).fetchall()
    conn.close()

    scores_by_skill = {row["skill_id"]: round(row["pct"]) for row in rows}

    data = [
        {
            "id": skill_id,
            "name": skill_name,
            "weight": scoring.WEIGHTS[skill_id],
            "score": scores_by_skill.get(skill_id)
        }
        for skill_id, skill_name in SKILLS.items()
    ]
    return jsonify(data)


@app.route("/api/recommendation")
def recommendation():
    conn = database.get_connection()
    rows = conn.execute("""
        SELECT skill_id, AVG(safe) * 100 AS pct, COUNT(*) AS attempts
        FROM skill_results WHERE learner = ?
        GROUP BY skill_id
    """, (g.learner,)).fetchall()
    categories = learner_categories(conn)
    conn.close()
    if not rows:
        return jsonify(skill=None, skillName=None, scenarioId="finance-otp-1",
                       title="Finance assessment",
                       action="Start with a simulated bank message to establish your baseline.")

    weakest = min(rows, key=lambda r: (r["pct"], -scoring.WEIGHTS[r["skill_id"]]))
    skill = weakest["skill_id"]
    # Prefer the learner's current tier, then an earlier exercise if
    # none of the current tests offers practice in this skill.
    candidates = []
    for category in categories:
        tiers = list(scenarios.SCENARIOS_BY_CATEGORY[category["id"]].values())
        current, _ = scenarios.pick_scenario_for_category(
            category["id"], category["last_score"], category["scenario_id"])
        for distance, key in enumerate(reversed(tiers[:tiers.index(current) + 1])):
            steps = SCENARIOS[key]["steps"]
            if isinstance(steps, dict):
                steps = steps.values()
            if any(c["skill"] == skill for step in steps for c in step["choices"]):
                last = category["last_score"]
                candidates.append((distance, last if last is not None else -1, key))
    _, _, key = min(candidates)
    return jsonify(skill=skill, skillName=SKILLS[skill], action=RECOMMENDATIONS[skill],
                   scenarioId=key, title=SCENARIOS[key]["title"])


SCENARIOS = scenarios.get_scenarios()


def public_step(step):
    return {
        "message": step["message"],
        "choices": [{"id": c["id"], "text": c["text"]} for c in step["choices"]]
    }


@app.get("/api/scenario/<scenario_id>")
def scenario(scenario_id):
    case = SCENARIOS.get(scenario_id)
    if not case:
        return jsonify(error="Scenario not found"), 404
    steps = case["steps"]
    branching = isinstance(steps, dict)
    return jsonify(id=scenario_id, title=case["title"], mode=case.get("mode", "text"),
                   attempt=secrets.token_hex(16), total=None if branching else len(steps),
                   step=public_step(steps["start"] if branching else steps[0]))


def grade_path(steps, answers):
    branching = isinstance(steps, dict)
    step = steps["start"] if branching else steps[0]
    graded = []
    observations = []
    for index, answer in enumerate(answers):
        if step is None:
            raise ValueError
        choice = next((c for c in step["choices"] if c["id"] == answer), None)
        if choice is None:
            raise ValueError
        graded.append(choice)
        # A safe decision also resists each trap offered at this step.
        skills = {choice["skill"]}
        if choice["safe"]:
            skills.update(c["skill"] for c in step["choices"] if not c["safe"])
        observations.extend((skill, choice["safe"]) for skill in skills)
        if branching:
            step = steps.get(choice.get("next"))
        else:
            step = steps[index + 1] if index + 1 < len(steps) else None
    return graded, step, observations


@app.post("/api/scenario/<scenario_id>/<any(feedback,score):action>")
def score_scenario(scenario_id, action):
    case = SCENARIOS.get(scenario_id)
    if not case:
        return jsonify(error="Scenario not found"), 404
    payload = request.get_json(silent=True)
    answers = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(answers, list) or not 1 <= len(answers) <= len(case["steps"]):
        return jsonify(error="Invalid answers"), 400
    try:
        graded, step, observations = grade_path(case["steps"], answers)
    except ValueError:
        return jsonify(error="Invalid choice path"), 400

    if action == "feedback":
        return jsonify(safe=graded[-1]["safe"], feedback=graded[-1]["feedback"],
                       step=public_step(step) if step else None)

    attempt = payload.get("attempt")
    if step or not isinstance(attempt, str) or not re.fullmatch("[0-9a-f]{32}", attempt):
        return jsonify(error="Expected a complete attempt"), 400

    safe_count = sum(c["safe"] for c in graded)
    score = scoring.weighted_score(graded)
    now = datetime.now(timezone.utc).isoformat()
    conn = database.get_connection()
    try:
        with conn:
            inserted = conn.execute("""
                INSERT INTO test_results
                    (learner, attempt, category_id, scenario_id, score, completed_at)
                VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(learner, attempt) DO NOTHING
            """, (g.learner, attempt, case["category"], scenario_id, score, now))
            if inserted.rowcount:
                conn.executemany("""
                    INSERT INTO skill_results (learner, skill_id, safe, completed_at)
                    VALUES (?, ?, ?, ?)
                """, [(g.learner, skill, safe, now) for skill, safe in observations])
            else:
                saved = conn.execute("""
                    SELECT scenario_id, score FROM test_results WHERE learner=? AND attempt=?
                """, (g.learner, attempt)).fetchone()
                if saved["scenario_id"] != scenario_id or saved["score"] != score:
                    return jsonify(error="Attempt already completed"), 409
            previous = conn.execute("""
                SELECT score FROM test_results WHERE learner=? AND scenario_id=?
                AND id < (SELECT id FROM test_results WHERE learner=? AND attempt=?)
                ORDER BY id DESC LIMIT 1
            """, (g.learner, scenario_id, g.learner, attempt)).fetchone()
    finally:
        conn.close()
    return jsonify(score=score, safeCount=safe_count, total=len(graded),
                   level=scoring.level(score),
                   change=score - previous["score"] if previous else None)


if __name__ == "__main__":
    # Local development only. In production, gunicorn serves `app`.
    app.run(debug=True, host="127.0.0.1", port=5000)