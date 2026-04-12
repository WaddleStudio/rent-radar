# add_filter.py
"""CLI 工具：互動式新增篩選條件到 Supabase"""
import json
from db import insert_filter

def prompt_filter():
    print("=== 新增篩選條件 ===\n")

    name = input("篩選名稱（如「大安套房2萬」）: ").strip()
    if not name:
        print("名稱不可為空")
        return

    config = {}

    # 價格
    price_min = input("最低月租（留空不限）: ").strip()
    if price_min:
        config["price_min"] = int(price_min)
    price_max = input("最高月租（留空不限）: ").strip()
    if price_max:
        config["price_max"] = int(price_max)

    # 坪數
    area_min = input("最小坪數（留空不限）: ").strip()
    if area_min:
        config["area_min"] = float(area_min)

    # 行政區
    districts = input("行政區（逗號分隔，如「大安區,信義區」，留空不限）: ").strip()
    if districts:
        config["districts"] = [d.strip() for d in districts.split(",")]

    # 類型
    kinds = input("類型（逗號分隔：整層/套房/雅房/分租套房，留空不限）: ").strip()
    if kinds:
        config["kinds"] = [k.strip() for k in kinds.split(",")]

    # 性別限制
    gender = input("性別限制（逗號分隔：男/女/不限，留空不限）: ").strip()
    if gender:
        config["gender_limit"] = [g.strip() for g in gender.split(",")]

    # 樓層
    floor_min = input("最低樓層（留空不限）: ").strip()
    if floor_min:
        config["floor_min"] = int(floor_min)

    # 591 API 參數
    region = input("縣市代碼（1=台北市，留空預設1）: ").strip()
    config["region"] = int(region) if region else 1

    section_ids = input("591 地區 ID（逗號分隔，如「6,7」，留空不限）: ").strip()
    if section_ids:
        config["section_ids"] = section_ids

    print(f"\n篩選名稱: {name}")
    print(f"設定: {json.dumps(config, ensure_ascii=False, indent=2)}")

    confirm = input("\n確認新增？(y/n): ").strip().lower()
    if confirm == "y":
        insert_filter(name, config)
        print("[OK] 篩選條件已新增到 Supabase")
    else:
        print("[取消]")

if __name__ == "__main__":
    prompt_filter()
