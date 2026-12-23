# -*- coding: utf-8 -*-
"""Dünya yerleşimi (raylib'den bağımsız, sunucu ve istemci ortak kullanır).

Harita dört kaya duvarla çevrilidir. Güney duvarına yaslı kare konferans
salonu lobisinde 4 halı yol sonunda 4 yumurta kasası vardır. Doğu duvarındaki
kilitli geçit 150K altınla açılınca fiziksel olarak yürüyerek geçilen Yağmur
Ormanı bölgesine ulaşılır; orada daha fazla altın ve Yağmur Ormanı Kasası vardır.
Ormanın kuzeyindeki ikinci geçit 750K altınla açılır ve Buz Dünyası'na ulaşılır;
orada 3 buz kasası, kaykay tüccarı ve tam ortada dev bir para yığını bulunur.
Buzun kuzeyindeki üçüncü geçit 2.5M altınla açılır ve mavi-siyah temalı Dijital
Dünya'ya ulaşılır; zeminde 1/0 desenleri, tam ortada dev bir sandık ve Dijital
Yumurta kasası vardır. Yeni dünyalar bu zincire eklenir: ana -> orman -> buz ->
dijital (geçitler sırayla açılır).
"""
from __future__ import annotations

import math
import random

from config import GOLD_CAP, RESPAWN_SECONDS

# --------------------------------------------------------------------------- sınırlar
HALF_X = 54.0
MIN_Z = -53.0
MAX_Z = 53.6
WALL_X = 58.0
WALL_Z = -58.0

# --------------------------------------------------------------------------- lobi (güney duvarına yaslı kare salon)
LOBBY_X = 0.0
LOBBY_Z = 43.5
LOBBY_HALF_X = 14.0
LOBBY_HALF_Z = 11.0
LOBBY_RADIUS = 14.0  # geriye dönük uyumluluk
LOBBY_Y = 0.61
STEP_HALF_WIDTH = 9.0
STEP_START = 11.0
STEP_END = 12.95
SPAWN_X = 0.0
SPAWN_Z = 37.5
SPAWN_YAW = 0.0

# Salon içindeki dört kasa yan yana: standart, kraliyet, forest, çöl
EGG_STAND_XS = (-9.6, -3.2, 3.2, 9.6)
EGG_STAND_Z = 50.7
EGG_CRATE_IDS = ("standart", "kraliyet", "forest", "desert")
EGG_STAND_BLOCK_RADIUS = 1.0
EGG_STAND_RADII = (1.0, 1.1, 1.2, 1.15)
EGG_STATION_X = 0.0
EGG_STATION_Z = 50.7
EGG_INTERACT_RADIUS = 3.4
EGG_CRATE_REACH = 3.6

# Yağmur ormanı bölgesi (doğu duvarının arkasında, fiziksel olarak yürünen alan)
FOREST_MIN_X = 58.2
FOREST_MAX_X = 98.0
FOREST_MIN_Z = -14.0
FOREST_MAX_Z = 38.0
RAINFOREST_CRATE_X = 84.0
RAINFOREST_CRATE_Z = 24.0
RAINFOREST_CRATE_RADIUS = 1.35

# Doğu duvarındaki geçit
GATE_Z = 12.0
GATE_HALF = 2.35
GATE_X = 56.6
GATE_ARCH_X = 54.4
GATE_CORRIDOR_HALF = 1.85
GATE_COST = 150_000
GATE_REACH = 5.2

# Buz dünyası bölgesi (ormanın kuzeyinde, fiziksel olarak yürünen alan)
ICE_MIN_X = FOREST_MIN_X
ICE_MAX_X = FOREST_MAX_X
ICE_MIN_Z = -54.0
ICE_MAX_Z = -16.2
ICE_CENTER_X = (ICE_MIN_X + ICE_MAX_X) / 2.0
ICE_CENTER_Z = (ICE_MIN_Z + ICE_MAX_Z) / 2.0
ICE_CRATE_XS = (66.0, 78.1, 90.2)
ICE_CRATE_Z = -21.0
ICE_CRATE_IDS = ("ice", "snow", "frost")
ICE_CRATE_RADIUS = 1.25
CENTER_NODE_ID = "i999"
CENTER_RESPAWN_SECONDS = 30.0

