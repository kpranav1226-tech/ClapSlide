"""Tests for Bluetooth RFCOMM direct connect and QR direct connect (no password)."""
from __future__ import annotations

from unittest.mock import MagicMock

from clapslide.bt_server import BluetoothRemoteServer


def test_bt_direct_and_qr_connect_no_password():
    actions: list[str] = []
    srv = BluetoothRemoteServer(
        on_action=actions.append,
        get_status=lambda: {"current": 3, "total": 12, "deck": "demo.pptx"},
    )
    srv.mac = "F0:68:E3:8B:43:B7"
    srv.channel = 4

    c1 = MagicMock()
    c2 = MagicMock()

    # Invalid QR token -> rejected
    ok, msg = srv._try_auth(c1, "40:DE:24:1E:1E:56", "AUTH_TOKEN wrong_tok")
    assert ok is False
    assert "INVALID_QR" in msg

    # Option 1: QR Direct Connect (no password)
    ok, msg = srv._try_auth(c1, "40:DE:24:1E:1E:56", f"AUTH_TOKEN {srv.token}")
    assert ok is True
    assert msg == "OK CONNECTED"
    assert srv.is_connected is True

    # Pointer style command works
    srv._process_command("C ptr:Comet")
    assert actions == ["ptr:Comet"]

    # Option 2: Direct Bluetooth Connect (no QR, no password)
    ok2, msg2 = srv._try_auth(c2, "AA:BB:CC:DD:EE:FF", "CONNECT")
    assert ok2 is True
    assert msg2 == "OK CONNECTED"
    assert srv.connected_device == "AA:BB:CC:DD:EE:FF"

    # Rotate disconnects active client and clears state
    srv.rotate_credentials()
    assert srv.is_connected is False

    # PING probe returns OK CLAPSLIDE <host> without marking connected
    probe = MagicMock()
    probe.recv.side_effect = [b"PING\n", b""]
    srv._running = True
    srv._handle_client(probe, "11:22:33:44:55:66")
    srv._running = False
    sent = probe.sendall.call_args[0][0].decode("utf-8")
    assert sent.startswith("OK CLAPSLIDE ")
    assert srv.is_connected is False

