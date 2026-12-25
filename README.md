# HumanShield

HumanShield is an individual social-engineering training application. Practise how you respond to pressure using fictional messages and simulated phone calls.

**STOP / THINK / VERIFY / ACT**

[Hosted demo](https://human-shield-vert.vercel.app) uses temporary storage. Local changes appear there only after deployment.

## Run locally

Use Python 3.12+ from the project root.

```sh
python -m pip install -r backend/requirements.txt
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000. Flask serves the API and vanilla HTML, CSS, and JavaScript together. No frontend build step is needed.

## Training

- Training centre contains nine categories and 135 scenarios. The original 27 scripts retain their identifiers. Another 108 authored incident prompts use shared decision and follow-up templates. They are rule-based simulations.
- Adaptive training updates formal category scores, skill observations, recommendations, achievements and readiness. Each category starts at Beginner. A latest score below 50 selects Beginner, 50-74 Intermediate and 75+ Advanced. This introduces an intermediate practice step where the old progression skipped it. A score of 90+ on Advanced prioritises a former Expert branching scenario among equally practised choices. Only three difficulty labels appear.
- Selection favours the least attempted options, then the challenge and weakest skill, with random tie breaks. Focused recommendations prioritise skills first. Answer order is shuffled by the server. Users can revisit choices before finishing. Only submitted decisions on the final path count. These are educational self-assessments.
- Custom practice lets you choose any level or a suggested less-practised scenario. The call simulator also defaults to practice. Practice reports appear in history but never affect readiness or formal profile scores. Retests compare the same scenario and training mode.
- Calls run in the browser with a readable transcript and structured choices. Accept or decline without sharing a phone number. Supported browsers can read the script, change voice or volume, pause and replay. Optional ringtone playback uses a local file you select. No microphone, dialler or speech recognition is required.
- Review decisions, safe alternatives and advice in Assessment history. Use the print dialog to save a PDF where supported. Reports exports formal results to CSV. Earlier records without saved answers retain score summaries.
- Keyboard shortcut Ctrl or Command + K opens workspace search. Settings include light, midnight and high contrast themes.

## Scores and milestones

Weights are verification 20%, credential protection 20%, manipulation detection 15%, pressure resistance 15%, red-flag recognition 10%, safe decision-making 10% and reasoning 10%. Each test averages selected choices within a skill then normalises the weights over tested skills. The longer-term profile also credits avoiding the risky alternatives offered in a step. An unassessed skill has no score. Radar axes without observations start at the centre.

Readiness averages the latest formal score in each attempted category. Bands are Vulnerable (0-39), Needs Training (40-59), Developing (60-74), Strong (75-89) and Security Ready (90-100). Skills below 75% are flagged for practice. A session in dashboard counts is a completed assessment or practice run.

Achievements are recorded on formal completion. First Steps requires one assessment. Verification Champion and Pressure Resistant require at least three respective observations with 80% safe responses. Threat Spotter requires three safe manipulation observations. Consistent Learner requires three UTC dates. HumanShield Advanced requires 90% readiness across nine categories.

Signed-in learners earn Foundation at 3 categories and 60% readiness, Awareness at 6 and 75%, Security Ready at 9 and 90%. Awards are checked on each formal completion, including the next assessment after importing guest progress. Certificate names, dates, serials and scores are snapshots. These are personal learning records without professional accreditation.

## Privacy and accounts

The browser holds a random HttpOnly guest cookie for up to one year. Guest history is shared by people using the same browser profile. Clearing cookies loses access. Register with the optional import checkbox only for your own history. Only records linked to the current guest cookie are moved. Unassigned legacy records remain unassigned. Signing into an existing account does not import training results.

Account registration stores name, email, a Werkzeug password hash and preferences. Sessions use random opaque cookies backed by expiring hashed tokens, with a 12-hour lifetime or 30 days for Remember me. Password changes revoke prior sessions. Account deletion requires the current password and deletes associated account records. Login attempts are limited by email and remote address. The same-origin frontend sends JSON with a custom request header. Do not enable cross-origin credentials. Email verification and forgotten-password email delivery are not configured.

SQLite stores scenario references, call status, responses to fictional choices, scores, skill observations, recommendations, notifications and achievements. Never supply personal passwords, OTPs, payment details or sensitive data to a training scenario. Browser speech services and available voices vary by device. No live threat detection or infrastructure scanning is connected.

## Storage and deployment

- Local SQLite defaults to database/humanshield.db. Use DATABASE_PATH for an absolute filename on a writable, durable volume. Startup adds missing schema elements. Back up an existing database before upgrading. Keep the database and its backups outside public/.
- For persistent hosting use a single application host with a persistent disk and HTTPS. For example, set DATABASE_PATH=/data/humanshield.db and HS_HTTPS=1 behind a TLS reverse proxy, then run gunicorn backend.app:app on Linux. Restrict disk access and configure backups. Verify /health and test that data survives a restart. The health label reflects path configuration, not a guarantee from a storage provider.
- On Vercel the project entrypoint is backend.app:app in pyproject.toml. SQLite is temporary and may differ across instances. Accounts are disabled there. A run may need to restart after an instance changes. DATABASE_PATH alone cannot provide durable storage on Vercel. This version supports persistence via a mounted SQLite disk. A managed database adapter and migration are still required for persistent Vercel accounts.
- Flask's development server is for local use. Review HTTPS, proxy configuration, rate limiting, privacy, and backups before serving real accounts.

## Source and checks

- backend/app.py handles API requests, grading transactions, progress and reports.
- backend/accounts.py handles account operations, rate limits and sessions.
- backend/database.py owns SQLite connections and migrations.
- backend/scenarios.py, backend/library.py and backend/incidents.txt define the scenario catalogue and adaptive selection. backend/scoring.py defines weights and bands.
- public/script.js manages the workspace. public/training.js handles assessment flows, calls, learning views and accounts.

```sh
python -m unittest discover -s tests
```

The suite uses a temporary database. It checks decision paths, grading, progression, guest migration, authentication, data isolation, practice, call states, achievements and certificate eligibility.
