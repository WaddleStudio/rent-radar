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
