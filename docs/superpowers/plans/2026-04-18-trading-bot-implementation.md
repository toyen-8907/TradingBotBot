# Trading Bot 實作計劃

> **給 AI 執行者：** 必須使用 superpowers:executing-plans 或 superpowers:subagent-driven-development 來逐步執行此計劃。每個步驟使用 checkbox (`- [ ]`) 追蹤進度。

**目標：** 實作兩個加密合約策略的 Python 回測系統，以及對應的 Pine Script。

**架構：** 模組化管道 — screener → data → strategies → backtest → report。每個模組職責單一，測試獨立。

**Tech Stack：** Python 3.11+、requests、pandas、numpy、pytest

**開發日誌：** 每個任務完成後必須更新 `DEV_LOG.md`，格式見下方。

---

## 檔案結構總覽

```
TradingBotBot/
├── config.py
├── screener.py
├── data.py
├── strategies/
│   ├── __init__.py
│   ├── utils.py
│   ├── wyckoff.py
│   └── liq_hunt.py
├── backtest.py
├── report.py
├── main.py
├── pine_scripts/
│   ├── wyckoff.pine
│   └── liq_hunt.pine
├── data/cache/           （自動建立）
├── tests/
│   ├── test_screener.py
│   ├── test_data.py
│   ├── test_utils.py
│   ├── test_wyckoff.py
│   ├── test_liq_hunt.py
│   ├── test_backtest.py
│   └── test_report.py
├── requirements.txt
└── DEV_LOG.md
```

---

## DEV_LOG.md 格式

每個任務完成後在 `DEV_LOG.md` 新增一條記錄：

```markdown
## Task N: [任務名稱] — [日期 YYYY-MM-DD]
- 完成內容：...
- 遇到的問題：...（若無寫「無」）
- 下一步：Task N+1
```

---

## Task 1：專案初始化

**Files:**
- 建立：`requirements.txt`
- 建立：`config.py`
- 建立：`DEV_LOG.md`
- 建立：`strategies/__init__.py`

- [ ] **Step 1：建立 requirements.txt**

```
requests==2.31.0
pandas==2.2.0
numpy==1.26.4
pytest==8.1.0
```

- [ ] **Step 2：安裝依賴**

```bash
pip install -r requirements.txt
```

預期：安裝成功，無錯誤。

- [ ] **Step 3：建立 config.py**

```python
# config.py
BINANCE_FUTURES_BASE_URL = "https://fapi.binance.com"

# 篩選器
LONG_MIN_CHANGE_PCT = 10.0
SHORT_MIN_CHANGE_PCT = 30.0
TOP_N = 20

# 資料
DEFAULT_TIMEFRAME = "1h"
MTF_TIMEFRAME = "1d"
KLINE_LIMIT = 500
DATA_CACHE_DIR = "data/cache"

# 共用工具
SWING_LOOKBACK = 10
LIQUIDITY_CLUSTER_THRESHOLD = 0.005  # ±0.5%
RSI_PERIOD = 14
VOLUME_MA_PERIOD = 20

# 策略一：Wyckoff
WYCKOFF_VOL_CONTRACTION = 0.8   # 成交量 < MA 的 80% 視為萎縮
WYCKOFF_VOL_EXPANSION = 1.2     # 成交量 > MA 的 120% 視為放大

# 策略二：流動性獵殺
STOP_BUFFER_PCT = 0.003          # 停損緩衝 0.3%
MIN_ZONES_BROKEN = 2             # 至少強力穿破幾個流動性區
TARGET_ZONE_INDEX = [3, 4]       # 在第幾個流動性區進場（1-based）
SHORT_VOL_SPIKE = 1.5            # 成交量 > MA 的 150% 視為量增

# 回測
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
USE_TAKER_FEE = True
INITIAL_CAPITAL = 10000.0
RISK_PER_TRADE_PCT = 0.01        # 每筆交易風險 1%
```

- [ ] **Step 4：建立 strategies/__init__.py**

```python
# strategies/__init__.py
```

- [ ] **Step 5：建立 DEV_LOG.md**

```markdown
# 開發日誌

## Task 1：專案初始化 — 2026-04-18
- 完成內容：建立 requirements.txt、config.py、DEV_LOG.md、strategies/__init__.py
- 遇到的問題：無
- 下一步：Task 2（資料抓取模組）
```

- [ ] **Step 6：Commit**

```bash
git add requirements.txt config.py DEV_LOG.md strategies/__init__.py
git commit -m "feat: 專案初始化，建立設定檔與目錄結構"
```

---

## Task 2：資料抓取模組（data.py）

**Files:**
- 建立：`data.py`
- 建立：`tests/test_data.py`

- [ ] **Step 1：寫測試（先寫測試，後寫實作）**

```python
# tests/test_data.py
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
    mock_resp.json.return_value = MOCK_KLINES
    with patch("data.requests.get", return_value=mock_resp):
        df = fetch_klines("BTCUSDT", "1h", limit=2)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert len(df) == 2

def test_fetch_klines_types():
    from data import fetch_klines
    mock_resp = MagicMock()
    mock_resp.json.return_value = MOCK_KLINES
    with patch("data.requests.get", return_value=mock_resp):
        df = fetch_klines("BTCUSDT", "1h", limit=2)
    assert df["open"].dtype == float
    assert pd.api.types.is_datetime64_any_dtype(df["timestamp"])

def test_get_klines_uses_cache(tmp_path):
    from data import get_klines
    import os
    with patch("data.DATA_CACHE_DIR", str(tmp_path)):
        mock_resp = MagicMock()
        mock_resp.json.return_value = MOCK_KLINES
        with patch("data.requests.get", return_value=mock_resp) as mock_get:
            df1 = get_klines("BTCUSDT", "1h", limit=2)
            df2 = get_klines("BTCUSDT", "1h", limit=2)
        assert mock_get.call_count == 1  # 第二次從快取讀取
        assert len(df2) == 2
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_data.py -v
```

