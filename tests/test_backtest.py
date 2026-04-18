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
