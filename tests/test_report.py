# tests/test_report.py
import pytest

SAMPLE_METRICS = {
    "win_rate": 60.0,
    "avg_pnl_net": 25.5,
    "max_drawdown_pct": 12.3,
    "trade_count": 10,
    "total_pnl_gross": 300.0,
    "total_pnl_net": 255.0,
    "total_fees": 45.0,
}

def test_print_report_outputs_key_fields(capsys):
    from report import print_report
    print_report("BTCUSDT", "wyckoff", SAMPLE_METRICS)
    captured = capsys.readouterr()
    assert "BTCUSDT" in captured.out
    assert "60.0" in captured.out
    assert "255.0" in captured.out
    assert "45.0" in captured.out

def test_print_report_shows_gross_and_net(capsys):
    from report import print_report
    print_report("ETHUSDT", "liq_hunt", SAMPLE_METRICS)
    captured = capsys.readouterr()
    assert "300.0" in captured.out
    assert "255.0" in captured.out
