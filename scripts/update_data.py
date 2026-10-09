import os
import re
import json
import requests
from bs4 import BeautifulSoup
import datetime

DATA_PATH = "data.json"

def fetch_today_stocks():
    # GoogleのBotブロックを回避するため、DuckDuckGoの軽量HTML版検索を使用
    search_url = "https://html.duckduckgo.com/html/"
    params = {
        "q": "東証プライム 大引け 値上がり 値下がり"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    
    print("【デバッグ】DuckDuckGo検索結果ページを取得して解析します...")
    try:
        # DuckDuckGo HTML版はPOSTリクエストで検索クエリを送信する
        res = requests.post(search_url, data=params, headers=headers, timeout=15)
        res.raise_for_status()
        
        soup = BeautifulSoup(res.content, "html.parser")
        
        # 検索結果のスニペット（各記事の要約テキスト）を抽出
        snippets = soup.find_all("a", class_="result__snippet")
        text = " ".join([s.get_text(strip=True) for s in snippets])
        
        # 万が一クラス名が変わっていた場合の保険としてページ全体のテキストを取得
        if not text:
            text = soup.get_text(separator=" ", strip=True)
            
        print(f"【デバッグ】抽出テキストの先頭100文字: {text[:100]}")

        # パターン1: 同じ文脈（スニペット内）に値上がり・値下がりが両方存在する場合
        pattern_combined = re.compile(r"値上がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})[^0-9]{1,30}値下がり(?:銘柄)?(?:数)?[^0-9]*([0-9,]{3,4})")
        matches = pattern_combined.findall(text)
        
        for match in matches:
            up = int(match[0].replace(",", ""))
            down = int(match[1].replace(",", ""))
            
            # 東証プライムの合計銘柄数として妥当か検証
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
                        
        print("【デバッグ】検索結果テキスト内に該当する数値が見つかりませんでした。")
        
    except Exception as e:
        print(f"【エラー】DuckDuckGo検索へのアクセスまたは解析に失敗しました: {e}")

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
