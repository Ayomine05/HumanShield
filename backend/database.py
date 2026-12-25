import os
import sqlite3
import tempfile


def _resolve_db_path():
    if os.getenv("VERCEL"):
        return os.path.join(tempfile.gettempdir(), "humanshield.db")
    # An explicit location wins on hosts with a persistent disk.
    explicit = os.environ.get("DATABASE_PATH")
    if explicit:
        return explicit

    # 2. Normal case: database/humanshield.db next to the backend folder.
    default = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "database", "humanshield.db")
    )
    try:
        os.makedirs(os.path.dirname(default), exist_ok=True)
        if os.access(os.path.dirname(default), os.W_OK):
            return default
    except OSError:
        pass

    # 3. Read-only filesystem (serverless hosts such as Vercel only allow
    #    writing to a temp folder). Data stored there is NOT permanent.
    return os.path.join(tempfile.gettempdir(), "humanshield.db")


DB_PATH = _resolve_db_path()


def is_temporary():
    """True when the database lives in a temp folder that can be wiped."""
    if os.getenv("VERCEL"):
        return True
    if os.environ.get("DATABASE_PATH"):
        return False
    return os.path.abspath(DB_PATH).startswith(os.path.abspath(tempfile.gettempdir()))


def get_connection():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            sub TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            last_score INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS test_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id TEXT NOT NULL,
            scenario_id TEXT NOT NULL,
            score INTEGER NOT NULL,
            completed_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS skill_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill_id TEXT NOT NULL,
            safe INTEGER NOT NULL,
            completed_at TEXT NOT NULL
        )
    """)

    # Existing rows have no known owner. Keep them unassigned.
    cursor.execute("BEGIN IMMEDIATE")
    for table in ("test_results", "skill_results"):
        columns = {row["name"] for row in cursor.execute(f"PRAGMA table_info({table})")}
        if "learner" not in columns:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN learner TEXT")
        cursor.execute(f"CREATE INDEX IF NOT EXISTS {table}_learner ON {table}(learner)")
    if "attempt" not in {r["name"] for r in cursor.execute("PRAGMA table_info(test_results)")}:
        cursor.execute("ALTER TABLE test_results ADD COLUMN attempt TEXT")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS attempts ON test_results(learner, attempt)")

    if "training" not in {r["name"] for r in cursor.execute("PRAGMA table_info(test_results)")}:
        cursor.execute("ALTER TABLE test_results ADD COLUMN training TEXT DEFAULT 'adaptive'")
        cursor.execute("ALTER TABLE test_results ADD COLUMN report TEXT")
    for definition in (
        "accounts (learner TEXT PRIMARY KEY,email TEXT UNIQUE,name TEXT,password TEXT,prefs TEXT DEFAULT '{}')",
        "sessions (token TEXT PRIMARY KEY,learner TEXT,expires INTEGER)",
        "limits (bucket TEXT PRIMARY KEY,started INTEGER,hits INTEGER)",
        "runs (attempt TEXT PRIMARY KEY,learner TEXT,scenario TEXT,training TEXT,state TEXT,created INTEGER)",
        "awards (learner TEXT,title TEXT,earned TEXT,PRIMARY KEY(learner,title))",
        "certificates (learner TEXT,title TEXT,issued TEXT,score INTEGER,serial TEXT UNIQUE,name TEXT,PRIMARY KEY(learner,title))",
        "notices (id INTEGER PRIMARY KEY,learner TEXT,message TEXT,seen INTEGER DEFAULT 0)"
    ):
        cursor.execute("CREATE TABLE IF NOT EXISTS "+definition)
    cursor.execute("CREATE INDEX IF NOT EXISTS run_owner ON runs(learner,created)")
    cursor.execute("CREATE INDEX IF NOT EXISTS owner_notices ON notices(learner,id)")
    existing = cursor.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
    if existing == 0:
        seed_categories(cursor)

    conn.commit()
    conn.close()


def seed_categories(cursor):
    # Every category starts untested (no score), so a new user sees their
    # own real progress rather than made-up numbers.
    starter_data = [
        ("education", "Education", "Fake scholarships, admissions, exam results", "Beginner", None),
        ("finance", "Finance", "Fake bank reps, OTP requests, loans, investments", "Beginner", None),
        ("work", "Work", "Fake managers, HR, IT support, BEC", "Intermediate", None),
        ("economy", "Economy", "Fake grants, relief funds, job offers", "Beginner", None),
        ("social", "Social Media", "Fake support, verification requests, giveaways", "Intermediate", None),
        ("shopping", "Shopping & E-commerce", "Fake stores, deliveries, refunds", "Beginner", None),
        ("personal", "Personal & Relationships", "Romance scams, fake emergencies", "Beginner", None),
        ("government", "Government & Public Services", "Fake officials, tax, immigration", "Intermediate", None),
        ("gaming", "Gaming & Entertainment", "Fake rewards, account recovery, currency", "Beginner", None),
    ]

    cursor.executemany(
        "INSERT INTO categories (id, name, sub, difficulty, last_score) VALUES (?, ?, ?, ?, ?)",
        starter_data
    )
