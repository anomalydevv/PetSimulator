# -*- coding: utf-8 -*-
"""Dünya sahnesi: prosedürel kaya duvarlar, zemin, lobi, altınlar, karakter ve kediler."""
from __future__ import annotations

import math
import random

import pyray as rl

from game import layout
from game.mesh_prims import add_box, add_coin, add_cylinder, add_disc, add_ico_blob
from game.render_base import (
    DEFAULT_LIGHT,
    TriMesh,
    clamp_byte,
    mix,
    scale_color,
    shade,
    to_rl_color,
    vcross,
    vsub,
    vadd,
)

AX_Y = (0.0, 1.0, 0.0)
WHITE = rl.WHITE

# Tür bazlı baş/kuyruk bağlantı ofsetleri (ölçekli; varsayılan kedi gövdesi)
PET_RIG = {
    "roach": {"hy": 0.27, "hz": 0.62, "ty": 0.12, "tz": -0.50},
    "centipede": {"hy": 0.22, "hz": 0.82, "ty": 0.10, "tz": -0.78},
    "scorpion": {"hy": 0.29, "hz": 0.40, "ty": 0.14, "tz": -0.40},
    "sandworm": {"hy": 1.15, "hz": 0.16, "ty": 0.0, "tz": -0.3},
    "parrot": {"hy": 0.66, "hz": 0.22, "ty": 0.30, "tz": -0.28},
    "gecko": {"hy": 0.26, "hz": 0.48, "ty": 0.12, "tz": -0.42},
    "anaconda": {"hy": 0.66, "hz": 0.24, "ty": 0.12, "tz": -0.36},
    "dragon": {"hy": 0.70, "hz": 0.28, "ty": 0.24, "tz": -0.36},
    "penguin": {"hy": 0.86, "hz": 0.30, "ty": 0.12, "tz": -0.30},
    "seal": {"hy": 0.34, "hz": 0.62, "ty": 0.16, "tz": -0.48},
    "walrus": {"hy": 0.55, "hz": 0.58, "ty": 0.16, "tz": -0.42},
    "snowowl": {"hy": 0.84, "hz": 0.30, "ty": 0.14, "tz": -0.32},
    "polarbear": {"hy": 0.78, "hz": 0.52, "ty": 0.52, "tz": -0.52},
    "frostwyrm": {"hy": 0.70, "hz": 0.28, "ty": 0.24, "tz": -0.36},
    "python": {"hy": 0.66, "hz": 0.24, "ty": 0.12, "tz": -0.36},
    "discord": {"hy": 0.62, "hz": 0.34, "ty": 0.40, "tz": -0.34},
    "ddos": {"hy": 0.72, "hz": 0.30, "ty": 0.18, "tz": -0.30},
}

# --------------------------------------------------------------------------- gürültü
def _hash2(ix: int, iy: int, seed: int = 0) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFF) / 65535.0


def value_noise(x: float, y: float, seed: int = 0) -> float:
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(x0, y0, seed)
    b = _hash2(x0 + 1, y0, seed)
    c = _hash2(x0, y0 + 1, seed)
    d = _hash2(x0 + 1, y0 + 1, seed)
    return (a + (b - a) * fx) * (1.0 - fy) + (c + (d - c) * fx) * fy


def fbm(x: float, y: float, seed: int = 0, octaves: int = 3) -> float:
    total = 0.0
    amp = 0.5
    norm = 0.0
    for o in range(octaves):
        total += value_noise(x, y, seed + o * 97) * amp
        norm += amp
        x *= 2.03
        y *= 2.03
        amp *= 0.5
    return total / norm


def smoothstep(a, b, x):
    if a == b:
        return 0.0 if x < a else 1.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


# --------------------------------------------------------------------------- çizim yardımcıları
def _v3(x, y, z) -> rl.Vector3:
    return rl.Vector3(float(x), float(y), float(z))


def draw_model_ex(model, pos, axis, angle_deg, scale, tint=WHITE):
    if model is None:
        return
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    rl.draw_model_ex(model, _v3(*pos), _v3(*axis), float(angle_deg), _v3(*scale), tint)


def rot_y_point(x, z, yaw_deg):
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    return x * c + z * s, -x * s + z * c


def _quat_axis_angle(axis, angle_deg):
    rad = math.radians(angle_deg)
    s = math.sin(rad / 2.0)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(rad / 2.0))


def _quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def yaw_swing_axis_angle(yaw_deg: float, swing_deg: float):
    """Ry(yaw) * Rx(swing) dönüşünü tek eksen-açı çiftine indirger."""
    if abs(swing_deg) < 1e-4:
        return (0.0, 1.0, 0.0), yaw_deg
    q = _quat_mul(_quat_axis_angle((0.0, 1.0, 0.0), yaw_deg), _quat_axis_angle((1.0, 0.0, 0.0), swing_deg))
    x, y, z, w = q
    w = max(-1.0, min(1.0, w))
    angle = math.degrees(2.0 * math.acos(w))
    ln = math.sqrt(x * x + y * y + z * z)
    if ln < 1e-7:
        return (0.0, 1.0, 0.0), 0.0
    return (x / ln, y / ln, z / ln), angle


def _add_tri_up(mesh: TriMesh, a, b, c, color):
    n = vcross(vsub(b, a), vsub(c, a))
    if n[1] < 0:
        b, c = c, b
    mesh.add_triangle(a, b, c, color)


def _add_quad_up(mesh: TriMesh, a, b, c, d, color):
    _add_tri_up(mesh, a, b, c, color)
    _add_tri_up(mesh, a, c, d, color)


# --------------------------------------------------------------------------- gökyüzü (2B)
SKY_WORLD = ((58, 112, 164), (136, 183, 208), (247, 216, 172))
SKY_SHOWCASE = ((34, 55, 86), (104, 136, 158), (244, 190, 132))


def draw_sky(width: int, height: int, palette=SKY_WORLD, sun_xy=(0.80, 0.24), clouds=True, t: float = 0.0):
    top, mid, bottom = palette
    h1 = int(height * 0.55)
    rl.draw_rectangle_gradient_v(0, 0, width, h1, to_rl_color(top), to_rl_color(mid))
    rl.draw_rectangle_gradient_v(0, h1, width, height - h1, to_rl_color(mid), to_rl_color(bottom))
    sx, sy = int(width * sun_xy[0]), int(height * sun_xy[1])
    for r, a in ((190, 14), (120, 24), (74, 60), (48, 235)):
        rl.draw_circle(sx, sy, r, rl.Color(255, 240, 204, a))
    if clouds:
        for i, (fx, fy, sc) in enumerate((
            (0.16, 0.17, 1.25), (0.48, 0.10, 0.9), (0.68, 0.30, 1.15), (0.90, 0.15, 0.8), (0.30, 0.34, 0.7),
        )):
            drift = math.sin(t * 0.03 + i * 1.7) * 18.0
            cx = int(width * fx + drift)
            cy = int(height * fy)
            col = rl.Color(255, 247, 232, 54 if i % 2 else 44)
            rl.draw_ellipse(cx, cy, int(95 * sc), int(24 * sc), col)
            rl.draw_ellipse(cx - int(40 * sc), cy + int(6 * sc), int(64 * sc), int(20 * sc), col)
            rl.draw_ellipse(cx + int(52 * sc), cy + int(8 * sc), int(56 * sc), int(17 * sc), col)


