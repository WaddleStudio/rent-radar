"""冷啟動腳本：跑一次掃描把 591 現有物件灌進 Supabase，但不觸發任何 LINE 推播。

做法：暫時把所有 active filter 的 config 換成不可能命中的條件，
跑一次 run_scan()，再還原。
"""
import json
import copy
from db import get_supabase, get_active_filters
from main import run_scan


IMPOSSIBLE_CONFIG = {"region": 1, "price_max": 1}


def main():
    sb = get_supabase()

    print("[1/4] 讀取目前 active filters...")
    originals = get_active_filters()
    if not originals:
        print("  沒有 active filter，無法觸發掃描。請先 add_filter。")
        return
    print(f"  找到 {len(originals)} 筆 active filter")
    for f in originals:
        print(f"    - id={f['id']} name={f['name']}")

    saved = [(f["id"], copy.deepcopy(f["config"])) for f in originals]

    print("\n[2/4] 暫時替換為不可能命中的條件...")
    for fid, _ in saved:
        sb.table("my_filters").update({"config": IMPOSSIBLE_CONFIG}).eq("id", fid).execute()
    print("  OK")

    try:
        print("\n[3/4] 執行一次掃描(這一輪不會推播任何訊息)...")
        run_scan()
    finally:
        print("\n[4/4] 還原原始 filter 條件...")
        for fid, original_cfg in saved:
            sb.table("my_filters").update({"config": original_cfg}).eq("id", fid).execute()
        print("  OK,filter 已還原")

    print("\n[DONE] 冷啟動完成。現在可以正式 `uv run python main.py` 開始監控。")


if __name__ == "__main__":
    main()
