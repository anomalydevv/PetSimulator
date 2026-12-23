# -*- coding: utf-8 -*-
"""Oynanış ekranı: yerel hareket, kamera, altın kazma, yumurta/pet arayüzü, HUD."""
from __future__ import annotations

import math
import random
import time

import pyray as rl

from config import (
    EGG_COST,
    MAX_EQUIPPED,
    MAX_PLAYERS,
    MINE_COOLDOWN,
    MINE_REACH,
    PET_ATTACK_INTERVAL,
    RESPAWN_SECONDS,
    SKATEBOARD_BOOST_SPEED,
    SKATEBOARD_COST,
    SKATEBOARD_SPEED,
)
from game import economy, layout, ui
from game.render_base import to_rl_color
from game.world_render import SKY_WORLD, draw_sky, rot_y_point

PET_OFFSETS = ((-0.92, -0.70), (0.92, -0.86), (0.0, -1.52),
               (-1.38, -0.18), (1.38, -0.18), (-0.95, -1.38), (0.95, -1.38), (0.0, -1.95), (-1.45, -1.05))
PET_SLOT_COLORS = {
    "common": (236, 190, 132),
    "rare": (126, 178, 232),
    "legendary": (255, 204, 80),
    "mythic": (255, 92, 138),
}
GRAY_PET_PALETTE = {
    "fur": (96, 98, 104), "fur_light": (120, 122, 128), "fur_dark": (74, 76, 82),
    "inner_ear": (110, 110, 118), "eye": (70, 70, 76), "nose": (100, 100, 108),
    "white": (150, 150, 158), "belly": (130, 130, 138),
}
PLAYER_COLORS = [(224, 121, 61), (45, 142, 136), (201, 84, 107), (63, 120, 184)]


def fmt_int(n) -> str:
    """Parayı kısaltır: 950, 4.8K, 12K, 3.4M, 1.2B."""
    try:
        v = float(n)
    except (TypeError, ValueError):
        return str(n)
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v < 1000:
        return f"{sign}{int(round(v))}"
    for unit, scale in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if v >= scale:
            s = f"{v / scale:.1f}".rstrip("0").rstrip(".")
            return f"{sign}{s}{unit}"
    return f"{sign}{int(round(v))}"


EGG_ANIM_TIME = 1.25

# Hayvana özgü saldırı tarzı (lunge/hop/dash/spin vb.) ve vuruş FX'leri
PET_ATTACK_STYLE = {
    "rabbit": "hop", "fox": "dash", "monkey": "spin", "tiger": "pounce",
    "lion": "roar", "dino": "stomp", "cat": "paw",
    "roach": "skitter", "centipede": "whip", "scorpion": "sting", "sandworm": "burrow",
    "parrot": "flyby", "gecko": "zap", "anaconda": "coil", "dragon": "fire",
    "penguin": "dash", "seal": "spin", "walrus": "stomp",
    "snowowl": "flyby", "polarbear": "roar", "frostwyrm": "fire",
    "python": "coil", "discord": "zap", "ddos": "spin",
}
PET_ATTACK_FX = {
    "rabbit": (
        {"kind": "ring", "color": (255, 246, 224), "radius": 0.95, "ttl": 0.42},
        {"kind": "burst", "color": (255, 230, 170), "radius": 1.15, "ttl": 0.45, "lines": 7},
    ),
    "cat": (
        {"kind": "burst", "color": (255, 170, 196), "radius": 1.0, "ttl": 0.42, "lines": 6},
        {"kind": "ring", "color": (255, 214, 224), "radius": 0.9, "ttl": 0.40},
    ),
    "fox": (
        {"kind": "slash", "color": (255, 168, 76), "radius": 1.45, "ttl": 0.38, "lines": 3},
        {"kind": "burst", "color": (255, 212, 120), "radius": 1.15, "ttl": 0.40, "lines": 6},
    ),
    "monkey": (
        {"kind": "burst", "color": (255, 222, 96), "radius": 1.3, "ttl": 0.45, "lines": 8},
        {"kind": "ring", "color": (206, 152, 92), "radius": 1.05, "ttl": 0.45},
    ),
    "tiger": (
        {"kind": "slash", "color": (255, 150, 62), "radius": 1.7, "ttl": 0.40, "lines": 3},
        {"kind": "ring", "color": (255, 200, 104), "radius": 1.35, "ttl": 0.44},
    ),
    "lion": (
        {"kind": "ring", "color": (255, 200, 82), "radius": 1.95, "ttl": 0.55},
        {"kind": "ring", "color": (255, 158, 62), "radius": 1.25, "ttl": 0.46},
        {"kind": "burst", "color": (255, 226, 144), "radius": 1.6, "ttl": 0.50, "lines": 8},
    ),
    "dino": (
        {"kind": "ring", "color": (154, 214, 132), "radius": 2.05, "ttl": 0.55},
        {"kind": "ring", "color": (255, 182, 92), "radius": 1.25, "ttl": 0.42},
        {"kind": "burst", "color": (246, 200, 80), "radius": 1.6, "ttl": 0.48, "lines": 7},
    ),
    "roach": (
        {"kind": "burst", "color": (210, 160, 96), "radius": 1.0, "ttl": 0.36, "lines": 6},
        {"kind": "ring", "color": (150, 104, 62), "radius": 0.85, "ttl": 0.36},
    ),
    "centipede": (
        {"kind": "slash", "color": (250, 180, 88), "radius": 1.35, "ttl": 0.36, "lines": 4},
        {"kind": "burst", "color": (255, 208, 120), "radius": 1.1, "ttl": 0.38, "lines": 6},
    ),
    "scorpion": (
        {"kind": "slash", "color": (210, 140, 255), "radius": 1.45, "ttl": 0.36, "lines": 3},
        {"kind": "ring", "color": (255, 144, 68), "radius": 1.2, "ttl": 0.42},
    ),
    "sandworm": (
        {"kind": "ring", "color": (236, 206, 146), "radius": 1.95, "ttl": 0.52},
        {"kind": "burst", "color": (255, 224, 160), "radius": 1.5, "ttl": 0.46, "lines": 7},
    ),
    "parrot": (
        {"kind": "burst", "color": (228, 74, 62), "radius": 1.3, "ttl": 0.44, "lines": 8},
        {"kind": "slash", "color": (72, 150, 220), "radius": 1.2, "ttl": 0.36, "lines": 3},
    ),
    "gecko": (
        {"kind": "slash", "color": (120, 232, 164), "radius": 1.3, "ttl": 0.34, "lines": 3},
        {"kind": "burst", "color": (246, 160, 92), "radius": 1.0, "ttl": 0.38, "lines": 6},
    ),
    "anaconda": (
        {"kind": "ring", "color": (108, 176, 104), "radius": 1.75, "ttl": 0.50},
        {"kind": "slash", "color": (226, 214, 140), "radius": 1.55, "ttl": 0.40, "lines": 3},
    ),
    "dragon": (
        {"kind": "fire", "color": (255, 140, 50), "radius": 2.6, "ttl": 0.60, "lines": 0},
        {"kind": "burst", "color": (255, 214, 96), "radius": 1.7, "ttl": 0.48, "lines": 8},
    ),
    "penguin": (
        {"kind": "ring", "color": (170, 225, 255), "radius": 1.15, "ttl": 0.42},
        {"kind": "burst", "color": (205, 240, 255), "radius": 1.25, "ttl": 0.42, "lines": 7},
    ),
    "seal": (
        {"kind": "burst", "color": (190, 220, 245), "radius": 1.25, "ttl": 0.44, "lines": 8},
        {"kind": "ring", "color": (150, 190, 225), "radius": 1.05, "ttl": 0.42},
    ),
    "walrus": (
        {"kind": "ring", "color": (235, 220, 195), "radius": 1.8, "ttl": 0.52},
        {"kind": "burst", "color": (250, 240, 210), "radius": 1.45, "ttl": 0.46, "lines": 7},
    ),
    "snowowl": (
        {"kind": "slash", "color": (220, 240, 255), "radius": 1.45, "ttl": 0.38, "lines": 3},
        {"kind": "burst", "color": (245, 250, 255), "radius": 1.15, "ttl": 0.40, "lines": 6},
    ),
    "polarbear": (
        {"kind": "ring", "color": (240, 248, 255), "radius": 1.9, "ttl": 0.54},
        {"kind": "burst", "color": (255, 255, 255), "radius": 1.55, "ttl": 0.48, "lines": 8},
    ),
    "frostwyrm": (
        {"kind": "frost", "color": (150, 225, 255), "radius": 2.6, "ttl": 0.60, "lines": 0},
        {"kind": "burst", "color": (190, 240, 255), "radius": 1.7, "ttl": 0.48, "lines": 8},
    ),
    "python": (
        {"kind": "ring", "color": (120, 230, 160), "radius": 1.75, "ttl": 0.50},
        {"kind": "slash", "color": (90, 210, 140), "radius": 1.55, "ttl": 0.40, "lines": 3},
    ),
    "discord": (
        {"kind": "burst", "color": (150, 165, 255), "radius": 1.5, "ttl": 0.46, "lines": 8},
        {"kind": "ring", "color": (120, 135, 255), "radius": 1.35, "ttl": 0.44},
    ),
    "ddos": (
        {"kind": "burst", "color": (255, 90, 120), "radius": 1.9, "ttl": 0.52, "lines": 9},
        {"kind": "ring", "color": (110, 220, 255), "radius": 1.7, "ttl": 0.48},
        {"kind": "slash", "color": (255, 150, 170), "radius": 1.6, "ttl": 0.38, "lines": 4},
    ),
}


def point_in_rect(px, py, rect) -> bool:
    x, y, w, h = rect
    return x <= px <= x + w and y <= py <= y + h


def fmt_time(ts) -> str:
    try:
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(float(ts)))
    except (TypeError, ValueError, OSError):
        return "-"


def lerp_angle(a: float, b: float, t: float) -> float:
    diff = (b - a + 180.0) % 360.0 - 180.0
    return (a + diff * t) % 360.0


