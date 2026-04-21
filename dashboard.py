# dashboard.py
"""
從 trades_history.csv 產生 dashboard.html。
用法：python dashboard.py
然後用瀏覽器開啟 dashboard.html。
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
import os
import trades_history as th
from config import INITIAL_CAPITAL, TAKER_FEE, RISK_PER_TRADE_PCT, MAX_LEVERAGE

OUTPUT_PATH = "dashboard.html"
LEVERAGES   = list(range(2, 11))   # 2x ~ 10x


def simulate(trades_df, leverage: int) -> dict:
    """
    對一批交易紀錄依指定槓桿模擬（縮放風險模型）：
      每筆風險 = capital × RISK_PER_TRADE_PCT × leverage
      size = 風險金額 / |entry - stop|
      倉位不超過 capital × leverage（槓桿上限）
    回傳逐筆資金曲線、交易明細與統計。
    """
    capital  = INITIAL_CAPITAL
    curve    = [INITIAL_CAPITAL]
    trades   = []
    wins     = 0
    total_fees = 0.0

    for _, row in trades_df.iterrows():
        entry      = float(row["entry"])
        exit_price = float(row["exit_price"])
        stop       = float(row.get("stop", 0))
        if entry == 0:
            continue

        risk_per_unit = abs(entry - stop)
        if risk_per_unit == 0:
            continue

        # 風險隨槓桿縮放：2x = 2% 風險，10x = 10% 風險
        risk_amount = capital * RISK_PER_TRADE_PCT * leverage
        size        = risk_amount / risk_per_unit
        pos_val     = size * entry
        # 槓桿上限：倉位不超過 capital × leverage
        max_pos     = capital * leverage
        if pos_val > max_pos:
            size    = max_pos / entry
            pos_val = max_pos

        fee = (pos_val + size * exit_price) * TAKER_FEE

        if row["direction"] == "long":
            pnl_gross = size * (exit_price - entry)
        else:
            pnl_gross = size * (entry - exit_price)

        pnl_net    = pnl_gross - fee
        # 最多虧光本金（避免負資金）
        pnl_net    = max(pnl_net, -capital)
        capital   += pnl_net
        total_fees += fee
        curve.append(round(capital, 4))
        if pnl_net > 0:
            wins += 1

        trades.append({
            "ts":         str(row.get("timestamp", "")),
            "exit_ts":    str(row.get("exit_timestamp", "")),
            "symbol":     str(row.get("symbol", "")),
            "strategy":   str(row.get("strategy", "")),
            "dir":        str(row["direction"]),
            "entry":      round(entry, 6),
            "stop":       round(float(row.get("stop", 0)), 6),
            "target":     round(float(row.get("target", 0)), 6),
            "exit_price": round(exit_price, 6),
            "hit_target": bool(row.get("hit_target", False)),
            "pnl":        round(pnl_net, 4),
            "capital":    round(capital, 4),
        })

    total  = len(trades)
    peak   = INITIAL_CAPITAL
    max_dd = 0.0
    for c in curve:
        if c > peak:
            peak = c
        dd = (peak - c) / peak if peak > 0 else 0
        max_dd = max(max_dd, dd)

    return {
        "curve":      curve,
        "trades":     trades,
        "total":      total,
        "wins":       wins,
        "win_rate":   round(wins / total * 100, 1) if total else 0,
        "pnl":        round(capital - INITIAL_CAPITAL, 4),
        "final":      round(capital, 4),
        "max_dd":     round(max_dd * 100, 2),
        "total_fees": round(total_fees, 4),
    }


def build_data(history):
    """為每個槓桿、每個策略 + 合計，預先計算好所有數據。"""
    s1 = history[history["strategy"] == "wyckoff"].reset_index(drop=True)
    s2 = history[history["strategy"] == "liq_hunt"].reset_index(drop=True)

    data = {}
    for lev in LEVERAGES:
        data[lev] = {
            "all":     simulate(history, lev),
            "wyckoff": simulate(s1,      lev),
            "liq_hunt":simulate(s2,      lev),
        }
    return data


def generate_html(data: dict, total_records: int) -> str:
    data_json = json.dumps(data)

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TradingBotBot Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', sans-serif; background: #0d1117; color: #c9d1d9; padding: 20px; }}
  h1 {{ color: #58a6ff; margin-bottom: 4px; font-size: 1.6rem; }}
  .subtitle {{ color: #8b949e; font-size: 0.85rem; margin-bottom: 20px; }}
  .controls {{ display: flex; align-items: center; gap: 16px; margin-bottom: 24px; }}
  label {{ color: #8b949e; font-size: 0.9rem; }}
  select {{
    background: #161b22; border: 1px solid #30363d; color: #c9d1d9;
    padding: 6px 12px; border-radius: 6px; font-size: 0.9rem; cursor: pointer;
  }}
  .stats-grid {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 24px;
  }}
  .stat-card {{
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 16px; text-align: center;
  }}
  .stat-card .label {{ font-size: 0.75rem; color: #8b949e; margin-bottom: 6px; }}
  .stat-card .value {{ font-size: 1.4rem; font-weight: 700; }}
  .positive {{ color: #3fb950; }}
  .negative {{ color: #f85149; }}
  .neutral  {{ color: #58a6ff; }}
  .charts-grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 24px;
  }}
  .chart-box {{
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 16px;
  }}
  .chart-box.full {{ grid-column: 1 / -1; }}
  .chart-title {{ font-size: 0.9rem; color: #8b949e; margin-bottom: 8px; }}
  .strategy-tabs {{ display: flex; gap: 8px; margin-bottom: 16px; }}
  .tab-btn {{
    background: #21262d; border: 1px solid #30363d; color: #8b949e;
    padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 0.85rem;
  }}
  .tab-btn.active {{ background: #1f6feb; border-color: #1f6feb; color: #fff; }}
  .meta {{ color: #8b949e; font-size: 0.8rem; text-align: right; margin-top: 12px; }}
</style>
</head>
<body>
<h1>TradingBotBot Dashboard</h1>
<p class="subtitle">累積回測紀錄：{total_records} 筆 ／ 初始資金 {INITIAL_CAPITAL} USDT</p>

<div class="controls">
  <label>槓桿倍數：</label>
  <select id="leverageSelect" onchange="update()">
    {"".join(f'<option value="{l}"{"selected" if l==5 else ""}>{l}x</option>' for l in LEVERAGES)}
  </select>
  <div class="strategy-tabs">
    <button class="tab-btn active" id="tab-all"      onclick="setTab('all')">全部</button>
    <button class="tab-btn"        id="tab-wyckoff"  onclick="setTab('wyckoff')">策略一 Wyckoff</button>
    <button class="tab-btn"        id="tab-liq_hunt" onclick="setTab('liq_hunt')">策略二 流動性獵殺</button>
  </div>
</div>

<div class="stats-grid">
  <div class="stat-card"><div class="label">總交易筆數</div><div class="value neutral" id="s-total">—</div></div>
  <div class="stat-card"><div class="label">勝率</div><div class="value" id="s-winrate">—</div></div>
  <div class="stat-card"><div class="label">最終資金</div><div class="value" id="s-final">—</div></div>
  <div class="stat-card"><div class="label">總淨損益</div><div class="value" id="s-pnl">—</div></div>
  <div class="stat-card"><div class="label">最大回撤</div><div class="value negative" id="s-dd">—</div></div>
  <div class="stat-card"><div class="label">勝 / 負</div><div class="value neutral" id="s-wl">—</div></div>
</div>

<div class="charts-grid">
  <div class="chart-box full">
    <div class="chart-title">資金曲線</div>
    <div id="chart-equity" style="height:300px"></div>
  </div>
  <div class="chart-box">
    <div class="chart-title">逐筆淨損益（USDT）</div>
    <div id="chart-pnl" style="height:260px"></div>
  </div>
  <div class="chart-box">
    <div class="chart-title">策略一 vs 策略二 資金曲線對比</div>
    <div id="chart-compare" style="height:260px"></div>
  </div>
</div>

<p class="meta" id="meta-ts"></p>

<script>
const RAW = {data_json};
let currentTab = 'all';

function setTab(tab) {{
  currentTab = tab;
  ['all','wyckoff','liq_hunt'].forEach(t => {{
    document.getElementById('tab-' + t).classList.toggle('active', t === tab);
  }});
  update();
}}

function update() {{
  const lev  = parseInt(document.getElementById('leverageSelect').value);
  const d    = RAW[lev][currentTab];
  const d1   = RAW[lev]['wyckoff'];
  const d2   = RAW[lev]['liq_hunt'];

  // Stats
  document.getElementById('s-total').textContent   = d.total;
  document.getElementById('s-winrate').textContent = d.win_rate + '%';
  document.getElementById('s-winrate').className   = 'value ' + (d.win_rate >= 50 ? 'positive' : 'negative');
  document.getElementById('s-final').textContent   = d.final.toFixed(2) + ' USDT';
  document.getElementById('s-final').className     = 'value ' + (d.final >= {INITIAL_CAPITAL} ? 'positive' : 'negative');
  document.getElementById('s-pnl').textContent     = (d.pnl >= 0 ? '+' : '') + d.pnl.toFixed(2) + ' USDT';
  document.getElementById('s-pnl').className       = 'value ' + (d.pnl >= 0 ? 'positive' : 'negative');
  document.getElementById('s-dd').textContent      = d.max_dd + '%';
  document.getElementById('s-wl').textContent      = d.wins + ' / ' + (d.total - d.wins);

  // Equity curve
  Plotly.react('chart-equity', [{{
    y: d.curve, type: 'scatter', mode: 'lines', fill: 'tozeroy',
    line: {{ color: '#58a6ff', width: 2 }},
    fillcolor: 'rgba(88,166,255,0.08)',
    name: '資金'
  }}], {{
    paper_bgcolor:'#161b22', plot_bgcolor:'#161b22',
    font:{{color:'#8b949e'}},
    xaxis:{{showgrid:false, zeroline:false}},
    yaxis:{{gridcolor:'#21262d', zeroline:false}},
    margin:{{t:8,r:12,b:32,l:60}},
    showlegend:false
  }}, {{responsive:true}});

  // PnL bars
  const pnls    = d.trades.map(t => t.pnl);
  const colors  = pnls.map(p => p >= 0 ? '#3fb950' : '#f85149');
  Plotly.react('chart-pnl', [{{
    y: pnls, type: 'bar',
    marker: {{ color: colors }},
    name: '淨損益'
  }}], {{
    paper_bgcolor:'#161b22', plot_bgcolor:'#161b22',
    font:{{color:'#8b949e'}},
    xaxis:{{showgrid:false, zeroline:false}},
    yaxis:{{gridcolor:'#21262d', zeroline:true, zerolinecolor:'#30363d'}},
    margin:{{t:8,r:12,b:32,l:60}},
    showlegend:false
  }}, {{responsive:true}});

  // Compare curves
  Plotly.react('chart-compare', [
    {{
      y: d1.curve, type:'scatter', mode:'lines', name:'策略一 Wyckoff',
      line:{{ color:'#3fb950', width:2 }}
    }},
    {{
      y: d2.curve, type:'scatter', mode:'lines', name:'策略二 流動性獵殺',
      line:{{ color:'#d29922', width:2 }}
    }}
  ], {{
    paper_bgcolor:'#161b22', plot_bgcolor:'#161b22',
    font:{{color:'#8b949e'}},
    xaxis:{{showgrid:false, zeroline:false}},
    yaxis:{{gridcolor:'#21262d', zeroline:false}},
    legend:{{bgcolor:'transparent', font:{{color:'#8b949e'}}}},
    margin:{{t:8,r:12,b:32,l:60}}
  }}, {{responsive:true}});

  document.getElementById('meta-ts').textContent =
    '資料截至：' + new Date().toLocaleString('zh-TW');
}}

update();
</script>
</body>
</html>"""
    return html


def main():
    history = th.load()
    if history.empty:
        print("尚無交易紀錄。請先執行 python main.py 累積資料。")
        return

    print(f"載入 {len(history)} 筆交易紀錄，計算中...")
    data = build_data(history)

    html = generate_html(data, len(history))
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Dashboard 已產生：{os.path.abspath(OUTPUT_PATH)}")
    print("用瀏覽器開啟該檔案即可查看。")


if __name__ == "__main__":
    main()