# Orman kuzeyindeki buz geçidi (750K)
ICE_GATE_X = ICE_CENTER_X
ICE_GATE_Z = -15.1
ICE_GATE_HALF = 2.35
ICE_GATE_CORRIDOR_HALF = 1.85
ICE_GATE_COST = 750_000
ICE_GATE_REACH = 5.2

# Dijital dünya bölgesi (buzun kuzeyinde, fiziksel olarak yürünen alan)
DIGI_MIN_X = FOREST_MIN_X
DIGI_MAX_X = FOREST_MAX_X
DIGI_MIN_Z = -94.0
DIGI_MAX_Z = -56.2
DIGI_CENTER_X = (DIGI_MIN_X + DIGI_MAX_X) / 2.0
DIGI_CENTER_Z = (DIGI_MIN_Z + DIGI_MAX_Z) / 2.0
DIGI_CRATE_X = 66.0
DIGI_CRATE_Z = -62.0
DIGI_CRATE_RADIUS = 1.25
DIGI_CENTER_CHEST_ID = "d555"

# Buz kuzeyindeki dijital geçit (2.5M)
DIGI_GATE_X = DIGI_CENTER_X
DIGI_GATE_Z = -55.1
DIGI_GATE_CORRIDOR_HALF = 1.85
DIGI_GATE_COST = 2_500_000
DIGI_GATE_REACH = 5.2

# Tüccarlar: ormanda pet yuvası tüccarı, buzda kaykay tüccarı
SLOT_MERCHANT_X = 64.0
SLOT_MERCHANT_Z = 20.0
SLOT_MERCHANT_RADIUS = 1.45
SKATE_MERCHANT_X = 90.2
SKATE_MERCHANT_Z = -28.0
SKATE_MERCHANT_RADIUS = 1.45
MERCHANT_REACH = 3.8

CRATE_POSITIONS = {
    "standart": (EGG_STAND_XS[0], EGG_STAND_Z),
    "kraliyet": (EGG_STAND_XS[1], EGG_STAND_Z),
    "forest": (EGG_STAND_XS[2], EGG_STAND_Z),
    "desert": (EGG_STAND_XS[3], EGG_STAND_Z),
    "rainforest": (RAINFOREST_CRATE_X, RAINFOREST_CRATE_Z),
    "ice": (ICE_CRATE_XS[0], ICE_CRATE_Z),
    "snow": (ICE_CRATE_XS[1], ICE_CRATE_Z),
    "frost": (ICE_CRATE_XS[2], ICE_CRATE_Z),
    "digital": (DIGI_CRATE_X, DIGI_CRATE_Z),
}
CRATE_RADII = {
    "standart": EGG_STAND_RADII[0],
    "kraliyet": EGG_STAND_RADII[1],
    "forest": EGG_STAND_RADII[2],
    "desert": EGG_STAND_RADII[3],
    "rainforest": RAINFOREST_CRATE_RADIUS,
    "ice": ICE_CRATE_RADIUS,
    "snow": ICE_CRATE_RADIUS,
    "frost": ICE_CRATE_RADIUS,
    "digital": DIGI_CRATE_RADIUS,
}

# --------------------------------------------------------------------------- altın seviyeleri
PILE_CAPS = (50, 250, 900, 3500, 10000)
PILE_NAMES = ("Çakıl Yığını", "Altın Yığını", "Zengin Yığın", "Kral Yığını", "Efsane Yığını")
CHEST_CAPS = (400, 1200, 3000)
CHEST_NAMES = ("Tahta Altın Sandığı", "Süslü Altın Sandığı", "Kraliyet Altın Sandığı")
BARREL_CAPS = (250, 700, 1800)
BARREL_NAMES = ("Eski Altın Varili", "Dolu Altın Varili", "Usta Altın Varili")

