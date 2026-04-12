# 591 租屋推播 LINE Bot — 完整專案規格說明書
### Version 1.0 | 2026-04-12 | 個人使用版

---

## 1. 專案概述

### 1.1 一句話定位
**監控 591 租屋網的新上架物件，符合自訂條件時立即推播 LINE 通知，讓你第一時間看到符合需求的物件。**

### 1.2 問題陳述
591 租屋網沒有原生的「新物件通知」功能，使用者必須手動重整頁面才能發現新上架物件。在租屋市場競爭激烈的台北，好物件往往數小時內就被預約，人工監控根本來不及。

### 1.3 解決方案
在本機（或小型 VPS）跑一個 Python 排程服務，每 15 分鐘：
1. 用攔截到的真實瀏覽器 token 呼叫 591 API
2. 比對本地 SQLite 資料庫，找出新物件
3. 透過 LINE Notify 推播符合條件的物件

### 1.4 使用範圍
**個人使用，不商業化、不轉售資料。**

---

## 2. 系統架構

```
┌─────────────────────────────────────────────────────────────┐
│                      本機 / VPS                              │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │ Token 取得層  │───▶│  爬取排程層   │───▶│   推播層       │  │
│  │              │    │              │    │               │  │
│  │ • mitmproxy  │    │ • 每15分鐘   │    │ • LINE Notify │  │
│  │   攔截請求   │    │   呼叫591 API │    │ • Flex Message│  │
│  │ • 或 PW 開   │    │ • Diff 比對  │    │               │  │
│  │   瀏覽器取   │    │ • 寫入 SQLite │    │               │  │
│  │   token      │    │              │    │               │  │
│  └──────────────┘    └──────────────┘    └───────────────┘  │
│          │                   │                              │
│          └──────────┬────────┘                              │
│                     ▼                                       │
│              ┌─────────────┐                                │
│              │   SQLite DB  │                               │
│              │              │                               │
│              │ • listings   │                               │
│              │ • my_filters │                               │
│              │ • notify_log │                               │
│              └─────────────┘                                │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    LINE Notify → 你的手機
```

---

## 3. 技術選型

| 層 | 選擇 | 原因 |
|---|---|---|
| 語言 | Python 3.11 | 快速開發，生態豐富 |
| Token 取得 | mitmproxy（主）/ Playwright（備） | 使用真實瀏覽器請求繞過 Cloudflare |
| HTTP 請求 | requests | 輕量，拿到 token 後直接打 API |
| 排程 | schedule | 簡單的 Python 排程庫，夠用 |
| 資料庫 | SQLite | 個人用，零運維，file-based |
| 推播 | LINE Notify | 免費、設定最簡，個人使用首選 |
| 部署 | 本機常駐 / 小型 VPS | 不需要雲端服務費用 |

---

## 4. 反爬蟲分析與對策

### 4.1 591 防護層級

| 防護層 | 技術 | 對策 |
|---|---|---|
| CDN 層 | Cloudflare Bot Management | 使用真實瀏覽器產生的 token，不模擬 |
| 請求驗證 | `x-token` header（動態生成） | 攔截真實請求取得 token |
| Session | `PHPSESSID` + `591_new_session` | 一併攔截 cookie |
| IP 封鎖 | Datacenter IP 快速封鎖 | 本機住宅 IP 即可，無需 proxy |
| 行為偵測 | Request timing、順序 | 加入隨機延遲，降低頻率 |

### 4.2 Token 生命週期

- `x-token` 有效期：約 2-4 小時
- 需要定時刷新：建議每 2 小時重新取得
- 取得方式：A. mitmproxy 背景監聽（自動）B. Playwright 定時開瀏覽器（半自動）

---

## 5. 資料模型

### 5.1 SQLite Schema

```sql
-- 物件主表
CREATE TABLE listings (
    id            TEXT PRIMARY KEY,      -- 591 house_id
    title         TEXT,
    price         INTEGER,               -- 月租金（元）
    district      TEXT,                  -- 行政區（如「大安區」）
    section_name  TEXT,                  -- 更細的地區（如「師大」）
    address       TEXT,
    area          REAL,                  -- 坪數
    floor         TEXT,                  -- 樓層（如「3/12」）
    kind          TEXT,                  -- 整層/套房/雅房/分租套房
    gender_limit  TEXT,                  -- 男/女/不限
    pet_allowed   INTEGER DEFAULT 0,     -- 0/1
    amenities     TEXT,                  -- JSON，例如 {"parking":true}
    images        TEXT,                  -- JSON array of URLs
    url           TEXT,
    first_seen    TEXT,                  -- ISO 8601
    last_seen     TEXT,
    is_active     INTEGER DEFAULT 1      -- 1=還在線上，0=已下架
);

-- 篩選條件（可存多組）
CREATE TABLE my_filters (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,           -- 自訂名稱，如「大安套房預算2萬」
    is_active   INTEGER DEFAULT 1,
    config      TEXT NOT NULL            -- JSON（見 §6.2）
);

-- 推播紀錄（避免重複通知）
CREATE TABLE notify_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id    TEXT NOT NULL,
    filter_id     INTEGER NOT NULL,
    sent_at       TEXT NOT NULL,
    status        TEXT DEFAULT 'sent'    -- sent / failed
);

-- Token 快取
CREATE TABLE token_cache (
    id          INTEGER PRIMARY KEY CHECK (id = 1),  -- 只允許一筆
    x_token     TEXT NOT NULL,
    cookie      TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
```

