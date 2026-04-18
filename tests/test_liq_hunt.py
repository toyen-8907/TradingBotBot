# tests/test_liq_hunt.py
import pandas as pd
import numpy as np
import pytest

def make_df(n=50):
    prices = list(range(100, 100 + n))
    return pd.DataFrame({
        "open":   [p - 0.3 for p in prices],
        "high":   [p + 1.0 for p in prices],
        "low":    [p - 1.0 for p in prices],
        "close":  prices,
        "volume": [100.0] * n,
    })

def test_generate_signals_returns_required_columns():
    from strategies.liq_hunt import generate_signals
    df = make_df()
    df_1d = make_df(100)
    result = generate_signals(df, df_1d)
    for col in ["signal", "entry", "stop", "target"]:
        assert col in result.columns

def test_generate_signals_signal_values():
    from strategies.liq_hunt import generate_signals
    df = make_df()
    df_1d = make_df(100)
    result = generate_signals(df, df_1d)
    assert set(result["signal"].unique()).issubset({0, -1})

def test_is_shooting_star_detects_pin():
    from strategies.liq_hunt import is_shooting_star
    candle = pd.Series({
        "open": 100.0, "close": 100.5,
        "high": 103.0, "low":    99.8
    })
    assert is_shooting_star(candle, prev_high=101.0) is True

def test_is_shooting_star_rejects_normal_candle():
    from strategies.liq_hunt import is_shooting_star
    candle = pd.Series({
        "open": 100.0, "close": 102.0,
        "high": 102.5, "low":    99.5
    })
    assert is_shooting_star(candle, prev_high=99.0) is False

def test_short_stop_above_entry():
    from strategies.liq_hunt import generate_signals
    df = make_df(80)
    df_1d = make_df(200)
    result = generate_signals(df, df_1d)
    signals = result[result["signal"] == -1]
    if not signals.empty:
        assert (signals["stop"] > signals["entry"]).all()
