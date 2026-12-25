"""Opaque account sessions separate from legacy browser-only guest identifiers."""
import hashlib
import json
import os
import re
import secrets
import time
from contextlib import closing

from flask import Blueprint, g, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash

import database

auth = Blueprint("account", __name__)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def identify():
    if not request.path.startswith("/api/"):
        return
    if request.method == "POST":
        if not request.is_json or request.headers.get("Sec-Fetch-Site") in ("cross-site","same-site"):
            return jsonify(error="Use the same application origin."), 403
        if request.headers.get("Origin") and request.headers.get("X-HumanShield") != "1":
            return jsonify(error="Missing request protection."), 403
    g.account = None
    token = request.cookies.get("hs_session")
    if token:
        with closing(database.get_connection()) as db:
            g.account = db.execute("""SELECT accounts.* FROM accounts JOIN sessions USING(learner)
                WHERE token=? AND expires>?""", (digest(token), time.time())).fetchone()
        if g.account:
            g.learner = g.account["learner"]
            if request.method=="POST" and request.headers.get("X-HumanShield")!="1":
                return jsonify(error="Refresh the page."), 403
            return
        if request.method == "POST":
            return jsonify(error="Session expired. Refresh before continuing."), 401
        g.expired = True
    guest = request.cookies.get("hs_learner", "")
    if re.fullmatch("[a-f0-9]{64}", guest):
        g.learner = guest
    else:
        if request.method == "POST":
            return jsonify(error="Please reload to start a guest session."), 409
        g.learner = secrets.token_hex(32)
        g.new_learner = True


def secure():
    return request.is_secure or bool(os.getenv("VERCEL") or os.getenv("HS_HTTPS"))


def available():
    return not database.is_temporary() and not os.getenv("VERCEL")


def public_account():
    user = g.account
    return dict(available=available(), signedIn=bool(user), name=user["name"] if user else "",
                prefs=json.loads(user["prefs"]) if user else {})


def session(db, owner, remember=False):
    token = secrets.token_urlsafe(32)
    lifetime = 2592000 if remember else 43200
    db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),owner,int(time.time())+lifetime))
    response = jsonify(ok=True)
    response.set_cookie("hs_session",token,max_age=lifetime if remember else None,
                        secure=secure(),httponly=True,samesite="Lax")
    # Retain the isolated guest cookie so signing out restores unimported work.
    return response


def limit(db, email):
    now = int(time.time())
    db.execute("DELETE FROM limits WHERE started<?",(now-600,))
    for value, maximum in [(email,8),(request.remote_addr or "unknown",50)]:
        bucket = digest(value)
        db.execute("""INSERT INTO limits VALUES(?,?,1)
            ON CONFLICT(bucket) DO UPDATE SET hits=hits+1""",(bucket,now))
        if db.execute("SELECT hits FROM limits WHERE bucket=?",(bucket,)).fetchone()[0]>maximum:
            return True
    return False


@auth.post("/api/account/<action>")
def account(action):
    if request.headers.get("X-HumanShield")!="1":
        return jsonify(error="Refresh the page."),403
    body=request.get_json(silent=True)
    if not isinstance(body,dict):
        return jsonify(error="Invalid form."),400
    def field(key):
        value=body.get(key)
        return value if isinstance(value,str) else ""
    name=field("name").strip()
    email=field("email").strip().casefold()
    password=field("password")
    user=g.account
    if action in ("register","login"):
        if user or not available():
            return jsonify(error="Account access unavailable in this session."),409
        if len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):
            return jsonify(error="Enter a valid email."),400
    elif not user:
        return jsonify(error="Sign in first."),401
    if action in ("register","profile") and not 1<=len(name)<=70:
        return jsonify(error="Enter your name."),400
    if action in ("register","password") and (not 12<=len(password)<=128 or password!=field("confirm")):
        return jsonify(error="Use 12 to 128 characters and matching passwords."),400
    with closing(database.get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if user and not db.execute("SELECT 1 FROM sessions WHERE token=? AND expires>?",
                (digest(request.cookies["hs_session"]),time.time())).fetchone():
            return jsonify(error="Sign in again."),401
        if action in ("login","register","delete","password") and limit(db,user["email"] if user else email):
            return jsonify(error="Too many attempts. Try again in ten minutes."),429
        if action=="register":
            owner="user-"+secrets.token_hex(24)
            inserted=db.execute("""INSERT OR IGNORE INTO accounts(learner,email,name,password)
                VALUES(?,?,?,?)""",(owner,email,name,generate_password_hash(password)))
            if not inserted.rowcount:
                return jsonify(error="Unable to register. Try signing in."),409
            if body.get("importGuest") is True:
                for table in ("test_results","skill_results","awards","notices"):
                    db.execute(f"UPDATE {table} SET learner=? WHERE learner=?",(owner,g.learner))
            response=session(db,owner)
            if body.get("importGuest") is True:
                response.delete_cookie("hs_learner")
            return response
        if action=="login":
            row=db.execute("SELECT * FROM accounts WHERE email=?",(email,)).fetchone()
            if not row or not check_password_hash(row["password"],password):
                return jsonify(error="Invalid email or password."),401
            db.execute("DELETE FROM limits WHERE bucket=?",(digest(email),))
            return session(db,row["learner"],body.get("remember") is True)
        if action=="profile":
            prefs=body.get("prefs")
            if not isinstance(prefs,dict):
                return jsonify(error="Invalid preferences."),400
            safe={k:v for k,v in prefs.items() if k in ("notify","light","reduce","contrast") and type(v)==bool}
            db.execute("UPDATE accounts SET name=?,prefs=? WHERE learner=?",(name,json.dumps(safe),g.learner))
            return jsonify(ok=True)
        if action in ("password","delete"):
            if not check_password_hash(user["password"],field("current")):
                return jsonify(error="Incorrect current password."),403
            if action=="password":
                db.execute("UPDATE accounts SET password=? WHERE learner=?",(generate_password_hash(password),g.learner))
                db.execute("DELETE FROM sessions WHERE learner=?",(g.learner,))
                return session(db,g.learner)
            for table in ("sessions","test_results","skill_results","runs","awards","notices","certificates","accounts"):
                db.execute(f"DELETE FROM {table} WHERE learner=?",(g.learner,))
        elif action=="logout":
            db.execute("DELETE FROM sessions WHERE token=?",(digest(request.cookies["hs_session"]),))
        else:
            return jsonify(error="Unknown account action."),404
        response=jsonify(ok=True)
        response.delete_cookie("hs_session")
        return response
