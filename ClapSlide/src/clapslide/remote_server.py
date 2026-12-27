"""Secure single-device local Wi-Fi phone backup clicker server with token + PIN lock."""
from __future__ import annotations

import hmac
import json
import logging
import secrets
import socket
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlparse

from PySide6.QtGui import QImage, QPixmap

logger = logging.getLogger("clapslide.remote")

LOCKED_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" /><meta name="viewport" content="width=device-width,initial-scale=1" />
<title>ClapSlide — Locked</title>
<style>
  body { margin:0; min-height:100dvh; display:flex; align-items:center; justify-content:center;
    background:#F5F1E8; color:#181715; font-family:-apple-system,Segoe UI,sans-serif; padding:24px; }
  .card { max-width:340px; background:#FFFDFA; border:1px solid #C5BBA8; border-radius:12px;
    padding:28px 24px; text-align:center; }
  h1 { margin:0 0 8px; font-size:20px; }
  p { margin:0; font-size:13px; color:#59544C; line-height:1.5; }
  .tag { display:inline-block; margin-bottom:14px; padding:4px 10px; border-radius:5px;
    background:#FBEFEF; color:#A82424; border:1px solid #DEB7B7; font-size:10px; font-weight:800; letter-spacing:1.2px; }
</style>
</head>
<body>
  <div class="card">
    <div class="tag">ACCESS BLOCKED</div>
    <h1>Remote Already Paired</h1>
    <p>This ClapSlide session is securely locked to the presenter's phone. Ask the presenter to click <strong>Revoke / New QR</strong> if you need to re-pair.</p>
  </div>
</body>
</html>
"""

PIN_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" /><meta name="viewport" content="width=device-width,initial-scale=1" />
<title>ClapSlide — Enter PIN</title>
<style>
  body { margin:0; min-height:100dvh; display:flex; align-items:center; justify-content:center;
    background:#F5F1E8; color:#181715; font-family:-apple-system,Segoe UI,sans-serif; padding:24px; }
  .card { width:100%; max-width:330px; background:#FFFDFA; border:1px solid #C5BBA8; border-radius:12px; padding:26px 22px; text-align:center; }
  h1 { margin:0 0 6px; font-size:20px; }
  p { margin:0 0 16px; font-size:12px; color:#59544C; }
  input { width:100%; box-sizing:border-box; text-align:center; font-size:26px; font-weight:800; letter-spacing:8px;
    padding:12px; border:1.5px solid #C5BBA8; border-radius:8px; background:#F7F3EB; margin-bottom:12px; }
  button { width:100%; padding:13px; border:none; border-radius:8px; background:#D14325; color:#FFFDFA; font-size:14px; font-weight:700; }
  .err { color:#A82424; font-size:12px; font-weight:600; margin-top:8px; }
</style>
</head>
<body>
  <div class="card">
    <h1>Presenter PIN</h1>
    <p>Enter the 4-digit PIN shown on ClapSlide's QR window.</p>
    <form method="GET" action="/pair">
      <input name="pin" inputmode="numeric" maxlength="4" placeholder="••••" required autofocus />
      <button type="submit">Pair This Phone</button>
    </form>
  </div>
</body>
</html>
"""

MOBILE_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>ClapSlide Remote</title>
<style>
  :root {
    --bg: #F5F1E8; --card: #FFFDFA; --stone: #ECE6D9;
    --ink: #181715; --muted: #6C665C; --border: #D5CDBE;
    --vermilion: #D14325; --sage: #2C6E49;
  }
  body.dark {
    --bg: #151412; --card: #1F1D1A; --stone: #2A2723;
    --ink: #F5F1E8; --muted: #A49D90; --border: #39352F;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; user-select: none; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--ink);
    display: flex; flex-direction: column; min-height: 100dvh; padding: 14px; transition: background .2s, color .2s;
  }
  header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 8px; }
  .brand { font-weight: 800; font-size: 19px; letter-spacing: -0.5px; }
  .toggles { display: flex; gap: 6px; align-items: center; }
  .pill {
    font-size: 10px; font-weight: 800; letter-spacing: 0.5px;
    background: var(--card); color: var(--ink); border: 1px solid var(--border);
    border-radius: 6px; padding: 5px 8px; cursor: pointer;
  }
  .pill.on { border-color: var(--vermilion); color: var(--vermilion); }
  .dot { display: inline-flex; align-items: center; gap: 5px; font-size: 9px; font-weight: 800;
    background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: 5px 8px; }
  .led { width: 6px; height: 6px; border-radius: 50%; background: var(--sage); }
  .slide-card {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px; text-align: center; margin-bottom: 10px;
  }
  .slide-label { font-size: 9px; font-weight: 700; letter-spacing: 1.4px; color: var(--muted); }
  .slide-num { font-size: 38px; font-weight: 900; letter-spacing: -1.2px; margin: 2px 0; }
  .deck { font-size: 11px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .laser-pad {
    background: var(--stone); border: 1.5px dashed var(--border); border-radius: 12px;
    height: 195px; display: flex; align-items: center; justify-content: center;
    margin-bottom: 10px; position: relative; touch-action: none; overflow: hidden;
  }
  .laser-pad span { font-size: 11px; font-weight: 700; letter-spacing: 1px; color: var(--muted); pointer-events: none; }
  .cam-box {
    display: none; background: #181715; border: 1.5px solid var(--border); border-radius: 12px;
    padding: 8px; margin-bottom: 10px; text-align: center;
  }
  .cam-box.on { display: block; }
  .cam-wrap { position: relative; width: 100%; height: 120px; border-radius: 8px; overflow: hidden; background: #0E0E0C; }
  .cam-wrap video { width: 100%; height: 100%; object-fit: cover; transform: scaleX(-1); }
  .cam-bar {
    position: absolute; bottom: 6px; left: 50%; transform: translateX(-50%);
    background: rgba(24,23,21,0.82); color: #F5F1E8; font-size: 10px; font-weight: 800;
    letter-spacing: 0.7px; padding: 3px 10px; border-radius: 99px; white-space: nowrap;
  }
  .cam-hint { font-size: 10px; color: #C5BBA8; margin-top: 5px; }
  .laser-cursor {
    position: absolute; width: 16px; height: 16px; border-radius: 50%;
    background: #D14325; box-shadow: 0 0 12px rgba(209,67,37,0.85);
    transform: translate(-50%, -50%); display: none; pointer-events: none;
  }
  .next-btn {
    flex: 1; min-height: 116px; background: var(--vermilion); color: #FFFDFA;
    border: 1px solid #B2351A; border-radius: 13px; font-size: 26px; font-weight: 800;
    letter-spacing: 0.5px; margin-bottom: 10px; cursor: pointer;
  }
  .next-btn:active { transform: scale(0.985); background: #B8361B; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-bottom: 9px; }
  .btn {
    background: var(--card); color: var(--ink); border: 1px solid var(--border);
    border-radius: 9px; padding: 14px 10px; font-size: 14px; font-weight: 700; cursor: pointer;
  }
  .btn:active { background: var(--stone); }
</style>
</head>
<body>
  <header>
    <div class="brand">ClapSlide</div>
    <div class="toggles">
      <button class="pill" id="camBtn" onclick="toggleCam()">CAM</button>
      <button class="pill on" id="vibBtn" onclick="toggleVib()">VIB</button>
      <button class="pill" id="darkBtn" onclick="toggleDark()">DARK</button>
      <div class="dot"><span class="led"></span>LOCKED</div>
    </div>
  </header>
  <div class="slide-card" id="swipeZone">
    <div class="slide-label">CURRENT SLIDE • SWIPE ↑ NEXT / ↓ BACK</div>
    <div class="slide-num" id="slideNum">-- / --</div>
    <div class="deck" id="deckName">Secure session active</div>
  </div>
  <div class="cam-box" id="camBox">
    <div class="cam-wrap">
      <video id="camVid" autoplay playsinline muted></video>
      <div class="cam-bar" id="camStatus">WAVE → NEXT • ← BACK • ↑ FIRST</div>
    </div>
    <div class="cam-hint" id="camHint">Offline optical motion tracking (zero uploads)</div>
  </div>
  <div class="laser-pad" id="pad">
    <span>DRAG FOR LASER POINTER</span>
    <div class="laser-cursor" id="cursor"></div>
  </div>
  <button class="next-btn" onclick="send('next')">NEXT</button>
  <div class="row">
    <button class="btn" onclick="send('previous')">← Back</button>
    <button class="btn" onclick="send('first')">First Slide</button>
  </div>
  <button class="btn" onclick="send('blackout')">Toggle Black Screen</button>
<script>
let vibOn = localStorage.getItem('cs_vib') !== '0';
let darkOn = localStorage.getItem('cs_dark') === '1';

function applyPrefs() {
  document.body.classList.toggle('dark', darkOn);
  document.getElementById('darkBtn').classList.toggle('on', darkOn);
  document.getElementById('darkBtn').textContent = darkOn ? 'LIGHT' : 'DARK';
  document.getElementById('vibBtn').classList.toggle('on', vibOn);
}
function toggleVib() { vibOn = !vibOn; localStorage.setItem('cs_vib', vibOn ? '1' : '0'); applyPrefs(); }
function toggleDark() { darkOn = !darkOn; localStorage.setItem('cs_dark', darkOn ? '1' : '0'); applyPrefs(); }
applyPrefs();

// Offline Camera Hand-Wave Gesture Controller (zero external libraries)
let camStream = null;
let camTimer = null;
let prevFrame = null;
let prevCx = null;
let prevCy = null;
let lastGesture = 0;

async function toggleCam() {
  const btn = document.getElementById('camBtn');
  const box = document.getElementById('camBox');
  const vid = document.getElementById('camVid');
  const stat = document.getElementById('camStatus');
  const hint = document.getElementById('camHint');

  if (camStream) {
    camStream.getTracks().forEach(t => t.stop());
    camStream = null;
    if (camTimer) { clearInterval(camTimer); camTimer = null; }
    prevFrame = null; prevCx = null; prevCy = null;
    box.classList.remove('on');
    btn.classList.remove('on');
    return;
  }

  box.classList.add('on');
  btn.classList.add('on');
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    stat.textContent = 'CAMERA NEEDS HTTPS';
    hint.textContent = 'Browser blocks camera on http:// LAN. Open chrome://flags/#unsafely-treat-insecure-origin-as-secure';
    return;
  }
  try {
    camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 160, height: 120 }, audio: false });
    vid.srcObject = camStream;
    stat.textContent = 'WAVE → NEXT • ← BACK • ↑ FIRST';
    hint.textContent = 'Move your hand clearly across the camera view';

    const c = document.createElement('canvas');
    c.width = 48; c.height = 36;
    const ctx = c.getContext('2d', { willReadFrequently: true });

    camTimer = setInterval(() => {
      if (!vid.videoWidth) return;
      ctx.drawImage(vid, 0, 0, c.width, c.height);
      const data = ctx.getImageData(0, 0, c.width, c.height).data;
      const gray = new Uint8Array(c.width * c.height);
      for (let i = 0; i < gray.length; i++) {
        gray[i] = (data[i*4]*77 + data[i*4+1]*150 + data[i*4+2]*29) >> 8;
      }
      if (!prevFrame) { prevFrame = gray; return; }

      let sumW = 0, sumX = 0, sumY = 0;
      for (let y = 0; y < c.height; y++) {
        for (let x = 0; x < c.width; x++) {
          const idx = y * c.width + x;
          const diff = Math.abs(gray[idx] - prevFrame[idx]);
          if (diff > 28) {
            // Mirror X so user's right wave feels natural
            const mx = (c.width - 1) - x;
            sumW += diff;
            sumX += mx * diff;
            sumY += y * diff;
          }
        }
      }
      prevFrame = gray;

      const now = performance.now();
      if (sumW > 18000) {
        const cx = sumX / sumW;
        const cy = sumY / sumW;
        if (prevCx !== null && now - lastGesture > 1050) {
          const vx = cx - prevCx;
          const vy = cy - prevCy;
          if (Math.abs(vx) > Math.abs(vy) && Math.abs(vx) > 6.5) {
            lastGesture = now;
            if (vx > 0) { stat.textContent = 'WAVE RIGHT → NEXT'; send('next'); }
            else { stat.textContent = 'WAVE LEFT → BACK'; send('previous'); }
            setTimeout(() => { if (camStream) stat.textContent = 'WAVE → NEXT • ← BACK • ↑ FIRST'; }, 900);
          } else if (vy < -7.5 && Math.abs(vy) > Math.abs(vx)) {
            lastGesture = now;
            stat.textContent = 'WAVE UP → FIRST SLIDE';
            send('first');
            setTimeout(() => { if (camStream) stat.textContent = 'WAVE → NEXT • ← BACK • ↑ FIRST'; }, 900);
          }
        }
        prevCx = cx; prevCy = cy;
      } else {
        prevCx = null; prevCy = null;
      }
    }, 80);
  } catch (err) {
    stat.textContent = 'CAMERA BLOCKED';
    hint.textContent = 'Allow camera permission in your phone browser settings.';
  }
}

// Swipe Up = Next, Swipe Down = Previous on the Slide Card
const swipeZone = document.getElementById('swipeZone');
let touchY0 = null;
swipeZone.addEventListener('touchstart', e => { if (e.touches[0]) touchY0 = e.touches[0].clientY; }, { passive: true });
swipeZone.addEventListener('touchend', e => {
  if (touchY0 === null || !e.changedTouches[0]) return;
  const dy = e.changedTouches[0].clientY - touchY0;
  touchY0 = null;
  if (dy < -42) send('next');
  else if (dy > 42) send('previous');
}, { passive: true });

async function send(action) {
  try {
    if (vibOn && navigator.vibrate) navigator.vibrate(22);
    const r = await fetch('/api/cmd?action=' + encodeURIComponent(action), { method: 'POST', credentials: 'same-origin' });
    if (r.status === 403) { location.reload(); return; }
    poll();
  } catch (e) {}
}
async function poll() {
  try {
    const r = await fetch('/api/status', { credentials: 'same-origin' });
    if (r.status === 403) { location.reload(); return; }
    const d = await r.json();
    document.getElementById('slideNum').textContent = d.total > 0 ? (d.current + ' / ' + d.total) : '-- / --';
    document.getElementById('deckName').textContent = d.deck || 'Ready';
  } catch (e) {}
}
setInterval(poll, 1200);
poll();

// Touchpad Laser Pointer
const pad = document.getElementById('pad');
const cursor = document.getElementById('cursor');
let lastSent = 0;
function sendLaser(ev, active) {
  const rect = pad.getBoundingClientRect();
  const pt = ev.touches ? ev.touches[0] : ev;
  const nx = Math.max(0, Math.min(1, (pt.clientX - rect.left) / rect.width));
  const ny = Math.max(0, Math.min(1, (pt.clientY - rect.top) / rect.height));
  if (active) {
    cursor.style.display = 'block';
    cursor.style.left = (nx * 100) + '%';
    cursor.style.top = (ny * 100) + '%';
  } else {
    cursor.style.display = 'none';
  }
  const now = performance.now();
  if (!active || now - lastSent > 16) {
    lastSent = now;
    fetch(`/api/laser?x=${nx.toFixed(3)}&y=${ny.toFixed(3)}&active=${active ? 1 : 0}`, { method: 'POST', credentials: 'same-origin', keepalive: true }).catch(()=>{});
  }
}
pad.addEventListener('pointerdown', e => { pad.setPointerCapture(e.pointerId); if (vibOn && navigator.vibrate) navigator.vibrate(10); sendLaser(e, true); });
pad.addEventListener('pointermove', e => { if (e.buttons || e.pressure > 0) sendLaser(e, true); });
pad.addEventListener('pointerup', e => sendLaser(e, false));
pad.addEventListener('pointercancel', e => sendLaser(e, false));
</script>
</body>
</html>
"""


def get_local_ip() -> str:
    """Detect the primary LAN IPv4 address for phone Wi-Fi access."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def make_qr_pixmap(url: str, size: int = 210) -> QPixmap:
    """Generate a crisp QR code QPixmap matching the warm Braun palette."""
    import qrcode

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#181715", back_color="#FFFDFA").convert("RGBA")
    img = img.resize((size, size))
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.width, img.height, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


class _ReuseHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class PhoneRemoteServer:
    """
    Secure single-device local Wi-Fi phone remote:
      - One-time pairing token embedded in QR URL
      - 4-digit PIN fallback
      - First paired phone receives an HttpOnly session cookie; every other
        device that scans the QR afterwards is blocked with HTTP 403.
    """

    def __init__(
        self,
        on_action: Callable[[str], None],
        get_status: Callable[[], dict],
        on_laser: Callable[[float, float, bool], None] | None = None,
        port: int = 8765,
    ):
        self._on_action = on_action
        self._get_status = get_status
        self._on_laser = on_laser
        self.port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

        self._lock = threading.Lock()
        self.token = ""
        self.pin = ""
        self._paired_session = ""
        self._paired_ip = ""
        self.rotate_credentials()

    def rotate_credentials(self) -> None:
        """Invalidate any paired phone and issue a fresh QR token + 4-digit PIN."""
        with self._lock:
            self.token = secrets.token_urlsafe(10)
            self.pin = f"{secrets.randbelow(9000) + 1000}"
            self._paired_session = ""
            self._paired_ip = ""

    @property
    def is_paired(self) -> bool:
        with self._lock:
            return bool(self._paired_session)

    @property
    def paired_ip(self) -> str:
        with self._lock:
            return self._paired_ip

    @property
    def base_url(self) -> str:
        return f"http://{get_local_ip()}:{self.port}"

    @property
    def url(self) -> str:
        return f"{self.base_url}/?t={self.token}"

    @property
    def is_running(self) -> bool:
        return self._server is not None

    def _cookie_session(self, headers) -> str:
        raw = headers.get("Cookie", "")
        if not raw:
            return ""
        c = SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return ""
        m = c.get("clapslide_sid")
        return m.value if m else ""

    def _is_authorized(self, headers) -> bool:
        sid = self._cookie_session(headers)
        with self._lock:
            return bool(sid and self._paired_session and hmac.compare_digest(sid, self._paired_session))

    def _try_pair(self, client_ip: str, token: str = "", pin: str = "") -> str | None:
        with self._lock:
            # Already paired to someone else -> lock out!
            if self._paired_session:
                return None
            tok_ok = bool(token and hmac.compare_digest(token, self.token))
            pin_ok = bool(pin and hmac.compare_digest(pin.strip(), self.pin))
            if not (tok_ok or pin_ok):
                return None
            sid = secrets.token_urlsafe(18)
            self._paired_session = sid
            self._paired_ip = client_ip
            logger.info("Phone remote securely paired & locked to %s", client_ip)
            return sid

    def start(self) -> tuple[bool, str | None]:
        if self._server is not None:
            return True, self.url

        srv = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _send_html(self, code: int, html: str, cookie: str | None = None):
                body = html.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                if cookie:
                    self.send_header("Set-Cookie", f"clapslide_sid={cookie}; HttpOnly; SameSite=Strict; Path=/")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_json(self, code: int, obj: dict):
                body = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)
                client_ip = self.client_address[0]

                if parsed.path == "/api/status":
                    if not srv._is_authorized(self.headers):
                        self._send_json(403, {"error": "unauthorized"})
                        return
                    self._send_json(200, srv._get_status())
                    return

                # Already paired to THIS phone?
                if srv._is_authorized(self.headers):
                    self._send_html(200, MOBILE_HTML)
                    return

                # Attempting to pair with QR token or PIN?
                tok = (qs.get("t") or [""])[0]
                pin = (qs.get("pin") or [""])[0]
                if tok or pin:
                    if srv.is_paired:
                        self._send_html(403, LOCKED_HTML)
                        return
                    sid = srv._try_pair(client_ip, token=tok, pin=pin)
                    if sid:
                        self._send_html(200, MOBILE_HTML, cookie=sid)
                        return
                    self._send_html(403, PIN_HTML)
                    return

                # No token and not authorized
                if srv.is_paired:
                    self._send_html(403, LOCKED_HTML)
                else:
                    self._send_html(200, PIN_HTML)

            def do_POST(self):
                parsed = urlparse(self.path)
                if parsed.path == "/api/cmd":
                    if not srv._is_authorized(self.headers):
                        self._send_json(403, {"error": "locked"})
                        return
                    qs = parse_qs(parsed.query)
                    action = (qs.get("action") or [""])[0]
                    if action in ("next", "previous", "first", "blackout"):
                        srv._on_action(action)
                    self._send_json(200, {"ok": True})
                    return
                if parsed.path == "/api/laser":
                    if not srv._is_authorized(self.headers):
                        self._send_json(403, {"error": "locked"})
                        return
                    qs = parse_qs(parsed.query)
                    try:
                        x = float((qs.get("x") or ["0.5"])[0])
                        y = float((qs.get("y") or ["0.5"])[0])
                        active = (qs.get("active") or ["0"])[0] == "1"
                        if srv._on_laser:
                            srv._on_laser(x, y, active)
                    except Exception:
                        pass
                    self._send_json(200, {"ok": True})
                    return
                self._send_json(404, {"error": "not_found"})

        for candidate in (self.port, 8766, 8767, 8780, 0):
            try:
                self._server = _ReuseHTTPServer(("0.0.0.0", candidate), Handler)
                self.port = self._server.server_address[1]
                self._thread = threading.Thread(target=self._server.serve_forever, name="PhoneRemote", daemon=True)
                self._thread.start()
                logger.info("Secure phone remote running at %s (PIN=%s)", self.base_url, self.pin)
                return True, self.url
            except OSError:
                self._server = None
                continue
        return False, "Could not bind local Wi-Fi port for phone remote."

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        self._thread = None
