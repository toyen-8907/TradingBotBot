# tests/test_utils.py
import pandas as pd
import numpy as np
import pytest

def make_df(highs, lows, closes, opens=None, volumes=None):
    n = len(closes)
    return pd.DataFrame({
        "open":   opens   if opens   else closes,
        "high":   highs,
        "low":    lows,
        "close":  closes,
        "volume": volumes if volumes else [100.0] * n,
    })

def test_find_swing_highs_detects_peak():
    from strategies.utils import find_swing_highs
    highs  = [1,2,3,5,3,2,1,2,3,4,3,2,1,2,3,4,5,4,3,2,1,2,1]
    lows   = [0] * len(highs)
    closes = [0] * len(highs)
    df = make_df(highs, lows, closes)
    result = find_swing_highs(df, lookback=3)
    assert result.iloc[3] == True

def test_find_swing_lows_detects_trough():
    from strategies.utils import find_swing_lows
    lows   = [5,4,3,1,3,4,5,4,3,2,3,4,5,4,3,2,1,2,3,4,5,4,5]
    highs  = [6] * len(lows)
    closes = [3] * len(lows)
    df = make_df(highs, lows, closes)
    result = find_swing_lows(df, lookback=3)
    assert result.iloc[3] == True

def test_find_liquidity_zones_clusters_equal_highs():
    from strategies.utils import find_liquidity_zones
    highs  = [1,2,3,10.0,2,3,2,10.05,2,3,2,3,2,3,2,3,2,3,2,3,2,3,2,3,2]
    lows   = [0] * len(highs)
    closes = [5] * len(highs)
    df = make_df(highs, lows, closes)
    zones = find_liquidity_zones(df, lookback=3, threshold=0.01)
    assert len(zones) >= 1
    assert any(9.9 < z < 10.2 for z in zones)

def test_calculate_rsi_range():
    from strategies.utils import calculate_rsi
    closes = list(range(50, 100)) + list(range(100, 50, -1))
    df = make_df([c+1 for c in closes], [c-1 for c in closes], closes)
    rsi = calculate_rsi(df)
    valid = rsi.dropna()
    assert (valid >= 0).all() and (valid <= 100).all()

def test_next_liquidity_above_returns_nearest():
    from strategies.utils import next_liquidity_above
    zones = [100.0, 200.0, 300.0]
    assert next_liquidity_above(150.0, zones) == 200.0
    assert next_liquidity_above(250.0, zones) == 300.0
    assert next_liquidity_above(350.0, zones) is None