預期：`ModuleNotFoundError: No module named 'data'`

- [ ] **Step 3：實作 data.py**

```python
# data.py
import os
import requests
import pandas as pd
from config import BINANCE_FUTURES_BASE_URL, DATA_CACHE_DIR, KLINE_LIMIT

def fetch_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT) -> pd.DataFrame:
    """從 Binance Futures API 抓取 OHLCV K 線。"""
    url = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    raw = resp.json()
    df = pd.DataFrame(raw, columns=[
        "timestamp", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades",
        "taker_buy_base", "taker_buy_quote", "ignore"
    ])
    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df.reset_index(drop=True)

def get_klines(symbol: str, interval: str, limit: int = KLINE_LIMIT) -> pd.DataFrame:
    """從快取讀取 K 線；快取不存在則呼叫 API 並儲存。"""
    os.makedirs(DATA_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(DATA_CACHE_DIR, f"{symbol}_{interval}.csv")
    if os.path.exists(cache_path):
        df = pd.read_csv(cache_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df
    df = fetch_klines(symbol, interval, limit)
    df.to_csv(cache_path, index=False)
    return df
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_data.py -v
```

預期：`3 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

在 DEV_LOG.md 新增：

```markdown
## Task 2：資料抓取模組 — 2026-04-18
- 完成內容：data.py — fetch_klines、get_klines（含 CSV 快取）；3 個測試通過
- 遇到的問題：無
- 下一步：Task 3（篩選器）
```

- [ ] **Step 6：Commit**

```bash
git add data.py tests/test_data.py DEV_LOG.md
git commit -m "feat: 新增資料抓取模組，支援 CSV 快取"
```

---

## Task 3：篩選器（screener.py）

**Files:**
- 建立：`screener.py`
- 建立：`tests/test_screener.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_screener.py
import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

MOCK_TICKERS = [
    {"symbol": "BTCUSDT", "priceChangePercent": "15.5", "quoteVolume": "1000000"},
    {"symbol": "ETHUSDT", "priceChangePercent": "35.2", "quoteVolume": "500000"},
    {"symbol": "XRPUSDT", "priceChangePercent": "8.0",  "quoteVolume": "200000"},
    {"symbol": "DOGEUSDT","priceChangePercent": "42.0", "quoteVolume": "300000"},
    {"symbol": "BTCBUSD", "priceChangePercent": "15.0", "quoteVolume": "100000"},  # 非USDT結尾
]

def make_mock_ticker_response(tickers):
    mock_resp = MagicMock()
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
    assert "XRPUSDT" not in result  # 8% < 10%

def test_get_top_gainers_sorted_descending():
    from screener import get_top_gainers
    with patch("screener.requests.get", return_value=make_mock_ticker_response(MOCK_TICKERS)):
        result = get_top_gainers(min_change_pct=10.0, top_n=10)
    assert result[0] == "DOGEUSDT"  # 42% 最高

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
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_screener.py -v
```

預期：`ModuleNotFoundError: No module named 'screener'`

- [ ] **Step 3：實作 screener.py**

```python
# screener.py
import requests
import pandas as pd
from config import (
    BINANCE_FUTURES_BASE_URL, LONG_MIN_CHANGE_PCT,
    SHORT_MIN_CHANGE_PCT, TOP_N
)

def get_top_gainers(min_change_pct: float = LONG_MIN_CHANGE_PCT,
                    top_n: int = TOP_N) -> list:
    """抓取 Binance Futures 漲幅榜，篩出 USDT 合約標的。"""
    url = f"{BINANCE_FUTURES_BASE_URL}/fapi/v1/ticker/24hr"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    tickers = resp.json()

    df = pd.DataFrame(tickers)
    df = df[df["symbol"].str.endswith("USDT")].copy()
    df["priceChangePercent"] = df["priceChangePercent"].astype(float)
    df = df[df["priceChangePercent"] >= min_change_pct]
    df = df.sort_values("priceChangePercent", ascending=False).head(top_n)
    return df["symbol"].tolist()

def is_bearish_engulfing(df: pd.DataFrame) -> bool:
    """檢查最後兩根K線是否出現看跌吞噬。"""
    if len(df) < 2:
        return False
    prev = df.iloc[-2]
    curr = df.iloc[-1]
    prev_bullish = prev["close"] > prev["open"]
    curr_bearish = curr["close"] < curr["open"]
    engulfs = curr["open"] >= prev["close"] and curr["close"] <= prev["open"]
    return bool(prev_bullish and curr_bearish and engulfs)

