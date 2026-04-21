# main.py
import sys
sys.stdout.reconfigure(encoding='utf-8')

import argparse
import time
from datetime import datetime, timezone, timedelta

from screener import get_top_gainers, get_short_candidates
from data import get_klines
from strategies.wyckoff import generate_signals as wyckoff_signals
from strategies.liq_hunt import generate_signals as liq_hunt_signals
from backtest import run_backtest, calculate_metrics
from report import print_report, print_summary
import trades_history as th
from config import (
    DEFAULT_TIMEFRAME, MTF_TIMEFRAME, MTF_KLINE_LIMIT,
    INITIAL_CAPITAL, MAX_LEVERAGE, TAKER_FEE, RISK_PER_TRADE_PCT,
    RECENT_SIGNAL_HOURS,
)


def _run_all(force_refresh: bool = False) -> tuple[list, list]:
    """
    執行完整一輪掃描。
    回傳 (all_results, raw_trades)：
      all_results — 每個 symbol 的 {symbol, strategy, metrics}，供 print_summary 用
      raw_trades  — 原始交易紀錄 list，供持久化儲存
    """
    all_results = []
    raw_trades  = []

    long_symbols = get_top_gainers()
    print(f"\n[做多] 篩選出 {len(long_symbols)} 個標的")
    for symbol in long_symbols:
        try:
            df      = get_klines(symbol, DEFAULT_TIMEFRAME, force_refresh=force_refresh)
            df_sig  = wyckoff_signals(df)
            result  = run_backtest(df_sig, df_ohlcv=df, initial_capital=INITIAL_CAPITAL, leverage=MAX_LEVERAGE)
            metrics = calculate_metrics(result)
            for t in result["trades"]:
                t["symbol"] = symbol
                t["strategy"] = "wyckoff"
            raw_trades.extend(result["trades"])
            all_results.append({"symbol": symbol, "strategy": "wyckoff", "metrics": metrics})
        except Exception as e:
            print(f"  ⚠ {symbol} 處理失敗：{e}")

    short_symbols = get_short_candidates()
    print(f"[做空] 篩選出 {len(short_symbols)} 個標的")
    for symbol in short_symbols:
        try:
            df      = get_klines(symbol, DEFAULT_TIMEFRAME, force_refresh=force_refresh)
            df_1d   = get_klines(symbol, MTF_TIMEFRAME, limit=MTF_KLINE_LIMIT, force_refresh=force_refresh)
            df_sig  = liq_hunt_signals(df, df_1d)
            result  = run_backtest(df_sig, df_ohlcv=df, initial_capital=INITIAL_CAPITAL, leverage=MAX_LEVERAGE)
            metrics = calculate_metrics(result)
            for t in result["trades"]:
                t["symbol"] = symbol
                t["strategy"] = "liq_hunt"
            raw_trades.extend(result["trades"])
            all_results.append({"symbol": symbol, "strategy": "liq_hunt", "metrics": metrics})
        except Exception as e:
            print(f"  ⚠ {symbol} 處理失敗：{e}")

    # 只保留「最近 RECENT_SIGNAL_HOURS 小時」內的訊號存入歷史
    # 回測指標仍用完整歷史計算（上面的 all_results 不受影響）
    cutoff = datetime.now(timezone.utc) - timedelta(hours=RECENT_SIGNAL_HOURS)
    raw_trades = [
        t for t in raw_trades
        if t.get("timestamp") is not None and t["timestamp"] >= cutoff
    ]

    return all_results, raw_trades


