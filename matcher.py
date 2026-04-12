# matcher.py
"""篩選比對引擎 — 純函式，無 DB 依賴"""

def listing_matches_filter(item: dict, config: dict) -> bool:
    price = int(item.get("price", 0))
    area = float(item.get("area", 0))
    kind = item.get("kind_name", "")
    district = item.get("regionname", "")
    floor_str = item.get("floor", "")

    if config.get("price_min") and price < config["price_min"]:
        return False
    if config.get("price_max") and price > config["price_max"]:
        return False
    if config.get("area_min") and area < config["area_min"]:
        return False
    if config.get("districts") and district not in config["districts"]:
        return False
    if config.get("kinds") and kind not in config["kinds"]:
        return False

    gender = item.get("gender_name", "不限")
    if config.get("gender_limit") and gender not in config["gender_limit"]:
        return False

    if config.get("floor_min") and floor_str:
        try:
            current_floor = int(floor_str.split("/")[0])
            if current_floor < config["floor_min"]:
                return False
        except ValueError:
            pass

    return True
