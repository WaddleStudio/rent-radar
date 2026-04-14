"""探針：用目前的 token 打一次 591 新 API，印出回傳結構。
用法：
  1. 先跑 `uv run python token_refresher.py` 拿 token
  2. `uv run python probe_api.py`
"""
import json
import time

import requests

from db import load_token
from fetcher import API_ENDPOINT, build_headers


def main():
    token = load_token()
    if not token:
        print("[Error] 沒有 token，請先跑 token_refresher.py")
        return

    params = {
        "timestamp": int(time.time() * 1000),
        "regionid": 1,
        "kind": 0,
        "firstRow": 0,
    }

    resp = requests.get(
        API_ENDPOINT,
        headers=build_headers(token),
        params=params,
        timeout=15,
    )

    print(f"Status: {resp.status_code}")
    print(f"URL: {resp.url}")

    if resp.status_code != 200:
        print(f"Body: {resp.text[:500]}")
        return

    body = resp.json()
    print(f"\nTop-level keys: {list(body.keys())}")

    data = body.get("data", {})
    if isinstance(data, dict):
        print(f"data keys: {list(data.keys())}")
        for key in ("items", "data", "list"):
            items = data.get(key)
            if isinstance(items, list) and items:
                print(f"\n找到 items 在 data['{key}']，共 {len(items)} 筆")
                print(f"\n第一筆物件的所有欄位:")
                first = items[0]
                for k, v in first.items():
                    preview = json.dumps(v, ensure_ascii=False)[:80]
                    print(f"  {k}: {preview}")
                return

    print("\n[Warning] 找不到物件陣列，完整 response 前 800 字:")
    print(json.dumps(body, ensure_ascii=False, indent=2)[:800])


if __name__ == "__main__":
    main()
