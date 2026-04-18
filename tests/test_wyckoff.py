# tests/test_wyckoff.py
import pandas as pd
import numpy as np
import pytest

def make_wyckoff_df():
    """
    構造一個有明確 Wyckoff 進場點的資料：
    前段放量上漲 → 中段縮量拉回 → 最後陽線放量反彈（進場點）
    """
    prices = (
        [100 + i * 0.5 for i in range(15)] +
        [107 - i * 0.3 for i in range(10)] +
        [104 + i * 0.2 for i in range(15)]
    )
    volumes = (
        [200 + i * 10 for i in range(15)] +
        [80 - i * 2  for i in range(10)] +
        [150 + i * 5 for i in range(15)]
    )
    df = pd.DataFrame({
        "open":   [p - 0.2 for p in prices],
        "high":   [p + 0.5 for p in prices],
        "low":    [p - 0.5 for p in prices],
        "close":  prices,
        "volume": volumes,
    })
    return df

def test_generate_signals_returns_required_columns():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    for col in ["signal", "entry", "stop", "target"]:
        assert col in result.columns

def test_generate_signals_signal_values():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    assert set(result["signal"].unique()).issubset({0, 1})

def test_generate_signals_target_above_entry():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    signals = result[result["signal"] == 1]
    if not signals.empty:
        assert (signals["target"] > signals["entry"]).all()

def test_generate_signals_stop_below_entry():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    signals = result[result["signal"] == 1]
    if not signals.empty:
        assert (signals["stop"] < signals["entry"]).all()
