# fetcher.py
"""呼叫 591 租屋 API 取得物件列表

新版 API (2026+): https://bff-house.591.com.tw/v3/web/rent/list
不再使用 x-token 簽章，改用 T591_TOKEN cookie + deviceid header。
"""
import random
import time

import requests

from db import load_token

API_ENDPOINT = "https://bff-house.591.com.tw/v3/web/rent/list"
PAGE_SIZE = 30  # 591 固定每頁 30 筆

# 591 kind 代碼(名稱 → 整數)
KIND_CODE = {
    "整層住家": 1,
    "獨立套房": 2,
    "分租套房": 3,
    "雅房": 4,
    # 常見別名
    "整層": 1,
    "套房": 2,
}


def _parse_price(raw) -> int:
    if raw is None:
        return 0
    if isinstance(raw, (int, float)):
        return int(raw)
    digits = "".join(ch for ch in str(raw) if ch.isdigit())
    return int(digits) if digits else 0


def _parse_district_section(address: str) -> tuple[str, str]:
    """新 API 的 address 形如 '中山區-中山北路一段33巷'，第一段是行政區。"""
    if not address:
        return "", ""
    if "-" in address:
        district, rest = address.split("-", 1)
        return district.strip(), rest.strip()
    return address.strip(), ""


def _normalize_floor(floor_name: str) -> str:
    """'6F/23F' → '6/23'，相容 matcher.floor_min 的整數解析。"""
    if not floor_name:
        return ""
    return floor_name.replace("F", "").replace("f", "")


def normalize_listing(raw: dict) -> dict:
    """把 bff-house API 回傳的物件轉成下游模組在用的舊 schema。"""
    address = raw.get("address", "") or ""
    district, section = _parse_district_section(address)
    photos = raw.get("photoList") or []
    if isinstance(photos, list):
        photo_list = [{"filename": u} for u in photos if isinstance(u, str)]
    else:
        photo_list = []

    # 頂樓加蓋判斷：floor_name 以「頂」開頭，或 tags 含「頂樓加蓋」
    floor_name = raw.get("floor_name", "") or ""
    tags = raw.get("tags") or []
    is_top_floor_addition = (
        floor_name.startswith("頂")
        or "頂樓加蓋" in tags
    )

    # 捷運資訊
    surrounding = raw.get("surrounding") or {}
    metro_desc = surrounding.get("desc", "")          # e.g. "距善導寺"
    metro_distance_str = surrounding.get("distance", "")  # e.g. "409公尺"
    metro_distance_m = 0
    if metro_distance_str:
        digits = "".join(c for c in metro_distance_str if c.isdigit())
        metro_distance_m = int(digits) if digits else 0
    # 捷運站 ID（591 surrounding 可能以 "id"、"station_id"、"subwayid" 存放）
    metro_station_id = (
        surrounding.get("id")
        or surrounding.get("station_id")
        or surrounding.get("subwayid")
        or 0
    )

    # layout（房數）
    layout_str = raw.get("layoutStr", "") or ""  # e.g. "2房2廳"
    layout_rooms = 0
    if layout_str:
        digits = "".join(c for c in layout_str.split("房")[0] if c.isdigit())
        layout_rooms = int(digits) if digits else 0

    return {
        "houseid": str(raw.get("id", "")),
        "title": raw.get("title", ""),
        "price": _parse_price(raw.get("price")),
        "area": float(raw.get("area") or 0),
        "kind_name": raw.get("kind_name", ""),
        "regionname": district,
        "section_name": section,
        "address": address,
        "floor": _normalize_floor(floor_name),
        "gender_name": raw.get("gender_name", "不限"),
        "photo_list": photo_list,
        "url": raw.get("url") or f"https://rent.591.com.tw/{raw.get('id', '')}",
        # 額外欄位供 matcher 使用
        "is_top_floor_addition": is_top_floor_addition,
        "metro_desc": metro_desc,
        "metro_distance_m": metro_distance_m,
        "metro_station_id": metro_station_id,
        "layout_rooms": layout_rooms,
        "tags": tags,
        "_raw": raw,
    }


def build_headers(token: dict) -> dict:
    """token = {'x_token': <T591_TOKEN/deviceid>, 'cookie': <full cookie string>}"""
    return {
        "accept": "*/*",
        "accept-language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        "device": "pc",
        "deviceid": token["x_token"],
        "cookie": token["cookie"],
        "origin": "https://rent.591.com.tw",
        "referer": "https://rent.591.com.tw/",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/146.0.0.0 Safari/537.36"
        ),
    }


def _resolve_kind(config: dict):
    """config 可以給 'kind_code'(int)或 'kinds'(名稱 list,取第一個)"""
    if config.get("kind_code") is not None:
        return config["kind_code"]
    kinds = config.get("kinds") or []
    if kinds:
        return KIND_CODE.get(kinds[0])
    return None


def _join_int_list(val) -> str:
    """接受 list / tuple / 已是逗號分隔字串,統一輸出為 '4233,4234,4232'。"""
    if val is None:
        return ""
    if isinstance(val, (list, tuple)):
        return ",".join(str(x) for x in val)
    return str(val)


def build_api_params(config: dict, first_row: int) -> dict:
    """將 my_filters.config 轉成 bff-house API 的 query params。

    支援的 config key:
      region           int     縣市 id (regionid)
      section_ids      str/list 行政區 id
      kind_code / kinds         類型(整數或名稱)
      price_min / price_max int 價格範圍 → price=MIN$_MAX$
      metro            int     捷運路線 id
      stations         list    捷運站 id → station=a,b,c
      layout           int     格局(房數)
      options          list    設備 → option=cold,washer,...
      notice           str     特殊排除(如 'not_cover')
      area_min / area_max      坪數範圍 → area=MIN$_MAX$
    """
    params: dict = {
        "timestamp": int(time.time() * 1000),
        "firstRow": first_row,
    }

    if config.get("region") is not None:
        params["regionid"] = config["region"]

    if config.get("section_ids"):
        params["section"] = _join_int_list(config["section_ids"])

    kind_code = _resolve_kind(config)
    if kind_code is not None:
        params["kind"] = kind_code

    if config.get("price_min") or config.get("price_max"):
        lo = config.get("price_min", "")
        hi = config.get("price_max", "")
        params["price"] = f"{lo}$_{hi}$"

    if config.get("area_min") or config.get("area_max"):
        lo = config.get("area_min", "")
        hi = config.get("area_max", "")
        params["area"] = f"{lo}$_{hi}$"

    if config.get("metro") is not None:
        params["metro"] = config["metro"]

    if config.get("stations"):
        params["station"] = _join_int_list(config["stations"])

    if config.get("layout") is not None:
        params["layout"] = config["layout"]

    if config.get("options"):
        params["option"] = _join_int_list(config["options"])

    if config.get("notice"):
        params["notice"] = config["notice"]

    return params


def fetch_page(filters: dict, page: int = 0) -> list:
    token = load_token()
    if not token:
        raise RuntimeError("No token available — run token_refresher.py first")

    params = build_api_params(filters, first_row=page * PAGE_SIZE)

    resp = requests.get(
        API_ENDPOINT,
        headers=build_headers(token),
        params=params,
        timeout=15,
    )

    if resp.status_code == 200:
        body = resp.json()
        data = body.get("data") or {}
        items = data.get("items") or data.get("data") or data.get("list") or []
        return [normalize_listing(it) for it in items]
    elif resp.status_code in (401, 403):
        raise RuntimeError("Token expired — needs refresh")
    else:
        print(f"[Warning] HTTP {resp.status_code} {resp.text[:200]}")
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