GOLD_COUNTS = {
    "pile": {0: 10, 1: 8, 2: 5, 3: 3, 4: 1},
    "chest": {0: 2, 1: 2, 2: 1},
    "barrel": {0: 2, 1: 2, 2: 1},
}
FOREST_GOLD_COUNTS = {
    "pile": {3: 2, 4: 2},
    "chest": {0: 2, 1: 3, 2: 4},
    "barrel": {2: 2},
}
ICE_GOLD_COUNTS = {
    "pile": {2: 3, 3: 4, 4: 3},
    "chest": {1: 2, 2: 3},
    "barrel": {2: 3},
}
DIGITAL_GOLD_COUNTS = {
    "pile": {3: 4, 4: 3},
    "chest": {1: 3, 2: 3},
    "barrel": {2: 3},
}
# Her yeni dünyada altınların boyu büyümez; yalnızca Value (kapasitesi) artar.
ZONE_VALUE_MULT = {"main": 1, "forest": 4, "ice": 12, "digital": 40}
HUGE_CHEST_VALUE_FACTOR = 3
CENTER_PILE_VALUE_FACTOR = 20
DIGITAL_CHEST_VALUE_FACTOR = 20
GOLD_TOTAL = sum(sum(v.values()) for v in GOLD_COUNTS.values())


# --------------------------------------------------------------------------- zemin / çarpışma
def crate_position(crate_id: str) -> tuple[float, float]:
    return CRATE_POSITIONS.get(str(crate_id), CRATE_POSITIONS["standart"])


def near_egg_crate(x: float, z: float, crate_id: str, radius: float | None = None) -> bool:
    cx, cz = crate_position(crate_id)
    return math.hypot(x - cx, z - cz) <= (EGG_CRATE_REACH if radius is None else float(radius))


def nearest_egg_crate(x: float, z: float, reach: float = EGG_CRATE_REACH) -> str | None:
    best, best_d = None, 1e18
    for cid, (cx, cz) in CRATE_POSITIONS.items():
        d = math.hypot(x - cx, z - cz)
        if d <= reach and d < best_d:
            best, best_d = cid, d
    return best


def inside_lobby_footprint(x: float, z: float, margin: float = 0.0) -> bool:
    """Salon tabanının (kuzeye bakan geniş merdivenler dahil) içinde mi?"""
    dx = x - LOBBY_X
    dz = z - LOBBY_Z
    if abs(dx) <= LOBBY_HALF_X + margin and abs(dz) <= LOBBY_HALF_Z + margin:
        return True
    if abs(dx) <= STEP_HALF_WIDTH + margin and -STEP_END - margin <= dz <= -STEP_START + margin:
        return True
    return False


def inside_forest(x: float, z: float, margin: float = 0.0) -> bool:
    return (FOREST_MIN_X - margin <= x <= FOREST_MAX_X + margin
            and FOREST_MIN_Z - margin <= z <= FOREST_MAX_Z + margin)


def inside_ice(x: float, z: float, margin: float = 0.0) -> bool:
    return (ICE_MIN_X - margin <= x <= ICE_MAX_X + margin
            and ICE_MIN_Z - margin <= z <= ICE_MAX_Z + margin)


def in_ice_corridor(x: float, z: float, margin: float = 0.0) -> bool:
    return (abs(x - ICE_GATE_X) <= ICE_GATE_CORRIDOR_HALF + margin
            and ICE_MAX_Z - margin <= z <= FOREST_MIN_Z + margin)


def inside_digital(x: float, z: float, margin: float = 0.0) -> bool:
    return (DIGI_MIN_X - margin <= x <= DIGI_MAX_X + margin
            and DIGI_MIN_Z - margin <= z <= DIGI_MAX_Z + margin)


