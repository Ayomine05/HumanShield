# HumanShield

A behavioral cybersecurity training platform. Instead of just asking
"is this a scam?", HumanShield puts you inside realistic social
engineering scenarios, tracks *how* you actually respond under
pressure, and adapts future tests to your weak spots.

Core loop: **STOP → THINK → VERIFY → ACT**

**Live demo:** https://human-shield-vert.vercel.app

The demo uses temporary storage, so progress can reset between visits.

## What it does

- **27 scripted scenarios across 9 categories:** Education, Finance,
  Work, Economy, Social Media, Shopping & E-commerce, Personal &
  Relationships, Government & Public Services, and Gaming &
  Entertainment
- **Adaptive difficulty:** each category has three tiers. The next
  test depends on your last result. Below 50% returns you to the
  starting tier. At least 50% moves you to Advanced. Scoring 90% or
  higher on Advanced or Expert selects Expert next
- **Adaptive attacker:** a branching phone-call simulation where the
  caller changes tactics based on your first reaction. Show alarm and
  they escalate urgency. Show skepticism and they pivot to false
  authority
- **Voice mode:** phone-call scenarios can be played aloud using the
  browser's built-in text-to-speech
- **Seven tracked skills:** Verification, Credential Protection,
  Manipulation Detection, Pressure Resistance, Red-Flag Recognition,
  Safe Decision-Making, and Reasoning
- **Behavioral profile:** per-skill percentages built from your real
  answers over time
- **Recommendation engine:** after every test, it names your weakest
  skill and gives concrete advice
- **Test history:** every completed session is recorded

## Tech stack

| Layer      | Technology                              |
|------------|------------------------------------------|
| Frontend   | HTML, CSS, vanilla JavaScript            |
| Backend    | Python + Flask                           |
| Database   | SQLite                                   |
| Hosting    | Vercel                                   |

No frontend frameworks or build tools required.

## Project structure

```
HumanShield/
├── public/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── backend/
│   ├── app.py            (API routes, serves the frontend)
│   ├── scenarios.py      (all scenario content + difficulty logic)
│   ├── database.py       (SQLite setup)
│   └── requirements.txt
├── database/
│   └── humanshield.db    (created automatically, not tracked in git)
├── pyproject.toml        (tells Vercel where the app lives)
├── .gitignore
└── README.md
```

## Running it locally

```bash
cd backend
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser. Flask serves both
the page and the API, so there is nothing else to start. The database
is created automatically on first run.

## Deployment

The app is deployed on Vercel as a single Flask project:

- Root Directory: the repository root
- Application Preset: Flask
- `pyproject.toml` points Vercel at `backend.app:app`
- Static files are served from `public/`

Vercel's filesystem is read-only except for a temporary folder, so on
that host the app automatically keeps its database in temporary
storage. To use a persistent location on another host, set the
`DATABASE_PATH` environment variable.

## Safety and privacy

All scenarios are fictional training simulations. No real
organizations are impersonated beyond generic references, and the app
never asks for or stores real passwords, OTPs, banking details, or
other sensitive information. Everything you enter is a button choice.

A random browser cookie identifies your training profile for one year.
People sharing a browser profile share progress. Clearing cookies loses
access to previous results. Existing anonymous results from before this
change remain unassigned in SQLite. No account recovery is available.

## Tests

Run `python -m unittest discover -s tests` from the project root.

## Roadmap

Following the HumanShield architecture and awareness platform specifications:

| Phase | Implementation |
| --- | --- |
| 1-3 | Dashboard, navigation, nine categories and Finance text assessment |
| 4 | Server grading, weighted scores and five readiness bands |
| 5-7 | Skill observations, targeted practice, category coverage and retest comparisons |
| 8 | Adaptive category progression with a starting tier, Advanced and Expert |
| 9 | Simulated calls with optional playback. Spoken responses pending |
| 10 | Scripted adaptive branches |
| 11 | Automated path, isolation, retry and scoring tests. Broader security review pending |
| 12 | Local run and deployment instructions. Redeploy and verify the updated build |

The dashboard also includes five unscored manipulation exercises. Remaining
awareness MVP work includes accounts, organization roles, assignments and
admin analytics. Persistent hosting is required for durable shared deployments.

### Scoring and progress

Each test averages decisions within each selected skill, then applies the
specified weights across tested skills only. Verification and credential
protection each count for 20%, manipulation and pressure each for 15%,
and red flags, decision-making and reasoning each for 10%. Readiness averages
the latest score in each attempted category. The profile separately credits
safe choices for avoiding risky alternatives on that step. Recommendations
prefer a current-tier scenario exercising the weakest observed skill.
Retests compare the same scenario. Earlier scores retain their original
grading and may differ in weighting from new results.
