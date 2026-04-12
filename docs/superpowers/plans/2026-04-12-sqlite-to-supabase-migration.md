# 591 租屋 LINE Bot — SQLite vs Supabase 評估與實作計畫

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 評估 SQLite 是否應替換為 Supabase，並提供完整的實作計畫

**Architecture:** Python 排程服務 + Supabase (PostgreSQL) 雲端資料庫 + LINE Notify 推播

**Tech Stack:** Python 3.11 / supabase-py / requests / Playwright / mitmproxy / LINE Notify

---

## 0. SQLite vs Supabase 評估

### 現狀分析

目前 Spec 使用 SQLite，4 張表：`listings`、`my_filters`、`notify_log`、`token_cache`。

### 評估矩陣

| 面向 | SQLite | Supabase | 結論 |
|------|--------|----------|------|
| **運維成本** | 零運維，file-based | 免費方案 0 元，但需管理連線/API key | SQLite 略勝 |
| **部署彈性** | 綁定單機，DB 檔搬家麻煩 | 雲端，換機器只要帶 env 變數 | **Supabase 勝** |
| **多裝置存取** | 不支援 | 天然支援，未來可加 Web Dashboard | **Supabase 勝** |
| **資料持久性** | 檔案損毀 = 全部遺失 | 自動備份，災難復原 | **Supabase 勝** |
| **網路依賴** | 無（本地 I/O） | 每次 DB 操作需網路 | SQLite 勝 |
| **延遲** | ~0ms | ~50-200ms per query | SQLite 勝 |
| **擴充性** | 加 Web 前端極困難 | REST API / Realtime 內建 | **Supabase 勝** |
| **資料分析** | 需寫 script | Supabase Dashboard 直接查 SQL | **Supabase 勝** |
| **免費額度** | 無限 | 500MB DB / 50K rows / 500K edge fn | 兩者皆夠 |

### 建議：混合方案

| 資料 | 存放位置 | 原因 |
|------|----------|------|
| `listings` | **Supabase** | 核心資料，受益於雲端持久化、可分析、未來可擴展前端 |
| `my_filters` | **Supabase** | 篩選條件，未來可從 Web/LINE Bot 管理 |
| `notify_log` | **Supabase** | 推播紀錄，可雲端查詢歷史 |
| `token_cache` | **本地 SQLite** | Token 綁定本機瀏覽器/Proxy，只有本機需要讀寫，且更新頻繁（每 2hr），不適合走網路 |

**結論：Supabase 作為主資料庫，本地保留輕量 SQLite 僅存 token_cache。**

---

## 1. 檔案結構

```
591-linebot/
├── main.py                  # 主排程進入點
├── fetcher.py               # 呼叫 591 API
├── differ.py                # 新物件比對邏輯
├── matcher.py               # 篩選條件比對
├── notifier.py              # LINE Notify 推播
├── token_refresher.py       # Playwright token 刷新（備用）
├── mitm_intercept.py        # mitmproxy 攔截腳本（主要）
├── db.py                    # Supabase client 初始化 + token_cache SQLite
├── setup_db.py              # 初始化 Supabase schema（migration SQL）+ 本地 SQLite
├── add_filter.py            # CLI 工具：新增篩選條件
├── config.py                # Token、設定（不進 git）
├── .env                     # Supabase URL/Key（不進 git）
├── .gitignore
├── requirements.txt
├── tests/
│   ├── test_matcher.py
│   ├── test_differ.py
│   ├── test_notifier.py
│   └── test_db.py
└── token_cache.db           # 本地 SQLite（僅存 token，自動建立）
```

### 檔案職責

| 檔案 | 職責 |
|------|------|
| `db.py` | 統一資料存取層：Supabase client singleton + 本地 SQLite token 操作 |
| `setup_db.py` | Supabase migration SQL + 本地 token_cache.db 建表 |
| `fetcher.py` | 591 API 請求，透過 `db.py` 取 token |
| `differ.py` | 新物件偵測，透過 `db.py` 讀寫 listings |
| `matcher.py` | 純函式，篩選比對（無 DB 依賴） |
| `notifier.py` | LINE 推播 + 透過 `db.py` 讀寫 notify_log |
| `main.py` | 排程協調器，組合以上模組 |

---

## Task 1: 專案初始化與依賴安裝

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `.env`（模板）

- [ ] **Step 1: 初始化 git repo**