def in_digital_corridor(x: float, z: float, margin: float = 0.0) -> bool:
    return (abs(x - DIGI_GATE_X) <= DIGI_GATE_CORRIDOR_HALF + margin
            and DIGI_MAX_Z - margin <= z <= ICE_MIN_Z + margin)


def ground_height(x: float, z: float) -> float:
    dx = x - LOBBY_X
    dz = z - LOBBY_Z
    if abs(dx) <= LOBBY_HALF_X and abs(dz) <= LOBBY_HALF_Z:
        return LOBBY_Y
    if abs(dx) <= STEP_HALF_WIDTH and -STEP_END <= dz <= -STEP_START:
        t = ((-dz) - STEP_START) / (STEP_END - STEP_START)
        return LOBBY_Y * max(0.0, 1.0 - t)
    return 0.0


def _push_out_of_circle(x, z, cx, cz, radius):
    dx, dz = x - cx, z - cz
    d = math.hypot(dx, dz)
    if d >= radius:
        return x, z
    if d < 1e-6:
        dx, dz, d = 0.0, 1.0, 1.0
    return cx + dx / d * radius, cz + dz / d * radius


def resolve_obstacles(x: float, z: float) -> tuple[float, float]:
    """Yumurta kasalarının ve tüccar tezgâhlarının içinden geçmeyi engeller."""
    for cid, (sx, sz) in CRATE_POSITIONS.items():
        radius = CRATE_RADII.get(cid, EGG_STAND_BLOCK_RADIUS)
        x, z = _push_out_of_circle(x, z, sx, sz, radius)
    x, z = _push_out_of_circle(x, z, SLOT_MERCHANT_X, SLOT_MERCHANT_Z, SLOT_MERCHANT_RADIUS)
    x, z = _push_out_of_circle(x, z, SKATE_MERCHANT_X, SKATE_MERCHANT_Z, SKATE_MERCHANT_RADIUS)
    return x, z


def _clamp_rect(x, z, rect):
    x0, x1, z0, z1 = rect
    return min(max(x, x0), x1), min(max(z, z0), z1)


def _allowed_regions(gate_unlocked: bool, ice_gate_unlocked: bool = False,
                     digital_gate_unlocked: bool = False) -> list[tuple[float, float, float, float]]:
    regs = [(-HALF_X, HALF_X, MIN_Z, MAX_Z)]
    if gate_unlocked:
        regs.append((HALF_X - 0.15, FOREST_MIN_X + 0.4, GATE_Z - GATE_CORRIDOR_HALF, GATE_Z + GATE_CORRIDOR_HALF))
        regs.append((FOREST_MIN_X, FOREST_MAX_X, FOREST_MIN_Z, FOREST_MAX_Z))
        if ice_gate_unlocked:
            regs.append((ICE_GATE_X - ICE_GATE_CORRIDOR_HALF, ICE_GATE_X + ICE_GATE_CORRIDOR_HALF,
                         ICE_MAX_Z - 0.4, FOREST_MIN_Z + 0.4))
            regs.append((ICE_MIN_X, ICE_MAX_X, ICE_MIN_Z, ICE_MAX_Z))
            if digital_gate_unlocked:
                regs.append((DIGI_GATE_X - DIGI_GATE_CORRIDOR_HALF, DIGI_GATE_X + DIGI_GATE_CORRIDOR_HALF,
                             DIGI_MAX_Z - 0.4, ICE_MIN_Z + 0.4))
                regs.append((DIGI_MIN_X, DIGI_MAX_X, DIGI_MIN_Z, DIGI_MAX_Z))
    return regs


def _resolve_bounds(x: float, z: float, gate_unlocked: bool, ice_gate_unlocked: bool = False,
                    digital_gate_unlocked: bool = False) -> tuple[float, float]:
    regs = _allowed_regions(gate_unlocked, ice_gate_unlocked, digital_gate_unlocked)
    for x0, x1, z0, z1 in regs:
        if x0 <= x <= x1 and z0 <= z <= z1:
            return x, z
    best = (x, z)
    best_d = 1e18
    for rect in regs:
        px, pz = _clamp_rect(x, z, rect)
        d = (px - x) ** 2 + (pz - z) ** 2
        if d < best_d:
            best_d = d
            best = (px, pz)
    return best


