"""Direct Bluetooth RFCOMM server with direct connect + QR direct connect (no password)."""
from __future__ import annotations

import hmac
import logging
import secrets
import socket
import threading
from typing import Callable

from PySide6.QtGui import QImage, QPixmap

logger = logging.getLogger("clapslide.bt")


def make_qr_pixmap(payload: str, size: int = 210) -> QPixmap:
    """Generate a crisp QR code QPixmap matching the warm Braun palette."""
    import qrcode

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#181715", back_color="#FFFDFA").convert("RGBA")
    img = img.resize((size, size))
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.width, img.height, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


class BluetoothRemoteServer:
    """
    Zero-Wi-Fi, ultra-low-latency Bluetooth RFCOMM remote server.
    Direct Connection Modes (No Password):
      1. Scan QR Direct Connection: QR embeds MAC + RFCOMM channel + token:
         clapslide://bt?mac=<MAC>&ch=<CH>&t=<TOKEN>  -> client sends AUTH_TOKEN <TOKEN>
      2. Bluetooth Direct Connection: client connects directly by MAC/channel
         and sends CONNECT.
    """

    def __init__(
        self,
        on_action: Callable[[str], None],
        get_status: Callable[[], dict],
        on_laser: Callable[[float, float, bool], None] | None = None,
    ):
        self._on_action = on_action
        self._get_status = get_status
        self._on_laser = on_laser

        self._lock = threading.Lock()
        self.token = ""
        self._connected_addr = ""
        self._active_client: socket.socket | None = None

        self._server_sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self.mac = ""
        self.channel = 4

        self.rotate_credentials()

    def rotate_credentials(self) -> None:
        """Disconnect any active phone and issue a fresh QR token."""
        with self._lock:
            self.token = secrets.token_urlsafe(8)
            self._connected_addr = ""
            if self._active_client is not None:
                try:
                    self._active_client.close()
                except Exception:
                    pass
                self._active_client = None

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return bool(self._connected_addr)

    @property
    def connected_device(self) -> str:
        with self._lock:
            return self._connected_addr

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def qr_payload(self) -> str:
        return f"clapslide://bt?mac={self.mac}&ch={self.channel}&t={self.token}"

    def start(self) -> tuple[bool, str | None]:
        if self._running:
            return True, self.qr_payload
        if not hasattr(socket, "AF_BLUETOOTH") or not hasattr(socket, "BTPROTO_RFCOMM"):
            return False, "Bluetooth RFCOMM is not supported by this Python runtime."

        for ch in (4, 5, 6, 7, 8, 9, 10):
            try:
                sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
                sock.bind((socket.BDADDR_ANY, ch))
                sock.listen(2)
                sock.settimeout(0.5)
                addr, bound_ch = sock.getsockname()
                self.mac = str(addr)
                self.channel = int(bound_ch)
                self._server_sock = sock
                self._running = True
                self._thread = threading.Thread(target=self._accept_loop, name="BluetoothRFCOMM", daemon=True)
                self._thread.start()
                logger.info("Bluetooth RFCOMM server listening on %s ch=%d", self.mac, self.channel)
                return True, self.qr_payload
            except OSError:
                try:
                    sock.close()
                except Exception:
                    pass
                continue
        return False, "Could not start Bluetooth RFCOMM. Ensure Windows Bluetooth is turned ON."

    def stop(self) -> None:
        self._running = False
        with self._lock:
            if self._active_client is not None:
                try:
                    self._active_client.close()
                except Exception:
                    pass
                self._active_client = None
        if self._server_sock is not None:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None

    def _accept_loop(self) -> None:
        while self._running and self._server_sock is not None:
            try:
                client, addr = self._server_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            peer = str(addr[0]) if isinstance(addr, tuple) else str(addr)
            threading.Thread(
                target=self._handle_client,
                args=(client, peer),
                name=f"BTClient-{peer}",
                daemon=True,
            ).start()

    def _handle_client(self, client: socket.socket, peer: str) -> None:
        logger.info("Bluetooth incoming connection from %s", peer)
        authed = False
        buf = b""
        client.settimeout(0.6)
        try:
            while self._running:
                try:
                    chunk = client.recv(1024)
                except socket.timeout:
                    if authed:
                        # Push live slide status periodically
                        try:
                            st = self._get_status()
                            line = f"S {st.get('current', 0)} {st.get('total', 0)} {st.get('deck', '')}\n"
                            client.sendall(line.encode("utf-8"))
                        except OSError:
                            break
                    continue
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    raw_line, buf = buf.split(b"\n", 1)
                    line = raw_line.decode("utf-8", errors="ignore").strip()
                    if not line:
                        continue
                    if not authed:
                        if line.upper() == "PING":
                            host = socket.gethostname() or "ClapSlide PC"
                            client.sendall(f"OK CLAPSLIDE {host}\n".encode("utf-8"))
                            return
                        ok, msg = self._try_auth(client, peer, line)
                        client.sendall((msg + "\n").encode("utf-8"))
                        if not ok:
                            return
                        authed = True
                        st = self._get_status()
                        sline = f"S {st.get('current', 0)} {st.get('total', 0)} {st.get('deck', '')}\n"
                        client.sendall(sline.encode("utf-8"))
                    else:
                        self._process_command(line)
        except OSError:
            pass
        finally:
            with self._lock:
                if self._active_client is client:
                    self._active_client = None
                    self._connected_addr = ""
            try:
                client.close()
            except Exception:
                pass
            logger.info("Bluetooth client disconnected: %s", peer)

    def _try_auth(self, client: socket.socket, peer: str, line: str) -> tuple[bool, str]:
        parts = line.split()
        if not parts:
            return False, "ERR INVALID_HANDSHAKE"
        mode = parts[0]

        if mode in ("CONNECT", "AUTH_DIRECT"):
            ok = True
        elif mode == "AUTH_TOKEN" and len(parts) >= 2:
            ok = hmac.compare_digest(parts[1].strip(), self.token)
            if not ok:
                return False, "ERR INVALID_QR"
        else:
            return False, "ERR INVALID_HANDSHAKE"

        with self._lock:
            if self._active_client is not None and self._active_client is not client:
                try:
                    self._active_client.close()
                except Exception:
                    pass
            self._connected_addr = peer
            self._active_client = client
            logger.info("Bluetooth phone connected (%s): %s", mode, peer)
            return True, "OK CONNECTED"

    def _process_command(self, line: str) -> None:
        parts = line.split()
        if not parts:
            return
        cmd = parts[0]
        if cmd == "P" and len(parts) >= 4:
            try:
                x = float(parts[1])
                y = float(parts[2])
                active = parts[3] == "1"
                if self._on_laser:
                    self._on_laser(x, y, active)
            except Exception:
                pass
        elif cmd == "C" and len(parts) >= 2:
            action = parts[1]
            if action in ("next", "previous", "first", "blackout") or action.startswith("ptr:"):
                self._on_action(action)