```bash
cd D:/Projects/rent-radar
git init
```

- [ ] **Step 2: 建立 requirements.txt**

```
requests>=2.31.0
schedule>=1.2.0
playwright>=1.40.0
mitmproxy>=10.0.0
supabase>=2.0.0
python-dotenv>=1.0.0
pytest>=7.4.0
```

- [ ] **Step 3: 建立 .gitignore**

```
config.py
.env
token_cache.db
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 4: 建立 .env 模板**

建立 `.env.example`（進 git）：
```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
LINE_NOTIFY_TOKEN=your-line-notify-token
```

建立 `.env`（不進 git）：
```
SUPABASE_URL=
SUPABASE_KEY=
LINE_NOTIFY_TOKEN=
```

- [ ] **Step 5: 安裝依賴**

```bash
pip install -r requirements.txt
playwright install chromium
```

- [ ] **Step 6: Commit**

```bash
git add requirements.txt .gitignore .env.example
git commit -m "chore: init project with dependencies and gitignore"
```

---

## Task 2: Supabase 專案建立與 Schema Migration

**Files:**
- Create: `setup_db.py`

- [ ] **Step 1: 在 Supabase 建立專案**

1. 前往 https://supabase.com/dashboard
2. 點「New Project」
3. 專案名稱：`rent-radar`
4. 選擇離台北最近的 Region（`Northeast Asia (Tokyo)`）
5. 設定資料庫密碼（記下來）
6. 等待專案建立完成

- [ ] **Step 2: 取得連線資訊填入 .env**

在 Supabase Dashboard → Settings → API：
- `SUPABASE_URL`：Project URL
- `SUPABASE_KEY`：`anon` public key

填入 `.env`：
```
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=eyJhbGci...
LINE_NOTIFY_TOKEN=（稍後填）
```

- [ ] **Step 3: 在 Supabase SQL Editor 執行 Schema**

前往 Supabase Dashboard → SQL Editor，執行：

```sql
-- 物件主表
CREATE TABLE listings (
    id            TEXT PRIMARY KEY,
    title         TEXT,
    price         INTEGER,
    district      TEXT,
    section_name  TEXT,
    address       TEXT,
    area          REAL,
    floor         TEXT,
    kind          TEXT,
    gender_limit  TEXT,
    pet_allowed   BOOLEAN DEFAULT FALSE,
    amenities     JSONB DEFAULT '{}'::jsonb,
    images        JSONB DEFAULT '[]'::jsonb,
    url           TEXT,
    first_seen    TIMESTAMPTZ DEFAULT NOW(),
    last_seen     TIMESTAMPTZ DEFAULT NOW(),
    is_active     BOOLEAN DEFAULT TRUE
);

-- 篩選條件
CREATE TABLE my_filters (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    is_active   BOOLEAN DEFAULT TRUE,
    config      JSONB NOT NULL
);

-- 推播紀錄
CREATE TABLE notify_log (
    id            SERIAL PRIMARY KEY,
    listing_id    TEXT NOT NULL REFERENCES listings(id),
    filter_id     INTEGER NOT NULL REFERENCES my_filters(id),
    sent_at       TIMESTAMPTZ DEFAULT NOW(),
    status        TEXT DEFAULT 'sent'
);

-- notify_log 防重複索引
CREATE UNIQUE INDEX idx_notify_unique ON notify_log(listing_id, filter_id);

-- listings 查詢索引
CREATE INDEX idx_listings_active ON listings(is_active);
CREATE INDEX idx_listings_district ON listings(district);
CREATE INDEX idx_listings_price ON listings(price);
```

- [ ] **Step 4: 設定 Row Level Security（RLS）**

個人專案，使用 service_role key 或直接允許 anon 存取：

```sql
-- 關閉 RLS（個人使用，不需要行級安全）
ALTER TABLE listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE my_filters ENABLE ROW LEVEL SECURITY;
ALTER TABLE notify_log ENABLE ROW LEVEL SECURITY;

-- 允許 anon 完整存取
CREATE POLICY "Allow all on listings" ON listings FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all on my_filters" ON my_filters FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all on notify_log" ON notify_log FOR ALL USING (true) WITH CHECK (true);
```

- [ ] **Step 5: 建立 setup_db.py（本地 token_cache）**

```python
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
```

- [ ] **Step 6: 執行本地初始化並驗證**

```bash
python setup_db.py
```

Expected: `[OK] 本地 token_cache.db 已初始化`

- [ ] **Step 7: Commit**

```bash
git add setup_db.py
git commit -m "feat: add Supabase schema and local token_cache init"
```

---

## Task 3: 資料存取層 (db.py)

**Files:**
- Create: `db.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: 寫 db.py 的失敗測試**