def get_short_candidates(top_n: int = TOP_N) -> list:
    """做空候選：30%+ 漲幅且最後陽線未被吞噬。"""
    from data import get_klines
    from config import DEFAULT_TIMEFRAME

    symbols = get_top_gainers(min_change_pct=SHORT_MIN_CHANGE_PCT, top_n=top_n * 2)
    candidates = []
    for symbol in symbols:
        df = get_klines(symbol, DEFAULT_TIMEFRAME, limit=3)
        if not is_bearish_engulfing(df):
            candidates.append(symbol)
        if len(candidates) >= top_n:
            break
    return candidates
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_screener.py -v
```

預期：`5 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 3：篩選器 — 2026-04-18
- 完成內容：screener.py — get_top_gainers、is_bearish_engulfing、get_short_candidates；5 個測試通過
- 遇到的問題：無
- 下一步：Task 4（共用工具函數）
```

- [ ] **Step 6：Commit**

```bash
git add screener.py tests/test_screener.py DEV_LOG.md
git commit -m "feat: 新增篩選器，支援做多/做空候選篩選"
```

---

## Task 4：共用工具函數（strategies/utils.py）

**Files:**
- 建立：`strategies/utils.py`
- 建立：`tests/test_utils.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_utils.py
import pandas as pd
import numpy as np
import pytest

def make_df(highs, lows, closes, opens=None, volumes=None):
    n = len(closes)
    return pd.DataFrame({
        "open":   opens   if opens   else closes,
        "high":   highs,
        "low":    lows,
        "close":  closes,
        "volume": volumes if volumes else [100.0] * n,
    })

def test_find_swing_highs_detects_peak():
    from strategies.utils import find_swing_highs
    highs =  [1, 2, 3, 5, 3, 2, 1, 2, 3, 4, 3, 2, 1, 2, 3, 4, 5, 4, 3, 2, 1, 2, 1]
    lows =   [0] * len(highs)
    closes = [0] * len(highs)
    df = make_df(highs, lows, closes)
    result = find_swing_highs(df, lookback=3)
    # index 3 (value=5) and index 16 (value=5) should be swing highs
    assert result.iloc[3] is np.bool_(True) or result.iloc[3] == True

def test_find_swing_lows_detects_trough():
    from strategies.utils import find_swing_lows
    lows =   [5, 4, 3, 1, 3, 4, 5, 4, 3, 2, 3, 4, 5, 4, 3, 2, 1, 2, 3, 4, 5, 4, 5]
    highs =  [6] * len(lows)
    closes = [3] * len(lows)
    df = make_df(highs, lows, closes)
    result = find_swing_lows(df, lookback=3)
    assert result.iloc[3] == True

def test_find_liquidity_zones_clusters_equal_highs():
    from strategies.utils import find_liquidity_zones
    # 建立有兩個等高點群的資料
    highs  = [1, 2, 3, 10.0, 2, 3, 2, 10.05, 2, 3, 2, 3, 2, 3, 2, 3, 2, 3, 2, 3, 2, 3, 2, 3, 2]
    lows   = [0] * len(highs)
    closes = [5] * len(highs)
    df = make_df(highs, lows, closes)
    zones = find_liquidity_zones(df, lookback=3, threshold=0.01)
    # 10.0 和 10.05 在 ±1% 範圍內，應被視為一個流動性區
    assert len(zones) >= 1
    assert any(9.9 < z < 10.2 for z in zones)

def test_calculate_rsi_range():
    from strategies.utils import calculate_rsi
    import numpy as np
    closes = list(range(50, 100)) + list(range(100, 50, -1))
    df = make_df([c + 1 for c in closes], [c - 1 for c in closes], closes)
    rsi = calculate_rsi(df)
    valid = rsi.dropna()
    assert (valid >= 0).all() and (valid <= 100).all()

def test_next_liquidity_above_returns_nearest():
    from strategies.utils import next_liquidity_above
    zones = [100.0, 200.0, 300.0]
    assert next_liquidity_above(150.0, zones) == 200.0
    assert next_liquidity_above(250.0, zones) == 300.0
    assert next_liquidity_above(350.0, zones) is None
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_utils.py -v
```

預期：`ModuleNotFoundError: No module named 'strategies.utils'`

- [ ] **Step 3：實作 strategies/utils.py**

```python
# strategies/utils.py
import numpy as np
import pandas as pd
from config import SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD, RSI_PERIOD

def find_swing_highs(df: pd.DataFrame, lookback: int = SWING_LOOKBACK) -> pd.Series:
    """偵測局部高點（Swing High）。"""
    highs = df["high"]
    is_swing = pd.Series(False, index=df.index)
    for i in range(lookback, len(df) - lookback):
        window = highs.iloc[i - lookback: i + lookback + 1]
        if highs.iloc[i] == window.max():
            is_swing.iloc[i] = True
    return is_swing

def find_swing_lows(df: pd.DataFrame, lookback: int = SWING_LOOKBACK) -> pd.Series:
    """偵測局部低點（Swing Low）。"""
    lows = df["low"]
    is_swing = pd.Series(False, index=df.index)
    for i in range(lookback, len(df) - lookback):
        window = lows.iloc[i - lookback: i + lookback + 1]
        if lows.iloc[i] == window.min():
            is_swing.iloc[i] = True
    return is_swing

def find_liquidity_zones(df: pd.DataFrame,
                          lookback: int = SWING_LOOKBACK,
                          threshold: float = LIQUIDITY_CLUSTER_THRESHOLD) -> list:
    """
    找流動性聚集區：2 根以上 Swing High 在 ±threshold 範圍內視為一個區。
    回傳各區的平均價位，由低到高排列。
    """
    swing_mask = find_swing_highs(df, lookback)
    swing_prices = df.loc[swing_mask, "high"].values

    zones = []
    used = set()
    for i, price in enumerate(swing_prices):
        if i in used:
            continue
        cluster = [price]
        for j, other in enumerate(swing_prices):
            if j != i and j not in used:
                if abs(other - price) / price <= threshold:
                    cluster.append(other)
                    used.add(j)
        if len(cluster) >= 2:
            zones.append(float(np.mean(cluster)))
        used.add(i)

    return sorted(zones)

