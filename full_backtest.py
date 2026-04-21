"""
full_backtest.py
全宇宙回測：對 Binance USDT-M 永續合約所有標的跑完整策略回測。

用法：
  python full_backtest.py                  # 兩個策略都跑，10 個並發線程
  python full_backtest.py --strategy wyckoff
  python full_backtest.py --strategy liq_hunt
  python full_backtest.py --workers 5 --min-volume 1000000
  python full_backtest.py --top 50         # 只取成交量前 50 名（測試用）

結果儲存：
  data/full_backtest_YYYYMMDD_HHMMSS.csv  — 逐標的詳細結果
"""

import sys
sys.stdout.reconfigure(encoding="utf-8")

import argparse
import time
import threading
import requests
import pandas as pd
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

from data import get_klines
from strategies.wyckoff import generate_signals as wyckoff_signals
from strategies.liq_hunt import generate_signals as liq_hunt_signals
from backtest import run_backtest, calculate_metrics
from config import (
    BINANCE_FUTURES_BASE_URL,
    DEFAULT_TIMEFRAME, MTF_TIMEFRAME,
    KLINE_LIMIT, MTF_KLINE_LIMIT,
    INITIAL_CAPITAL, MAX_LEVERAGE,
    MIN_QUOTE_VOLUME,
)

OUTPUT_DIR = "data"

# ─────────────────────────────────────────────────────────────────────────
# Token Bucket Rate Limiter
# Binance USDT-M fapi 每分鐘 2400 weight，klines = 5 weight
# → 安全上限約 400 req/min = 6.6 req/s，保守取 5 req/s
# ─────────────────────────────────────────────────────────────────────────

class _RateLimiter:
    """Token bucket：限制每秒最多 rate 個請求。"""
    def __init__(self, rate: float = 5.0):
        self._rate      = rate          # tokens per second
        self._tokens    = rate
        self._last_ts   = time.monotonic()
        self._lock      = threading.Lock()

    def acquire(self):
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_ts
            self._last_ts = now
            self._tokens  = min(self._rate, self._tokens + elapsed * self._rate)
            if self._tokens >= 1:
                self._tokens -= 1
            else:
                wait = (1 - self._tokens) / self._rate
                time.sleep(wait)
                self._tokens = 0


_limiter = _RateLimiter(rate=0.5)   # 全局單例，所有線程共用（30 req/min）


# ─────────────────────────────────────────────────────────────────────────
# 取得全宇宙標的
# ─────────────────────────────────────────────────────────────────────────

def get_all_symbols(min_volume: float = MIN_QUOTE_VOLUME,
                    top_n: int = 0) -> list[str]:
    """
    取得 Binance USDT 永續合約所有活躍標的。
    min_volume：24h 最低成交額（USDT）過濾垃圾幣。
    top_n：若 > 0 只取成交量前 top_n 名（用於快速測試）。
    """
    url = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/ticker/24hr"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    tickers = resp.json()

    df = pd.DataFrame(tickers)
    df = df[df["symbol"].str.endswith("USDT")].copy()
    df["quoteVolume"] = df["quoteVolume"].astype(float)
    df = df[df["quoteVolume"] >= min_volume]
    df = df.sort_values("quoteVolume", ascending=False)

    if top_n > 0:
        df = df.head(top_n)

    return df["symbol"].tolist()


# ─────────────────────────────────────────────────────────────────────────
# 單一標的回測
# ─────────────────────────────────────────────────────────────────────────

def _run_wyckoff(symbol: str) -> dict | None:
    """對單一標的跑 Wyckoff 策略回測，回傳結果 dict；失敗回傳 None。"""
    try:
        _limiter.acquire()
        df      = get_klines(symbol, DEFAULT_TIMEFRAME, limit=KLINE_LIMIT, force_refresh=False)
        df_sig  = wyckoff_signals(df)
        result  = run_backtest(df_sig, df_ohlcv=df,
                               initial_capital=INITIAL_CAPITAL,
                               leverage=MAX_LEVERAGE)
        metrics = calculate_metrics(result)
        return {
            "symbol":           symbol,
            "strategy":         "wyckoff",
            "trade_count":      metrics["trade_count"],
            "win_rate":         metrics["win_rate"],
            "total_pnl_net":    metrics["total_pnl_net"],
            "total_pnl_gross":  metrics["total_pnl_gross"],
            "total_fees":       metrics["total_fees"],
            "avg_pnl_net":      metrics["avg_pnl_net"],
            "max_drawdown_pct": metrics["max_drawdown_pct"],
        }
    except Exception as e:
        return {"symbol": symbol, "strategy": "wyckoff", "error": str(e)}


