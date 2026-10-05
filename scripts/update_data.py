import os
import re
import json
import requests
from bs4 import BeautifulSoup
import datetime

DATA_PATH = "data.json"

def fetch_today_from_yahoo():
    """
    Yahoo!ファイナンスの市況ニュースから当日の大引け速報を取得し、
    東証プライムの「値上がり銘柄数」「値下がり銘柄数」を抽出する
    """
    search_url = "https://finance.yahoo.co.jp/news/search?q=%E6%97%A5%E7%B5%8C%E5%B9%B3%E5%9D%87+%E5%A4%A7%E5%BC%95%E3%81%91"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ja,en-US;q=0.9,en;q=0.8"
    }

    try:
        res = requests.get(search_url, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        # 検索結果から「日経平均」かつ「大引け」を含む記事リンクを探す
        article_url = None
        for a in soup.find_all("a", href=True):
            text = a.get_text()
            if "日経平均" in text and "大引け" in text and "/news/detail/" in a["href"]:
                href = a["href"]
                article_url = "https://finance.yahoo.co.jp" + href if href.startswith("/") else href
                break

        if not article_url:
            print("本日の大引け記事が見つかりませんでした。")
            return None

        print(f"取得対象記事: {article_url}")
        art_res = requests.get(article_url, headers=headers, timeout=15)
        art_res.raise_for_status()
        art_soup = BeautifulSoup(art_res.text, "html.parser")
        body_text = art_soup.get_text()

        # 「東証プライムの値上がり銘柄数は860、値下がりは633」を正規表現で抽出
        match = re.search(r"東証プライムの値上がり銘柄数は\s*([0-9,]+)[^0-9]+値下がり(?:銘柄数)?は\s*([0-9,]+)", body_text)
        if match:
            up = int(match.group(1).replace(",", ""))
            down = int(match.group(2).replace(",", ""))
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            return {"date": today_str, "up": up, "down": down}

        print("記事本文から銘柄数のパターンを見つけられませんでした。")
        return None

    except Exception as e:
        print(f"通信エラーまたはパースエラー: {e}")
        return None

def update():
    today_data = fetch_today_from_yahoo()
    if not today_data:
        print("本日のデータは取得できませんでした。スキップします。")
        return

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
        print(f"成功: {today_data['date']} のデータ（値上がり: {today_data['up']}, 値下がり: {today_data['down']}）を追記しました。")
    else:
        print(f"{today_data['date']} は既に登録されています。")

if __name__ == "__main__":
    update()