```python
# tests/test_db.py
import os
import pytest

def test_get_supabase_client_returns_client():
    """確認 Supabase client 可初始化"""
    from db import get_supabase
    client = get_supabase()
    assert client is not None

def test_save_and_load_token(tmp_path):
    """確認 token 可以存取"""
    from db import save_token, load_token
    db_path = str(tmp_path / "test_token.db")

    # 初始化測試用 DB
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
```

- [ ] **Step 2: 執行測試確認失敗**

```bash
pytest tests/test_db.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'db'`

- [ ] **Step 3: 實作 db.py**

```python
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

def insert_listing(listing: dict):
    """新增一筆 listing 到 Supabase"""
    sb = get_supabase()
    sb.table("listings").insert(listing).execute()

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

def is_notified(listing_id: str, filter_id: int) -> bool:
    """檢查是否已推播過"""
    sb = get_supabase()
    result = (sb.table("notify_log")
              .select("id")
              .eq("listing_id", listing_id)
              .eq("filter_id", filter_id)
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
```

- [ ] **Step 4: 執行測試確認通過**

```bash
pytest tests/test_db.py -v
```

Expected: 3 tests PASS（`test_get_supabase_client` 需要 .env 中有有效的 Supabase 設定）

- [ ] **Step 5: Commit**

```bash
git add db.py tests/test_db.py
git commit -m "feat: add data access layer with Supabase + local token SQLite"
```

---

## Task 4: Token 取得模組

**Files:**
- Create: `mitm_intercept.py`
- Create: `token_refresher.py`

- [ ] **Step 1: 實作 mitm_intercept.py**

```python
# mitm_intercept.py
"""mitmproxy 攔截腳本 — 自動擷取 591 API token"""
from mitmproxy import http
from datetime import datetime
from db import save_token

TARGET_URL = "rent.591.com.tw/home/search/rsList"

def request(flow: http.HTTPFlow):
    if TARGET_URL in flow.request.pretty_url:
        x_token = flow.request.headers.get("x-token", "")
        cookie = flow.request.headers.get("cookie", "")

        if x_token:
            save_token(x_token, cookie)
            print(f"[Token Updated] {datetime.now():%H:%M:%S}")
```

- [ ] **Step 2: 實作 token_refresher.py**

```python
# token_refresher.py
"""Playwright 自動取得 591 token（備用方案）"""
import asyncio
from datetime import datetime
from playwright.async_api import async_playwright
from db import save_token

async def refresh_token():
    token_data = {"x_token": None, "cookie": None}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            viewport={"width": 1366, "height": 768},
            locale="zh-TW",
            timezone_id="Asia/Taipei",
        )

        def handle_request(request):
            if "rsList" in request.url:
                token_data["x_token"] = request.headers.get("x-token")
                token_data["cookie"] = request.headers.get("cookie")

        page = await context.new_page()
        page.on("request", handle_request)

        await page.goto("https://rent.591.com.tw/")
        await page.wait_for_timeout(6000)

        if token_data["x_token"]:
            save_token(token_data["x_token"], token_data["cookie"])
            print(f"[Token Refreshed via Playwright] {datetime.now():%H:%M:%S}")
        else:
            print("[Warning] Token not captured")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(refresh_token())
```

- [ ] **Step 3: Commit**

```bash
git add mitm_intercept.py token_refresher.py
git commit -m "feat: add token capture via mitmproxy and Playwright"
```

---

## Task 5: 爬取模組 (fetcher.py)

**Files:**
- Create: `fetcher.py`

- [ ] **Step 1: 實作 fetcher.py**

