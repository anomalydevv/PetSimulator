# -*- coding: utf-8 -*-
"""PetSimulator yetkili oyun sunucusu (host tarafında çalışır).

Sunucu tüm ekonomi, altın, yumurta, pet ve kimlik kararlarını verir.
İstemciler yalnızca niyet gönderir (hareket, kazma, yumurta, pet takma);
hiçbir istemci mesajına güvenilerek altın/pet verilmez.
"""
from __future__ import annotations

import json
import math
import queue
import random
import socket
import threading
import time

from config import (
    AUTOSAVE_SECONDS,
    CLICK_BASE,
    EGG_COST,
    HNET_TCP_PORT,
    HNET_TCP_PORT_TRIES,
    MAX_EQUIPPED,
    MAX_PLAYERS,
    MINE_COOLDOWN,
    MINE_REACH,
    PET_ATTACK_INTERVAL,
    RESPAWN_SECONDS,
    SKATEBOARD_BOOST_SPEED,
    SKATEBOARD_COST,
    SNAPSHOT_HZ,
)
from game import economy, layout
from game.world_store import sanitize_name
from hnet.logging_system import log

MAX_LINE_BUFFER = 262144
MAX_INBOX_PER_UPDATE = 400

CENTER_ACHIEVEMENT_ID = "buz_merkez_yigini"
CENTER_ACHIEVEMENT_NAME = "Buz Dünyası'nın Kalbi"


class ClientConn:
    __slots__ = ("id", "sock", "addr", "ip", "send_lock", "pid", "alive", "name", "disconnect_queued")

    def __init__(self, cid: int, sock: socket.socket, addr):
        self.id = cid
        self.sock = sock
        self.addr = addr
        self.ip = str(addr[0]) if addr else "0.0.0.0"
        self.send_lock = threading.Lock()
        self.pid: str | None = None
        self.alive = True
        self.name = ""
        self.disconnect_queued = False