class PlaySession:
    def __init__(self, profile, client, renderer, assets, on_exit, server=None, is_host=False):
        self.profile = profile
        self.client = client
        self.renderer = renderer
        self.assets = assets
        self.shader = renderer.shader
        self.on_exit = on_exit
        self.server = server
        self.is_host = is_host
        self._closing = False

        self.welcome = None
        self.config = None
        self.player_id = None
        self.snapshot = None
        self._pos_inited = False
        self.local_name = profile.name

        self.pos = [layout.SPAWN_X, layout.LOBBY_Y, layout.SPAWN_Z]
        self.yaw = float(layout.SPAWN_YAW)
        self.moving = False
        self.walk_phase = 0.0
        self.cam_yaw = math.pi
        self.cam_pitch = math.radians(17.0)
        self.cam_dist = 10.8

        self.pause_open = False
        self.leaderboard_open = False
        self.trade = None
        self.trade_incoming = None
        self.trade_scroll = 0.0
        self.egg_panel_open = False
        self.egg_result = None
        self.egg_anim = 0.0
        self.egg_queue: list[dict] = []
        self.crate_panel = None
        self.pet_fx: list[dict] = []
        self.egg_scroll = 0.0
        self.disconnected = False
        self.fatal_error = None
        self.error_detail = ""

        self.pet_interval = float(PET_ATTACK_INTERVAL)
        self.pet_lunge = 0.0
        self._skate_trail = 0.0
        self._mine_click_at = 0.0
        self._pet_tracks: dict[tuple, list[float]] = {}
        self.inv_search = ""
        self.inv_filter = "all"
        self.hovered_id = None
        self.hovered_point = None
        self._hud_blocks: list[tuple] = []
        self.floating: list[dict] = []
        self.sparkles: list[dict] = []
        self.toasts: list[dict] = []
        self.send_timer = 0.0
        self._started_at = time.time()

    # ------------------------------------------------------------- olaylar
    def _toast(self, text, kind="info", ttl=4.2):
        if self.fatal_error or self.disconnected:
            return
        if self.toasts and self.toasts[-1]["text"] == text and self.toasts[-1]["age"] < 1.6:
            return
        self.toasts.append({"text": str(text), "kind": kind, "age": 0.0, "ttl": float(ttl)})
        del self.toasts[:-4]

    def _process_events(self):
        for ev in self.client.poll_events():
            kind = ev.get("t")
            if kind == "welcome":
                self.welcome = ev
                self.config = ev.get("config") or {}
                self.pet_interval = float(self.config.get("pet_attack_interval", PET_ATTACK_INTERVAL))
                self.player_id = ev.get("player_id")
                self.local_name = ev.get("name", self.profile.name)
                if ev.get("returning"):
                    self._toast(f"Tekrar hoş geldin, {self.local_name}! Kayıtlı ismin korundu.", "ok", 5.0)
                else:
                    self._toast(f"Hoş geldin, {self.local_name}! Kayıt oluşturuldu.", "ok", 4.5)
            elif kind == "mine_ok":
                self._on_mine_ok(ev)
            elif kind == "pet_hit":
                self._on_pet_hit(ev)
            elif kind == "mine_fail":
                self._toast(ev.get("text", "Kazınamadı."), "warn", 2.2)
            elif kind == "egg_result":
                if self.egg_result is None:
                    self.egg_result = ev
                    self.egg_anim = 0.0
                else:
                    self.egg_queue.append(ev)
            elif kind == "gate_unlocked":
                self._toast(f"Geçit açıldı! Orman bölgesine yürüyerek geçebilirsin.", "ok", 5.0)
            elif kind == "ice_gate_unlocked":
                self._toast(f"Buz geçidi açıldı! Buz dünyasına yürüyerek geçebilirsin.", "ok", 5.0)
            elif kind == "digital_gate_unlocked":
                self._toast(f"Dijital geçit açıldı! Dijital Dünya'ya yürüyerek geçebilirsin.", "ok", 5.0)
            elif kind == "slot_bought":
                self._toast(ev.get("text", "Pet yuvası alındı!"), "ok", 4.2)
            elif kind == "skateboard_updated":
                self._toast(ev.get("text", "Kaykay güncellendi."), "ok", 3.6)
            elif kind == "achievement":
                cx, cz = float(ev.get("x") or layout.ICE_CENTER_X), float(ev.get("z") or layout.ICE_CENTER_Z)
                self._spawn_sparkles((cx, 2.4, cz), count=42,
                                     colors=[(170, 230, 255), (255, 255, 255), (120, 200, 255), (255, 224, 128)])
                self._toast(ev.get("text", "Başarım kazanıldı!"), "ok", 7.0)
            elif kind == "action_err":
                self._toast(ev.get("text", "İşlem yapılamadı."), "error", 3.6)
            elif kind == "pets_updated":
                if not ev.get("ok"):
                    self._toast(ev.get("text", "Pet değiştirilemedi."), "warn", 3.0)
                elif ev.get("action") == "sell":
                    self._toast(ev.get("text", "Pet satıldı."), "info", 2.8)
                elif ev.get("action") == "equip_strongest":
                    self._toast(ev.get("text", "En güçlü petler takıldı."), "ok", 3.6)
            elif kind == "trade_requested":
                if self.trade is None and self.trade_incoming is None:
                    self.trade_incoming = ev
            elif kind == "trade_update":
                if self.trade is None:
                    self.trade_scroll = 0.0
                self.trade = ev
                self.trade_incoming = None
            elif kind == "trade_done":
                self._toast(ev.get("text", "Takas tamamlandı."), "ok", 5.0)
                self.trade = None
                self.trade_incoming = None
            elif kind == "trade_closed":
                self._toast(ev.get("text", "Takas iptal edildi."), ev.get("kind") or "warn", 4.0)
                if self.trade is None or str(ev.get("session")) == str((self.trade or {}).get("session")):
                    self.trade = None
                if self.trade_incoming and str(ev.get("session")) == str(self.trade_incoming.get("session")):
                    self.trade_incoming = None
            elif kind == "gold_spawn":
                node = ev.get("node") or {}
                if node:
                    cx, cy, cz = self._node_center(node)
                    self._spawn_sparkles((cx, cy + 0.3, cz), count=14,
                                         colors=[(255, 224, 128), (255, 196, 64), (255, 244, 200)])
                    if node.get("id") == layout.CENTER_NODE_ID:
                        self._toast("Buz Dünyası Merkez Yığını yeniden doldu!", "info", 3.6)
                    else:
                        self._toast(f"{node.get('name', 'Altın')} yeni bir yerde ortaya çıktı!", "info", 3.2)
            elif kind == "toast":
                self._toast(ev.get("text", ""), "info", 3.5)
            elif kind == "error":
                text = ev.get("text", "Sunucu hatası.")
                if self.welcome is None:
                    self.fatal_error = text
                else:
                    self._toast(text, "error", 4.0)
            elif kind == "disconnected":
                if self._closing:
                    return
                reason = ev.get("text", "Bağlantı kapandı.")
                if self.welcome is None:
                    self.fatal_error = "Sunucuya bağlanılamadı."
                    self.error_detail = reason
                else:
                    self.disconnected = True
                    self.error_detail = reason
                    self.pause_open = False
                    self.leaderboard_open = False
                    self.trade = None
                    self.trade_incoming = None
                    self.egg_panel_open = False
                    self.egg_result = None
                    self.egg_queue = []
                    self.crate_panel = None

    # ------------------------------------------------------------- hedefler
    def _node_visual(self, node):
        visual = getattr(self.renderer, "gold_visual", None)
        if visual is not None:
            return visual(node)
        return node.get("kind", "pile"), int(node.get("tier", 0))

    def _node_center(self, node):
        kind, tier = self._node_visual(node)
        factor = float(node.get("scale_factor") or 1.0) if node.get("huge") else 1.0
        if kind == "pile":
            heights = (0.42, 0.72, 1.0, 1.36, 1.8)
            h = heights[max(0, min(len(heights) - 1, tier))]
            return (float(node["x"]), (h * 0.62 + 0.25) * factor, float(node["z"]))
        if kind == "chest":
            return (float(node["x"]), 0.95 * factor, float(node["z"]))
        return (float(node["x"]), 1.05, float(node["z"]))

    def _node_radius(self, node) -> float:
        kind, tier = self._node_visual(node)
        r = {"pile": (0.85, 1.15, 1.5, 1.85, 2.35)[max(0, min(4, tier))],
             "chest": (1.15, 1.25, 1.35)[max(0, min(2, tier))],
             "barrel": (0.85, 0.92, 1.0)[max(0, min(2, tier))]}[kind]
        if node.get("huge"):
            r *= float(node.get("scale_factor") or 1.0)
        return r

    def _me(self):
        snap = self.snapshot
        if not snap:
            return None
        for p in snap.get("players", []):
            if p.get("id") == self.player_id:
                return p
        return None

    def _near_station(self) -> bool:
        return layout.nearest_egg_crate(self.pos[0], self.pos[2]) is not None

    def _gate_flags(self) -> tuple[bool, bool, bool]:
        """Kendi kapı durumlarım (orman, buz, dijital) — kapılar oyuncu başına açılır."""
        me = self._me()
        if me is not None and "gate_unlocked" in me:
            return (bool(me.get("gate_unlocked", False)),
                    bool(me.get("ice_gate_unlocked", False)),
                    bool(me.get("digital_gate_unlocked", False)))
        # Eski sunucu yedeği: dünya-geneli bayrak (yalnızca me verisi yoksa)
        world = (self.snapshot or {}).get("world") or {}
        return (bool(world.get("gate_unlocked", False)),
                bool(world.get("ice_gate_unlocked", False)),
                bool(world.get("digital_gate_unlocked", False)))

    def _gate_unlocked(self) -> bool:
        return self._gate_flags()[0]

    def _ice_gate_unlocked(self) -> bool:
        return self._gate_flags()[1]

    def _digital_gate_unlocked(self) -> bool:
        return self._gate_flags()[2]

    def _slot_limit(self, player=None) -> int:
        p = player if player is not None else self._me()
        if not p:
            return MAX_EQUIPPED
        if p.get("pet_slots") is not None:
            try:
                return max(1, int(p.get("pet_slots")))
            except (TypeError, ValueError):
                pass
        return economy.slot_limit(p.get("pet_slot_bonus", 0))

    def _local_skating(self) -> bool:
        me = self._me()
        return bool(me and me.get("skate"))

    def _open_egg_panel(self):
        """E: sadece envanter paneli açılır."""
        self.egg_panel_open = True
        self.crate_panel = None
        self.egg_scroll = 0.0
        self.inv_filter = "all"
        self.inv_search = ""

    def _open_crate_panel(self, crate_id: str):
        self.egg_panel_open = True
        self.crate_panel = crate_id
        self.egg_scroll = 0.0
        ui.clear_focus()

    def _close_egg_result(self):
        if self.egg_queue:
            self.egg_result = self.egg_queue.pop(0)
            self.egg_anim = 0.0
        else:
            self.egg_result = None

    # ------------------------------------------------------------- efektler
    def _spawn_sparkles(self, center, count=10, colors=None):
        colors = colors or [(255, 224, 128), (255, 196, 64), (255, 238, 170), (236, 160, 40)]
        rng = random.Random(int(time.time() * 1000) ^ (len(self.sparkles) * 7919))
        for _ in range(count):
            ang = rng.uniform(0, 2 * math.pi)
            sp = rng.uniform(0.8, 3.2)
            self.sparkles.append({
                "x": center[0] + rng.uniform(-0.25, 0.25), "y": center[1] + rng.uniform(-0.1, 0.25),
                "z": center[2] + rng.uniform(-0.25, 0.25),
                "vx": math.cos(ang) * sp * 0.55, "vy": rng.uniform(1.8, 4.2), "vz": math.sin(ang) * sp * 0.55,
                "life": 0.0, "ttl": rng.uniform(0.45, 0.9), "size": rng.uniform(2.2, 4.6),
                "color": rng.choice(colors),
            })

    def _gold_node(self, node_id):
        if not node_id or not self.snapshot:
            return None
        for n in self.snapshot.get("gold", []):
            if n.get("id") == node_id:
                return n
        return None

    def _gain_float(self, ev, pet=False):
        node = self._gold_node(ev.get("node"))
        if node is None:
            center = (float(ev.get("x", self.pos[0])), 1.1, float(ev.get("z", self.pos[2])))
        else:
            center = self._node_center(node)
        gain = int(ev.get("amount", 0))
        self.floating.append({
            "text": f"+{gain}", "x": center[0] + random.uniform(-0.25, 0.25), "y": center[1] + (0.7 if not pet else 0.45),
            "z": center[2] + random.uniform(-0.25, 0.25), "age": 0.0, "ttl": 0.95 if not pet else 0.8,
            "color": (255, 224, 128) if gain > 1 else (255, 210, 96),
        })
        return center

    def _announce_depleted(self, ev):
        if ev.get("depleted"):
            self._toast(f"{ev.get('name', 'Altın')} tükendi! {int(ev.get('respawn', RESPAWN_SECONDS))} sn sonra "
                        f"farklı bir yerde çıkacak.", "warn", 4.0)

    def _on_mine_ok(self, ev):
        center = self._gain_float(ev)
        self._spawn_sparkles((center[0], center[1] + 0.1, center[2]),
                             count=7 if not ev.get("depleted") else 16)
        self._announce_depleted(ev)

    def _on_pet_hit(self, ev):
        center = self._gain_float(ev, pet=True)
        self._spawn_sparkles((center[0], center[1] + 0.1, center[2]),
                             count=4 if not ev.get("depleted") else 16)
        self._spawn_pet_fx(center)
        self.pet_lunge = 1.0
        self._announce_depleted(ev)

    def _spawn_pet_fx(self, center):
        me = self._me()
        if not me:
            return
        pets_by_uid = {str(pet.get("uid")): pet for pet in me.get("pets", [])}
        seen = set()
        cx, cy, cz = center
        base_y = 0.08
        gx, gy, gz = self.pos[0], self.pos[1], self.pos[2]
        if self.snapshot:
            for n in self.snapshot.get("gold", []):
                if n.get("id") == me.get("target"):
                    gx, gy, gz = float(n["x"]), self.pos[1], float(n["z"])
                    break
        total = 0
        for uid in me.get("equipped", [])[:self._slot_limit(me)]:
            pet = pets_by_uid.get(str(uid))
            if not pet:
                continue
            model = pet.get("model") or economy.pet_visual(pet)[0]
            if model in seen:
                continue
            seen.add(model)
            total += 1
            for j, item in enumerate(PET_ATTACK_FX.get(model, PET_ATTACK_FX["cat"])):
                fy = base_y if item["kind"] == "ring" else max(0.35, cy - 0.10)
                ox, oz = self.pos[0] + (cx - self.pos[0]) * 0.28, self.pos[2] + (cz - self.pos[2]) * 0.28
                oy = self.pos[1] + 0.78
                self.pet_fx.append({
                    "kind": item["kind"], "x": cx, "y": fy, "z": cz,
                    "ox": ox, "oy": oy, "oz": oz,
                    "age": 0.0, "ttl": float(item.get("ttl", 0.45)),
                    "radius": float(item.get("radius", 1.2)),
                    "color": item.get("color", (255, 220, 130)),
                    "seed": len(self.pet_fx) * 7 + j * 3,
                    "lines": int(item.get("lines", 0)),
                })
        del gy, gz, total

    def _update_effects(self, dt):
        self.pet_lunge = max(0.0, self.pet_lunge - dt * 3.6)
        if self.egg_result is not None and self.egg_anim < EGG_ANIM_TIME:
            self.egg_anim = min(EGG_ANIM_TIME, self.egg_anim + dt)
        for fx in self.pet_fx:
            fx["age"] += dt
        self.pet_fx = [f for f in self.pet_fx if f["age"] < f["ttl"]]
        for ft in self.floating:
            ft["age"] += dt
        self.floating = [f for f in self.floating if f["age"] < f["ttl"]]
        for s in self.sparkles:
            s["life"] += dt
            s["vy"] -= 8.5 * dt
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["z"] += s["vz"] * dt
        self.sparkles = [s for s in self.sparkles if s["life"] < s["ttl"]]
        for t in self.toasts:
            t["age"] += dt
        self.toasts = [t for t in self.toasts if t["age"] < t["ttl"]]

    # ------------------------------------------------------------- kamera
    def _camera(self) -> rl.Camera3D:
        tx, ty, tz = self.pos[0], self.pos[1] + 1.42, self.pos[2]
        cp = math.cos(self.cam_pitch)
        cx = tx + math.sin(self.cam_yaw) * cp * self.cam_dist
        cz = tz + math.cos(self.cam_yaw) * cp * self.cam_dist
        cy = ty + math.sin(self.cam_pitch) * self.cam_dist + 0.35
        cx = max(-55.2, min(104.0, cx))
        cz = max(-96.6, min(55.6, cz))
        cy = max(1.1, cy)
        return rl.Camera3D(rl.Vector3(cx, cy, cz), rl.Vector3(tx, ty, tz), rl.Vector3(0, 1, 0), 58.0,
                           rl.CAMERA_PERSPECTIVE)

    # ------------------------------------------------------------- güncelleme
    def update(self, dt: float):
        dt = max(0.0, min(0.1, float(dt)))
        if self.server is not None and self.server.running:
            self.server.update()
        self._process_events()
        snap = self.client.get_snapshot()
        if snap is not None:
            self.snapshot = snap
        if self._closing:
            return
        if self.welcome is None and self.fatal_error is None and not self.disconnected:
            if not self.client.connected and time.time() - self._started_at > 0.3:
                self.fatal_error = "Sunucu bağlantıyı kapattı."
                self.error_detail = self.client.error_text or ""
            elif time.time() - self._started_at > 6.0:
                self.fatal_error = "Sunucu yanıt vermiyor."
                self.error_detail = f"{self.client.host}:{self.client.port} adresine ulaşılamadı."
        if self.fatal_error or self.disconnected:
            self.hovered_id = None
            self._update_effects(dt)
            return
        if self.welcome is None:
            self._update_effects(dt)
            return

        me = self._me()
        if me is not None and not self._pos_inited:
            self.pos = [float(me.get("x", layout.SPAWN_X)), float(me.get("y", layout.LOBBY_Y)),
                        float(me.get("z", layout.SPAWN_Z))]
            self.yaw = float(me.get("yaw", layout.SPAWN_YAW))
            self._pos_inited = True
        if me is None:
            self._update_effects(dt)
            return

        esc = rl.is_key_pressed(rl.KEY_ESCAPE)
        e_key = rl.is_key_pressed(rl.KEY_E) and not ui.is_typing()
        t_key = rl.is_key_pressed(rl.KEY_T) and not ui.is_typing()
        tab_key = rl.is_key_pressed(rl.KEY_TAB)
        enter = rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_KP_ENTER)
        if (tab_key and not ui.is_typing() and self.egg_result is None
                and not self.pause_open and not self.egg_panel_open
                and self.trade is None and self.trade_incoming is None):
            self.leaderboard_open = not self.leaderboard_open
            if self.leaderboard_open:
                ui.clear_focus()
        if self.egg_result is not None:
            if esc or enter:
                if self.egg_anim < EGG_ANIM_TIME:
                    self.egg_anim = EGG_ANIM_TIME
                else:
                    self._close_egg_result()
        elif self.pause_open:
            if esc:
                self.pause_open = False
        elif self.egg_panel_open:
            if esc:
                if ui.is_typing():
                    ui.clear_focus()
                elif self.crate_panel is not None:
                    self.crate_panel = None
                else:
                    self.egg_panel_open = False
            elif e_key:
                self.egg_panel_open = False
                self.crate_panel = None
                ui.clear_focus()
        elif self.trade_incoming is not None:
            if esc:
                self.client.send_intent({"t": "trade_cancel", "session": self.trade_incoming.get("session")})
                self.trade_incoming = None
        elif self.trade is not None:
            if esc:
                self.client.send_intent({"t": "trade_cancel", "session": self.trade.get("session")})
                self.trade = None
        elif self.leaderboard_open:
            if esc:
                self.leaderboard_open = False
        else:
            if esc:
                self.pause_open = True
            elif t_key:
                best_id, best_d = None, None
                for p in (self.snapshot or {}).get("players", []):
                    if str(p.get("id")) == str(self.player_id):
                        continue
                    d = math.hypot(self.pos[0] - float(p.get("x", 0.0)), self.pos[2] - float(p.get("z", 0.0)))
                    if best_d is None or d < best_d:
                        best_id, best_d = str(p.get("id")), d
                if best_id:
                    self.client.send_intent({"t": "trade_request", "target": best_id})
                else:
                    self._toast("Takas yapılacak çevrimiçi oyuncu yok.", "info", 2.6)
            elif e_key:
                near_crate = layout.nearest_egg_crate(self.pos[0], self.pos[2])
                if near_crate is not None:
                    self._open_crate_panel(near_crate)
                elif layout.near_digital_gate(self.pos[0], self.pos[2]) and not self._digital_gate_unlocked():
                    self.client.send_intent({"t": "unlock_digital_gate"})
                elif layout.near_ice_gate(self.pos[0], self.pos[2]) and not self._ice_gate_unlocked():
                    self.client.send_intent({"t": "unlock_ice_gate"})
                elif layout.near_gate(self.pos[0], self.pos[2]) and not self._gate_unlocked():
                    self.client.send_intent({"t": "unlock_gate"})
                elif layout.near_slot_merchant(self.pos[0], self.pos[2]):
                    self.client.send_intent({"t": "buy_slot"})
                elif layout.near_skate_merchant(self.pos[0], self.pos[2]):
                    self.client.send_intent({"t": "skateboard"})
                else:
                    self._open_egg_panel()

        overlay = (self.pause_open or self.leaderboard_open or self.trade is not None
                   or self.trade_incoming is not None or self.egg_panel_open or self.egg_result is not None)
        if not overlay:
            self._update_movement_and_camera(dt)
        else:
            self.moving = False
        self._update_effects(dt)
        self._update_network(dt)
        self._update_hover()

    def _update_movement_and_camera(self, dt: float):
        if rl.is_mouse_button_down(rl.MOUSE_BUTTON_RIGHT):
            md = rl.get_mouse_delta()
            self.cam_yaw -= md.x * 0.0048
            self.cam_pitch += md.y * 0.0036
            self.cam_pitch = max(math.radians(7.0), min(math.radians(56.0), self.cam_pitch))
        wheel = rl.get_mouse_wheel_move()
        if abs(wheel) > 0.001:
            self.cam_dist = max(5.2, min(16.5, self.cam_dist - wheel * 0.9))

        ix = (1.0 if rl.is_key_down(rl.KEY_D) or rl.is_key_down(rl.KEY_RIGHT) else 0.0) - \
             (1.0 if rl.is_key_down(rl.KEY_A) or rl.is_key_down(rl.KEY_LEFT) else 0.0)
        iz = (1.0 if rl.is_key_down(rl.KEY_W) or rl.is_key_down(rl.KEY_UP) else 0.0) - \
             (1.0 if rl.is_key_down(rl.KEY_S) or rl.is_key_down(rl.KEY_DOWN) else 0.0)
        moving = False
        if ix != 0.0 or iz != 0.0:
            fx, fz = -math.sin(self.cam_yaw), -math.cos(self.cam_yaw)
            rx, rz = math.cos(self.cam_yaw), -math.sin(self.cam_yaw)
            dx, dz = fx * iz + rx * ix, fz * iz + rz * ix
            ln = math.hypot(dx, dz)
            if ln > 1e-6:
                dx, dz = dx / ln, dz / ln
                if self._local_skating():
                    speed = SKATEBOARD_BOOST_SPEED if rl.is_key_down(rl.KEY_LEFT_SHIFT) else SKATEBOARD_SPEED
                else:
                    speed = 9.6 if rl.is_key_down(rl.KEY_LEFT_SHIFT) else 6.9
                nx = self.pos[0] + dx * speed * dt
                nz = self.pos[2] + dz * speed * dt
                nx, nz = layout.resolve_player_position(nx, nz, self._gate_unlocked(), self._ice_gate_unlocked(),
                                                        self._digital_gate_unlocked())
                moved = math.hypot(nx - self.pos[0], nz - self.pos[2])
                self.pos[0], self.pos[2] = nx, nz
                target_yaw = math.degrees(math.atan2(dx, dz))
                diff = (target_yaw - self.yaw + 180.0) % 360.0 - 180.0
                self.yaw = (self.yaw + diff * min(1.0, dt * 15.0)) % 360.0
                moving = moved > 0.0015
        self.moving = moving
        if moving:
            self.walk_phase += dt * 10.5
            if self._local_skating():
                # Kaykay izi: arkaya buz/kar serpintisi (yerde kalır; uçuş yok)
                self._skate_trail += dt
                back_x = self.pos[0] - math.sin(math.radians(self.yaw)) * 0.55
                back_z = self.pos[2] - math.cos(math.radians(self.yaw)) * 0.55
                while self._skate_trail >= 0.035:
                    self._skate_trail -= 0.035
                    for _ in range(2):
                        self.sparkles.append({
                            "x": back_x + random.uniform(-0.22, 0.22), "y": self.pos[1] + 0.10,
                            "z": back_z + random.uniform(-0.22, 0.22),
                            "vx": random.uniform(-0.7, 0.7), "vy": random.uniform(0.5, 1.5),
                            "vz": random.uniform(-0.7, 0.7),
                            "life": 0.0, "ttl": random.uniform(0.35, 0.7), "size": random.uniform(2.0, 4.0),
                            "color": random.choice([(190, 230, 255), (255, 255, 255), (140, 210, 250)]),
                        })
                    del self.sparkles[:-260]
        ty = layout.ground_height(self.pos[0], self.pos[2])
        self.pos[1] += (ty - self.pos[1]) * min(1.0, dt * 14.0)

    def _update_network(self, dt: float):
        if not self.client.connected:
            return
        self.send_timer -= dt
        if self.send_timer <= 0.0:
            ok = self.client.send_intent({
                "t": "move", "x": round(self.pos[0], 3), "z": round(self.pos[2], 3),
                "yaw": round(self.yaw, 1), "moving": bool(self.moving),
            })
            self.send_timer = (0.05 if self.moving else 0.25) if ok else 0.1

    # ------------------------------------------------------------- hover / kazma
    def _update_hover(self):
        self.hovered_id = None
        self.hovered_point = None
        if (self.pause_open or self.leaderboard_open or self.trade is not None or self.trade_incoming is not None
                or self.egg_panel_open or self.egg_result is not None
                or self.fatal_error or self.disconnected or not self.snapshot):
            return
        if any(point_in_rect(ui.UI.mx, ui.UI.my, rect) for rect in self._hud_blocks):
            return
        camera = self._camera()
        ray = rl.get_screen_to_world_ray(rl.Vector2(ui.UI.screen_mx, ui.UI.screen_my), camera)
        ox, oy, oz = ray.position.x, ray.position.y, ray.position.z
        dx, dy, dz = ray.direction.x, ray.direction.y, ray.direction.z
        dl = math.sqrt(dx * dx + dy * dy + dz * dz)
        if dl < 1e-8:
            return
        dx, dy, dz = dx / dl, dy / dl, dz / dl
        best = None
        best_t = 1e9
        for node in self.snapshot.get("gold", []):
            if math.hypot(self.pos[0] - float(node["x"]), self.pos[2] - float(node["z"])) > MINE_REACH:
                continue
            cx, cy, cz = self._node_center(node)
            r = self._node_radius(node) * 1.12 + 0.2
            lx, ly, lz = cx - ox, cy - oy, cz - oz
            tca = lx * dx + ly * dy + lz * dz
            if tca < 0.0:
                continue
            d2 = lx * lx + ly * ly + lz * lz - tca * tca
            if d2 > r * r:
                continue
            thc = math.sqrt(max(0.0, r * r - d2))
            t = tca - thc
            if t < 0.0:
                t = tca + thc
            if t < best_t:
                best_t = t
                best = (node, (ox + dx * t, oy + dy * t, oz + dz * t))
        if best is not None:
            self.hovered_id = best[0].get("id")
            self.hovered_point = best[1]
            # Basili tutarak kazma: MINE_COOLDOWN (0.05 sn) dolmadan yeni tik gonderilmez
            if rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
                now_t = time.time()
                if now_t - self._mine_click_at >= MINE_COOLDOWN:
                    self._mine_click_at = now_t
                    self.client.send_intent({"t": "mine", "node": self.hovered_id})

    # ------------------------------------------------------------- çizim
    def _draw_player_pets(self, p, px, py, pz, pyaw, t):
        """Petleri oyuncunun yanında gezdirir; tıklanan altın yakındaysa saldırtır."""
        pets_by_uid = {str(pet.get("uid")): pet for pet in p.get("pets", [])}
        equipped = p.get("equipped", [])[:self._slot_limit(p)]
        target_node = self._gold_node(p.get("target"))
        attack = False
        adx = adz = 0.0
        node_r = 0.9
        dnode_keep = 0.0
        if target_node is not None:
            ddx = float(target_node["x"]) - px
            ddz = float(target_node["z"]) - pz
            dnode = math.hypot(ddx, ddz)
            if 0.05 < dnode <= MINE_REACH + 0.9:
                attack = True
                adx, adz = ddx / dnode, ddz / dnode
                node_r = self._node_radius(target_node)
                dnode_keep = dnode
        dt = max(0.001, min(0.1, float(rl.get_frame_time())))
        k = min(1.0, dt * 9.0)
        lunge = max(0.0, self.pet_lunge)
        for slot, uid in enumerate(equipped):
            pet = pets_by_uid.get(str(uid))
            if not pet:
                continue
            species = pet.get("model") or economy.pet_def(pet.get("pet_id", "")).get("model", "cat")
            style = PET_ATTACK_STYLE.get(species, "paw")
            scale = 0.82
            dy = 0.0
            if attack:
                perp_x, perp_z = -adz, adx
                side = (slot - 1) * 0.55
                reach = max(0.35, dnode_keep - node_r * 0.82)
                tx = px + adx * reach + perp_x * side
                tz = pz + adz * reach + perp_z * side
                want_yaw = math.degrees(math.atan2(adx, adz))
                forward = 0.0
                if style == "hop":
                    dy = 0.28 * lunge + 0.045 * abs(math.sin(t * 6.5 + slot))
                    forward = 0.28 * lunge
                    want_yaw += math.sin(t * 16.0 + slot) * 5.0
                    scale = 0.82 * (1.0 + 0.05 * lunge)
                elif style == "dash":
                    zig = math.sin(t * 21.0 + slot * 1.7) * 0.15 * (0.4 + lunge)
                    tx += perp_x * zig
                    tz += perp_z * zig
                    forward = 0.46 * lunge
                    want_yaw += math.sin(t * 26.0 + slot) * 12.0 * lunge
                    dy = 0.06 * lunge
                elif style == "spin":
                    forward = 0.28 * lunge
                    want_yaw += 320.0 * lunge
                    dy = 0.10 * math.sin(lunge * math.pi)
                    scale = 0.82 * (1.0 + 0.06 * lunge)
                elif style == "pounce":
                    dy = 0.40 * math.sin(max(0.0, min(1.0, lunge)) * math.pi)
                    forward = 0.44 * lunge
                    scale = 0.82 * (1.0 + 0.08 * lunge)
                elif style == "roar":
                    scale = 0.82 * (1.0 + 0.17 * lunge)
                    sh = math.sin(t * 44.0 + slot) * 0.05 * lunge
                    tx += perp_x * sh
                    tz += perp_z * sh
                    forward = 0.08 * lunge
                    dy = 0.03 * lunge
                elif style == "stomp":
                    jump = math.sin(max(0.0, min(1.0, lunge)) * math.pi)
                    dy = 0.34 * jump
                    forward = 0.22 * lunge
                    scale = 0.82 * (1.0 + 0.10 * lunge)
                elif style == "skitter":
                    zig = math.sin(t * 34.0 + slot * 2.1) * 0.22 * (0.5 + lunge)
                    tx += perp_x * zig
                    tz += perp_z * zig
                    forward = 0.38 * lunge
                    dy = 0.05 * abs(math.sin(t * 28.0 + slot))
                    want_yaw += math.sin(t * 40.0 + slot) * 18.0 * lunge
                    scale = 0.82 * (1.0 + 0.04 * lunge)
                elif style == "whip":
                    curve = math.sin(t * 22.0 + slot) * 0.20 * (0.4 + lunge)
                    tx += perp_x * curve
                    tz += perp_z * curve
                    forward = 0.32 * lunge
                    want_yaw += math.sin(t * 24.0 + slot) * 22.0 * lunge
                    dy = 0.05 * lunge
                elif style == "sting":
                    forward = 0.50 * lunge
                    dy = 0.12 * math.sin(max(0.0, min(1.0, lunge)) * math.pi)
                    want_yaw += math.sin(t * 30.0 + slot) * 10.0 * lunge
                    scale = 0.82 * (1.0 + 0.09 * lunge)
                elif style == "burrow":
                    rise = math.sin(max(0.0, min(1.0, lunge)) * math.pi)
                    dy = -0.10 * (1.0 - lunge) + 0.34 * rise
                    forward = 0.18 * lunge
                    scale = 0.82 * (1.0 + 0.07 * lunge)
                elif style == "flyby":
                    forward = 0.34 * lunge + 0.10 * math.sin(t * 5.0 + slot)
                    dy = 0.32 * lunge + 0.10 + 0.05 * math.sin(t * 7.0 + slot)
                    tx += perp_x * math.sin(t * 8.0 + slot) * 0.22
                    tz += perp_z * math.sin(t * 8.0 + slot) * 0.22
                    want_yaw += math.sin(t * 10.0 + slot) * 14.0
                    scale = 0.82 * (1.0 + 0.04 * lunge)
                elif style == "zap":
                    forward = 0.42 * lunge
                    dy = 0.06 * lunge
                    zig = math.sin(t * 30.0 + slot) * 0.10 * lunge
                    tx += perp_x * zig
                    tz += perp_z * zig
                    want_yaw += math.sin(t * 30.0 + slot) * 8.0 * lunge
                elif style == "coil":
                    forward = 0.20 * lunge
                    want_yaw += 180.0 * lunge
                    scale = 0.82 * (1.0 + 0.12 * lunge)
                    dy = 0.07 * math.sin(lunge * math.pi)
                elif style == "fire":
                    forward = 0.20 * lunge
                    scale = 0.82 * (1.0 + 0.10 * lunge)
                    dy = 0.06 * lunge
                    want_yaw += math.sin(t * 24.0 + slot) * 4.0 * lunge
                else:  # paw
                    forward = 0.30 * lunge
                    dy = 0.05 * lunge
                    want_yaw += math.sin(t * 18.0 + slot) * 7.0 * lunge
                    scale = 0.82 * (1.0 + 0.06 * lunge)
                tx += adx * forward
                tz += adz * forward
            else:
                offx, offz = PET_OFFSETS[slot % len(PET_OFFSETS)]
                wx, wz = rot_y_point(offx, offz, pyaw)
                tx, tz = px + wx, pz + wz
                want_yaw = pyaw
            key = (str(p.get("id")), slot)
            cur = self._pet_tracks.get(key)
            if cur is None:
                sx_, sz_, syaw = tx, tz, want_yaw
            else:
                sx_ = cur[0] + (tx - cur[0]) * k
                sz_ = cur[1] + (tz - cur[1]) * k
                syaw = lerp_angle(cur[2], want_yaw, k)
            self._pet_tracks[key] = [sx_, sz_, syaw]
            self.renderer.draw_pet(pet.get("rarity", "common"), sx_, py + dy, sz_, syaw, slot, t,
                                   scale=scale, species=species)

    def draw(self):
        w, h = rl.get_screen_width(), rl.get_screen_height()
        t = rl.get_time()
        rl.clear_background(rl.BLACK)
        draw_sky(w, h, SKY_WORLD, sun_xy=(0.80, 0.20), clouds=True, t=t)
        camera = self._camera()
        self.shader.apply(camera, self.renderer.light)
        rl.begin_mode_3d(camera)
        self.renderer.draw_static(camera, t)
        snap = self.snapshot
        if snap:
            gold_nodes = snap.get("gold", [])
            self.renderer.draw_gold(gold_nodes, t, hover_id=None)
            players = sorted(snap.get("players", []), key=lambda p: p.get("id", ""))
            for p in players:
                is_local = p.get("id") == self.player_id
                if is_local and self._pos_inited:
                    px, py, pz, pyaw = self.pos[0], self.pos[1], self.pos[2], self.yaw
                    moving, phase = self.moving, self.walk_phase
                else:
                    px, py, pz = float(p["x"]), float(p["y"]), float(p["z"])
                    pyaw = float(p["yaw"])
                    moving = bool(p.get("moving"))
                    phase = t * 9.5 + (sum(ord(ch) for ch in str(p.get("id"))) % 7)
                self.renderer.draw_character(int(p.get("color", 0)), px, py, pz, pyaw, phase, moving, t,
                                             skateboard=bool(p.get("skate")))
                self._draw_player_pets(p, px, py, pz, pyaw, t)
            if self.hovered_id:
                node = next((n for n in gold_nodes if n.get("id") == self.hovered_id), None)
                if node is not None:
                    r = self._node_radius(node) * (0.95 + 0.06 * math.sin(t * 7.0))
                    rl.draw_model_ex(self.renderer.ring_model, rl.Vector3(node["x"], 0.045, node["z"]),
                                     rl.Vector3(0, 1, 0), t * 80.0, rl.Vector3(r, 1.0, r), rl.WHITE)
        rl.end_mode_3d()

        # 2B katman
        self._draw_world_labels(camera)
        self._draw_effects_2d(camera)
        if self.welcome is not None and not (self.fatal_error or self.disconnected):
            self._draw_hud(camera)
        if self.welcome is None and not self.fatal_error and not self.disconnected:
            self._draw_connecting()
        if (self.egg_panel_open and self.egg_result is None and self.welcome is not None
                and not self.fatal_error and not self.disconnected):
            self._draw_pet_panel()
        if (self.egg_result is not None and self.welcome is not None
                and not self.fatal_error and not self.disconnected):
            self._draw_egg_modal()
        if (self.leaderboard_open and self.egg_result is None and self.welcome is not None
                and not self.fatal_error and not self.disconnected):
            self._draw_leaderboard()
        if ((self.trade is not None or self.trade_incoming is not None) and self.welcome is not None
                and not self.fatal_error and not self.disconnected):
            self._draw_trade()
        if self.pause_open and self.welcome is not None and not self.fatal_error and not self.disconnected:
            self._draw_pause()
        if self.fatal_error or self.disconnected:
            self._draw_fatal()
        self._draw_toasts()

    # ------------------------------------------------------------- 3B -> 2B projeksiyon
    def _project(self, camera, x, y, z, width, height):
        fwd_x = camera.target.x - camera.position.x
        fwd_y = camera.target.y - camera.position.y
        fwd_z = camera.target.z - camera.position.z
        vx, vy, vz = x - camera.position.x, y - camera.position.y, z - camera.position.z
        depth = vx * fwd_x + vy * fwd_y + vz * fwd_z
        if depth <= 0.15:
            return None
        sp = rl.get_world_to_screen(rl.Vector3(x, y, z), camera)
        v = ui.to_virtual(sp.x, sp.y)
        if v[0] < -140 or v[0] > ui.BASE_W + 140 or v[1] < -80 or v[1] > ui.BASE_H + 80:
            return None
        dist = math.sqrt(vx * vx + vy * vy + vz * vz)
        return v[0], v[1], dist

    def _draw_world_labels(self, camera):
        snap = self.snapshot
        if not snap or not self._pos_inited:
            return
        w, h = rl.get_screen_width(), rl.get_screen_height()
        labels = []
        for p in snap.get("players", []):
            is_local = p.get("id") == self.player_id
            if is_local:
                x, y, z = self.pos[0], self.pos[1], self.pos[2]
            else:
                x, y, z = float(p["x"]), float(p["y"]), float(p["z"])
            pr = self._project(camera, x, y + 2.38, z, w, h)
            if pr is None:
                continue
            labels.append({"kind": "name", "vx": pr[0], "vy": pr[1], "dist": pr[2], "local": is_local,
                           "name": p.get("name", "Oyuncu"), "color": int(p.get("color", 0))})
        for node in snap.get("gold", []):
            d_player = math.hypot(self.pos[0] - float(node["x"]), self.pos[2] - float(node["z"]))
            if d_player > 27.0 and node.get("id") != self.hovered_id:
                continue
            kind = node.get("kind", "pile")
            tier = int(node.get("tier", 0))
            vkind, vtier = self._node_visual(node)
            if vkind == "pile":
                top = (0.42, 0.72, 1.0, 1.36, 1.8)[max(0, min(4, vtier))]
            elif vkind == "chest":
                top = 1.3 * (1.0 + 0.07 * vtier)
            else:
                top = 1.42 * (1.0 + 0.06 * vtier)
            if node.get("huge"):
                top *= float(node.get("scale_factor") or 1.0)
            pr = self._project(camera, float(node["x"]), top + 0.42, float(node["z"]), w, h)
            if pr is None:
                continue
            labels.append({"kind": "gold", "vx": pr[0], "vy": pr[1], "dist": pr[2],
                           "node": node, "hover": node.get("id") == self.hovered_id,
                           "near": d_player <= 12.0})
        labels.sort(key=lambda l: -l["dist"])
        for lb in labels:
            if lb["kind"] == "name":
                self._draw_name_label(lb)
            else:
                self._draw_gold_label(lb)
        # Geçit ve tüccar tabelaları (havada asılı)
        me = self._me() or {}
        bonus = int(me.get("pet_slot_bonus", 0) or 0)
        signs = [
            (layout.GATE_ARCH_X - 0.2, 4.4, layout.GATE_Z,
             "ORMAN BÖLGESİ" if self._gate_unlocked() else "KİLİTLİ GEÇİT",
             "Geçit açık · yürüyerek geç" if self._gate_unlocked()
             else f"{fmt_int(layout.GATE_COST)} altın ile açılır",
             self._gate_unlocked(), ui.c((176, 236, 198))),
            (layout.ICE_GATE_X, 4.4, layout.ICE_GATE_Z,
             "BUZ DÜNYASI" if self._ice_gate_unlocked() else "KİLİTLİ BUZ GEÇİDİ",
             "Geçit açık · yürüyerek geç" if self._ice_gate_unlocked()
             else f"{fmt_int(layout.ICE_GATE_COST)} altın ile açılır",
             self._ice_gate_unlocked(), ui.c((170, 225, 255))),
            (layout.DIGI_GATE_X, 4.4, layout.DIGI_GATE_Z,
             "DİJİTAL DÜNYA" if self._digital_gate_unlocked() else "KİLİTLİ DİJİTAL GEÇİT",
             "Geçit açık · yürüyerek geç" if self._digital_gate_unlocked()
             else f"{fmt_int(layout.DIGI_GATE_COST)} altın ile açılır",
             self._digital_gate_unlocked(), ui.c((120, 215, 255))),
        ]
        if math.hypot(self.pos[0] - layout.SLOT_MERCHANT_X, self.pos[2] - layout.SLOT_MERCHANT_Z) <= 22.0:
            signs.append((layout.SLOT_MERCHANT_X, 3.1, layout.SLOT_MERCHANT_Z, "PET YUVASI TÜCCARI",
                          f"E: +1 yuva · {fmt_int(economy.slot_cost(bonus))} altın", True, ui.GOLD_BRIGHT))
        if math.hypot(self.pos[0] - layout.SKATE_MERCHANT_X, self.pos[2] - layout.SKATE_MERCHANT_Z) <= 22.0:
            skate_sub = ("E: kaykayı tak/çıkar" if me.get("has_skateboard")
                         else f"E: kaykay al · {fmt_int(SKATEBOARD_COST)} altın")
            signs.append((layout.SKATE_MERCHANT_X, 3.1, layout.SKATE_MERCHANT_Z, "KAYKAY TÜCCARI",
                          skate_sub, True, ui.c((170, 225, 255))))
        for sx3, sy3, sz3, title, sub, unlocked, title_col in signs:
            gp = self._project(camera, sx3, sy3, sz3, w, h)
            if gp is None:
                continue
            tw = max(ui.measure(title, 15.0, "bold")[0], ui.measure(sub, 12.5, "body")[0])
            pw, ph_ = tw + 36.0, 52.0
            gx, gy = gp[0] - pw / 2.0, gp[1] - ph_
            fill = ui.c((22, 28, 24, 220)) if unlocked else ui.c((28, 22, 20, 236))
            border = ui.c((110, 200, 150, 190)) if unlocked else ui.c((255, 180, 78, 220))
            ui.panel(gx, gy, pw, ph_, fill=fill, border=border, radius=12.0, shadow=True, line=1.4)
            ui.text_center(title, gp[0], gy + 7.0, 15.0, title_col if unlocked else ui.GOLD,
                           "bold", spacing=0.6)
            ui.text_center(sub, gp[0], gy + 28.0, 12.5, ui.CREAM_DIM, "body")

    def _draw_name_label(self, lb):
        size = max(12.0, min(19.0, 21.0 - lb["dist"] * 0.13))
        name = lb["name"]
        if len(name) > 18:
            name = name[:17] + "…"
        label = (name + "  ·  SEN") if lb["local"] else name
        tw, th = ui.measure(label, size, "bold")
        pad_x, pad_h = 13.0, th + 10.0
        dot_w = 0.0 if lb["local"] else 14.0
        pw = tw + pad_x * 2 + dot_w
        x = lb["vx"] - pw / 2.0
        y = lb["vy"] - pad_h - 4.0
        if lb["local"]:
            ui.panel(x, y, pw, pad_h, fill=ui.GOLD, border=ui.c((255, 244, 200, 220)), radius=pad_h / 2.0,
                     shadow=True, line=1.2)
            ui.text(label, x + pad_x, y + 5.0, size, ui.GOLD_INK, "bold")
        else:
            ui.panel(x, y, pw, pad_h, fill=ui.c((20, 23, 30, 228)), border=ui.c((255, 255, 255, 62)),
                     radius=pad_h / 2.0, shadow=True, line=1.2)
            col = PLAYER_COLORS[lb["color"] % len(PLAYER_COLORS)]
            rl.draw_circle(int(ui.UI.ox + (x + pad_x + 4.0) * ui.UI.s),
                           int(ui.UI.oy + (y + pad_h / 2.0) * ui.UI.s), max(1.0, 4.2 * ui.UI.s),
                           to_rl_color(col))
            ui.text(label, x + pad_x + dot_w, y + 5.0, size, ui.CREAM, "bold")

    def _draw_gold_label(self, lb):
        node = lb["node"]
        amount_s = fmt_int(node.get("amount", 0))
        name = str(node.get("name", "Altın"))
        core = f"{amount_s} altın"
        hovered = lb["hover"]
        size = 15.0 if hovered else (13.0 if lb["near"] else 11.5)
        sub_size = 11.0 if hovered else 10.0
        tw, th = ui.measure(core, size, "bold")
        nw, nh = ui.measure(name, sub_size, "body")
        two_line = hovered or lb["near"]
        inner_w = max(tw + 20.0, nw) if two_line else tw + 20.0
        pw = inner_w + 22.0
        ph = (th + 6.0 + (nh + 2.0 if two_line else 0.0)) + 12.0
        x = lb["vx"] - pw / 2.0
        y = lb["vy"] - ph - 4.0
        border = ui.c((255, 202, 84, 235)) if hovered else ui.c((255, 196, 64, 110 if lb["near"] else 55))
        fill = ui.c((28, 25, 20, 242)) if hovered else ui.c((22, 23, 27, 205 if lb["near"] else 150))
        ui.panel(x, y, pw, ph, fill=fill, border=border, radius=10.0, shadow=hovered or lb["near"],
                 line=1.6 if hovered else 1.0)
        if two_line:
            ui.text_center(name, lb["vx"], y + 6.0, sub_size,
                           ui.c((232, 212, 172, 255 if hovered else 200)), "body")
            c_y = y + 8.0 + nh + 2.0
        else:
            c_y = y + 6.0
        icon_x = x + 16.0
        icon_cy = c_y + th / 2.0
        rl.draw_circle(int(ui.UI.ox + icon_x * ui.UI.s), int(ui.UI.oy + icon_cy * ui.UI.s), 5.0 * ui.UI.s, ui.GOLD)
        rl.draw_circle(int(ui.UI.ox + (icon_x - 1.2) * ui.UI.s), int(ui.UI.oy + (icon_cy - 1.2) * ui.UI.s),
                       2.2 * ui.UI.s, ui.GOLD_BRIGHT)
        ui.text(core, x + 27.0, c_y + 1.0, size, ui.GOLD_BRIGHT if hovered else ui.GOLD, "bold")
        if not hovered and lb["near"]:
            cap = max(1, int(node.get("capacity", 1)))
            frac = int(node.get("amount", 0)) / cap
            ui.progress_bar(x + 10.0, y + ph - 6.0, pw - 20.0, 3.0, frac, fill=ui.GOLD,
                            bg=ui.c((255, 255, 255, 26)))

    def _draw_pet_fx(self, camera):
        w, h = rl.get_screen_width(), rl.get_screen_height()
        s = ui.UI.s
        for fx in self.pet_fx:
            t = max(0.0, min(1.0, fx["age"] / max(0.01, fx["ttl"])))
            p0 = self._project(camera, fx["x"], fx["y"], fx["z"], w, h)
            p1 = self._project(camera, fx["x"] + fx["radius"], fx["y"], fx["z"], w, h)
            if p0 is None or p1 is None:
                continue
            rx = abs(p1[0] - p0[0])
            if rx < 0.5:
                continue
            col = fx["color"]
            alpha = int(235 * (1.0 - t) ** 0.8)
            sx = ui.UI.ox + p0[0] * s
            sy = ui.UI.oy + p0[1] * s
            c = ui.c(col, alpha)
            if fx["kind"] == "ring":
                grow = 0.35 + 1.15 * t
                rrx, rry = rx * grow * s, rx * grow * 0.42 * s
                segs = 22
                pts = [rl.Vector2(sx + math.cos(2 * math.pi * i / segs) * rrx,
                                  sy + math.sin(2 * math.pi * i / segs) * rry) for i in range(segs + 1)]
                for i in range(segs):
                    rl.draw_line_ex(pts[i], pts[i + 1], max(1.2, 2.6 * (1.0 - t) * s), c)
            elif fx["kind"] in ("fire", "frost"):
                po = self._project(camera, fx.get("ox", fx["x"]), fx.get("oy", fx["y"]), fx.get("oz", fx["z"]), w, h)
                if po is None:
                    continue
                ox_s, oy_s = ui.UI.ox + po[0] * s, ui.UI.oy + po[1] * s
                for j in range(11):
                    fk = (j / 10.0 + t * 0.7) % 1.0
                    sway = math.sin(t * 26.0 + j * 1.7 + fx.get("seed", 0)) * 0.05 * fk
                    px_ = ox_s + (sx - ox_s) * fk + (sy - oy_s) * sway
                    py_ = oy_s + (sy - oy_s) * fk + sway * 30.0
                    rad = max(1.5, (rx * 0.055 + rx * 0.15 * fk) * s)
                    core_a = int(220 * (1.0 - 0.55 * t))
                    if fx["kind"] == "frost":
                        outer_c, mid_c, core_c = (70, 170, 240), (140, 220, 255), (240, 252, 255)
                    else:
                        outer_c, mid_c, core_c = (230, 70, 36), (255, 138, 44), (255, 232, 130)
                    rl.draw_circle(int(px_), int(py_), rad * 1.35, ui.c(outer_c, int(core_a * 0.55)))
                    rl.draw_circle(int(px_), int(py_), rad * 0.98, ui.c(mid_c, core_a))
                    rl.draw_circle(int(px_), int(py_), rad * 0.52, ui.c(core_c, min(255, int(core_a * 1.15))))
            elif fx["kind"] == "slash":
                grow = 0.45 + 0.75 * t
                lines = max(1, fx.get("lines", 3))
                length = rx * grow * 1.25 * s
                ca, sa = math.cos(0.55), math.sin(0.55)
                for j in range(lines):
                    off = (j - (lines - 1) / 2.0) * rx * 0.30 * s
                    ox, oy = sx - sa * off, sy + ca * off
                    rl.draw_line_ex(rl.Vector2(ox - ca * length * 0.5, oy - sa * length * 0.5),
                                    rl.Vector2(ox + ca * length * 0.5, oy + sa * length * 0.5),
                                    max(1.2, 3.2 * (1.0 - 0.5 * t) * s), c)
            else:  # burst
                n = max(4, fx.get("lines", 6))
                r_in = rx * 0.22 * s
                r_out = rx * (0.45 + 0.95 * t) * s
                for j in range(n):
                    a = 2 * math.pi * j / n + fx.get("seed", 0) * 0.37
                    ca, sa = math.cos(a), math.sin(a)
                    rl.draw_line_ex(rl.Vector2(sx + ca * r_in, sy + sa * r_in * 0.5),
                                    rl.Vector2(sx + ca * r_out, sy + sa * r_out * 0.5),
                                    max(1.2, 2.4 * (1.0 - t) * s), c)
                rl.draw_circle(int(sx), int(sy), max(1.0, rx * (0.20 + 0.25 * t) * s), c)

    def _draw_effects_2d(self, camera):
        w, h = rl.get_screen_width(), rl.get_screen_height()
        self._draw_pet_fx(camera)
        for s in self.sparkles:
            pr = self._project(camera, s["x"], s["y"], s["z"], w, h)
            if pr is None:
                continue
            life = max(0.0, 1.0 - s["life"] / max(0.01, s["ttl"]))
            r = max(0.8, s["size"] * (0.5 + 0.5 * life))
            col = s["color"]
            rl.draw_circle(int(ui.UI.ox + pr[0] * ui.UI.s), int(ui.UI.oy + pr[1] * ui.UI.s), r * ui.UI.s,
                           ui.c(col, int(230 * life)))
        for ft in self.floating:
            t = ft["age"] / max(0.01, ft["ttl"])
            pr = self._project(camera, ft["x"], ft["y"] + t * 1.1, ft["z"], w, h)
            if pr is None:
                continue
            alpha = int(255 * (1.0 - t * t))
            size = 26.0 * (1.0 - 0.15 * t)
            sx, sy = ui.UI.ox + pr[0] * ui.UI.s, ui.UI.oy + pr[1] * ui.UI.s
            rl.draw_text_ex(ui._f("title"), ft["text"], rl.Vector2(sx - 1.5 * ui.UI.s, sy + 2.0 * ui.UI.s),
                            size * ui.UI.s, 0.0, ui.c((60, 34, 4), int(alpha * 0.85)))
            rl.draw_text_ex(ui._f("title"), ft["text"], rl.Vector2(sx, sy), size * ui.UI.s, 0.0,
                            ui.c(ft["color"], alpha))

    # ------------------------------------------------------------- HUD
    def _draw_hud(self, camera):
        me = self._me()
        if me is None:
            self._hud_blocks = []
            return
        blocks = []
        # ---- Sol üst: oyuncu kartı
        cx, cy, cw, ch = 24.0, 20.0, 388.0, 102.0
        ui.panel(cx, cy, cw, ch, fill=ui.c((21, 24, 31, 226)), border=ui.c((255, 255, 255, 34)), radius=16, shadow=True)
        blocks.append((cx, cy, cw, ch))
        pcol = PLAYER_COLORS[int(me.get("color", 0)) % len(PLAYER_COLORS)]
        rl.draw_circle(int(ui.UI.ox + (cx + 24.0) * ui.UI.s), int(ui.UI.oy + (cy + 25.0) * ui.UI.s), 6.0 * ui.UI.s,
                       to_rl_color(pcol))
        name = str(me.get("name", self.local_name))
        if len(name) > 18:
            name = name[:17] + "…"
        ui.text(name, cx + 38.0, cy + 12.0, 19.0, ui.CREAM, "bold")
        if self.is_host:
            ui.badge("HOST", cx + cw - 66.0, cy + 12.0, ui.c((255, 196, 64, 38)), ui.GOLD, size=11, pad_x=8, pad_y=3,
                     border=ui.c((255, 196, 64, 130)))
        ui.coin(cx + 26.0, cy + 64.0, 15.0)
        gold_s = fmt_int(me.get("gold", 0))
        ui.text(gold_s, cx + 50.0, cy + 42.0, 30.0, ui.GOLD_BRIGHT, "title")
        gw, _ = ui.measure(gold_s, 30.0, "title")
        ui.text("ALTIN", cx + 54.0 + gw, cy + 64.0, 11.0, ui.MUTED, "bold")
        gain = economy.click_gain(me.get("pets", []), me.get("equipped", []), self._slot_limit(me))
        bw, bh = 150.0, 38.0
        bx, by = cx + cw - bw - 14.0, cy + 48.0
        ui.panel(bx, by, bw, bh, fill=ui.c((255, 196, 64, 24)), border=ui.c((255, 196, 64, 105)), radius=12.0)
        ui.pet_icon(bx + 22.0, by + 20.0, 7.5, economy.pet_visual("tavsan")[2], "rabbit")
        ui.text(f"Tık başına +{gain}", bx + 38.0, by + 9.0, 14.0, ui.CREAM, "bold")

        # ---- Üst orta: dünya / HydrogenNET kartı
        world = (self.snapshot or {}).get("world", {})
        wname = str(world.get("name", "Dünya"))
        if len(wname) > 26:
            wname = wname[:25] + "…"
        pcount = int(world.get("players", 1))
        pmax = int(world.get("max_players", MAX_PLAYERS))
        addr = f"{self.client.host}:{self.client.port}"
        mid_txt, right_txt = "HydrogenNET", f"{pcount}/{pmax} oyuncu"
        lw, _ = ui.measure(wname, 17.0, "bold")
        mw, _ = ui.measure(mid_txt, 13.0, "bold")
        rw, _ = ui.measure(right_txt, 13.0, "body")
        aw, _ = ui.measure(addr, 12.0, "mono")
        total_w = min(800.0, lw + 18 + 12 + mw + 16 + rw + 16 + aw + 30)
        tx = 640.0 - total_w / 2.0
        ty, th = 20.0, 42.0
        ui.panel(tx, ty, total_w, th, fill=ui.c((21, 24, 31, 220)), border=ui.c((255, 255, 255, 32)), radius=14.0,
                 shadow=True)
        blocks.append((tx, ty, total_w, th))
        cur = tx + 16.0
        ui.text(wname, cur, ty + 10.0, 17.0, ui.CREAM, "bold")
        cur += lw + 16.0
        ui.line(cur - 8.0, ty + 13.0, cur - 8.0, ty + 29.0, ui.c((255, 255, 255, 36)), 1.0)
        rl.draw_circle(int(ui.UI.ox + (cur + 4.0) * ui.UI.s), int(ui.UI.oy + (ty + 21.0) * ui.UI.s), 4.0 * ui.UI.s,
                       ui.GREEN if self.client.connected else ui.CORAL)
        ui.text(mid_txt, cur + 14.0, ty + 13.0, 13.0, ui.c((184, 232, 196)), "bold")
        cur += 14.0 + mw + 16.0
        ui.text(right_txt, cur, ty + 13.0, 13.0, ui.CREAM_DIM, "body")
        if tx + total_w - (cur + rw) >= aw + 22.0:
            cur += rw + 14.0
            ui.line(cur - 8.0, ty + 13.0, cur - 8.0, ty + 29.0, ui.c((255, 255, 255, 30)), 1.0)
            ui.text(addr, cur, ty + 13.0, 12.0, ui.MUTED, "mono")

        # ---- Sağ üst: kaybolan altın sayacı
        respawn_n = int((self.snapshot or {}).get("respawn_count", 0) or 0)
        if respawn_n > 0:
            nxt = (self.snapshot or {}).get("next_respawn_in")
            rw2, rh2 = 266.0, 58.0
            rx2, ry2 = 1280.0 - 24.0 - rw2, 20.0
            ui.panel(rx2, ry2, rw2, rh2, fill=ui.c((26, 24, 21, 225)), border=ui.c((255, 196, 64, 80)), radius=14.0,
                     shadow=True)
            blocks.append((rx2, ry2, rw2, rh2))
            ccx, ccy = rx2 + 26.0, ry2 + 29.0
            rl.draw_ring(rl.Vector2(ui.UI.ox + ccx * ui.UI.s, ui.UI.oy + ccy * ui.UI.s), 8.5 * ui.UI.s, 11.0 * ui.UI.s,
                         0, 360, 24, ui.GOLD)
            ui.line(ccx, ccy, ccx, ccy - 6.5, ui.GOLD_BRIGHT, 2.0)
            ui.line(ccx, ccy, ccx + 4.5, ccy + 2.5, ui.GOLD_BRIGHT, 2.0)
            ui.text(f"Kaybolan altın: {respawn_n}", rx2 + 48.0, ry2 + 10.0, 14.0, ui.GOLD_BRIGHT, "bold")
            sub = (f"En yakını {float(nxt):.0f} sn sonra yeni yerde" if nxt is not None
                   else "10 sn sonra yeni yerde çıkar")
            ui.text(sub, rx2 + 48.0, ry2 + 31.0, 12.0, ui.CREAM_DIM, "body")

        # ---- Sol alt: kontrol ipuçları
        items = [("WASD", "Hareket"), ("Sağ Tık", "Kamera"), ("Sol Tık", "Altın kaz"), ("E", "Envanter / Kasa"),
                 ("ESC", "Menü")]
        widths = []
        total = 14.0
        for key, desc in items:
            kw = max(30.0, ui.measure(key, 12.5, "bold")[0] + 16.0)
            dw = ui.measure(desc, 12.5, "body")[0]
            widths.append((kw, dw))
            total += kw + 6.0 + dw + 16.0
        hx, hy, hh = 24.0, 720.0 - 24.0 - 36.0, 36.0
        ui.panel(hx, hy, total, hh, fill=ui.c((19, 22, 28, 200)), border=ui.c((255, 255, 255, 26)), radius=12.0)
        blocks.append((hx, hy, total, hh))
        cur = hx + 14.0
        for (key, desc), (kw, dw) in zip(items, widths):
            ui.panel(cur, hy + 6.0, kw, 24.0, fill=ui.c((255, 255, 255, 24)), border=ui.c((255, 255, 255, 70)),
                     radius=6.0, line=1.0)
            ui.text_center(key, cur + kw / 2.0, hy + 10.0, 12.5, ui.CREAM, "bold")
            ui.text(desc, cur + kw + 6.0, hy + 10.0, 12.5, ui.CREAM_DIM, "body")
            cur += kw + 6.0 + dw + 16.0

        # ---- Sağ alt: takılı pet yuvaları (tıklanınca panel açılır)
        slot_n = self._slot_limit(me)
        qw, qh, gap = 58.0, 62.0, 8.0
        if slot_n > 3:
            qw = max(40.0, (560.0 - (slot_n - 1) * gap) / slot_n)
        slots_w = slot_n * qw + (slot_n - 1) * gap
        qx = 1280.0 - 24.0 - slots_w - 46.0
        qy = 720.0 - 24.0 - qh
        ui.panel(qx - 46.0, qy, 46.0, qh, fill=ui.c((19, 22, 28, 205)), border=ui.c((255, 255, 255, 28)), radius=12.0)
        ui.text_center("E", qx - 23.0, qy + 14.0, 17.0, ui.GOLD, "bold")
        ui.text_center("Petler", qx - 23.0, qy + 37.0, 9.5, ui.CREAM_DIM, "body")
        blocks.append((qx - 46.0, qy, slots_w + 46.0, qh))
        hover_any = False
        pets_by_uid = {str(pet.get("uid")): pet for pet in me.get("pets", [])}
        equipped = me.get("equipped", [])
        for i in range(slot_n):
            sx = qx + i * (qw + gap)
            hov = ui.hover(sx, qy, qw, qh)
            hover_any = hover_any or hov
            pet = pets_by_uid.get(str(equipped[i])) if i < len(equipped) else None
            off_y = -2.0 if hov else 0.0
            if pet:
                rcol = PET_SLOT_COLORS.get(pet.get("rarity", "common"), (236, 190, 132))
                ui.panel(sx, qy + off_y, qw, qh, fill=ui.c((26, 30, 38, 236)),
                         border=ui.c((rcol[0], rcol[1], rcol[2], 190 if hov else 120)), radius=13.0, shadow=hov,
                         line=1.5)
                sp, _rar, pal = economy.pet_visual(pet)
                ui.pet_icon(sx + qw / 2.0, qy + off_y + 26.0, 12.5, pal, sp)
                ui.text_center(f"+{int(pet.get('bonus', 0))}", sx + qw / 2.0, qy + 41.0, 12.5, ui.GOLD_BRIGHT, "bold")
            else:
                ui.panel(sx, qy + off_y, qw, qh, fill=ui.c((24, 27, 34, 200)),
                         border=ui.c((255, 255, 255, 44 if hov else 26)), radius=13.0, line=1.2)
                ui.pet_icon(sx + qw / 2.0, qy + 26.0, 12.0, GRAY_PET_PALETTE, "cat", alpha=110)
                ui.text_center("boş", sx + qw / 2.0, qy + 42.0, 11.0, ui.MUTED, "body")
        modal_open = (self.pause_open or self.leaderboard_open or self.trade is not None
                      or self.trade_incoming is not None or self.egg_panel_open or self.egg_result is not None)
        if hover_any and not modal_open and rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            self._open_egg_panel()
            self._hud_blocks = blocks
            return

        # ---- Alt orta: kasa / geçit etkileşim ipucu
        if not self.egg_panel_open:
            prompt = None
            icon_pet = "tavsan"
            near_crate = layout.nearest_egg_crate(self.pos[0], self.pos[2])
            if near_crate is not None:
                infos = {c["id"]: c for c in economy.crate_infos()}
                cinfo = infos.get(near_crate, {})
                cname = str(cinfo.get("name", near_crate))
                icon_pet = str(cinfo.get("icon_pet", "tavsan"))
                prompt = (f"{cname}  ·  E ile aç", (30, 26, 18, 236), (255, 196, 64, 180), ui.GOLD_BRIGHT)
            elif layout.near_digital_gate(self.pos[0], self.pos[2]) and not self._digital_gate_unlocked():
                gold = int(me.get("gold", 0))
                icon_pet = "ddos_pet"
                if gold >= layout.DIGI_GATE_COST:
                    prompt = (f"Dijital Geçidi Aç  ·  E  ({fmt_int(layout.DIGI_GATE_COST)} altın)",
                              (18, 26, 48, 236), (90, 200, 255, 190), ui.c((170, 230, 255)))
                else:
                    prompt = (f"Dijital geçit kilitli  ·  {fmt_int(layout.DIGI_GATE_COST)} altın gerekli (elinde {fmt_int(gold)})",
                              (32, 22, 22, 236), (228, 110, 80, 190), ui.c((255, 170, 144)))
            elif layout.near_ice_gate(self.pos[0], self.pos[2]) and not self._ice_gate_unlocked():
                gold = int(me.get("gold", 0))
                icon_pet = "ayaz_ejderi"
                if gold >= layout.ICE_GATE_COST:
                    prompt = (f"Buz Geçidini Aç  ·  E  ({fmt_int(layout.ICE_GATE_COST)} altın)",
                              (18, 30, 42, 236), (140, 210, 250, 190), ui.c((190, 235, 255)))
                else:
                    prompt = (f"Buz geçidi kilitli  ·  {fmt_int(layout.ICE_GATE_COST)} altın gerekli (elinde {fmt_int(gold)})",
                              (32, 22, 22, 236), (228, 110, 80, 190), ui.c((255, 170, 144)))
            elif layout.near_gate(self.pos[0], self.pos[2]) and not self._gate_unlocked():
                gold = int(me.get("gold", 0))
                icon_pet = "dragon"
                if gold >= layout.GATE_COST:
                    prompt = (f"Geçidi Aç  ·  E  ({fmt_int(layout.GATE_COST)} altın)",
                              (30, 26, 18, 236), (255, 196, 64, 190), ui.GOLD_BRIGHT)
                else:
                    prompt = (f"Geçit kilitli  ·  {fmt_int(layout.GATE_COST)} altın gerekli (elinde {fmt_int(gold)})",
                              (32, 22, 22, 236), (228, 110, 80, 190), ui.c((255, 170, 144)))
            elif layout.near_slot_merchant(self.pos[0], self.pos[2]):
                gold = int(me.get("gold", 0))
                bonus = int(me.get("pet_slot_bonus", 0) or 0)
                cost = economy.slot_cost(bonus)
                icon_pet = "papagan"
                if gold >= cost:
                    prompt = (f"Pet Yuvası Tüccarı  ·  E: +1 yuva  ({fmt_int(cost)} altın)",
                              (22, 34, 26, 236), (110, 200, 150, 190), ui.c((190, 240, 205)))
                else:
                    prompt = (f"Pet Yuvası Tüccarı  ·  sonraki yuva {fmt_int(cost)} altın (elinde {fmt_int(gold)})",
                              (32, 22, 22, 236), (228, 110, 80, 190), ui.c((255, 170, 144)))
            elif layout.near_skate_merchant(self.pos[0], self.pos[2]):
                gold = int(me.get("gold", 0))
                icon_pet = "penguen"
                if me.get("has_skateboard"):
                    prompt = (f"Kaykay Tüccarı  ·  E: kaykayı {'çıkar' if me.get('skate') else 'tak'}",
                              (18, 30, 42, 236), (140, 210, 250, 190), ui.c((190, 235, 255)))
                elif gold >= SKATEBOARD_COST:
                    prompt = (f"Kaykay Tüccarı  ·  E: kaykay al  ({fmt_int(SKATEBOARD_COST)} altın)",
                              (18, 30, 42, 236), (140, 210, 250, 190), ui.c((190, 235, 255)))
                else:
                    prompt = (f"Kaykay Tüccarı  ·  kaykay {fmt_int(SKATEBOARD_COST)} altın (elinde {fmt_int(gold)})",
                              (32, 22, 22, 236), (228, 110, 80, 190), ui.c((255, 170, 144)))
            if prompt is not None:
                label, bg, brd, tcol = prompt
                tw, th = ui.measure(label, 14.0, "bold")
                pw = tw + 66.0
                px, py = 640.0 - pw / 2.0, 720.0 - 24.0 - 40.0
                ui.panel(px, py, pw, 40.0, fill=ui.c(bg), border=ui.c(brd), radius=20.0, shadow=True, line=1.5)
                ico_sp = economy.pet_visual(icon_pet)[0]
                ui.pet_icon(px + 26.0, py + 21.0, 9.0, economy.pet_visual(icon_pet)[2], ico_sp)
                ui.text(label, px + 46.0, py + 10.0, 14.0, tcol, "bold")
                blocks.append((px, py, pw, 40.0))
        self._hud_blocks = blocks

    # ------------------------------------------------------------- pet paneli
    def _draw_pet_panel(self):
        me = self._me()
        if me is None:
            return
        if self.crate_panel is not None:
            self._draw_crate_panel(me)
            return
        ui.scrim(120)
        px, py, pw, ph = 236.0, 22.0, 808.0, 676.0
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 255, 255, 48)), radius=22.0,
                 shadow=True, line=1.4)
        rl.draw_circle(int(ui.UI.ox + (px + 44.0) * ui.UI.s), int(ui.UI.oy + (py + 42.0) * ui.UI.s), 24.0 * ui.UI.s,
                       ui.c((255, 196, 64, 32)))
        ui.pet_icon(px + 44.0, py + 44.0, 13.0, economy.pet_visual("tavsan")[2], "rabbit")
        ui.text("Envanter", px + 80.0, py + 12.0, 26.0, ui.CREAM, "title")
        ui.text("Petlerini tak/çıkar, sat veya ara  ·  Yeni kasa için kasadaki E'ye bas",
                px + 82.0, py + 50.0, 12.5, ui.CREAM_DIM, "body")
        if ui.button("egg_panel_close", px + pw - 138.0, py + 22.0, 112.0, 38.0, "Kapat  [E]", variant="secondary",
                     size=15.0):
            self.egg_panel_open = False
            self.crate_panel = None
            ui.clear_focus()
            return

        slot_limit = self._slot_limit(me)
        equipped = [str(u) for u in me.get("equipped", [])][:slot_limit]
        pets = list(me.get("pets", []))
        by_uid = {str(pet.get("uid")): pet for pet in pets}
        bonus_slots = int(me.get("pet_slot_bonus", 0) or 0)
        ui.text("TAKILI PETLER", px + 30.0, py + 88.0, 13.0, ui.GOLD, "bold", spacing=1.2)
        if ui.button("equip_strongest", px + 196.0, py + 82.0, 208.0, 30.0, "En Güçlüleri Tak",
                     variant="primary", size=13.0, radius=9.0, enabled=bool(pets)):
            self.client.send_intent({"t": "equip_strongest"})
            return
        ui.text_right(f"{len(equipped)}/{slot_limit} yuva dolu  ·  sonraki yuva "
                      f"{fmt_int(economy.slot_cost(bonus_slots))} (orman tüccarı)",
                      px + pw - 30.0, py + 88.0, 13.0, ui.MUTED, "body")
        card_w = (pw - 56.0 - 24.0) / 3.0
        card_h = 122.0
        eq_cols = 3
        eq_rows = max(1, (slot_limit + eq_cols - 1) // eq_cols)
        for slot in range(slot_limit):
            sx = px + 28.0 + (slot % eq_cols) * (card_w + 12.0)
            cy = py + 112.0 + (slot // eq_cols) * (card_h + 10.0)
            uid = equipped[slot] if slot < len(equipped) else None
            pet = by_uid.get(uid) if uid else None
            if pet:
                rcol = PET_SLOT_COLORS.get(pet.get("rarity", "common"), (236, 190, 132))
                ui.panel(sx, cy, card_w, card_h, fill=ui.c((35, 40, 50, 238)),
                         border=ui.c((rcol[0], rcol[1], rcol[2], 150)), radius=14.0, line=1.4)
                rl.draw_circle(int(ui.UI.ox + (sx + 38.0) * ui.UI.s), int(ui.UI.oy + (cy + 36.0) * ui.UI.s),
                               25.0 * ui.UI.s, ui.c((rcol[0], rcol[1], rcol[2], 34)))
                sp, _rar, pal = economy.pet_visual(pet)
                ui.pet_icon(sx + 38.0, cy + 38.0, 15.0, pal, sp)
                ui.text(str(pet.get("name", "Pet")), sx + 70.0, cy + 13.0, 16.5, ui.CREAM, "bold")
                info = economy.RARITY_LABELS.get(pet.get("rarity", "common"), "Normal")
                ui.badge(info, sx + 70.0, cy + 37.0, ui.c((rcol[0], rcol[1], rcol[2], 240)), ui.INK, size=10.5,
                         pad_x=7, pad_y=2)
                ui.text(f"+{int(pet.get('bonus', 0))} altın / tık", sx + 70.0, cy + 62.0, 12.0, ui.GOLD_BRIGHT,
                        "bold")
                half_w = (card_w - 36.0) / 2.0
                if ui.button(f"unequip_{uid}", sx + 12.0, cy + 88.0, half_w, 28.0, "Çıkar",
                             variant="secondary", size=12.0, radius=8.0):
                    self.client.send_intent({"t": "unequip", "pet": uid})
                    return
                sell_price = economy.pet_sell_price(pet)
                if ui.button(f"sell_eq_{uid}", sx + 24.0 + half_w, cy + 88.0, half_w, 28.0, f"Sat {sell_price}",
                             variant="secondary", size=12.0, radius=8.0):
                    self.client.send_intent({"t": "sell", "pet": uid})
                    return
            else:
                ui.panel(sx, cy, card_w, card_h, fill=ui.c((27, 31, 39, 205)), border=ui.c((255, 255, 255, 30)),
                         radius=14.0, line=1.2)
                ui.pet_icon(sx + card_w / 2.0, cy + 44.0, 17.0, GRAY_PET_PALETTE, "cat", alpha=100)
                ui.text_center("Boş yuva", sx + card_w / 2.0, cy + 80.0, 13.5, ui.MUTED, "body")
                ui.text_center(f"{slot + 1}. yuva", sx + card_w / 2.0, cy + 99.0, 11.0, ui.c((120, 116, 108)),
                               "body")

        inv_y = py + 112.0 + eq_rows * (card_h + 10.0) + 4.0

        # ---- Envanter: kategori sekmeleri + arama + nadirliğe göre sıralı liste
        all_inv = economy.inventory(pets, equipped)
        q = self.inv_search.strip().lower()
        counts = {"all": len(all_inv)}
        for pet in all_inv:
            sp = economy.pet_visual(pet)[0]
            counts[sp] = counts.get(sp, 0) + 1
        categories = [("all", "Tümü")]
        for sp_key, sp_label in (("rabbit", "Tavşan"), ("fox", "Tilki"), ("cat", "Kedi"),
                                 ("monkey", "Maymun"), ("tiger", "Kaplan"),
                                 ("lion", "Aslan"), ("dino", "Dinozor"),
                                 ("roach", "Hamam Böceği"), ("centipede", "Kırkayak"),
                                 ("scorpion", "Akrep"), ("sandworm", "Kum Solucanı"),
                                 ("parrot", "Papağan"), ("gecko", "Gekko"),
                                 ("anaconda", "Anakonda"), ("dragon", "Ejderha"),
                                 ("penguin", "Penguen"), ("seal", "Fok"), ("walrus", "Mors"),
                                 ("snowowl", "Kar Baykuşu"), ("polarbear", "Kutup Ayısı"),
                                 ("frostwyrm", "Ayaz Ejderi"), ("python", "Python"),
                                 ("discord", "Discord"), ("ddos", "DDOS")):
            if counts.get(sp_key, 0) > 0 or self.inv_filter == sp_key:
                categories.append((sp_key, sp_label))
        if self.inv_filter not in {key for key, _lbl in categories}:
            self.inv_filter = "all"
        filtered = []
        for pet in all_inv:
            sp = economy.pet_visual(pet)[0]
            if self.inv_filter != "all" and sp != self.inv_filter:
                continue
            if q and q not in str(pet.get("name", "")).lower():
                continue
            filtered.append(pet)
        filtered.sort(key=lambda p: (-economy.rarity_rank(p.get("rarity", "common")),
                                     -int(p.get("bonus", 0)), str(p.get("name", "")), str(p.get("uid", ""))))
        ui.text("ENVANTER", px + 30.0, inv_y, 13.0, ui.GOLD, "bold", spacing=1.2)
        search_w = 220.0
        search_x = px + pw - 28.0 - search_w
        ui.text_right(f"{len(filtered)}/{len(all_inv)} pet  ·  nadirliğe göre sıralı", search_x - 12.0, inv_y + 2.0,
                      11.5, ui.MUTED, "body")
        self.inv_search, search_submit = ui.text_input("inv_search", search_x, inv_y - 6.0, search_w, 30.0,
                                                        self.inv_search, placeholder="Pet ara...", max_len=18,
                                                        size=13.0)
        if search_submit:
            ui.clear_focus()
        chip_x = px + 28.0
        chip_y = inv_y + 30.0
        for key, lbl in categories:
            cw_ = max(46.0, ui.measure(lbl, 11.0, "bold")[0] + 16.0)
            if chip_x + cw_ > px + pw - 28.0:
                break
            if ui.button(f"inv_cat_{key}", chip_x, chip_y, cw_, 27.0, lbl,
                         variant="primary" if self.inv_filter == key else "secondary", size=11.0, radius=13.5):
                self.inv_filter = key
                self.egg_scroll = 0.0
            chip_x += cw_ + 5.0
        area_x, area_y, area_w = px + 28.0, inv_y + 68.0, pw - 56.0
        area_h = max(110.0, (py + ph - 24.0) - area_y)
        col_gap, row_gap = 12.0, 10.0
        icw = (area_w - col_gap) / 2.0
        ich = 74.0
        rows = (len(filtered) + 1) // 2
        content_h = rows * (ich + row_gap) - row_gap if rows else 0.0
        max_scroll = max(0.0, content_h - area_h)
        if ui.hover(area_x, area_y, area_w, area_h):
            wheel = ui.mouse_wheel()
            if abs(wheel) > 0.001:
                self.egg_scroll -= wheel * 52.0
        self.egg_scroll = max(0.0, min(max_scroll, self.egg_scroll))
        if not filtered:
            msg = ("Envanterin boş. Kasa başına gidip E'ye basarak yumurta açabilirsin." if not all_inv
                   else "Bu filtre/aramayla eşleşen pet yok.")
            ui.text_center(msg, px + pw / 2.0, area_y + 150.0, 14.0, ui.MUTED, "body")
        else:
            sc_x = int(ui.UI.ox + area_x * ui.UI.s)
            sc_y = int(ui.UI.oy + area_y * ui.UI.s)
            sc_w = max(1, int(area_w * ui.UI.s))
            sc_h = max(1, int(area_h * ui.UI.s))
            rl.begin_scissor_mode(sc_x, sc_y, sc_w, sc_h)
            clicked_uid = None
            sell_uid = None
            for idx, pet in enumerate(filtered):
                row = idx // 2
                col = idx % 2
                card_y = area_y + row * (ich + row_gap) - self.egg_scroll
                if card_y + ich < area_y - 2.0 or card_y > area_y + area_h + 2.0:
                    continue
                card_x = area_x + col * (icw + col_gap)
                uid = str(pet.get("uid"))
                rcol = PET_SLOT_COLORS.get(pet.get("rarity", "common"), (236, 190, 132))
                ui.panel(card_x, card_y, icw, ich, fill=ui.c((34, 39, 48, 240)), border=ui.c((255, 255, 255, 28)),
                         radius=12.0, line=1.2)
                rl.draw_circle(int(ui.UI.ox + (card_x + 34.0) * ui.UI.s), int(ui.UI.oy + (card_y + 37.0) * ui.UI.s),
                               22.0 * ui.UI.s, ui.c((rcol[0], rcol[1], rcol[2], 36)))
                sp, _rar, pal = economy.pet_visual(pet)
                ui.pet_icon(card_x + 34.0, card_y + 39.0, 13.5, pal, sp)
                name = str(pet.get("name", "Pet"))
                if len(name) > 14:
                    name = name[:13] + "…"
                ui.text(name, card_x + 62.0, card_y + 9.0, 15.0, ui.CREAM, "bold")
                rname = economy.RARITY_LABELS.get(pet.get("rarity", "common"), "Normal")
                ui.text(f"{rname}  ·  +{int(pet.get('bonus', 0))} altın/tık", card_x + 62.0, card_y + 32.0, 11.0,
                        ui.c((rcol[0], rcol[1], rcol[2])), "body")
                ui.text(f"Satış: {economy.pet_sell_price(pet)} altın", card_x + 62.0, card_y + 49.0, 10.5,
                        ui.MUTED, "body")
                if ui.button(f"equip_{uid}", card_x + icw - 142.0, card_y + 20.0, 62.0, 34.0, "Tak",
                             variant="primary", size=13.0, radius=9.0, enabled=len(equipped) < slot_limit):
                    clicked_uid = uid
                if ui.button(f"sell_{uid}", card_x + icw - 74.0, card_y + 20.0, 64.0, 34.0, "Sat",
                             variant="secondary", size=13.0, radius=9.0):
                    sell_uid = uid
            rl.end_scissor_mode()
            if clicked_uid is not None:
                self.client.send_intent({"t": "equip", "pet": clicked_uid})
                return
            if sell_uid is not None:
                self.client.send_intent({"t": "sell", "pet": sell_uid})
                return
            if max_scroll > 0.5 and area_y + area_h + 20.0 < py + ph:
                ui.text_center("Fare tekerleği ile kaydır", px + pw / 2.0, area_y + area_h + 8.0, 11.0, ui.MUTED,
                               "body")

    def _draw_crate_panel(self, me):
        crate_id = self.crate_panel or "standart"
        crate = economy.get_crate(crate_id)
        infos = {c["id"]: c for c in economy.crate_infos()}
        info = infos.get(crate_id, {})
        px, py, pw, ph = 236.0, 22.0, 808.0, 676.0
        ui.scrim(120)
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 255, 255, 48)), radius=22.0,
                 shadow=True, line=1.4)
        gold = int(me.get("gold", 0))
        near = layout.near_egg_crate(self.pos[0], self.pos[2], crate_id)
        acc = tuple(crate.get("accent") or (236, 190, 132))
        cost = int(crate["cost"])
        icon_pet = info.get("icon_pet", crate["pet_ids"][-1])
        ui.panel(px + 24.0, py + 18.0, 56.0, 56.0, fill=ui.c((acc[0], acc[1], acc[2], 26)),
                 border=ui.c((acc[0], acc[1], acc[2], 110)), radius=16.0, line=1.3)
        ui.pet_icon(px + 52.0, py + 48.0, 15.0, economy.pet_visual(icon_pet)[2], info.get("icon", "rabbit"))
        ui.text(str(crate["name"]), px + 94.0, py + 12.0, 27.0, ui.CREAM, "title")
        ui.text(f"{crate['desc']}  ·  {economy.odds_text(crate_id)}", px + 96.0, py + 50.0, 12.5,
                ui.CREAM_DIM, "body")
        if ui.button("crate_back", px + pw - 250.0, py + 22.0, 106.0, 38.0, "<  Envanter", variant="secondary",
                     size=14.0):
            self.crate_panel = None
            ui.clear_focus()
            return
        if ui.button("crate_close", px + pw - 136.0, py + 22.0, 110.0, 38.0, "Kapat  [E]", variant="secondary",
                     size=14.5):
            self.egg_panel_open = False
            self.crate_panel = None
            ui.clear_focus()
            return
        # Kasa özet şeridi
        ui.panel(px + 28.0, py + 82.0, pw - 56.0, 40.0, fill=ui.c((255, 255, 255, 10)),
                 border=ui.c((acc[0], acc[1], acc[2], 70)), radius=12.0, line=1.1)
        ui.text(f"Kasa fiyatı: {cost} altın", px + 46.0, py + 95.0, 13.0, ui.GOLD_BRIGHT, "bold")
        ui.text_center("Her petin çıkma oranı aşağıda listelenmiştir", px + pw / 2.0 + 30.0, py + 95.0, 12.0,
                       ui.MUTED, "body")
        ui.text_right(f"Altının: {fmt_int(gold)}", px + pw - 46.0, py + 95.0, 12.5, ui.CREAM_DIM, "bold")

        pet_ids = list(crate["pet_ids"])
        weights = list(crate["weights"])
        total_w = float(sum(weights)) or 1.0
        row_x, row_w, row_h, gap = px + 28.0, pw - 56.0, 92.0, 8.0
        row_y = py + 136.0
        for pid, weight in zip(pet_ids, weights):
            pdef = economy.pet_def(pid)
            pcol = tuple(pdef.get("rarity_color") or (236, 190, 132))
            species, rarity, palette = economy.pet_visual(pid)
            ui.panel(row_x, row_y, row_w, row_h, fill=ui.c((32, 37, 47, 234)),
                     border=ui.c((pcol[0], pcol[1], pcol[2], 110)), radius=14.0, line=1.25)
            rl.draw_circle(int(ui.UI.ox + (row_x + 52.0) * ui.UI.s), int(ui.UI.oy + (row_y + row_h / 2.0) * ui.UI.s),
                           32.0 * ui.UI.s, ui.c((pcol[0], pcol[1], pcol[2], 34)))
            ui.pet_icon(row_x + 52.0, row_y + row_h / 2.0 + 2.0, 19.0, palette, species)
            name = str(pdef.get("name", pid))
            ui.text(name, row_x + 98.0, row_y + 10.0, 19.0, ui.CREAM, "bold")
            nw, _ = ui.measure(name, 19.0, "bold")
            rname = economy.RARITY_LABELS.get(rarity, "Normal")
            ui.badge(rname, row_x + 98.0 + nw + 10.0, row_y + 14.0, ui.c((pcol[0], pcol[1], pcol[2], 240)),
                     ui.INK, size=10.5, pad_x=7, pad_y=2)
            ui.text(f"+{int(pdef.get('bonus', 0))} altın / tık   ·   Satış {economy.pet_sell_price(pid)} altın",
                    row_x + 98.0, row_y + 40.0, 12.5, ui.GOLD_BRIGHT, "bold")
            desc = str(pdef.get("desc", ""))
            if len(desc) > 62:
                desc = desc[:60] + "…"
            ui.text(desc, row_x + 98.0, row_y + 63.0, 11.5, ui.CREAM_DIM, "body")
            pct = weight / total_w * 100.0
            pct_s = f"%{pct:.1f}".rstrip("0").rstrip(".")
            ui.text_right(pct_s, row_x + row_w - 24.0, row_y + 12.0, 25.0, ui.CREAM, "title")
            ui.text_right("çıkma oranı", row_x + row_w - 24.0, row_y + 47.0, 10.5, ui.MUTED, "body")
            row_y += row_h + gap

        can1 = bool(near and gold >= cost)
        can3 = bool(near and gold >= cost * 3)
        if not near:
            hint = f"{crate['name']} açmak için kasanın yanına yaklaş."
        elif gold < cost:
            hint = f"Yetersiz altın — {cost - gold} altın daha kazan."
        else:
            hint = f"Tek seferde 1 veya 3 yumurta açabilirsin  ·  {fmt_int(gold)} altının var"
        ui.text_center(hint, px + pw / 2.0, py + ph - 128.0, 12.0,
                       ui.MUTED if not can1 else ui.CREAM_DIM, "body")
        half_w = (pw - 56.0 - 14.0) / 2.0
        if ui.button(f"crate_buy_{crate_id}", px + 28.0, py + ph - 88.0, half_w, 54.0,
                     f"Yumurta Aç  ·  {fmt_int(cost)} altın", variant="primary", enabled=can1, size=18.5):
            self.client.send_intent({"t": "buy_egg", "crate": crate_id})
            return
        if ui.button(f"crate_buy3_{crate_id}", px + 28.0 + half_w + 14.0, py + ph - 88.0, half_w, 54.0,
                     f"3 Defa Aç  ·  {fmt_int(cost * 3)} altın", variant="teal", enabled=can3, size=18.5):
            self.client.send_intent({"t": "buy_egg", "crate": crate_id, "count": 3})
            return

    # ------------------------------------------------------------- yumurta sonucu
    def _draw_egg_hatch_anim(self, cx, cy, anim, rcol, accent):
        X = lambda v: ui.UI.ox + v * ui.UI.s
        Y = lambda v: ui.UI.oy + v * ui.UI.s
        S = lambda v: v * ui.UI.s
        for rr, aa in ((86, 16), (68, 28)):
            rl.draw_circle(int(X(cx)), int(Y(cy)), S(rr), ui.c(rcol, aa))
        crack_t = 0.68
        shell_c = (255, 244, 214)
        shell_d = (226, 208, 170)
        if anim < crack_t:
            k = max(0.0, min(1.0, anim / crack_t))
            amp = 1.5 + 11.0 * k * k
            ox = math.sin(anim * 47.0) * amp
            ey = cy + 4.0 + 4.0 * math.sin(anim * 31.0) * (0.3 + k)
            ex = cx + ox
            rl.draw_ellipse(int(X(ex)), int(Y(ey)), S(45), S(56), ui.c(shell_c))
            rl.draw_ellipse(int(X(ex)), int(Y(ey + 10.0)), S(39), S(44), ui.c(shell_d, 110))
            rl.draw_ellipse(int(X(ex)), int(Y(ey - 8.0)), S(38), S(40), ui.c((255, 252, 236), 160))
            for dx, dy, rx, ry in ((-18, -18, 10, 7), (16, -6, 11, 8), (-8, 22, 10, 7), (18, 28, 8, 6)):
                rl.draw_ellipse(int(X(ex + dx)), int(Y(ey + dy)), S(rx), S(ry), ui.c(accent, 210))
            ck = max(0.0, (k - 0.22) / 0.78)
            if ck > 0.02:
                pts = [(-4, -54), (2, -34), (-10, -22), (4, -8), (-6, 6), (8, 18), (-2, 34)]
                n_seg = max(1, int(round((len(pts) - 1) * ck)))
                crack_col = ui.c((96, 70, 44), 235)
                for i in range(n_seg):
                    a, b = pts[i], pts[i + 1]
                    rl.draw_line_ex(rl.Vector2(X(ex + a[0]), Y(ey + a[1])),
                                    rl.Vector2(X(ex + b[0]), Y(ey + b[1])), max(1.5, 2.6 * ui.UI.s), crack_col)
                if ck > 0.6:
                    rl.draw_line_ex(rl.Vector2(X(ex + 4), Y(ey - 8)), rl.Vector2(X(ex + 22), Y(ey - 20)),
                                    max(1.5, 2.4 * ui.UI.s), crack_col)
        else:
            k = max(0.0, min(1.0, (anim - crack_t) / max(0.01, EGG_ANIM_TIME - crack_t)))
            rl.draw_circle(int(X(cx)), int(Y(cy)), S(62 + 30 * k), ui.c((255, 252, 232), int(150 * (1.0 - k))))
            for rr, aa in ((90 + 18 * k, int(42 * (1 - k))), (72, int(60 * (1 - k)))):
                rl.draw_circle(int(X(cx)), int(Y(cy)), S(rr), ui.c(rcol, max(0, aa)))
            for i in range(9):
                ang = i * (2 * math.pi / 9) + 0.35
                dist = 32.0 + 96.0 * k
                px_ = cx + math.cos(ang) * dist
                py_ = cy + math.sin(ang) * dist * 0.82 - 28.0 * k * k
                sz = 10.0 * (1.0 - 0.25 * k)
                rot = ang + k * 5.0
                pts = []
                for j in range(3):
                    a2 = rot + j * 2.094 + (0.5 if i % 2 else -0.4)
                    pts.append(rl.Vector2(X(px_ + math.cos(a2) * sz), Y(py_ + math.sin(a2) * sz * 0.9)))
                rl.draw_triangle(pts[0], pts[1], pts[2], ui.c(shell_c if i % 2 else accent, 255))
            grow = max(0.0, min(1.0, k * 2.1))
            e = 1.0 + 0.16 * math.sin(grow * math.pi)
            rad = 27.0 * (0.35 + 0.65 * grow) * e
            rl.draw_circle(int(X(cx)), int(Y(cy)), S(56), ui.c(rcol))
            rl.draw_circle(int(X(cx)), int(Y(cy)), S(50), ui.c((30, 34, 42)))
            sp, _rar, pal = economy.pet_visual(self.egg_result.get("pet") or {})
            if grow > 0.05:
                ui.pet_icon(cx, cy + 2.0, rad, pal, sp, alpha=int(255 * min(1.0, grow * 1.4)))

    def _draw_egg_modal(self):
        ev = self.egg_result
        pet = ev.get("pet") or {}
        rarity = pet.get("rarity") or ev.get("rarity") or "common"
        rcol = PET_SLOT_COLORS.get(rarity, (236, 190, 132))
        info = economy.pet_def(pet.get("pet_id", "tavsan"))
        crate_id = str(ev.get("crate") or "standart")
        crate_cost = int(ev.get("cost") or economy.get_crate(crate_id)["cost"])
        accent = tuple(economy.get_crate(crate_id).get("accent") or (236, 190, 132))
        t = rl.get_time()
        anim = float(self.egg_anim)
        ui.scrim(150)
        if anim > 0.62:
            conf_cols = [rcol, (255, 226, 128), (255, 255, 255), (232, 110, 88), (96, 168, 210)]
            rng = random.Random(1337 + int(ev.get("bonus", 0)) * 17)
            for i in range(34):
                bx = rng.uniform(390, 890)
                by = rng.uniform(70, 650)
                ph = rng.uniform(0, 6.28)
                sp = rng.uniform(0.5, 1.4)
                x = bx + math.sin(t * 1.2 * sp + ph) * 16
                y = by + math.cos(t * 0.9 * sp + ph) * 10
                col = conf_cols[i % len(conf_cols)]
                rl.draw_rectangle_pro(
                    rl.Rectangle(ui.UI.ox + x * ui.UI.s, ui.UI.oy + y * ui.UI.s, 7.0 * ui.UI.s, 4.0 * ui.UI.s),
                    rl.Vector2(0.5, 0.5), math.degrees(t * 80 * sp + ph), ui.c(col, 190))
        px, py, pw, ph = 396.0, 108.0, 488.0, 510.0
        ui.panel(px, py, pw, ph, fill=ui.c((23, 27, 34, 254)), border=ui.c((rcol[0], rcol[1], rcol[2], 190)),
                 radius=24.0, shadow=True, line=1.8)
        mcx, mcy = 640.0, py + 118.0
        if anim < EGG_ANIM_TIME:
            ui.text_center("YUMURTA AÇILIYOR", 640.0, py + 24.0, 13.0, ui.GOLD, "bold", spacing=2.2)
            self._draw_egg_hatch_anim(mcx, mcy, anim, rcol, accent)
            dots = "." * (1 + int(t * 3.5) % 3)
            ui.text_center(f"Kasa kırılıyor{dots}", 640.0, py + 330.0, 16.0, ui.CREAM_DIM, "body")
            ui.text_center("Atlamak için Enter / ESC", 640.0, py + 372.0, 11.5, ui.MUTED, "body")
            return
        ui.text_center("YUMURTA AÇILDI", 640.0, py + 24.0, 13.0, ui.GOLD, "bold", spacing=2.2)
        for rr, aa in ((78.0, 20), (64.0, 40)):
            rl.draw_circle(int(ui.UI.ox + mcx * ui.UI.s), int(ui.UI.oy + mcy * ui.UI.s), rr * ui.UI.s,
                           ui.c(rcol, aa))
        rl.draw_circle(int(ui.UI.ox + mcx * ui.UI.s), int(ui.UI.oy + mcy * ui.UI.s), 56.0 * ui.UI.s, ui.c(rcol))
        rl.draw_circle(int(ui.UI.ox + mcx * ui.UI.s), int(ui.UI.oy + mcy * ui.UI.s), 50.0 * ui.UI.s,
                       ui.c((30, 34, 42)))
        sp, _rar, pal = economy.pet_visual(pet)
        ui.pet_icon(mcx, mcy + 2.0, 27.0, pal, sp)
        ui.text_center(str(pet.get("name", ev.get("name", "Kedi"))), 640.0, py + 190.0, 36.0, ui.CREAM, "title")
        rname = economy.RARITY_LABELS.get(rarity, "Normal")
        bw, _ = ui.measure(rname.upper(), 12.0, "bold", spacing=1.0)
        bw += 28.0
        ui.panel(640.0 - bw / 2.0, py + 240.0, bw, 26.0, fill=ui.c(rcol), radius=13.0)
        ui.text_center(rname.upper(), 640.0, py + 244.0, 12.0, ui.INK, "bold", spacing=1.0)
        bonus_s = f"+{int(pet.get('bonus', ev.get('bonus', 0)))}"
        ui.text_center(bonus_s, 640.0, py + 276.0, 46.0, ui.GOLD_BRIGHT, "title")
        ui.text_center("altın / tık", 640.0, py + 326.0, 14.0, ui.CREAM_DIM, "body")
        lines = ui.wrap_text(info.get("desc", ""), 14.0, 390.0, "body")
        for i, ln in enumerate(lines[:2]):
            ui.text_center(ln, 640.0, py + 354.0 + i * 20.0, 14.0, ui.CREAM_DIM, "body")
        modal_limit = int(ev.get("pet_slots") or self._slot_limit())
        if ev.get("auto_equipped"):
            status = f"Otomatik takıldı  ·  {len(ev.get('equipped', []))}/{modal_limit} yuva dolu"
            scol = ui.TEAL
        else:
            status = f"Envanterde bekliyor  ·  yuvalar dolu (en fazla {modal_limit} pet takılır)"
            scol = ui.GOLD
        ui.text_center(status, 640.0, py + 399.0, 13.0, scol, "bold")
        me = self._me() or {}
        gold_now = int(me.get("gold", ev.get("gold", 0)))
        can_again = layout.near_egg_crate(self.pos[0], self.pos[2], crate_id) and gold_now >= crate_cost
        if ui.button("egg_modal_ok", px + 34.0, py + 434.0, 180.0, 50.0, "Devam Et", variant="primary", size=19.0):
            self._close_egg_result()
        if ui.button("egg_modal_again", px + 226.0, py + 434.0, pw - 260.0, 50.0,
                     f"Bir Daha Aç  ·  {crate_cost} altın", variant="secondary", enabled=can_again, size=16.0):
            self.client.send_intent({"t": "buy_egg", "crate": crate_id})
            self._close_egg_result()

    # ------------------------------------------------------------- liderlik tablosu
    def _draw_leaderboard(self):
        snap = self.snapshot or {}
        players = list(snap.get("players", []))
        players.sort(key=lambda p: (-int(p.get("gold", 0) or 0), str(p.get("name", ""))))
        world = snap.get("world") or {}
        rows = max(1, len(players))
        pw, ph = 664.0, 150.0 + rows * 56.0 + 48.0
        px, py = 640.0 - pw / 2.0, max(22.0, (720.0 - ph) / 2.0)
        ui.scrim(130)
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 196, 64, 110)), radius=22.0,
                 shadow=True, line=1.4)
        ui.text_center("LİDERLİK TABLOSU", 640.0, py + 18.0, 30.0, ui.CREAM, "title")
        ui.text_center(f"{world.get('name', 'Dünya')}  ·  altına göre sıralı  ·  Tab ile kapat",
                       640.0, py + 60.0, 12.5, ui.MUTED, "body")
        if ui.button("leaderboard_close", px + pw - 142.0, py + 16.0, 114.0, 36.0, "Kapat  [Tab]",
                     variant="secondary", size=13.5):
            self.leaderboard_open = False
            ui.clear_focus()
            return
        col_rank_x = px + 34.0
        col_name_x = px + 104.0
        col_gold_x = px + 330.0
        col_pet_x = px + 470.0
        col_gain_x = px + pw - 30.0
        head_y = py + 92.0
        ui.text("SIRA", col_rank_x, head_y, 12.0, ui.GOLD, "bold", spacing=1.0)
        ui.text("OYUNCU", col_name_x, head_y, 12.0, ui.GOLD, "bold", spacing=1.0)
        ui.text("ALTIN", col_gold_x, head_y, 12.0, ui.GOLD, "bold", spacing=1.0)
        ui.text("PETLER", col_pet_x, head_y, 12.0, ui.GOLD, "bold", spacing=1.0)
        ui.text_right("TIK GÜCÜ", col_gain_x, head_y, 12.0, ui.GOLD, "bold", spacing=1.0)
        ui.line(px + 28.0, head_y + 24.0, px + pw - 28.0, head_y + 24.0, ui.c((255, 255, 255, 36)), 1.0)
        rank_colors = {1: (255, 196, 64), 2: (196, 208, 224), 3: (216, 150, 92)}
        ry = head_y + 34.0
        if not players:
            ui.text_center("Oyuncu verisi bekleniyor...", 640.0, ry + 12.0, 14.0, ui.CREAM_DIM, "body")
            ry += 56.0
        for idx, p in enumerate(players, start=1):
            is_me = str(p.get("id")) == str(self.player_id)
            h = 48.0
            fill = ui.c((255, 196, 64, 26)) if is_me else ui.c((255, 255, 255, 10))
            brd = ui.c((255, 196, 64, 170)) if is_me else ui.c((255, 255, 255, 26))
            ui.panel(px + 24.0, ry, pw - 48.0, h, fill=fill, border=brd, radius=12.0, line=1.2)
            rcol = rank_colors.get(idx, (148, 140, 128))
            cxr, cyr = col_rank_x + 16.0, ry + h / 2.0
            rl.draw_circle(int(ui.UI.ox + cxr * ui.UI.s), int(ui.UI.oy + cyr * ui.UI.s), 17.0 * ui.UI.s,
                           ui.c((rcol[0], rcol[1], rcol[2], 235)))
            ui.text_center(str(idx), cxr, cyr - 9.0, 15.0, ui.INK, "bold")
            name = str(p.get("name", "Oyuncu"))
            if len(name) > 16:
                name = name[:15] + "…"
            if is_me:
                name += "  ·  SEN"
            pcol = PLAYER_COLORS[int(p.get("color", 0) or 0) % len(PLAYER_COLORS)]
            rl.draw_circle(int(ui.UI.ox + (col_name_x + 6.0) * ui.UI.s), int(ui.UI.oy + (ry + 24.0) * ui.UI.s),
                           5.0 * ui.UI.s, to_rl_color(pcol))
            ui.text(name, col_name_x + 18.0, ry + 13.0, 16.0, ui.CREAM, "bold")
            ui.coin(col_gold_x + 10.0, ry + 24.0, 9.0)
            ui.text(fmt_int(p.get("gold", 0)), col_gold_x + 26.0, ry + 11.0, 17.0, ui.GOLD_BRIGHT, "bold")
            pets = p.get("pets", []) or []
            equipped = p.get("equipped", []) or []
            ui.text(f"{len(pets)} pet  ·  {len(equipped)} takılı", col_pet_x, ry + 14.0, 13.5,
                    ui.CREAM_DIM, "body")
            gain = economy.click_gain(pets, equipped, self._slot_limit(p))
            gain_x = col_gain_x if is_me else col_gain_x - 96.0
            ui.text_right(f"+{gain}", gain_x, ry + 13.0, 16.0, ui.CREAM, "bold")
            if not is_me:
                if ui.button(f"trade_req_{p.get('id')}", col_gain_x - 88.0, ry + 9.0, 80.0, 30.0, "Takas",
                             variant="secondary", size=12.5, radius=8.0):
                    self.client.send_intent({"t": "trade_request", "target": str(p.get("id"))})
                    self.leaderboard_open = False
                    return
            ry += h + 8.0
        ui.text_center("Kapatmak için Tab tuşuna tekrar bas", 640.0, py + ph - 34.0, 12.0, ui.MUTED, "body")

    # ------------------------------------------------------------- takas
    def _draw_trade(self):
        def _short(name, n=16):
            name = str(name or "Pet")
            return name[:n - 1] + "…" if len(name) > n else name

        if self.trade_incoming is not None and self.trade is None:
            ev = self.trade_incoming
            ui.scrim(140)
            pw, ph = 470.0, 200.0
            px, py = 640.0 - pw / 2.0, 252.0
            ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 196, 64, 150)),
                     radius=20.0, shadow=True, line=1.4)
            ui.text_center("TAKAS TEKLİFİ", 640.0, py + 20.0, 25.0, ui.CREAM, "title")
            ui.text_center(f"{ev.get('from_name', 'Oyuncu')} seninle takas yapmak istiyor.",
                           640.0, py + 66.0, 15.5, ui.CREAM_DIM, "body")
            ui.text_center("Pet ve altın teklifini takas penceresinde seçeceksin.",
                           640.0, py + 94.0, 12.5, ui.MUTED, "body")
            if ui.button("trade_accept_incoming", px + 36.0, py + ph - 68.0, 180.0, 46.0, "Kabul Et",
                         variant="primary", size=16.5):
                self.client.send_intent({"t": "trade_accept", "session": ev.get("session")})
                self.trade_incoming = None
                return
            if ui.button("trade_decline_incoming", px + pw - 216.0, py + ph - 68.0, 180.0, 46.0, "Reddet",
                         variant="secondary", size=16.5):
                self.client.send_intent({"t": "trade_cancel", "session": ev.get("session")})
                self.trade_incoming = None
                return
            return

        ev = self.trade
        if ev is None:
            return
        me = self._me()
        if me is None:
            return
        other_id = str(ev.get("other_id") or "")
        other_p = next((p for p in (self.snapshot or {}).get("players", []) if str(p.get("id")) == other_id), None)
        my_by_uid = {str(p.get("uid")): p for p in me.get("pets", [])}
        other_by_uid = {str(p.get("uid")): p for p in (other_p.get("pets", []) if other_p else [])}
        other_name = str(ev.get("other_name") or (other_p or {}).get("name") or "Oyuncu")
        session = ev.get("session")

        ui.scrim(120)
        px, py, pw, ph = 236.0, 22.0, 808.0, 676.0
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 255, 255, 48)), radius=22.0,
                 shadow=True, line=1.4)
        ui.text_center("TAKAS", 640.0, py + 14.0, 27.0, ui.CREAM, "title")
        if ev.get("phase") == "pending":
            ui.text_center(f"{other_name} teklifini görüyor... Kapatmak için Vazgeç veya ESC.",
                           640.0, py + 54.0, 13.0, ui.MUTED, "body")
            ui.text_center("Karşı taraf kabul edince takas penceresi açılacak.",
                           640.0, py + 240.0, 16.0, ui.CREAM_DIM, "body")
            if ui.button("trade_cancel_pending", px + pw - 208.0, py + ph - 72.0, 180.0, 46.0,
                         "Vazgeç  [ESC]", variant="secondary", size=16.0):
                self.client.send_intent({"t": "trade_cancel", "session": session})
                self.trade = None
            return
        ui.text_center(f"{other_name} ile takas  ·  kalan süre {int(ev.get('expires_in') or 0)} sn",
                       640.0, py + 54.0, 12.5, ui.MUTED, "body")

        def _offer_box(bx, by, bw, title, uids, lookup, gold_amt, ready, mine):
            border = ui.c((255, 196, 64, 170)) if mine else ui.c((255, 255, 255, 40))
            ui.panel(bx, by, bw, 196.0, fill=ui.c((30, 35, 45, 240)), border=border, radius=14.0, line=1.3)
            ui.text(title, bx + 16.0, by + 10.0, 15.0, ui.CREAM, "bold")
            ui.text_right("HAZIR" if ready else "hazır değil", bx + bw - 16.0, by + 12.0, 12.5,
                          ui.c((110, 220, 160)) if ready else ui.MUTED, "bold")
            ry = by + 40.0
            if not uids:
                ui.text("Teklif yok", bx + 16.0, ry + 8.0, 13.5, ui.MUTED, "body")
            for uid in list(uids)[:4]:
                pet = lookup.get(str(uid))
                rcol = PET_SLOT_COLORS.get((pet or {}).get("rarity", "common"), (236, 190, 132))
                rl.draw_circle(int(ui.UI.ox + (bx + 36.0) * ui.UI.s), int(ui.UI.oy + (ry + 18.0) * ui.UI.s),
                               17.0 * ui.UI.s, ui.c((rcol[0], rcol[1], rcol[2], 40)))
                if pet is not None:
                    sp, _rar, pal = economy.pet_visual(pet)
                    ui.pet_icon(bx + 36.0, ry + 19.0, 11.0, pal, sp)
                    ui.text(_short(pet.get("name", "Pet")), bx + 62.0, ry + 4.0, 14.0, ui.CREAM, "bold")
                    rname = economy.RARITY_LABELS.get(pet.get("rarity", "common"), "Normal")
                    ui.text(f"{rname}  ·  +{int(pet.get('bonus', 0))} altın/tık", bx + 62.0, ry + 24.0, 11.0,
                            ui.MUTED, "body")
                else:
                    ui.text(f"Pet #{uid}", bx + 62.0, ry + 8.0, 14.0, ui.CREAM_DIM, "body")
                ry += 34.0
            if len(uids) > 4:
                ui.text(f"+{len(uids) - 4} pet daha", bx + 16.0, ry + 2.0, 11.5, ui.MUTED, "body")
            ui.coin(bx + 26.0, by + 196.0 - 22.0, 10.0)
            ui.text(f"{fmt_int(gold_amt)} altın teklif", bx + 44.0, by + 196.0 - 34.0, 14.5, ui.GOLD_BRIGHT, "bold")

        box_w = (pw - 84.0) / 2.0
        box_y = py + 84.0
        _offer_box(px + 28.0, box_y, box_w, _short(other_name, 20), ev.get("other_offer") or [],
                   other_by_uid, int(ev.get("other_gold") or 0), bool(ev.get("other_ready")), mine=False)
        _offer_box(px + 56.0 + box_w, box_y, box_w, "SENİN TEKLİFİN", ev.get("my_offer") or [],
                   my_by_uid, int(ev.get("my_gold") or 0), bool(ev.get("my_ready")), mine=True)
        ui.text_center("Teklif değişince iki tarafın hazır durumu sıfırlanır · takılı petler takas edilemez",
                       640.0, box_y + 204.0, 11.5, ui.MUTED, "body")

        equipped_uids = {str(u) for u in me.get("equipped", [])}
        inv = [p for p in me.get("pets", []) if str(p.get("uid")) not in equipped_uids]
        inv.sort(key=lambda p: (-int(p.get("bonus", 0) or 0), str(p.get("name", ""))))
        my_offer_set = {str(u) for u in (ev.get("my_offer") or [])}
        inv_y = box_y + 232.0
        ui.text("TAKAS'A EKLEYECEĞİN PETLER", px + 28.0, inv_y, 13.0, ui.GOLD, "bold", spacing=1.2)
        ui.text_right(f"{len(inv)} pet  ·  en güçlüler üstte", px + pw - 28.0, inv_y, 12.0, ui.MUTED, "body")
        area_x, area_y, area_w = px + 28.0, inv_y + 26.0, pw - 56.0
        area_h = (py + ph - 118.0) - area_y
        col_gap, row_gap, ich = 12.0, 8.0, 62.0
        icw = (area_w - col_gap) / 2.0
        rows = (len(inv) + 1) // 2
        content_h = rows * (ich + row_gap) - row_gap if rows else 0.0
        max_scroll = max(0.0, content_h - area_h)
        if ui.hover(area_x, area_y, area_w, area_h):
            wheel = ui.mouse_wheel()
            if abs(wheel) > 0.001:
                self.trade_scroll -= wheel * 52.0
        self.trade_scroll = max(0.0, min(max_scroll, self.trade_scroll))
        if not inv:
            ui.text_center("Takas edilebilecek (takılı olmayan) petin yok.",
                           px + pw / 2.0, area_y + 36.0, 14.0, ui.CREAM_DIM, "body")
        else:
            sc_x = int(ui.UI.ox + area_x * ui.UI.s)
            sc_y = int(ui.UI.oy + area_y * ui.UI.s)
            sc_w = max(1, int(area_w * ui.UI.s))
            sc_h = max(1, int(area_h * ui.UI.s))
            rl.begin_scissor_mode(sc_x, sc_y, sc_w, sc_h)
            for idx, pet in enumerate(inv):
                row, col = idx // 2, idx % 2
                card_y = area_y + row * (ich + row_gap) - self.trade_scroll
                if card_y + ich < area_y - 2.0 or card_y > area_y + area_h + 2.0:
                    continue
                card_x = area_x + col * (icw + col_gap)
                uid = str(pet.get("uid"))
                offered = uid in my_offer_set
                rcol = PET_SLOT_COLORS.get(pet.get("rarity", "common"), (236, 190, 132))
                ui.panel(card_x, card_y, icw, ich, fill=ui.c((34, 39, 48, 240)),
                         border=ui.c((rcol[0], rcol[1], rcol[2], 190 if offered else 80)), radius=12.0,
                         line=1.4 if offered else 1.1)
                rl.draw_circle(int(ui.UI.ox + (card_x + 31.0) * ui.UI.s), int(ui.UI.oy + (card_y + 31.0) * ui.UI.s),
                               19.0 * ui.UI.s, ui.c((rcol[0], rcol[1], rcol[2], 36)))
                sp, _rar, pal = economy.pet_visual(pet)
                ui.pet_icon(card_x + 31.0, card_y + 32.0, 12.0, pal, sp)
                ui.text(_short(pet.get("name", "Pet")), card_x + 60.0, card_y + 8.0, 15.0, ui.CREAM, "bold")
                rname = economy.RARITY_LABELS.get(pet.get("rarity", "common"), "Normal")
                ui.text(f"{rname}  ·  +{int(pet.get('bonus', 0))} altın/tık", card_x + 60.0, card_y + 32.0, 11.0,
                        ui.MUTED, "body")
                if ui.button(f"trade_offer_{uid}", card_x + icw - 104.0, card_y + 14.0, 92.0, 34.0,
                             "Çıkar" if offered else "Teklif Et",
                             variant="secondary" if offered else "primary", size=13.0, radius=9.0):
                    self.client.send_intent({"t": "trade_offer", "session": session,
                                             "pet": uid, "add": not offered})
                    rl.end_scissor_mode()
                    return
            rl.end_scissor_mode()
        # Altın teklifi + hazır / vazgeç
        gy = py + ph - 104.0
        ui.text(f"Altın teklifin: {fmt_int(ev.get('my_gold') or 0)}", px + 28.0, gy, 13.5, ui.GOLD_BRIGHT, "bold")
        gx = px + 28.0
        for label, delta in (("-100K", -100000), ("-10K", -10000), ("-1K", -1000),
                             ("+1K", 1000), ("+10K", 10000), ("+100K", 100000)):
            if ui.button(f"trade_gold_{label}", gx, gy + 26.0, 62.0, 34.0, label,
                         variant="secondary", size=12.5, radius=9.0):
                self.client.send_intent({"t": "trade_gold", "session": session, "delta": delta})
                return
            gx += 68.0
        if ui.button("trade_cancel_btn", px + pw - 178.0, gy + 26.0, 150.0, 36.0, "Vazgeç  [ESC]",
                     variant="secondary", size=14.5):
            self.client.send_intent({"t": "trade_cancel", "session": session})
            self.trade = None
            return
        my_ready = bool(ev.get("my_ready"))
        if ui.button("trade_ready_btn", px + pw - 378.0, gy + 26.0, 188.0, 36.0,
                     "Hazır Değilim" if my_ready else "Hazırım",
                     variant="teal" if my_ready else "primary", size=15.0):
            self.client.send_intent({"t": "trade_ready", "session": session, "ready": not my_ready})
            return

    # ------------------------------------------------------------- duraklatma
    def _draw_pause(self):
        ui.scrim(185)
        px, py, pw, ph = 420.0, 105.0, 440.0, 510.0
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 255, 255, 46)), radius=22.0,
                 shadow=True, line=1.4)
        ui.text_center("Duraklatıldı", 640.0, py + 24.0, 42.0, ui.CREAM, "title")
        world = (self.snapshot or {}).get("world", {})
        role = "Host · Sunucu sende" if self.is_host else "İstemci · HydrogenNET"
        ui.text_center(f"{world.get('name', 'Dünya')}  ·  {role}", 640.0, py + 80.0, 14.0, ui.CREAM_DIM, "body")
        ui.line(px + 28.0, py + 110.0, px + pw - 28.0, py + 110.0, ui.c((255, 255, 255, 30)), 1.0)
        rows = [("W A S D", "Hareket et (Shift: hızlı koş)"), ("Sağ Tık + Sürükle", "Kamerayı döndür"),
                ("Fare Tekerleği", "Yakınlaş / uzaklaş"), ("Sol Tık", "Yakındaki altın yığınına vur"),
                ("E · Tab · T", "Envanter / liderlik tablosu / takas teklifi"), ("ESC", "Duraklat / devam et")]
        for i, (k, d) in enumerate(rows):
            yy = py + 124.0 + i * 26.0
            ui.text(k, px + 34.0, yy, 13.0, ui.GOLD, "bold")
            ui.text(d, px + 178.0, yy, 13.0, ui.CREAM_DIM, "body")
        note = ("Host olarak çıkıyorsun: sunucu kapanır ve dünya kaydedilir." if self.is_host
                else "Dünyadan ayrılacaksın; altınların ve petlerin bu dünyada kayıtlı kalır.")
        ui.paragraph(note, px + 34.0, py + 292.0, 13.0, pw - 68.0, color=ui.MUTED, line_h=18.5)
        if ui.button("pause_resume", px + 34.0, py + 348.0, pw - 68.0, 52.0, "Devam Et", variant="primary",
                     size=21.0):
            self.pause_open = False
        exit_label = "Dünyayı Kaydet ve Çık" if self.is_host else "Dünyadan Ayrıl"
        if ui.button("pause_leave", px + 34.0, py + 414.0, pw - 68.0, 48.0, exit_label, variant="secondary",
                     size=17.0):
            self._leave("Dünya kaydedildi." if self.is_host else "Dünyadan ayrıldın.", "ok")

    # ------------------------------------------------------------- bağlantı durumları
    def _draw_connecting(self):
        ui.scrim(70)
        px, py, pw, ph = 470.0, 286.0, 340.0, 132.0
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 246)), border=ui.c((255, 196, 64, 120)), radius=18.0,
                 shadow=True, line=1.4)
        dots = "." * (1 + int(rl.get_time() * 2.5) % 3)
        ui.text_center(f"Bağlanıyor{dots}", 640.0, py + 24.0, 24.0, ui.CREAM, "title")
        ui.text_center(f"HydrogenNET  ·  {self.client.host}:{self.client.port}", 640.0, py + 72.0, 13.0,
                       ui.CREAM_DIM, "body")
        ui.text_center("Dünya verileri ve kimliğin doğrulanıyor", 640.0, py + 95.0, 12.0, ui.MUTED, "body")

    def _draw_fatal(self):
        ui.scrim(205)
        px, py, pw, ph = 380.0, 196.0, 520.0, 312.0
        ui.panel(px, py, pw, ph, fill=ui.c((23, 26, 33, 254)), border=ui.c((228, 96, 74, 150)), radius=22.0,
                 shadow=True, line=1.5)
        title = "Bağlantı Koptu" if self.disconnected else "Bağlanılamadı"
        ui.text_center(title, 640.0, py + 26.0, 36.0, ui.CREAM, "title")
        msg = self.fatal_error or "Sunucu ile bağlantı kesildi."
        lines = []
        for part in str(msg).split("\n"):
            lines.extend(ui.wrap_text(part, 15.0, pw - 76.0, "body"))
        if self.error_detail and self.error_detail not in str(msg):
            lines.extend(ui.wrap_text(self.error_detail, 13.0, pw - 76.0, "body"))
        for i, ln in enumerate(lines[:5]):
            ui.text_center(ln, 640.0, py + 92.0 + i * 23.0, 15.0, ui.CREAM_DIM, "body")
        extra = ("Bağlantı kesildiğinde ilerlemen dünyada kayıtlı kalır." if self.disconnected else
                 "Ana menüye dönüp tekrar deneyebilir veya doğrudan IP ile bağlanabilirsin.")
        ui.text_center(extra, 640.0, py + 208.0, 12.5, ui.MUTED, "body")
        if ui.button("fatal_back", px + 130.0, py + 244.0, pw - 260.0, 48.0, "Ana Menüye Dön", variant="primary",
                     size=19.0):
            self._leave("Bağlantı kapandı." if self.disconnected else None, "warn" if self.disconnected else "error")

    def _draw_toasts(self):
        if not self.toasts:
            return
        if self.pause_open or self.egg_result is not None:
            return
        # Bildirimler solda, oyuncu kartının altında görünür
        y = 134.0 if self.welcome is not None else 24.0
        if self.egg_panel_open:
            # Pet paneli açıkken yalnızca en yeni bildirim, sol altta görünür
            item = self.toasts[-1]
            ui.toast_box(item["text"], 0.0, 666.0, kind=item["kind"], max_width=560.0, left=24.0)
            return
        for item in self.toasts[-4:]:
            age = item["age"]
            if age < 0.18:
                y += (1.0 - age / 0.18) * 8.0
            h = ui.toast_box(item["text"], 0.0, y, kind=item["kind"], max_width=580.0, left=24.0)
            y += h + 8.0

    # ------------------------------------------------------------- çıkış
    def _leave(self, message=None, kind="info"):
        if self._closing:
            return
        self._closing = True
        try:
            self.client.close(send_bye=True)
        except Exception:
            pass
        if self.server is not None:
            try:
                self.server.stop()
            except Exception:
                pass
        self.on_exit(message, kind)



