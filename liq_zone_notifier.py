"""
liq_zone_notifier.py  —  漲幅榜 × 歷史流動性壓力區 提醒腳本
預設持續執行，每 N 分鐘掃一次漲幅榜，信號整合成一則 Discord 通知。

用法：
  python liq_zone_notifier.py              # 每 60 分鐘掃一次
  python liq_zone_notifier.py --interval 30 --top 10
  python liq_zone_notifier.py --once       # 只跑一次
"""

import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import time
import urllib.request
from datetime import datetime

import json
import requests
import numpy as np
import pandas as pd

# ── 設定 ──────────────────────────────────────────────────────────────────
BINANCE_BASE      = "https://fapi.binance.com"
DISCORD_WEBHOOK   = "https://discord.com/api/webhooks/1495299343102513246/GwBeOJiHx7tDvpJ8gyYYeKjT292o5wiDPFKR65uPPDukYuarFrAMsP-W0_O6Bu3zOAhC"
TELEGRAM_TOKEN    = ""   # 選填
TELEGRAM_CHAT_ID  = ""   # 選填
NTFY_TOPIC        = ""   # 選填

TOP_N             = 20
MIN_VOLUME        = 5_000_000   # 24h 最低成交額 USDT
KLINE_LIMIT       = 365         # 日線根數（掃描整段歷史，約1年）
SWING_LOOKBACK    = 10
CLUSTER_PCT       = 0.005       # ±0.5% 視為同一聚集區
TOUCH_PCT         = 0.05        # 距離壓力區 ±5% 觸發
BROKEN_BARS       = 3           # 連續 N 根收盤站上 → 已突破
PULLBACK_PCT      = 0.92        # 壓力區形成後最低點須 < zone × 此值（至少跌 8%）

WEIGHT_LIMIT      = 2400        # 幣安 USDT-M 每分鐘 weight 上限
WEIGHT_SAFE_PCT   = 0.80        # 超過上限 80%（1920）就暫停等重置
_used_weight      = 0           # 追蹤本分鐘已使用 weight（從 header 讀取）


# ── Binance API（含速率保護）─────────────────────────────────────────────

def _api_get(url: str, params: dict = None) -> requests.Response:
    """
    統一 API 請求入口：
    - 讀取 x-mbx-used-weight-1m header，接近上限時自動暫停
    - 429 / 418 自動 retry + exponential backoff
    """
    global _used_weight
    backoff  = 5
    max_retry = 6

    for attempt in range(max_retry):
        # 若已接近 weight 上限，等到下一分鐘重置
        if _used_weight >= WEIGHT_LIMIT * WEIGHT_SAFE_PCT:
            wait = 61
            print(f"  [限速] weight={_used_weight}/{WEIGHT_LIMIT}，等 {wait}s 重置...")
            time.sleep(wait)
            _used_weight = 0

        try:
            resp = requests.get(url, params=params, timeout=15)
        except requests.exceptions.RequestException as e:
            if attempt < max_retry - 1:
                time.sleep(backoff); backoff = min(backoff * 2, 120); continue
            raise

        # 更新 weight 計數
        w = resp.headers.get("x-mbx-used-weight-1m")
        if w:
            _used_weight = int(w)

        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", backoff))
            print(f"  [429] 等 {wait}s...")
            time.sleep(wait); backoff = min(backoff * 2, 120); continue

        if resp.status_code == 418:
            wait = int(resp.headers.get("Retry-After", 60))
            print(f"  [418 IP封鎖] 等 {wait}s...")
            time.sleep(wait); backoff = min(backoff * 2, 120); continue

        resp.raise_for_status()
        return resp

    raise RuntimeError(f"API 請求失敗，已重試 {max_retry} 次：{url}")


