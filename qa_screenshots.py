#!/usr/bin/env python
"""WA-Bulk visual QA via Comet CDP. Captures each sidebar page at 1440px."""
import json, urllib.request, time, base64, socket, struct, os, sys

OUT = r"D:/project/WA-Bulk/qa_screens"
os.makedirs(OUT, exist_ok=True)

def cdp_connect(target_id, host="127.0.0.1", port=9222):
    path = f"/devtools/page/{target_id}"
    key = base64.b64encode(os.urandom(16)).decode()
    hs = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
          "Upgrade: websocket\r\nConnection: Upgrade\r\n"
          f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
    sock = socket.create_connection((host, port), timeout=15)
    sock.sendall(hs.encode())
    resp = sock.recv(4096).decode("utf-8", errors="replace")
    assert "101" in resp, f"WS handshake failed: {resp[:120]}"
    return sock

_id = [0]
def cdp_send(sock, method, params=None, timeout=20):
    _id[0] += 1
    data = json.dumps({"id": _id[0], "method": method, "params": params or {}}).encode()
    frame = bytearray([0x81]); l = len(data)
    if l < 126: frame.append(0x80 | l)
    else: frame.extend([0x80|126] + list(struct.pack(">H", l)))
    mask = os.urandom(4); frame.extend(mask)
    frame.extend(bytes(b ^ mask[i%4] for i,b in enumerate(data)))
    sock.sendall(bytes(frame))
    sock.settimeout(timeout)
    want = _id[0]
    buf = b""
    while True:
        try: chunk = sock.recv(65536)
        except Exception: break
        if not chunk: break
        buf += chunk
        while len(buf) >= 2:
            ln = buf[1] & 0x7F; off = 2
            if ln == 126:
                if len(buf) < 4: break
                ln = struct.unpack(">H", buf[2:4])[0]; off = 4
            elif ln == 127:
                if len(buf) < 10: break
                ln = struct.unpack(">Q", buf[2:10])[0]; off = 10
            if len(buf) < off + ln: break
            payload = buf[off:off+ln]
            buf = buf[off+ln:]
            try:
                msg = json.loads(payload)
            except Exception:
                continue
            if msg.get("id") == want:
                return msg
    return {}

def js_eval(sock, expr):
    r = cdp_send(sock, "Runtime.evaluate", {"expression": expr, "returnByValue": True})
    res = r.get("result", {}).get("result", {})
    if res.get("type") == "undefined" or "value" not in res:
        return None
    return res["value"]

def new_tab(url):
    req = urllib.request.Request(f"http://127.0.0.1:9222/json/new?{urllib.parse.quote(url, safe='')}", method="PUT")
    return json.loads(urllib.request.urlopen(req, timeout=15).read())

import urllib.parse
BASE = "http://127.0.0.1:8501"
PAGES = [
    ("upload", "Upload & Create Job"),
    ("jobs", "Jobs"),
    ("detail", "Job Detail"),
    ("scheduler", "Scheduler / Queue"),
    ("settings", "Settings"),
    ("logs", "Logs / Audit"),
    ("setup", "Setup"),
]

def nav_and_capture(name):
    tab = new_tab(BASE + "/")
    tid = tab["id"]
    sock = cdp_connect(tid)
    try:
        cdp_send(sock, "Emulation.setDeviceMetricsOverride",
                 {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False}, timeout=15)
        cdp_send(sock, "Page.navigate", {"url": BASE + "/"}, timeout=30)
        time.sleep(6)
        # read sidebar page keys
        keys = js_eval(sock, """
        (function(){
          var els = document.querySelectorAll('[data-testid="stSidebar"] [role="radiogroup"] label, [data-testid="stSidebar"] [role="radiogroup"] div');
          return Array.from(els).map(e=>(e.textContent||'').trim());
        })()
        """)
        print(f"[{name}] sidebar items:", json.dumps(keys, ensure_ascii=False)[:300])
        return sock, keys
    except Exception as e:
        print(f"[{name}] ERROR {e}")
        sock.close()
        return None, None

sock, keys = nav_and_capture("upload")
if sock is None:
    sys.exit(1)

def shot(name):
    r = cdp_send(sock, "Page.captureScreenshot", {"format": "png"}, timeout=30)
    b64 = r.get("result", {}).get("data")
    if b64:
        p = os.path.join(OUT, f"{name}.png")
        open(p, "wb").write(base64.b64decode(b64))
        print("saved", p)
    else:
        print("shot FAIL", name, str(r)[:200])

time.sleep(3)
shot("01_upload_initial")

# click through sidebar items by index
for i, (name, label) in enumerate(PAGES[1:], start=1):
    ok = js_eval(sock, f"""
    (function(){{
      var els = document.querySelectorAll('[data-testid="stSidebar"] [role="radiogroup"] label');
      var texts = Array.from(els).map(e=>(e.textContent||'').trim());
      var idx = -1;
      for(var k=0;k<texts.length;k++){{ if(texts[k] && texts[k].indexOf({json.dumps(label)})>=0){{ idx=k; break; }} }}
      if(idx<0) return 'label not found: {label}';
      els[idx].click();
      return 'clicked #' + idx + ' ' + texts[idx];
    }})()
    """)
    print(f"nav {name}:", ok)
    time.sleep(4)
    shot(f"{i+1:02d}_{name}")

# regression probes
probes = {
  "white_bg": "getComputedStyle(document.body).backgroundColor",
  "card_bg_sample": "(function(){var c=document.querySelector('[data-testid='stMetricContainer'], .stContainer, div[data-testid='stVerticalBlock']'); return c? getComputedStyle(c).backgroundColor : 'none';})()",
  "fonts_loaded": "document.fonts ? document.fonts.size : -1",
  "google_fonts_link": "document.querySelectorAll('link[href*=\"fonts.googleapis\"], style').length",
  "footer": "(function(){var t=document.body.innerText||document.body.textContent; return /Built 4 Life/.test(t);})()",
  "unrendered_ligature": "(function(){var t=document.body.innerText||document.body.textContent||''; return /keyboard_arrow_right/.test(t);})()",
}
print("\n=== regression probes ===")
for k, expr in probes.items():
    print(f"{k}:", js_eval(sock, expr))

sock.close()
print("DONE")