```python
# fetcher.py
"""呼叫 591 租屋 API 取得物件列表"""
import requests
import time
import random
from db import load_token

def build_headers(token: dict) -> dict:
    return {
        "x-token": token["x_token"],
        "cookie": token["cookie"],
        "device": "pc",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://rent.591.com.tw/",
        "Accept": "application/json",
    }

def fetch_page(filters: dict, page: int = 0) -> list:
    token = load_token()
    if not token:
        raise RuntimeError("No token available — run token_refresher.py first")

    params = {
        "is_format_data": 1,
        "is_new_list": 1,
        "type": 1,
        "page": page,
        **{k: v for k, v in filters.items() if k in
           ["region", "section", "rentprice", "kind", "area"]},
    }

    resp = requests.get(
        "https://rent.591.com.tw/home/search/rsList",
        headers=build_headers(token),
        params=params,
        timeout=15,
    )

    if resp.status_code == 200:
        data = resp.json()
        return data.get("data", {}).get("data", [])
    elif resp.status_code in (401, 403):
        raise RuntimeError("Token expired — needs refresh")
    else:
        print(f"[Warning] HTTP {resp.status_code}")
        return []

def fetch_all_pages(filters: dict, max_pages: int = 3) -> list:
    all_listings = []
    for page in range(max_pages):
        items = fetch_page(filters, page)
        if not items:
            break
        all_listings.extend(items)
        time.sleep(random.uniform(2.0, 4.0))
    return all_listings
```

- [ ] **Step 2: Commit**

```bash
git add fetcher.py
git commit -m "feat: add 591 API fetcher with pagination and rate limiting"
```

---

## Task 6: 篩選比對引擎 (matcher.py) — TDD

**Files:**
- Create: `matcher.py`
- Create: `tests/test_matcher.py`

- [ ] **Step 1: 寫 matcher 的失敗測試**

```python
# tests/test_matcher.py
from matcher import listing_matches_filter

SAMPLE_LISTING = {
    "price": 15000,
    "area": 10.5,
    "kind_name": "套房",
    "regionname": "大安區",
    "section_name": "師大",
    "gender_name": "不限",
    "floor": "3/12",
}

def test_matches_when_all_criteria_met():
    config = {"price_min": 10000, "price_max": 20000, "kinds": ["套房"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_when_price_too_high():
    config = {"price_max": 10000}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_when_price_too_low():
    config = {"price_min": 20000}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_wrong_district():
    config = {"districts": ["信義區"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_accepts_matching_district():
    config = {"districts": ["大安區", "信義區"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_wrong_kind():
    config = {"kinds": ["整層"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_floor_too_low():
    config = {"floor_min": 5}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_accepts_floor_high_enough():
    config = {"floor_min": 2}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_area_too_small():
    config = {"area_min": 15.0}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_empty_config_matches_everything():
    assert listing_matches_filter(SAMPLE_LISTING, {}) is True
```

- [ ] **Step 2: 執行測試確認失敗**

```bash
pytest tests/test_matcher.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'matcher'`

- [ ] **Step 3: 實作 matcher.py**

```python
# matcher.py
"""篩選比對引擎 — 純函式，無 DB 依賴"""

def listing_matches_filter(item: dict, config: dict) -> bool:
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    floor_str = item.get("floor", "")

    if config.get("price_min") and price < config["price_min"]:
        return False
    if config.get("price_max") and price > config["price_max"]:
        return False
    if config.get("area_min") and area < config["area_min"]:
        return False
    if config.get("districts") and district not in config["districts"]:
        return False
    if config.get("kinds") and kind not in config["kinds"]:
        return False

    gender = item.get("gender_name", "不限")
    if config.get("gender_limit") and gender not in config["gender_limit"]:
        return False

    if config.get("floor_min") and floor_str:
        try:
            current_floor = int(floor_str.split("/")[0])
            if current_floor < config["floor_min"]:
                return False
        except ValueError:
            pass

    return True
```

- [ ] **Step 4: 執行測試確認通過**

```bash
pytest tests/test_matcher.py -v
```

Expected: 10 tests PASS

- [ ] **Step 5: Commit**

```bash
git add matcher.py tests/test_matcher.py
git commit -m "feat: add filter matching engine with full test coverage"
```

---

## Task 7: 新物件比對引擎 (differ.py)

**Files:**
- Create: `differ.py`
- Create: `tests/test_differ.py`

- [ ] **Step 1: 寫 differ 的失敗測試**