# --------------------------------------------------------------------------- dünya renderer
WALL_INNER = 57.2
WALL_LEVELS = (0.0, 0.07, 0.16, 0.27, 0.39, 0.51, 0.63, 0.74, 0.84, 0.92, 1.0)
ROCK_COLORS = [
    (70, 64, 62), (92, 84, 78), (116, 102, 90), (138, 120, 100),
    (160, 140, 114), (128, 108, 86), (148, 124, 96),
]


class WorldRenderer:
    def __init__(self, shader, assets):
        self.shader = shader
        self.assets = assets
        self.static_model = self._build_static_world(shader)
        self.ring_model = self._make_ring_model(shader)
        self.light = dict(DEFAULT_LIGHT)
        self.light.update({
            "sun_dir": (-0.44, -0.80, -0.34),
            "sun_color": (1.30, 1.05, 0.80, 1.0),
            "ambient_sky": (0.47, 0.56, 0.68, 1.0),
            "ambient_ground": (0.31, 0.25, 0.21, 1.0),
            "haze_color": (0.82, 0.75, 0.67, 0.82),
            "haze_start": 46.0,
            "haze_end": 145.0,
        })

    # ------------------------------------------------------------- statik dünya
    def _build_static_world(self, shader):
        mesh = TriMesh()
        self._build_ground(mesh)
        self._build_walls(mesh)
        self._build_pebbles(mesh)
        self._build_forest(mesh)
        self._build_ice(mesh)
        self._build_digital(mesh)
        return mesh.to_model(shader)

    def _ground_height(self, x, z):
        h = 0.0
        if z > 59.0:
            k = smoothstep(59.0, 86.0, z)
            h = max(h, k * (1.4 + 5.2 * fbm(x * 0.028 + 1.3, z * 0.028, 21)))
        if z < -64.0:
            k = smoothstep(-64.0, -92.0, z)
            h = max(h, k * (4.0 + 11.0 * fbm(x * 0.03 + 0.4, z * 0.03, 37)))
        ax = abs(x)
        if ax > 66.0:
            k = smoothstep(66.0, 92.0, ax)
            h = max(h, k * (1.2 + 4.6 * fbm(x * 0.03, z * 0.03, 53)))
        return h

    def _ground_color(self, x, z):
        n = fbm(x * 0.036, z * 0.036, 5, 3)
        n2 = value_noise(x * 0.17, z * 0.17, 9)
        n3 = fbm(x * 0.09 + 7.0, z * 0.09 - 3.0, 15, 2)
        base = mix((186, 147, 96), (219, 182, 122), max(0.0, min(1.0, n * 1.25 - 0.1 + n3 * 0.15)))
        base = mix(base, (162, 124, 82), max(0.0, (n3 - 0.55)) * 0.9)
        base = mix(base, (150, 114, 76), 1.0 - n2 * 0.20)
        return shade(base, 0.94 + 0.10 * n2)

    def _forest_ground(self, px, pz):
        h = 0.03
        if abs(pz - layout.GATE_Z) < 3.2 and px < layout.FOREST_MIN_X + 0.6:
            return h
        if layout.inside_forest(px, pz, margin=-1.0):
            return h
        edge = max(layout.FOREST_MIN_X - px, px - layout.FOREST_MAX_X,
                   layout.FOREST_MIN_Z - pz, pz - layout.FOREST_MAX_Z)
        k = smoothstep(0.0, 14.0, edge)
        return h + k * (1.8 + 4.8 * fbm(px * 0.06 + 3.1, pz * 0.06 + 1.7, 77))

    def _build_forest(self, mesh: TriMesh):
        """Doğu duvarının arkasındaki yağmur ormanı bölgesi: zemin, tepe ve ağaçlar."""
        x0, x1, z0, z1 = 55.0, 108.0, -14.0, 51.0
        step = 4.0
        nx = int((x1 - x0) / step)
        nz = int((z1 - z0) / step)
        for iz in range(nz):
            za, zb = z0 + iz * step, z0 + (iz + 1) * step
            for ix in range(nx):
                xa, xb = x0 + ix * step, x0 + (ix + 1) * step
                ha = self._forest_ground(xa, za)
                hb = self._forest_ground(xb, za)
                hc = self._forest_ground(xb, zb)
                hd = self._forest_ground(xa, zb)
                p00, p10, p11, p01 = (xa, ha, za), (xb, hb, za), (xb, hc, zb), (xa, hd, zb)
                cx, cz = (xa + xb) * 0.5, (za + zb) * 0.5
                n = fbm(cx * 0.05 + 5.0, cz * 0.05 + 2.0, 31, 3)
                n2 = value_noise(cx * 0.14, cz * 0.14, 17)
                base = mix((46, 102, 60), (96, 152, 84), max(0.0, min(1.0, n * 1.2 - 0.05)))
                base = mix(base, (128, 168, 92), max(0.0, n2 - 0.62) * 1.1)
                if abs(cz - layout.GATE_Z) < 3.2 and cx < 72.0:
                    base = mix(base, (156, 120, 76), 0.85)
                elif math.hypot(cx - layout.RAINFOREST_CRATE_X, cz - layout.RAINFOREST_CRATE_Z) < 5.0:
                    base = mix(base, (170, 134, 84), 0.75)
                rng = random.Random((ix * 73856093) ^ (iz * 19349663) ^ 0x7E57)
                _add_tri_up(mesh, p00, p10, p11, shade(base, rng.uniform(0.95, 1.05)))
                _add_tri_up(mesh, p00, p11, p01, shade(base, rng.uniform(0.94, 1.04)))
        # Orman sınırındaki tropikal ağaçlar
        rng = random.Random(9091)
        placed: list[tuple[float, float]] = []
        canopy_cols = [(32, 96, 58), (48, 124, 66), (74, 148, 76), (92, 162, 84)]
        trunk_cols = [(82, 58, 38), (104, 72, 46), (66, 46, 32)]
        attempts = 0
        while len(placed) < 34 and attempts < 900:
            attempts += 1
            tx = rng.uniform(57.0, 106.0)
            tz = rng.uniform(-25.0, 49.0)
            if layout.inside_forest(tx, tz, margin=-1.2):
                continue
            if layout.inside_ice(tx, tz, margin=-1.2) or layout.in_ice_corridor(tx, tz, margin=2.6):
                continue
            if abs(tz - layout.GATE_Z) < 5.2 and tx < 67.0:
                continue
            if any(math.hypot(tx - ox, tz - oz) < 4.2 for ox, oz in placed):
                continue
            placed.append((tx, tz))
            gy = self._forest_ground(tx, tz)
            th = rng.uniform(2.4, 4.4)
            tr = rng.uniform(0.24, 0.36)
            add_cylinder(mesh, (tx, gy - 0.05, tz), tr, th, rng.choice(trunk_cols), sides=7,
                         top_radius=tr * 0.72)
            cr = rng.uniform(1.15, 1.9)
            cols = rng.sample(canopy_cols, 3)
            add_ico_blob(mesh, (tx, gy + th + cr * 0.28, tz), (cr, cr * 0.74, cr), cols,
                         seed=12000 + len(placed), jitter=0.2, rot=(0, rng.uniform(0, 360), 0),
                         shade_lo=0.84, shade_hi=1.12)
            add_ico_blob(mesh, (tx + rng.uniform(-0.8, 0.8), gy + th + cr * 0.62, tz + rng.uniform(-0.7, 0.7)),
                         (cr * 0.62, cr * 0.5, cr * 0.62), cols, seed=13000 + len(placed), jitter=0.2,
                         shade_lo=0.86, shade_hi=1.1)

    def _ice_ground(self, px, pz):
        h = 0.035
        if (layout.inside_ice(px, pz, margin=-1.0) or layout.in_ice_corridor(px, pz, margin=-0.4)
                or layout.in_digital_corridor(px, pz, margin=-0.4)):
            return h

        def _rect_dist(x0, x1, z0, z1):
            dx = max(x0 - px, 0.0, px - x1)
            dz = max(z0 - pz, 0.0, pz - z1)
            return math.hypot(dx, dz)

        edge = min(
            _rect_dist(layout.ICE_MIN_X, layout.ICE_MAX_X, layout.ICE_MIN_Z, layout.ICE_MAX_Z),
            _rect_dist(layout.ICE_GATE_X - layout.ICE_GATE_CORRIDOR_HALF,
                       layout.ICE_GATE_X + layout.ICE_GATE_CORRIDOR_HALF,
                       layout.ICE_MAX_Z, layout.FOREST_MIN_Z),
        )
        k = smoothstep(0.0, 13.0, edge)
        return h + k * (1.6 + 4.6 * fbm(px * 0.06 + 8.2, pz * 0.06 + 4.4, 91))

    def _build_ice(self, mesh: TriMesh):
        """Ormanın kuzeyindeki buz dünyası: kar zemini, buz patikası, kar çamları ve buz sivriléri."""
        x0, x1, z0, z1 = 55.0, 108.0, -56.2, -14.0
        step = 4.0
        nx = int((x1 - x0) / step)
        nz = int((z1 - z0) / step)
        for iz in range(nz):
            za, zb = z0 + iz * step, z0 + (iz + 1) * step
            for ix in range(nx):
                xa, xb = x0 + ix * step, x0 + (ix + 1) * step
                ha = self._ice_ground(xa, za)
                hb = self._ice_ground(xb, za)
                hc = self._ice_ground(xb, zb)
                hd = self._ice_ground(xa, zb)
                p00, p10, p11, p01 = (xa, ha, za), (xb, hb, za), (xb, hc, zb), (xa, hd, zb)
                cx, cz = (xa + xb) * 0.5, (za + zb) * 0.5
                n = fbm(cx * 0.05 + 11.0, cz * 0.05 + 6.0, 43, 3)
                n2 = value_noise(cx * 0.15, cz * 0.15, 29)
                base = mix((168, 202, 232), (214, 233, 248), max(0.0, min(1.0, n * 1.25 - 0.08)))
                base = mix(base, (138, 184, 226), max(0.0, n2 - 0.60) * 1.1)
                if layout.in_ice_corridor(cx, cz, margin=0.8) or (
                        abs(cx - layout.ICE_GATE_X) < 3.4 and cz > layout.ICE_MAX_Z - 6.0):
                    base = mix(base, (150, 200, 240), 0.8)  # buz patikası
                elif math.hypot(cx - layout.ICE_CENTER_X, cz - layout.ICE_CENTER_Z) < 7.0:
                    base = mix(base, (192, 220, 246), 0.55)
                rng = random.Random((ix * 73856093) ^ (iz * 19349663) ^ 0x1CE5)
                _add_tri_up(mesh, p00, p10, p11, shade(base, rng.uniform(0.96, 1.04)))
                _add_tri_up(mesh, p00, p11, p01, shade(base, rng.uniform(0.95, 1.03)))
        # Bölge dışındaki kar çamları ve buz sivriléri
        rng = random.Random(1717)
        placed: list[tuple[float, float]] = []
        pine_cols = [(44, 96, 88), (58, 118, 100), (76, 138, 110)]
        attempts = 0
        while len(placed) < 30 and attempts < 900:
            attempts += 1
            tx = rng.uniform(57.0, 106.0)
            tz = rng.uniform(-66.0, -16.0)
            if layout.inside_ice(tx, tz, margin=-1.2) or layout.in_ice_corridor(tx, tz, margin=2.6):
                continue
            if layout.inside_digital(tx, tz, margin=-1.2) or layout.in_digital_corridor(tx, tz, margin=2.6):
                continue
            if layout.inside_forest(tx, tz, margin=-1.2):
                continue
            if any(math.hypot(tx - ox, tz - oz) < 4.4 for ox, oz in placed):
                continue
            placed.append((tx, tz))
            gy = self._ice_ground(tx, tz)
            if rng.random() < 0.42:
                # Buz sivrişi
                bh = rng.uniform(2.2, 5.0)
                add_cylinder(mesh, (tx, gy - 0.1, tz), rng.uniform(0.5, 0.95), bh,
                             rng.choice([(150, 205, 240), (175, 225, 252), (205, 238, 255)]),
                             sides=6, top_radius=0.03)
            else:
                # Karlı çam: gövde + üç katmanlı koni benzeri silindirler
                th = rng.uniform(1.4, 2.6)
                add_cylinder(mesh, (tx, gy - 0.05, tz), 0.16, th, (92, 64, 44), sides=7)
                col = rng.choice(pine_cols)
                for lvl, (rad, yy) in enumerate(((1.15, th), (0.85, th + 0.75), (0.5, th + 1.5))):
                    add_cylinder(mesh, (tx, gy + yy, tz), rad, 0.9, shade(col, 1.0 - lvl * 0.06),
                                 sides=8, top_radius=rad * 0.32)
                add_cylinder(mesh, (tx, gy + th + 2.25, tz), 0.28, 0.5, (240, 248, 255), sides=8, top_radius=0.03)

    def _digital_ground(self, px, pz):
        if layout.inside_digital(px, pz, margin=-1.0):
            return 0.045
        if layout.in_digital_corridor(px, pz, margin=-0.4):
            return 0.055

        def _rect_dist(x0, x1, z0, z1):
            dx = max(x0 - px, 0.0, px - x1)
            dz = max(z0 - pz, 0.0, pz - z1)
            return math.hypot(dx, dz)

        edge = min(
            _rect_dist(layout.DIGI_MIN_X, layout.DIGI_MAX_X, layout.DIGI_MIN_Z, layout.DIGI_MAX_Z),
            _rect_dist(layout.DIGI_GATE_X - layout.DIGI_GATE_CORRIDOR_HALF,
                       layout.DIGI_GATE_X + layout.DIGI_GATE_CORRIDOR_HALF,
                       layout.DIGI_MAX_Z, layout.ICE_MIN_Z),
        )
        k = smoothstep(0.0, 13.0, edge)
        return 0.04 + k * (1.6 + 4.6 * fbm(px * 0.06 + 4.7, pz * 0.06 + 9.3, 113))

    _DIGIT_PATTERNS = {
        "1": ("010", "110", "010", "010", "111"),
        "0": ("111", "101", "101", "101", "111"),
    }

    def _build_digital(self, mesh: TriMesh):
        """Buzun kuzeyindeki dijital dünya: mavi-siyah zemin, 1/0 desenleri, veri kuleleri."""
        x0, x1, z0, z1 = 55.0, 108.0, -108.0, -54.0
        step = 4.0
        nx = int((x1 - x0) / step)
        nz = int((z1 - z0) / step)
        for iz in range(nz):
            za, zb = z0 + iz * step, z0 + (iz + 1) * step
            for ix in range(nx):
                xa, xb = x0 + ix * step, x0 + (ix + 1) * step
                ha = self._digital_ground(xa, za)
                hb = self._digital_ground(xb, za)
                hc = self._digital_ground(xb, zb)
                hd = self._digital_ground(xa, zb)
                p00, p10, p11, p01 = (xa, ha, za), (xb, hb, za), (xb, hc, zb), (xa, hd, zb)
                cx, cz = (xa + xb) * 0.5, (za + zb) * 0.5
                n = fbm(cx * 0.05 + 3.0, cz * 0.05 + 8.0, 67, 3)
                n2 = value_noise(cx * 0.16, cz * 0.16, 41)
                base = mix((16, 22, 46), (36, 54, 100), max(0.0, min(1.0, n * 1.3 - 0.08)))
                base = mix(base, (52, 150, 220), max(0.0, n2 - 0.72) * 1.2)
                if layout.in_digital_corridor(cx, cz, margin=0.8) or (
                        abs(cx - layout.DIGI_GATE_X) < 3.4 and cz > layout.DIGI_MAX_Z - 6.0):
                    base = mix(base, (34, 92, 150), 0.85)  # veri patikası
                elif math.hypot(cx - layout.DIGI_CENTER_X, cz - layout.DIGI_CENTER_Z) < 7.0:
                    base = mix(base, (30, 48, 92), 0.6)
                rng = random.Random((ix * 73856093) ^ (iz * 19349663) ^ 0xD1617)
                _add_tri_up(mesh, p00, p10, p11, shade(base, rng.uniform(0.94, 1.06)))
                _add_tri_up(mesh, p00, p11, p01, shade(base, rng.uniform(0.93, 1.05)))
        # Zemin üzerinde 1/0 desenleri (ince parlak kutucuklar)
        for (dx0, dz0, digit) in ((66.0, -70.0, "1"), (90.2, -70.0, "0"), (66.0, -84.0, "0"),
                                  (90.2, -84.0, "1"), (78.1, -88.0, "0"), (78.1, -63.0, "1")):
            pat = self._DIGIT_PATTERNS[digit]
            cell = 0.85
            for r_i, row in enumerate(pat):
                for c_i, ch in enumerate(row):
                    if ch != "1":
                        continue
                    col = (70, 205, 255) if (r_i + c_i) % 3 else (44, 150, 230)
                    cx = dx0 + (c_i - 1) * cell
                    cz = dz0 + (r_i - 2) * cell
                    add_box(mesh, (cx, 0.075, cz), (0.62, 0.05, 0.62), col)
        # Bölge dışı veri kuleleri ve sivriléri
        rng = random.Random(808)
        placed: list[tuple[float, float]] = []
        attempts = 0
        while len(placed) < 26 and attempts < 900:
            attempts += 1
            tx = rng.uniform(57.0, 106.0)
            tz = rng.uniform(-106.0, -57.0)
            if layout.inside_digital(tx, tz, margin=-1.2) or layout.in_digital_corridor(tx, tz, margin=2.6):
                continue
            if layout.inside_ice(tx, tz, margin=-1.2):
                continue
            if any(math.hypot(tx - ox, tz - oz) < 4.4 for ox, oz in placed):
                continue
            placed.append((tx, tz))
            gy = self._digital_ground(tx, tz)
            if rng.random() < 0.5:
                bh = rng.uniform(2.4, 5.2)
                add_box(mesh, (tx, gy + bh / 2.0 - 0.05, tz), (1.05, bh, 1.05), (24, 38, 76))
                add_box(mesh, (tx, gy + bh + 0.10, tz), (0.85, 0.22, 0.85), (64, 195, 255))
            else:
                add_cylinder(mesh, (tx, gy - 0.1, tz), rng.uniform(0.5, 0.95), rng.uniform(2.0, 4.4),
                             rng.choice([(36, 64, 120), (48, 90, 160), (62, 170, 240)]),
                             sides=6, top_radius=0.04)

    def _build_ground(self, mesh: TriMesh):
        step = 3.0
        x0, x1 = -72.0, 72.0
        z0, z1 = -72.0, 98.0
        nx = int((x1 - x0) / step)
        nz = int((z1 - z0) / step)
        for iz in range(nz):
            za, zb = z0 + iz * step, z0 + (iz + 1) * step
            for ix in range(nx):
                xa, xb = x0 + ix * step, x0 + (ix + 1) * step
                p00 = (xa, self._ground_height(xa, za), za)
                p10 = (xb, self._ground_height(xb, za), za)
                p11 = (xb, self._ground_height(xb, zb), zb)
                p01 = (xa, self._ground_height(xa, zb), zb)
                cx, cz = (xa + xb) * 0.5, (za + zb) * 0.5
                col = self._ground_color(cx, cz)
                rng = random.Random((ix * 73856093) ^ (iz * 19349663) ^ 0x5A17)
                _add_tri_up(mesh, p00, p10, p11, shade(col, rng.uniform(0.96, 1.045)))
                _add_tri_up(mesh, p00, p11, p01, shade(col, rng.uniform(0.95, 1.04)))
        # Kum lekeleri (oyun alanında hafif doku)
        rng = random.Random(777)
        for i in range(34):
            x = rng.uniform(-50, 50)
            z = rng.uniform(-50, 50)
            if layout.inside_lobby_footprint(x, z, margin=2.0):
                continue
            r = rng.uniform(1.4, 4.2)
            col = rng.choice([(176, 136, 88), (208, 170, 116), (184, 142, 90), (196, 156, 104)])
            add_disc(mesh, (x, 0.008, z), r, col, sides=9)

    # ------------------------------------------------------------- kaya duvarları
    def _wall_to_world(self, wall: str, offset: float, s: float, y: float):
        if wall == "west":
            return (-WALL_INNER + offset, y, s)
        if wall == "east":
            return (WALL_INNER - offset, y, s)
        if wall == "south":
            return (s, y, WALL_INNER - offset)
        return (s, y, -WALL_INNER + offset)

    def _wall_height(self, wall: str, s: float) -> float:
        seed = {"west": 101, "east": 202, "north": 303, "south": 404}[wall]
        base = {"west": 20.0, "east": 21.0, "north": 22.0, "south": 23.0}[wall]
        h = base + 3.4 * math.sin(s * 0.045 + seed) + 1.6 * math.sin(s * 0.11 + seed * 0.3)
        h += 4.8 * (fbm(s * 0.055 + seed, 0.37, seed + 7, 2) - 0.45)
        # Köşelerde biraz yüksel, uçlara doğru alçal
        h += 2.2 * smoothstep(-68, -56, s) * (1.0 - smoothstep(-44, -20, s)) if wall == "north" else 0.0
        h -= 2.0 * smoothstep(54, 68, abs(s)) if wall != "north" else 0.0
        return max(14.0, h)

    def _wall_offset(self, wall: str, s: float, v: float, height: float) -> float:
        seed = {"west": 11, "east": 23, "north": 37, "south": 53}[wall]
        y = v * height
        n1 = fbm(s * 0.07 + seed, y * 0.09 + seed * 0.31, seed + 3, 3) - 0.5
        n2 = fbm(s * 0.31 + seed * 2.3, y * 0.36, seed + 19, 2) - 0.5
        strata_phase = y * 1.18 + 2.1 * value_noise(s * 0.055, seed * 0.7, seed + 29)
        strata = math.sin(strata_phase)
        block = value_noise(s * 0.115 + seed * 1.3, math.floor(v * 10.0) * 0.77, seed + 41) - 0.5
        off = 1.35 + 0.95 * n1 + 0.30 * n2 + 0.26 * strata + 0.46 * block
        # Üst kenara doğru hafifçe dışa taşan kaya balkonu
        off += 0.28 * smoothstep(0.80, 1.0, v)
        return max(0.15, min(2.55, off))

    def _wall_color(self, wall: str, s: float, v: float, layer: int) -> tuple[int, int, int]:
        seed = {"west": 71, "east": 83, "north": 97, "south": 109}[wall]
        n = value_noise(s * 0.085 + seed, layer * 0.63 + seed * 0.17, seed + 5)
        n2 = value_noise(s * 0.24 + seed * 1.7, layer * 1.3, seed + 13)
        col = mix((86, 77, 70), (150, 132, 110), max(0.0, min(1.0, 0.18 + v * 0.62 + (n - 0.5) * 0.55)))
        # Sıcak hardal / kızıl kaya bantları
        band = value_noise(s * 0.03 + seed, layer * 0.41, seed + 61)
        col = mix(col, (158, 118, 82), max(0.0, band - 0.52) * 0.85)
        # Açık kuvars damarları
        if n2 > 0.66:
            col = mix(col, (176, 158, 134), (n2 - 0.66) * 1.4)
        if n2 < 0.22:
            col = scale_color(col, 0.82)
        if layer <= 1:
            col = mix(col, (70, 62, 58), 0.25)
        return col

    def _build_one_wall(self, mesh: TriMesh, wall: str, seed: int):
        rng = random.Random(seed)
        s0, s1, ds = -68.0, 68.0, 2.0
        cols = int((s1 - s0) / ds)
        grid = []
        heights = []
        offs = []
        for ci in range(cols + 1):
            s = s0 + ci * ds
            h = self._wall_height(wall, s)
            heights.append(h)
            row = []
            off_row = []
            for v in WALL_LEVELS:
                off = self._wall_offset(wall, s, v, h)
                row.append(self._wall_to_world(wall, off, s, v * h))
                off_row.append(off)
            grid.append(row)
            offs.append(off_row)
        # Kaya yüzeyi (düz gölgeli parçalı)
        for ci in range(cols):
            sc = (s0 + (ci + 0.5) * ds)
            if wall == "east" and abs(sc - layout.GATE_Z) < 3.1:
                continue
            for li in range(len(WALL_LEVELS) - 1):
                vc = (WALL_LEVELS[li] + WALL_LEVELS[li + 1]) * 0.5
                col = self._wall_color(wall, sc, vc, li)
                a, b = grid[ci][li], grid[ci + 1][li]
                c, d = grid[ci + 1][li + 1], grid[ci][li + 1]
                flip = (ci + li) % 2 == 0
                if flip:
                    self._face_tri(mesh, a, b, c, shade(col, rng.uniform(0.94, 1.06)), wall)
                    self._face_tri(mesh, a, c, d, shade(col, rng.uniform(0.93, 1.05)), wall)
                else:
                    self._face_tri(mesh, a, b, d, shade(col, rng.uniform(0.94, 1.06)), wall)
                    self._face_tri(mesh, b, c, d, shade(col, rng.uniform(0.93, 1.05)), wall)
        # Üst kapak (kaya platosu)
        for ci in range(cols):
            s = s0 + ci * ds
            if wall == "east" and abs(s + ds * 0.5 - layout.GATE_Z) < 3.1:
                continue
            s_next = s + ds
            ha, hb = heights[ci], heights[ci + 1]
            ea, eb = grid[ci][-1], grid[ci + 1][-1]
            m_a = self._wall_to_world(wall, offs[ci][-1] - 2.6, s, ha + 0.55)
            m_b = self._wall_to_world(wall, offs[ci + 1][-1] - 2.6, s_next, hb + 0.55)
            bk_a = self._wall_to_world(wall, -6.2, s, ha + 0.15)
            bk_b = self._wall_to_world(wall, -6.2, s_next, hb + 0.15)
            col_top = mix((148, 130, 110), (176, 156, 132), value_noise(s * 0.1, ci * 0.7, seed + 5))
            col_back = mix((108, 96, 86), (138, 120, 100), value_noise(s * 0.13, ci * 0.3, seed + 9))
            _add_quad_up(mesh, ea, eb, m_b, m_a, shade(col_top, rng.uniform(0.95, 1.05)))
            _add_quad_up(mesh, m_a, m_b, bk_b, bk_a, shade(col_back, rng.uniform(0.95, 1.04)))
        # Duvar dibi ve yüzeyine gömülü kayalar
        for k in range(26):
            s = -63.0 + k * (126.0 / 25.0) + rng.uniform(-1.8, 1.8)
            if wall == "east" and abs(s - layout.GATE_Z) < 5.4:
                continue
            h = self._wall_height(wall, s)
            if k < 15:
                r = rng.uniform(0.65, 1.45)
                off = rng.uniform(0.45, 1.05)
                sy = r * rng.uniform(0.62, 0.9)
                cx, cy, cz = self._wall_to_world(wall, off, s, sy * 0.52)
            else:
                v = rng.uniform(0.18, 0.90)
                off = self._wall_offset(wall, s, v, h) - rng.uniform(0.05, 0.3)
                r = rng.uniform(0.7, 1.55)
                sy = r * rng.uniform(0.65, 1.0)
                cx, cy, cz = self._wall_to_world(wall, off, s, v * h + sy * 0.25)
            add_ico_blob(mesh, (cx, cy, cz), (r, sy, r * rng.uniform(0.8, 1.25)),
                         rng.sample(ROCK_COLORS, 3), seed=seed * 100 + k, jitter=0.22,
                         rot=(rng.uniform(-12, 12), rng.uniform(0, 360), rng.uniform(-12, 12)),
                         shade_lo=0.86, shade_hi=1.12)

    @staticmethod
    def _face_tri(mesh: TriMesh, a, b, c, color, wall):
        """Duvar yüzeyi üçgenini içeri (oyun alanına) bakacak şekilde yönlendirir."""
        n = vcross(vsub(b, a), vsub(c, a))
        if wall == "west":
            inward = n[0] < 0
        elif wall == "east":
            inward = n[0] > 0
        elif wall == "south":
            inward = n[2] > 0
        else:
            inward = n[2] < 0
        if inward:
            b, c = c, b
        mesh.add_triangle(a, b, c, color)

    def _build_walls(self, mesh: TriMesh):
        self._build_one_wall(mesh, "west", 1001)
        self._build_one_wall(mesh, "east", 2002)
        self._build_one_wall(mesh, "north", 3003)
        self._build_one_wall(mesh, "south", 4004)
        # Köşe kaya kuleleri (oyun alanı dışında, siluet için)
        rng = random.Random(4242)
        for (cx, cz, base_h) in ((-60.5, -60.5, 0.0), (60.5, -60.5, 0.0), (-61.0, 56.0, 0.0), (61.0, 56.0, 0.0)):
            y = base_h
            for k in range(3):
                r = 5.8 - k * 1.15
                hgt = 7.5 - k * 0.8
                add_ico_blob(mesh, (cx + rng.uniform(-0.8, 0.8), y + hgt * 0.55, cz + rng.uniform(-0.8, 0.8)),
                             (r, hgt, r * rng.uniform(0.85, 1.1)), rng.sample(ROCK_COLORS, 3),
                             seed=9000 + k, jitter=0.2, rot=(rng.uniform(-8, 8), rng.uniform(0, 360), rng.uniform(-8, 8)),
                             shade_lo=0.86, shade_hi=1.10)
                y += hgt * 0.88

    def _build_pebbles(self, mesh: TriMesh):
        rng = random.Random(2468)
        for i in range(80):
            x = rng.uniform(-52.0, 52.0)
            z = rng.uniform(-51.0, 52.0)
            if layout.inside_lobby_footprint(x, z, margin=1.0):
                continue
            r = rng.uniform(0.08, 0.24)
            col = rng.choice([(142, 126, 106), (118, 104, 90), (160, 142, 118), (100, 92, 86)])
            add_ico_blob(mesh, (x, r * 0.42, z), (r, r * rng.uniform(0.5, 0.8), r * rng.uniform(0.8, 1.3)),
                         [col, shade(col, 0.88), shade(col, 1.08)], seed=5000 + i, jitter=0.2,
                         rot=(0, rng.uniform(0, 360), 0), shade_lo=0.88, shade_hi=1.08)

    # ------------------------------------------------------------- hover halkası
    def _make_ring_model(self, shader):
        mesh = TriMesh()
        sides = 30
        inner, outer = 0.84, 1.0
        for i in range(sides):
            a0 = 2 * math.pi * i / sides
            a1 = 2 * math.pi * (i + 1) / sides
            p0i = (math.cos(a0) * inner, 0.0, math.sin(a0) * inner)
            p1i = (math.cos(a1) * inner, 0.0, math.sin(a1) * inner)
            p0o = (math.cos(a0) * outer, 0.0, math.sin(a0) * outer)
            p1o = (math.cos(a1) * outer, 0.0, math.sin(a1) * outer)
            col = (255, 224, 118) if i % 2 == 0 else (255, 194, 66)
            _add_quad_up(mesh, p0i, p0o, p1o, p1i, col)
        return mesh.to_model(shader)

    # ------------------------------------------------------------- çizim: statik
    def prepare(self, camera, light: dict | None = None):
        self.shader.apply(camera, light or self.light)

    def draw_static(self, camera, time: float):
        rl.draw_model(self.static_model, _v3(0, 0, 0), 1.0, WHITE)
        # Güney duvarına yaslı kare salon (180° döndürülmüş: merdivenler kuzeye bakar)
        draw_model_ex(self.assets.lobby_platform, (layout.LOBBY_X, 0.0, layout.LOBBY_Z), AX_Y, 180.0, 1.0)
        # Dört yumurta kasası yan yana (standart, kraliyet, forest, çöl)
        crate_models = (self.assets.egg_stand, self.assets.egg_stand_royal, self.assets.egg_stand_forest,
                        self.assets.egg_stand_desert)
        crate_scales = (1.0, 0.92, 0.94, 0.92)
        crate_shadows = (0.84, 1.0, 1.0, 0.98)
        for i, sx in enumerate(layout.EGG_STAND_XS):
            model = crate_models[min(i, len(crate_models) - 1)]
            sc = crate_scales[min(i, len(crate_scales) - 1)]
            sh = crate_shadows[min(i, len(crate_shadows) - 1)]
            bob = math.sin(time * 1.4 + i * 1.7) * 0.025
            draw_model_ex(self.assets.shadow, (sx, layout.LOBBY_Y + 0.024, layout.EGG_STAND_Z),
                          AX_Y, 0.0, (sh, 1.0, sh))
            draw_model_ex(model, (sx, layout.LOBBY_Y + 0.012 + bob, layout.EGG_STAND_Z),
                          AX_Y, 180.0, sc)
        # Yağmur ormanındaki kasa (batıya, geçit yönüne bakar)
        rf_x, rf_z = layout.RAINFOREST_CRATE_X, layout.RAINFOREST_CRATE_Z
        rf_bob = math.sin(time * 1.4 + 5.0) * 0.025
        draw_model_ex(self.assets.shadow, (rf_x, 0.055, rf_z), AX_Y, 0.0, (1.05, 1.0, 1.05))
        draw_model_ex(self.assets.egg_stand_rainforest, (rf_x, 0.045 + rf_bob, rf_z), AX_Y, -90.0, 0.92)
        # Buz dünyasındaki üç kasa (buz, kar, ayaz) yan yana
        ice_crate_models = (self.assets.egg_stand_ice, self.assets.egg_stand_snow, self.assets.egg_stand_frost)
        for i, sx in enumerate(layout.ICE_CRATE_XS):
            bob = math.sin(time * 1.4 + 9.0 + i * 1.9) * 0.03
            draw_model_ex(self.assets.shadow, (sx, 0.06, layout.ICE_CRATE_Z), AX_Y, 0.0, (1.02, 1.0, 1.02))
            draw_model_ex(ice_crate_models[i], (sx, 0.055 + bob, layout.ICE_CRATE_Z), AX_Y, 180.0, 0.94)
        # Tüccar tezgâhları: ormanda pet yuvası, buzda kaykay
        slot_bob = math.sin(time * 1.1 + 2.0) * 0.008
        draw_model_ex(self.assets.shadow, (layout.SLOT_MERCHANT_X, 0.06, layout.SLOT_MERCHANT_Z),
                      AX_Y, 0.0, (1.5, 1.0, 1.1))
        draw_model_ex(self.assets.merchant_slot, (layout.SLOT_MERCHANT_X, 0.05 + slot_bob, layout.SLOT_MERCHANT_Z),
                      AX_Y, -90.0, 1.0)
        skate_bob = math.sin(time * 1.1 + 4.0) * 0.008
        draw_model_ex(self.assets.shadow, (layout.SKATE_MERCHANT_X, 0.06, layout.SKATE_MERCHANT_Z),
                      AX_Y, 0.0, (1.5, 1.0, 1.1))
        draw_model_ex(self.assets.merchant_skate, (layout.SKATE_MERCHANT_X, 0.055 + skate_bob, layout.SKATE_MERCHANT_Z),
                      AX_Y, -90.0, 1.0)
        # Doğu duvarındaki geçit kemeri
        draw_model_ex(self.assets.gate_arch, (layout.GATE_ARCH_X, 0.0, layout.GATE_Z), AX_Y, 0.0, 1.0)
        # Orman kuzeyindeki buz geçidi kemeri (kuzey geçişine uygun döndürülmüş)
        draw_model_ex(self.assets.gate_arch, (layout.ICE_GATE_X, 0.02, layout.ICE_GATE_Z), AX_Y, 90.0, 1.0)
        # Dijital dünyadaki kasa ve buz kuzeyindeki dijital geçit kemeri
        digi_bob = math.sin(time * 1.4 + 13.0) * 0.03
        draw_model_ex(self.assets.shadow, (layout.DIGI_CRATE_X, 0.08, layout.DIGI_CRATE_Z), AX_Y, 0.0, (1.02, 1.0, 1.02))
        draw_model_ex(self.assets.egg_stand_digital, (layout.DIGI_CRATE_X, 0.075 + digi_bob, layout.DIGI_CRATE_Z),
                      AX_Y, 180.0, 0.96)
        draw_model_ex(self.assets.gate_arch, (layout.DIGI_GATE_X, 0.04, layout.DIGI_GATE_Z), AX_Y, 90.0, 1.0)
        # Maden girişi (kuzey duvarına gömülü)
        gate_pos = (0.0, 0.0, -54.6)
        draw_model_ex(self.assets.shadow, (gate_pos[0], 0.025, gate_pos[2] + 1.2), AX_Y, 0.0, (3.2, 1.0, 2.0))
        draw_model_ex(self.assets.mine_gate, gate_pos, AX_Y, 0.0, 1.25)
        # Yumurta kasalarını çevreleyen zemin halkası
        pulse = 1.0 + 0.015 * math.sin(time * 2.2)
        draw_model_ex(self.ring_model, (layout.LOBBY_X, layout.LOBBY_Y + 0.036, layout.EGG_STAND_Z),
                      AX_Y, 0.0, (10.9 * pulse, 1.0, 2.7 * pulse))

    # ------------------------------------------------------------- çizim: altınlar
    @staticmethod
    def _gold_scale(kind: str, tier: int, capacity: int, node: dict | None = None) -> float:
        if kind == "pile":
            scale = 1.0
        elif kind == "chest":
            scale = 1.0 + 0.07 * tier
        else:
            scale = 1.0 + 0.06 * tier
        # Özel dev yığınlar (ormandaki dev sandık, buz merkez yığını) bilinçli olarak daha büyük çizilir
        if node is not None and node.get("huge"):
            try:
                scale *= float(node.get("scale_factor") or (1.9 if kind == "chest" else 2.4))
            except (TypeError, ValueError):
                scale *= 1.9 if kind == "chest" else 2.4
        return scale

    @staticmethod
    def _gold_radius(kind: str, tier: int) -> float:
        return {"pile": (0.85, 1.25, 1.65, 2.05, 2.55)[max(0, min(4, tier))],
                "chest": (1.15, 1.25, 1.35)[max(0, min(2, tier))],
                "barrel": (0.75, 0.82, 0.90)[max(0, min(2, tier))]}[kind]

    def node_center(self, node: dict, time: float = 0.0):
        """Tıklama/etiket hedefi olarak kullanılan yaklaşık yığın merkezi."""
        h = {"pile": (0.35, 0.6, 0.85, 1.15, 1.5), "chest": (0.65, 0.7, 0.76), "barrel": (0.65, 0.7, 0.76)}
        kind = node.get("kind", "pile")
        tier = max(0, min(len(h[kind]) - 1, int(node.get("tier", 0))))
        y = h[kind][tier]
        if node.get("huge"):
            y *= float(node.get("scale_factor") or 1.9)
        return (float(node["x"]), y, float(node["z"]))

    @staticmethod
    def gold_visual(node: dict) -> tuple[str, int]:
        """Kalan altın oranına göre görsel tür/kademe; hasar aldıkça model küçülür.

        Sandık ve varil hasar aldıkça altın yığınına dönüşür; yığınlar da
        azaldıkça bir alt kademenin modeline geçer.
        """
        kind = node.get("kind", "pile")
        tier = max(0, int(node.get("tier", 0)))
        cap = max(1, int(node.get("capacity", 1)))
        amount = max(0, int(node.get("amount", cap)))
        frac = max(0.0, min(1.0, amount / cap))
        if kind == "pile":
            if frac >= 0.92:
                return "pile", tier
            return "pile", max(0, min(tier, int(frac * (tier + 1) + 1e-6)))
        if frac > 0.72:
            return kind, tier
        if frac > 0.42:
            return "pile", 3 if tier >= 2 else 2
        if frac > 0.18:
            return "pile", 2 if tier >= 1 else 1
        return "pile", 1

    def draw_gold(self, gold_nodes: list[dict], time: float, hover_id: str | None = None, base_y: float = 0.0):
        # Uzaktakiler önce, yakındakiler sonra çizilir (2B etiket sıralaması için önemli değil)
        for node in gold_nodes:
            kind, tier = self.gold_visual(node)
            x, z = float(node["x"]), float(node["z"])
            yaw = float(node.get("rot", 0.0))
            model = self.assets.gold_model(kind, tier)
            scale = self._gold_scale(kind, tier, int(node.get("capacity", 0)), node)
            shadow_r = self._gold_radius(kind, tier) * 0.92 * (scale if node.get("huge") else 1.0)
            draw_model_ex(self.assets.shadow, (x, base_y + 0.032, z), AX_Y, 0.0, (shadow_r, 1.0, shadow_r * 0.92))
            if kind == "pile":
                bob = 0.0
                draw_model_ex(model, (x, base_y + 0.015, z), AX_Y, yaw, scale)
            elif kind == "chest":
                bob = math.sin(time * 1.7 + (hash(node.get("id", "")) % 100) * 0.1) * 0.012
                draw_model_ex(model, (x, base_y + 0.02 + max(0.0, bob), z), AX_Y, yaw, scale)
            else:
                bob = math.sin(time * 1.9 + (hash(node.get("id", "")) % 100) * 0.13) * 0.02
                draw_model_ex(model, (x, base_y + 0.02 + max(0.0, bob), z), AX_Y, yaw, scale)
            if hover_id == node.get("id"):
                r = self._gold_radius(kind, tier) * (0.94 + 0.06 * math.sin(time * 7.0))
                if node.get("huge"):
                    r *= scale
                draw_model_ex(self.ring_model, (x, base_y + 0.04, z), AX_Y, time * 80.0, (r, 1.0, r))

    # ------------------------------------------------------------- çizim: karakter
    def draw_character(self, color_idx: int, x, y, z, yaw_deg: float, phase: float, moving: bool,
                       time: float, scale: float = 1.0, shadow: bool = True, skateboard: bool = False):
        parts = self.assets.characters[int(color_idx) % len(self.assets.characters)]
        if shadow:
            draw_model_ex(self.assets.shadow, (x, y + 0.025, z), AX_Y, 0.0,
                          (0.86 * scale, 1.0, 0.82 * scale))
        if skateboard:
            # Kaykay: ayakların altında, yerde kayar (uçuş yok); hafif öne eğilme
            draw_model_ex(self.assets.skateboard, (x, y + 0.015, z), AX_Y, yaw_deg, scale)
        if moving:
            swing = math.sin(phase) * (4.0 if skateboard else 30.0)
            bob = abs(math.sin(phase)) * (0.012 if skateboard else 0.045)
            head_nod = math.sin(phase * 2.0) * 2.2
        else:
            swing = math.sin(time * 1.6 + color_idx) * 2.2
            bob = math.sin(time * 1.8 + color_idx * 0.7) * 0.014
            head_nod = math.sin(time * 1.2 + color_idx) * 1.2
        hip_y = y + 0.62 * scale + bob + (0.10 * scale if skateboard else 0.0)
        # Bacaklar
        for side, ang in ((-1.0, swing), (1.0, -swing)):
            ox, oz = rot_y_point(side * 0.17 * scale, 0.0, yaw_deg)
            axis, angle = yaw_swing_axis_angle(yaw_deg, ang)
            draw_model_ex(parts["leg"], (x + ox, hip_y, z + oz), axis, angle, scale)
        # Gövde (kaykayla giderken hafif öne eğik)
        if skateboard and moving:
            axis, angle = yaw_swing_axis_angle(yaw_deg, -9.0)
            draw_model_ex(parts["body"], (x, hip_y, z), axis, angle, scale)
        else:
            draw_model_ex(parts["body"], (x, hip_y, z), AX_Y, yaw_deg, scale)
        # Kollar (bacakların tersi; kaykayda denge için açık)
        arm_swing = swing * (0.35 if skateboard else 1.0)
        for side, ang in ((-1.0, -arm_swing), (1.0, arm_swing)):
            ox, oz = rot_y_point(side * 0.445 * scale, 0.0, yaw_deg)
            axis, angle = yaw_swing_axis_angle(yaw_deg, ang)
            draw_model_ex(parts["arm"], (x + ox, hip_y + 0.585 * scale, z + oz), axis, angle, scale)
        # Kafa
        axis, angle = yaw_swing_axis_angle(yaw_deg, (-6.0 if (skateboard and moving) else head_nod))
        draw_model_ex(parts["head"], (x, hip_y + 0.675 * scale, z), axis, angle, scale)
        top_y = hip_y + 0.675 * scale + 0.86 * scale
        return (x, top_y, z)

    def draw_pet(self, rarity: str, x, y, z, yaw_deg: float, slot: int, time: float, scale: float = 0.86,
                 species: str = "cat"):
        parts = self.assets.pet_parts(species, rarity)
        hover = 0.035 + 0.035 * math.sin(time * 2.3 + slot * 1.7)
        bob = math.sin(time * 1.7 + slot * 2.1) * 0.018
        base_y = y + hover + bob
        rig = PET_RIG.get(species) or {}
        hy = rig.get("hy", 0.60)
        hz = rig.get("hz", 0.38)
        ty = rig.get("ty", 0.46)
        tz_off = rig.get("tz", -0.38)
        draw_model_ex(self.assets.shadow, (x, y + 0.03, z), AX_Y, yaw_deg, (0.46 * scale, 1.0, 0.58 * scale))
        draw_model_ex(parts["body"], (x, base_y, z), AX_Y, yaw_deg, scale)
        hx, hz = rot_y_point(0.0, hz * scale, yaw_deg)
        nod = math.sin(time * 1.9 + slot) * 3.0
        axis, angle = yaw_swing_axis_angle(yaw_deg, nod)
        draw_model_ex(parts["head"], (x + hx, base_y + hy * scale, z + hz), axis, angle, scale)
        tx, tz = rot_y_point(0.0, tz_off * scale, yaw_deg)
        wag = math.sin(time * 4.6 + slot * 1.9) * 22.0
        draw_model_ex(parts["tail"], (x + tx, base_y + ty * scale, z + tz), AX_Y, yaw_deg + wag, scale)
