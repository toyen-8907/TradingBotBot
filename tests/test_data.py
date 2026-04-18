import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

MOCK_KLINES = [
    [1700000000000, "42000.0", "42500.0", "41800.0", "42300.0", "100.5",
     1700003600000, "4200000", "500", "50.0", "2100000", "0"],
    [1700003600000, "42300.0", "42800.0", "42100.0", "42600.0", "120.3",
     1700007200000, "5000000", "600", "60.0", "2500000", "0"],
]

def test_fetch_klines_returns_dataframe():
    from data import fetch_klines
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = MOCK_KLINES
    with patch("data.requests.get", return_value=mock_resp):
        df = fetch_klines("BTCUSDT", "1h", limit=2)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert len(df) == 2

def test_fetch_klines_types():
    from data import fetch_klines
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = MOCK_KLINES
    with patch("data.requests.get", return_value=mock_resp):
        df = fetch_klines("BTCUSDT", "1h", limit=2)
    assert df["open"].dtype == float
    assert pd.api.types.is_datetime64_any_dtype(df["timestamp"])

def test_get_klines_uses_cache(tmp_path):
    from data import get_klines
    with patch("data.DATA_CACHE_DIR", str(tmp_path)):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = MOCK_KLINES
        with patch("data.requests.get", return_value=mock_resp) as mock_get:
            df1 = get_klines("BTCUSDT", "1h", limit=2)
            df2 = get_klines("BTCUSDT", "1h", limit=2)
        assert mock_get.call_count == 1
        assert len(df2) == 2
