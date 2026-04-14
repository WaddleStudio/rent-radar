# tests/test_notifier.py
import json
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
    "photo_list": [{"filename": "https://img.591.com.tw/abc.jpg"}],
    "metro_desc": "距大安",
    "metro_distance_m": 300,
}


def test_build_flex_message_contains_listing_info():
    from notifier import build_flex_message
    msg = build_flex_message(SAMPLE_ITEM, "大安套房2萬")

    assert msg["type"] == "flex"
    assert "近師大漂亮套房" in msg["altText"]
    assert "$18,000" in msg["altText"]

    bubble = msg["contents"]
    assert bubble["hero"]["url"] == "https://img.591.com.tw/abc.jpg"
    dumped = json.dumps(bubble, ensure_ascii=False)
    assert "近師大漂亮套房" in dumped
    assert "$18,000/月" in dumped
    assert "大安區" in dumped
    assert "大安套房2萬" in dumped
    assert "rent.591.com.tw/12345" in dumped


def test_build_flex_message_without_image():
    from notifier import build_flex_message
    item = {k: v for k, v in SAMPLE_ITEM.items() if k != "photo_list"}
    msg = build_flex_message(item, "test")
    assert "hero" not in msg["contents"]


def test_build_discord_embed_contains_listing_info():
    from notifier import build_discord_embed
    embed = build_discord_embed(SAMPLE_ITEM, "大安套房2萬")
    assert embed["title"] == "近師大漂亮套房"
    assert embed["url"] == "https://rent.591.com.tw/12345"
    assert embed["color"] == 0x27AE60
    fields = {f["name"]: f["value"] for f in embed["fields"]}
    assert "$18,000/月" in fields["租金"]
    assert "套房" in fields["類型"]
    assert "大安" in fields["捷運"]


@patch("notifier.DISCORD_WEBHOOK_URL", "")
@patch("notifier.LINE_USER_ID", "Utestuser")
@patch("notifier.LINE_CHANNEL_ACCESS_TOKEN", "testtoken")
@patch("notifier.requests")
def test_push_listing_calls_line_push_api(mock_requests):
    from notifier import push_listing
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_requests.post.return_value = mock_resp

    result = push_listing(SAMPLE_ITEM, "大安套房2萬")

    assert result is True
    mock_requests.post.assert_called_once()
    call = mock_requests.post.call_args
    assert call.args[0] == "https://api.line.me/v2/bot/message/push"
    assert call.kwargs["headers"]["Authorization"] == "Bearer testtoken"
    payload = json.loads(call.kwargs["data"])
    assert payload["to"] == "Utestuser"
    assert payload["messages"][0]["type"] == "flex"


@patch("notifier.LINE_USER_ID", "Utestuser")
@patch("notifier.LINE_CHANNEL_ACCESS_TOKEN", "testtoken")
@patch("notifier.DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/test")
@patch("notifier.requests")
def test_push_listing_calls_both_channels(mock_requests):
    from notifier import push_listing
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_requests.post.return_value = mock_resp

    result = push_listing(SAMPLE_ITEM, "大安套房2萬")

    assert result is True
    assert mock_requests.post.call_count == 2
    urls = [c.args[0] for c in mock_requests.post.call_args_list]
    assert "https://api.line.me/v2/bot/message/push" in urls
    assert "https://discord.com/api/webhooks/test" in urls


@patch("notifier.DISCORD_WEBHOOK_URL", "")
@patch("notifier.LINE_USER_ID", "")
@patch("notifier.LINE_CHANNEL_ACCESS_TOKEN", "")
def test_push_listing_returns_false_when_no_channels_configured():
    from notifier import push_listing
    assert push_listing(SAMPLE_ITEM, "x") is False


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
