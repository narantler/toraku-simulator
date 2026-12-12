import datetime
import json
import os
import re
import requests

DATA_PATH = "data.json"
DAILY_JSON_URL = "https://nikkei225jp.com/_data/_nfsDATA/data_DAY/daily2year.json"
JST = datetime.timezone(datetime.timedelta(hours=9))


def fetch_daily_stocks():
    """世界の株価 (nikkei225jp.com) の daily2year.json から東証プライムの値上がり・値下がり銘柄数を取得する"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://nikkei225jp.com/data/touraku.php",
    }

    print("世界の株価 (nikkei225jp.com) から騰落データを取得します...")
    res = requests.get(DAILY_JSON_URL, headers=headers, timeout=15)
    res.raise_for_status()

    # "var DAILY = [...];" から配列部分を取り出し、空要素 (,,) を null に正規化して JSON パースする
    raw = res.text.split("=", 1)[1].strip().rstrip(";")
    raw = re.sub(r"(?<=[,\[])\s*(?=[,\]])", "null", raw)
    rows = json.loads(raw)

    records = []
    for row in rows:
        if not isinstance(row, list) or len(row) <= 6:
            continue
        ts_ms, up, down = row[0], row[5], row[6]
        if not isinstance(ts_ms, (int, float)):
            continue
        if not (isinstance(up, int) and isinstance(down, int)):
            continue
        if up <= 0 or down <= 0 or not (1000 <= up + down <= 2000):
            continue

        date_str = datetime.datetime.fromtimestamp(ts_ms / 1000, tz=JST).strftime("%Y-%m-%d")
        records.append({"date": date_str, "up": up, "down": down})

    return records


def update():
    fetched = fetch_daily_stocks()
    if not fetched:
        raise RuntimeError("【エラー】騰落データを1件も取得できませんでした。データ形式が変更された可能性があります。")

    data = []
    if os.path.exists(DATA_PATH):
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

    existing_dates = {item["date"] for item in data}
    min_date = min(existing_dates) if existing_dates else None

    added = []
    for item in fetched:
        if min_date and item["date"] < min_date:
            continue
        if item["date"] not in existing_dates:
            data.append(item)
            existing_dates.add(item["date"])
            added.append(item["date"])

    if added:
        data.sort(key=lambda x: x["date"])
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"data.json に {len(added)} 件のデータを追加しました: {added[0]} 〜 {added[-1]}")
    else:
        print("新規追加するデータはありませんでした（休場日または既に最新です）。")


if __name__ == "__main__":
    update()
