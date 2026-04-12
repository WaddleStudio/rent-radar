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
