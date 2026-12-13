import sqlite3

MIGRATIONS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS tasks (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        label       TEXT NOT NULL,
        duedate     TEXT,
        priority    INTEGER,
        parent      INTEGER REFERENCES tasks (id),
        created_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS groups (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        label       TEXT NOT NULL,
        description TEXT,
        priority    INTEGER,
        parent      INTEGER REFERENCES groups (id),
        created_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """

]


def migrate(conn: sqlite3.Connection) -> None:

    current = conn.execute("PRAGMA user_version").fetchone()[0]

    if current > len(MIGRATIONS):
        raise RuntimeError(f"DB schema v{current} newer than code v{len(MIGRATIONS)}")

    for version, sql in enumerate(MIGRATIONS[current:], start=current + 1):
        try:
            conn.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = {version};\nCOMMIT;")
        except sqlite3.Error:
            if conn.in_transaction:
                conn.rollback()
            raise