def resolve_player_position(x: float, z: float, gate_unlocked: bool = False,
                            ice_gate_unlocked: bool = False,
                            digital_gate_unlocked: bool = False) -> tuple[float, float]:
    x, z = _resolve_bounds(float(x), float(z), gate_unlocked, ice_gate_unlocked, digital_gate_unlocked)
    x, z = resolve_obstacles(x, z)
    x, z = _resolve_bounds(x, z, gate_unlocked, ice_gate_unlocked, digital_gate_unlocked)
    return x, z


def near_gate(x: float, z: float) -> bool:
    return math.hypot(x - GATE_X, z - GATE_Z) <= GATE_REACH


def near_ice_gate(x: float, z: float) -> bool:
    return math.hypot(x - ICE_GATE_X, z - ICE_GATE_Z) <= ICE_GATE_REACH


def near_digital_gate(x: float, z: float) -> bool:
    return math.hypot(x - DIGI_GATE_X, z - DIGI_GATE_Z) <= DIGI_GATE_REACH


def near_slot_merchant(x: float, z: float, radius: float = MERCHANT_REACH) -> bool:
    return math.hypot(x - SLOT_MERCHANT_X, z - SLOT_MERCHANT_Z) <= radius


def near_skate_merchant(x: float, z: float, radius: float = MERCHANT_REACH) -> bool:
    return math.hypot(x - SKATE_MERCHANT_X, z - SKATE_MERCHANT_Z) <= radius


def near_egg_station(x: float, z: float, radius: float = EGG_INTERACT_RADIUS) -> bool:
    """Geriye dönük: salon içi veya herhangi bir kasanın yakını."""
    if inside_lobby_footprint(x, z, margin=1.5):
        return True
    return any(near_egg_crate(x, z, cid) for cid in CRATE_POSITIONS)


# --------------------------------------------------------------------------- altın tanımları
def gold_capacity(kind: str, tier: int) -> int:
    if kind == "pile":
        return PILE_CAPS[max(0, min(len(PILE_CAPS) - 1, tier))]
    if kind == "chest":
        return CHEST_CAPS[max(0, min(len(CHEST_CAPS) - 1, tier))]
    if kind == "barrel":
        return BARREL_CAPS[max(0, min(len(BARREL_CAPS) - 1, tier))]
    raise ValueError(f"Bilinmeyen altın türü: {kind}")


def gold_name(kind: str, tier: int) -> str:
    if kind == "pile":
        names = PILE_NAMES
    elif kind == "chest":
        names = CHEST_NAMES
    elif kind == "barrel":
        names = BARREL_NAMES
    else:
        raise ValueError(f"Bilinmeyen altın türü: {kind}")
    return names[max(0, min(len(names) - 1, tier))]


def gold_tier_count(kind: str) -> int:
    return {"pile": len(PILE_CAPS), "chest": len(CHEST_CAPS), "barrel": len(BARREL_CAPS)}[kind]


def _zone_capacity(zone: str, kind: str, tier: int, factor: int = 1) -> int:
    cap = gold_capacity(kind, tier) * ZONE_VALUE_MULT.get(zone, 1) * int(factor)
    if zone == "main":
        cap = min(GOLD_CAP, cap)
    return int(cap)


