import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

MOCK_TICKERS = [
    {"symbol": "BTCUSDT",  "priceChangePercent": "15.5", "quoteVolume": "1000000"},
    {"symbol": "ETHUSDT",  "priceChangePercent": "35.2", "quoteVolume": "500000"},
    {"symbol": "XRPUSDT",  "priceChangePercent": "8.0",  "quoteVolume": "200000"},
    {"symbol": "DOGEUSDT", "priceChangePercent": "42.0", "quoteVolume": "300000"},
    {"symbol": "BTCBUSD",  "priceChangePercent": "15.0", "quoteVolume": "100000"},
]

def make_mock_ticker_response(tickers):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = tickers
    return mock_resp

def test_get_top_gainers_filters_usdt_only():
    from screener import get_top_gainers
    with patch("screener.requests.get", return_value=make_mock_ticker_response(MOCK_TICKERS)):
        result = get_top_gainers(min_change_pct=10.0, top_n=10)
    assert "BTCBUSD" not in result
    assert all(s.endswith("USDT") for s in result)

def test_get_top_gainers_applies_threshold():
    from screener import get_top_gainers
    with patch("screener.requests.get", return_value=make_mock_ticker_response(MOCK_TICKERS)):
        result = get_top_gainers(min_change_pct=10.0, top_n=10)
    assert "XRPUSDT" not in result

def test_get_top_gainers_sorted_descending():
    from screener import get_top_gainers
    with patch("screener.requests.get", return_value=make_mock_ticker_response(MOCK_TICKERS)):
        result = get_top_gainers(min_change_pct=10.0, top_n=10)
    assert result[0] == "DOGEUSDT"

def test_is_bearish_engulfing_detects_engulf():
    from screener import is_bearish_engulfing
    df = pd.DataFrame({
        "open":  [100.0, 105.0],
        "close": [104.0,  99.0],
        "high":  [106.0, 106.0],
        "low":   [ 99.0,  98.0],
    })
    assert is_bearish_engulfing(df) is True

def test_is_bearish_engulfing_no_engulf():
    from screener import is_bearish_engulfing
    df = pd.DataFrame({
        "open":  [100.0, 103.0],
        "close": [104.0, 102.0],
        "high":  [105.0, 104.0],
        "low":   [ 99.0, 101.0],
    })
    assert is_bearish_engulfing(df) is False
