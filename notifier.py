# notifier.py
"""推播模組：LINE Messaging API（Flex Message）+ Discord Webhook"""
import json
import os
import requests
from dotenv import load_dotenv
import db

load_dotenv()

LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_USER_ID = os.environ.get("LINE_USER_ID", "")
LINE_PUSH_ENDPOINT = "https://api.line.me/v2/bot/message/push"

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")


def already_notified(listing_id: str, filter_id: int) -> bool:
    return db.is_notified(listing_id, filter_id)


def record_notification(listing_id: str, filter_id: int, status: str = "sent"):
    db.record_notification(listing_id, filter_id, status)


def _first_image(item: dict) -> str | None:
    photos = item.get("photo_list") or []
    if photos and isinstance(photos[0], dict):
        return photos[0].get("filename") or photos[0].get("url")
    images = item.get("images")
    if isinstance(images, str):
        try:
            arr = json.loads(images)
            return arr[0] if arr else None
        except json.JSONDecodeError:
            return None
    if isinstance(images, list) and images:
        return images[0]
    return None


# ── LINE ──────────────────────────────────────────────────────────────────────

def build_flex_message(item: dict, filter_name: str) -> dict:
    house_id = str(item["houseid"])
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    section = item.get("section_name", "")
    title = item.get("title", "無標題")
    floor = item.get("floor", "?")
    url = item.get("url") or f"https://rent.591.com.tw/{house_id}"
    image_url = _first_image(item)

    body_contents = [
        {"type": "text", "text": title, "weight": "bold", "size": "lg", "wrap": True},
        {
            "type": "box",
            "layout": "vertical",
            "margin": "md",
            "spacing": "sm",
            "contents": [
                {
                    "type": "box",
                    "layout": "baseline",
                    "spacing": "sm",
                    "contents": [
                        {"type": "text", "text": "租金", "color": "#aaaaaa", "size": "sm", "flex": 2},
                        {"type": "text", "text": f"${price:,}/月", "wrap": True, "color": "#e74c3c", "size": "sm", "flex": 5, "weight": "bold"},
                    ],
                },
                {
                    "type": "box",
                    "layout": "baseline",
                    "spacing": "sm",
                    "contents": [
                        {"type": "text", "text": "類型", "color": "#aaaaaa", "size": "sm", "flex": 2},
                        {"type": "text", "text": f"{kind}｜{area}坪｜{floor}樓", "wrap": True, "color": "#666666", "size": "sm", "flex": 5},
                    ],
                },
                {
                    "type": "box",
                    "layout": "baseline",
                    "spacing": "sm",
                    "contents": [
                        {"type": "text", "text": "位置", "color": "#aaaaaa", "size": "sm", "flex": 2},
                        {"type": "text", "text": f"{district} {section}", "wrap": True, "color": "#666666", "size": "sm", "flex": 5},
                    ],
                },
            ],
        },
    ]

    bubble: dict = {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "contents": [
                {"type": "text", "text": f"🏠 新物件｜{filter_name}", "weight": "bold", "color": "#ffffff", "size": "sm"},
            ],
            "backgroundColor": "#27ae60",
            "paddingAll": "12px",
        },
        "body": {"type": "box", "layout": "vertical", "contents": body_contents},
        "footer": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#27ae60",
                    "action": {"type": "uri", "label": "查看物件", "uri": url},
                }
            ],
        },
    }

    if image_url:
        bubble["hero"] = {
            "type": "image",
            "url": image_url,
            "size": "full",
            "aspectRatio": "20:13",
            "aspectMode": "cover",
            "action": {"type": "uri", "uri": url},
        }

    return {
        "type": "flex",
        "altText": f"🏠 新物件：{title} ${price:,}/月",
        "contents": bubble,
    }


def _push_line(item: dict, filter_name: str) -> bool:
    if not LINE_CHANNEL_ACCESS_TOKEN or not LINE_USER_ID:
        return False

    payload = {
        "to": LINE_USER_ID,
        "messages": [build_flex_message(item, filter_name)],
    }
    resp = requests.post(
        LINE_PUSH_ENDPOINT,
        headers={
            "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        },
        data=json.dumps(payload),
        timeout=10,
    )
    if resp.status_code == 200:
        return True
    print(f"[LINE Failed] HTTP {resp.status_code} {resp.text[:100]}")
    return False


# ── Discord ───────────────────────────────────────────────────────────────────

def build_discord_embed(item: dict, filter_name: str) -> dict:
    house_id = str(item["houseid"])
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    section = item.get("section_name", "")
    title = item.get("title", "無標題")
    floor = item.get("floor", "?")
    url = item.get("url") or f"https://rent.591.com.tw/{house_id}"
    image_url = _first_image(item)
    metro_desc = item.get("metro_desc", "")
    metro_dist = item.get("metro_distance_m", 0)

    embed: dict = {
        "title": title,
        "url": url,
        "color": 0x27AE60,
        "author": {"name": f"🏠 新物件｜{filter_name}"},
        "fields": [
            {"name": "租金", "value": f"**${price:,}/月**", "inline": True},
            {"name": "類型", "value": f"{kind}｜{area}坪", "inline": True},
            {"name": "樓層", "value": floor or "?", "inline": True},
            {"name": "地點", "value": f"{district} {section}".strip(), "inline": True},
        ],
    }

    if metro_desc and metro_dist:
        embed["fields"].append({
            "name": "捷運", "value": f"{metro_desc} {metro_dist}m", "inline": True
        })

    if image_url:
        embed["image"] = {"url": image_url}

    return embed


def _push_discord(item: dict, filter_name: str) -> bool:
    if not DISCORD_WEBHOOK_URL:
        return False

    payload = {"embeds": [build_discord_embed(item, filter_name)]}
    resp = requests.post(
        DISCORD_WEBHOOK_URL,
        json=payload,
        timeout=10,
    )
    if resp.status_code in (200, 204):
        return True
    print(f"[Discord Failed] HTTP {resp.status_code} {resp.text[:100]}")
    return False


# ── 統一入口 ──────────────────────────────────────────────────────────────────

def push_listing(item: dict, filter_name: str) -> bool:
    """同時推播到 LINE 和 Discord（各自獨立，任一成功即回傳 True）"""
    title = item.get("title", "")[:30]

    line_ok = _push_line(item, filter_name)
    discord_ok = _push_discord(item, filter_name)

    if line_ok or discord_ok:
        channels = " + ".join(filter(None, [
            "LINE" if line_ok else "",
            "Discord" if discord_ok else "",
        ]))
        print(f"[Notified:{channels}] {title}")
        return True

    if not LINE_CHANNEL_ACCESS_TOKEN and not DISCORD_WEBHOOK_URL:
        print("[Notify Failed] 未設定任何推播管道")
    return False


def push_text(text: str) -> bool:
    """純文字推播，LINE + Discord 同時送（測試 / 錯誤通知用）"""
    line_ok = False
    discord_ok = False

    if LINE_CHANNEL_ACCESS_TOKEN and LINE_USER_ID:
        resp = requests.post(
            LINE_PUSH_ENDPOINT,
            headers={
                "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}",
                "Content-Type": "application/json",
            },
            data=json.dumps({
                "to": LINE_USER_ID,
                "messages": [{"type": "text", "text": text}],
            }),
            timeout=10,
        )
        line_ok = resp.status_code == 200

    if DISCORD_WEBHOOK_URL:
        resp = requests.post(
            DISCORD_WEBHOOK_URL,
            json={"content": text},
            timeout=10,
        )
        discord_ok = resp.status_code in (200, 204)

    return line_ok or discord_ok
