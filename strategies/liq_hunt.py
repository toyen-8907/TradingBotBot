# strategies/liq_hunt.py
import pandas as pd
import numpy as np
from strategies.utils import (
    find_swing_highs, find_liquidity_zones, calculate_rsi
)
from config import (
    SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD,
    MIN_ZONES_BROKEN, TARGET_ZONE_INDICES,
    STOP_BUFFER_PCT, SHORT_VOL_MULTIPLIER, VOLUME_MA_PERIOD
)

def is_shooting_star(candle: pd.Series, prev_high: float) -> bool:
    """
    檢查K線是否為射擊之星：
    - 上引線 >= 2倍實體
    - 下引線 <= 0.5倍實體
    - 高點超過前高（假突破確認）
    """
    body = abs(candle["close"] - candle["open"])
    if body == 0:
        return False
    upper_wick = candle["high"] - max(candle["close"], candle["open"])
    lower_wick = min(candle["close"], candle["open"]) - candle["low"]
    return bool(
        upper_wick >= 2 * body and
        lower_wick <= body * 0.5 and
        candle["high"] > prev_high
    )

def _count_zones_strongly_broken(df_1d: pd.DataFrame, zones: list) -> int:
    """
    計算 1D 資料中被強力突破的流動性區數量。
    條件：K 線實體收在區域上方 + 下一根繼續漲（雙重確認）。
    """
    broken = 0
    for zone in zones:
        crossed = df_1d[df_1d["close"] > zone]
        if crossed.empty:
            continue
        pos = df_1d.index.get_loc(crossed.index[0])
        if pos + 1 < len(df_1d):
            if df_1d.iloc[pos + 1]["close"] > df_1d.iloc[pos]["close"]:
                broken += 1
    return broken

def _has_rsi_divergence(df: pd.DataFrame, i: int, lookback: int = 5) -> bool:
    """RSI 頂背離：價格創新高，RSI 沒跟上。"""
    if i < lookback:
        return False
    rsi = calculate_rsi(df)
    if pd.isna(rsi.iloc[i]):
        return False
    price_now  = df.iloc[i]["high"]
    rsi_now    = rsi.iloc[i]
    price_prev = df.iloc[i - lookback: i]["high"].max()
    rsi_prev   = rsi.iloc[i - lookback: i].max()
    return bool(price_now > price_prev and rsi_now < rsi_prev)

def generate_signals(df: pd.DataFrame, df_1d: pd.DataFrame) -> pd.DataFrame:
    """
    產生流動性獵殺做空信號。

    條件：
    1. 1D 流動性區中至少 2 個被強力突破
    2. 當前價格碰到第 3 或第 4 個 1D 流動性區
    3. 出現射擊之星
    4. 至少 2 個輔助確認（收回前高下方、量增、RSI背離）
    5. 下一根K線跌破射擊之星實體低點 → 進場

    停損：假突破高點上方 + 緩衝
    停利：前一個 1D 支撐區
    """
    df = df.copy()
    df["vol_ma"] = df["volume"].rolling(VOLUME_MA_PERIOD).mean()

    zones_1d = find_liquidity_zones(df_1d, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD)

    df["signal"] = 0
    df["entry"]  = float("nan")
    df["stop"]   = float("nan")
    df["target"] = float("nan")

    for i in range(SWING_LOOKBACK + 1, len(df) - 1):
        row     = df.iloc[i]
        next_row = df.iloc[i + 1]

        if pd.isna(row["vol_ma"]):
            continue

        # 找當前高點落在第幾個 1D 流動性區（1-based）
        zone_idx = None
        for z_i, zone in enumerate(zones_1d):
            if abs(row["high"] - zone) / zone <= LIQUIDITY_CLUSTER_THRESHOLD * 2:
                zone_idx = z_i + 1  # 1-based
                break

        if zone_idx is None or zone_idx not in TARGET_ZONE_INDICES:
            continue

        # 確認下方有足夠被強力突破的流動性區
        zones_below = zones_1d[:zone_idx - 1]
        if len(zones_below) < MIN_ZONES_BROKEN:
            continue
        if _count_zones_strongly_broken(df_1d, zones_below) < MIN_ZONES_BROKEN:
            continue

        # 射擊之星確認
        prev_swing_high = df.iloc[max(0, i - SWING_LOOKBACK): i]["high"].max()
        if not is_shooting_star(row, prev_swing_high):
            continue

        # 輔助確認（至少 2 個）
        confirms = 0
        if row["close"] < prev_swing_high:
            confirms += 1
        if row["volume"] > row["vol_ma"] * SHORT_VOL_MULTIPLIER:
            confirms += 1
        if _has_rsi_divergence(df, i):
            confirms += 1

        if confirms < 2:
            continue

        # 進場觸發：下一根跌破射擊之星實體低點
        body_low = min(row["open"], row["close"])
        if next_row["close"] < body_low:
            entry  = body_low
            stop   = row["high"] * (1 + STOP_BUFFER_PCT)
            target = zones_1d[zone_idx - 2] if zone_idx >= 2 else entry * 0.95

            df.at[df.index[i + 1], "signal"] = -1
            df.at[df.index[i + 1], "entry"]  = entry
            df.at[df.index[i + 1], "stop"]   = stop
            df.at[df.index[i + 1], "target"] = target

    return df
