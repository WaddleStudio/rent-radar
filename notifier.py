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
