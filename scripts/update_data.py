import os
import re
import json
import requests
from bs4 import BeautifulSoup
import datetime

DATA_PATH = "data.json"

def fetch_today_stocks():
    # ご提示のアイデアに基づき、ニュースのリンク先ではなくGoogle検索結果自体を取得
    # ※クエリはプライム市場の大引けデータが最もヒットしやすいキーワードに最適化
    search_url = "https://www.google.com/search?q=%E6%9D%B1%E8%A8%BC%E3%83%97%E3%83%A9%E3%82%A4%E3%83%A0+%E5%A4%A7%E5%BC%95%E3%81%91+%E5%80%A4%E4%B8%8A%E3%81%8C%E3%82%8A+%E5%80%A4%E4%B8%8B%E3%81%8C%E3%82%8A&hl=ja&gl=JP"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ja-JP,ja;q=0.9" # 日本語の検索結果を強制
    }
    
    print("【デバッグ】Google検索結果ページを直接取得して解析します...")
    try:
        res = requests.get(search_url, headers=headers, timeout=15)
        res.raise_for_status()
        
        # HTMLからテキストのみをすべて抽出（Google検索結果のスニペット文章がすべて平文になる）
        soup = BeautifulSoup(res.content, "html.parser")
        text = soup.get_text(separator=" ", strip=True)
        
        # パターン1: 同じ文脈（スニペット内）に値上がり・値下がりが両方存在する場合
        pattern_combined = re.compile(r"値上がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})[^0-9]{1,30}値下がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})")
        matches = pattern_combined.findall(text)
        
        for match in matches:
            up = int(match[0].replace(",", ""))
            down = int(match[1].replace(",", ""))
            
            # プライム市場の合計銘柄数（現在約1640銘柄）として妥当な組み合わせか検証
            if 1400 <= (up + down) <= 1750:
                today_str = datetime.date.today().strftime("%Y-%m-%d")
                print(f"取得成功(パターン1): 日付={today_str}, 値上がり={up}, 値下がり={down}")
                return {"date": today_str, "up": up, "down": down}

        # パターン2: スニペット内で文字が分断されている場合、テキスト全体の数値を総当たりで検証
        match_up_all = re.findall(r"値上がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})", text)
        match_down_all = re.findall(r"値下がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})", text)
        
        if match_up_all and match_down_all:
            for up_str in match_up_all:
                for down_str in match_down_all:
                    up = int(up_str.replace(",", ""))
                    down = int(down_str.replace(",", ""))
                    if 1400 <= (up + down) <= 1750:
                        today_str = datetime.date.today().strftime("%Y-%m-%d")
                        print(f"取得成功(パターン2): 日付={today_str}, 値上がり={up}, 値下がり={down}")
                        return {"date": today_str, "up": up, "down": down}
                        
        print("【デバッグ】検索結果テキスト内に該当する数値が見つかりませんでした。抽出したテキストの一部:")
        print(text[:1000])  # デバッグ用に先頭1000文字を出力
        
    except Exception as e:
        print(f"【エラー】Google検索へのアクセスまたは解析に失敗しました: {e}")

    return None

def update():
    today_data = fetch_today_stocks()
    if not today_data:
        raise RuntimeError("【エラー】本日の大引けデータを検索結果から抽出できませんでした。まだ配信されていないか、休場日の可能性があります。")
        
    data = []
    if os.path.exists(DATA_PATH):
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            
    existing_dates = {item["date"] for item in data}
    
    if today_data["date"] not in existing_dates:
        data.append(today_data)
        data.sort(key=lambda x: x["date"])
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"data.json に {today_data['date']} のデータを保存しました。")
    else:
        print(f"{today_data['date']} は既に登録済みです。")

if __name__ == "__main__":
    update()
