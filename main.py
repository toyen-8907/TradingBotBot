# main.py
import sys
sys.stdout.reconfigure(encoding='utf-8')

from screener import get_top_gainers, get_short_candidates
from data import get_klines
from strategies.wyckoff import generate_signals as wyckoff_signals
from strategies.liq_hunt import generate_signals as liq_hunt_signals
from backtest import run_backtest, calculate_metrics
from report import print_report, print_summary
from config import DEFAULT_TIMEFRAME, MTF_TIMEFRAME

def run_strategy(symbol: str, strategy_name: str, df_signals, df_ohlcv=None, initial_capital=10000.0):
    result  = run_backtest(df_signals, df_ohlcv=df_ohlcv, initial_capital=initial_capital)
    metrics = calculate_metrics(result)
    print_report(symbol, strategy_name, metrics)
    return {"symbol": symbol, "strategy": strategy_name, "metrics": metrics}

def main():
    print("\n=== 策略一：Wyckoff 籌碼累積做多 ===")
    long_symbols = get_top_gainers()
    print(f"篩選出 {len(long_symbols)} 個標的：{long_symbols}")

    all_results = []

    for symbol in long_symbols:
        print(f"\n正在處理 {symbol}...")
        df = get_klines(symbol, DEFAULT_TIMEFRAME)
        df_sig = wyckoff_signals(df)
        result = run_strategy(symbol, "wyckoff", df_sig, df_ohlcv=df)
        all_results.append(result)

    print("\n=== 策略二：流動性獵殺做空 ===")
    short_symbols = get_short_candidates()
    print(f"篩選出 {len(short_symbols)} 個標的：{short_symbols}")

    for symbol in short_symbols:
        print(f"\n正在處理 {symbol}...")
        df    = get_klines(symbol, DEFAULT_TIMEFRAME)
        df_1d = get_klines(symbol, MTF_TIMEFRAME)
        df_sig = liq_hunt_signals(df, df_1d)
        result = run_strategy(symbol, "liq_hunt", df_sig, df_ohlcv=df)
        all_results.append(result)

    print("\n=== 總結 ===")
    print_summary(all_results)

if __name__ == "__main__":
    main()
