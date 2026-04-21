# server.py
"""
TradingBotBot Live Dashboard Server

用法：
  python server.py                      # 只開 server，瀏覽器看 http://localhost:5000
  python server.py --loop               # server + 背景自動掃描（每 60 分鐘）
  python server.py --loop --interval 30 # 每 30 分鐘掃描一次
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import argparse
import threading
import time
from datetime import datetime

from flask import Flask, jsonify, request, render_template_string

import trades_history as th
from dashboard import simulate, LEVERAGES
from config import INITIAL_CAPITAL

# ── 背景掃描 ──────────────────────────────────────────────────────────────────

def _scan_loop(interval_minutes: int):
    from main import _run_all
    scan_count = 0
    while True:
        scan_count += 1
        force = scan_count > 1
        print(f"\n[scanner] 第 {scan_count} 次掃描 — {datetime.now().strftime('%H:%M:%S')}")
        try:
            _, raw_trades = _run_all(force_refresh=force)
            history = th.load()
            history, added = th.append_new(history, raw_trades)
            if added > 0:
                th.save(history)
                print(f"[scanner] 新增 {added} 筆，累積 {len(history)} 筆")
            else:
                print(f"[scanner] 無新增，累積 {len(history)} 筆")
        except Exception as e:
            print(f"[scanner] 掃描失敗：{e}")
        time.sleep(interval_minutes * 60)


# ── Flask App ──────────────────────────────────────────────────────────────────

app = Flask(__name__)

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TradingBotBot Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', sans-serif; background: #0d1117; color: #c9d1d9; padding: 20px; }
  h1 { color: #58a6ff; margin-bottom: 4px; font-size: 1.6rem; }
  .subtitle { color: #8b949e; font-size: 0.85rem; margin-bottom: 20px; }
  .controls { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; flex-wrap: wrap; }
  label { color: #8b949e; font-size: 0.9rem; }
  select {
    background: #161b22; border: 1px solid #30363d; color: #c9d1d9;
    padding: 6px 12px; border-radius: 6px; font-size: 0.9rem; cursor: pointer;
  }
  .strategy-tabs { display: flex; gap: 8px; }
  .tab-btn {
    background: #21262d; border: 1px solid #30363d; color: #8b949e;
    padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 0.85rem;
  }
  .tab-btn.active { background: #1f6feb; border-color: #1f6feb; color: #fff; }
  .live-badge {
    background: #1a3a1a; border: 1px solid #3fb950; color: #3fb950;
    padding: 4px 10px; border-radius: 12px; font-size: 0.75rem;
    display: flex; align-items: center; gap: 6px;
  }
  .dot { width: 6px; height: 6px; background: #3fb950; border-radius: 50%;
         animation: pulse 1.5s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }
  .stats-grid {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 20px;
  }
  @media(max-width:700px){ .stats-grid{ grid-template-columns: repeat(2,1fr); } }
  .stat-card {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 16px; text-align: center;
  }
  .stat-card .label { font-size: 0.75rem; color: #8b949e; margin-bottom: 6px; }
  .stat-card .value { font-size: 1.4rem; font-weight: 700; }
  .positive { color: #3fb950; }
  .negative { color: #f85149; }
  .neutral  { color: #58a6ff; }
  .charts-grid {
    display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px;
  }
  @media(max-width:900px){ .charts-grid{ grid-template-columns: 1fr; } }
  .chart-box {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 16px;
  }
  .chart-box.full { grid-column: 1 / -1; }
  .chart-title { font-size: 0.85rem; color: #8b949e; margin-bottom: 8px; }
  /* 交易明細表 */
  .table-box {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 16px; margin-bottom: 20px; overflow-x: auto;
  }
  .table-title { font-size: 0.9rem; color: #8b949e; margin-bottom: 12px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  th {
    background: #21262d; color: #8b949e; padding: 8px 10px;
    text-align: left; border-bottom: 1px solid #30363d; white-space: nowrap;
  }
  td { padding: 7px 10px; border-bottom: 1px solid #21262d; white-space: nowrap; }
  tr:hover td { background: #21262d; }
  .badge {
    display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600;
  }
  .badge-long  { background: #1a3a1a; color: #3fb950; }
  .badge-short { background: #3a1a1a; color: #f85149; }
  .badge-win   { background: #1a3a1a; color: #3fb950; }
  .badge-loss  { background: #3a1a1a; color: #f85149; }
  .meta { color: #8b949e; font-size: 0.78rem; text-align: right; margin-top: 8px; }
</style>
</head>
<body>
<h1>TradingBotBot Dashboard</h1>
<p class="subtitle" id="subtitle">載入中...</p>

<div class="controls">
  <label>槓桿倍數：</label>
  <select id="leverageSelect" onchange="fetchData()">
    <option value="2">2x</option><option value="3">3x</option><option value="4">4x</option>
    <option value="5" selected>5x</option><option value="6">6x</option>
    <option value="7">7x</option><option value="8">8x</option>
    <option value="9">9x</option><option value="10">10x</option>
  </select>
  <div class="strategy-tabs">
    <button class="tab-btn active" id="tab-all"      onclick="setTab('all')">全部</button>
    <button class="tab-btn"        id="tab-wyckoff"  onclick="setTab('wyckoff')">策略一 Wyckoff</button>
    <button class="tab-btn"        id="tab-liq_hunt" onclick="setTab('liq_hunt')">策略二 流動性獵殺</button>
  </div>
  <div class="live-badge"><div class="dot"></div> LIVE</div>
</div>

<div class="stats-grid">
  <div class="stat-card"><div class="label">總交易筆數</div><div class="value neutral"   id="s-total">—</div></div>
  <div class="stat-card"><div class="label">勝率</div>         <div class="value"          id="s-winrate">—</div></div>
  <div class="stat-card"><div class="label">最終資金</div>     <div class="value"          id="s-final">—</div></div>
  <div class="stat-card"><div class="label">總淨損益</div>     <div class="value"          id="s-pnl">—</div></div>
  <div class="stat-card"><div class="label">最大回撤</div>     <div class="value negative" id="s-dd">—</div></div>
  <div class="stat-card"><div class="label">勝 / 負</div>      <div class="value neutral"  id="s-wl">—</div></div>
</div>

<div class="charts-grid">
  <div class="chart-box full">
    <div class="chart-title">資金曲線</div>
    <div id="chart-equity" style="height:280px"></div>
  </div>
  <div class="chart-box">
    <div class="chart-title">逐筆淨損益（USDT）</div>
    <div id="chart-pnl" style="height:240px"></div>
  </div>
  <div class="chart-box">
    <div class="chart-title">策略一 vs 策略二 資金曲線對比</div>
    <div id="chart-compare" style="height:240px"></div>
  </div>
</div>

<div class="table-box">
  <div class="table-title">交易明細（最新在上）</div>
  <table>
    <thead>
      <tr>
        <th>進場時間</th><th>出場時間</th><th>標的</th><th>策略</th>
        <th>方向</th><th>進場價</th><th>止損價</th><th>目標價</th>
        <th>出場價</th><th>結果</th><th>淨損益</th><th>資金</th>
      </tr>
    </thead>
    <tbody id="trade-tbody"></tbody>
  </table>
</div>

<p class="meta" id="meta-ts"></p>

<script>
let currentTab = 'all';
let cachedData = null;
const INIT_CAP = {{ initial_capital }};

function setTab(tab) {
  currentTab = tab;
  ['all','wyckoff','liq_hunt'].forEach(t =>
    document.getElementById('tab-' + t).classList.toggle('active', t === tab));
  if (cachedData) renderAll(cachedData);
}

async function fetchData() {
  const lev = document.getElementById('leverageSelect').value;
  try {
    const resp = await fetch('/api/data?leverage=' + lev);
    cachedData = await resp.json();
    renderAll(cachedData);
    document.getElementById('meta-ts').textContent =
      '最後更新：' + new Date().toLocaleString('zh-TW');
  } catch(e) { console.error(e); }
}

function fmt(ts) {
  if (!ts || ts === 'None' || ts === 'nan') return '—';
  const d = new Date(ts);
  if (isNaN(d)) return ts.slice(0, 16);
  return d.toLocaleString('zh-TW', {month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
}

function renderAll(data) {
  const d  = data[currentTab];
  const d1 = data['wyckoff'];
  const d2 = data['liq_hunt'];

  document.getElementById('subtitle').textContent =
    '累積回測紀錄：' + data.total_records + ' 筆 ／ 初始資金 ' + INIT_CAP + ' USDT';

  const total = d.total, wins = d.wins;
  document.getElementById('s-total').textContent   = total;
  document.getElementById('s-winrate').textContent = d.win_rate + '%';
  document.getElementById('s-winrate').className   = 'value ' + (d.win_rate >= 50 ? 'positive' : 'negative');
  document.getElementById('s-final').textContent   = d.final.toFixed(2) + ' USDT';
  document.getElementById('s-final').className     = 'value ' + (d.final >= INIT_CAP ? 'positive' : 'negative');
  document.getElementById('s-pnl').textContent     = (d.pnl >= 0 ? '+' : '') + d.pnl.toFixed(2) + ' USDT';
  document.getElementById('s-pnl').className       = 'value ' + (d.pnl >= 0 ? 'positive' : 'negative');
  document.getElementById('s-dd').textContent      = d.max_dd + '%';
  document.getElementById('s-wl').textContent      = wins + ' / ' + (total - wins);

  const cfg = { responsive: true };
  const base = {
    paper_bgcolor:'#161b22', plot_bgcolor:'#161b22', font:{color:'#8b949e'},
    xaxis:{showgrid:false,zeroline:false},
    yaxis:{gridcolor:'#21262d',zeroline:false},
    margin:{t:8,r:12,b:32,l:60}, showlegend:false
  };

  Plotly.react('chart-equity', [{
    y: d.curve, type:'scatter', mode:'lines', fill:'tozeroy',
    line:{color:'#58a6ff',width:2}, fillcolor:'rgba(88,166,255,0.08)'
  }], base, cfg);

  const pnls = d.trades.map(t => t.pnl);
  Plotly.react('chart-pnl', [{
    y: pnls, type:'bar',
    marker:{color: pnls.map(p => p >= 0 ? '#3fb950' : '#f85149')}
  }], {...base, yaxis:{...base.yaxis,zeroline:true,zerolinecolor:'#30363d'}}, cfg);

  Plotly.react('chart-compare', [
    {y:d1.curve, type:'scatter', mode:'lines', name:'策略一', line:{color:'#3fb950',width:2}},
    {y:d2.curve, type:'scatter', mode:'lines', name:'策略二', line:{color:'#d29922',width:2}},
  ], {...base, showlegend:true, legend:{bgcolor:'transparent',font:{color:'#8b949e'}}}, cfg);

  // 交易明細表（倒序：最新在上）
  const tbody = document.getElementById('trade-tbody');
  const rows = [...d.trades].reverse();
  tbody.innerHTML = rows.map(t => {
    const winCls = t.pnl >= 0 ? 'positive' : 'negative';
    const dirBadge = t.dir === 'long'
      ? '<span class="badge badge-long">多</span>'
      : '<span class="badge badge-short">空</span>';
    const resBadge = t.hit_target
      ? '<span class="badge badge-win">止盈</span>'
      : '<span class="badge badge-loss">止損</span>';
    const stratName = t.strategy === 'wyckoff' ? 'Wyckoff' : '流動性獵殺';
    return '<tr>' +
      '<td>' + fmt(t.ts) + '</td>' +
      '<td>' + fmt(t.exit_ts) + '</td>' +
      '<td>' + t.symbol + '</td>' +
      '<td>' + stratName + '</td>' +
      '<td>' + dirBadge + '</td>' +
      '<td>' + t.entry + '</td>' +
      '<td style="color:#f85149">' + t.stop + '</td>' +
      '<td style="color:#3fb950">' + t.target + '</td>' +
      '<td>' + t.exit_price + '</td>' +
      '<td>' + resBadge + '</td>' +
      '<td class="' + winCls + '">' + (t.pnl >= 0 ? '+' : '') + t.pnl.toFixed(4) + '</td>' +
      '<td>' + t.capital.toFixed(2) + '</td>' +
      '</tr>';
  }).join('');
}

fetchData();
setInterval(fetchData, 30000);
</script>
</body>
</html>"""


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML, initial_capital=INITIAL_CAPITAL)


@app.route("/api/data")
def api_data():
    leverage = int(request.args.get("leverage", 5))
    history  = th.load()
    s1 = history[history["strategy"] == "wyckoff"].reset_index(drop=True)
    s2 = history[history["strategy"] == "liq_hunt"].reset_index(drop=True)
    return jsonify({
        "total_records": len(history),
        "all":      simulate(history, leverage),
        "wyckoff":  simulate(s1,      leverage),
        "liq_hunt": simulate(s2,      leverage),
    })


# ── 主程式 ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="TradingBotBot Dashboard Server")
    parser.add_argument("--loop",     action="store_true")
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--port",     type=int, default=5000)
    args = parser.parse_args()

    if args.loop:
        t = threading.Thread(target=_scan_loop, args=(args.interval,), daemon=True)
        t.start()
        print(f"背景掃描已啟動，每 {args.interval} 分鐘執行一次")

    print(f"Dashboard 已啟動：http://localhost:{args.port}")
    print("按 Ctrl+C 關閉")
    app.run(host="0.0.0.0", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
