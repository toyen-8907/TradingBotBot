import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

MOCK_TICKERS = [
    {"symbol": "BTCUSDT",  "priceChangePercent": "15.5", "quoteVolume": "50000000"},
    {"symbol": "ETHUSDT",  "priceChangePercent": "35.2", "quoteVolume": "20000000"},
    {"symbol": "XRPUSDT",  "priceChangePercent": "8.0",  "quoteVolume": "10000000"},
    {"symbol": "DOGEUSDT", "priceChangePercent": "42.0", "quoteVolume": "15000000"},
    {"symbol": "BTCBUSD",  "priceChangePercent": "15.0", "quoteVolume": "100000"},
    {"symbol": "SPAMCOINUSDT", "priceChangePercent": "200.0", "quoteVolume": "100"},  # 垃圾幣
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

def test_get_top_gainers_filters_low_volume():
    from screener import get_top_gainers
    with patch("screener.requests.get", return_value=make_mock_ticker_response(MOCK_TICKERS)):
        result = get_top_gainers(min_change_pct=10.0, top_n=10, min_quote_volume=5_000_000)
    assert "SPAMCOINUSDT" not in result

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

def test_is_bearish_engulfing_empty_df():
    from screener import is_bearish_engulfing
    df = pd.DataFrame({"open": [], "close": [], "high": [], "low": []})
    assert is_bearish_engulfing(df) is False

def test_is_bearish_engulfing_single_row():
    from screener import is_bearish_engulfing
    df = pd.DataFrame({
        "open":  [100.0],
        "close": [104.0],
        "high":  [105.0],
        "low":   [ 99.0],
    })
    assert is_bearish_engulfing(df) is False

def test_get_short_candidates_excludes_engulfed():
    from screener import get_short_candidates

    # 做空候選：ETHUSDT 漲幅 35%，但最後 K 線已被吞噬 → 不應入選
    # DOGEUSDT 漲幅 42%，最後 K 線沒被吞噬 → 應入選
    engulfed_df = pd.DataFrame({
        "open":  [100.0, 105.0],
        "close": [104.0,  99.0],
        "high":  [106.0, 106.0],
        "low":   [ 99.0,  98.0],
    })
    clean_df = pd.DataFrame({
        "open":  [100.0, 101.0],
        "close": [104.0, 105.0],
        "high":  [106.0, 106.0],
        "low":   [ 99.0,  99.0],
    })

    short_tickers = [
        {"symbol": "ETHUSDT",  "priceChangePercent": "35.2", "quoteVolume": "20000000"},
        {"symbol": "DOGEUSDT", "priceChangePercent": "42.0", "quoteVolume": "15000000"},
    ]

    def mock_get_klines(symbol, timeframe, limit=3):
        if symbol == "ETHUSDT":
            return engulfed_df
        return clean_df

    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = short_tickers

    with patch("screener.requests.get", return_value=mock_resp), \
         patch("data.get_klines", side_effect=mock_get_klines):
        result = get_short_candidates(top_n=10)

    assert "ETHUSDT" not in result
    assert "DOGEUSDT" in result
