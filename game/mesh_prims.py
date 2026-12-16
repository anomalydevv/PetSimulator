# -*- coding: utf-8 -*-
"""TriMesh için düşük seviyeli şekil yardımcıları (kayalar, altınlar, süsler)."""
from __future__ import annotations

import math
import random

from game.render_base import TriMesh, clamp_byte, shade, vcross, vsub

# --------------------------------------------------------------------------- ikosahedron
_T = (1.0 + math.sqrt(5.0)) / 2.0
_ICO_VERTS = [
    (-1, _T, 0), (1, _T, 0), (-1, -_T, 0), (1, -_T, 0),
    (0, -1, _T), (0, 1, _T), (0, -1, -_T), (0, 1, -_T),
    (_T, 0, -1), (_T, 0, 1), (-_T, 0, -1), (-_T, 0, 1),
]
_ICO_VERTS = [tuple(v / math.sqrt(1.0 + _T * _T) for v in p) for p in _ICO_VERTS]
_ICO_FACES = [
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
]


def rotate_xyz(p, rot_deg):
    x, y, z = p
    rx, ry, rz = (math.radians(a) for a in rot_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    y, z = y * cx - z * sx, y * sx + z * cx
    x, z = x * cy + z * sy, -x * sy + z * cy
    x, y = x * cz - y * sz, x * sz + y * cz
    return (x, y, z)


def add_ico_blob(mesh: TriMesh, center, scale, colors, seed: int = 0, jitter: float = 0.16,
                 rot=(0.0, 0.0, 0.0), shade_lo: float = 0.82, shade_hi: float = 1.12) -> None:
    """Düzensiz, yüzeyi parçalı görünen taş/altın kütlesi (20 üçgen)."""
    rng = random.Random(seed)
    if isinstance(colors[0], (int, float)):
        colors = [colors]
    sx, sy, sz = scale
    pts = []
    for (x, y, z) in _ICO_VERTS:
        k = 1.0 + rng.uniform(-jitter, jitter)
        p = (x * sx * k, y * sy * k, z * sz * k)
        p = rotate_xyz(p, rot)
        pts.append((p[0] + center[0], p[1] + center[1], p[2] + center[2]))
    for fi, (ia, ib, ic) in enumerate(_ICO_FACES):
        a, b, c = pts[ia], pts[ib], pts[ic]
        n = vcross(vsub(b, a), vsub(c, a))
        mid = ((a[0] + b[0] + c[0]) / 3 - center[0], (a[1] + b[1] + c[1]) / 3 - center[1],
               (a[2] + b[2] + c[2]) / 3 - center[2])
        if n[0] * mid[0] + n[1] * mid[1] + n[2] * mid[2] < 0:
            b, c = c, b
        col = colors[rng.randrange(len(colors))] if len(colors) > 1 else colors[0]
        col = shade(col, rng.uniform(shade_lo, shade_hi))
        mesh.add_triangle(a, b, c, col)


def add_box(mesh: TriMesh, center, size, color, rot=(0.0, 0.0, 0.0), top_color=None) -> None:
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    corners = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    pts = []
    for p in corners:
        r = rotate_xyz(p, rot)
        pts.append((r[0] + center[0], r[1] + center[1], r[2] + center[2]))
    faces = [
        (4, 5, 6, 7), (1, 0, 3, 2), (5, 1, 2, 6),
        (0, 4, 7, 3), (3, 7, 6, 2), (0, 1, 5, 4),
    ]
    for fi, (a, b, c, d) in enumerate(faces):
        col = top_color if (top_color is not None and fi == 4) else color
        mesh.add_quad(pts[a], pts[b], pts[c], pts[d], col)


def add_coin(mesh: TriMesh, center, radius: float, thickness: float, color, rot=(90.0, 0.0, 0.0),
             sides: int = 10, edge_color=None) -> None:
    """Havada duran/ yığılmış altın para."""
    sides = max(5, int(sides))
    hy = thickness / 2.0
    edge = edge_color or shade(color, 0.82)
    top, bottom = [], []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        x, z = math.cos(a) * radius, math.sin(a) * radius
        for ring, y in ((top, hy), (bottom, -hy)):
            p = rotate_xyz((x, y, z), rot)
            ring.append((p[0] + center[0], p[1] + center[1], p[2] + center[2]))
    ctop = rotate_xyz((0, hy, 0), rot)
    ctop = (ctop[0] + center[0], ctop[1] + center[1], ctop[2] + center[2])
    cbot = rotate_xyz((0, -hy, 0), rot)
    cbot = (cbot[0] + center[0], cbot[1] + center[1], cbot[2] + center[2])
    hi = shade(color, 1.12)
    for i in range(sides):
        j = (i + 1) % sides
        mesh.add_triangle(ctop, top[j], top[i], hi)
        mesh.add_triangle(cbot, bottom[i], bottom[j], edge)
        mesh.add_quad(bottom[j], bottom[i], top[i], top[j], edge if i % 2 else color)


def add_cylinder(mesh: TriMesh, base_center, radius: float, height: float, color, sides: int = 12,
                 top_radius: float | None = None, top_color=None, cap_bottom: bool = True) -> None:
    """Tabanı base_center olan dikey silindir/konik."""
    sides = max(3, int(sides))
    r2 = radius if top_radius is None else top_radius
    bx, by, bz = base_center
    ring0, ring1 = [], []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        c, s = math.cos(a), math.sin(a)
        ring0.append((bx + radius * c, by, bz + radius * s))
        ring1.append((bx + r2 * c, by + height, bz + r2 * s))
    bottom_c = (bx, by, bz)
    top_c = (bx, by + height, bz)
    for i in range(sides):
        j = (i + 1) % sides
        edge_col = shade(color, 1.04 if i % 2 else 0.92)
        if r2 > 1e-5:
            mesh.add_quad(ring0[j], ring0[i], ring1[i], ring1[j], edge_col)
            mesh.add_triangle(top_c, ring1[j], ring1[i], top_color or color)
        else:
            mesh.add_triangle(ring0[j], ring0[i], top_c, edge_col)
        if cap_bottom:
            mesh.add_triangle(bottom_c, ring0[i], ring0[j], shade(color, 0.8))


def add_disc(mesh: TriMesh, center, radius: float, color, sides: int = 20) -> None:
    """Yatay (XZ düzlemi) ince disk; gölge ve zemin işaretleri için."""
    cx, cy, cz = center
    ring = [(cx + radius * math.cos(2 * math.pi * i / sides), cy,
             cz + radius * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    for i in range(sides):
        j = (i + 1) % sides
        mesh.add_triangle((cx, cy, cz), ring[j], ring[i], color)


def make_shadow_model(shader):
    mesh = TriMesh()
    add_disc(mesh, (0.0, 0.0, 0.0), 1.0, (44, 36, 30), sides=18)
    return mesh.to_model(shader)


# --------------------------------------------------------------------------- altın yığını modelleri
GOLD_BRIGHT = (255, 218, 96)
GOLD_MAIN = (255, 190, 58)
GOLD_DEEP = (224, 142, 34)
GOLD_PILE_COLORS = [GOLD_BRIGHT, GOLD_MAIN, GOLD_MAIN, GOLD_DEEP]

PILE_SHAPES = [
    # radius, height, nuggets, coins
    (0.62, 0.42, 12, 3),
    (0.92, 0.72, 20, 6),
    (1.25, 1.00, 30, 10),
    (1.62, 1.36, 42, 15),
    (2.10, 1.80, 62, 24),
]


def make_gold_pile_model(tier: int, shader):
    tier = max(0, min(len(PILE_SHAPES) - 1, int(tier)))
    radius, height, n_nuggets, n_coins = PILE_SHAPES[tier]
    rng = random.Random(9000 + tier * 77)
    mesh = TriMesh()
    # Zemin altın tozu / taban yığını
    add_disc(mesh, (0.0, 0.015, 0.0), radius * 0.98, (186, 126, 44), sides=18)
    # Alt katta büyük külçeler
    for i in range(n_nuggets):
        u = (i + 0.5) / n_nuggets
        layer = u ** 0.85
        y = 0.07 + height * (1.0 - layer) * 0.78 * rng.uniform(0.72, 1.0)
        ring = radius * (0.16 + 0.72 * (u ** 0.72)) * rng.uniform(0.62, 0.95)
        ang = i * 2.39996 + rng.uniform(-0.5, 0.5)
        x, z = math.cos(ang) * ring, math.sin(ang) * ring
        size = radius * (0.24 - 0.10 * (1.0 - u)) * rng.uniform(0.8, 1.18)
        add_ico_blob(mesh, (x, y, z), (size * 1.18, size * rng.uniform(0.62, 0.86), size),
                     GOLD_PILE_COLORS, seed=1000 + tier * 100 + i, jitter=0.2,
                     rot=(rng.uniform(-16, 16), rng.uniform(0, 360), rng.uniform(-16, 16)),
                     shade_lo=0.86, shade_hi=1.16)
    # Tepe altınları
    for i in range(max(3, n_nuggets // 6)):
        ang = rng.uniform(0, 2 * math.pi)
        rr = radius * 0.22 * rng.uniform(0, 1)
        size = radius * rng.uniform(0.16, 0.23)
        add_ico_blob(mesh, (math.cos(ang) * rr, height * 0.86 + i * size * 0.22, math.sin(ang) * rr),
                     (size * 1.2, size * 0.72, size), [GOLD_BRIGHT, GOLD_MAIN],
                     seed=3000 + tier * 100 + i, jitter=0.15,
                     rot=(rng.uniform(-20, 20), rng.uniform(0, 360), 0), shade_lo=0.95, shade_hi=1.12)
    # Paralar: etek çevresinde ve yığının üzerinde
    for i in range(n_coins):
        if i < n_coins // 2:
            ang = rng.uniform(0, 2 * math.pi)
            rr = radius * rng.uniform(0.82, 1.12)
            y = 0.06 + rng.uniform(0, 0.05)
        else:
            ang = rng.uniform(0, 2 * math.pi)
            rr = radius * rng.uniform(0.2, 0.62)
            y = height * rng.uniform(0.45, 0.9)
        add_coin(mesh, (math.cos(ang) * rr, y + 0.035, math.sin(ang) * rr),
                 radius * rng.uniform(0.12, 0.17), 0.055,
                 rng.choice([GOLD_BRIGHT, GOLD_MAIN, GOLD_BRIGHT]),
                 rot=(rng.uniform(55, 125), rng.uniform(0, 360), rng.uniform(-22, 22)),
                 sides=9, edge_color=GOLD_DEEP)
    # Efsane yığınına küçük altın taç
    if tier == 4:
        cy = height * 0.98
        add_cylinder(mesh, (0.0, cy, 0.0), 0.34, 0.26, GOLD_MAIN, sides=12, top_color=GOLD_BRIGHT)
        for k in range(5):
            a = 2 * math.pi * k / 5
            px, pz = math.cos(a) * 0.31, math.sin(a) * 0.31
            add_cylinder(mesh, (px, cy + 0.24, pz), 0.105, 0.30, GOLD_BRIGHT, sides=6, top_radius=0.015)
            add_ico_blob(mesh, (px, cy + 0.58, pz), (0.065, 0.065, 0.065), [(255, 238, 160)],
                         seed=700 + k, jitter=0.05)
    return mesh.to_model(shader)