```python
# tests/test_differ.py
from unittest.mock import patch, MagicMock

def make_listing(house_id: str, title: str = "測試物件", price: int = 15000):
    return {
        "houseid": house_id,
        "title": title,
        "price": price,
        "regionname": "大安區",
        "section_name": "師大",
        "address": "台北市大安區...",
        "area": "10.5",
        "floor": "3/12",
        "kind_name": "套房",
        "photo_list": [{"filename": "https://img.example.com/1.jpg"}],
    }

@patch("differ.db")
def test_new_listing_is_returned(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = set()
    mock_db.insert_listing.return_value = None

    listings = [make_listing("111")]
    new = upsert_listings(listings)

    assert len(new) == 1
    assert new[0]["houseid"] == "111"
    mock_db.insert_listing.assert_called_once()

@patch("differ.db")
def test_known_listing_is_not_returned(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = {"222"}
    mock_db.update_last_seen.return_value = None

    listings = [make_listing("222")]
    new = upsert_listings(listings)

    assert len(new) == 0
    mock_db.update_last_seen.assert_called_once_with("222")

@patch("differ.db")
def test_mixed_new_and_known(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = {"222"}
    mock_db.insert_listing.return_value = None
    mock_db.update_last_seen.return_value = None

    listings = [make_listing("111"), make_listing("222"), make_listing("333")]
    new = upsert_listings(listings)

    assert len(new) == 2
    assert mock_db.insert_listing.call_count == 2
    mock_db.update_last_seen.assert_called_once_with("222")
```

- [ ] **Step 2: 執行測試確認失敗**

```bash
pytest tests/test_differ.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'differ'`

- [ ] **Step 3: 實作 differ.py**

```python
# differ.py
"""新物件偵測 — 比對 API 結果與 Supabase 已知物件"""
import json
from datetime import datetime
import db

def upsert_listings(listings: list) -> list:
    """比對後回傳新物件清單"""
    ids = [str(item["houseid"]) for item in listings]
    known = db.get_known_ids(ids)
    now = datetime.now().isoformat()
    new_listings = []

    for item in listings:
        house_id = str(item["houseid"])
        if house_id not in known:
            images = [p["filename"] for p in item.get("photo_list", [])]
            db.insert_listing({
                "id": house_id,
                "title": item.get("title"),
                "price": int(item.get("price", 0)),
                "district": item.get("regionname"),
                "section_name": item.get("section_name"),
                "address": item.get("address"),
                "area": float(item.get("area", 0)),
                "floor": item.get("floor"),
                "kind": item.get("kind_name"),
                "images": images,
                "url": f"https://rent.591.com.tw/rent-detail-{house_id}.html",
                "first_seen": now,
                "last_seen": now,
            })
            new_listings.append(item)
        else:
            db.update_last_seen(house_id)

    return new_listings
```

- [ ] **Step 4: 執行測試確認通過**

```bash
pytest tests/test_differ.py -v
```

Expected: 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add differ.py tests/test_differ.py
git commit -m "feat: add listing differ with Supabase integration"
```

---

## Task 8: LINE Notify 推播模組 (notifier.py)

**Files:**
- Create: `notifier.py`
- Create: `tests/test_notifier.py`

- [ ] **Step 1: 寫 notifier 的失敗測試**

```python
# tests/test_notifier.py
from unittest.mock import patch, MagicMock

SAMPLE_ITEM = {
    "houseid": "12345",
    "title": "近師大漂亮套房",
    "price": 18000,
    "area": 8.5,
    "kind_name": "套房",
    "regionname": "大安區",
    "section_name": "師大",
    "floor": "3/12",
}

@patch("notifier.requests")
def test_push_listing_sends_correct_message(mock_requests):
    from notifier import push_listing
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_requests.post.return_value = mock_resp

    push_listing(SAMPLE_ITEM, "大安套房2萬")

    mock_requests.post.assert_called_once()
    call_data = mock_requests.post.call_args
    message = call_data.kwargs.get("data", call_data[1].get("data", {}))["message"]
    assert "近師大漂亮套房" in message
    assert "$18,000" in message
    assert "大安區" in message

@patch("notifier.db")
def test_already_notified_returns_true(mock_db):
    from notifier import already_notified
    mock_db.is_notified.return_value = True
    assert already_notified("123", 1) is True

@patch("notifier.db")
def test_already_notified_returns_false(mock_db):
    from notifier import already_notified
    mock_db.is_notified.return_value = False
    assert already_notified("123", 1) is False
```

- [ ] **Step 2: 執行測試確認失敗**

```bash
pytest tests/test_notifier.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'notifier'`

- [ ] **Step 3: 實作 notifier.py**

```python
# notifier.py
"""LINE Notify 推播模組"""
import os
import requests
from dotenv import load_dotenv
import db

load_dotenv()