def get_active_symbols() -> set[str]:
    """從 exchangeInfo 取得目前狀態為 TRADING 的永續合約清單。"""
    resp = _api_get(f"{BINANCE_BASE}/fapi/v1/exchangeInfo")  # weight=1
    return {
        s["symbol"] for s in resp.json()["symbols"]
        if s["status"] == "TRADING" and s["contractType"] == "PERPETUAL"
    }


def get_top_gainers(top_n: int) -> list[str]:
    active  = get_active_symbols()
    resp    = _api_get(f"{BINANCE_BASE}/fapi/v1/ticker/24hr")  # weight=40
    tickers = [
        t for t in resp.json()
        if t["symbol"] in active                               # 只要正在交易的
        and float(t.get("quoteVolume", 0)) >= MIN_VOLUME
        and float(t.get("priceChangePercent", 0)) > 0
    ]
    tickers.sort(key=lambda t: float(t["priceChangePercent"]), reverse=True)
    return [t["symbol"] for t in tickers[:top_n]]


def get_daily_klines(symbol: str) -> pd.DataFrame:
    params = {"symbol": symbol, "interval": "1d", "limit": KLINE_LIMIT}
    resp = _api_get(f"{BINANCE_BASE}/fapi/v1/klines", params)  # weight=1
    df = pd.DataFrame(resp.json(), columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_vol", "trades", "tb_base", "tb_quote", "ignore"
    ])
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)
    return df.reset_index(drop=True)


# ── 流動性區 ───────────────────────────────────────────────────────────────

def find_swing_highs(df: pd.DataFrame) -> list[int]:
    highs = df["high"].values
    return [
        i for i in range(SWING_LOOKBACK, len(df) - SWING_LOOKBACK)
        if highs[i] == highs[i - SWING_LOOKBACK: i + SWING_LOOKBACK + 1].max()
    ]


def find_all_zones(df: pd.DataFrame) -> list[dict]:
    """
    掃描整段日線，找出所有流動性聚集區及其形成時間。
    回傳 list of {zone, from_idx}，按形成時間排序（新→舊）。
    """
    swing_idxs = find_swing_highs(df)
    if not swing_idxs:
        return []

    # (bar_index, price) 按價格排序，方便聚合
    points = sorted([(i, float(df["high"].iloc[i])) for i in swing_idxs], key=lambda x: x[1])
    used   = [False] * len(points)
    zones  = []

    for i, (idx_i, p_i) in enumerate(points):
        if used[i]:
            continue
        cluster_idxs   = [idx_i]
        cluster_prices = [p_i]
        for j in range(i + 1, len(points)):
            if not used[j] and abs(points[j][1] - p_i) / p_i <= CLUSTER_PCT:
                cluster_idxs.append(points[j][0])
                cluster_prices.append(points[j][1])
                used[j] = True
        used[i] = True
        zones.append({
            "zone":     float(np.mean(cluster_prices)),
            "from_idx": max(cluster_idxs),   # 聚集區最後一個高點的 bar index
        })

    # 按形成時間降序（最近的先檢查，去重時保留較新的）
    zones.sort(key=lambda z: z["from_idx"], reverse=True)
    return zones


def is_broken(df: pd.DataFrame, zone: float, from_idx: int) -> bool:
    """從 from_idx 起，若連續 BROKEN_BARS 根收盤站上 zone 視為已突破。"""
    consec = 0
    for c in df["close"].values[from_idx:]:
        consec = consec + 1 if c > zone else 0
        if consec >= BROKEN_BARS:
            return True
    return False



def tv_link(symbol: str) -> str:
    """回傳 TradingView 永續合約連結（日線）。"""
    tv_sym = symbol.replace("USDT", "USDT.P")   # e.g. ENJUSDT.P
    return f"https://www.tradingview.com/chart/?symbol=BINANCE:{tv_sym}"


def scan_symbol(symbol: str) -> list[dict]:
    """對外接口：自行抓 K 線再掃描（供外部呼叫用）。"""
    try:
        df = get_daily_klines(symbol)
    except Exception as e:
        print(f"  ✗ {symbol} {e}")
        return []
    return scan_symbol_from_df(symbol, df)