def build_gold_specs() -> list[dict]:
    """Tüm altın yuvalarını (konumsuz) döndürür: ana harita + orman + buz dünyası.

    Aynı kademe her dünyada aynı boyda görünür; yalnızca kapasite (Value) zon
    çarpanıyla artar. Ormandaki en büyük yığın kocaman bir sandıktır; buz
    dünyasının tam ortasında sabit, dev bir merkez yığını bulunur.
    """
    specs = []
    idx = 0
    for kind in ("pile", "chest", "barrel"):
        counts = GOLD_COUNTS[kind]
        for tier in sorted(counts):
            for _ in range(counts[tier]):
                idx += 1
                specs.append({
                    "id": f"g{idx:03d}", "kind": kind, "tier": int(tier),
                    "name": gold_name(kind, tier), "capacity": _zone_capacity("main", kind, tier),
                    "zone": "main",
                })
    fidx = 0
    for kind in ("pile", "chest", "barrel"):
        counts = FOREST_GOLD_COUNTS[kind]
        for tier in sorted(counts):
            for _ in range(counts[tier]):
                fidx += 1
                specs.append({
                    "id": f"f{fidx:03d}", "kind": kind, "tier": int(tier),
                    "name": gold_name(kind, tier), "capacity": _zone_capacity("forest", kind, tier),
                    "zone": "forest",
                })
    # Ormanın en büyük yığını: kocaman altın sandığı (son kademe-2 sandık)
    forest_chests = [s for s in specs if s["zone"] == "forest" and s["kind"] == "chest" and s["tier"] == 2]
    if forest_chests:
        huge = forest_chests[-1]
        huge.update({
            "name": "Dev Altın Sandığı", "huge": True,
            "capacity": _zone_capacity("forest", "chest", 2, HUGE_CHEST_VALUE_FACTOR),
            "value_factor": HUGE_CHEST_VALUE_FACTOR, "scale_factor": 1.9,
        })
    iidx = 0
    for kind in ("pile", "chest", "barrel"):
        counts = ICE_GOLD_COUNTS[kind]
        for tier in sorted(counts):
            for _ in range(counts[tier]):
                iidx += 1
                specs.append({
                    "id": f"i{iidx:03d}", "kind": kind, "tier": int(tier),
                    "name": gold_name(kind, tier), "capacity": _zone_capacity("ice", kind, tier),
                    "zone": "ice",
                })
    # Buz dünyasının tam ortasındaki sabit dev yığın (bitirmek zor; başarımı var)
    specs.append({
        "id": CENTER_NODE_ID, "kind": "pile", "tier": 4,
        "name": "Buz Dünyası Merkez Yığını",
        "capacity": _zone_capacity("ice", "pile", 4, CENTER_PILE_VALUE_FACTOR),
        "zone": "ice", "huge": True, "fixed": True,
        "value_factor": CENTER_PILE_VALUE_FACTOR, "scale_factor": 2.4,
        "fixed_x": ICE_CENTER_X, "fixed_z": ICE_CENTER_Z,
    })
    didx = 0
    for kind in ("pile", "chest", "barrel"):
        counts = DIGITAL_GOLD_COUNTS[kind]
        for tier in sorted(counts):
            for _ in range(counts[tier]):
                didx += 1
                specs.append({
                    "id": f"d{didx:03d}", "kind": kind, "tier": int(tier),
                    "name": gold_name(kind, tier), "capacity": _zone_capacity("digital", kind, tier),
                    "zone": "digital",
                })
    # Dijital dünyanın tam ortasındaki sabit dev sandık
    specs.append({
        "id": DIGI_CENTER_CHEST_ID, "kind": "chest", "tier": 2,
        "name": "Dijital Ana Sandık",
        "capacity": _zone_capacity("digital", "chest", 2, DIGITAL_CHEST_VALUE_FACTOR),
        "zone": "digital", "huge": True, "fixed": True,
        "value_factor": DIGITAL_CHEST_VALUE_FACTOR, "scale_factor": 2.4,
        "fixed_x": DIGI_CENTER_X, "fixed_z": DIGI_CENTER_Z,
    })
    return specs


def _lobby_clearance_ok(x: float, z: float) -> bool:
    if inside_lobby_footprint(x, z, margin=4.0):
        return False
    if abs(x) < 7.0 and z > 20.0:
        return False
    return True