### 5.2 591 API 回傳欄位對應

| 591 欄位 | 本地欄位 | 說明 |
|---|---|---|
| `houseid` | `id` | 唯一識別 |
| `title` | `title` | 物件標題 |
| `price` | `price` | 月租金 |
| `section_name` | `district` | 行政區 |
| `area` | `area` | 坪數 |
| `kind_name` | `kind` | 租屋類型 |
| `floor` | `floor` | 樓層 |
| `photo_list[0]` | `images` | 縮圖 URL |

---

## 6. 核心功能規格

### 6.1 Token 取得：mitmproxy 方案（主要）

```python
# mitm_intercept.py
# 啟動方式：mitmproxy -s mitm_intercept.py --listen-port 8080
# Chrome 設定代理：127.0.0.1:8080

from mitmproxy import http
import json, sqlite3
from datetime import datetime

TARGET_URL = "rent.591.com.tw/home/search/rsList"

def request(flow: http.HTTPFlow):
    if TARGET_URL in flow.request.pretty_url:
        x_token = flow.request.headers.get("x-token", "")
        cookie = flow.request.headers.get("cookie", "")

        if x_token:
            db = sqlite3.connect("591.db")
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
            print(f"[Token Updated] {datetime.now():%H:%M:%S}")
```

### 6.2 Token 取得：Playwright 方案（備用，當 mitmproxy 不可用時）

```python
# token_refresher.py
import asyncio, json, sqlite3
from datetime import datetime
from playwright.async_api import async_playwright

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
        await page.wait_for_timeout(6000)  # 等頁面發出 XHR

        if token_data["x_token"]:
            db = sqlite3.connect("591.db")
            db.execute("""
                INSERT INTO token_cache (id, x_token, cookie, updated_at)
                VALUES (1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    x_token = excluded.x_token,
                    cookie = excluded.cookie,
                    updated_at = excluded.updated_at
            """, (token_data["x_token"], token_data["cookie"],
                  datetime.now().isoformat()))
            db.commit()
            db.close()
            print(f"[Token Refreshed via Playwright] {datetime.now():%H:%M:%S}")
        else:
            print("[Warning] Token not captured — 591 may have changed its request flow")

        await browser.close()

# 每 2 小時執行一次
if __name__ == "__main__":
    asyncio.run(refresh_token())
```

### 6.3 篩選條件格式（`config` JSON）

```json
{
  "price_min": 10000,
  "price_max": 20000,
  "area_min": 8.0,
  "districts": ["大安區", "信義區", "中正區"],
  "kinds": ["套房", "分租套房"],
  "gender_limit": ["不限", "男"],
  "pet_allowed": false,
  "floor_min": 2,
  "amenities_required": ["washing_machine", "air_conditioner"],
  "region": 1,
  "section_ids": "6,7"
}
```

| 欄位 | 類型 | 說明 |
|---|---|---|
| `price_min/max` | int | 月租金範圍（元） |
| `area_min` | float | 最小坪數 |
| `districts` | array | 行政區白名單（空陣列 = 不限） |
| `kinds` | array | 類型：整層/套房/雅房/分租套房 |
| `gender_limit` | array | 性別限制白名單 |
| `pet_allowed` | bool/null | null = 不限 |
| `floor_min` | int/null | 最低樓層（null = 不限） |
| `amenities_required` | array | 必備設施 |
| `region` | int | 縣市代碼（1=台北市） |
| `section_ids` | string | 591 地區 ID，逗號分隔 |

### 6.4 爬取核心邏輯

