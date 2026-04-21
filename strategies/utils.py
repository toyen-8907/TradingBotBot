# strategies/utils.py
import numpy as np
import pandas as pd
from config import SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD, RSI_PERIOD

def find_swing_highs(df: pd.DataFrame, lookback: int = SWING_LOOKBACK) -> pd.Series:
    """偵測局部高點（Swing High）。"""
    highs = df["high"]
    is_swing = pd.Series(False, index=df.index)
    for i in range(lookback, len(df) - lookback):
        window = highs.iloc[i - lookback: i + lookback + 1]
        if highs.iloc[i] == window.max():
            is_swing.iloc[i] = True
    return is_swing

def find_swing_lows(df: pd.DataFrame, lookback: int = SWING_LOOKBACK) -> pd.Series:
    """偵測局部低點（Swing Low）。"""
    lows = df["low"]
    is_swing = pd.Series(False, index=df.index)
    for i in range(lookback, len(df) - lookback):
        window = lows.iloc[i - lookback: i + lookback + 1]
        if lows.iloc[i] == window.min():
            is_swing.iloc[i] = True
    return is_swing

def find_liquidity_zones(df: pd.DataFrame,
                          lookback: int = SWING_LOOKBACK,
                          threshold: float = LIQUIDITY_CLUSTER_THRESHOLD,
                          min_cluster: int = 2) -> list:
    """
    找流動性聚集區：min_cluster 根以上 Swing High 在 ±threshold 範圍內視為一個區。
    min_cluster=1 時每個 Swing High 都算一個區（適合無等高聚集的標的）。
    回傳各區的平均價位，由低到高排列。
    """
    swing_mask = find_swing_highs(df, lookback)
    swing_prices = df.loc[swing_mask, "high"].values

    zones = []
    used = set()
    for i, price in enumerate(swing_prices):
        if i in used:
            continue
        cluster = [price]
        for j, other in enumerate(swing_prices):
            if j != i and j not in used:
                if abs(other - price) / price <= threshold:
                    cluster.append(other)
                    used.add(j)
        if len(cluster) >= min_cluster:
            zones.append(float(np.mean(cluster)))
        used.add(i)

    return sorted(zones)

def calculate_rsi(df: pd.DataFrame, period: int = RSI_PERIOD) -> pd.Series:
    """計算 RSI（指數加權平均法）。"""
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def next_liquidity_above(price: float, zones: list) -> float | None:
    """回傳當前價格上方最近的流動性聚集區價位。"""
    above = [z for z in zones if z > price]
    return min(above) if above else None