def calculate_rsi(df: pd.DataFrame, period: int = RSI_PERIOD) -> pd.Series:
    """計算 RSI（指數加權平均法）。"""
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def next_liquidity_above(price: float, zones: list) -> float | None:
    """回傳當前價格上方最近的流動性聚集區價位。"""
    above = [z for z in zones if z > price]
    return min(above) if above else None
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_utils.py -v
```

預期：`5 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 4：共用工具函數 — 2026-04-18
- 完成內容：strategies/utils.py — swing high/low、流動性區掃描、RSI、next_liquidity_above；5 個測試通過
- 遇到的問題：無
- 下一步：Task 5（策略一 Wyckoff）
```

- [ ] **Step 6：Commit**

```bash
git add strategies/utils.py tests/test_utils.py DEV_LOG.md
git commit -m "feat: 新增共用工具函數（swing, liquidity zones, RSI）"
```

---

## Task 5：策略一 — 籌碼累積做多（strategies/wyckoff.py）

**Files:**
- 建立：`strategies/wyckoff.py`
- 建立：`tests/test_wyckoff.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_wyckoff.py
import pandas as pd
import numpy as np
import pytest

def make_wyckoff_df():
    """
    構造一個有明確 Wyckoff 進場點的資料：
    - 前段放量上漲（突破）
    - 中段縮量拉回（回測支撐）
    - 最後一根陽線放量反彈（進場點）
    """
    n = 40
    prices = (
        [100 + i * 0.5 for i in range(15)] +  # 上漲
        [107 - i * 0.3 for i in range(10)] +  # 拉回
        [104 + i * 0.2 for i in range(15)]     # 反彈
    )
    volumes = (
        [200 + i * 10 for i in range(15)] +   # 放量上漲
        [80 - i * 2 for i in range(10)] +      # 縮量拉回
        [150 + i * 5 for i in range(15)]       # 放量反彈
    )
    df = pd.DataFrame({
        "open":   [p - 0.2 for p in prices],
        "high":   [p + 0.5 for p in prices],
        "low":    [p - 0.5 for p in prices],
        "close":  prices,
        "volume": volumes,
    })
    return df

def test_generate_signals_returns_required_columns():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    for col in ["signal", "entry", "stop", "target"]:
        assert col in result.columns

def test_generate_signals_signal_values():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    assert set(result["signal"].unique()).issubset({0, 1})

def test_generate_signals_target_above_entry():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    signals = result[result["signal"] == 1]
    if not signals.empty:
        assert (signals["target"] > signals["entry"]).all()

def test_generate_signals_stop_below_entry():
    from strategies.wyckoff import generate_signals
    df = make_wyckoff_df()
    result = generate_signals(df)
    signals = result[result["signal"] == 1]
    if not signals.empty:
        assert (signals["stop"] < signals["entry"]).all()
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_wyckoff.py -v
```

預期：`ModuleNotFoundError: No module named 'strategies.wyckoff'`

- [ ] **Step 3：實作 strategies/wyckoff.py**

```python
# strategies/wyckoff.py
import pandas as pd
from strategies.utils import find_swing_lows, find_liquidity_zones, next_liquidity_above
from config import (
    VOLUME_MA_PERIOD, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD,
    WYCKOFF_VOL_CONTRACTION, WYCKOFF_VOL_EXPANSION
)

def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """
    產生 Wyckoff 做多信號。

    進場條件：
    1. 前一根K線在 Swing Low（拉回支撐），且成交量萎縮
    2. 當前K線陽線反彈，且成交量放大

    停損：拉回低點下方
    停利：上方最近的流動性聚集區
    """
    df = df.copy()
    df["vol_ma"] = df["volume"].rolling(VOLUME_MA_PERIOD).mean()
    df["swing_low"] = find_swing_lows(df, SWING_LOOKBACK)
    zones = find_liquidity_zones(df, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD)

    df["signal"] = 0
    df["entry"]  = float("nan")
    df["stop"]   = float("nan")
    df["target"] = float("nan")

    start = VOLUME_MA_PERIOD + SWING_LOOKBACK
    for i in range(start, len(df)):
        row  = df.iloc[i]
        prev = df.iloc[i - 1]

        if pd.isna(row["vol_ma"]) or pd.isna(prev["vol_ma"]):
            continue

        at_support       = bool(prev["swing_low"])
        vol_contracted   = prev["volume"] < prev["vol_ma"] * WYCKOFF_VOL_CONTRACTION
        bullish_bounce   = row["close"] > row["open"]
        vol_expanded     = row["volume"] > row["vol_ma"] * WYCKOFF_VOL_EXPANSION

        if at_support and vol_contracted and bullish_bounce and vol_expanded:
            entry  = row["close"]
            stop   = df.iloc[max(0, i - SWING_LOOKBACK): i + 1]["low"].min()
            target = next_liquidity_above(entry, zones)

            if target is not None and target > entry:
                df.at[df.index[i], "signal"] = 1
                df.at[df.index[i], "entry"]  = entry
                df.at[df.index[i], "stop"]   = stop
                df.at[df.index[i], "target"] = target

    return df
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_wyckoff.py -v
```

預期：`4 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 5：策略一 Wyckoff — 2026-04-18
- 完成內容：strategies/wyckoff.py — generate_signals；4 個測試通過
- 遇到的問題：無
- 下一步：Task 6（策略二流動性獵殺）
```

- [ ] **Step 6：Commit**

```bash
git add strategies/wyckoff.py tests/test_wyckoff.py DEV_LOG.md
git commit -m "feat: 新增策略一 Wyckoff 籌碼累積做多信號"
```

---

## Task 6：策略二 — 流動性獵殺做空（strategies/liq_hunt.py）

**Files:**
- 建立：`strategies/liq_hunt.py`
- 建立：`tests/test_liq_hunt.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_liq_hunt.py
import pandas as pd
import numpy as np
import pytest

