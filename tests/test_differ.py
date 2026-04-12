# tests/test_differ.py
from unittest.mock import patch, MagicMock

def make_listing(house_id: str, title: str = "測試物件", price: int = 15000):
    return {
        "houseid": house_id,
        "title": title,
        "price": price,
        "regionname": "大安區",
        "section_name": "師大",
        "address": "台北市大安區...",
        "area": "10.5",
        "floor": "3/12",
        "kind_name": "套房",
        "photo_list": [{"filename": "https://img.example.com/1.jpg"}],
    }

@patch("differ.db")
def test_new_listing_is_returned(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = set()
    mock_db.insert_listing.return_value = None

    listings = [make_listing("111")]
    new = upsert_listings(listings)

    assert len(new) == 1
    assert new[0]["houseid"] == "111"
    mock_db.insert_listing.assert_called_once()

@patch("differ.db")
def test_known_listing_is_not_returned(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = {"222"}
    mock_db.update_last_seen.return_value = None

    listings = [make_listing("222")]
    new = upsert_listings(listings)

    assert len(new) == 0
    mock_db.update_last_seen.assert_called_once_with("222")

@patch("differ.db")
def test_mixed_new_and_known(mock_db):
    from differ import upsert_listings
    mock_db.get_known_ids.return_value = {"222"}
    mock_db.insert_listing.return_value = None
    mock_db.update_last_seen.return_value = None

    listings = [make_listing("111"), make_listing("222"), make_listing("333")]
    new = upsert_listings(listings)

    assert len(new) == 2
    assert mock_db.insert_listing.call_count == 2
    mock_db.update_last_seen.assert_called_once_with("222")
