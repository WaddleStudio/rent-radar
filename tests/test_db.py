# tests/test_db.py
import os
import pytest

def test_save_and_load_token(tmp_path):
    """確認 token 可以存取"""
    from db import save_token, load_token
    db_path = str(tmp_path / "test_token.db")

    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE token_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            x_token TEXT NOT NULL,
            cookie TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    save_token("test_token_123", "test_cookie_abc", db_path=db_path)
    result = load_token(db_path=db_path)
    assert result["x_token"] == "test_token_123"
    assert result["cookie"] == "test_cookie_abc"

def test_load_token_returns_none_when_empty(tmp_path):
    """空 DB 回傳 None"""
    from db import load_token
    db_path = str(tmp_path / "empty_token.db")

    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE token_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            x_token TEXT NOT NULL,
            cookie TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    result = load_token(db_path=db_path)
    assert result is None

def test_save_token_upsert(tmp_path):
    """確認 token 可以覆蓋更新"""
    from db import save_token, load_token
    db_path = str(tmp_path / "test_token.db")

    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE token_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            x_token TEXT NOT NULL,
            cookie TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    save_token("first_token", "first_cookie", db_path=db_path)
    save_token("second_token", "second_cookie", db_path=db_path)
    result = load_token(db_path=db_path)
    assert result["x_token"] == "second_token"
    assert result["cookie"] == "second_cookie"
