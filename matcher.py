# matcher.py
"""篩選比對引擎 — 純函式，無 DB 依賴"""


def listing_matches_filter(item: dict, config: dict) -> bool:
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    floor_str = item.get("floor", "")

    # 價格
    if config.get("price_min") and price < config["price_min"]:
        return False
    if config.get("price_max") and price > config["price_max"]:
        return False

    # 坪數
    if config.get("area_min") and area < config["area_min"]:
        return False

    # 行政區
    if config.get("districts") and district not in config["districts"]:
        return False

    # 類型
    if config.get("kinds") and kind not in config["kinds"]:
        return False

    # 性別限制
    gender = item.get("gender_name", "不限")
    if config.get("gender_limit") and gender not in config["gender_limit"]:
        return False

    # 最低樓層（格式如 "3/12"，取分子）
    if config.get("floor_min") and floor_str:
        try:
            current_floor = int(floor_str.split("/")[0])
            if current_floor < config["floor_min"]:
                return False
        except ValueError:
            pass

    # 排除頂樓加蓋（notice=not_cover）
    if config.get("notice") == "not_cover":
        if item.get("is_top_floor_addition"):
            return False

    # 房數（layout）：API 不一定過濾，matcher 補強
    if config.get("layout"):
        layout_rooms = item.get("layout_rooms", 0)
        if layout_rooms and layout_rooms != config["layout"]:
            return False

    # 捷運站 ID 過濾（config.stations 為 ID list，對應 API 的 station= 參數）
    if config.get("stations"):
        station_id = item.get("metro_station_id")
        if station_id and station_id not in config["stations"]:
            return False

    # 捷運站名過濾：metro_stations 為站名清單，surrounding.desc 含任一即通過
    if config.get("metro_stations"):
        metro_desc = item.get("metro_desc", "")
        if not any(s in metro_desc for s in config["metro_stations"]):
            return False

    # 捷運距離上限（公尺）
    if config.get("metro_max_distance"):
        dist = item.get("metro_distance_m", 0)
        if dist > config["metro_max_distance"]:
            return False

    return True
