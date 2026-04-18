import os
import requests
import pandas as pd
from config import BINANCE_FUTURES_BASE_URL, DATA_CACHE_DIR, KLINE_LIMIT

def fetch_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT) -> pd.DataFrame:
    """從 Binance Futures API 抓取 OHLCV K 線。"""
    url = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    raw = resp.json()
    df = pd.DataFrame(raw, columns=[
        "timestamp", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades",
        "taker_buy_base", "taker_buy_quote", "ignore"
    ])
    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df.reset_index(drop=True)

def get_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT) -> pd.DataFrame:
    """從快取讀取 K 線；快取不存在則呼叫 API 並儲存。"""
    os.makedirs(DATA_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(DATA_CACHE_DIR, f"{symbol}_{interval}.csv")
    if os.path.exists(cache_path):
        df = pd.read_csv(cache_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df
    df = fetch_klines(symbol, interval, limit)
    df.to_csv(cache_path, index=False)
    return df
