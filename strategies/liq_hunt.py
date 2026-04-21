# strategies/liq_hunt.py
import pandas as pd
import numpy as np
from strategies.utils import (
    find_swing_highs, find_liquidity_zones, calculate_rsi
)
from config import (
    SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD,
    MIN_ZONES_BROKEN, TARGET_ZONE_INDICES,
    STOP_BUFFER_PCT, SHORT_VOL_MULTIPLIER, VOLUME_MA_PERIOD,
    ZONE_TOUCH_THRESHOLD
)

def is_shooting_star(candle: pd.Series, prev_high: float) -> bool:
    """
    檢查K線是否為射擊之星（影線佔比法）：
    - 上引線佔整根K線範圍 >= 45%
    - 收盤在K線中線以下（收在下半段）
    - 高點超過前高（假突破確認）
    """
    candle_range = candle["high"] - candle["low"]
    if candle_range == 0:
        return False
    upper_wick = candle["high"] - max(candle["close"], candle["open"])
    midpoint   = (candle["high"] + candle["low"]) / 2
    return bool(
        upper_wick / candle_range >= 0.45 and
        candle["close"] < midpoint and
        candle["high"] > prev_high
    )

def _count_zones_strongly_broken(df_1d: pd.DataFrame, zones: list) -> int:
    """
    計算 1D 資料中被強力突破的流動性區數量。
    條件：K 線實體收在區域上方（close > zone）。
    """
    broken = 0
    for zone in zones:
        if (df_1d["close"] > zone).any():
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

    zones_1d = find_liquidity_zones(df_1d, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD, min_cluster=1)

    df["signal"]    = 0
    df["entry"]     = float("nan")
    df["stop"]      = float("nan")
    df["target"]    = float("nan")
    df["rsi_bonus"] = False

    for i in range(SWING_LOOKBACK + 1, len(df) - 1):
        row     = df.iloc[i]
        next_row = df.iloc[i + 1]

        if pd.isna(row["vol_ma"]):
            continue

        # 找當前高點落在第幾個 1D 流動性區（1-based）
        zone_idx = None
        for z_i, zone in enumerate(zones_1d):
            if abs(row["high"] - zone) / zone <= ZONE_TOUCH_THRESHOLD:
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

        # 必要確認（至少 1 個）
        base_confirms = 0
        if row["close"] < prev_swing_high:
            base_confirms += 1
        if row["volume"] > row["vol_ma"] * SHORT_VOL_MULTIPLIER:
            base_confirms += 1

        if base_confirms < 1:
            continue

        # RSI 背離為加分項（不影響進場與否）
        rsi_bonus = _has_rsi_divergence(df, i)

        # 進場觸發：下一根跌破射擊之星實體低點
        body_low = min(row["open"], row["close"])
        if next_row["close"] < body_low:
            entry  = body_low
            # 止損：當前流動性區上方的下一個 1D 流動性區（結構性止損）
            # zone_idx 是 1-based，zones_1d[zone_idx] 即為上一個更高的區
            if zone_idx < len(zones_1d):
                stop = zones_1d[zone_idx] * (1 + STOP_BUFFER_PCT)
            else:
                stop = row["high"] * (1 + STOP_BUFFER_PCT)  # fallback
            target = zones_1d[zone_idx - 2] if zone_idx >= 2 else entry * 0.95

            df.at[df.index[i + 1], "signal"]    = -1
            df.at[df.index[i + 1], "entry"]     = entry
            df.at[df.index[i + 1], "stop"]      = stop
            df.at[df.index[i + 1], "target"]    = target
            df.at[df.index[i + 1], "rsi_bonus"] = rsi_bonus

    return df