def _quick_stats(trades_df, leverage: int = MAX_LEVERAGE) -> dict:
    """從持久化 DataFrame 重算指定槓桿的統計。"""
    if trades_df.empty:
        return {"total": 0, "wins": 0, "pnl": 0.0, "fees": 0.0, "final_capital": INITIAL_CAPITAL}

    capital    = INITIAL_CAPITAL
    wins       = 0
    total_pnl  = 0.0
    total_fees = 0.0

    for _, row in trades_df.iterrows():
        risk_per_unit = abs(float(row["entry"]) - float(row["stop"]))
        if risk_per_unit == 0:
            continue
        risk_amount = capital * RISK_PER_TRADE_PCT  # 與 run_backtest 一致：1% 固定風險，槓桿只做倉位上限
        size    = risk_amount / risk_per_unit
        pos_val = size * float(row["entry"])
        max_pos = capital * leverage
        if pos_val > max_pos:
            size    = max_pos / float(row["entry"])
            pos_val = max_pos

        if row["direction"] == "long":
            pnl_gross = size * (float(row["exit_price"]) - float(row["entry"]))
        else:
            pnl_gross = size * (float(row["entry"]) - float(row["exit_price"]))

        fee     = (pos_val + size * float(row["exit_price"])) * TAKER_FEE
        pnl_net = pnl_gross - fee
        capital    += pnl_net
        total_pnl  += pnl_net
        total_fees += fee
        if pnl_net > 0:
            wins += 1

    return {
        "total":         len(trades_df),
        "wins":          wins,
        "pnl":           round(total_pnl, 4),
        "fees":          round(total_fees, 4),
        "final_capital": round(capital, 4),
    }


def _print_cumulative(trades_df, scan_count: int):
    stats = _quick_stats(trades_df)
    total = stats["total"]
    if total == 0:
        print("  尚無任何交易紀錄")
        return
    wins = stats["wins"]
    print(f"\n{'='*55}")
    print(f"  累積統計（第 {scan_count} 次掃描，{datetime.now().strftime('%Y-%m-%d %H:%M')}）")
    print(f"{'='*55}")
    print(f"  總交易筆數：{total}")
    print(f"  勝率：      {wins/total*100:.1f}%  ({wins}勝/{total-wins}負)")
    print(f"  總淨損益：  {stats['pnl']:+.2f} USDT")
    print(f"  總手續費：  {stats['fees']:.2f} USDT")
    print(f"  最終資金：  {stats['final_capital']:.2f} USDT  (初始 {INITIAL_CAPITAL:.0f})")
    print(f"{'='*55}")


def main():
    parser = argparse.ArgumentParser(description="TradingBotBot 回測系統")
    parser.add_argument("--loop", action="store_true",
                        help="連續掃描模式：持續累積回測紀錄直到 Ctrl+C")
    parser.add_argument("--interval", type=int, default=60,
                        help="掃描間隔（分鐘，預設 60）")
    args = parser.parse_args()

    history = th.load()
    print(f"載入歷史紀錄：{len(history)} 筆")

    if args.loop:
        # ── 連續掃描模式 ──────────────────────────────────────────────
        print(f"連續掃描模式啟動，每 {args.interval} 分鐘掃描一次。按 Ctrl+C 中斷。")
        scan_count = 0
        try:
            while True:
                scan_count += 1
                print(f"\n{'─'*55}")
                print(f"  第 {scan_count} 次掃描 — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"{'─'*55}")

                _, raw_trades = _run_all(force_refresh=(scan_count > 1))
                history, added = th.append_new(history, raw_trades)
                if added > 0:
                    th.save(history)
                    print(f"  新增 {added} 筆，累積 {len(history)} 筆（已存檔）")
                else:
                    print(f"  無新增，累積 {len(history)} 筆")

                _print_cumulative(history, scan_count)
                print(f"\n  下次掃描：{args.interval} 分鐘後")
                time.sleep(args.interval * 60)

        except KeyboardInterrupt:
            print("\n\n程式已中斷。最終累積結果：")
            _print_cumulative(history, scan_count)

    else:
        # ── 單次掃描模式 ──────────────────────────────────────────────
        all_results, raw_trades = _run_all(force_refresh=False)

        # 個別報告
        for r in all_results:
            print_report(r["symbol"], r["strategy"], r["metrics"])

        print("\n=== 總結 ===")
        print_summary(all_results)

        # 儲存歷史
        history, added = th.append_new(history, raw_trades)
        if added > 0:
            th.save(history)
            print(f"\n已儲存 {added} 筆新交易紀錄（累積 {len(history)} 筆）")


if __name__ == "__main__":
    main()
