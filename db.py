# db.py
"""資料存取層：Supabase (主資料庫) + 本地 SQLite (token_cache)"""
import os
import sqlite3
from datetime import datetime
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

_supabase: Client | None = None

def get_supabase() -> Client:
    """取得 Supabase client singleton"""
    global _supabase
    if _supabase is None:
        url = os.environ["SUPABASE_URL"]
        key = os.environ["SUPABASE_KEY"]
        _supabase = create_client(url, key)
    return _supabase

# ── Token Cache（本地 SQLite）──

def save_token(x_token: str, cookie: str, db_path: str = "token_cache.db"):
    """儲存 591 token 到本地 SQLite"""
    db = sqlite3.connect(db_path)
    db.execute("""
        INSERT INTO token_cache (id, x_token, cookie, updated_at)
        VALUES (1, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            x_token = excluded.x_token,
            cookie = excluded.cookie,
            updated_at = excluded.updated_at
    """, (x_token, cookie, datetime.now().isoformat()))
    db.commit()
    db.close()

def load_token(db_path: str = "token_cache.db") -> dict | None:
    """從本地 SQLite 讀取 token，無資料回傳 None"""
    db = sqlite3.connect(db_path)
    row = db.execute("SELECT x_token, cookie FROM token_cache WHERE id = 1").fetchone()
    db.close()
    if not row:
        return None
    return {"x_token": row[0], "cookie": row[1]}

# ── Listings（Supabase）──

def get_known_ids(ids: list[str]) -> set[str]:
    """查詢 Supabase 中已知的 listing IDs"""
    if not ids:
        return set()
    sb = get_supabase()
    result = sb.table("listings").select("id").in_("id", ids).execute()
    return {row["id"] for row in result.data}

def insert_listing(item: dict):
    """符合條件的物件存入 listings，已存在則略過"""
    from datetime import datetime
    now = datetime.now().isoformat()
    images = [p["filename"] for p in item.get("photo_list", [])]
    sb = get_supabase()
    sb.table("listings").upsert({
        "id": str(item["houseid"]),
        "title": item.get("title"),
        "price": int(item.get("price", 0)),
        "district": item.get("regionname"),
        "section_name": item.get("section_name"),
        "address": item.get("address"),
        "area": float(item.get("area", 0)),
        "floor": item.get("floor"),
        "kind": item.get("kind_name"),
        "images": images,
        "url": item.get("url") or f"https://rent.591.com.tw/{item['houseid']}",
        "first_seen": now,
        "last_seen": now,
    }, on_conflict="id", ignore_duplicates=True).execute()

def update_last_seen(listing_id: str):
    """更新 listing 的 last_seen"""
    sb = get_supabase()
    sb.table("listings").update({
        "last_seen": datetime.now().isoformat()
    }).eq("id", listing_id).execute()

# ── Filters（Supabase）──

def get_active_filters() -> list[dict]:
    """取得所有啟用的篩選條件"""
    sb = get_supabase()
    result = sb.table("my_filters").select("*").eq("is_active", True).execute()
    return result.data

def insert_filter(name: str, config: dict):
    """新增篩選條件"""
    sb = get_supabase()
    sb.table("my_filters").insert({"name": name, "config": config}).execute()

# ── Notify Log（Supabase）──

def is_notified(listing_id: str) -> bool:
    """檢查是否已推播過（跨 filter 全域查詢）"""
    sb = get_supabase()
    result = (sb.table("notify_log")
              .select("id")
              .eq("listing_id", listing_id)
              .execute())
    return len(result.data) > 0

def record_notification(listing_id: str, filter_id: int, status: str = "sent"):
    """記錄推播紀錄"""
    sb = get_supabase()
    sb.table("notify_log").insert({
        "listing_id": listing_id,
        "filter_id": filter_id,
        "status": status,
    }).execute()
