# -*- coding: utf-8 -*-
"""HydrogenNET oyun istemcisi: TCP üzerinden sunucuya bağlanır."""
from __future__ import annotations

import json
import socket
import threading
import time
from collections import deque

from hnet.logging_system import log

MAX_LINE_BUFFER = 262144


class GameClient:
    def __init__(self, name: str, client_id: str):
        self.name = name
        self.client_id = client_id
        self.sock: socket.socket | None = None
        self.host = ""
        self.port = 0
        self.connected = False
        self._closing = False
        self._send_lock = threading.Lock()
        self._lock = threading.RLock()
        self._reader: threading.Thread | None = None
        self.welcome: dict | None = None
        self.snapshot: dict | None = None
        self._events: deque = deque(maxlen=1000)
        self._connected_at = 0.0
        self.error_text = ""

    # ------------------------------------------------------------- bağlantı
    def connect(self, host: str, port: int, timeout: float = 2.5) -> None:
        self.host = str(host).strip()
        self.port = int(port)
        if not self.host:
            raise ValueError("Sunucu adresi boş olamaz")
        if not (1 <= self.port <= 65535):
            raise ValueError("Geçersiz port")
        sock = socket.create_connection((self.host, self.port), timeout=timeout)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        sock.settimeout(None)
        self.sock = sock
        self.connected = True
        self._closing = False
        self._connected_at = time.time()
        self._reader = threading.Thread(target=self._reader_loop, name="HNet-Client", daemon=True)
        self._reader.start()
        self.send_intent({"t": "hello", "name": self.name, "client_id": self.client_id,
                          "protocol": 1, "app": "PetSimulator"})
        log("INFO", f"HydrogenNET istemcisi bağlandı: {self.host}:{self.port} (oyuncu '{self.name}').")

    def _reader_loop(self) -> None:
        buf = b""
        reason = "Sunucu bağlantıyı kapattı."
        sock = self.sock
        try:
            while not self._closing and self.connected and sock is not None:
                try:
                    chunk = sock.recv(8192)
                except OSError as exc:
                    if not self._closing:
                        reason = f"Bağlantı hatası: {exc}"
                    break
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_LINE_BUFFER:
                    reason = "Sunucu mesajı çok büyük."
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        msg = json.loads(line.decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if isinstance(msg, dict):
                        self._handle(msg)
        finally:
            was_connected = self.connected
            self.connected = False
            if not self._closing and was_connected:
                self.error_text = reason
                with self._lock:
                    self._events.append({"t": "disconnected", "text": reason})
                log("WARNING", f"HydrogenNET istemcisi bağlantısı koptu ({self.host}:{self.port}): {reason}")

    def _handle(self, msg: dict) -> None:
        kind = msg.get("t")
        with self._lock:
            if kind == "snapshot":
                self.snapshot = msg
                return
            if kind == "welcome":
                self.welcome = msg
            self._events.append(msg)

    # ------------------------------------------------------------- gönderim
    def send_intent(self, obj: dict) -> bool:
        sock = self.sock
        if sock is None or not self.connected or self._closing:
            return False
        try:
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
            with self._send_lock:
                sock.sendall(raw)
            return True
        except OSError as exc:
            if self.connected:
                self.connected = False
                self.error_text = f"Gönderim hatası: {exc}"
                with self._lock:
                    self._events.append({"t": "disconnected", "text": self.error_text})
            return False

    # ------------------------------------------------------------- okuma
    def poll_events(self) -> list[dict]:
        with self._lock:
            out = list(self._events)
            self._events.clear()
        return out

    def get_snapshot(self) -> dict | None:
        with self._lock:
            return self.snapshot

    def elapsed(self) -> float:
        return time.time() - self._connected_at

    def close(self, send_bye: bool = True) -> None:
        if self._closing:
            return
        self._closing = True
        was_connected = self.connected
        if send_bye and was_connected and self.sock is not None:
            try:
                raw = json.dumps({"t": "bye"}).encode("utf-8") + b"\n"
                with self._send_lock:
                    self.sock.sendall(raw)
            except OSError:
                pass
        self.connected = False
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        if self._reader is not None:
            self._reader.join(timeout=0.4)
            self._reader = None
        if was_connected:
            log("INFO", f"HydrogenNET istemcisi bağlantıyı kapattı ({self.host}:{self.port}).")
