# -*- coding: utf-8 -*-
"""HydrogenNET - yönetici izni gerektirmeyen LAN katmanı.

Keşif (discovery) tamamen UDP broadcast + unicast yanıt ile çalışır:
  * Her istemci 47777/UDP portunu dinler ve periyodik olarak "query" yayınlar.
  * Dünya host'u aynı soketten periyodik "beacon" yayınlar ve gelen
    query'lere kendi adresinden unicast yanıt verir.
  * Oyun trafiği host üzerindeki yüksek numaralı (47800+) bir TCP portundan
    newline-delimited JSON ile akar.

Hiçbir adım yönetici yetkisi istemez; bağlantı noktaları 1024 üzerindedir.
"""
from __future__ import annotations

import json
import socket
import threading
import time
import uuid

from config import (
    HNET_BEACON_INTERVAL,
    HNET_DISCOVERY_PORT,
    HNET_HOST_TTL,
    HNET_NAME,
    HNET_PROTOCOL,
)
from hnet.logging_system import log

MAGIC = "PETSIM"


def local_ip() -> str:
    """Aktif LAN arayüzünün IP'si (paket gönderilmez)."""
    candidates: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                candidates.append(ip)
        finally:
            s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in candidates:
                candidates.append(ip)
    except OSError:
        pass
    return candidates[0] if candidates else "127.0.0.1"


def broadcast_targets() -> list[str]:
    """Beacon/query için yayın adresleri (genel broadcast + /24 + loopback)."""
    targets = ["255.255.255.255", "127.0.0.1"]
    ip = local_ip()
    parts = ip.split(".")
    if len(parts) == 4 and parts[0] != "127":
        targets.append(".".join(parts[:3] + ["255"]))
    out: list[str] = []
    for t in targets:
        if t not in out:
            out.append(t)
    return out


