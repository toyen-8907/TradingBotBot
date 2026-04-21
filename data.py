import os
import time
import requests
import pandas as pd
from config import BINANCE_FUTURES_BASE_URL, DATA_CACHE_DIR, KLINE_LIMIT

def fetch_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT) -> pd.DataFrame:
    """
    從 Binance Futures API 抓取 OHLCV K 線。
    429（限速）或 418（IP 暫封）時自動 retry + exponential backoff，
    並尊重回應 header 的 Retry-After。
    """
    url     = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/klines"
    params  = {"symbol": symbol, "interval": interval, "limit": limit}
    backoff = 5   # 初始等待秒數
    max_retries = 6

    for attempt in range(max_retries):
        try:
            resp = requests.get(url, params=params, timeout=15)
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                time.sleep(backoff)
                backoff = min(backoff * 2, 120)
                continue
            raise

        if resp.status_code == 429:
            # 幣安限速：取 Retry-After header，否則用 backoff
            wait = int(resp.headers.get("Retry-After", backoff))
            print(f"  [429 限速] {symbol} 等待 {wait}s...")
            time.sleep(wait)
            backoff = min(backoff * 2, 120)
            continue

        if resp.status_code == 418:
            # IP 暫封：強制等更久
            wait = int(resp.headers.get("Retry-After", 60))
            print(f"  [418 IP封鎖] 等待 {wait}s...")
            time.sleep(wait)
            backoff = min(backoff * 2, 120)
            continue

        resp.raise_for_status()
        raw = resp.json()
        break
    else:
        raise RuntimeError(f"fetch_klines {symbol} {interval} 超過最大重試次數")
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

def get_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT,
               force_refresh: bool = False) -> pd.DataFrame:
    """從快取讀取 K 線；快取不存在或 force_refresh=True 則呼叫 API 並儲存。
    limit 參數同時控制 API 抓取數量與從快取讀取的最後 N 筆。
    """
    os.makedirs(DATA_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(DATA_CACHE_DIR, f"{symbol}_{interval}.csv")
    if not force_refresh and os.path.exists(cache_path):
        df = pd.read_csv(cache_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df.tail(limit).reset_index(drop=True)
    df = fetch_klines(symbol, interval, limit)
    df.to_csv(cache_path, index=False)
    return df
