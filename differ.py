# differ.py
"""新物件偵測 — 比對 API 結果與 Supabase 已知物件"""
import json
from datetime import datetime
import db

def upsert_listings(listings: list) -> list:
    """比對後回傳新物件清單"""
    ids = [str(item["houseid"]) for item in listings]
    known = db.get_known_ids(ids)
    now = datetime.now().isoformat()
    new_listings = []

    for item in listings:
        house_id = str(item["houseid"])
        if house_id not in known:
            images = [p["filename"] for p in item.get("photo_list", [])]
            db.insert_listing({
                "id": house_id,
                "title": item.get("title"),
                "price": int(item.get("price", 0)),
                "district": item.get("regionname"),
                "section_name": item.get("section_name"),
                "address": item.get("address"),
                "area": float(item.get("area", 0)),
                "floor": item.get("floor"),
                "kind": item.get("kind_name"),
                "images": images,
                "url": item.get("url") or f"https://rent.591.com.tw/{house_id}",
                "first_seen": now,
                "last_seen": now,
            })
            new_listings.append(item)
        else:
            db.update_last_seen(house_id)

    return new_listings
