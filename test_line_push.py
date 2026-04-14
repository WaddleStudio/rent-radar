"""一次性驗證：真的推一則 Flex 訊息到你的 LINE。
用法：uv run python test_line_push.py
前置：.env 已設定 LINE_CHANNEL_ACCESS_TOKEN 和 LINE_USER_ID，
      並用本人 LINE 帳號加 Bot 為好友。
"""
from notifier import push_listing, push_text

SAMPLE = {
    "houseid": "99999999",
    "title": "【測試】近師大捷運站漂亮套房",
    "price": 18500,
    "area": 8.5,
    "kind_name": "套房",
    "regionname": "大安區",
    "section_name": "師大",
    "floor": "3/12",
    "photo_list": [
        {"filename": "https://img.591.com.tw/house/2024/01/01/17040000000000.jpg"}
    ],
}

if __name__ == "__main__":
    print("1/2 推純文字測試訊息...")
    ok1 = push_text("✅ rent-radar 連線測試：LINE Messaging API 設定成功")
    print("  →", "OK" if ok1 else "FAILED")

    print("2/2 推 Flex 物件卡片...")
    ok2 = push_listing(SAMPLE, "測試篩選條件")
    print("  →", "OK" if ok2 else "FAILED")
