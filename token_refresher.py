# token_refresher.py
"""用 Playwright 從真實瀏覽器取得 591 的 session cookie 與 deviceid。

新版 591 (2026+) 不再用 x-token 簽章，只需要:
  1. T591_TOKEN cookie 的值 (= deviceid header)
  2. 完整的 cookie 字串 (同源請求帶的那一整包)

首頁載入後就會被 set 這些 cookie，不需要等特定 API。
"""
import asyncio
from datetime import datetime
from playwright.async_api import async_playwright
from db import save_token


def cookies_to_header(cookies: list[dict]) -> str:
    return "; ".join(f"{c['name']}={c['value']}" for c in cookies)


async def refresh_token():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/146.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
            locale="zh-TW",
            timezone_id="Asia/Taipei",
        )

        page = await context.new_page()

        try:
            await page.goto("https://rent.591.com.tw/", wait_until="domcontentloaded", timeout=30000)
        except Exception as e:
            print(f"[Goto Warning] {e}")

        # 等 JS 設定 cookie（包括 T591_TOKEN）
        await page.wait_for_timeout(3000)

        cookies = await context.cookies("https://rent.591.com.tw/")

        t591_token = next(
            (c["value"] for c in cookies if c["name"] == "T591_TOKEN"),
            None,
        )

        if not t591_token:
            print("[Warning] T591_TOKEN not found in cookies")
            print(f"[Debug] cookies seen: {[c['name'] for c in cookies]}")
            await browser.close()
            return False

        cookie_header = cookies_to_header(cookies)
        save_token(t591_token, cookie_header)
        print(f"[Token Refreshed] {datetime.now():%H:%M:%S}")
        print(f"  T591_TOKEN: {t591_token}")
        print(f"  cookie fields: {len(cookies)}")

        await browser.close()
        return True


if __name__ == "__main__":
    ok = asyncio.run(refresh_token())
    raise SystemExit(0 if ok else 1)
