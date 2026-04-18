# report.py

def print_report(symbol: str, strategy: str, metrics: dict) -> None:
    """印出單一標的回測結果。"""
    print(f"\n{'='*50}")
    print(f"  標的：{symbol}  |  策略：{strategy}")
    print(f"{'='*50}")
    print(f"  交易筆數：      {metrics['trade_count']}")
    print(f"  勝率：          {metrics['win_rate']}%")
    print(f"  平均淨損益：    {metrics['avg_pnl_net']} USDT")
    print(f"  最大回撤：      {metrics['max_drawdown_pct']}%")
    print(f"  總毛損益：      {metrics['total_pnl_gross']} USDT")
    print(f"  總手續費：      {metrics['total_fees']} USDT")
    print(f"  總淨損益：      {metrics['total_pnl_net']} USDT")
    print(f"{'='*50}")

def print_summary(all_results: list) -> None:
    """印出所有標的的摘要表格。"""
    print(f"\n{'標的':<12}{'策略':<12}{'筆數':>6}{'勝率':>8}{'淨損益':>12}{'手續費':>10}{'最大回撤':>10}")
    print("-" * 60)
    for item in all_results:
        m = item["metrics"]
        print(
            f"{item['symbol']:<12}{item['strategy']:<12}"
            f"{m['trade_count']:>6}{m['win_rate']:>7.1f}%"
            f"{m['total_pnl_net']:>12.2f}"
            f"{m['total_fees']:>10.2f}"
            f"{m['max_drawdown_pct']:>9.1f}%"
        )
