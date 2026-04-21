# 流動性區提醒腳本 — 設定指南

## 一、TradingView Pine Script（`liq_zone_alert.pine`）

### 安裝步驟

1. 開啟 [TradingView](https://www.tradingview.com)，進入任意幣種的日線圖（e.g. `BINANCE:BTCUSDT` 1D）
2. 點選下方「Pine Script 編輯器」（或快捷鍵 `Alt+E`）
3. 點「新建」→ 把 `liq_zone_alert.pine` 的內容全部貼上
4. 點「加到圖表」

### 設定 Alert（串接手機通知）

1. 在圖表上，按右上角「鬧鐘」圖示 → 「建立警報」
2. 條件選「Liquidity Zone Alert」→ 選「接近任一歷史流動性區」
3. 通知方式：
   - **TradingView App 推播**：勾選「App 通知」，手機安裝 TradingView App 並登入即可自動推播
   - **Webhook（串接 Telegram / Line Notify）**：
     - 勾選「Webhook URL」
     - 填入你的 Webhook 接收端（見下方 Telegram Bot 說明）
4. 按「建立」

### 重要限制

- Pine Script 只能在 **日線（1D）** 圖上準確運作；其他週期僅供視覺參考
- TradingView 免費帳號只能同時啟用 1 個 Alert；付費帳號可啟用多個，建議使用「Essential」以上方案

---

## 二、Python 通知腳本（`liq_zone_notifier.py`）

### 安裝依賴

```bash
pip install requests pandas numpy
```

### 基本使用

```bash
# 單次掃描（漲幅榜前 20 名，接觸距離 5%）
python liq_zone_notifier.py

# 自訂參數
python liq_zone_notifier.py --top 30 --touch 3.0

# 持續循環（每 60 分鐘掃描一次）
python liq_zone_notifier.py --loop --interval 60
```

---

## 三、Telegram Bot 通知設定

### 建立 Bot

1. 在 Telegram 搜尋 `@BotFather`
2. 發送 `/newbot`，依提示輸入名稱（e.g. `MyTradingAlertBot`）
3. BotFather 會給你一組 **Token**（格式：`123456789:ABCDE...`）

### 取得 Chat ID

1. 把你的 Bot 加入 Telegram 群組，或直接與 Bot 私聊
2. 在瀏覽器開啟：`https://api.telegram.org/bot<TOKEN>/getUpdates`
3. 找到 `"chat":{"id": -1001234567890}`，這就是你的 **Chat ID**

### 填入腳本

開啟 `liq_zone_notifier.py`，找到以下兩行並填入：

```python
TELEGRAM_TOKEN   = "123456789:ABCDE..."    # 你的 Bot Token
TELEGRAM_CHAT_ID = "-1001234567890"         # 你的 Chat ID
```

---

## 四、ntfy.sh 推播到手機（免費、無帳號）

### 步驟

1. 手機安裝 **ntfy** App（[Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy) / [iOS](https://apps.apple.com/us/app/ntfy/id1625396347)）
2. 在 App 裡點「+」新增訂閱，輸入任意 Topic 名稱（e.g. `my-trading-alerts-abc123`）
   - Topic 名稱越獨特越好，避免他人猜到後傳送假警報
3. 在 `liq_zone_notifier.py` 填入相同的 Topic：

```python
NTFY_TOPIC = "my-trading-alerts-abc123"
```

4. 執行腳本後，手機 App 會自動收到推播

---

## 五、Pushover 設定（付費，$5 一次性購買）

1. 註冊 [Pushover](https://pushover.net) 帳號
2. 建立 App，取得 **API Token**
3. 在帳號頁面取得 **User Key**
4. 填入腳本：

```python
PUSHOVER_TOKEN = "your_api_token"
PUSHOVER_USER  = "your_user_key"
```

---

## 六、Windows 排程自動執行（Task Scheduler）

1. 開啟「工作排程器」（Win + R → `taskschd.msc`）
2. 右側點「建立基本工作」
3. 設定觸發條件（e.g. 每天 09:00）
4. 動作選「啟動程式」：
   - 程式：`C:\Python312\python.exe`（你的 Python 路徑）
   - 引數：`C:\個人專案\ClaudeBotBot\TradingBotBot\liq_zone_notifier.py --top 20 --touch 5.0`
5. 完成設定

或使用 PowerShell 一鍵建立：

```powershell
$action  = New-ScheduledTaskAction -Execute "python" -Argument "C:\個人專案\ClaudeBotBot\TradingBotBot\liq_zone_notifier.py"
$trigger = New-ScheduledTaskTrigger -Daily -At 9am
Register-ScheduledTask -TaskName "TradingLiqAlert" -Action $action -Trigger $trigger -RunLevel Highest
```

---

## 七、策略說明

### 流動性聚集區定義

- 找出 **Swing High**（左右各 `SWING_LOOKBACK=10` 根日線的局部最高點）
- 把 ±0.5% 範圍內的多個 Swing High 合併為一個聚集區（取平均）

### 三個歷史時間點

| 參數 | 意義 |
|------|------|
| 120d | 從今天往回 120 根日線 ≈ 4 個月前 |
| 150d | 從今天往回 150 根日線 ≈ 5 個月前 |
| 180d | 從今天往回 180 根日線 ≈ 6 個月前 |

### 突破定義

連續 `BROKEN_BARS=3` 根日線的收盤價高於流動性區 → 視為「已被突破」（不再觸發警報）

### 觸發條件

當前收盤價距流動性區在 `TOUCH_PCT=5%` 範圍內，且該區尚未被突破 → 發出警報

---

## 注意事項

- 本腳本僅供輔助判斷，不構成投資建議
- 建議在 **日線** 週期使用，其他週期流動性區的準確度較低
- 上線前建議先以小倉位測試策略邏輯
