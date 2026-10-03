import os
import datetime
import pandas as pd
import streamlit as st
import requests
from bs4 import BeautifulSoup
import plotly.graph_objects as go

# ページ設定
st.set_page_config(page_title="東証プライム 騰落レシオ シミュレーター", layout="wide")

TOTAL_STOCKS = 1600
DATA_FILE = "data/toraku_data.csv"

# --- データ読み込み・保存関数 ---
def load_data():
    if not os.path.exists(DATA_FILE):
        os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        df = pd.DataFrame(columns=["date", "up", "down"])
        df.to_csv(DATA_FILE, index=False)
        return df
    df = pd.read_csv(DATA_FILE)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df

def save_data(df):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    df.sort_values("date").drop_duplicates(subset=["date"]).to_csv(DATA_FILE, index=False)

# --- 引け後のデータ自動スクレイピング（株探 騰落レシオ詳細ページ等） ---
def fetch_latest_toraku():
    """
    株探の騰落レシオページから直近の値上がり・値下がり数を取得
    """
    url = "https://kabutan.jp/market/adr_ratio"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    try:
        res = requests.get(url, headers=headers, timeout=10)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")
        
        table = soup.find("table", class_="stock_table")
        if not table:
            return None, "テーブルが見つかりませんでした。"
        
        rows = table.find_all("tr")[1:]  # ヘッダー除く
        new_data = []
        for row in rows:
            cols = [td.get_text(strip=True).replace(",", "") for td in row.find_all("td")]
            if len(cols) >= 3:
                date_str = cols[0]  # 例: 2026/10/02 or 26/10/02
                # 日付正規化
                try:
                    dt = pd.to_datetime(date_str).strftime("%Y-%m-%d")
                    up = int(cols[1])
                    down = int(cols[2])
                    new_data.append({"date": dt, "up": up, "down": down})
                except Exception:
                    continue
        
        if new_data:
            return pd.DataFrame(new_data), None
        return None, "データ行を抽出できませんでした。"
    except Exception as e:
        return None, str(e)

# --- 騰落レシオ計算 ---
def calc_ratio(up_series, down_series, n):
    if len(up_series) < n:
        return None
    u = up_series.tail(n).sum()
    d = down_series.tail(n).sum()
    return (u / d * 100) if d > 0 else 0.0

# --- ヒートマップ装飾ヘルパー ---
def get_heatmap_style(ratio):
    if ratio is None:
        return "#f0f2f6", "#31333f", "算出不可"
    if ratio >= 130:
        return "#ff4b4b", "#ffffff", "極めて過熱 (130%以上)"
    elif ratio >= 120:
        return "#ff7875", "#ffffff", "買われすぎ (120〜130%)"
    elif ratio >= 100:
        return "#ffa39e", "#000000", "やや強気 (100〜120%)"
    elif ratio >= 80:
        return "#e6f7ff", "#000000", "中立水準 (80〜100%)"
    elif ratio >= 70:
        return "#91caff", "#000000", "やや売られすぎ (70〜80%)"
    else:
        return "#1677ff", "#ffffff", "底値圏・売られすぎ (70%以下)"

# --- メイン画面描画 ---
st.title("📈 東証プライム 翌日騰落レシオ シミュレーター")

df = load_data()
windows = [6, 10, 15, 25]

# サイドバー: データ管理
with st.sidebar:
    st.header("⚙️ データ取得・管理")
    latest_date = df["date"].iloc[-1] if not df.empty else "データなし"
    st.write(f"**現在の最新登録日:** `{latest_date}` (全{len(df)}日分)")
    
    if st.button("🔄 引け後最新データを自動取得"):
        with st.spinner("外部市況からデータ取得中..."):
            fetched_df, err = fetch_latest_toraku()
            if fetched_df is not None and not fetched_df.empty:
                df = pd.concat([df, fetched_df]).drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
                save_data(df)
                st.success(f"最新データを更新しました！（最新: {df['date'].iloc[-1]}）")
                st.rerun()
            else:
                st.warning(f"自動取得に失敗しました: {err}\n手動追加をご利用ください。")
                
    st.divider()
    st.subheader("➕ 手動データ追加・修正")
    with st.form("manual_add"):
        m_date = st.date_input("日付", datetime.date.today())
        m_up = st.number_input("値上がり銘柄数", min_value=0, max_value=TOTAL_STOCKS, value=800)
        m_down = st.number_input("値下がり銘柄数", min_value=0, max_value=TOTAL_STOCKS, value=TOTAL_STOCKS - m_up)
        if st.form_submit_button("保存"):
            m_dt_str = m_date.strftime("%Y-%m-%d")
            new_row = pd.DataFrame([{"date": m_dt_str, "up": int(m_up), "down": int(m_down)}])
            df = pd.concat([df, new_row]).drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
            save_data(df)
            st.success(f"{m_dt_str} のデータを保存しました。")
            st.rerun()

if len(df) < 25:
    st.warning("⚠️ 25日レシオを計算するには、最低25営業日分のデータが必要です。")
    st.stop()

