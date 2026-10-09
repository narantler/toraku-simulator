import os
import re
import json
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import datetime
import time

DATA_PATH = "data.json"

def fetch_today_stocks():
    # 検索クエリを広めに設定（東証プライム 大引け）
    rss_url = "https://news.google.com/rss/search?q=%E6%9D%B1%E8%A8%BC%E3%83%97%E3%83%A9%E3%82%A4%E3%83%A0+%E5%A4%A7%E5%BC%95%E3%81%91+when:1d&hl=ja&gl=JP&ceid=JP:ja"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    res = requests.get(rss_url, headers=headers, timeout=15)
    res.raise_for_status()
    root = ET.fromstring(res.content)
    
    print("【デバッグ】ニュース記事のURLを巡回し、本文から数値を抽出します...")

    # 取得したニュースのリンクを順番に巡回
    for item in root.findall(".//item"):
        title = item.find("title").text if item.find("title") is not None else ""
        link = item.find("link").text if item.find("link") is not None else ""
        
        if not link:
            continue
            
        print(f"確認中: {title}")
        
        try:
            # 記事のURLにアクセスしてWebページを取得（リダイレクトを自動追従）
            article_res = requests.get(link, headers=headers, timeout=10)
            article_res.raise_for_status()
            
            # BeautifulSoupでHTMLからテキストのみを抽出
            soup = BeautifulSoup(article_res.content, "html.parser")
            text = soup.get_text(separator=" ", strip=True)
            
            # プライム市場に関する記述であることを確認
            if "プライム" in text:
                # 記事本文から値上がり・値下がり数をそれぞれ独立して検索
                match_up = re.search(r"値上がり(?:銘柄)?(?:数)?[はが]\s*([0-9,]+)", text)
                match_down = re.search(r"値下がり(?:銘柄)?(?:数)?[はが]\s*([0-9,]+)", text)
                
                if match_up and match_down:
                    up = int(match_up.group(1).replace(",", ""))
                    down = int(match_down.group(1).replace(",", ""))
                    
                    # 東証プライムの全銘柄数（約1500銘柄固定）を基準に、抽出した数値が妥当か検証
                    if 1400 <= (up + down) <= 1700:
                        today_str = datetime.date.today().strftime("%Y-%m-%d")
                        print(f"取得成功: 日付={today_str}, 値上がり={up}, 値下がり={down}")
                        return {"date": today_str, "up": up, "down": down}
                    else:
                        print(f" -> 抽出しましたが、合計値が不自然です (値上がり:{up}, 値下がり:{down})。誤検知としてスキップします。")
                else:
                    print(" -> 記事内に該当の数字パターンが見つかりませんでした。")
            else:
                print(" -> 記事内に「プライム」の記述がないためスキップします。")
                
        except Exception as e:
            # 株探など、GitHub ActionsのIPを遮断するサイト（405エラー等）は無視して次の記事へ進む
            print(f" -> アクセス失敗またはブロックされました ({type(e).__name__})。次の記事を確認します。")
            
        # 連続アクセスによるサーバー負荷とブロックを避けるためのウェイト
        time.sleep(1.5)
        
    return None

def update():
    today_data = fetch_today_stocks()
    if not today_data:
        raise RuntimeError("【エラー】本日の大引けデータをどのニュース記事本文からも抽出できませんでした。まだ配信されていないか、休場日の可能性があります。")
        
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
