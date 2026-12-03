import os, sqlite3
DB_PATH = os.environ.get("DATABASE_PATH", "autopilot.db")
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn
def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS websites(
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, url TEXT NOT NULL,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS tasks(
      id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT UNIQUE NOT NULL,
      website_id INTEGER, action TEXT NOT NULL, status TEXT NOT NULL,
      details TEXT, error TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      finished_at TEXT, FOREIGN KEY(website_id) REFERENCES websites(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS proxies(
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, kind TEXT NOT NULL,
      host TEXT NOT NULL, port INTEGER NOT NULL, username TEXT,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    db.commit()
    db.close()
