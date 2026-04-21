# backtest.py
import pandas as pd
import numpy as np
from config import (
    MAKER_FEE, TAKER_FEE, USE_TAKER_FEE,
    INITIAL_CAPITAL, RISK_PER_TRADE_PCT, MAX_LEVERAGE
)

def _fee_rate() -> float:
    return TAKER_FEE if USE_TAKER_FEE else MAKER_FEE

def _simulate_exit(df_ohlcv: pd.DataFrame, entry_idx: int,
                   entry: float, stop: float, target: float,
                   direction: int) -> tuple:
    """
    從進場後逐根K線模擬，回傳 (exit_price, hit_target, exit_timestamp)。
    direction: 1=多, -1=空
    規則：同一根K線內，假設先觸發對你不利的方向（保守假設）。
    """
    for i in range(entry_idx + 1, len(df_ohlcv)):
        candle = df_ohlcv.iloc[i]
        ts = candle.get("timestamp", i)
        if direction == 1:
            if candle["low"] <= stop:
                return stop,   False, ts
            if candle["high"] >= target:
                return target, True,  ts
        else:
            if candle["high"] >= stop:
                return stop,   False, ts
            if candle["low"] <= target:
                return target, True,  ts
    last = df_ohlcv.iloc[-1]
    last_close = last["close"]
    last_ts    = last.get("timestamp", len(df_ohlcv) - 1)
    hit = (direction == 1 and last_close > entry) or \
          (direction == -1 and last_close < entry)
    return last_close, hit, last_ts

def run_backtest(df_signals: pd.DataFrame,
                 df_ohlcv: pd.DataFrame = None,
                 initial_capital: float = INITIAL_CAPITAL,
                 leverage: int = MAX_LEVERAGE) -> dict:
    """
    根據信號欄位模擬交易。
    signal: 1=做多, -1=做空, 0=無

    若提供 df_ohlcv，則逐根K線模擬停損/停利（真實模式）。
    若未提供 df_ohlcv，假設每筆都打到停利（樂觀模式，向後相容）。
    """
    capital  = initial_capital
    trades   = []
    fee_rate = _fee_rate()

    signal_rows = df_signals[df_signals["signal"] != 0]

    for idx, row in signal_rows.iterrows():
        direction = int(row["signal"])
        entry  = float(row["entry"])
        stop   = float(row["stop"])
        target = float(row["target"])

        if any(np.isnan(v) for v in [entry, stop, target]):
            continue

        risk_per_unit = abs(entry - stop)
        if risk_per_unit == 0:
            continue

        risk_amount    = capital * RISK_PER_TRADE_PCT
        size           = risk_amount / risk_per_unit
        position_value = size * entry
        # 槓桿上限：倉位名義價值不超過 capital × leverage
        max_position   = capital * leverage
        if position_value > max_position:
            size           = max_position / entry
            position_value = max_position
        entry_fee      = position_value * fee_rate

        # 決定出場價
        if df_ohlcv is not None:
            # 找進場 index 在 df_ohlcv 中的位置
            try:
                entry_pos = df_ohlcv.index.get_loc(idx)
            except KeyError:
                # index 對不上時用最接近的位置
                entry_pos = max(0, len(df_ohlcv) - 2)
            exit_price, hit_target, exit_ts = _simulate_exit(
                df_ohlcv, entry_pos, entry, stop, target, direction
            )
        else:
            # 樂觀模式：假設打到停利
            exit_price, hit_target, exit_ts = target, True, None

        if direction == 1:
            pnl_gross = size * (exit_price - entry)
        else:
            pnl_gross = size * (entry - exit_price)

        exit_value = size * exit_price
        exit_fee   = abs(exit_value) * fee_rate
        pnl_net    = pnl_gross - entry_fee - exit_fee
        capital   += pnl_net

        trades.append({
            "timestamp":       row.get("timestamp", idx),
            "exit_timestamp":  exit_ts,
            "direction":       "long" if direction == 1 else "short",
            "entry":           entry,
            "stop":            stop,
            "target":          target,
            "exit_price":      round(exit_price, 6),
            "hit_target":      hit_target,
            "size":            round(size, 6),
            "pnl_gross":       round(pnl_gross, 4),
            "entry_fee":       round(entry_fee,  4),
            "exit_fee":        round(exit_fee,   4),
            "pnl_net":         round(pnl_net,    4),
            "capital_after":   round(capital,    4),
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
