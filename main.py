# main.py
"""591 租屋 LINE Bot 主排程"""
import schedule
import time
import asyncio
from datetime import datetime
import requests.exceptions
from fetcher import fetch_all_pages
from differ import upsert_listings
from matcher import listing_matches_filter
from notifier import push_listing, already_notified, record_notification
from token_refresher import refresh_token
from setup_db import init_local_db
from db import get_active_filters


def run_scan():
    print(f"\n[{datetime.now():%H:%M:%S}] 開始掃描...")
    filters = get_active_filters()

    for f in filters:
        config = f["config"]
        try:
            raw_listings = fetch_all_pages(config)
            new_listings = upsert_listings(raw_listings)

            for item in new_listings:
                if listing_matches_filter(item, config):
                    house_id = str(item["houseid"])
                    if not already_notified(house_id, f["id"]):
                        if push_listing(item, f["name"]):
                            record_notification(house_id, f["id"])
        except requests.exceptions.ConnectionError as e:
            print(f"[Network Error] 網路暫時中斷，下一輪自動重試：{e.__class__.__name__}")
        except RuntimeError as e:
            if "Token expired" in str(e):
                print("[Token Expired] Refreshing...")
                asyncio.run(refresh_token())
            else:
                print(f"[Error] {e}")
        except Exception as e:
            print(f"[Unexpected Error] {e.__class__.__name__}: {e}")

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