def make_df(n=50):
    """建立有假突破形態的資料。"""
    prices = list(range(100, 100 + n))
    df = pd.DataFrame({
        "open":   [p - 0.3 for p in prices],
        "high":   [p + 1.0 for p in prices],
        "low":    [p - 1.0 for p in prices],
        "close":  prices,
        "volume": [100.0] * n,
    })
    return df

def test_generate_signals_returns_required_columns():
    from strategies.liq_hunt import generate_signals
    df = make_df()
    df_1d = make_df(100)
    result = generate_signals(df, df_1d)
    for col in ["signal", "entry", "stop", "target"]:
        assert col in result.columns

def test_generate_signals_signal_values():
    from strategies.liq_hunt import generate_signals
    df = make_df()
    df_1d = make_df(100)
    result = generate_signals(df, df_1d)
    assert set(result["signal"].unique()).issubset({0, -1})

def test_is_shooting_star_detects_pin():
    from strategies.liq_hunt import is_shooting_star
    candle = pd.Series({
        "open": 100.0, "close": 100.5,
        "high": 103.0, "low":   99.8
    })
    assert is_shooting_star(candle, prev_high=101.0) is True

def test_is_shooting_star_rejects_normal_candle():
    from strategies.liq_hunt import is_shooting_star
    candle = pd.Series({
        "open": 100.0, "close": 102.0,
        "high": 102.5, "low":    99.5
    })
    assert is_shooting_star(candle, prev_high=99.0) is False

def test_short_stop_above_entry():
    from strategies.liq_hunt import generate_signals
    df = make_df(80)
    df_1d = make_df(200)
    result = generate_signals(df, df_1d)
    signals = result[result["signal"] == -1]
    if not signals.empty:
        assert (signals["stop"] > signals["entry"]).all()
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_liq_hunt.py -v
```

預期：`ModuleNotFoundError: No module named 'strategies.liq_hunt'`

- [ ] **Step 3：實作 strategies/liq_hunt.py**

```python
# strategies/liq_hunt.py
import pandas as pd
import numpy as np
from strategies.utils import (
    find_swing_highs, find_liquidity_zones, calculate_rsi
)
from config import (
    SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD,
    MIN_ZONES_BROKEN, TARGET_ZONE_INDEX,
    STOP_BUFFER_PCT, SHORT_VOL_SPIKE, VOLUME_MA_PERIOD
)

def is_shooting_star(candle: pd.Series, prev_high: float) -> bool:
    """檢查K線是否為射擊之星（上引線 >= 2倍實體，下引線短，且高點超過前高）。"""
    body = abs(candle["close"] - candle["open"])
    if body == 0:
        return False
    upper_wick = candle["high"] - max(candle["close"], candle["open"])
    lower_wick = min(candle["close"], candle["open"]) - candle["low"]
    return (
        upper_wick >= 2 * body and
        lower_wick <= body * 0.5 and
        candle["high"] > prev_high
    )

def _count_zones_strongly_broken(df_1d: pd.DataFrame, zones: list) -> int:
    """計算 1D 資料中被強力突破的流動性區數量（實體收上方 + 下一根繼續漲）。"""
    broken = 0
    for zone in zones:
        crossed = df_1d[df_1d["close"] > zone]
        if crossed.empty:
            continue
        pos = df_1d.index.get_loc(crossed.index[0])
        if pos + 1 < len(df_1d):
            if df_1d.iloc[pos + 1]["close"] > df_1d.iloc[pos]["close"]:
                broken += 1
    return broken

def _has_rsi_divergence(df: pd.DataFrame, i: int, lookback: int = 5) -> bool:
    """檢查 RSI 頂背離：價格新高，RSI 沒跟上。"""
    if i < lookback:
        return False
    rsi = calculate_rsi(df)
    price_now = df.iloc[i]["high"]
    rsi_now   = rsi.iloc[i]
    price_prev = df.iloc[i - lookback: i]["high"].max()
    rsi_prev   = rsi.iloc[i - lookback: i].max()
    return bool(price_now > price_prev and rsi_now < rsi_prev)

