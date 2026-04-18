# tests/test_backtest.py
import pandas as pd
import pytest


def make_signal_df(entries):
    """entries: list of (signal, entry, stop, target)"""
    rows = []
    for sig, ent, stp, tgt in entries:
        rows.append({
            "signal": sig, "entry": ent,
            "stop":   stp, "target": tgt
        })
    return pd.DataFrame(rows)


def test_run_backtest_returns_trades_and_capital():
    from backtest import run_backtest
    df = make_signal_df([(1, 100.0, 95.0, 110.0)])
    result = run_backtest(df, initial_capital=10000.0)
    assert "trades" in result
    assert "final_capital" in result
    assert len(result["trades"]) == 1


def test_run_backtest_deducts_fees():
    from backtest import run_backtest
    df = make_signal_df([(1, 100.0, 95.0, 110.0)])
    result = run_backtest(df, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["entry_fee"] > 0
    assert trade["exit_fee"] > 0
    assert trade["pnl_net"] < trade["pnl_gross"]


def test_run_backtest_short_direction():
    from backtest import run_backtest
    df = make_signal_df([(-1, 100.0, 105.0, 90.0)])
    result = run_backtest(df, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["direction"] == "short"
    assert trade["pnl_gross"] > 0


def test_calculate_metrics_win_rate():
    from backtest import run_backtest, calculate_metrics
    df = make_signal_df([
        (1,  100.0, 95.0, 110.0),
        (1,  100.0, 95.0, 110.0),
        (-1, 100.0, 105.0, 90.0),
    ])
    result = run_backtest(df, initial_capital=10000.0)
    metrics = calculate_metrics(result)
    assert metrics["win_rate"] == 100.0
    assert metrics["trade_count"] == 3


def test_calculate_metrics_empty():
    from backtest import calculate_metrics
    metrics = calculate_metrics({"trades": []})
    assert metrics["trade_count"] == 0
    assert metrics["win_rate"] == 0


def test_run_backtest_stop_loss_simulation():
    """停損觸發時，pnl_net 應為負值。"""
    from backtest import run_backtest
    # 信號在 index=5 進場做多，entry=100, stop=95, target=120
    signal_df = pd.DataFrame([{
        "signal": 1, "entry": 100.0, "stop": 95.0, "target": 120.0
    }], index=[5])

    # K 線資料：index 6 的 low = 94（碰停損）
    ohlcv = pd.DataFrame({
        "open":  [99.0] * 10,
        "high":  [101.0] * 10,
        "low":   [98.0, 98.0, 98.0, 98.0, 98.0, 98.0, 94.0, 98.0, 98.0, 98.0],
        "close": [100.0] * 10,
    })
    result = run_backtest(signal_df, df_ohlcv=ohlcv, initial_capital=10000.0)
    assert len(result["trades"]) == 1
    trade = result["trades"][0]
    assert trade["hit_target"] is False
    assert trade["pnl_net"] < 0


def test_run_backtest_target_hit():
    """停利觸發時，hit_target 為 True，pnl_net 為正。"""
    from backtest import run_backtest
    signal_df = pd.DataFrame([{
        "signal": 1, "entry": 100.0, "stop": 95.0, "target": 110.0
    }], index=[5])

    ohlcv = pd.DataFrame({
        "open":  [100.0] * 10,
        "high":  [101.0, 101.0, 101.0, 101.0, 101.0, 101.0, 115.0, 101.0, 101.0, 101.0],
        "low":   [99.0] * 10,
        "close": [100.0] * 10,
    })
    result = run_backtest(signal_df, df_ohlcv=ohlcv, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["hit_target"] is True
    assert trade["pnl_net"] > 0


def test_run_backtest_optimistic_mode_unchanged():
    """不傳 df_ohlcv 時維持原來的樂觀模式。"""
    from backtest import run_backtest
    df = pd.DataFrame([{"signal": 1, "entry": 100.0, "stop": 95.0, "target": 110.0}])
    result = run_backtest(df, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["hit_target"] is True
    assert trade["exit_price"] == 110.0
