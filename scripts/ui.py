"""Simple Web UI for Scheduler Demo."""
import subprocess, json, sys, time, threading, os, signal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, jsonify, render_template_string, request
from common import (kubectl_get_replicas, get_invocation_history_fast,
                    get_current_invocation_rate, FUNCTIONS)

app = Flask(__name__)
scheduler_proc = None
locust_proc = None
wl_label = ""

# Default "Scale" field dưới đây là 0.000001, KHÁC với default scale_factor=0.001
# của CLI scheduler.py / predict(). Đây là chủ ý, không phải bug: ở scale_factor
# lớn hơn (0.0001 hoặc 0.001), raw prediction của LSTM (huấn luyện trên thang
# Azure, hàng nghìn invocation) sau khi nhân vẫn đủ lớn để bão hoà target ở
# Wmax*n ngay từ baseline, khiến UI luôn hiện WARM_UP/warm=6 dù không có
# traffic thật nào -- xác nhận qua live test 2026-06-29 (xem report.tex Hạn
# chế). Với 0.000001, phần dự đoán thô của LSTM đủ nhỏ để KHÔNG áp đảo,
# nhường chỗ cho current_rate (traffic thật, blend 50/50 trong scheduler.py)
# trở thành tín hiệu chính -- nhờ vậy bật/tắt workload mới tạo ra thay đổi
# thấy được rõ trên UI. Cần có traffic nền liên tục (xem DEMO-RUNBOOK.md)
# để tránh Prometheus báo "Not enough data" do thiếu điểm trong cửa sổ.
HTML = """<!DOCTYPE html>
<html><head><title>Scheduler Demo</title><meta charset="utf-8">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,sans-serif;background:#1a1a2e;color:#eee;padding:24px}
h1{color:#e94560;margin-bottom:20px;font-size:22px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.card{background:#16213e;border-radius:14px;padding:22px}
.card h2{font-size:13px;color:#0f3460;background:#e94560;display:inline-block;padding:4px 12px;border-radius:6px;margin-bottom:16px}
.pred-val{font-size:42px;font-weight:bold;color:#00ff88;line-height:1}
.action-row{margin-top:10px;font-size:18px}
.action-warm{color:#ff5252} .action-cool{color:#00bcd4} .action-keep{color:#ffaa00}
.info{font-size:13px;color:#888;margin-top:6px}
.controls{margin-top:10px}
.row{display:flex;gap:10px;margin-bottom:10px;align-items:center}
.row label{font-size:13px;color:#aaa;min-width:55px}
.row input{width:80px;padding:6px 8px;border-radius:6px;border:1px solid #333;background:#0f3460;color:#eee;font-size:14px}
.row input:disabled{background:#111;color:#444}
.btn{padding:10px 18px;border:none;border-radius:8px;font-size:14px;cursor:pointer;font-weight:bold;transition:.15s}
.btn:active{transform:scale(.95)}
.btn:disabled{opacity:.3;cursor:not-allowed;transform:none}
.btn-go{background:#00c853;color:#000} .btn-go.on{background:#004d40;color:#00ff88}
.btn-stop{background:#d50000;color:#fff}
.btn-wl{background:#37474f;color:#aaa;border:2px solid #37474f}
.btn-wl.sel{background:#ffaa00;color:#000;border-color:#fff;box-shadow:0 0 14px #ffaa00;animation:glow 1.2s infinite}
@keyframes glow{0%,100%{box-shadow:0 0 14px #ffaa00}50%{box-shadow:0 0 28px #ffaa00,0 0 42px #ff8800}}
.state-tag{display:inline-block;padding:4px 10px;border-radius:10px;font-size:12px;font-weight:bold;margin-left:6px}
.tag-on{background:#00c853;color:#000} .tag-off{background:#555;color:#aaa}
#log{background:#0d1117;border-radius:10px;padding:12px;height:230px;overflow-y:auto;font-family:monospace;font-size:12px;white-space:pre-wrap;margin-top:14px;line-height:1.5}
#log .warm{color:#ff5252} #log .cool{color:#00bcd4} #log .keep{color:#ffaa00}
</style></head><body>
<h1>⚡ LSTM Scheduler Demo</h1>
<div class="grid">
<div class="card">
  <h2>Prediction</h2>
  <div class="pred-val" id="pred">--</div>
  <div style="font-size:13px;color:#888">invocations (next 5 min)</div>
  <div class="action-row"><span id="action">--</span> → <b id="target">0</b> pods</div>
  <div class="info">Warm: <span id="warm">0</span> pods | CLS: <span id="cls">0</span></div>
</div>
<div class="card">
  <h2>Controls</h2>
  <div class="controls">
    <div class="row">
      <label>Alpha</label><input id="alpha" value="0.7" step="0.1" min="0" max="1">
      <label>Scale</label><input id="scale" value="0.000001" step="0.000001">
      <label>Tick</label><input id="interval" value="15" style="width:55px">
    </div>
    <div class="row" style="margin-top:12px">
      <button class="btn btn-go" id="btnGo" onclick="toggleScheduler()">▶ Start</button>
      <span class="state-tag tag-off" id="tagSched">OFF</span>
    </div>
    <div class="row" style="margin-top:10px">
      <button class="btn btn-wl" id="btnLight" onclick="setWorkload(10)">⚡ Light (10)</button>
      <button class="btn btn-wl" id="btnHeavy" onclick="setWorkload(30)">⚡ Heavy (30)</button>
      <button class="btn btn-stop" id="btnWlOff" onclick="setWorkload(0)" disabled>⏹ Off</button>
      <span class="state-tag tag-off" id="tagWl">OFF</span>
    </div>
  </div>
</div>
</div>
<div id="log"><span style="color:#888">[Log sẽ xuất hiện ở đây khi chạy Scheduler]</span></div>
<script>
var schedOn=false, wlOn=false, wlLabel='';
function api(url,data){return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data||{})}).then(r=>r.json())}
var lastLog='';
function sync(){
  fetch('/state').then(r=>r.json()).then(d=>{
    if(d.sched!==schedOn){schedOn=d.sched;updateBtns()}
    if(d.wl!==wlOn||d.wlLabel!==wlLabel){wlOn=d.wl;wlLabel=d.wlLabel;updateBtns()}
    document.getElementById('pred').innerText=d.predicted||'--'
    document.getElementById('action').innerHTML=d.action||'--'
    document.getElementById('action').className=(d.action||'').includes('WARM')?'action-warm':(d.action||'').includes('COOL')?'action-cool':'action-keep'
    document.getElementById('target').innerText=d.target||0
    document.getElementById('warm').innerText=d.warm||0
    document.getElementById('cls').innerText=d.cls||0
    if(d.log && d.log!==lastLog){
      lastLog=d.log;
      var el=document.getElementById('log');
      el.innerHTML+=d.log;
      el.scrollTop=el.scrollHeight;
    }
  })
}
function updateBtns(){
  var g=document.getElementById('btnGo');
  g.innerText=schedOn?'⏹ Stop':'▶ Start';
  g.className='btn '+(schedOn?'btn-stop':'btn-go');
  document.getElementById('tagSched').className='state-tag '+(schedOn?'tag-on':'tag-off');
  document.getElementById('tagSched').innerText=schedOn?'ON':'OFF';
  document.querySelectorAll('.param').forEach(e=>e.disabled=schedOn);
  document.getElementById('btnLight').className='btn btn-wl'+(wlOn&&wlLabel=='Light'?' sel':'');
  document.getElementById('btnHeavy').className='btn btn-wl'+(wlOn&&wlLabel=='Heavy'?' sel':'');
  document.getElementById('btnWlOff').disabled=!wlOn;
  document.getElementById('tagWl').className='state-tag '+(wlOn?'tag-on':'tag-off');
  document.getElementById('tagWl').innerText=wlOn?wlLabel:'OFF';
}
function toggleScheduler(){api(schedOn?'/stop':'/start',{alpha:document.getElementById('alpha').value,scale_factor:document.getElementById('scale').value,interval:document.getElementById('interval').value})}
function setWorkload(u){
  if(u===0) api('/workload/stop');
  else api('/workload/start',{users:u,label:u===10?'Light':'Heavy'});
}
setInterval(sync,1500); sync();
</script></body></html>"""

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/state')
def state():
    global last_pred
    try:
        rate = get_current_invocation_rate()
        warm = kubectl_get_replicas()
        last_pred["warm"] = sum(warm.values())
        last_pred["rate"] = f"{rate:.0f}"
    except Exception:
        pass
    last_pred["sched"] = scheduler_proc is not None and scheduler_proc.poll() is None
    last_pred["wl"] = locust_proc is not None and locust_proc.poll() is None
    last_pred["wlLabel"] = wl_label
    return jsonify(last_pred)

