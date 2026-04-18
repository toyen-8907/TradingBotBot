# 開發日誌

## Task 1：專案初始化 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 requirements.txt、config.py、strategies/__init__.py

### ✅ 完成
- 完成內容：requirements.txt、config.py、strategies/__init__.py 全部建立，pip install 成功
- 遇到的問題：無
- 下一步：Task 2（資料抓取模組）

---

## Task 2：資料抓取模組 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 data.py（fetch_klines、get_klines）與 tests/test_data.py

### ✅ 完成
- 完成內容：data.py（fetch_klines、get_klines）與 tests/test_data.py 建立完成，3 個測試全部通過
- 遇到的問題：無
- 下一步：Task 3（篩選器）

---

## Task 3：篩選器 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 screener.py（get_top_gainers、is_bearish_engulfing、get_short_candidates）與 tests/test_screener.py

### ✅ 完成
- 完成內容：screener.py（get_top_gainers、is_bearish_engulfing、get_short_candidates）與 tests/test_screener.py 建立完成，5 個測試全部通過
- 遇到的問題：無
- 下一步：Task 4（共用工具函數）

---

## Task 4：共用工具函數 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 strategies/utils.py（find_swing_highs、find_swing_lows、find_liquidity_zones、calculate_rsi、next_liquidity_above）與 tests/test_utils.py

### ✅ 完成
- 完成內容：strategies/utils.py（find_swing_highs、find_swing_lows、find_liquidity_zones、calculate_rsi、next_liquidity_above）與 tests/test_utils.py 建立完成，5 個測試全部通過
- 遇到的問題：無
- 下一步：Task 5（策略一 Wyckoff）

---

## Task 5：策略一 Wyckoff — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 strategies/wyckoff.py（generate_signals）與 tests/test_wyckoff.py

### ✅ 完成
- 完成內容：strategies/wyckoff.py（generate_signals）與 tests/test_wyckoff.py 建立完成，4 個測試全部通過
- 遇到的問題：無
- 下一步：Task 6（策略二流動性獵殺）

---

## Task 6：策略二流動性獵殺 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 strategies/liq_hunt.py（generate_signals、is_shooting_star）與 tests/test_liq_hunt.py

### ✅ 完成
- 完成內容：strategies/liq_hunt.py（is_shooting_star、_count_zones_strongly_broken、_has_rsi_divergence、generate_signals）與 tests/test_liq_hunt.py 建立完成，5 個測試全部通過
- 遇到的問題：is_shooting_star 回傳 numpy bool_ 導致 `assert result is True/False` 失敗，改以 `bool(...)` 包裝後解決
- 下一步：Task 7（回測引擎）

---

## Task 7：回測引擎 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 backtest.py（run_backtest、calculate_metrics，含手續費計算）與 tests/test_backtest.py

### ✅ 完成
- 完成內容：backtest.py（run_backtest、calculate_metrics）與 tests/test_backtest.py 建立完成，5 個測試全部通過
- 遇到的問題：無
- 下一步：Task 8（報告輸出）

---

## Task 8：報告輸出 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 report.py（print_report、print_summary）與 tests/test_report.py

### ✅ 完成
- 完成內容：report.py — print_report、print_summary；2 個測試通過
- 遇到的問題：無
- 下一步：Task 9（主程式）

---

## Task 9：主程式整合 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 main.py，整合所有模組

### ✅ 完成
- 完成內容：main.py 整合所有模組；全部測試通過（32 passed）
- 遇到的問題：無
- 下一步：Task 10（Pine Script 策略一）

---

## Task 10：Pine Script 策略一 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 pine_scripts/wyckoff.pine

### ✅ 完成
- 完成內容：pine_scripts/wyckoff.pine — 含進場、停損、停利、圖表標記
- 遇到的問題：無
- 下一步：Task 11（Pine Script 策略二）

---

## Task 11：Pine Script 策略二 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：建立 pine_scripts/liq_hunt.pine

### ✅ 完成
- 完成內容：pine_scripts/liq_hunt.pine — 射擊之星偵測、輔助確認、進場觸發、停損停利
- 遇到的問題：無
- 下一步：全部完成！

---

## Task 18：過濾垃圾幣 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：screener.py 加入 min_quote_volume 參數過濾低流動性標的

### ✅ 完成
- 完成內容：
  1. config.py 加入 MIN_QUOTE_VOLUME = 5_000_000 參數
  2. screener.py 的 get_top_gainers() 加入 min_quote_volume 參數與過濾邏輯
  3. tests/test_screener.py 加入 SPAMCOINUSDT 測試用例與 test_get_top_gainers_filters_low_volume() 測試
  4. 更新現有測試的 quoteVolume 數據以符合新的門檻
- 遇到的問題：test_get_short_candidates_excludes_engulfed 因為 quoteVolume 不足被過濾，已更新 mock 數據
- 下一步：Task 19（調整策略二）

---

## Task 19：策略二調參 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：TARGET_ZONE_INDICES 改為 [2,3,4]、MIN_ZONES_BROKEN 改為 1、移除強力突破雙重確認、RSI 背離改為加分項

### ✅ 完成
- 完成內容：
  1. config.py：TARGET_ZONE_INDICES [3,4] → [2,3,4]、MIN_ZONES_BROKEN 2 → 1
  2. strategies/liq_hunt.py：_count_zones_strongly_broken 移除「下一根繼續漲」雙重確認，改為只檢查 close > zone
  3. strategies/liq_hunt.py：generate_signals 確認邏輯改為 base_confirms（close 回到前高下方 OR 量增，至少 1 個），RSI 背離改為 rsi_bonus 加分項
  4. 全部 36 個測試通過
- 遇到的問題：無
- 下一步：待辦清單

---

## Task 20：回測加入停損模擬 — 2026-04-18

### 🔄 開始
- 開始時間：2026-04-18
- 計劃：backtest.py 改為逐根K線模擬，判斷停損/停利誰先觸發

### ✅ 完成
- 完成內容：
  1. backtest.py 新增 `_simulate_exit()` 函數，逐根K線判斷停損/停利觸發，保守假設（同一根K線先檢查停損）
  2. `run_backtest()` 新增 `df_ohlcv` 參數；提供時進入真實模擬模式，不提供時維持原樂觀模式（向後相容）
  3. trades 字典新增 `exit_price` 與 `hit_target` 欄位
  4. main.py 的 `run_strategy()` 新增 `df_ohlcv` 參數，兩個策略呼叫時皆傳入原始K線 `df`
  5. tests/test_backtest.py 新增 3 個測試：停損觸發、停利觸發、樂觀模式向後相容
- 遇到的問題：無
- 下一步：Task 21（待定）
