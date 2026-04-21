# config.py
BINANCE_FUTURES_BASE_URL = "https://fapi.binance.com"

# 篩選器
LONG_MIN_CHANGE_PCT = 10.0
SHORT_MIN_CHANGE_PCT = 30.0
TOP_N = 20
MIN_QUOTE_VOLUME = 5_000_000  # 24h 最低成交額（USDT），過濾垃圾幣

# 資料
DEFAULT_TIMEFRAME = "1h"
MTF_TIMEFRAME = "1d"
KLINE_LIMIT = 1500
MTF_KLINE_LIMIT = 200        # 1D 流動性區只取最近 200 根（約 6-7 個月），避免舊歷史區間干擾
DATA_CACHE_DIR = "data/cache"

# 共用工具
SWING_LOOKBACK = 10
LIQUIDITY_CLUSTER_THRESHOLD = 0.005  # ±0.5%
RSI_PERIOD = 14
VOLUME_MA_PERIOD = 20

# 策略一：Wyckoff
WYCKOFF_VOL_CONTRACTION = 0.8   # 成交量 < MA × 0.8 視為萎縮
WYCKOFF_VOL_EXPANSION = 1.2     # 成交量 > MA × 1.2 視為放大

# 策略二：流動性獵殺
ZONE_TOUCH_THRESHOLD = 0.03  # 觸碰流動性區的判定範圍 ±3%
STOP_BUFFER_PCT = 0.003          # 停損緩衝 0.3%
MIN_ZONES_BROKEN = 1             # 至少強力穿破幾個流動性區
TARGET_ZONE_INDICES = [2, 3, 4]  # 在第幾個流動性區找進場（1-based）
SHORT_VOL_MULTIPLIER = 1.5       # 成交量 > MA × 1.5 視為量增

# 回測
MAKER_FEE = 0.0002               # Binance 永續合約 Maker 費率 (VIP0)
TAKER_FEE = 0.0005               # Binance 永續合約 Taker 費率 (VIP0)
USE_TAKER_FEE = True             # True = 用 Taker，False = 用 Maker
INITIAL_CAPITAL = 700.0          # 初始資金（USDT）
RISK_PER_TRADE_PCT = 0.01        # 每筆交易風險 1%（乘以資金）
MAX_LEVERAGE = 10                # 最大槓桿倍數上限
TRADES_HISTORY_PATH = "data/trades_history.csv"  # 持久化交易紀錄
RECENT_SIGNAL_HOURS = 48   # 只把「N 小時內」的訊號寫入歷史；避免新標的的舊歷史回測被誤判為今天的新單