```python
# fetcher.py
import requests, sqlite3, json, time, random
from datetime import datetime

def load_token() -> dict:
    db = sqlite3.connect("591.db")
    row = db.execute("SELECT x_token, cookie FROM token_cache WHERE id = 1").fetchone()
    db.close()
    if not row:
        raise RuntimeError("No token available — run token_refresher.py first")
    return {"x_token": row[0], "cookie": row[1]}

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
        time.sleep(random.uniform(2.0, 4.0))  # 隨機延遲，降低被偵測風險
    return all_listings
```

### 6.5 新物件比對引擎

```python
# differ.py
import sqlite3
from datetime import datetime

def upsert_listings(listings: list) -> list:
    """
    回傳新物件清單（first_seen == now）
    """
    db = sqlite3.connect("591.db")
    now = datetime.now().isoformat()
    new_listings = []

    # 先查已知 ID
    ids = [str(item["houseid"]) for item in listings]
    placeholders = ",".join("?" * len(ids))
    known = {
        row[0] for row in db.execute(
            f"SELECT id FROM listings WHERE id IN ({placeholders})", ids
        )
    }

    for item in listings:
        house_id = str(item["houseid"])
        images = json.dumps([p["filename"] for p in item.get("photo_list", [])])

        if house_id not in known:
            # 新物件
            db.execute("""
                INSERT INTO listings
                (id, title, price, district, section_name, address, area,
                 floor, kind, images, url, first_seen, last_seen)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                house_id,
                item.get("title"),
                int(item.get("price", 0)),
                item.get("regionname"),
                item.get("section_name"),
                item.get("address"),
                float(item.get("area", 0)),
                item.get("floor"),
                item.get("kind_name"),
                images,
                f"https://rent.591.com.tw/rent-detail-{house_id}.html",
                now, now,
            ))
            new_listings.append(item)
        else:
            # 已知物件，更新 last_seen
            db.execute(
                "UPDATE listings SET last_seen = ? WHERE id = ?",
                (now, house_id)
            )

    db.commit()
    db.close()
    return new_listings
```

### 6.6 篩選比對引擎

```python
# matcher.py

def listing_matches_filter(item: dict, config: dict) -> bool:
    """
    純記憶體比對，O(1) per listing
    """
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    floor_str = item.get("floor", "")

    # 價格
    if config.get("price_min") and price < config["price_min"]:
        return False
    if config.get("price_max") and price > config["price_max"]:
        return False

    # 坪數
    if config.get("area_min") and area < config["area_min"]:
        return False

    # 行政區
    if config.get("districts") and district not in config["districts"]:
        return False

    # 類型
    if config.get("kinds") and kind not in config["kinds"]:
        return False

    # 性別限制
    gender = item.get("gender_name", "不限")
    if config.get("gender_limit") and gender not in config["gender_limit"]:
        return False

    # 樓層（格式如 "3/12"，取分子）
    if config.get("floor_min") and floor_str:
        try:
            current_floor = int(floor_str.split("/")[0])
            if current_floor < config["floor_min"]:
                return False
        except ValueError:
            pass

    return True
```

### 6.7 LINE Notify 推播

```python
# notifier.py
import requests, sqlite3
from datetime import datetime

LINE_NOTIFY_TOKEN = "你的 LINE Notify Token"  # 存到 config.py 或 .env

def already_notified(listing_id: str, filter_id: int) -> bool:
    db = sqlite3.connect("591.db")
    row = db.execute(
        "SELECT id FROM notify_log WHERE listing_id = ? AND filter_id = ?",
        (listing_id, filter_id)
    ).fetchone()
    db.close()
    return row is not None

def record_notification(listing_id: str, filter_id: int):
    db = sqlite3.connect("591.db")
    db.execute(
        "INSERT INTO notify_log (listing_id, filter_id, sent_at) VALUES (?, ?, ?)",
        (listing_id, filter_id, datetime.now().isoformat())
    )
    db.commit()
    db.close()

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

---

## 7. 排程主程式

```python
# main.py
import schedule, time, sqlite3, json
from datetime import datetime
from fetcher import fetch_all_pages, build_591_params
from differ import upsert_listings
from matcher import listing_matches_filter
from notifier import push_listing, already_notified, record_notification
from token_refresher import refresh_token
import asyncio

def load_active_filters() -> list:
    db = sqlite3.connect("591.db")
    rows = db.execute(
        "SELECT id, name, config FROM my_filters WHERE is_active = 1"
    ).fetchall()
    db.close()
    return [{"id": r[0], "name": r[1], "config": json.loads(r[2])} for r in rows]

def run_scan():
    print(f"\n[{datetime.now():%H:%M:%S}] 開始掃描...")
    filters = load_active_filters()

    for f in filters:
        config = f["config"]
        try:
            raw_listings = fetch_all_pages(config)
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
    run_token_refresh()   # 啟動時先取一次 token
    run_scan()            # 啟動時先掃一次
    while True:
        schedule.run_pending()
        time.sleep(30)