def _forest_clearance_ok(x: float, z: float) -> bool:
    if not (FOREST_MIN_X + 2.6 <= x <= FOREST_MAX_X - 2.6 and FOREST_MIN_Z + 2.6 <= z <= FOREST_MAX_Z - 2.6):
        return False
    if math.hypot(x - RAINFOREST_CRATE_X, z - RAINFOREST_CRATE_Z) < 8.5:
        return False
    if math.hypot(x - SLOT_MERCHANT_X, z - SLOT_MERCHANT_Z) < 6.0:
        return False
    if x < 66.0 and abs(z - GATE_Z) < 5.5:  # geçit girişi açık kalsın
        return False
    if abs(x - ICE_GATE_X) < 5.5 and z < ICE_GATE_Z + 4.0:  # buz geçidi yolu açık kalsın
        return False
    return True


def _ice_clearance_ok(x: float, z: float) -> bool:
    if not (ICE_MIN_X + 2.6 <= x <= ICE_MAX_X - 2.6 and ICE_MIN_Z + 2.6 <= z <= ICE_MAX_Z - 2.6):
        return False
    for cx, _cz in ((sx, ICE_CRATE_Z) for sx in ICE_CRATE_XS):
        if math.hypot(x - cx, z - ICE_CRATE_Z) < 7.0:
            return False
    if math.hypot(x - SKATE_MERCHANT_X, z - SKATE_MERCHANT_Z) < 6.0:
        return False
    if math.hypot(x - ICE_CENTER_X, z - ICE_CENTER_Z) < 8.0:  # merkez yığını çevresi açık
        return False
    if abs(x - ICE_GATE_X) < 5.0 and z > ICE_MAX_Z - 7.0:  # giriş yolu açık kalsın
        return False
    if abs(x - DIGI_GATE_X) < 5.0 and z < ICE_MIN_Z + 7.0:  # dijital geçit çıkışı açık kalsın
        return False
    return True


def _digital_clearance_ok(x: float, z: float) -> bool:
    if not (DIGI_MIN_X + 2.6 <= x <= DIGI_MAX_X - 2.6 and DIGI_MIN_Z + 2.6 <= z <= DIGI_MAX_Z - 2.6):
        return False
    if math.hypot(x - DIGI_CRATE_X, z - DIGI_CRATE_Z) < 7.0:
        return False
    if math.hypot(x - DIGI_CENTER_X, z - DIGI_CENTER_Z) < 8.0:  # merkez sandığı çevresi açık
        return False
    if abs(x - DIGI_GATE_X) < 5.0 and z > DIGI_MAX_Z - 7.0:  # giriş yolu açık kalsın
        return False
    return True


def _zone_clearance_ok(zone: str, x: float, z: float) -> bool:
    if zone == "forest":
        return _forest_clearance_ok(x, z)
    if zone == "ice":
        return _ice_clearance_ok(x, z)
    if zone == "digital":
        return _digital_clearance_ok(x, z)
    return _lobby_clearance_ok(x, z)


def pick_gold_position(rng: random.Random, occupied: list[tuple[float, float]],
                       avoid: tuple[float, float] | None = None, zone: str = "main") -> tuple[float, float]:
    """Altın için bölgesine uygun, diğer altınlarla çakışmayan yeni bir nokta seçer."""
    if zone == "forest":
        x_lo, x_hi = FOREST_MIN_X + 4.0, FOREST_MAX_X - 4.0
        z_lo, z_hi = FOREST_MIN_Z + 4.0, FOREST_MAX_Z - 4.0
        ok_fn = _forest_clearance_ok
    elif zone == "ice":
        x_lo, x_hi = ICE_MIN_X + 4.0, ICE_MAX_X - 4.0
        z_lo, z_hi = ICE_MIN_Z + 4.0, ICE_MAX_Z - 4.0
        ok_fn = _ice_clearance_ok
    elif zone == "digital":
        x_lo, x_hi = DIGI_MIN_X + 4.0, DIGI_MAX_X - 4.0
        z_lo, z_hi = DIGI_MIN_Z + 4.0, DIGI_MAX_Z - 4.0
        ok_fn = _digital_clearance_ok
    else:
        x_lo, x_hi = -48.0, 48.0
        z_lo, z_hi = -50.0, 47.0
        ok_fn = _lobby_clearance_ok
    for min_dist in (6.5, 5.0, 3.8, 2.8):
        for _ in range(300):
            x = rng.uniform(x_lo, x_hi)
            z = rng.uniform(z_lo, z_hi)
            if not ok_fn(x, z):
                continue
            if any(math.hypot(x - ox, z - oz) < min_dist for ox, oz in occupied):
                continue
            if avoid is not None and math.hypot(x - avoid[0], z - avoid[1]) < 14.0:
                continue
            return round(x, 2), round(z, 2)
    for _ in range(200):
        x, z = rng.uniform(x_lo, x_hi), rng.uniform(z_lo, z_hi)
        if ok_fn(x, z):
            return round(x, 2), round(z, 2)
    if zone == "forest":
        return (72.0, -4.0)
    if zone == "ice":
        return (ICE_CENTER_X - 14.0, ICE_CENTER_Z)
    if zone == "digital":
        return (DIGI_CENTER_X - 14.0, DIGI_CENTER_Z)
    return (0.0, -20.0)