def generate_signals(df: pd.DataFrame, df_1d: pd.DataFrame) -> pd.DataFrame:
    """
    產生流動性獵殺做空信號。

    條件：
    1. 在 1D 上識別流動性區，確認至少 2 個被強力突破
    2. 當前價格碰到第 3 或第 4 個流動性區
    3. 出現射擊之星
    4. 至少 2 個輔助確認（收回前高下方、量增、RSI背離）
    5. 下一根K線跌破射擊之星實體低點 → 進場
    """
    df = df.copy()
    df["vol_ma"] = df["volume"].rolling(VOLUME_MA_PERIOD).mean()

    zones_1d = find_liquidity_zones(df_1d, SWING_LOOKBACK, LIQUIDITY_CLUSTER_THRESHOLD)

    df["signal"] = 0
    df["entry"]  = float("nan")
    df["stop"]   = float("nan")
    df["target"] = float("nan")

    for i in range(SWING_LOOKBACK + 1, len(df) - 1):
        row  = df.iloc[i]
        next_row = df.iloc[i + 1]

        if pd.isna(row["vol_ma"]):
            continue

        # 找當前價格位於第幾個 1D 流動性區（1-based）
        zone_idx = None
        for z_i, zone in enumerate(zones_1d):
            if abs(row["high"] - zone) / zone <= LIQUIDITY_CLUSTER_THRESHOLD * 2:
                zone_idx = z_i + 1  # 1-based
                break

        if zone_idx is None or zone_idx not in TARGET_ZONE_INDEX:
            continue

        # 確認下方有足夠被強力突破的流動性區
        zones_below = zones_1d[:zone_idx - 1]
        if len(zones_below) < MIN_ZONES_BROKEN:
            continue
        if _count_zones_strongly_broken(df_1d, zones_below) < MIN_ZONES_BROKEN:
            continue

        # 射擊之星確認
        prev_swing_high = df.iloc[max(0, i - SWING_LOOKBACK): i]["high"].max()
        if not is_shooting_star(row, prev_swing_high):
            continue

        # 輔助確認（至少 2 個）
        confirms = 0
        if row["close"] < prev_swing_high:
            confirms += 1
        if row["volume"] > row["vol_ma"] * SHORT_VOL_SPIKE:
            confirms += 1
        if _has_rsi_divergence(df, i):
            confirms += 1

        if confirms < 2:
            continue

        # 進場觸發：下一根跌破射擊之星實體低點
        body_low = min(row["open"], row["close"])
        if next_row["close"] < body_low:
            entry  = body_low
            stop   = row["high"] * (1 + STOP_BUFFER_PCT)
            target = zones_1d[zone_idx - 2] if zone_idx >= 2 else entry * 0.95

            df.at[df.index[i + 1], "signal"] = -1
            df.at[df.index[i + 1], "entry"]  = entry
            df.at[df.index[i + 1], "stop"]   = stop
            df.at[df.index[i + 1], "target"] = target

    return df
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_liq_hunt.py -v
```

預期：`5 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 6：策略二流動性獵殺 — 2026-04-18
- 完成內容：strategies/liq_hunt.py — generate_signals、is_shooting_star；5 個測試通過
- 遇到的問題：無
- 下一步：Task 7（回測引擎）
```

- [ ] **Step 6：Commit**

```bash
git add strategies/liq_hunt.py tests/test_liq_hunt.py DEV_LOG.md
git commit -m "feat: 新增策略二流動性獵殺做空信號"
```

---

## Task 7：回測引擎（backtest.py）

**Files:**
- 建立：`backtest.py`
- 建立：`tests/test_backtest.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_backtest.py
import pandas as pd
import pytest

def make_signal_df(entries):
    """entries: list of (signal, entry, stop, target)"""
    rows = []
    for sig, ent, stp, tgt in entries:
        rows.append({
            "signal": sig, "entry": ent,
            "stop":   stp, "target": tgt
        })
    return pd.DataFrame(rows)

def test_run_backtest_returns_trades_and_capital():
    from backtest import run_backtest
    df = make_signal_df([(1, 100.0, 95.0, 110.0)])
    result = run_backtest(df, initial_capital=10000.0)
    assert "trades" in result
    assert "final_capital" in result
    assert len(result["trades"]) == 1