last_pred = {"predicted": "--", "target": 0, "action": "--", "cls": 0,
             "warm": 0, "rate": "0", "sched": False, "wl": False,
             "wlLabel": "", "log": ""}

@app.route('/start', methods=['POST'])
def start():
    global scheduler_proc
    data = request.get_json()
    if scheduler_proc and scheduler_proc.poll() is None:
        scheduler_proc.terminate()
        scheduler_proc.wait()
    # Xoá số liệu cũ ngay khi bấm Start -- tránh hiện số của phiên trước
    # trong vài giây đầu, trước khi scheduler kịp in dòng log đầu tiên.
    last_pred["predicted"] = "--"
    last_pred["target"] = 0
    last_pred["action"] = "--"
    last_pred["cls"] = 0
    last_pred["log"] = '<span style="color:#888">[Đã Start -- chờ tick đầu tiên...]</span>'
    args = [sys.executable, str(Path(__file__).parent/"scheduler.py"),
            "--mode", "lstm",
            "--alpha", str(data.get("alpha", 0.7)),
            "--scale-factor", str(data.get("scale_factor", 0.0001)),
            "--interval", str(data.get("interval", 15)),
            "--fast"]
    scheduler_proc = subprocess.Popen(args, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True)
    import threading
    threading.Thread(target=_read_log, args=(scheduler_proc,), daemon=True).start()
    return jsonify({"ok": True})