def scan_symbol_from_df(symbol: str, df: pd.DataFrame) -> list[dict]:
    """接受已抓好的 df，避免重複 API 呼叫。"""
    if len(df) < SWING_LOOKBACK * 2 + 1:
        return []

    price      = df["close"].iloc[-1]
    alerts     = []
    seen_zones = []

    for z in find_all_zones(df):
        zone     = z["zone"]
        from_idx = z["from_idx"]

        # 過濾 1：已被突破
        if is_broken(df, zone, from_idx):
            continue

        dist = (price - zone) / zone * 100

        # 過濾 2：從下方接近（-TOUCH_PCT% ~ +0.5%）
        if not (-TOUCH_PCT * 100 <= dist <= 0.5):
            continue

        # 過濾 3：壓力區形成後曾有效回撤（確認是真實壓力，不是長期盤整）
        post_min = df["low"].values[from_idx:].min()
        if post_min > zone * PULLBACK_PCT:
            continue

        # 過濾 4：去重（同幣不同壓力區若價格相差 < 2%，只保留最近的）
        if any(abs(zone - z2) / z2 < 0.02 for z2 in seen_zones):
            continue
        seen_zones.append(zone)

        days_ago = len(df) - 1 - from_idx
        alerts.append({
            "symbol":   symbol,
            "days_ago": days_ago,
            "zone":     round(zone, 6),
            "price":    round(price, 6),
            "dist":     round(dist, 2),
        })

    return alerts


# ── 通知 ───────────────────────────────────────────────────────────────────

def send_discord(grouped: dict, scan_no: int) -> None:
    """
    所有標的合併成一則 Discord 通知。
    grouped = { symbol: (alerts, df_1d) }
    """
    if not DISCORD_WEBHOOK:
        return

    all_alerts = [a for alerts, _ in grouped.values() for a in alerts]
    max_d = max(2 if a["dist"] > 0 else (1 if a["dist"] > -2 else 0) for a in all_alerts)
    color = {2: 0xe74c3c, 1: 0xf7a600, 0: 0x3498db}[max_d]

    lines = []
    for symbol, (alerts, _) in grouped.items():
        sym  = symbol.replace("USDT", "")
        link = tv_link(symbol)
        for a in alerts:
            d   = a["dist"]
            pos = f"+{d:.2f}%" if d > 0 else f"{d:.2f}%"
            tag = "🔴" if d > 0 else ("🟠" if d > -2 else "🔵")
            lines.append(
                f"{tag} **[{sym}]({link})**  現價：`{a['price']} USDT`  壓力區：`{a['zone']}`  {pos}  _{a['days_ago']}d前_"
            )

    embed = {
        "title": f"🎯 流動性區掃蕩警報  #{scan_no}  ·  {len(all_alerts)} 個信號",
        "description": (
            f"{datetime.now().strftime('%m/%d %H:%M')}\n\n"
            + "\n".join(lines)
        ),
        "color": color,
        "fields": [{
            "name":  "📋 SMC 掃蕩後進場守則",
            "value": (
                "**1. 確認掃蕩完成**\n"
                "價格觸及壓力區後需收回區域下方，上引線明顯（射擊之星/Pin Bar）\n\n"
                "**2. 等待市場結構轉換（MSS）**\n"
                "切換至 1H 或 15m，確認出現下方擺動低點被跌破 → 結構翻空\n\n"
                "**3. 進場點：Order Block 或 FVG**\n"
                "回測掃蕩K線實體（OB）或未填補缺口（FVG）時做空\n\n"
                "**4. 止損 / 目標**\n"
                "止損：掃蕩高點上方 0.3–0.5%\n"
                "目標：下方最近流動性池（前低 / 支撐區）\n\n"
                "**5. 風控**\n"
                "每筆風險 ≤1% 本金　·　RR ≥ 1:2 才進場"
            ),
            "inline": False,
        }],
        "footer": {"text": "TradingBotBot · 僅供參考，非投資建議"},
    }

    try:
        resp = requests.post(DISCORD_WEBHOOK, json={"embeds": [embed]}, timeout=15)
        if not resp.ok:
            print(f"  [Discord] {resp.status_code} {resp.text[:200]}")
    except Exception as e:
        print(f"  [Discord] {e}")


