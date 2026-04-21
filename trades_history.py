# trades_history.py
"""
持久化交易紀錄。

CSV 欄位（原始信號資料，不含資金/槓桿計算結果）：
  timestamp, symbol, strategy, direction, entry, stop, target, exit_price, hit_target

PnL 與資金曲線由 dashboard 依指定槓桿動態重算，確保切換槓桿時數據正確。
"""
import os
import pandas as pd
from config import TRADES_HISTORY_PATH

_COLUMNS = [
    "timestamp", "exit_timestamp", "symbol", "strategy", "direction",
    "entry", "stop", "target", "exit_price", "hit_target",
]


def load() -> pd.DataFrame:
    """載入歷史交易紀錄；檔案不存在時回傳空 DataFrame。"""
    if not os.path.exists(TRADES_HISTORY_PATH):
        return pd.DataFrame(columns=_COLUMNS)
    df = pd.read_csv(TRADES_HISTORY_PATH)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    return df


def save(df: pd.DataFrame) -> None:
    """將 DataFrame 存回 CSV。"""
    os.makedirs(os.path.dirname(TRADES_HISTORY_PATH), exist_ok=True)
    df.to_csv(TRADES_HISTORY_PATH, index=False)


def append_new(existing: pd.DataFrame, new_trades: list) -> tuple[pd.DataFrame, int]:
    """
    把 new_trades（list of dict）去重後追加到 existing。
    去重依據：(symbol, strategy, timestamp)。
    回傳 (更新後的 DataFrame, 新增筆數)。
    """
    if not new_trades:
        return existing, 0

    seen = set(
        zip(existing["symbol"], existing["strategy"],
            existing["timestamp"].astype(str))
    )

    rows = []
    for t in new_trades:
        key = (t.get("symbol"), t.get("strategy"), str(t.get("timestamp")))
        if key not in seen:
            seen.add(key)
            rows.append({
                "timestamp":       t.get("timestamp"),
                "exit_timestamp":  t.get("exit_timestamp"),
                "symbol":          t.get("symbol"),
                "strategy":        t.get("strategy"),
                "direction":       t.get("direction"),
                "entry":           t.get("entry"),
                "stop":            t.get("stop"),
                "target":          t.get("target"),
                "exit_price":      t.get("exit_price"),
                "hit_target":      t.get("hit_target"),
            })

    if not rows:
        return existing, 0

    added = pd.DataFrame(rows, columns=_COLUMNS)
    if existing.empty:
        updated = added
    else:
        updated = pd.concat([existing, added], ignore_index=True)

    # 依時間戳排序，確保「最新交易」永遠在最後
    if "timestamp" in updated.columns:
        updated = updated.sort_values("timestamp", ignore_index=True)

    return updated, len(rows)