LINE_NOTIFY_TOKEN = os.environ.get("LINE_NOTIFY_TOKEN", "")

def already_notified(listing_id: str, filter_id: int) -> bool:
    return db.is_notified(listing_id, filter_id)

def record_notification(listing_id: str, filter_id: int):
    db.record_notification(listing_id, filter_id)

def push_listing(item: dict, filter_name: str):
    house_id = str(item["houseid"])
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    section = item.get("section_name", "")
    title = item.get("title", "無標題")
    floor = item.get("floor", "?")
    url = f"https://rent.591.com.tw/rent-detail-{house_id}.html"

    message = (
        f"\n🏠 新物件！【{filter_name}】\n"
        f"📌 {title}\n"
        f"💰 ${price:,}/月｜{area}坪｜{kind}\n"
        f"📍 {district} {section}｜{floor}樓\n"
        f"🔗 {url}"
    )

    resp = requests.post(
        "https://notify-api.line.me/api/notify",
        headers={"Authorization": f"Bearer {LINE_NOTIFY_TOKEN}"},
        data={"message": message},
        timeout=10,
    )

    if resp.status_code == 200:
        print(f"[Notified] {title[:30]}")
    else:
        print(f"[Notify Failed] HTTP {resp.status_code}")
```

- [ ] **Step 4: 執行測試確認通過**

```bash
pytest tests/test_notifier.py -v
```

Expected: 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add notifier.py tests/test_notifier.py
git commit -m "feat: add LINE Notify push module with dedup check"
```

---

## Task 9: CLI 篩選條件工具 (add_filter.py)

**Files:**
- Create: `add_filter.py`

- [ ] **Step 1: 實作 add_filter.py**

```python
# add_filter.py
"""CLI 工具：互動式新增篩選條件到 Supabase"""
import json
from db import insert_filter

def prompt_filter():
    print("=== 新增篩選條件 ===\n")

    name = input("篩選名稱（如「大安套房2萬」）: ").strip()
    if not name:
        print("名稱不可為空")
        return

    config = {}

    # 價格
    price_min = input("最低月租（留空不限）: ").strip()
    if price_min:
        config["price_min"] = int(price_min)
    price_max = input("最高月租（留空不限）: ").strip()
    if price_max:
        config["price_max"] = int(price_max)

    # 坪數
    area_min = input("最小坪數（留空不限）: ").strip()
    if area_min:
        config["area_min"] = float(area_min)

    # 行政區
    districts = input("行政區（逗號分隔，如「大安區,信義區」，留空不限）: ").strip()
    if districts:
        config["districts"] = [d.strip() for d in districts.split(",")]

    # 類型
    kinds = input("類型（逗號分隔：整層/套房/雅房/分租套房，留空不限）: ").strip()
    if kinds:
        config["kinds"] = [k.strip() for k in kinds.split(",")]

    # 性別限制
    gender = input("性別限制（逗號分隔：男/女/不限，留空不限）: ").strip()
    if gender:
        config["gender_limit"] = [g.strip() for g in gender.split(",")]

    # 樓層
    floor_min = input("最低樓層（留空不限）: ").strip()
    if floor_min:
        config["floor_min"] = int(floor_min)

    # 591 API 參數
    region = input("縣市代碼（1=台北市，留空預設1）: ").strip()
    config["region"] = int(region) if region else 1

    section_ids = input("591 地區 ID（逗號分隔，如「6,7」，留空不限）: ").strip()
    if section_ids:
        config["section_ids"] = section_ids

    print(f"\n篩選名稱: {name}")
    print(f"設定: {json.dumps(config, ensure_ascii=False, indent=2)}")

    confirm = input("\n確認新增？(y/n): ").strip().lower()
    if confirm == "y":
        insert_filter(name, config)
        print("[OK] 篩選條件已新增到 Supabase")
    else:
        print("[取消]")

if __name__ == "__main__":
    prompt_filter()
```

- [ ] **Step 2: Commit**

```bash
git add add_filter.py
git commit -m "feat: add CLI tool for creating filter conditions"
```

---

## Task 10: 主排程程式 (main.py)

**Files:**
- Create: `main.py`

- [ ] **Step 1: 實作 main.py**