```

---

## 8. 目錄結構

```
591-linebot/
│
├── main.py                  # 主排程進入點
├── fetcher.py               # 呼叫 591 API
├── differ.py                # 新物件比對邏輯
├── matcher.py               # 篩選條件比對
├── notifier.py              # LINE Notify 推播
├── token_refresher.py       # Playwright token 刷新（備用）
├── mitm_intercept.py        # mitmproxy 攔截腳本（主要）
├── setup_db.py              # 初始化 SQLite schema
├── add_filter.py            # CLI 工具：新增篩選條件
│
├── config.py                # Token、設定（不進 git）
├── .gitignore               # 排除 config.py、591.db
│
└── 591.db                   # SQLite 資料庫（自動建立）
```

---

## 9. 初始設定流程

### Step 1：環境安裝

```bash
pip install requests playwright schedule mitmproxy
playwright install chromium
```

### Step 2：初始化資料庫

```bash
python setup_db.py
```

### Step 3：取得 LINE Notify Token

1. 前往 https://notify-bot.line.me/my/
2. 產生「個人存取 token」
3. 填入 `config.py`：

```python
# config.py
LINE_NOTIFY_TOKEN = "你的token"
```

### Step 4：取得初始 591 Token（二選一）

**方案 A — mitmproxy（推薦，之後自動維護）：**
```bash
# 1. 啟動 mitmproxy
mitmproxy -s mitm_intercept.py --listen-port 8080

# 2. Chrome 設定代理 127.0.0.1:8080
# 3. 打開 https://rent.591.com.tw/ 隨便逛一下
# 4. mitmproxy 終端機會顯示 [Token Updated]
```

**方案 B — Playwright（簡單，手動刷新）：**
```bash
python token_refresher.py
# 會開啟 Chrome，等幾秒後自動關閉
```

### Step 5：設定篩選條件

```bash
python add_filter.py
# 互動式 CLI，輸入條件後存入 DB
```

或直接編輯 DB：
```python
import sqlite3, json
db = sqlite3.connect("591.db")
db.execute("""
    INSERT INTO my_filters (name, config)
    VALUES ('大安套房2萬以內', ?)
""", (json.dumps({
    "price_max": 20000,
    "area_min": 8,
    "districts": ["大安區"],
    "kinds": ["套房", "分租套房"],
    "region": 1,
}),))
db.commit()
```

### Step 6：啟動

```bash
python main.py
```

### Step 7：設定開機自動啟動（Windows）

建立 `start_591bot.bat`：
```bat
@echo off
cd /d C:\path\to\591-linebot
python main.py
```

加入 Windows 工作排程器，或設定為開機啟動項目。

---

## 10. 風險與限制

| 風險 | 等級 | 說明 |
|---|---|---|
| Token 失效導致停止通知 | 🟡 中 | mitmproxy 方案可自動更新；Playwright 方案需 2hr 定時跑 |
| 591 更新 API 端點或格式 | 🟡 中 | 需手動更新 fetcher.py，通常幾天內可修復 |
| 爬取頻率過高被 IP 封鎖 | 🟢 低 | 15 分鐘一次 + 隨機延遲，住宅 IP 不易被封 |
| 漏掉物件（只抓前幾頁） | 🟢 低 | 預設抓 3 頁（約 60 筆），新物件通常在第 1 頁 |
| 下架物件未更新狀態 | 🟢 低 | 個人用途，只需知道「有沒有新的」，下架偵測非必要 |

---

## 11. 未來可擴充功能（個人用）

| 功能 | 難度 | 說明 |
|---|---|---|
| 每日摘要推播 | 低 | 每天早上推播過去 24hr 的新物件數量統計 |
| 物件下架偵測 | 低 | last_seen 超過 24hr 標記 is_active = 0 |
| 圖片縮圖嵌入 | 低 | LINE Notify 支援附圖，直接帶第一張縮圖 |
| 多組篩選條件同時監控 | 已支援 | my_filters 表可存多組 |
| 捷運距離計算 | 中 | 接 Google Maps Distance Matrix API |
| LINE Bot（非 Notify）| 中 | 升級為雙向對話，支援指令查詢 |
| 591 以外的房源（好房網、樂屋網）| 高 | 需各別實作 fetcher |

---

*Owner: Alan（個人使用）| Created: 2026-04-12 | Status: Spec 完成，待實作*
*Tech Stack: Python / requests / Playwright / mitmproxy / SQLite / LINE Notify*
*Repo: 私人（不對外公開）*
