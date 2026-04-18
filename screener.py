import requests
import pandas as pd
from config import (
    BINANCE_FUTURES_BASE_URL, LONG_MIN_CHANGE_PCT,
    SHORT_MIN_CHANGE_PCT, TOP_N, DEFAULT_TIMEFRAME, MIN_QUOTE_VOLUME
)

def get_top_gainers(min_change_pct: float = LONG_MIN_CHANGE_PCT,
                    top_n: int = TOP_N,
                    min_quote_volume: float = MIN_QUOTE_VOLUME) -> list:
    """抓取 Binance Futures 漲幅榜，篩出 USDT 合約標的。"""
    url = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/ticker/24hr"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    tickers = resp.json()

    df = pd.DataFrame(tickers)
    df = df[df["symbol"].str.endswith("USDT")].copy()
    df["priceChangePercent"] = df["priceChangePercent"].astype(float)
    df["quoteVolume"] = df["quoteVolume"].astype(float)
    df = df[df["priceChangePercent"] >= min_change_pct]
    df = df[df["quoteVolume"] >= min_quote_volume]
    df = df.sort_values("priceChangePercent", ascending=False).head(top_n)
    return df["symbol"].tolist()

def is_bearish_engulfing(df: pd.DataFrame) -> bool:
    """檢查最後兩根K線是否出現看跌吞噬。"""
    if len(df) < 2:
        return False
    prev = df.iloc[-2]
    curr = df.iloc[-1]
    prev_bullish = prev["close"] > prev["open"]
    curr_bearish = curr["close"] < curr["open"]
    engulfs = curr["open"] >= prev["close"] and curr["close"] <= prev["open"]
    return bool(prev_bullish and curr_bearish and engulfs)

def get_short_candidates(top_n: int = TOP_N) -> list:
    """做空候選：30%+ 漲幅且最後陽線未被吞噬。"""
    from data import get_klines

    symbols = get_top_gainers(min_change_pct=SHORT_MIN_CHANGE_PCT, top_n=top_n * 2)
    candidates = []
    for symbol in symbols:
        df = get_klines(symbol, DEFAULT_TIMEFRAME, limit=3)
        if not is_bearish_engulfing(df):
            candidates.append(symbol)
        if len(candidates) >= top_n:
            break
    return candidates
