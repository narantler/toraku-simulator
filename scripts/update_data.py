import os
import re
import json
import requests
import xml.etree.ElementTree as ET
import datetime

DATA_PATH = "data.json"

def fetch_today_stocks():
    rss_url = "https://news.google.com/rss/search?q=%E6%9D%B1%E8%A8%BC%E3%83%97%E3%83%A9%E3%82%A4%E3%83%A0+%E5%A4%A7%E5%BC%95%E3%81%91+%E5%80%A4%E4%B8%8A%E3%81%8C%E3%82%8A%E9%8A%98%E6%9F%84%E6%95%B0+when:1d&hl=ja&gl=JP&ceid=JP:ja"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    res = requests.get(rss_url, headers=headers, timeout=15)
    res.raise_for_status()
    root = ET.fromstring(res.content)
    
    # 修正点1: 助詞や前後の文字列の揺れに対応できる柔軟な正規表現に変更
    pattern = re.compile(r"値上がり(?:銘柄数)?[はが]\s*([0-9,]+)[^0-9]+値下がり(?:銘柄数)?[はが]\s*([0-9,]+)")
    
    for item in root.findall(".//item"):
        title = item.find("title").text if item.find("title") is not None else ""
        desc = item.find("description").text if item.find("description") is not None else ""
        text = f"{title} {desc}"
        match = pattern.search(text)
        if match:
            up = int(match.group(1).replace(",", ""))
            down = int(match.group(2).replace(",", ""))
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            print(f"取得成功: 日付={today_str}, 値上がり={up}, 値下がり={down}")
            return {"date": today_str, "up": up, "down": down}
            
    # 修正点2: 見つからなかった場合のデバッグログを追加
    print("【デバッグ】条件に一致するニュースが見つかりませんでした。取得したニュース一覧:")
    for item in root.findall(".//item"):
        title = item.find("title").text if item.find("title") is not None else ""
        print(f"- {title}")
        
    return None

def update():
    today_data = fetch_today_stocks()
    if not today_data:
        raise RuntimeError("【エラー】本日の大引けデータをニュースから抽出できませんでした。まだ配信されていないか、休場日の可能性があります。")

    # 既存データの読み込み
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