class LanDiscovery:
    """UDP tabanlı HydrogenNET keşif servisi (istemci + host aynı sınıf)."""

    def __init__(self, port: int = HNET_DISCOVERY_PORT):
        self.port = int(port)
        self.instance = uuid.uuid4().hex[:12]
        self.ip = local_ip()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._lock = threading.RLock()
        self._hosts: dict[str, dict] = {}
        self._hosting: dict | None = None
        self._last_query = 0.0
        self._last_beacon = 0.0
        self._warned_send = False

    # ------------------------------------------------------------- yaşam döngüsü
    def start(self) -> None:
        if self._running:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            pass
        try:
            sock.bind(("", self.port))
        except OSError as exc:
            log("WARNING", f"{HNET_NAME}: UDP {self.port} bağlanamadı ({exc}); geçici port kullanılacak.")
            sock.bind(("", 0))
        sock.settimeout(0.25)
        self._sock = sock
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="HNet-Discovery", daemon=True)
        self._thread.start()
        log("INFO", f"{HNET_NAME} keşif servisi başladı (UDP {self.port}, yerel IP {self.ip}, kimlik {self.instance}).")

    def stop(self) -> None:
        self._running = False
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=0.8)
            self._thread = None
        log("INFO", f"{HNET_NAME} keşif servisi durduruldu.")

    # ------------------------------------------------------------- host reklamı
    def set_hosting(self, info: dict | None) -> None:
        with self._lock:
            self._hosting = dict(info) if info else None
            self._last_beacon = 0.0
        if info:
            log("INFO", f"{HNET_NAME}: '{info.get('world', '?')}' dünyası LAN'a ilan ediliyor (TCP {info.get('port')}).")

    def update_hosting(self, **changes) -> None:
        with self._lock:
            if self._hosting is not None:
                self._hosting.update(changes)

    def clear_hosting(self) -> None:
        with self._lock:
            was = self._hosting is not None
            self._hosting = None
        if was:
            log("INFO", f"{HNET_NAME}: LAN ilanı kaldırıldı.")

    def refresh(self) -> None:
        """Keşif sorgusunu beklemeden yayınlar."""
        self._send({"hnet": HNET_NAME, "magic": MAGIC, "v": HNET_PROTOCOL, "type": "query",
                    "instance": self.instance})
        self._last_query = time.time()

    # ------------------------------------------------------------- sorgular
    def active_hosts(self, now: float | None = None) -> list[dict]:
        now = time.time() if now is None else now
        with self._lock:
            out = []
            for host in self._hosts.values():
                age = now - host.get("last_seen", 0.0)
                if age <= HNET_HOST_TTL:
                    item = dict(host)
                    item["age"] = age
                    out.append(item)
        out.sort(key=lambda h: (str(h.get("world", "")).lower(), str(h.get("ip", ""))))
        return out

    # ------------------------------------------------------------- iç döngü
    def _loop(self) -> None:
        while self._running:
            now = time.time()
            if now - self._last_query >= 1.5:
                self._send({"hnet": HNET_NAME, "magic": MAGIC, "v": HNET_PROTOCOL,
                            "type": "query", "instance": self.instance})
                self._last_query = now
            hosting = self._hosting
            if hosting is not None and now - self._last_beacon >= HNET_BEACON_INTERVAL:
                self._send(self._packet("beacon", hosting))
                self._last_beacon = now
            sock = self._sock
            if sock is None:
                break
            try:
                data, addr = sock.recvfrom(8192)
            except socket.timeout:
                continue
            except OSError:
                if not self._running:
                    break
                continue
            self._handle(data, addr)

    def _packet(self, kind: str, info: dict) -> dict:
        pkt = dict(info)
        pkt.update({"hnet": HNET_NAME, "magic": MAGIC, "v": HNET_PROTOCOL,
                    "type": kind, "instance": info.get("instance", self.instance),
                    "ip": info.get("ip", self.ip)})
        return pkt

    def _handle(self, data: bytes, addr: tuple) -> None:
        try:
            msg = json.loads(data.decode("utf-8", "replace"))
        except (ValueError, UnicodeDecodeError):
            return
        if not isinstance(msg, dict) or msg.get("magic") != MAGIC:
            return
        if msg.get("v") != HNET_PROTOCOL:
            return
        kind = msg.get("type")
        if kind == "query":
            with self._lock:
                hosting = dict(self._hosting) if self._hosting else None
            if hosting is not None:
                pkt = self._packet("beacon", hosting)
                sock = self._sock
                if sock is not None:
                    try:
                        sock.sendto(json.dumps(pkt, ensure_ascii=False).encode("utf-8"), addr)
                    except OSError:
                        pass
            return
        if kind != "beacon":
            return
        inst = str(msg.get("instance", ""))
        if not inst or inst == self.instance:
            return
        try:
            port = int(msg.get("port", 0))
        except (TypeError, ValueError):
            return
        if port <= 0 or port > 65535:
            return
        world = str(msg.get("world", "Dünya"))[:48]
        host = {
            "instance": inst,
            "world": world,
            "world_id": str(msg.get("world_id", "")),
            "host_name": str(msg.get("host_name", ""))[:24],
            "port": port,
            "players": int(msg.get("players", 0) or 0),
            "max_players": int(msg.get("max_players", 8) or 8),
            "ip": addr[0],
            "last_seen": time.time(),
        }
        with self._lock:
            known = self._hosts.get(inst)
            self._hosts[inst] = host
            # Süresi dolmuş kayıtları temizle
            cutoff = time.time() - HNET_HOST_TTL
            for key in [k for k, v in self._hosts.items() if v.get("last_seen", 0) < cutoff]:
                self._hosts.pop(key, None)
        if known is None:
            log("INFO", f"{HNET_NAME}: LAN dünyası bulundu -> '{world}' @ {host['ip']}:{port} "
                        f"({host['players']}/{host['max_players']} oyuncu)")

    def _send(self, payload: dict) -> None:
        sock = self._sock
        if sock is None:
            return
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        for target in broadcast_targets():
            try:
                sock.sendto(raw, (target, self.port))
            except OSError as exc:
                if not self._warned_send:
                    self._warned_send = True
                    log("DEBUG", f"{HNET_NAME}: yayın gönderilemedi ({target}:{self.port}) -> {exc}")
