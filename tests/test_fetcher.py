# tests/test_fetcher.py
from fetcher import (
    _parse_price,
    _parse_district_section,
    _normalize_floor,
    normalize_listing,
    build_api_params,
)


def test_parse_price_from_comma_string():
    assert _parse_price("130,000") == 130000
    assert _parse_price("18,500 元/月") == 18500


def test_parse_price_from_number():
    assert _parse_price(18000) == 18000
    assert _parse_price(18000.0) == 18000


def test_parse_price_from_empty():
    assert _parse_price(None) == 0
    assert _parse_price("") == 0


def test_parse_district_section_with_hyphen():
    d, s = _parse_district_section("中山區-中山北路一段33巷")
    assert d == "中山區"
    assert s == "中山北路一段33巷"


def test_parse_district_section_without_hyphen():
    d, s = _parse_district_section("大安區")
    assert d == "大安區"
    assert s == ""


def test_normalize_floor_strips_letters():
    assert _normalize_floor("6F/23F") == "6/23"
    assert _normalize_floor("3/12") == "3/12"
    assert _normalize_floor("") == ""


RAW_SAMPLE = {
    "id": 20884245,
    "title": "全新完工首租！中山北路靜巷宅",
    "price": "130,000",
    "kind_name": "整層住家",
    "address": "中山區-中山北路一段33巷",
    "area": 60,
    "floor_name": "6F/23F",
    "photoList": [
        "https://img1.591.com.tw/house/a.jpg",
        "https://img1.591.com.tw/house/b.jpg",
    ],
    "url": "https://rent.591.com.tw/20884245",
}


def test_normalize_listing_maps_all_fields():
    n = normalize_listing(RAW_SAMPLE)
    assert n["houseid"] == "20884245"
    assert n["title"] == "全新完工首租！中山北路靜巷宅"
    assert n["price"] == 130000
    assert n["area"] == 60.0
    assert n["kind_name"] == "整層住家"
    assert n["regionname"] == "中山區"
    assert n["section_name"] == "中山北路一段33巷"
    assert n["floor"] == "6/23"
    assert n["gender_name"] == "不限"
    assert n["url"] == "https://rent.591.com.tw/20884245"
    assert n["photo_list"] == [
        {"filename": "https://img1.591.com.tw/house/a.jpg"},
        {"filename": "https://img1.591.com.tw/house/b.jpg"},
    ]


def test_build_api_params_matches_real_url():
    """參照使用者截圖提供的真實 591 URL:
    region=1&kind=1&metro=162&price=18000$_25000$&layout=2
    &station=4233,4234,4232&option=cold,washer,icebox,bed&notice=not_cover
    """
    config = {
        "region": 1,
        "kinds": ["整層住家"],
        "metro": 162,
        "stations": [4233, 4234, 4232],
        "price_min": 18000,
        "price_max": 25000,
        "layout": 2,
        "options": ["cold", "washer", "icebox", "bed"],
        "notice": "not_cover",
    }
    p = build_api_params(config, first_row=0)

    assert p["regionid"] == 1
    assert p["kind"] == 1
    assert p["metro"] == 162
    assert p["station"] == "4233,4234,4232"
    assert p["price"] == "18000$_25000$"
    assert p["layout"] == 2
    assert p["option"] == "cold,washer,icebox,bed"
    assert p["notice"] == "not_cover"
    assert p["firstRow"] == 0
    assert "timestamp" in p


def test_build_api_params_kind_code_overrides_kinds():
    p = build_api_params({"kind_code": 3, "kinds": ["整層住家"]}, first_row=0)
    assert p["kind"] == 3


def test_build_api_params_price_range_with_only_max():
    p = build_api_params({"price_max": 25000}, first_row=0)
    assert p["price"] == "$_25000$"


def test_build_api_params_empty_config():
    p = build_api_params({}, first_row=30)
    assert p["firstRow"] == 30
    assert "regionid" not in p
    assert "kind" not in p
    assert "price" not in p


def test_normalize_listing_handles_missing_photos():
    raw = {"id": 1, "title": "x", "price": "10,000", "address": "大安區-師大"}
    n = normalize_listing(raw)
    assert n["photo_list"] == []
    assert n["area"] == 0.0
    assert n["url"] == "https://rent.591.com.tw/1"