def _read_log(proc):
    global last_pred
    for line in proc.stdout:
        if "Predicted:" in line and "inv/5min | Current warm:" in line:
            try:
                # Cắt bỏ phần timestamp "HH:MM:SS,mmm [INFO]" trước "Predicted:"
                # trước khi split theo ":" -- nếu không, dấu hai chấm trong giờ
                # (vd "10:02:11") bị nhầm là dấu phân tách, lấy nhầm phút làm
                # giá trị predicted (bug đã xác nhận qua live test).
                msg = line.split("Predicted:", 1)[1]
                parts = msg.split("|")
                last_pred["predicted"] = parts[0].strip().split()[0]
                last_pred["target"] = parts[2].split(":")[1].strip()
                last_pred["action"] = parts[3].split(":")[1].strip()
                last_pred["cls"] = parts[4].split(":")[1].strip()
            except Exception:
                pass
        l = line.replace("<","&lt;").replace(">","&gt;")
        if "WARM" in l: l = f'<span class="warm">{l}</span>'
        elif "COOL" in l: l = f'<span class="cool">{l}</span>'
        elif "KEEP" in l: l = f'<span class="keep">{l}</span>'
        last_pred["log"] = l

@app.route('/stop', methods=['POST'])
def stop():
    global scheduler_proc
    if scheduler_proc:
        scheduler_proc.terminate()
        scheduler_proc = None
    # Xoá số liệu cũ khi Stop -- nếu không, action/CLS/target của lần chạy
    # trước vẫn hiện trên màn hình mãi, dễ hiểu lầm hệ thống còn đang chạy.
    last_pred["predicted"] = "--"
    last_pred["target"] = 0
    last_pred["action"] = "--"
    last_pred["cls"] = 0
    last_pred["log"] = '<span style="color:#888">[Đã Stop]</span>'
    return jsonify({"ok": True})

@app.route('/workload/start', methods=['POST'])
def workload_start():
    global locust_proc, wl_label
    data = request.get_json()
    if locust_proc and locust_proc.poll() is None:
        locust_proc.terminate()
        locust_proc.wait()
    users = data.get("users", 10)
    wl_label = data.get("label", str(users))
    locustfile = Path(__file__).parent.parent / "locust" / "locustfile_sparse.py"
    locust_proc = subprocess.Popen(["locust", "-f", str(locustfile), "--headless",
        "--host", "http://127.0.0.1:8080", "--users", str(users), "--spawn-rate", "2"])
    return jsonify({"ok": True})

@app.route('/workload/stop', methods=['POST'])
def workload_stop():
    global locust_proc, wl_label
    if locust_proc:
        locust_proc.terminate()
        locust_proc = None
    wl_label = ""
    return jsonify({"ok": True})

if __name__ == '__main__':
    print("http://localhost:8888")
    app.run(host='127.0.0.1', port=8888, debug=False)
