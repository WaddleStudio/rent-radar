# tests/test_notifier.py
from unittest.mock import patch, MagicMock

SAMPLE_ITEM = {
    "houseid": "12345",
    "title": "近師大漂亮套房",
    "price": 18000,
    "area": 8.5,
    "kind_name": "套房",
    "regionname": "大安區",
    "section_name": "師大",
    "floor": "3/12",
}

@patch("notifier.requests")
def test_push_listing_sends_correct_message(mock_requests):
    from notifier import push_listing
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_requests.post.return_value = mock_resp

    push_listing(SAMPLE_ITEM, "大安套房2萬")

    mock_requests.post.assert_called_once()
    call_args = mock_requests.post.call_args
    message = call_args.kwargs.get("data", call_args[1].get("data", {}))["message"]
    assert "近師大漂亮套房" in message
    assert "$18,000" in message
    assert "大安區" in message

@patch("notifier.db")
def test_already_notified_returns_true(mock_db):
    from notifier import already_notified
    mock_db.is_notified.return_value = True
    assert already_notified("123", 1) is True

@patch("notifier.db")
def test_already_notified_returns_false(mock_db):
    from notifier import already_notified
    mock_db.is_notified.return_value = False
    assert already_notified("123", 1) is False