def make_initial_gold(seed: int) -> list[dict]:
    """Yeni dünya için tüm altın yuvalarını konumlandırılmış ve dolu üretir."""
    rng = random.Random(int(seed) * 7919 + 13)
    occupied: list[tuple[float, float]] = []
    out = []
    for spec in build_gold_specs():
        zone = str(spec.get("zone", "main"))
        if spec.get("fixed"):
            x, z = float(spec["fixed_x"]), float(spec["fixed_z"])
        else:
            x, z = pick_gold_position(rng, occupied, zone=zone)
        occupied.append((x, z))
        node = dict(spec)
        node.update({
            "amount": int(spec["capacity"]),
            "x": x, "z": z,
            "rot": round(rng.uniform(0.0, 360.0), 1),
        })
        out.append(node)
    return out


def normalize_saved_gold(saved: object, seed: int) -> list[dict]:
    """Kayıtlı altın listesini doğrular; eksik yeni yuvaları (orman) ekler."""
    specs = build_gold_specs()
    base = make_initial_gold(seed)
    base_by_id = {n["id"]: n for n in base}
    by_id: dict[str, dict] = {}
    if isinstance(saved, list):
        for item in saved:
            if isinstance(item, dict) and "id" in item:
                by_id[str(item.get("id"))] = item
    out = []
    for spec, fallback in zip(specs, base):
        zone = str(spec.get("zone", "main"))
        old = by_id.get(spec["id"])
        if old is None:
            out.append(dict(fallback))
            continue
        try:
            amount = int(old.get("amount", -1))
            x = float(old.get("x", fallback["x"]))
            z = float(old.get("z", fallback["z"]))
            rot = float(old.get("rot", fallback["rot"]))
        except (TypeError, ValueError):
            amount, x, z, rot = fallback["amount"], fallback["x"], fallback["z"], fallback["rot"]
        cap = int(spec["capacity"])
        amount = max(0, min(cap, amount))
        # Eski kayıtlarda orman/buz düğümleri yoksa/konum geçersizse temel konumu kullan
        if zone in ("forest", "ice", "digital") and ("x" not in old or "z" not in old):
            x, z = fallback["x"], fallback["z"]
        if spec.get("fixed"):
            x, z = float(spec["fixed_x"]), float(spec["fixed_z"])
        elif not _zone_clearance_ok(zone, x, z):
            x, z = fallback["x"], fallback["z"]
        node = dict(spec)
        node.update({"amount": amount, "x": x, "z": z, "rot": rot})
        if amount <= 0:
            fx, fz = base_by_id[spec["id"]]["x"], base_by_id[spec["id"]]["z"]
            node["respawn_x"], node["respawn_z"] = fx, fz
        out.append(node)
    return out


def respawn_delay() -> float:
    return float(RESPAWN_SECONDS)