class GameServer:
    def __init__(self, store, world_id: str, discovery=None, host_name: str = ""):
        self.store = store
        self.world_id = world_id
        self.discovery = discovery
        self.host_name = sanitize_name(host_name, "Host", 16)
        world = store.load_world(world_id)
        if world is None:
            raise FileNotFoundError(f"Dünya bulunamadı: {world_id}")
        self.world = world
        self.world_name = str(world.get("name", "Dünya"))
        self.seed = int(world.get("seed", 1) or 1)
        self.lock = threading.RLock()
        self._inbox: queue.Queue = queue.Queue()
        self._clients: dict[int, ClientConn] = {}
        self._players: dict[str, dict] = {}
        self._next_conn = 1
        self._next_pid = 1
        self._next_trade_id = 1
        self._trades: dict[str, dict] = {}
        self._seq = 0
        self._listener: socket.socket | None = None
        self._accept_thread: threading.Thread | None = None
        self.port = 0
        self.running = False
        self.started_at = time.time()
        self._last_snapshot = 0.0
        self._last_autosave = 0.0
        self._dirty = True
        self._last_roster_count = -1
        self._rng_game = random.Random()
        self._rng_respawn = random.Random(int(self.seed) * 2654435761 + 97)

        now = time.time()
        normalized = layout.normalize_saved_gold(world.get("gold"), self.seed)
        self._nodes: dict[str, dict] = {}
        for item in normalized:
            node = dict(item)
            node["active"] = int(item.get("amount", 0)) > 0
            delay = layout.CENTER_RESPAWN_SECONDS if node.get("fixed") else RESPAWN_SECONDS
            node["respawn_at"] = None if node["active"] else now + delay
            self._nodes[node["id"]] = node
        # Kapılar dünya-geneli DEĞİL, oyuncu başına açılır (bkz. _gate_flags).
        # Eski kayıtlardaki dünya-geneli bayraklar yok sayılır.

    # ------------------------------------------------------------- başlat / durdur
    def start(self, preferred_port: int = HNET_TCP_PORT, tries: int = HNET_TCP_PORT_TRIES) -> int:
        listener = None
        last_exc: OSError | None = None
        candidates = list(range(preferred_port, preferred_port + tries)) + [0]
        for port in candidates:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                sock.bind(("", port))
                sock.listen(16)
                listener = sock
                self.port = sock.getsockname()[1]
                break
            except OSError as exc:
                last_exc = exc
                try:
                    sock.close()
                except OSError:
                    pass
        if listener is None:
            raise OSError(f"TCP portu açılamadı: {last_exc}")
        self._listener = listener
        self.running = True
        self._accept_thread = threading.Thread(target=self._accept_loop, name="HNet-Accept", daemon=True)
        self._accept_thread.start()
        log("INFO", f"HydrogenNET sunucusu açıldı: '{self.world_name}' TCP {self.port} "
                    f"(dünya {self.world_id}, tohum {self.seed}).")
        if self.discovery is not None:
            self.discovery.set_hosting(self._hosting_info())
        self._persist(force=True)
        return self.port

    def stop(self) -> None:
        if not self.running and self._listener is None:
            return
        self.running = False
        self._persist(force=True)
        if self.discovery is not None:
            self.discovery.clear_hosting()
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.close()
            except OSError:
                pass
        with self.lock:
            conns = list(self._clients.values())
        for conn in conns:
            self._close_conn(conn, notify=True)
        if self._accept_thread is not None:
            self._accept_thread.join(timeout=0.8)
            self._accept_thread = None
        log("INFO", f"HydrogenNET sunucusu durduruldu: '{self.world_name}'.")

    def _hosting_info(self) -> dict:
        disc = self.discovery
        return {
            "instance": disc.instance if disc is not None else "",
            "ip": disc.ip if disc is not None else "127.0.0.1",
            "world": self.world_name,
            "world_id": self.world_id,
            "host_name": self.host_name,
            "port": self.port,
            "players": len(self._players),
            "max_players": MAX_PLAYERS,
        }

    # ------------------------------------------------------------- ağ kabul / okuma
    def _accept_loop(self) -> None:
        while self.running:
            listener = self._listener
            if listener is None:
                break
            try:
                sock, addr = listener.accept()
            except OSError:
                if not self.running:
                    break
                time.sleep(0.05)
                continue
            try:
                sock.settimeout(None)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            with self.lock:
                cid = self._next_conn
                self._next_conn += 1
                conn = ClientConn(cid, sock, addr)
                self._clients[cid] = conn
            log("DEBUG", f"TCP bağlantısı kabul edildi: {conn.ip}:{addr[1] if addr else 0} (bağlantı {cid}).")
            threading.Thread(target=self._reader_loop, args=(conn,), name=f"HNet-Read-{cid}", daemon=True).start()

    def _reader_loop(self, conn: ClientConn) -> None:
        buf = b""
        reason = "Bağlantı kapandı."
        try:
            while conn.alive and self.running:
                try:
                    chunk = conn.sock.recv(4096)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_LINE_BUFFER:
                    reason = "Mesaj tamponu sınırı aşıldı."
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
                        self._inbox.put(("msg", conn.id, msg))
        finally:
            if not conn.disconnect_queued:
                conn.disconnect_queued = True
                self._inbox.put(("disconnect", conn.id, reason))

    def _send(self, conn: ClientConn, obj: dict) -> bool:
        if not conn.alive:
            return False
        try:
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
            with conn.send_lock:
                conn.sock.sendall(raw)
            return True
        except OSError:
            conn.alive = False
            if not conn.disconnect_queued:
                conn.disconnect_queued = True
                self._inbox.put(("disconnect", conn.id, "Gönderim hatası."))
            return False

    def _broadcast(self, obj: dict, exclude_conn: int | None = None) -> None:
        with self.lock:
            conns = [c for c in self._clients.values() if c.pid is not None and c.id != exclude_conn]
        for conn in conns:
            self._send(conn, obj)

    def _close_conn(self, conn: ClientConn, notify: bool = False) -> None:
        if notify and conn.alive:
            try:
                self._send(conn, {"t": "error", "code": "closed", "text": "Sunucu kapatıldı."})
            except Exception:
                pass
        conn.alive = False
        try:
            conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            conn.sock.close()
        except OSError:
            pass

    # ------------------------------------------------------------- güncelleme döngüsü
    def update(self, dt: float | None = None) -> None:
        if not self.running:
            return
        now = time.time()
        processed = 0
        while processed < MAX_INBOX_PER_UPDATE:
            try:
                kind, cid, payload = self._inbox.get_nowait()
            except queue.Empty:
                break
            processed += 1
            if kind == "msg":
                with self.lock:
                    conn = self._clients.get(cid)
                if conn is not None and conn.alive:
                    self._handle_message(conn, payload, now)
            elif kind == "disconnect":
                with self.lock:
                    conn = self._clients.pop(cid, None)
                if conn is not None:
                    self._on_disconnect(conn, str(payload))
        if not self.running:
            return
        if self._process_respawns(now):
            self._dirty = True
        if self._process_pet_attacks(now):
            self._dirty = True
        self._process_trades(now)
        roster = len(self._players)
        if roster != self._last_roster_count:
            self._last_roster_count = roster
            if self.discovery is not None:
                self.discovery.update_hosting(players=roster)
        if self._players and now - self._last_snapshot >= 1.0 / SNAPSHOT_HZ:
            self._last_snapshot = now
            snap = self._build_snapshot(now)
            self._broadcast(snap)
        if self._dirty and now - self._last_autosave >= AUTOSAVE_SECONDS:
            self._persist(force=False)

    # ------------------------------------------------------------- mesaj işleme
    def _handle_message(self, conn: ClientConn, msg: dict, now: float) -> None:
        kind = msg.get("t")
        if kind == "hello":
            self._on_hello(conn, msg, now)
            return
        with self.lock:
            player = self._players.get(conn.pid) if conn.pid else None
        if player is None:
            return
        if kind == "move":
            self._on_move(player, msg, now)
        elif kind == "mine":
            self._on_mine(player, msg, now)
        elif kind == "buy_egg":
            self._on_buy_egg(player, msg, now)
        elif kind == "equip":
            self._on_equip(player, msg, now)
        elif kind == "equip_strongest":
            self._on_equip_strongest(player, now)
        elif kind == "trade_request":
            self._on_trade_request(player, msg, now)
        elif kind == "trade_accept":
            self._on_trade_accept(player, msg, now)
        elif kind == "trade_cancel":
            self._on_trade_cancel(player, msg, now)
        elif kind == "trade_offer":
            self._on_trade_offer(player, msg, now)
        elif kind == "trade_gold":
            self._on_trade_gold(player, msg, now)
        elif kind == "trade_ready":
            self._on_trade_ready(player, msg, now)
        elif kind == "unequip":
            self._on_unequip(player, msg, now)
        elif kind == "sell":
            self._on_sell(player, msg, now)
        elif kind == "unlock_gate":
            self._on_unlock_gate(player, now)
        elif kind == "unlock_ice_gate":
            self._on_unlock_ice_gate(player, now)
        elif kind == "unlock_digital_gate":
            self._on_unlock_digital_gate(player, now)
        elif kind == "buy_slot":
            self._on_buy_slot(player, now)
        elif kind == "skateboard":
            self._on_skateboard(player, now)
        elif kind == "bye":
            try:
                conn.sock.close()
            except OSError:
                pass

    def _on_hello(self, conn: ClientConn, msg: dict, now: float) -> None:
        if conn.pid is not None:
            return
        requested = sanitize_name(msg.get("name"), "Oyuncu", 16)
        with self.lock:
            if len(self._players) >= MAX_PLAYERS:
                self._send(conn, {"t": "error", "code": "full",
                                  "text": f"Dünya dolu ({MAX_PLAYERS} oyuncu)."})
                self._close_conn(conn)
                return
            try:
                ident = self.store.resolve_identity(
                    self.world_id, conn.ip, requested,
                    client_id=str(msg.get("client_id") or ""))
            except Exception as exc:
                log("ERROR", f"Kimlik çözümlenemedi ({conn.ip}): {exc}")
                self._send(conn, {"t": "error", "code": "no_world", "text": "Dünya artık mevcut değil."})
                self._close_conn(conn)
                return
            # Aynı istemci kimliğiyle ikinci aktif bağlantı aynı kaydı ezerdi; reddet
            save_key = str(ident.get("save_key") or conn.ip)
            if any(str(p.get("save_key")) == save_key for p in self._players.values()):
                self._send(conn, {"t": "error", "code": "duplicate",
                                  "text": "Bu istemci kimliği (oyun kopyası) zaten oyunda. "
                                          "Diğer pencere/oyuncu çıkış yapmalı veya kendi kopyanızla girmelisiniz."})
                self._close_conn(conn)
                log("WARNING", f"Yinelenen istemci kimliği reddedildi ({conn.ip}, anahtar {save_key}).")
                return
            pid = f"p{self._next_pid:03d}"
            self._next_pid += 1
            slot = len(self._players)
            angle = slot * 2.39996
            offset_r = 0.0 if slot == 0 else 1.3 + 0.3 * (slot % 3)
            x = layout.SPAWN_X + math.cos(angle) * offset_r
            z = layout.SPAWN_Z + math.sin(angle) * 0.8
            x, z = layout.resolve_player_position(
                x, z, bool(ident.get("gate_unlocked", False)),
                bool(ident.get("ice_gate_unlocked", False)), bool(ident.get("digital_gate_unlocked", False)))
            player = {
                "id": pid, "conn_id": conn.id, "ip": conn.ip,
                "name": ident["name"], "returning": ident["returning"],
                "gold": int(ident["gold"]), "pets": [dict(p) for p in ident["pets"]],
                "equipped": list(ident["equipped"]), "next_pet_id": int(ident["next_pet_id"]),
                "pet_slot_bonus": int(ident.get("pet_slot_bonus", 0) or 0),
                "save_key": str(ident.get("save_key") or conn.ip),
                "client_id": str(ident.get("client_id") or ""),
                "achievements": list(ident.get("achievements") or []),
                "gate_unlocked": bool(ident.get("gate_unlocked", False)),
                "ice_gate_unlocked": bool(ident.get("ice_gate_unlocked", False)),
                "digital_gate_unlocked": bool(ident.get("digital_gate_unlocked", False)),
                "has_skateboard": bool(ident.get("has_skateboard", False)),
                "skate_equipped": bool(ident.get("skate_equipped", False)),
                "color": int(ident["color"]) % 4,
                "x": x, "y": layout.ground_height(x, z), "z": z, "yaw": layout.SPAWN_YAW,
                "moving": False, "last_move": now, "last_mine": 0.0, "joined": now,
                "target": None, "pet_next": 0.0,
            }
            self._players[pid] = player
            conn.pid = pid
            conn.name = ident["name"]
            if pid == "p001":
                self.host_name = ident["name"]
                if self.discovery is not None:
                    self.discovery.update_hosting(host_name=self.host_name)
            self._dirty = True
        welcome = {
            "t": "welcome", "protocol": 1, "player_id": pid, "name": ident["name"],
            "returning": bool(ident["returning"]), "color": int(ident["color"]) % 4,
            "world": {"id": self.world_id, "name": self.world_name, "seed": self.seed},
                "config": {
                "click_base": CLICK_BASE, "egg_cost": EGG_COST, "max_equipped": MAX_EQUIPPED,
                "max_players": MAX_PLAYERS, "respawn_seconds": RESPAWN_SECONDS,
                "pet_attack_interval": PET_ATTACK_INTERVAL,
                "gate_cost": layout.GATE_COST,
                "ice_gate_cost": layout.ICE_GATE_COST,
                "digital_gate_cost": layout.DIGI_GATE_COST,
                "pet_slot_base_cost": 50_000,
                "pet_slot_cost_step": 25_000,
                "skateboard_cost": SKATEBOARD_COST,
                "crates": economy.crate_infos(),
                "egg_odds": economy.egg_odds(),
                "pets": {k: {kk: vv for kk, vv in v.items() if kk != "palette"} for k, v in economy.PETS.items()},
                "lobby": {"x": layout.LOBBY_X, "z": layout.LOBBY_Z, "y": layout.LOBBY_Y,
                          "radius": layout.LOBBY_RADIUS, "egg_x": layout.EGG_STATION_X,
                          "egg_z": layout.EGG_STATION_Z, "egg_radius": layout.EGG_INTERACT_RADIUS},
            },
        }
        self._send(conn, welcome)
        self._send(conn, self._build_snapshot(now))
        self._broadcast({"t": "toast", "kind": "join", "text": f"{ident['name']} dünyaya katıldı."},
                        exclude_conn=conn.id)
        log("INFO", f"Oyuncu katıldı: '{ident['name']}' ({conn.ip}) -> {pid} | "
                    f"{'kayıtlı IP, isim korundu' if ident['returning'] else 'yeni oyuncu kaydı'} | "
                    f"altın={ident['gold']} pet={len(ident['pets'])}.")

    def _on_move(self, player: dict, msg: dict, now: float) -> None:
        try:
            nx = float(msg.get("x"))
            nz = float(msg.get("z"))
            yaw = float(msg.get("yaw", player["yaw"]))
        except (TypeError, ValueError):
            return
        if not (math.isfinite(nx) and math.isfinite(nz) and math.isfinite(yaw)):
            return
        nx, nz = layout.resolve_player_position(nx, nz, *self._gate_flags(player))
        dt = max(0.02, min(0.5, now - player.get("last_move", now)))
        # Kaykayla hızlı kayılır ama uçulmaz; hız sınırı kaykaylıyken daha yüksektir
        base_speed = SKATEBOARD_BOOST_SPEED if player.get("skate_equipped") else 10.5
        allowed = base_speed * dt + 0.9
        dx, dz = nx - player["x"], nz - player["z"]
        dist = math.hypot(dx, dz)
        if dist > allowed and dist > 1e-6:
            # Hız sınırı: hedefe doğru yalnızca izin verilen kadar ilerle
            nx, nz = layout.resolve_player_position(player["x"] + dx / dist * allowed,
                                                     player["z"] + dz / dist * allowed,
                                                     *self._gate_flags(player))
            moved = allowed
        else:
            moved = dist
        player["x"], player["z"] = nx, nz
        player["y"] = layout.ground_height(nx, nz)
        player["yaw"] = yaw % 360.0
        player["moving"] = bool(msg.get("moving", moved > 0.005))
        player["last_move"] = now

    @staticmethod
    def _player_limit(player: dict) -> int:
        return economy.slot_limit(player.get("pet_slot_bonus", 0))

    @staticmethod
    def _gate_flags(player: dict) -> tuple[bool, bool, bool]:
        """Oyuncunun kendi kapı durumları: (orman, buz, dijital)."""
        return (bool(player.get("gate_unlocked", False)),
                bool(player.get("ice_gate_unlocked", False)),
                bool(player.get("digital_gate_unlocked", False)))

    def _deplete_node(self, node: dict, player: dict, now: float) -> dict | None:
        """Düğümü tüketilmiş işaretler; merkez yığınıysa başarımı döndürür."""
        node["amount"] = 0
        node["active"] = False
        delay = layout.CENTER_RESPAWN_SECONDS if node.get("fixed") else RESPAWN_SECONDS
        node["respawn_at"] = now + delay
        self._dirty = True
        if node.get("id") == layout.CENTER_NODE_ID:
            owned = player.setdefault("achievements", [])
            if CENTER_ACHIEVEMENT_ID not in owned:
                owned.append(CENTER_ACHIEVEMENT_ID)
                return {
                    "t": "achievement", "id": CENTER_ACHIEVEMENT_ID,
                    "name": CENTER_ACHIEVEMENT_NAME,
                    "text": f"Başarım kazanıldı: {CENTER_ACHIEVEMENT_NAME}! "
                            f"Buz dünyasının merkez yığınını bitirdin.",
                    "x": node.get("x"), "z": node.get("z"),
                    "achievements": list(owned),
                }
        return None

    def _on_mine(self, player: dict, msg: dict, now: float) -> None:
        if now - player.get("last_mine", 0.0) < MINE_COOLDOWN:
            return
        node_id = str(msg.get("node", ""))
        with self.lock:
            node = self._nodes.get(node_id)
            if node is None or not node.get("active") or int(node.get("amount", 0)) <= 0:
                return
            dist = math.hypot(player["x"] - float(node["x"]), player["z"] - float(node["z"]))
            if dist > MINE_REACH + 0.9:
                self._send_to_player(player, {"t": "mine_fail", "code": "far",
                                              "text": "Altın yığınına biraz daha yaklaş."})
                player["last_mine"] = now
                return
            gain_full = economy.click_gain(player["pets"], player["equipped"], self._player_limit(player))
            applied = min(int(gain_full), int(node["amount"]))
            node["amount"] = int(node["amount"]) - applied
            player["gold"] = int(player["gold"]) + applied
            player["last_mine"] = now
            depleted = node["amount"] <= 0
            achievement = None
            if depleted:
                achievement = self._deplete_node(node, player, now)
                player["target"] = None
                player["pet_next"] = 0.0
            else:
                # Tıklanan altın, takılı petlerin otomatik saldırı hedefi olur.
                if player.get("target") != node_id:
                    player["target"] = node_id
                    player["pet_next"] = now + PET_ATTACK_INTERVAL
            self._dirty = True
            respawn_delay = (layout.CENTER_RESPAWN_SECONDS if node.get("fixed") else RESPAWN_SECONDS) if depleted else 0
            result = {
                "t": "mine_ok", "node": node_id, "amount": applied, "gain": gain_full,
                "remaining": node["amount"], "gold": player["gold"], "depleted": depleted,
                "respawn": respawn_delay, "x": node["x"], "z": node["z"],
                "name": node["name"], "target": player.get("target"),
            }
        self._send_to_player(player, result)
        if achievement is not None:
            self._send_to_player(player, achievement)
            log("INFO", f"Başarım: '{player['name']}' {CENTER_ACHIEVEMENT_NAME} başarımını kazandı.")
        if depleted:
            log("INFO", f"Altın tükendi: {node['name']} ({node_id}) -> '{player['name']}' tarafından; "
                        f"{respawn_delay:.0f} sn sonra yeniden çıkacak.")

    def _process_pet_attacks(self, now: float) -> bool:
        """Takılı petler, oyuncunun tıkladığı altına 0.7 sn'de bir birlikte vurur.

        Oyuncu altından uzaklaşırsa hedef temizlenir; petler saldırıyı bırakıp
        oyuncuyu takip etmeye devam eder.
        """
        changed = False
        deliveries: list[tuple[dict, dict]] = []
        depleted_logs: list[str] = []
        with self.lock:
            for player in self._players.values():
                target = player.get("target")
                if not target:
                    continue
                node = self._nodes.get(str(target))
                if node is None or not node.get("active") or int(node.get("amount", 0)) <= 0:
                    player["target"] = None
                    player["pet_next"] = 0.0
                    continue
                dist = math.hypot(player["x"] - float(node["x"]), player["z"] - float(node["z"]))
                if dist > MINE_REACH + 0.9:
                    player["target"] = None
                    player["pet_next"] = 0.0
                    continue
                equipped = list(player.get("equipped") or [])[:self._player_limit(player)]
                if not equipped:
                    continue
                if now < float(player.get("pet_next", 0.0)):
                    continue
                total = economy.equipped_bonus(player["pets"], equipped, self._player_limit(player))
                if total <= 0:
                    continue
                applied = min(int(total), int(node["amount"]))
                if applied <= 0:
                    continue
                node["amount"] = int(node["amount"]) - applied
                player["gold"] = int(player["gold"]) + applied
                player["pet_next"] = now + PET_ATTACK_INTERVAL
                changed = True
                depleted = node["amount"] <= 0
                achievement = None
                respawn_delay = 0
                if depleted:
                    achievement = self._deplete_node(node, player, now)
                    respawn_delay = layout.CENTER_RESPAWN_SECONDS if node.get("fixed") else RESPAWN_SECONDS
                    player["target"] = None
                    player["pet_next"] = 0.0
                    depleted_logs.append(
                        f"Altın tükeniyor: {node['name']} ({node['id']}) -> '{player['name']}' petleri; "
                        f"yeniden çıkış {respawn_delay:.0f} sn.")
                deliveries.append((player, {
                    "t": "pet_hit", "node": node["id"], "amount": applied, "total": total,
                    "gold": player["gold"], "remaining": node["amount"], "depleted": depleted,
                    "respawn": respawn_delay, "x": node["x"], "z": node["z"],
                    "name": node["name"], "pet_count": len(equipped),
                }))
                if achievement is not None:
                    deliveries.append((player, achievement))
        for player, event in deliveries:
            self._send_to_player(player, event)
        for line in depleted_logs:
            log("INFO", line)
        return changed

    def _on_buy_egg(self, player: dict, msg: dict, now: float) -> None:
        crate_id = str(msg.get("crate") or "standart")
        if crate_id not in economy.CRATES:
            crate_id = "standart"
        try:
            count = int(msg.get("count", 1) or 1)
        except (TypeError, ValueError):
            count = 1
        count = max(1, min(3, count))
        crate = economy.CRATES[crate_id]
        cost = int(crate["cost"])
        total_cost = cost * count
        results: list[tuple[dict, str]] = []
        with self.lock:
            if not layout.near_egg_crate(player["x"], player["z"], crate_id, layout.EGG_CRATE_REACH + 1.0):
                self._send_to_player(player, {"t": "action_err", "action": "buy_egg", "code": "far",
                                              "text": f"{crate['name']} için kasanın yanına yaklaş."})
                return
            if int(player["gold"]) < total_cost:
                self._send_to_player(player, {"t": "action_err", "action": "buy_egg", "code": "poor",
                                              "text": f"Yetersiz altın. {crate['name']} için {cost} altın gerekli."})
                return
            for _ in range(count):
                player["gold"] = int(player["gold"]) - cost
                roll = economy.roll_egg(crate_id, self._rng_game)
                pet = economy.make_pet(roll["pet_id"], int(player["next_pet_id"]))
                player["next_pet_id"] = int(player["next_pet_id"]) + 1
                player["pets"].append(pet)
                limit = self._player_limit(player)
                auto = len(player["equipped"]) < limit
                if auto:
                    player["equipped"].append(pet["uid"])
                result = {
                    "t": "egg_result", "pet": dict(pet), "name": pet["name"], "rarity": pet["rarity"],
                    "rarity_name": roll["rarity_name"], "bonus": pet["bonus"], "auto_equipped": auto,
                    "equipped": list(player["equipped"]), "gold": player["gold"],
                    "crate": crate_id, "crate_name": crate["name"], "cost": cost,
                    "pet_slots": limit,
                    "total_pets": len(player["pets"]),
                    "click_gain": economy.click_gain(player["pets"], player["equipped"], limit),
                }
                line = (f"Yumurta açıldı ({crate['name']}): '{player['name']}' -> {pet['name']} "
                        f"[{roll['rarity_name']}, +{pet['bonus']}] | kalan altın={player['gold']} | "
                        f"{'otomatik takıldı' if auto else 'envantere eklendi'}.")
                results.append((result, line))
            self._dirty = True
        for result, line in results:
            self._send_to_player(player, result)
            log("INFO", line)

    def _on_unlock_gate(self, player: dict, now: float) -> None:
        with self.lock:
            if player.get("gate_unlocked"):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_gate", "code": "open",
                                              "text": "Geçit zaten açık."})
                return
            if not layout.near_gate(player["x"], player["z"]):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_gate", "code": "far",
                                              "text": "Geçide biraz daha yaklaş."})
                return
            if int(player["gold"]) < layout.GATE_COST:
                need = f"{layout.GATE_COST // 1000}K"
                self._send_to_player(player, {"t": "action_err", "action": "unlock_gate", "code": "poor",
                                              "text": f"Yetersiz altın. Geçit için {need} altın gerekli."})
                return
            player["gold"] = int(player["gold"]) - layout.GATE_COST
            player["gate_unlocked"] = True
            self._dirty = True
            result = {"t": "gate_unlocked", "ok": True, "gold": int(player["gold"]), "cost": layout.GATE_COST}
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        self._broadcast({"t": "toast", "kind": "ok",
                         "text": f"{name} kendi orman geçidini açtı!"})
        log("INFO", f"Geçit açıldı: '{name}' {layout.GATE_COST} altın ödedi; orman bölgesi yalnızca kendisine erişilebilir.")

    def _on_unlock_ice_gate(self, player: dict, now: float) -> None:
        with self.lock:
            if player.get("ice_gate_unlocked"):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_ice_gate", "code": "open",
                                              "text": "Buz geçidi zaten açık."})
                return
            if not player.get("gate_unlocked"):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_ice_gate", "code": "locked",
                                              "text": "Önce kendi orman geçidini aç."})
                return
            if not layout.near_ice_gate(player["x"], player["z"]):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_ice_gate", "code": "far",
                                              "text": "Buz geçidine biraz daha yaklaş."})
                return
            if int(player["gold"]) < layout.ICE_GATE_COST:
                need = f"{layout.ICE_GATE_COST // 1000}K"
                self._send_to_player(player, {"t": "action_err", "action": "unlock_ice_gate", "code": "poor",
                                              "text": f"Yetersiz altın. Buz geçidi için {need} altın gerekli."})
                return
            player["gold"] = int(player["gold"]) - layout.ICE_GATE_COST
            player["ice_gate_unlocked"] = True
            self._dirty = True
            result = {"t": "ice_gate_unlocked", "ok": True, "gold": int(player["gold"]),
                      "cost": layout.ICE_GATE_COST}
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        self._broadcast({"t": "toast", "kind": "ok",
                         "text": f"{name} kendi buz geçidini açtı!"})
        log("INFO", f"Buz geçidi açıldı: '{name}' {layout.ICE_GATE_COST} altın ödedi; buz bölgesi yalnızca kendisine erişilebilir.")

    def _on_unlock_digital_gate(self, player: dict, now: float) -> None:
        with self.lock:
            if player.get("digital_gate_unlocked"):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_digital_gate", "code": "open",
                                              "text": "Dijital geçit zaten açık."})
                return
            if not player.get("ice_gate_unlocked"):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_digital_gate", "code": "locked",
                                              "text": "Önce kendi buz geçidini aç."})
                return
            if not layout.near_digital_gate(player["x"], player["z"]):
                self._send_to_player(player, {"t": "action_err", "action": "unlock_digital_gate", "code": "far",
                                              "text": "Dijital geçide biraz daha yaklaş."})
                return
            if int(player["gold"]) < layout.DIGI_GATE_COST:
                need = f"{layout.DIGI_GATE_COST // 1_000_000}M"
                self._send_to_player(player, {"t": "action_err", "action": "unlock_digital_gate", "code": "poor",
                                              "text": f"Yetersiz altın. Dijital geçit için {need} altın gerekli."})
                return
            player["gold"] = int(player["gold"]) - layout.DIGI_GATE_COST
            player["digital_gate_unlocked"] = True
            self._dirty = True
            result = {"t": "digital_gate_unlocked", "ok": True, "gold": int(player["gold"]),
                      "cost": layout.DIGI_GATE_COST}
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        self._broadcast({"t": "toast", "kind": "ok",
                         "text": f"{name} kendi dijital geçidini açtı!"})
        log("INFO", f"Dijital geçit açıldı: '{name}' {layout.DIGI_GATE_COST} altın ödedi; dijital bölge yalnızca kendisine erişilebilir.")

    def _on_buy_slot(self, player: dict, now: float) -> None:
        with self.lock:
            if not layout.near_slot_merchant(player["x"], player["z"]):
                self._send_to_player(player, {"t": "action_err", "action": "buy_slot", "code": "far",
                                              "text": "Pet yuvası tüccarına biraz daha yaklaş."})
                return
            bonus = int(player.get("pet_slot_bonus", 0) or 0)
            cost = economy.slot_cost(bonus)
            if int(player["gold"]) < cost:
                self._send_to_player(player, {"t": "action_err", "action": "buy_slot", "code": "poor",
                                              "text": f"Yetersiz altın. Sonraki pet yuvası {cost} altın gerekli."})
                return
            player["gold"] = int(player["gold"]) - cost
            bonus += 1
            player["pet_slot_bonus"] = bonus
            self._dirty = True
            limit = economy.slot_limit(bonus)
            next_cost = economy.slot_cost(bonus)
            result = {
                "t": "slot_bought", "ok": True, "gold": int(player["gold"]), "cost": cost,
                "pet_slot_bonus": bonus, "pet_slots": limit, "next_cost": next_cost,
                "text": f"Pet yuvası alındı! Artık {limit} pet takabilirsin. "
                        f"Sonraki yuva: {next_cost} altın.",
            }
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        log("INFO", f"Pet yuvası satın alındı: '{name}' -{cost} altın; toplam yuva={limit}.")

    def _on_skateboard(self, player: dict, now: float) -> None:
        with self.lock:
            if not layout.near_skate_merchant(player["x"], player["z"]):
                self._send_to_player(player, {"t": "action_err", "action": "skateboard", "code": "far",
                                              "text": "Kaykay tüccarına biraz daha yaklaş."})
                return
            bought = False
            cost = 0
            if not player.get("has_skateboard"):
                cost = int(SKATEBOARD_COST)
                if int(player["gold"]) < cost:
                    self._send_to_player(player, {"t": "action_err", "action": "skateboard", "code": "poor",
                                                  "text": f"Yetersiz altın. Kaykay {cost} altın gerekli."})
                    return
                player["gold"] = int(player["gold"]) - cost
                player["has_skateboard"] = True
                player["skate_equipped"] = True
                bought = True
                text = "Kaykay alındı ve takıldı! Hızlıca kayabilirsin."
            else:
                player["skate_equipped"] = not bool(player.get("skate_equipped"))
                text = ("Kaykay takıldı! Hızlıca kayabilirsin." if player["skate_equipped"]
                        else "Kaykay çıkarıldı.")
            self._dirty = True
            result = {
                "t": "skateboard_updated", "ok": True, "gold": int(player["gold"]), "cost": cost,
                "bought": bought, "has_skateboard": bool(player["has_skateboard"]),
                "skate": bool(player["skate_equipped"]), "skate_equipped": bool(player["skate_equipped"]),
                "text": text,
            }
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        log("INFO", f"Kaykay güncellendi: '{name}' alındı={bought} takılı={player.get('skate_equipped')}.")

    # ------------------------------------------------------------- takas
    TRADE_REQUEST_SECONDS = 60.0
    TRADE_CHOOSE_SECONDS = 120.0

    def _trade_of(self, pid: str) -> dict | None:
        for session in self._trades.values():
            if pid in (session["a"], session["b"]):
                return session
        return None

    def _trade_event(self, session: dict, pid: str, now: float) -> dict:
        other_id = session["b"] if pid == session["a"] else session["a"]
        other = self._players.get(other_id) or {}
        return {
            "t": "trade_update", "session": session["id"], "phase": session["phase"],
            "other_id": other_id, "other_name": other.get("name", "Oyuncu"),
            "my_offer": sorted(str(u) for u in session["offers"].get(pid, set())),
            "other_offer": sorted(str(u) for u in session["offers"].get(other_id, set())),
            "my_gold": int(session["gold"].get(pid, 0)),
            "other_gold": int(session["gold"].get(other_id, 0)),
            "my_ready": bool(session["ready"].get(pid, False)),
            "other_ready": bool(session["ready"].get(other_id, False)),
            "expires_in": max(0.0, round(float(session.get("deadline", now)) - now, 1)),
        }

    def _send_trade_update(self, session: dict, now: float) -> None:
        for pid in (session["a"], session["b"]):
            player = self._players.get(pid)
            if player is not None:
                self._send_to_player(player, self._trade_event(session, pid, now))

    def _trade_error(self, player: dict, text: str) -> None:
        self._send_to_player(player, {"t": "action_err", "action": "trade", "code": "trade", "text": text})

    def _close_trade(self, session: dict, text: str, kind: str = "info") -> None:
        self._trades.pop(session["id"], None)
        for pid in (session["a"], session["b"]):
            player = self._players.get(pid)
            if player is not None:
                self._send_to_player(player, {"t": "trade_closed", "session": session["id"],
                                              "text": text, "kind": kind})

    def _trade_discard_pet(self, player: dict, uid: str) -> None:
        session = self._trade_of(str(player.get("id")))
        if session is None:
            return
        mine = session["offers"].get(str(player.get("id")), set())
        if str(uid) in mine:
            mine.discard(str(uid))
            session["ready"] = {k: False for k in session["ready"]}
            self._send_trade_update(session, time.time())

    def _process_trades(self, now: float) -> None:
        with self.lock:
            due = [s for s in self._trades.values() if float(s.get("deadline", now)) <= now]
            for session in due:
                self._close_trade(session, "Takas süresi doldu; takas iptal edildi.", "warn")

    def _on_trade_request(self, player: dict, msg: dict, now: float) -> None:
        target_id = str(msg.get("target") or "")
        with self.lock:
            if not target_id or target_id == str(player.get("id")):
                self._trade_error(player, "Takas yapılacak oyuncuyu seç.")
                return
            target = self._players.get(target_id)
            if target is None:
                self._trade_error(player, "Bu oyuncu artık çevrimiçi değil.")
                return
            if self._trade_of(str(player.get("id"))) is not None or self._trade_of(target_id) is not None:
                self._trade_error(player, "Zaten devam eden bir takas görüşmesi var.")
                return
            # Takas aynı dünya oturumundaki herkesle yapılabilir (mesafe şartı yok)
            sid = f"t{self._next_trade_id}"
            self._next_trade_id += 1
            a, b = str(player["id"]), target_id
            session = {
                "id": sid, "a": a, "b": b, "phase": "pending",
                "offers": {a: set(), b: set()}, "gold": {a: 0, b: 0},
                "ready": {a: False, b: False}, "deadline": now + self.TRADE_REQUEST_SECONDS,
            }
            self._trades[sid] = session
            self._send_to_player(target, {
                "t": "trade_requested", "session": sid,
                "from_id": a, "from_name": player.get("name", "Oyuncu"),
            })
            self._send_trade_update(session, now)
        log("INFO", f"Takas teklifi: '{player.get('name')}' -> '{target.get('name')}'.")

    def _trade_session_for(self, player: dict, msg: dict):
        session = self._trades.get(str(msg.get("session") or ""))
        if session is None or str(player.get("id")) not in (session["a"], session["b"]):
            return None
        return session

    def _on_trade_accept(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            session = self._trade_session_for(player, msg)
            if session is None:
                self._trade_error(player, "Takas teklifi artık geçerli değil.")
                return
            if session["phase"] != "pending" or str(player.get("id")) != session["b"]:
                self._trade_error(player, "Bu teklifi yalnızca muhatap kabul edebilir.")
                return
            session["phase"] = "choosing"
            session["deadline"] = now + self.TRADE_CHOOSE_SECONDS
            self._send_trade_update(session, now)

    def _on_trade_cancel(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            session = self._trade_session_for(player, msg)
            if session is None:
                return
            if session["phase"] == "pending" and str(player.get("id")) == session["b"]:
                text = f"{player.get('name', 'Oyuncu')} takas teklifini reddetti."
            else:
                text = f"{player.get('name', 'Oyuncu')} takastan vazgeçti."
            self._close_trade(session, text, "warn")

    def _on_trade_offer(self, player: dict, msg: dict, now: float) -> None:
        uid = str(msg.get("pet") or "")
        with self.lock:
            session = self._trade_session_for(player, msg)
            if session is None or session["phase"] != "choosing":
                self._trade_error(player, "Takas aktif değil.")
                return
            pet = next((p for p in player["pets"] if str(p.get("uid")) == uid), None)
            if pet is None:
                self._trade_error(player, "Bu pet envanterinde yok.")
                return
            if uid in [str(u) for u in (player.get("equipped") or [])]:
                self._trade_error(player, "Takılı petler takas edilemez; önce çıkar.")
                return
            mine = session["offers"].setdefault(str(player["id"]), set())
            if bool(msg.get("add")):
                mine.add(uid)
            else:
                mine.discard(uid)
            session["ready"] = {k: False for k in session["ready"]}
            session["deadline"] = now + self.TRADE_CHOOSE_SECONDS
            self._send_trade_update(session, now)

    def _on_trade_gold(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            session = self._trade_session_for(player, msg)
            if session is None or session["phase"] != "choosing":
                self._trade_error(player, "Takas aktif değil.")
                return
            try:
                delta = int(msg.get("delta", 0) or 0)
            except (TypeError, ValueError):
                delta = 0
            delta = max(-2_000_000, min(2_000_000, delta))
            pid = str(player["id"])
            current = int(session["gold"].get(pid, 0))
            session["gold"][pid] = max(0, min(int(player["gold"]), current + delta))
            session["ready"] = {k: False for k in session["ready"]}
            session["deadline"] = now + self.TRADE_CHOOSE_SECONDS
            self._send_trade_update(session, now)

    def _on_trade_ready(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            session = self._trade_session_for(player, msg)
            if session is None or session["phase"] != "choosing":
                self._trade_error(player, "Takas aktif değil.")
                return
            session["ready"][str(player["id"])] = bool(msg.get("ready"))
            if all(session["ready"].get(pid, False) for pid in (session["a"], session["b"])):
                self._execute_trade(session, now)
            else:
                self._send_trade_update(session, now)

    def _execute_trade(self, session: dict, now: float) -> None:
        a, b = session["a"], session["b"]
        pa, pb = self._players.get(a), self._players.get(b)
        if pa is None or pb is None:
            self._close_trade(session, "Oyunculardan biri ayrıldı; takas iptal edildi.", "warn")
            return
        # Doğrulama: teklif edilen petler hâlâ elde ve takılı değil; altınlar yeterli
        plan = {}
        for pid, player in ((a, pa), (b, pb)):
            by_uid = {str(p.get("uid")): p for p in player["pets"]}
            picked = []
            for uid in sorted(str(u) for u in session["offers"].get(pid, set())):
                pet = by_uid.get(uid)
                if pet is None or uid in [str(u) for u in (player.get("equipped") or [])]:
                    self._close_trade(session, "Takas iptal edildi: teklif edilen petlerden biri artık elde değil veya takılı.", "error")
                    return
                picked.append(pet)
            if int(player["gold"]) < int(session["gold"].get(pid, 0)):
                self._close_trade(session, "Takas iptal edildi: altın teklifi artık karşılanamıyor.", "error")
                return
            plan[pid] = picked
        received_names = {
            a: [str(p.get("name", "Pet")) for p in plan[b]],
            b: [str(p.get("name", "Pet")) for p in plan[a]],
        }
        # Petleri ayır, karşı tarafa yeni uid ile ekle (çakışma yok)
        for pid, player, other in ((a, pa, pb), (b, pb, pa)):
            moving_uids = {str(p.get("uid")) for p in plan[pid]}
            player["pets"] = [p for p in player["pets"] if str(p.get("uid")) not in moving_uids]
            for pet in plan[pid]:
                moved = dict(pet)
                moved["uid"] = str(int(other.get("next_pet_id", 1)))
                other["next_pet_id"] = int(other.get("next_pet_id", 1)) + 1
                other["pets"].append(moved)
            moved_gold = int(session["gold"].get(pid, 0))
            player["gold"] = int(player["gold"]) - moved_gold
            other["gold"] = int(other["gold"]) + moved_gold
        self._dirty = True
        del self._trades[session["id"]]
        for pid, player in ((a, pa), (b, pb)):
            other_name = (pb if pid == a else pa).get("name", "Oyuncu")
            names = received_names[pid]
            gain_gold = int(session["gold"].get(b if pid == a else a, 0))
            bits = []
            if names:
                bits.append(", ".join(names) + " aldın")
            if gain_gold:
                bits.append(f"+{gain_gold} altın aldın")
            text = (f"Takas tamamlandı ({other_name}): " + ("; ".join(bits) if bits else "bir şey almadın") + ".")
            self._send_to_player(player, {"t": "trade_done", "session": session["id"], "text": text})
        log("INFO", f"Takas tamamlandı: '{pa.get('name')}' <-> '{pb.get('name')}' | "
                    f"{a} verdi: {[p.get('name') for p in plan[a]]} | "
                    f"{b} verdi: {[p.get('name') for p in plan[b]]}.")

    def _on_equip(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            ok, text = economy.equip_pet(player["pets"], player["equipped"], str(msg.get("pet", "")),
                                         self._player_limit(player))
            equipped = list(player["equipped"])
            gain = economy.click_gain(player["pets"], equipped, self._player_limit(player))
            if ok:
                self._dirty = True
                self._trade_discard_pet(player, str(msg.get("pet", "")))
        self._send_to_player(player, {"t": "pets_updated", "ok": ok, "text": text,
                                      "action": "equip", "equipped": equipped, "click_gain": gain})

    def _on_equip_strongest(self, player: dict, now: float) -> None:
        with self.lock:
            limit = self._player_limit(player)
            new_equipped = economy.strongest_pets(player["pets"], limit)
            player["equipped"] = list(new_equipped)
            gain = economy.click_gain(player["pets"], new_equipped, limit)
            self._dirty = True
            for _uid in list(new_equipped):
                self._trade_discard_pet(player, _uid)
            by_uid = {str(p.get("uid")): p for p in player["pets"]}
            names = ", ".join(str(by_uid[u].get("name", "Pet")) for u in new_equipped if u in by_uid)
            text = (f"En güçlü {len(new_equipped)} pet takıldı: {names}. Tık başına +{gain} altın."
                    if new_equipped else "Takılacak petin yok; önce yumurta aç.")
            result = {"t": "pets_updated", "ok": True, "text": text, "action": "equip_strongest",
                      "equipped": list(new_equipped), "click_gain": gain, "pet_slots": limit}
            name = player.get("name", "Oyuncu")
        self._send_to_player(player, result)
        log("INFO", f"En güçlü petler takıldı: '{name}' -> {names or '-'} | tık gücü +{gain}.")

    def _on_unequip(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            ok, text = economy.unequip_pet(player["equipped"], str(msg.get("pet", "")))
            equipped = list(player["equipped"])
            gain = economy.click_gain(player["pets"], equipped, self._player_limit(player))
            if ok:
                self._dirty = True
        self._send_to_player(player, {"t": "pets_updated", "ok": ok, "text": text,
                                      "action": "unequip", "equipped": equipped, "click_gain": gain})

    def _on_sell(self, player: dict, msg: dict, now: float) -> None:
        with self.lock:
            ok, text, price, pet = economy.sell_pet(player["pets"], player["equipped"],
                                                    str(msg.get("pet", "")))
            if ok:
                player["gold"] = int(player["gold"]) + int(price)
                self._dirty = True
                self._trade_discard_pet(player, str(msg.get("pet", "")))
            result = {"t": "pets_updated", "ok": ok, "text": text, "action": "sell",
                      "price": int(price), "gold": int(player["gold"]),
                      "equipped": list(player["equipped"]), "pet_uid": str(msg.get("pet", ""))}
        self._send_to_player(player, result)
        if ok:
            log("INFO", f"Pet satıldı: '{player['name']}' -> {pet.get('name', 'Pet')} "
                        f"(+{price} altın, kalan altın={player['gold']}).")

    def _send_to_player(self, player: dict, obj: dict) -> None:
        with self.lock:
            conn = self._clients.get(player.get("conn_id"))
        if conn is not None:
            self._send(conn, obj)

    # ------------------------------------------------------------- altın yeniden doğuşu
    def _process_respawns(self, now: float) -> bool:
        changed = False
        with self.lock:
            due = [n for n in self._nodes.values() if not n.get("active") and (n.get("respawn_at") or 0) <= now]
            if not due:
                return False
            occupied = [(float(n["x"]), float(n["z"])) for n in self._nodes.values() if n.get("active")]
            for node in due:
                if node.get("fixed"):
                    # Merkez yığını hep aynı noktada yeniden dolar
                    new_x, new_z = float(node.get("fixed_x", layout.ICE_CENTER_X)), float(node.get("fixed_z", layout.ICE_CENTER_Z))
                else:
                    old = (float(node["x"]), float(node["z"]))
                    new_x, new_z = layout.pick_gold_position(self._rng_respawn, occupied, avoid=old,
                                                             zone=str(node.get("zone", "main")))
                occupied.append((new_x, new_z))
                node["x"], node["z"] = new_x, new_z
                node["rot"] = round(self._rng_respawn.uniform(0.0, 360.0), 1)
                node["amount"] = int(node["capacity"])
                node["active"] = True
                node["respawn_at"] = None
                changed = True
                self._broadcast({
                    "t": "gold_spawn",
                    "node": {"id": node["id"], "kind": node["kind"], "tier": node["tier"],
                             "name": node["name"], "capacity": node["capacity"],
                             "zone": node.get("zone", "main"), "huge": bool(node.get("huge")),
                             "amount": node["amount"], "x": node["x"], "z": node["z"],
                             "rot": node["rot"]},
                })
                log("INFO", f"Altın yeniden çıktı: {node['name']} ({node['id']}) yeni konum "
                            f"({node['x']:.1f}, {node['z']:.1f}), {node['amount']} altın.")
        return changed

    # ------------------------------------------------------------- anlık görüntü / kayıt
    def _build_snapshot(self, now: float) -> dict:
        with self.lock:
            self._seq += 1
            players = []
            for p in self._players.values():
                players.append({
                    "id": p["id"], "name": p["name"], "gold": int(p["gold"]),
                    "x": round(p["x"], 3), "y": round(p["y"], 3), "z": round(p["z"], 3),
                    "yaw": round(p["yaw"], 1), "color": int(p["color"]), "moving": bool(p["moving"]),
                    "pet_slot_bonus": int(p.get("pet_slot_bonus", 0) or 0),
                    "pet_slots": self._player_limit(p),
                    "has_skateboard": bool(p.get("has_skateboard", False)),
                    "skate": bool(p.get("skate_equipped", False)),
                    "gate_unlocked": bool(p.get("gate_unlocked", False)),
                    "ice_gate_unlocked": bool(p.get("ice_gate_unlocked", False)),
                    "digital_gate_unlocked": bool(p.get("digital_gate_unlocked", False)),
                    "achievements": list(p.get("achievements") or []),
                    "equipped": list(p["equipped"]), "target": p.get("target"),
                    "pets": [{"uid": pet["uid"], "name": pet["name"], "rarity": pet["rarity"],
                              "model": pet.get("model") or economy.pet_def(pet.get("pet_id", "")).get("model", "cat"),
                              "bonus": pet["bonus"], "pet_id": pet.get("pet_id", "")} for pet in p["pets"]],
                })
            gold = []
            pending_times = []
            for node in self._nodes.values():
                if node.get("active"):
                    gold.append({
                        "id": node["id"], "kind": node["kind"], "tier": int(node["tier"]),
                        "name": node["name"], "capacity": int(node["capacity"]),
                        "zone": node.get("zone", "main"), "huge": bool(node.get("huge")),
                        "scale_factor": float(node.get("scale_factor") or 1.0),
                        "amount": int(node["amount"]), "x": round(float(node["x"]), 2),
                        "z": round(float(node["z"]), 2), "rot": float(node.get("rot", 0.0)),
                    })
                else:
                    pending_times.append(max(0.0, (node.get("respawn_at") or now) - now))
            return {
                "t": "snapshot", "seq": self._seq, "time": round(now, 3),
                "world": {"id": self.world_id, "name": self.world_name, "players": len(players),
                          "max_players": MAX_PLAYERS,
                          "gate_cost": layout.GATE_COST,
                          "ice_gate_cost": layout.ICE_GATE_COST,
                          "digital_gate_cost": layout.DIGI_GATE_COST},
                "players": players, "gold": gold,
                "respawn_count": len(pending_times),
                "next_respawn_in": round(min(pending_times), 1) if pending_times else None,
            }

    def _gold_records(self) -> list[dict]:
        records = []
        for node in self._nodes.values():
            records.append({
                "id": node["id"], "amount": int(node["amount"]) if node.get("active") else 0,
                "x": round(float(node["x"]), 2), "z": round(float(node["z"]), 2),
                "rot": round(float(node.get("rot", 0.0)), 1),
            })
        return records

    def _persist(self, force: bool = False) -> None:
        if not self._dirty and not force:
            return
        try:
            with self.lock:
                runtime = [dict(p) for p in self._players.values()]
                gold = self._gold_records()
            ok = self.store.save_runtime(self.world_id, runtime, gold)
        except Exception as exc:
            # Kayıt hatası oyun döngüsünü/durdurmayı kesmesin; dirty kalır, yeniden denenir
            log("ERROR", f"Dünya kaydedilemedi ({self.world_id}): {exc}")
            return
        if ok:
            self._dirty = False
            self._last_autosave = time.time()
            if force:
                total = sum(int(p.get("gold", 0) or 0) for p in runtime)
                n_forest = sum(1 for p in runtime if p.get("gate_unlocked"))
                n_ice = sum(1 for p in runtime if p.get("ice_gate_unlocked"))
                n_digi = sum(1 for p in runtime if p.get("digital_gate_unlocked"))
                log("INFO", f"Dünya kaydedildi: '{self.world_name}' | oyuncu={len(runtime)} | "
                            f"toplam altın={total} | kapı sahipleri orman={n_forest} buz={n_ice} dijital={n_digi}.")

    def _on_disconnect(self, conn: ClientConn, reason: str) -> None:
        conn.alive = False
        try:
            conn.sock.close()
        except OSError:
            pass
        player = None
        with self.lock:
            if conn.pid is not None:
                player = self._players.get(conn.pid)
        if player is None:
            log("DEBUG", f"Kayıtsız bağlantı kapandı: {conn.ip} ({reason}).")
            return
        # Oyuncu hâlâ çalışma zamanı listesindeyken kaydet, sonra listeden çıkar.
        self._dirty = True
        self._persist(force=True)
        with self.lock:
            session = self._trade_of(str(conn.pid))
            if session is not None:
                self._close_trade(session, f"{player['name']} ayrıldı; takas iptal edildi.", "warn")
            self._players.pop(conn.pid, None)
        self._broadcast({"t": "toast", "kind": "leave", "text": f"{player['name']} dünyadan ayrıldı."})
        log("INFO", f"Oyuncu ayrıldı: '{player['name']}' ({conn.ip}) | altın={player['gold']} "
                    f"pet={len(player['pets'])} | kayıt güncellendi.")

    # ------------------------------------------------------------- test / hata ayıklama
    def debug_state(self) -> dict:
        with self.lock:
            return {
                "players": {pid: {"name": p["name"], "gold": p["gold"], "ip": p["ip"],
                                  "equipped": list(p["equipped"]), "pets": len(p["pets"])}
                            for pid, p in self._players.items()},
                "gold_active": sum(1 for n in self._nodes.values() if n.get("active")),
                "gold_total": sum(int(n["amount"]) for n in self._nodes.values() if n.get("active")),
                "pending": sum(1 for n in self._nodes.values() if not n.get("active")),
            }
