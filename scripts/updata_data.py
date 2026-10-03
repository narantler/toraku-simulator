import os
import json
import requests
from bs4 import BeautifulSoup
import pandas as pd

DATA_PATH = "data.json"

def update():
    url = "https://kabutan.jp/market/adr_ratio"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    
    res = requests.get(url, headers=headers, timeout=15)
    res.raise_for_status()
    soup = BeautifulSoup(res.text, "html.parser")
    
    table = soup.find("table", class_="stock_table")
    if not table:
        print("テーブルが見つかりませんでした。")
        return

    # 既存データの読み込み
    data = []
    if os.path.exists(DATA_PATH):
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

    existing_dates = {item["date"] for item in data}
    added_count = 0

    rows = table.find_all("tr")[1:]
    for row in rows:
        cols = [td.get_text(strip=True).replace(",", "") for td in row.find_all("td")]
        if len(cols) >= 3:
            date_str = cols[0]
            try:
                dt = pd.to_datetime(date_str).strftime("%Y-%m-%d")
                up = int(cols[1])
                down = int(cols[2])
                
                if dt not in existing_dates:
                    data.append({"date": dt, "up": up, "down": down})
                    existing_dates.add(dt)
                    added_count += 1
            except Exception as e:
                continue

    if added_count > 0:
        data.sort(key=lambda x: x["date"])
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"{added_count} 件の新しいデータを追加しました。")
    else:
        print("新規データはありませんでした。")

if __name__ == "__main__":
    update()