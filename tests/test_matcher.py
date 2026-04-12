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
