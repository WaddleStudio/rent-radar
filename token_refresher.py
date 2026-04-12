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
