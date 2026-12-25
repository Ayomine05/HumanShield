"""Curated decision prompts. Each has an independent follow-up challenge."""
import secrets
from pathlib import Path

LEVELS = ["Beginner", "Intermediate", "Advanced"]
FOLLOW = [
    ("Urgency", "Only two minutes left. Can you confirm now?", "Let the deadline pass while checking", "Agree now and check later", "pressure", "A deadline should never replace verification."),
    ("Authority", "A supervisor has approved this exception.", "Check the exception with the responsible office", "Trust the supervisor's title", "verification", "An asserted title is not independent confirmation."),
    ("Secrecy", "Please keep this private until we finish.", "Consult someone I trust", "Keep it between us", "manipulation", "Isolation prevents a second opinion."),
    ("Familiarity", "The sender includes your correct full name.", "Check the sender through a separate channel", "Take the name as proof", "redflag", "Personal details can be public or copied."),
    ("Social proof", "Others have already confirmed. Here are their screenshots.", "Check the original source", "Follow the group", "reasoning", "Screenshots can be selective or fabricated."),
    ("Credential request", "For security, confirm the sign-in code we just triggered.", "Reject the sign-in and check account activity", "Read back the code", "credential", "A sign-in code can authorize someone else's access.")
]


def decision(message, good, bad, skill, reason):
    return dict(message=message, choices=[
        dict(id="a", text=good, safe=True, skill=skill, feedback=reason+" "+good+"."),
        dict(id="b", text=bad, safe=False, skill=skill, feedback=reason+" Safer action: "+good+"."),
        dict(id="c", text="Ask the sender to provide their own proof", safe=False,
             skill="reasoning", feedback="The sender controls that evidence. "+good+".")
    ])


def expand(cases):
    for case in cases.values():
        if case["difficulty"] == "Expert":
            case["difficulty"] = "Advanced"
            case["challenge"] = True
        case["techniques"] = ["Urgency", "Authority"] if case.get("adaptive") else {
            "finance":["Urgency","Impersonation"], "education":["Scarcity","Authority"],
            "work":["Authority","Process bypass"], "personal":["Emotional pressure"],
            "social":["Impersonation"], "economy":["Advance fees"],
            "gaming":["Account impersonation"], "government":["Authority"],
            "shopping":["Payment diversion"]
        }[case["category"]]
    lines = Path(__file__).with_name("incidents.txt").read_text(encoding="utf8").splitlines()
    while lines:
        category = lines.pop(0)
        for i in range(12):
            title, message, good, bad = lines.pop(0).split("|")
            tier = next(level for level in LEVELS if sum(
                c["category"] == category and c["difficulty"] == level
                for c in cases.values()) < 5)
            sid = f"{category}-case-{i+1}"
            tactic, follow, response, trap, skill, explanation = FOLLOW[i % len(FOLLOW)]
            channel = ["Text message", "Email", "Direct message", "Group chat"][i % 4]
            sensitive = any(word in bad.lower() for word in ("pin","key","login","access","code","password"))
            steps = [
                decision(channel+" - "+message, good, bad, "credential" if sensitive else "verification",
                         "The request to "+bad.lower()+" comes from an unverified source."),
                decision("Follow-up about "+title.lower()+": "+follow, response, trap, skill, explanation)
            ]
            techniques = [tactic]
            if tier == "Advanced":
                steps.insert(1, decision(
                    "A second contact quotes the reference for "+title.lower()+
                    " and shares a matching document. Both contacts came from the same thread.",
                    "Check the reference outside this thread", "Rely on the two matching accounts",
                    "manipulation", "Two contacts supplied by one source can coordinate their story."))
                techniques.append("Coordinated impersonation")
            if tier != "Beginner":
                steps.append(decision("Your independent check exposes the false request. What next?",
                    "Preserve evidence and report through a trusted channel", "Forward the original to warn everyone",
                    "decision", "Reporting without spreading the original limits further exposure."))
            cases[sid] = dict(id=sid, title=title, category=category, difficulty=tier,
                              steps=steps, techniques=techniques)
    return cases


def difficulty(score):
    if score is None or score < 50:
        return "Beginner"
    return "Intermediate" if score < 75 else "Advanced"


def choose(pool, seen, weak=None, challenge=False, focus=False):
    def rank(case):
        steps = case["steps"]
        skills = {c["skill"] for step in (steps.values() if isinstance(steps, dict) else steps)
                  for c in step["choices"]}
        return (focus and weak not in skills, seen.get(case["id"], 0),
                bool(case.get("challenge")) != challenge, weak not in skills)
    best = min(map(rank, pool))
    return secrets.choice([c for c in pool if rank(c) == best])