def _run_liq_hunt(symbol: str) -> dict | None:
    """對單一標的跑流動性獵殺策略回測，回傳結果 dict；失敗回傳 None。"""
    try:
        _limiter.acquire()
        df      = get_klines(symbol, DEFAULT_TIMEFRAME, limit=KLINE_LIMIT,    force_refresh=False)
        _limiter.acquire()
        df_1d   = get_klines(symbol, MTF_TIMEFRAME,    limit=MTF_KLINE_LIMIT, force_refresh=False)
        df_sig  = liq_hunt_signals(df, df_1d)
        result  = run_backtest(df_sig, df_ohlcv=df,
                               initial_capital=INITIAL_CAPITAL,
                               leverage=MAX_LEVERAGE)
        metrics = calculate_metrics(result)
        return {
            "symbol":           symbol,
            "strategy":         "liq_hunt",
            "trade_count":      metrics["trade_count"],
            "win_rate":         metrics["win_rate"],
            "total_pnl_net":    metrics["total_pnl_net"],
            "total_pnl_gross":  metrics["total_pnl_gross"],
            "total_fees":       metrics["total_fees"],
            "avg_pnl_net":      metrics["avg_pnl_net"],
            "max_drawdown_pct": metrics["max_drawdown_pct"],
        }
    except Exception as e:
        return {"symbol": symbol, "strategy": "liq_hunt", "error": str(e)}


# ─────────────────────────────────────────────────────────────────────────
# 聚合統計與報告
# ─────────────────────────────────────────────────────────────────────────

def _print_strategy_summary(df: pd.DataFrame, strategy: str):
    s = df[df["strategy"] == strategy].copy()
    ok = s[s["error"].isna()]
    if ok.empty:
        print(f"  {strategy}：無有效結果")
        return

    with_trades = ok[ok["trade_count"] > 0]
    print(f"\n{'─'*60}")
    print(f"  策略：{strategy}")
    print(f"{'─'*60}")
    print(f"  掃描標的數：    {len(ok)}")
    print(f"  有產生訊號：    {len(with_trades)}")
    if len(with_trades) == 0:
        print("  （本策略在所有標的均無訊號）")
        return

    total_trades = with_trades["trade_count"].sum()
    total_pnl    = with_trades["total_pnl_net"].sum()
    avg_wr       = with_trades["win_rate"].mean()
    avg_dd       = with_trades["max_drawdown_pct"].mean()
    max_dd       = with_trades["max_drawdown_pct"].max()
    total_fees   = with_trades["total_fees"].sum()

    # 勝率 >= 50% 且有訊號的標的比例
    good_symbols = (with_trades["win_rate"] >= 50).sum()

    print(f"  總交易筆數：    {total_trades}")
    print(f"  總淨損益：      {total_pnl:+.2f} USDT")
    print(f"  平均勝率：      {avg_wr:.1f}%")
    print(f"  勝率 ≥ 50% 標的：{good_symbols} / {len(with_trades)}")
    print(f"  平均最大回撤：  {avg_dd:.1f}%")
    print(f"  最大單標的回撤：{max_dd:.1f}%")
    print(f"  總手續費：      {total_fees:.2f} USDT")

    # Top 10 淨損益最佳標的
    top10 = with_trades.nlargest(10, "total_pnl_net")[
        ["symbol", "trade_count", "win_rate", "total_pnl_net", "max_drawdown_pct"]
    ]
    print(f"\n  Top 10 標的（總淨損益）：")
    print(f"  {'標的':<14} {'筆數':>5} {'勝率':>7} {'淨損益':>10} {'最大DD':>8}")
    for _, r in top10.iterrows():
        print(f"  {r['symbol']:<14} {int(r['trade_count']):>5} "
              f"{r['win_rate']:>6.1f}% {r['total_pnl_net']:>10.2f} {r['max_drawdown_pct']:>7.1f}%")

    # 底部 5 名
    bot5 = with_trades.nsmallest(5, "total_pnl_net")[
        ["symbol", "trade_count", "win_rate", "total_pnl_net"]
    ]
    print(f"\n  Bottom 5 標的（總淨損益）：")
    for _, r in bot5.iterrows():
        print(f"  {r['symbol']:<14} {int(r['trade_count']):>5} "
              f"{r['win_rate']:>6.1f}% {r['total_pnl_net']:>10.2f}")


