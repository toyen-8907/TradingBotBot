# backtest.py
import pandas as pd
import numpy as np
from config import (
    MAKER_FEE, TAKER_FEE, USE_TAKER_FEE,
    INITIAL_CAPITAL, RISK_PER_TRADE_PCT
)


def _fee_rate() -> float:
    return TAKER_FEE if USE_TAKER_FEE else MAKER_FEE


def run_backtest(df_signals: pd.DataFrame,
                 initial_capital: float = INITIAL_CAPITAL) -> dict:
    """
    根據信號欄位模擬交易。
    signal: 1=做多, -1=做空, 0=無
    假設每筆交易都能以 entry 進場、target 出場（最佳情境回測）。
    """
    capital  = initial_capital
    trades   = []
    fee_rate = _fee_rate()

    for idx, row in df_signals[df_signals["signal"] != 0].iterrows():
        direction = int(row["signal"])
        entry  = float(row["entry"])
        stop   = float(row["stop"])
        target = float(row["target"])

        if any(np.isnan(v) for v in [entry, stop, target]):
            continue

        risk_per_unit  = abs(entry - stop)
        if risk_per_unit == 0:
            continue

        risk_amount    = capital * RISK_PER_TRADE_PCT
        size           = risk_amount / risk_per_unit
        position_value = size * entry
        entry_fee      = position_value * fee_rate

        if direction == 1:
            pnl_gross = size * (target - entry)
        else:
            pnl_gross = size * (entry - target)

        exit_value = size * target
        exit_fee   = exit_value * fee_rate
        pnl_net    = pnl_gross - entry_fee - exit_fee
        capital   += pnl_net

        trades.append({
            "timestamp":     idx,
            "direction":     "long" if direction == 1 else "short",
            "entry":         entry,
            "stop":          stop,
            "target":        target,
            "size":          round(size, 6),
            "pnl_gross":     round(pnl_gross, 4),
            "entry_fee":     round(entry_fee,  4),
            "exit_fee":      round(exit_fee,   4),
            "pnl_net":       round(pnl_net,    4),
            "capital_after": round(capital,    4),
        })

    return {"trades": trades, "final_capital": round(capital, 4)}


def calculate_metrics(result: dict) -> dict:
    """計算回測績效指標（含/不含手續費）。"""
    trades = result["trades"]
    if not trades:
        return {
            "win_rate": 0, "avg_pnl_net": 0,
            "max_drawdown_pct": 0, "trade_count": 0,
            "total_pnl_gross": 0, "total_pnl_net": 0,
            "total_fees": 0
        }

    df = pd.DataFrame(trades)
    wins     = (df["pnl_net"] > 0).sum()
    win_rate = wins / len(df) * 100

    curve  = df["capital_after"].values
    peak   = curve[0]
    max_dd = 0.0
    for c in curve:
        if c > peak:
            peak = c
        dd = (peak - c) / peak if peak > 0 else 0
        max_dd = max(max_dd, dd)

    total_fees = (df["entry_fee"] + df["exit_fee"]).sum()

    return {
        "win_rate":         round(win_rate, 2),
        "avg_pnl_net":      round(df["pnl_net"].mean(), 4),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "trade_count":      len(df),
        "total_pnl_gross":  round(df["pnl_gross"].sum(), 4),
        "total_pnl_net":    round(df["pnl_net"].sum(), 4),
        "total_fees":       round(total_fees, 4),
    }