```python
# main.py
"""591 租屋 LINE Bot 主排程"""
import schedule
import time
import asyncio
from datetime import datetime
from fetcher import fetch_all_pages
from differ import upsert_listings
from matcher import listing_matches_filter
from notifier import push_listing, already_notified, record_notification
from token_refresher import refresh_token
from setup_db import init_local_db
from db import get_active_filters

def build_591_params(config: dict) -> dict:
    """將 filter config 轉換為 591 API 參數"""
    params = {}
    if config.get("region"):
        params["region"] = config["region"]
    if config.get("section_ids"):
        params["section"] = config["section_ids"]
    if config.get("price_min") or config.get("price_max"):
        lo = config.get("price_min", "")
        hi = config.get("price_max", "")
        params["rentprice"] = f"{lo}-{hi}"
    if config.get("kinds"):
        kind_map = {"整層": "1", "獨立套房": "2", "分租套房": "3", "雅房": "4"}
        codes = [kind_map.get(k, "") for k in config["kinds"]]
        params["kind"] = ",".join(c for c in codes if c)
    if config.get("area_min"):
        params["area"] = f"{config['area_min']}-"
    return params

def run_scan():
    print(f"\n[{datetime.now():%H:%M:%S}] 開始掃描...")
    filters = get_active_filters()

    for f in filters:
        config = f["config"]
        try:
            api_params = build_591_params(config)
            raw_listings = fetch_all_pages(api_params)
            new_listings = upsert_listings(raw_listings)

            for item in new_listings:
                if listing_matches_filter(item, config):
                    house_id = str(item["houseid"])
                    if not already_notified(house_id, f["id"]):
                        push_listing(item, f["name"])
                        record_notification(house_id, f["id"])
        except RuntimeError as e:
            if "Token expired" in str(e):
                print("[Token Expired] Refreshing...")
                asyncio.run(refresh_token())
            else:
                print(f"[Error] {e}")

    print(f"[{datetime.now():%H:%M:%S}] 掃描完成")

def run_token_refresh():
    print(f"[{datetime.now():%H:%M:%S}] 定時刷新 Token...")
    asyncio.run(refresh_token())

# 排程設定
schedule.every(15).minutes.do(run_scan)
schedule.every(2).hours.do(run_token_refresh)

if __name__ == "__main__":
    print("591 LINE Bot 啟動中...")
    init_local_db()
    run_token_refresh()
    run_scan()
    while True:
        schedule.run_pending()
        time.sleep(30)
```

- [ ] **Step 2: Commit**

```bash
git add main.py
git commit -m "feat: add main scheduler with 15min scan and 2hr token refresh"
```

---

## Task 11: 端對端驗證

- [ ] **Step 1: 確認所有測試通過**

```bash
pytest tests/ -v
```

Expected: All tests PASS

- [ ] **Step 2: 確認 Supabase 連線正常**

```python
python -c "from db import get_supabase; print(get_supabase().table('listings').select('id').limit(1).execute())"
```

Expected: 無錯誤，回傳空資料（`data=[]`）

- [ ] **Step 3: 測試篩選條件新增**

```bash
python add_filter.py
# 輸入測試條件，確認 Supabase Dashboard 可看到資料
```

- [ ] **Step 4: 初次啟動測試**

```bash
python setup_db.py
python token_refresher.py   # 取得初始 token
python main.py              # 啟動排程
```

Expected:
- Token 取得成功
- 首次掃描執行
- 新物件寫入 Supabase
- 符合條件的物件收到 LINE 推播

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "chore: complete initial implementation of 591 LINE Bot with Supabase"
```

---

## 架構總結

```
┌─────────────────────────────────────────────────────────────┐
│                      本機 / VPS                              │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │ Token 取得層  │───▶│  爬取排程層   │───▶│   推播層       │  │
│  │              │    │              │    │               │  │
│  │ • mitmproxy  │    │ • 每15分鐘   │    │ • LINE Notify │  │
│  │ • Playwright │    │   呼叫591 API │    │               │  │
│  └──────────────┘    └──────────────┘    └───────────────┘  │
│          │                   │                              │
│          ▼                   ▼                              │
│  ┌──────────────┐    ┌─────────────────────┐               │
│  │ 本地 SQLite   │    │     Supabase         │               │
│  │              │    │  (PostgreSQL 雲端)    │               │
│  │ • token_cache│    │                      │               │
│  └──────────────┘    │ • listings           │               │
│                      │ • my_filters         │               │
│                      │ • notify_log         │               │
│                      └─────────────────────┘               │
└─────────────────────────────────────────────────────────────┘
```
