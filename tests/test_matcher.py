# tests/test_matcher.py
from matcher import listing_matches_filter

SAMPLE_LISTING = {
    "price": 15000,
    "area": 10.5,
    "kind_name": "套房",
    "regionname": "大安區",
    "section_name": "師大",
    "gender_name": "不限",
    "floor": "3/12",
}

def test_matches_when_all_criteria_met():
    config = {"price_min": 10000, "price_max": 20000, "kinds": ["套房"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_when_price_too_high():
    config = {"price_max": 10000}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_when_price_too_low():
    config = {"price_min": 20000}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_wrong_district():
    config = {"districts": ["信義區"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_accepts_matching_district():
    config = {"districts": ["大安區", "信義區"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_wrong_kind():
    config = {"kinds": ["整層"]}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_rejects_floor_too_low():
    config = {"floor_min": 5}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_accepts_floor_high_enough():
    config = {"floor_min": 2}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True

def test_rejects_area_too_small():
    config = {"area_min": 15.0}
    assert listing_matches_filter(SAMPLE_LISTING, config) is False

def test_empty_config_matches_everything():
    assert listing_matches_filter(SAMPLE_LISTING, {}) is True


# ── 新欄位測試 ──

TOP_FLOOR_ITEM = {**SAMPLE_LISTING, "is_top_floor_addition": True, "floor": "頂/5"}

def test_rejects_top_floor_addition_when_not_cover():
    config = {"notice": "not_cover"}
    assert listing_matches_filter(TOP_FLOOR_ITEM, config) is False

def test_accepts_normal_floor_when_not_cover():
    config = {"notice": "not_cover"}
    assert listing_matches_filter(SAMPLE_LISTING, config) is True


METRO_ITEM = {
    **SAMPLE_LISTING,
    "metro_desc": "距景安",
    "metro_distance_m": 350,
    "metro_station_id": 4257,
    "layout_rooms": 2,
    "is_top_floor_addition": False,
}

def test_rejects_wrong_station_id():
    config = {"stations": [4259, 4260, 4261]}
    assert listing_matches_filter(METRO_ITEM, config) is False

def test_accepts_matching_station_id():
    config = {"stations": [4257, 4259, 4260]}
    assert listing_matches_filter(METRO_ITEM, config) is True

def test_passes_station_filter_when_id_unknown():
    item = {**METRO_ITEM, "metro_station_id": 0}
    config = {"stations": [4259, 4260]}
    assert listing_matches_filter(item, config) is True  # 無 ID 時不誤殺

def test_matches_metro_station_by_name():
    config = {"metro_stations": ["南勢角", "景安", "永安市場"]}
    assert listing_matches_filter(METRO_ITEM, config) is True

def test_rejects_wrong_metro_station():
    config = {"metro_stations": ["南勢角", "景安", "永安市場"]}
    item = {**METRO_ITEM, "metro_desc": "距市政府"}
    assert listing_matches_filter(item, config) is False

def test_rejects_metro_too_far():
    config = {"metro_max_distance": 300}
    assert listing_matches_filter(METRO_ITEM, config) is False

def test_accepts_metro_within_distance():
    config = {"metro_max_distance": 400}
    assert listing_matches_filter(METRO_ITEM, config) is True

def test_rejects_wrong_layout():
    config = {"layout": 2}
    item = {**METRO_ITEM, "layout_rooms": 1}
    assert listing_matches_filter(item, config) is False

def test_accepts_matching_layout():
    config = {"layout": 2}
    assert listing_matches_filter(METRO_ITEM, config) is True