def send_telegram(text: str) -> None:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            data={"chat_id": TELEGRAM_CHAT_ID, "text": text},
            timeout=10,
        )
        if not resp.ok:
            print(f"  [Telegram] {resp.text}")
    except Exception as e:
        print(f"  [Telegram] {e}")


def send_ntfy(text: str, title: str) -> None:
    if not NTFY_TOPIC:
        return
    try:
        req = urllib.request.Request(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=text.encode(),
            headers={"Title": title, "Priority": "high"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"  [ntfy] {e}")


def notify_all(grouped: dict, scan_no: int) -> None:
    """
    grouped = { symbol: (alerts, df_1d) }
    對每個幣各發一則 Discord（含4H圖）+ Telegram/ntfy 純文字。
    """
    all_alerts = [a for alerts, _ in grouped.values() for a in alerts]

    send_discord(grouped, scan_no)

    # 純文字版給 Telegram / ntfy（一則彙整）
    lines = []
    for a in all_alerts:
        d   = a["dist"]
        pos = f"+{d:.2f}%" if d > 0 else f"{d:.2f}%"
        tag = "突入" if d > 0 else ("接近" if d > -2 else "觀察")
        lines.append(f"{a['symbol']} {a['days_ago']}d前 {a['price']} {pos} {tag}")
    text = (
        f"流動性壓力區 {len(all_alerts)} 個信號\n"
        + "\n".join(lines)
        + "\n止損：壓力區上方 0.5%  風控：≤1% 本金"
    )
    send_telegram(text)
    send_ntfy(text, f"流動性警報 #{scan_no}")


# ── 主程式 ─────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top",      type=int,   default=TOP_N, help="取漲幅榜前 N 名")
    parser.add_argument("--interval", type=int,   default=10,    help="掃描間隔（分鐘，預設 10）")
    parser.add_argument("--once",     action="store_true",       help="只跑一次")
    args = parser.parse_args()

    print(f"流動性壓力區提醒  Top {args.top}  間隔 {args.interval} 分鐘  Ctrl+C 停止")

    scan_no = 0

    def run():
        nonlocal scan_no
        scan_no += 1
        print(f"\n[#{scan_no}] {datetime.now().strftime('%H:%M:%S')}  掃描 Top {args.top}  weight={_used_weight}/{WEIGHT_LIMIT}")
        try:
            symbols = get_top_gainers(args.top)
        except Exception as e:
            print(f"  ✗ 取標的失敗：{e}")
            return
        print(f"  {', '.join(symbols)}")

        grouped = {}   # { symbol: (alerts, df_1d) }
        for sym in symbols:
            print(f"  {sym}...", end=" ", flush=True)
            try:
                df_1d = get_daily_klines(sym)
                alerts = scan_symbol_from_df(sym, df_1d)
            except Exception as e:
                print(f"✗ {e}")
                continue
            if alerts:
                print(f"⚠ {len(alerts)}")
                grouped[sym] = (alerts, df_1d)
            else:
                print("—")

        total = sum(len(v[0]) for v in grouped.values())
        if not grouped:
            print("  無警報")
            return

        print(f"  {total} 個信號，{len(grouped)} 個標的 → 發送通知")
        notify_all(grouped, scan_no)

    if args.once:
        run()
    else:
        try:
            while True:
                run()
                print(f"  下次：{args.interval} 分鐘後")
                time.sleep(args.interval * 60)
        except KeyboardInterrupt:
            print("\n已停止")


if __name__ == "__main__":
    main()