# 2. スライダーによる翌日シミュレーション
st.subheader("🎛️ 翌日の市場シミュレーション")
st.caption(f"東証プライム総銘柄数を **{TOTAL_STOCKS} 銘柄** として、値上がり・値下がり数を連動計算します。")

col_slider, col_info = st.columns([3, 1])

with col_slider:
    sim_up = st.slider(
        "翌日の想定値上がり銘柄数",
        min_value=0,
        max_value=TOTAL_STOCKS,
        value=800,
        step=10,
        help="左右に動かすと、リアルタイムに騰落レシオが再計算されます。"
    )
sim_down = TOTAL_STOCKS - sim_up

with col_info:
    up_pct = (sim_up / TOTAL_STOCKS) * 100
    down_pct = (sim_down / TOTAL_STOCKS) * 100
    st.metric("翌日 値上がり想定", f"{sim_up} 銘柄", f"{up_pct:.1f}%")
    st.metric("翌日 値下がり想定", f"{sim_down} 銘柄", f"{down_pct:.1f}%", delta_color="inverse")

# 3. 騰落レシオ計算（当日実績 vs 翌日シミュレーション）
current_ratios = {w: calc_ratio(df["up"], df["down"], w) for w in windows}

# シミュレーション用系列（直近N-1日 + 翌日想定値）
sim_up_series = pd.concat([df["up"], pd.Series([sim_up])], ignore_index=True)
sim_down_series = pd.concat([df["down"], pd.Series([sim_down])], ignore_index=True)
next_ratios = {w: calc_ratio(sim_up_series, sim_down_series, w) for w in windows}

st.divider()
st.subheader("🎯 翌日の騰落レシオ予測（ヒートマップ表示）")

# 4列でカード表示
card_cols = st.columns(len(windows))

for idx, w in enumerate(windows):
    curr = current_ratios[w]
    nxt = next_ratios[w]
    diff = nxt - curr
    bg_color, text_color, status_text = get_heatmap_style(nxt)
    
    # 落ちる日（N営業日前）のデータ
    dropping_row = df.iloc[-w]
    
    with card_cols[idx]:
        st.markdown(
            f"""
            <div style="background-color: {bg_color}; color: {text_color}; padding: 16px; border-radius: 10px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                <div style="font-size: 16px; font-weight: bold; margin-bottom: 6px;">{w}日 騰落レシオ</div>
                <div style="font-size: 32px; font-weight: bold; margin: 4px 0;">{nxt:.2f}%</div>
                <div style="font-size: 14px; margin-bottom: 6px;">
                    前日比: <b>{'+' if diff >= 0 else ''}{diff:.2f} pt</b> (現在: {curr:.2f}%)
                </div>
                <div style="font-size: 12px; opacity: 0.9; padding: 2px 8px; background: rgba(0,0,0,0.15); border-radius: 4px; display: inline-block;">
                    {status_text}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
        # 入れ替え要因の解説
        st.caption(
            f"🔻 **外れるデータ ({w}営業日前: {dropping_row['date']})**<br>"
            f"値上がり: {dropping_row['up']} / 値下がり: {dropping_row['down']}",
            unsafe_allow_html=True
        )

# 4. 直近推移チャート
st.divider()
st.subheader("📊 騰落レシオの推移と翌日着地点")

# 過去30営業日分のレシオ推移データを作成
chart_df = df.copy()
for w in windows:
    chart_df[f"ratio_{w}"] = (chart_df["up"].rolling(w).sum() / chart_df["down"].rolling(w).sum()) * 100

display_df = chart_df.tail(25)

fig = go.Figure()
colors = {"6": "#fa8c16", "10": "#722ed1", "15": "#13c2c2", "25": "#eb2f96"}

for w in windows:
    col_name = f"ratio_{w}"
    fig.add_trace(go.Scatter(
        x=display_df["date"],
        y=display_df[col_name],
        mode="lines+markers",
        name=f"{w}日レシオ",
        line=dict(color=colors[str(w)], width=2)
    ))
    # 翌日のシミュレーション点をプロット
    fig.add_trace(go.Scatter(
        x=["翌日(想定)"],
        y=[next_ratios[w]],
        mode="markers",
        marker=dict(size=12, symbol="star", color=colors[str(w)]),
        name=f"翌日 {w}日予測",
        showlegend=False
    ))

# 基準ライン（120%過熱 / 70%売られすぎ）
fig.add_hline(y=120, line_dash="dash", line_color="red", annotation_text="過熱圏 (120%)")
fig.add_hline(y=70, line_dash="dash", line_color="blue", annotation_text="売られすぎ (70%)")
fig.add_hline(y=100, line_dash="dot", line_color="gray", annotation_text="中立 (100%)")

fig.update_layout(
    height=420,
    margin=dict(l=20, r=20, t=20, b=20),
    xaxis_title="日付",
    yaxis_title="騰落レシオ (%)",
    hovermode="x unified"
)
st.plotly_chart(fig, use_container_width=True)
