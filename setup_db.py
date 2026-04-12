# setup_db.py
"""初始化本地 token_cache SQLite 資料庫"""
import sqlite3

def init_local_db(db_path: str = "token_cache.db"):
    db = sqlite3.connect(db_path)
    db.execute("""
        CREATE TABLE IF NOT EXISTS token_cache (
            id          INTEGER PRIMARY KEY CHECK (id = 1),
            x_token     TEXT NOT NULL,
            cookie      TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """)
    db.commit()
    db.close()
    print(f"[OK] 本地 token_cache.db 已初始化")

if __name__ == "__main__":
    init_local_db()
