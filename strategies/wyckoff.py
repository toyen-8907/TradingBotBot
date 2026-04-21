# strategies/wyckoff.py
import pandas as pd
from strategies.utils import find_swing_lows, find_liquidity_zones, next_liquidity_above
from config import (
    VOLUME_MA_PERIOD, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD,
    WYCKOFF_VOL_CONTRACTION, WYCKOFF_VOL_EXPANSION, STOP_BUFFER_PCT
)

def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """
    產生 Wyckoff 做多信號。

    進場條件：
    1. 前一根K線在 Swing Low（拉回支撐），且成交量萎縮
    2. 當前K線陽線反彈，且成交量放大

    停損：拉回低點下方
    停利：上方最近的流動性聚集區
    """
    df = df.copy()
    df["vol_ma"] = df["volume"].rolling(VOLUME_MA_PERIOD).mean()
    df["swing_low"] = find_swing_lows(df, SWING_LOOKBACK)
    zones = find_liquidity_zones(df, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD, min_cluster=1)

    df["signal"] = 0
    df["entry"]  = float("nan")
    df["stop"]   = float("nan")
    df["target"] = float("nan")

    start = VOLUME_MA_PERIOD + SWING_LOOKBACK
    for i in range(start, len(df)):
        row  = df.iloc[i]
        prev = df.iloc[i - 1]

        if pd.isna(row["vol_ma"]) or pd.isna(prev["vol_ma"]):
            continue

        at_support     = bool(prev["swing_low"])
        vol_contracted = prev["volume"] < prev["vol_ma"] * WYCKOFF_VOL_CONTRACTION
        bullish_bounce = row["close"] > row["open"]
        vol_expanded   = row["volume"] > row["vol_ma"] * WYCKOFF_VOL_EXPANSION

        if at_support and vol_contracted and bullish_bounce and vol_expanded:
            entry  = row["close"]
            # 止損：進場點下方最近的流動性區（結構性止損）
            zones_below = [z for z in zones if z < entry]
            if zones_below:
                stop = max(zones_below) * (1 - STOP_BUFFER_PCT)
            else:
                stop = df.iloc[max(0, i - SWING_LOOKBACK): i + 1]["low"].min()
            target = next_liquidity_above(entry, zones)

            if target is not None and target > entry:
                df.at[df.index[i], "signal"] = 1
                df.at[df.index[i], "entry"]  = entry
                df.at[df.index[i], "stop"]   = stop
                df.at[df.index[i], "target"] = target

    return df