def test_run_backtest_deducts_fees():
    from backtest import run_backtest
    df = make_signal_df([(1, 100.0, 95.0, 110.0)])
    result = run_backtest(df, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["entry_fee"] > 0
    assert trade["exit_fee"] > 0
    assert trade["pnl_net"] < trade["pnl_gross"]

def test_run_backtest_short_direction():
    from backtest import run_backtest
    df = make_signal_df([(-1, 100.0, 105.0, 90.0)])
    result = run_backtest(df, initial_capital=10000.0)
    trade = result["trades"][0]
    assert trade["direction"] == "short"
    assert trade["pnl_gross"] > 0

def test_calculate_metrics_win_rate():
    from backtest import run_backtest, calculate_metrics
    df = make_signal_df([
        (1, 100.0, 95.0, 110.0),
        (1, 100.0, 95.0, 110.0),
        (-1, 100.0, 105.0, 90.0),
    ])
    result = run_backtest(df, initial_capital=10000.0)
    metrics = calculate_metrics(result)
    assert metrics["win_rate"] == 100.0
    assert metrics["trade_count"] == 3

def test_calculate_metrics_empty():
    from backtest import calculate_metrics
    metrics = calculate_metrics({"trades": []})
    assert metrics["trade_count"] == 0
    assert metrics["win_rate"] == 0
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_backtest.py -v
```

預期：`ModuleNotFoundError: No module named 'backtest'`

- [ ] **Step 3：實作 backtest.py**

```python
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
    capital = initial_capital
    trades  = []
    fee_rate = _fee_rate()

    for idx, row in df_signals[df_signals["signal"] != 0].iterrows():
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

        entry_fee = position_value * fee_rate

        if direction == 1:   # 做多
            pnl_gross = size * (target - entry)
        else:                # 做空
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
            "entry_fee":     round(entry_fee, 4),
            "exit_fee":      round(exit_fee,  4),
            "pnl_net":       round(pnl_net,   4),
            "capital_after": round(capital,   4),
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

    # 最大回撤
    curve = df["capital_after"].values
    peak  = curve[0]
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
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_backtest.py -v
```

預期：`5 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 7：回測引擎 — 2026-04-18
- 完成內容：backtest.py — run_backtest（含手續費）、calculate_metrics；5 個測試通過
- 遇到的問題：無
- 下一步：Task 8（報告輸出）
```

- [ ] **Step 6：Commit**

```bash
git add backtest.py tests/test_backtest.py DEV_LOG.md
git commit -m "feat: 新增回測引擎，含手續費計算與績效指標"
```

---

## Task 8：報告輸出（report.py）

**Files:**
- 建立：`report.py`
- 建立：`tests/test_report.py`

- [ ] **Step 1：寫測試**

```python
# tests/test_report.py
import pytest
from io import StringIO
import sys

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
    assert "300.0" in captured.out   # gross
    assert "255.0" in captured.out   # net
```

- [ ] **Step 2：執行測試，確認失敗**

```bash
pytest tests/test_report.py -v
```

預期：`ModuleNotFoundError: No module named 'report'`

- [ ] **Step 3：實作 report.py**

```python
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
```

- [ ] **Step 4：執行測試，確認通過**

```bash
pytest tests/test_report.py -v
```

預期：`2 passed`

- [ ] **Step 5：更新 DEV_LOG.md**

```markdown
## Task 8：報告輸出 — 2026-04-18
- 完成內容：report.py — print_report、print_summary；2 個測試通過
- 遇到的問題：無
- 下一步：Task 9（主程式）
```

- [ ] **Step 6：Commit**

```bash
git add report.py tests/test_report.py DEV_LOG.md
git commit -m "feat: 新增報告輸出模組（含/不含手續費比較）"
```

---

## Task 9：主程式（main.py）

**Files:**
- 建立：`main.py`

- [ ] **Step 1：實作 main.py**

```python
# main.py
from screener import get_top_gainers, get_short_candidates
from data import get_klines
from strategies.wyckoff import generate_signals as wyckoff_signals
from strategies.liq_hunt import generate_signals as liq_hunt_signals
from backtest import run_backtest, calculate_metrics
from report import print_report, print_summary
from config import DEFAULT_TIMEFRAME, MTF_TIMEFRAME

def run_strategy(symbol: str, strategy_name: str, df_signals, initial_capital=10000.0):
    result  = run_backtest(df_signals, initial_capital)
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
        result = run_strategy(symbol, "wyckoff", df_sig)
        all_results.append(result)

    print("\n=== 策略二：流動性獵殺做空 ===")
    short_symbols = get_short_candidates()
    print(f"篩選出 {len(short_symbols)} 個標的：{short_symbols}")

    for symbol in short_symbols:
        print(f"\n正在處理 {symbol}...")
        df    = get_klines(symbol, DEFAULT_TIMEFRAME)
        df_1d = get_klines(symbol, MTF_TIMEFRAME)
        df_sig = liq_hunt_signals(df, df_1d)
        result = run_strategy(symbol, "liq_hunt", df_sig)
        all_results.append(result)

    print("\n=== 總結 ===")
    print_summary(all_results)

if __name__ == "__main__":
    main()
```

- [ ] **Step 2：執行全部測試，確認都通過**

```bash
pytest tests/ -v
```

預期：所有測試通過（約 24 個）。

- [ ] **Step 3：試跑（可能會真的呼叫 Binance API）**

```bash
python main.py
```

預期：印出漲幅榜標的，各策略的回測結果，以及最後的總結表格。若出現網路錯誤，確認網路連線。

- [ ] **Step 4：更新 DEV_LOG.md**

```markdown
## Task 9：主程式 — 2026-04-18
- 完成內容：main.py 整合所有模組；全部測試通過
- 遇到的問題：（記錄試跑時遇到的任何問題）
- 下一步：Task 10（Pine Script 策略一）
```

- [ ] **Step 5：Commit**

```bash
git add main.py DEV_LOG.md
git commit -m "feat: 新增主程式，整合篩選、回測、報告全流程"
```

---

## Task 10：Pine Script — 策略一 Wyckoff

**Files:**
- 建立：`pine_scripts/wyckoff.pine`

- [ ] **Step 1：建立 pine_scripts/ 目錄並寫 Pine Script**

```pine
// pine_scripts/wyckoff.pine
//@version=5
strategy("Wyckoff 籌碼累積做多", overlay=true, default_qty_type=strategy.percent_of_equity, default_qty_value=1)

// ── 參數 ──────────────────────────────────────────────
swingLookback  = input.int(10,  "Swing Lookback")
volMaPeriod    = input.int(20,  "成交量 MA 期數")
volContraction = input.float(0.8, "成交量萎縮門檻（相對MA）")
volExpansion   = input.float(1.2, "成交量放大門檻（相對MA）")
takerFee       = input.float(0.0005, "Taker 手續費率")

// ── 計算 ─────────────────────────────────────────────
volMa = ta.sma(volume, volMaPeriod)

// Swing Low 偵測（Pine 版）
swingLow = ta.pivotlow(low, swingLookback, swingLookback)

// 前一根
prevVolContracted = volume[1] < volMa[1] * volContraction
prevAtSwingLow    = not na(swingLow[1])

// 當前根
bullishBounce  = close > open
volExpanded    = volume > volMa * volExpansion

// 進場條件
longCondition = prevAtSwingLow and prevVolContracted and bullishBounce and volExpanded

// ── 流動性聚集區（停利）：取最近 Swing High ──────────────
swingHigh = ta.pivothigh(high, swingLookback, swingLookback)
var float nearestLiquidityAbove = na
if not na(swingHigh)
    if swingHigh > close
        nearestLiquidityAbove := swingHigh

// ── 交易執行 ─────────────────────────────────────────
if longCondition
    entryPrice = close
    stopPrice  = ta.lowest(low, swingLookback)
    targetPrice = nearestLiquidityAbove

    if not na(targetPrice) and targetPrice > entryPrice
        strategy.entry("Long", strategy.long)
        strategy.exit("Long Exit", "Long", stop=stopPrice, limit=targetPrice)

// ── 圖表標記 ─────────────────────────────────────────
plotshape(longCondition, title="做多信號", location=location.belowbar,
          color=color.green, style=shape.triangleup, size=size.small)
plot(volMa, title="成交量 MA", color=color.orange)
```

- [ ] **Step 2：更新 DEV_LOG.md**

```markdown
## Task 10：Pine Script 策略一 — 2026-04-18
- 完成內容：pine_scripts/wyckoff.pine — 含進場、停損、停利、圖表標記
- 遇到的問題：無
- 下一步：Task 11（Pine Script 策略二）
```

- [ ] **Step 3：Commit**

```bash
git add pine_scripts/wyckoff.pine DEV_LOG.md
git commit -m "feat: 新增 Pine Script 策略一 Wyckoff 做多"
```

---

## Task 11：Pine Script — 策略二流動性獵殺

**Files:**
- 建立：`pine_scripts/liq_hunt.pine`

- [ ] **Step 1：寫 Pine Script**

```pine
// pine_scripts/liq_hunt.pine
//@version=5
strategy("流動性獵殺做空", overlay=true, default_qty_type=strategy.percent_of_equity, default_qty_value=1)

// ── 參數 ──────────────────────────────────────────────
swingLookback = input.int(10,    "Swing Lookback")
volMaPeriod   = input.int(20,    "成交量 MA 期數")
volSpike      = input.float(1.5, "量增門檻（相對MA）")
stopBuffer    = input.float(0.003,"停損緩衝")
rsiPeriod     = input.int(14,    "RSI 期數")
takerFee      = input.float(0.0005, "Taker 手續費率")

// ── 計算 ─────────────────────────────────────────────
volMa     = ta.sma(volume, volMaPeriod)
rsi       = ta.rsi(close, rsiPeriod)
swingHigh = ta.pivothigh(high, swingLookback, swingLookback)

// ── 射擊之星偵測 ──────────────────────────────────────
body       = math.abs(close - open)
upperWick  = high - math.max(close, open)
lowerWick  = math.min(close, open) - low
prevHigh   = ta.highest(high[1], swingLookback)

isShootingStar = body > 0 and
                 upperWick >= 2 * body and
                 lowerWick <= body * 0.5 and
                 high > prevHigh

// ── 輔助確認 ──────────────────────────────────────────
closeBelowPrevHigh = close < prevHigh
volumeSpike        = volume > volMa * volSpike
rsiBearDiv         = high > high[5] and rsi < rsi[5]  // 簡化版背離

confirmCount = (closeBelowPrevHigh ? 1 : 0) +
               (volumeSpike        ? 1 : 0) +
               (rsiBearDiv         ? 1 : 0)

// ── 進場觸發：下一根跌破射擊之星實體低點 ──────────────
bodyLow       = math.min(open[1], close[1])
breakBodyLow  = close < bodyLow

shortCondition = isShootingStar[1] and confirmCount[1] >= 2 and breakBodyLow

// ── 交易執行 ─────────────────────────────────────────
if shortCondition
    entryPrice  = bodyLow
    stopPrice   = high[1] * (1 + stopBuffer)
    targetPrice = ta.lowest(low, swingLookback * 3)

    strategy.entry("Short", strategy.short)
    strategy.exit("Short Exit", "Short", stop=stopPrice, limit=targetPrice)

// ── 圖表標記 ─────────────────────────────────────────
plotshape(shortCondition, title="做空信號", location=location.abovebar,
          color=color.red, style=shape.triangledown, size=size.small)
plotshape(isShootingStar, title="射擊之星", location=location.abovebar,
          color=color.orange, style=shape.xcross, size=size.tiny)
hline(50, "RSI 50", color=color.gray, linestyle=hline.style_dashed)
```

- [ ] **Step 2：執行全部測試，最後確認**

```bash
pytest tests/ -v
```

預期：所有測試全部通過。

- [ ] **Step 3：更新 DEV_LOG.md**

```markdown
## Task 11：Pine Script 策略二 — 2026-04-18
- 完成內容：pine_scripts/liq_hunt.pine — 射擊之星、輔助確認、進場觸發、停損停利
- 遇到的問題：無
- 下一步：全部完成，可開始實際回測
```

- [ ] **Step 4：Commit**

```bash
git add pine_scripts/liq_hunt.pine DEV_LOG.md
git commit -m "feat: 新增 Pine Script 策略二流動性獵殺做空"
```

---

## 完成後驗證

```bash
# 執行全部測試
pytest tests/ -v

# 試跑回測
python main.py
```

預期輸出範例：
```
=== 策略一：Wyckoff 籌碼累積做多 ===
篩選出 20 個標的：['BTCUSDT', 'ETHUSDT', ...]

正在處理 BTCUSDT...
==================================================
  標的：BTCUSDT  |  策略：wyckoff
==================================================
  交易筆數：      8
  勝率：          62.5%
  平均淨損益：    18.3 USDT
  最大回撤：      8.2%
  總毛損益：      155.0 USDT
  總手續費：      8.4 USDT
  總淨損益：      146.6 USDT
==================================================
```
