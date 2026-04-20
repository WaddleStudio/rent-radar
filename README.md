# rent-radar

591 租屋自動監控機器人，每 15 分鐘掃描新物件，透過 **LINE Messaging API** 和 **Discord Webhook** 即時推播符合條件的物件。

## 架構

```
591 BFF API → fetcher → differ → matcher → notifier
                  ↕                            ↕
            Supabase listings           LINE / Discord
```

| 模組 | 功能 |
|------|------|
| `fetcher.py` | 呼叫 591 BFF API，抓取物件列表並標準化欄位 |
| `differ.py` | 比對 Supabase，找出新物件 |
| `matcher.py` | 依篩選條件過濾物件（價格、坪數、樓層、捷運距離等） |
| `notifier.py` | 推播到 LINE（Flex Message）和 Discord（Embed） |
| `token_refresher.py` | 使用 Playwright 自動刷新 591 T591_TOKEN |
| `db.py` | Supabase（物件、篩選條件、推播紀錄）+ 本地 SQLite（Token 快取） |

## 快速開始

### 1. 安裝依賴

```bash
uv sync
uv run playwright install chromium
```

### 2. 設定環境變數

複製 `.env.example` 並填入：

```bash
cp .env.example .env
```

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
LINE_CHANNEL_ACCESS_TOKEN=your-line-channel-access-token
LINE_USER_ID=your-line-user-id
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
```

> LINE 和 Discord 擇一設定即可，兩者可同時開啟。

### 3. 初始化資料庫

```bash
uv run python setup_db.py
```

### 4. 取得 591 Token

```bash
uv run python token_refresher.py
```

### 5. 啟動排程

```bash
uv run python main.py
```

- 每 **15 分鐘**掃描一次
- 每 **2 小時**自動刷新 Token

## 篩選條件

篩選條件儲存在 Supabase `my_filters` 表，`config` 欄位支援以下 key：

| Key | 說明 | 範例 |
|-----|------|------|
| `region` | 縣市 ID | `1`（台北市） |
| `section_ids` | 行政區 ID 列表 | `[4233, 4234]` |
| `kinds` | 類型 | `["整層住家"]` |
| `price_min` / `price_max` | 租金範圍（元/月） | `20000` / `35000` |
| `area_min` | 最小坪數 | `15` |
| `floor_min` | 最低樓層 | `3` |
| `gender_limit` | 性別限制 | `["男", "不限"]` |
| `notice` | 特殊排除 | `"not_cover"`（排除頂樓加蓋） |
| `metro_stations` | 捷運站名列表 | `["善導寺", "忠孝新生"]` |
| `metro_max_distance` | 捷運距離上限（公尺） | `500` |
| `layout` | 房數 | `2` |
| `stations` | 捷運站 ID 列表 | `[306, 307]` |

## Supabase 資料表

- **`listings`** — 已知物件（去重用）
- **`my_filters`** — 篩選條件（`is_active=true` 才掃描）
- **`notify_log`** — 推播紀錄（避免重複推播）
- **`token_cache`**（本地 SQLite）— 591 Token 快取

## 部署到 Oracle Cloud（永久免費）

參考 [`oracle_cloud_setup.md`](./oracle_cloud_setup.md) 完整步驟，使用 systemd 讓機器人在背景常駐執行。

```bash
sudo systemctl start rent-radar
sudo journalctl -u rent-radar -f
```

## 測試

```bash
uv run pytest
```

## 環境需求

- Python 3.11–3.13（建議 3.12）
- [uv](https://github.com/astral-sh/uv) 套件管理器