def _print_full_summary(df: pd.DataFrame, elapsed: float):
    ok  = df[df["error"].isna()]
    err = df[df["error"].notna()]

    print(f"\n{'='*60}")
    print(f"  全宇宙回測完成  耗時 {elapsed:.0f} 秒")
    print(f"{'='*60}")
    print(f"  總標的數：      {df['symbol'].nunique()}")
    print(f"  成功：          {ok['symbol'].nunique()}")
    print(f"  失敗：          {err['symbol'].nunique()}")

    for strat in df["strategy"].unique():
        _print_strategy_summary(df, strat)

    print(f"\n{'='*60}")


# ─────────────────────────────────────────────────────────────────────────
# 主程式
# ─────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="全宇宙回測：對所有 Binance USDT-M 永續合約跑策略回測")
    parser.add_argument("--strategy",   choices=["wyckoff", "liq_hunt", "both"], default="both",
                        help="要跑的策略（預設 both）")
    parser.add_argument("--workers",    type=int, default=3,
                        help="並發線程數（預設 3；配合 --rate 一起調整）")
    parser.add_argument("--rate",       type=float, default=0.5,
                        help="每秒最多 API 請求數（預設 0.5 = 30次/分鐘）")
    parser.add_argument("--min-volume", type=float, default=MIN_QUOTE_VOLUME,
                        help=f"24h 最低成交額過濾（預設 {MIN_QUOTE_VOLUME:,.0f} USDT）")
    parser.add_argument("--top",        type=int, default=0,
                        help="只取成交量前 N 名（0 = 不限，預設 0）")
    parser.add_argument("--no-cache",   action="store_true",
                        help="強制重新抓取 K 線（忽略本地快取）")
    args = parser.parse_args()

    # 套用使用者指定的速率限制
    _limiter._rate = args.rate

    # ── 取全宇宙標的 ────────────────────────────────────────────────
    print(f"抓取 Binance USDT-M 全標的列表（min_volume={args.min_volume:,.0f}）...")
    symbols = get_all_symbols(min_volume=args.min_volume, top_n=args.top)
    print(f"共 {len(symbols)} 個標的\n")

    run_strategies = []
    if args.strategy in ("wyckoff", "both"):
        run_strategies.append(("wyckoff",   _run_wyckoff))
    if args.strategy in ("liq_hunt", "both"):
        run_strategies.append(("liq_hunt",  _run_liq_hunt))

    all_rows = []
    t_start  = time.time()

    for strat_name, strat_fn in run_strategies:
        total    = len(symbols)
        done     = 0
        print(f"[{strat_name}] 開始回測 {total} 個標的（{args.workers} 線程）...")

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(strat_fn, sym): sym for sym in symbols}
            for fut in as_completed(futures):
                done += 1
                result = fut.result()
                if result is not None:
                    all_rows.append(result)

                # 進度列
                sym = futures[fut]
                if "error" in result:
                    status = f"✗ {result['error'][:40]}"
                else:
                    tc = result.get("trade_count", 0)
                    wr = result.get("win_rate", 0)
                    pnl = result.get("total_pnl_net", 0)
                    status = f"✓ {tc}筆 勝率{wr:.0f}% PnL{pnl:+.1f}"

                print(f"  [{done:>3}/{total}] {sym:<14} {status}")

        print(f"[{strat_name}] 完成\n")

    elapsed = time.time() - t_start

    # ── 整理結果 DataFrame ──────────────────────────────────────────
    df = pd.DataFrame(all_rows)
    # 確保欄位齊全
    for col in ["trade_count", "win_rate", "total_pnl_net", "total_pnl_gross",
                "total_fees", "avg_pnl_net", "max_drawdown_pct", "error"]:
        if col not in df.columns:
            df[col] = None

    # ── 儲存 ────────────────────────────────────────────────────────
    ts         = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path   = f"{OUTPUT_DIR}/full_backtest_{ts}.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"結果已儲存：{out_path}")

    # ── 輸出摘要 ─────────────────────────────────────────────────────
    _print_full_summary(df, elapsed)


if __name__ == "__main__":
    main()
