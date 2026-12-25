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
import accounts
import library
import time
import json
from contextlib import closing
from collections import Counter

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


app.register_blueprint(accounts.auth)
app.before_request(accounts.identify)
app.config['MAX_CONTENT_LENGTH'] = 32768


@app.after_request
def protect_progress(response):
    response.headers["X-Frame-Options"]="DENY"
    response.headers["X-Content-Type-Options"]="nosniff"
    if g.get("expired"):
        response.delete_cookie("hs_session")
    if hasattr(g, "learner"):
        response.cache_control.no_store = True
        if g.get("new_learner"):
            response.set_cookie("hs_learner", g.learner, max_age=31536000,
                                httponly=True, samesite="Lax",
                                secure=accounts.secure())
    return response


def learner_categories(conn):
    return conn.execute("""
        SELECT c.id, c.name, c.sub, c.difficulty, t.score AS last_score, t.scenario_id
        FROM categories c LEFT JOIN test_results t ON t.id = (
            SELECT MAX(id) FROM test_results WHERE learner = ? AND training='adaptive' AND category_id = c.id
        )
    """, (g.learner,)).fetchall()


@app.route("/api/summary")
def summary():
    conn = database.get_connection()
    categories = learner_categories(conn)
    tests_completed = conn.execute("SELECT COUNT(*) FROM test_results WHERE training='adaptive' AND learner = ?", (g.learner,)).fetchone()[0]
    conn.close()

    scored = [c for c in categories if c["last_score"] is not None]

    if scored:
        readiness_score = round(sum(c["last_score"] for c in scored) / len(scored))
        weakest = min(scored, key=lambda c: c["last_score"])
        weak_skill = weakest["name"]
        next_difficulty = library.difficulty(weakest["last_score"])
        next_test = f'{weakest["name"]} \u00b7 {next_difficulty or weakest["difficulty"]}'

        level = scoring.level(readiness_score)
    else:
        readiness_score = None
        weak_skill = "Not enough data"
        next_test = "Take your first test"
        level = "Not assessed yet"

    return jsonify({
        "account": accounts.public_account(),
        **extras(),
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
    results = formal(conn)
    weak = weak_skill(conn)
    conn.close()

    data = []
    for row in rows:
        past=[r for r in results if r["category_id"]==row["id"]]
        options=[dict(id=k,title=c["title"],difficulty=c["difficulty"],voice=c.get("mode")=="voice")
                 for k,c in SCENARIOS.items() if c["category"]==row["id"]]
        selected=select_case(row,past,weak)
        scenario_id, adaptive_difficulty=selected["id"],selected["difficulty"]
        data.append({
            "id": row["id"],
            "name": row["name"],
            "sub": row["sub"],
            "difficulty": adaptive_difficulty if adaptive_difficulty else row["difficulty"],
            "lastScore": row["last_score"],
            "completed":len({r["scenario_id"] for r in past}),
            "best":max((r["score"] for r in past),default=None),
            "options":options,
            "scenarioId": scenario_id
        })

    return jsonify(data)


@app.route("/api/history")
def history():
    conn = database.get_connection()
    rows = conn.execute("""
        SELECT test_results.*,
               categories.name AS category_name, test_results.scenario_id
        FROM test_results
        JOIN categories ON test_results.category_id = categories.id
        WHERE test_results.learner = ?
        ORDER BY test_results.id DESC
    """, (g.learner,)).fetchall()
    conn.close()

    data = [
        {
            "id":row["id"], "training":row["training"],"scenarioId":row["scenario_id"],
            "title":SCENARIOS[row["scenario_id"]]["title"],
            "report":json.loads(row["report"]) if row["report"] else None,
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
    with closing(database.get_connection()) as db:
        return jsonify(plan(db))


SCENARIOS = library.expand(scenarios.get_scenarios())


def owned(db,sql,args=()):
    return [dict(r) for r in db.execute(sql,(g.learner,*args))]


def extras():
    with closing(database.get_connection()) as db:
        return dict(awards=owned(db,"SELECT title,earned FROM awards WHERE learner=? ORDER BY earned DESC"),
            certificates=owned(db,"SELECT title,issued,score,serial,name FROM certificates WHERE learner=?"),
            calls=owned(db,"SELECT state,created FROM runs WHERE learner=? AND state IN ('declined','accepted','ended') ORDER BY created DESC LIMIT 10"),
            notices=owned(db,"SELECT message,seen FROM notices WHERE learner=? ORDER BY id DESC LIMIT 30"))


def formal(db):
    return owned(db,"SELECT category_id,scenario_id,score,completed_at FROM test_results WHERE learner=? AND training='adaptive' ORDER BY id DESC")


def stats(db):
    return owned(db,"SELECT skill_id,AVG(safe)*100 pct,COUNT(*) n,SUM(safe) hits FROM skill_results WHERE learner=? GROUP BY skill_id")


def weak_skill(db):
    rows=stats(db)
    return min(rows,key=lambda r:(r["pct"],-scoring.WEIGHTS[r["skill_id"]])) if rows else None


def select_case(row,past,weak,focus=False):
    level=library.difficulty(row["last_score"])
    pool=[c for c in SCENARIOS.values() if c["category"]==row["id"] and c["difficulty"]==level]
    challenge=(row["last_score"] or 0)>=90 and SCENARIOS[row["scenario_id"]]["difficulty"]=="Advanced"
    return library.choose(pool,Counter(r["scenario_id"] for r in past),weak and weak["skill_id"],challenge,focus)


def plan(db):
    weak=weak_skill(db)
    if not weak:
        return dict(skill=None,skillName=None,scenarioId="finance-otp-1",title="Finance assessment",
                    action="Start with a simulated bank message to establish your baseline.")
    key=weak["skill_id"]
    results=formal(db)
    cases=[select_case(row,results,weak,True) for row in learner_categories(db)]
    candidate=library.choose(cases,Counter(r["scenario_id"] for r in results),key,focus=True)
    return dict(skill=key,skillName=SKILLS[key],scenarioId=candidate["id"],title=candidate["title"],
                score=round(weak["pct"]),action=RECOMMENDATIONS[key])


@app.post("/api/notices")
def notices():
    with closing(database.get_connection()) as db,db:
        op="DELETE FROM notices" if request.json=={"clear":True} else "UPDATE notices SET seen=1"
        db.execute(op+" WHERE learner=?",(g.learner,))
    return jsonify(ok=True)


@app.post("/api/call")
def call():
    body=request.get_json(silent=True)
    if not isinstance(body,dict) or not isinstance(body.get("attempt"),str) or body.get("state") not in ("accepted","declined","ended"):
        return jsonify(error="Invalid call"),400
    with closing(database.get_connection()) as db,db:
        run=owned(db,"SELECT * FROM runs WHERE learner=? AND attempt=?",(body["attempt"],))
        if not run or SCENARIOS[run[0]["scenario"]].get("mode")!="voice":
            return jsonify(error="Call unavailable"),404
        before="accepted" if body["state"]=="ended" else "open"
        if not db.execute("UPDATE runs SET state=? WHERE attempt=? AND state=?",
                          (body["state"],body["attempt"],before)).rowcount:
            return jsonify(error="Call already handled"),409
    return jsonify(ok=True)


def notify(db,message):
    db.execute("INSERT INTO notices(learner,message) VALUES(?,?)",(g.learner,message))


def rewards(db,now):
    results=formal(db)
    scores=[r["last_score"] for r in learner_categories(db) if r["last_score"] is not None]
    score=round(sum(scores)/len(scores))
    observed={s["skill_id"]:s for s in stats(db)}
    def strong(k):
        return k in observed and observed[k]["n"]>=3 and observed[k]["pct"]>=80
    badges={"First Steps":True,"Verification Champion":strong("verification"),
            "Pressure Resistant":strong("pressure"),"Threat Spotter":observed.get("manipulation",{}).get("hits",0)>=3,
            "Consistent Learner":len({r["completed_at"][:10] for r in results})>=3,
            "HumanShield Advanced":len(scores)==9 and score>=90}
    for name,qualified in badges.items():
        if qualified and db.execute("INSERT OR IGNORE INTO awards VALUES(?,?,?)",(g.learner,name,now)).rowcount:
            notify(db,"Achievement unlocked: "+name)
    if g.account:
        for count,threshold,name in [(3,60,"Foundation"),(6,75,"Awareness"),(9,90,"Security Ready")]:
            if len(scores)>=count and score>=threshold:
                if db.execute("INSERT OR IGNORE INTO certificates VALUES(?,?,?,?,?,?)",
                    (g.learner,name,now,score,secrets.token_hex(12),g.account["name"])).rowcount:
                    notify(db,"Certificate earned: "+name)


def public_step(step):
    return {
        "message": step["message"],
        "choices": [{"id": c["id"], "text": c["text"]} for c in secrets.SystemRandom().sample(step["choices"],len(step["choices"]))]
    }


@app.get("/api/scenario/<scenario_id>")
def scenario(scenario_id):
    case = SCENARIOS.get(scenario_id)
    if not case:
        return jsonify(error="Scenario not found"), 404
    training=request.args.get("training","adaptive")
    if training not in ("adaptive","practice"):
        return jsonify(error="Invalid training mode"),400
    attempt=secrets.token_hex(16)
    with closing(database.get_connection()) as db,db:
        db.execute("DELETE FROM runs WHERE state='open' AND created<?",(time.time()-86400,))
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?)",
                   (attempt,g.learner,scenario_id,training,"open",int(time.time())))
        name=db.execute("SELECT name FROM categories WHERE id=?",(case["category"],)).fetchone()[0]
    steps = case["steps"]
    branching = isinstance(steps, dict)
    return jsonify(id=scenario_id, title=case["title"], mode=case.get("mode", "text"),
                   attempt=attempt, category=name,difficulty=case["difficulty"],training=training,total=None if branching else len(steps),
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
        safest=next(c for c in step["choices"] if c["safe"])
        graded.append(dict(choice,message=step["message"],safest=safest["text"]))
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
    with closing(database.get_connection()) as db,db:
        db.execute("BEGIN IMMEDIATE")
        runs=owned(db,"SELECT * FROM runs WHERE learner=? AND attempt=? AND scenario=?",(attempt,scenario_id))
        if not runs or runs[0]["state"] in ("declined","ended"):
            return jsonify(error="Attempt unavailable"),409
        training=runs[0]["training"]
        old=owned(db,"SELECT id,report FROM test_results WHERE learner=? AND attempt=?",(attempt,))
        if old:
            if json.loads(old[0]["report"])["answers"]!=answers:
                return jsonify(error="Already submitted"),409
            result_id=old[0]["id"]
        else:
            result_id=db.execute("""INSERT INTO test_results
                (learner,attempt,category_id,scenario_id,score,completed_at,training)
                VALUES(?,?,?,?,?,?,?)""",(g.learner,attempt,case["category"],scenario_id,score,now,training)).lastrowid
            if training=="adaptive":
                db.executemany("INSERT INTO skill_results(learner,skill_id,safe,completed_at) VALUES(?,?,?,?)",
                               [(g.learner,k,v,now) for k,v in observations])
                rewards(db,now)
            db.execute("UPDATE runs SET state='completed' WHERE attempt=?",(attempt,))
            by_skill={k:[] for k,_ in observations}
            for k,v in observations:
                by_skill[k].append(v)
            recommendation=plan(db)
            if training=="practice":
                risky=next((c for c in graded if not c["safe"]),None)
                k=(risky or graded[-1])["skill"]
                recommendation=dict(skillName=SKILLS[k],action=RECOMMENDATIONS[k],scenarioId=scenario_id)
            report=dict(verified=any(c["safe"] and c["skill"]=="verification" for c in graded),
                        pressure=[c["safe"] for c in graded if c["skill"]=="pressure"],
                        answers=answers,decisions=graded,techniques=case["techniques"],
                        call=runs[0]["state"] if case.get("mode")=="voice" else None,
                        skills={k:round(100*sum(v)/len(v)) for k,v in by_skill.items()},
                        recommendation=recommendation)
            db.execute("UPDATE test_results SET report=? WHERE id=?",(json.dumps(report),result_id))
            notify(db,case["title"]+" completed: "+str(score)+"%. Review your recommendation.")
        previous=owned(db,"""SELECT score FROM test_results WHERE learner=? AND scenario_id=?
            AND training=? AND id<? ORDER BY id DESC LIMIT 1""",(scenario_id,training,result_id))
        if not old and previous and score>previous[0]["score"]:
            notify(db,"Retest improved by "+str(score-previous[0]["score"])+" points.")
    return jsonify(id=result_id,score=score,safeCount=safe_count,total=len(graded),level=scoring.level(score),
                   change=score-previous[0]["score"] if previous else None)


if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000)
