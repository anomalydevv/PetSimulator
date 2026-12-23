# -*- coding: utf-8 -*-
"""PSM model tanımları ve diske yazma.

Modeller kodda Python sözlüğü olarak tanımlanır, `assets/models/*.psm`
dosyalarına yazılır ve oyunda HER ZAMAN bu dosyalardan okunur. Böylece
PSM biçimi gerçekten çalışan tek model kaynağıdır.
"""
from __future__ import annotations

from pathlib import Path

from config import ASSET_DIR
from game import psm


# --------------------------------------------------------------------------- yardımcılar
def _p(op, kind, color=None, **kw):
    shape = {"type": kind}
    shape.update(kw)
    return {"op": op, "shape": shape, "color": color}


def _box(op, color, size, pos, rot=None, scale=None):
    p = _p(op, "box", color, size=list(size), pos=list(pos))
    if rot:
        p["rot"] = list(rot)
    if scale:
        p["scale"] = list(scale)
    return p


def _cyl(op, color, radius, height, pos, segments=12, top_radius=None, rot=None, scale=None):
    p = _p(op, "cylinder", color, radius=radius, height=height, segments=segments, pos=list(pos))
    if top_radius is not None:
        p["top_radius"] = top_radius
    if rot:
        p["rot"] = list(rot)
    if scale:
        p["scale"] = list(scale)
    return p


def _sph(op, color, radius, pos, segments=12, stacks=6, scale=None, rot=None):
    p = _p(op, "sphere", color, radius=radius, segments=segments, stacks=stacks, pos=list(pos))
    if scale:
        p["scale"] = list(scale)
    if rot:
        p["rot"] = list(rot)
    return p


# --------------------------------------------------------------------------- karakter
CHARACTER_PALETTES = [
    {   # 0 - Amber ceket
        "name": "Amber",
        "shirt": [224, 121, 61], "shirt_dark": [174, 84, 42],
    },
    {   # 1 - Turkuaz ceket
        "name": "Turkuaz",
        "shirt": [45, 142, 136], "shirt_dark": [30, 103, 102],
    },
    {   # 2 - Gül ceket
        "name": "Gül",
        "shirt": [201, 84, 107], "shirt_dark": [151, 56, 80],
    },
    {   # 3 - Gökyüzü ceket
        "name": "Gökyüzü",
        "shirt": [63, 120, 184], "shirt_dark": [44, 88, 144],
    },
]

CHARACTER_BASE_PALETTE = {
    "skin": [242, 194, 155], "nose": [224, 162, 122], "cheek": [238, 138, 128],
    "eye": [34, 28, 30], "mouth": [122, 66, 58], "hair": [62, 42, 32],
    "white": [255, 250, 235], "cap": [244, 183, 64], "cap_dark": [194, 132, 32],
    "lamp": [255, 246, 190],
    "shirt": [224, 121, 61], "shirt_dark": [174, 84, 42],
    "pants": [48, 62, 88], "pants_dark": [35, 46, 68],
    "shoe": [72, 50, 40], "shoe_sole": [38, 30, 28],
    "pack": [132, 88, 54], "pack_dark": [96, 62, 38],
}


def _character_spec() -> dict:
    leg = [
        _sph("base", "pants", 0.20, [0, -0.24, 0], segments=10, stacks=5, scale=[0.55, 1.25, 0.62]),
        _cyl("add", "pants_dark", 0.108, 0.075, [0, -0.445, 0], segments=10),
        _sph("add", "shoe", 0.16, [0, -0.555, 0.06], segments=10, stacks=5, scale=[0.92, 0.62, 1.36]),
        _box("add", "shoe_sole", [0.275, 0.04, 0.37], [0, -0.635, 0.06]),
    ]
    arm = [
        _sph("base", "shirt", 0.17, [0, -0.18, 0], segments=10, stacks=5, scale=[0.58, 1.36, 0.66]),
        _cyl("add", "shirt_dark", 0.104, 0.065, [0, -0.392, 0], segments=10),
        _sph("add", "skin", 0.105, [0, -0.472, 0], segments=10, stacks=5, scale=[0.95, 0.95, 0.95]),
    ]
    body = [
        _sph("base", "shirt", 0.40, [0, 0.33, 0], segments=12, stacks=6, scale=[0.92, 0.94, 0.56]),
        _box("add", "shirt", [0.60, 0.34, 0.36], [0, 0.085, 0]),
        _box("add", "shirt_dark", [0.27, 0.15, 0.055], [0, 0.135, 0.213]),
        _box("add", "shirt_dark", [0.035, 0.40, 0.03], [0, 0.34, 0.222]),
        _sph("add", "shirt_dark", 0.22, [0, 0.64, -0.06], segments=10, stacks=5, scale=[1.05, 0.5, 0.86]),
        _cyl("add", "skin", 0.12, 0.16, [0, 0.72, 0], segments=10),
        _box("add", "pack", [0.42, 0.40, 0.20], [0, 0.34, -0.30]),
        _box("add", "pack_dark", [0.26, 0.16, 0.06], [0, 0.24, -0.415]),
        _cyl("add", "cap", 0.058, 0.03, [-0.17, 0.44, 0.214], segments=10, rot=[90, 0, 0]),
    ]
    head = [
        _sph("base", "skin", 0.42, [0, 0.36, 0], segments=14, stacks=7, scale=[1.0, 0.94, 0.95]),
        _sph("add", "hair", 0.43, [0, 0.48, -0.075], segments=12, stacks=6, scale=[1.04, 0.80, 1.02]),
        _sph("add", "hair", 0.16, [0.10, 0.63, 0.30], segments=8, stacks=4, scale=[1.25, 0.45, 0.55]),
        _sph("add", "hair", 0.13, [-0.19, 0.60, 0.26], segments=8, stacks=4, scale=[0.9, 0.45, 0.55]),
        _sph("add", "cap", 0.39, [0, 0.66, -0.01], segments=12, stacks=6, scale=[1.03, 0.62, 1.05]),
        _cyl("add", "cap_dark", 0.49, 0.065, [0, 0.62, 0.04], segments=16, scale=[1.0, 1.0, 1.12]),
        _cyl("add", "cap_dark", 0.10, 0.07, [0, 0.72, 0.35], segments=10, rot=[90, 0, 0]),
        _cyl("add", "lamp", 0.076, 0.07, [0, 0.72, 0.405], segments=10, rot=[90, 0, 0]),
        _sph("add", "eye", 0.062, [0.15, 0.375, 0.378], segments=8, stacks=4, scale=[0.85, 1.15, 0.42]),
        _sph("add", "eye", 0.062, [-0.15, 0.375, 0.378], segments=8, stacks=4, scale=[0.85, 1.15, 0.42]),
        _sph("add", "white", 0.018, [0.132, 0.397, 0.403], segments=6, stacks=3),
        _sph("add", "white", 0.018, [-0.168, 0.397, 0.403], segments=6, stacks=3),
        _sph("add", "cheek", 0.07, [0.255, 0.29, 0.328], segments=8, stacks=4, scale=[1.0, 0.6, 0.3]),
        _sph("add", "cheek", 0.07, [-0.255, 0.29, 0.328], segments=8, stacks=4, scale=[1.0, 0.6, 0.3]),
        _box("add", "mouth", [0.085, 0.026, 0.03], [0, 0.265, 0.385]),
        _sph("add", "nose", 0.038, [0, 0.325, 0.398], segments=8, stacks=4, scale=[1.0, 0.85, 0.7]),
    ]
    return psm.new_spec("explorer", CHARACTER_BASE_PALETTE,
                        {"leg": leg, "arm": arm, "body": body, "head": head})


# --------------------------------------------------------------------------- kedi
CAT_PALETTES = {
    "common": {
        "name": "Sarman", "fur": [224, 146, 64], "fur_light": [245, 188, 105],
        "fur_dark": [166, 93, 38], "belly": [252, 236, 206], "eye": [58, 44, 24],
        "nose": [219, 124, 112], "inner_ear": [244, 170, 160], "white": [255, 250, 235],
        "collar": [204, 74, 58], "bell": [255, 214, 96],
    },
    "rare": {
        "name": "Gümüş Tekir", "fur": [128, 156, 182], "fur_light": [176, 200, 220],
        "fur_dark": [82, 108, 134], "belly": [238, 245, 250], "eye": [38, 66, 92],
        "nose": [215, 140, 150], "inner_ear": [232, 170, 180], "white": [255, 252, 246],
        "collar": [62, 104, 166], "bell": [222, 234, 246],
    },
    "legendary": {
        "name": "Altın Kedi", "fur": [248, 190, 58], "fur_light": [255, 226, 124],
        "fur_dark": [204, 132, 24], "belly": [255, 246, 212], "eye": [74, 52, 20],
        "nose": [222, 132, 108], "inner_ear": [255, 214, 150], "white": [255, 252, 240],
        "collar": [148, 48, 56], "bell": [255, 226, 130],
    },
}


def _cat_spec() -> dict:
    body = [
        _sph("base", "fur", 0.36, [0, 0.42, 0], segments=12, stacks=6, scale=[0.82, 0.76, 1.18]),
        _sph("add", "belly", 0.21, [0, 0.39, 0.31], segments=10, stacks=5, scale=[0.9, 0.9, 0.62]),
        _sph("add", "belly", 0.24, [0, 0.32, 0.15], segments=10, stacks=5, scale=[0.82, 0.6, 1.0]),
        _sph("add", "belly", 0.13, [0.17, 0.135, 0.25], segments=8, stacks=4, scale=[0.78, 1.0, 1.05]),
        _sph("add", "belly", 0.13, [-0.17, 0.135, 0.25], segments=8, stacks=4, scale=[0.78, 1.0, 1.05]),
        _sph("add", "belly", 0.13, [0.17, 0.135, -0.23], segments=8, stacks=4, scale=[0.78, 1.0, 1.05]),
        _sph("add", "belly", 0.13, [-0.17, 0.135, -0.23], segments=8, stacks=4, scale=[0.78, 1.0, 1.05]),
        _sph("add", "fur_dark", 0.12, [0, 0.692, -0.14], segments=8, stacks=4, scale=[1.6, 0.25, 0.35]),
        _sph("add", "fur_dark", 0.12, [0, 0.704, 0.02], segments=8, stacks=4, scale=[1.6, 0.25, 0.35]),
        _sph("add", "fur_dark", 0.12, [0, 0.692, 0.16], segments=8, stacks=4, scale=[1.6, 0.25, 0.35]),
        _cyl("add", "collar", 0.225, 0.065, [0, 0.615, 0.33], segments=12, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.058, [0, 0.565, 0.525], segments=8, stacks=4),
    ]
    head = [
        _sph("base", "fur", 0.30, [0, 0.05, 0], segments=12, stacks=6, scale=[1.02, 0.92, 0.96]),
        _cyl("add", "fur", 0.125, 0.23, [0.175, 0.29, 0.0], segments=8, top_radius=0.015, rot=[0, 0, -18]),
        _cyl("add", "fur", 0.125, 0.23, [-0.175, 0.29, 0.0], segments=8, top_radius=0.015, rot=[0, 0, 18]),
        _cyl("add", "inner_ear", 0.07, 0.14, [0.182, 0.29, 0.055], segments=6, top_radius=0.01, rot=[0, 0, -18]),
        _cyl("add", "inner_ear", 0.07, 0.14, [-0.182, 0.29, 0.055], segments=6, top_radius=0.01, rot=[0, 0, 18]),
        _sph("add", "fur_dark", 0.09, [0, 0.305, 0.02], segments=8, stacks=4, scale=[1.2, 0.3, 0.4]),
        _sph("add", "fur_dark", 0.07, [0, 0.297, 0.12], segments=8, stacks=4, scale=[1.0, 0.3, 0.4]),
        _sph("add", "belly", 0.13, [0, -0.035, 0.245], segments=10, stacks=5, scale=[1.0, 0.72, 0.62]),
        _sph("add", "nose", 0.032, [0, -0.005, 0.318], segments=8, stacks=4, scale=[1.0, 0.75, 0.6]),
        _sph("add", "eye", 0.055, [0.115, 0.055, 0.272], segments=8, stacks=4, scale=[0.82, 1.12, 0.45]),
        _sph("add", "eye", 0.055, [-0.115, 0.055, 0.272], segments=8, stacks=4, scale=[0.82, 1.12, 0.45]),
        _sph("add", "white", 0.017, [0.100, 0.078, 0.292], segments=6, stacks=3),
        _sph("add", "white", 0.017, [-0.130, 0.078, 0.292], segments=6, stacks=3),
        _box("add", "white", [0.19, 0.012, 0.012], [0.25, -0.028, 0.225], rot=[0, 0, 8]),
        _box("add", "white", [0.19, 0.012, 0.012], [-0.25, -0.028, 0.225], rot=[0, 0, -8]),
    ]
    tail = [
        _sph("base", "fur", 0.085, [0, 0.08, -0.02], segments=8, stacks=4),
        _sph("add", "fur", 0.09, [0, 0.26, -0.08], segments=8, stacks=4),
        _sph("add", "fur", 0.085, [0, 0.43, -0.17], segments=8, stacks=4),
        _sph("add", "fur_light", 0.078, [0, 0.57, -0.28], segments=8, stacks=4),
    ]
    return psm.new_spec("cat", CAT_PALETTES["common"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- tavşan
RABBIT_PALETTES = {
    "common": {
        "name": "Tavşan", "fur": [236, 226, 210], "fur_light": [252, 246, 236],
        "fur_dark": [190, 174, 152], "belly": [255, 250, 242], "eye": [46, 36, 32],
        "nose": [222, 132, 132], "inner_ear": [240, 176, 180], "white": [255, 252, 246],
        "tail": [250, 244, 236], "collar": [204, 74, 58], "bell": [255, 214, 96],
    },
    "rare": {
        "name": "Gümüş Tavşan", "fur": [166, 184, 206], "fur_light": [214, 226, 242],
        "fur_dark": [112, 130, 156], "belly": [242, 248, 254], "eye": [34, 50, 72],
        "nose": [214, 142, 162], "inner_ear": [206, 168, 196], "white": [250, 252, 255],
        "tail": [238, 244, 252], "collar": [62, 104, 166], "bell": [224, 236, 250],
    },
    "legendary": {
        "name": "Altın Tavşan", "fur": [250, 202, 84], "fur_light": [255, 234, 150],
        "fur_dark": [204, 136, 30], "belly": [255, 248, 214], "eye": [72, 48, 16],
        "nose": [226, 140, 118], "inner_ear": [255, 210, 156], "white": [255, 252, 240],
        "tail": [255, 244, 206], "collar": [148, 48, 56], "bell": [255, 228, 134],
    },
}


def _rabbit_spec() -> dict:
    body = [
        _sph("base", "fur", 0.36, [0, 0.40, 0], segments=12, stacks=6, scale=[0.90, 0.80, 1.10]),
        _sph("add", "belly", 0.23, [0, 0.37, 0.20], segments=10, stacks=5, scale=[0.95, 0.86, 0.72]),
        _sph("add", "fur_light", 0.16, [0, 0.56, 0.25], segments=8, stacks=4, scale=[0.92, 0.72, 0.66]),
        _sph("add", "fur", 0.22, [0.23, 0.30, -0.12], segments=8, stacks=4, scale=[0.72, 0.95, 1.05]),
        _sph("add", "fur", 0.22, [-0.23, 0.30, -0.12], segments=8, stacks=4, scale=[0.72, 0.95, 1.05]),
        _sph("add", "fur_dark", 0.12, [0, 0.66, -0.22], segments=8, stacks=4, scale=[1.5, 0.9, 0.8]),
        _sph("add", "white", 0.13, [0.14, 0.11, 0.28], segments=8, stacks=4, scale=[0.78, 0.66, 1.25]),
        _sph("add", "white", 0.13, [-0.14, 0.11, 0.28], segments=8, stacks=4, scale=[0.78, 0.66, 1.25]),
        _sph("add", "white", 0.15, [0.22, 0.10, -0.08], segments=8, stacks=4, scale=[0.78, 0.62, 1.55]),
        _sph("add", "white", 0.15, [-0.22, 0.10, -0.08], segments=8, stacks=4, scale=[0.78, 0.62, 1.55]),
        _cyl("add", "collar", 0.225, 0.06, [0, 0.615, 0.28], segments=12, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.058, [0, 0.565, 0.47], segments=8, stacks=4),
    ]
    head = [
        _sph("base", "fur", 0.30, [0, 0.05, 0], segments=12, stacks=6, scale=[1.02, 0.94, 0.98]),
        _sph("add", "fur_light", 0.11, [0, 0.25, -0.03], segments=8, stacks=4, scale=[1.15, 0.5, 0.8]),
        _cyl("add", "fur", 0.105, 0.50, [0.145, 0.53, -0.03], segments=10, top_radius=0.085, rot=[0, 0, -7]),
        _cyl("add", "fur", 0.105, 0.50, [-0.145, 0.53, -0.03], segments=10, top_radius=0.085, rot=[0, 0, 7]),
        _cyl("add", "inner_ear", 0.055, 0.36, [0.152, 0.55, 0.045], segments=8, top_radius=0.04, rot=[0, 0, -7]),
        _cyl("add", "inner_ear", 0.055, 0.36, [-0.152, 0.55, 0.045], segments=8, top_radius=0.04, rot=[0, 0, 7]),
        _sph("add", "belly", 0.135, [0, -0.035, 0.24], segments=10, stacks=5, scale=[1.02, 0.78, 0.68]),
        _sph("add", "white", 0.08, [0.16, -0.03, 0.20], segments=8, stacks=4, scale=[1.0, 0.8, 0.75]),
        _sph("add", "white", 0.08, [-0.16, -0.03, 0.20], segments=8, stacks=4, scale=[1.0, 0.8, 0.75]),
        _sph("add", "nose", 0.034, [0, 0.0, 0.325], segments=8, stacks=4, scale=[1.0, 0.78, 0.6]),
        _box("add", "white", [0.052, 0.048, 0.02], [0, -0.062, 0.315]),
        _sph("add", "eye", 0.055, [0.115, 0.065, 0.272], segments=8, stacks=4, scale=[0.82, 1.12, 0.45]),
        _sph("add", "eye", 0.055, [-0.115, 0.065, 0.272], segments=8, stacks=4, scale=[0.82, 1.12, 0.45]),
        _sph("add", "white", 0.017, [0.100, 0.088, 0.292], segments=6, stacks=3),
        _sph("add", "white", 0.017, [-0.130, 0.088, 0.292], segments=6, stacks=3),
        _box("add", "white", [0.20, 0.012, 0.012], [0.27, -0.035, 0.215], rot=[0, 0, 8]),
        _box("add", "white", [0.20, 0.012, 0.012], [-0.27, -0.035, 0.215], rot=[0, 0, -8]),
    ]
    tail = [
        _sph("base", "tail", 0.145, [0, 0.07, 0], segments=10, stacks=5),
        _sph("add", "fur_light", 0.11, [0.05, 0.12, 0.03], segments=8, stacks=4),
        _sph("add", "fur_light", 0.09, [-0.06, 0.05, -0.05], segments=8, stacks=4),
    ]
    return psm.new_spec("rabbit", RABBIT_PALETTES["common"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- tilki
FOX_PALETTES = {
    "common": {
        "name": "Tilki", "fur": [228, 122, 54], "fur_light": [248, 166, 86],
        "fur_dark": [128, 66, 36], "belly": [255, 244, 226], "eye": [52, 34, 20],
        "nose": [38, 28, 26], "inner_ear": [238, 170, 150], "white": [255, 250, 240],
        "collar": [72, 120, 170], "bell": [255, 214, 96],
    },
    "rare": {
        "name": "Gümüş Tilki", "fur": [150, 168, 196], "fur_light": [200, 214, 234],
        "fur_dark": [92, 108, 136], "belly": [240, 246, 252], "eye": [32, 50, 76],
        "nose": [36, 40, 52], "inner_ear": [210, 176, 206], "white": [250, 252, 255],
        "collar": [62, 104, 166], "bell": [224, 238, 250],
    },
    "legendary": {
        "name": "Altın Tilki", "fur": [250, 196, 70], "fur_light": [255, 228, 138],
        "fur_dark": [198, 126, 26], "belly": [255, 248, 214], "eye": [70, 46, 16],
        "nose": [44, 30, 18], "inner_ear": [255, 208, 150], "white": [255, 252, 240],
        "collar": [150, 48, 56], "bell": [255, 230, 134],
    },
}


def _fox_spec() -> dict:
    body = [
        _sph("base", "fur", 0.36, [0, 0.42, 0], segments=12, stacks=6, scale=[0.80, 0.74, 1.22]),
        _sph("add", "belly", 0.22, [0, 0.36, 0.16], segments=10, stacks=5, scale=[0.85, 0.70, 1.0]),
        _sph("add", "white", 0.20, [0, 0.41, 0.30], segments=10, stacks=5, scale=[0.90, 0.95, 0.62]),
        _sph("add", "fur_dark", 0.115, [0.15, 0.12, 0.26], segments=8, stacks=4, scale=[0.80, 1.15, 0.95]),
        _sph("add", "fur_dark", 0.115, [-0.15, 0.12, 0.26], segments=8, stacks=4, scale=[0.80, 1.15, 0.95]),
        _sph("add", "fur_dark", 0.12, [0.17, 0.11, -0.24], segments=8, stacks=4, scale=[0.80, 1.05, 1.25]),
        _sph("add", "fur_dark", 0.12, [-0.17, 0.11, -0.24], segments=8, stacks=4, scale=[0.80, 1.05, 1.25]),
        _sph("add", "fur_dark", 0.12, [0, 0.665, -0.10], segments=8, stacks=4, scale=[1.35, 0.28, 0.42]),
        _sph("add", "fur_dark", 0.11, [0, 0.675, 0.06], segments=8, stacks=4, scale=[1.35, 0.28, 0.42]),
        _cyl("add", "collar", 0.22, 0.065, [0, 0.615, 0.30], segments=12, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.06, [0, 0.565, 0.495], segments=8, stacks=4),
    ]
    head = [
        _sph("base", "fur", 0.30, [0, 0.05, 0], segments=12, stacks=6, scale=[1.04, 0.92, 1.0]),
        _cyl("add", "fur", 0.135, 0.30, [0.185, 0.31, -0.01], segments=8, top_radius=0.012, rot=[0, 0, -16]),
        _cyl("add", "fur", 0.135, 0.30, [-0.185, 0.31, -0.01], segments=8, top_radius=0.012, rot=[0, 0, 16]),
        _cyl("add", "fur_dark", 0.06, 0.12, [0.222, 0.44, -0.01], segments=6, top_radius=0.01, rot=[0, 0, -16]),
        _cyl("add", "fur_dark", 0.06, 0.12, [-0.222, 0.44, -0.01], segments=6, top_radius=0.01, rot=[0, 0, 16]),
        _cyl("add", "inner_ear", 0.07, 0.16, [0.188, 0.30, 0.05], segments=6, top_radius=0.01, rot=[0, 0, -16]),
        _cyl("add", "inner_ear", 0.07, 0.16, [-0.188, 0.30, 0.05], segments=6, top_radius=0.01, rot=[0, 0, 16]),
        _sph("add", "belly", 0.16, [0, -0.03, 0.23], segments=10, stacks=5, scale=[0.82, 0.70, 1.05]),
        _sph("add", "white", 0.14, [0.13, -0.035, 0.19], segments=10, stacks=5, scale=[0.95, 0.74, 0.92]),
        _sph("add", "white", 0.14, [-0.13, -0.035, 0.19], segments=10, stacks=5, scale=[0.95, 0.74, 0.92]),
        _sph("add", "nose", 0.048, [0, 0.025, 0.415], segments=8, stacks=4, scale=[1.05, 0.8, 0.8]),
        _sph("add", "eye", 0.055, [0.12, 0.085, 0.272], segments=8, stacks=4, scale=[0.85, 1.1, 0.45]),
        _sph("add", "eye", 0.055, [-0.12, 0.085, 0.272], segments=8, stacks=4, scale=[0.85, 1.1, 0.45]),
        _sph("add", "white", 0.017, [0.104, 0.108, 0.292], segments=6, stacks=3),
        _sph("add", "white", 0.017, [-0.136, 0.108, 0.292], segments=6, stacks=3),
        _box("add", "white", [0.19, 0.012, 0.012], [0.27, -0.04, 0.215], rot=[0, 0, 8]),
        _box("add", "white", [0.19, 0.012, 0.012], [-0.27, -0.04, 0.215], rot=[0, 0, -8]),
    ]
    tail = [
        _sph("base", "fur", 0.15, [0, 0.09, 0], segments=10, stacks=5),
        _sph("add", "fur", 0.17, [0, 0.27, -0.07], segments=10, stacks=5),
        _sph("add", "fur_light", 0.16, [0, 0.45, -0.12], segments=10, stacks=5),
        _sph("add", "white", 0.125, [0, 0.62, -0.16], segments=8, stacks=4, scale=[0.9, 1.15, 0.9]),
        _sph("add", "fur_dark", 0.08, [0.08, 0.33, 0.02], segments=8, stacks=4),
    ]
    return psm.new_spec("fox", FOX_PALETTES["common"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- maymun
MONKEY_PALETTES = {
    "common": {
        "name": "Maymun", "fur": [124, 84, 54], "fur_light": [178, 128, 84],
        "fur_dark": [84, 56, 36], "belly": [236, 192, 150], "inner_ear": [204, 150, 118],
        "eye": [34, 24, 18], "nose": [84, 56, 44], "white": [255, 248, 232],
        "mouth": [110, 60, 48], "collar": [204, 74, 58], "bell": [255, 214, 96],
    },
}


def _monkey_spec() -> dict:
    body = [
        _sph("base", "fur", 0.36, [0, 0.42, 0], segments=10, stacks=5, scale=[0.80, 0.78, 1.08]),
        _sph("add", "belly", 0.22, [0, 0.38, 0.24], segments=8, stacks=4, scale=[0.85, 0.95, 0.62]),
        _sph("add", "belly", 0.15, [0, 0.56, 0.25], segments=8, stacks=4, scale=[0.90, 0.70, 0.55]),
        _sph("add", "fur", 0.11, [0.27, 0.36, 0.20], segments=8, stacks=4, scale=[0.72, 1.35, 0.80]),
        _sph("add", "fur", 0.11, [-0.27, 0.36, 0.20], segments=8, stacks=4, scale=[0.72, 1.35, 0.80]),
        _sph("add", "belly", 0.085, [0.27, 0.19, 0.28], segments=6, stacks=3, scale=[0.90, 0.80, 1.0]),
        _sph("add", "belly", 0.085, [-0.27, 0.19, 0.28], segments=6, stacks=3, scale=[0.90, 0.80, 1.0]),
        _sph("add", "fur", 0.12, [0.18, 0.14, 0.18], segments=8, stacks=4, scale=[0.85, 0.78, 1.05]),
        _sph("add", "fur", 0.12, [-0.18, 0.14, 0.18], segments=8, stacks=4, scale=[0.85, 0.78, 1.05]),
        _sph("add", "belly", 0.085, [0.18, 0.075, 0.27], segments=6, stacks=3, scale=[0.95, 0.62, 1.15]),
        _sph("add", "belly", 0.085, [-0.18, 0.075, 0.27], segments=6, stacks=3, scale=[0.95, 0.62, 1.15]),
        _cyl("add", "collar", 0.21, 0.055, [0, 0.62, 0.27], segments=10, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.052, [0, 0.575, 0.44], segments=6, stacks=3),
    ]
    head = [
        _sph("base", "fur", 0.28, [0, 0.05, 0], segments=10, stacks=5, scale=[1.06, 0.96, 1.0]),
        _sph("add", "belly", 0.21, [0, 0.025, 0.17], segments=10, stacks=5, scale=[0.98, 0.86, 0.60]),
        _sph("add", "fur", 0.115, [0.31, 0.07, 0.0], segments=8, stacks=4, scale=[0.90, 1.05, 0.45]),
        _sph("add", "fur", 0.115, [-0.31, 0.07, 0.0], segments=8, stacks=4, scale=[0.90, 1.05, 0.45]),
        _sph("add", "inner_ear", 0.075, [0.325, 0.07, 0.035], segments=6, stacks=3, scale=[0.75, 0.80, 0.35]),
        _sph("add", "inner_ear", 0.075, [-0.325, 0.07, 0.035], segments=6, stacks=3, scale=[0.75, 0.80, 0.35]),
        _sph("add", "fur_dark", 0.085, [0.105, 0.185, 0.19], segments=6, stacks=3, scale=[1.15, 0.42, 0.50]),
        _sph("add", "fur_dark", 0.085, [-0.105, 0.185, 0.19], segments=6, stacks=3, scale=[1.15, 0.42, 0.50]),
        _sph("add", "belly", 0.125, [0, -0.035, 0.25], segments=8, stacks=4, scale=[1.0, 0.78, 0.78]),
        _sph("add", "nose", 0.038, [0, 0.0, 0.35], segments=6, stacks=3, scale=[1.1, 0.78, 0.70]),
        _box("add", "mouth", [0.085, 0.022, 0.03], [0, -0.075, 0.325]),
        _sph("add", "eye", 0.052, [0.105, 0.07, 0.262], segments=6, stacks=3, scale=[0.85, 1.1, 0.50]),
        _sph("add", "eye", 0.052, [-0.105, 0.07, 0.262], segments=6, stacks=3, scale=[0.85, 1.1, 0.50]),
        _sph("add", "white", 0.016, [0.092, 0.088, 0.292], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.118, 0.088, 0.292], segments=5, stacks=3),
    ]
    tail = [
        _sph("base", "fur", 0.075, [0, 0.05, 0], segments=6, stacks=3),
        _sph("add", "fur", 0.075, [0.02, 0.19, -0.06], segments=6, stacks=3),
        _sph("add", "fur", 0.07, [0.07, 0.32, -0.10], segments=6, stacks=3),
        _sph("add", "fur", 0.065, [0.15, 0.43, -0.09], segments=6, stacks=3),
        _sph("add", "fur", 0.06, [0.22, 0.52, -0.03], segments=6, stacks=3),
        _sph("add", "fur_light", 0.055, [0.25, 0.58, 0.05], segments=6, stacks=3),
    ]
    return psm.new_spec("monkey", MONKEY_PALETTES["common"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- kaplan
TIGER_PALETTES = {
    "rare": {
        "name": "Kaplan", "fur": [232, 128, 48], "fur_light": [250, 178, 96],
        "fur_dark": [36, 30, 28], "belly": [255, 246, 230], "eye": [86, 132, 58],
        "nose": [214, 128, 120], "inner_ear": [232, 180, 160], "white": [255, 252, 244],
        "mouth": [96, 42, 36], "collar": [72, 120, 170], "bell": [255, 214, 96],
    },
}


def _tiger_spec() -> dict:
    body = [
        _sph("base", "fur", 0.38, [0, 0.44, 0], segments=10, stacks=5, scale=[0.84, 0.78, 1.22]),
        _sph("add", "belly", 0.23, [0, 0.38, 0.28], segments=8, stacks=4, scale=[0.86, 0.90, 0.62]),
        _sph("add", "belly", 0.16, [0, 0.58, 0.27], segments=8, stacks=4, scale=[0.90, 0.70, 0.55]),
        _sph("add", "fur", 0.13, [0.20, 0.16, 0.26], segments=8, stacks=4, scale=[0.80, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [-0.20, 0.16, 0.26], segments=8, stacks=4, scale=[0.80, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [0.20, 0.16, -0.24], segments=8, stacks=4, scale=[0.80, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [-0.20, 0.16, -0.24], segments=8, stacks=4, scale=[0.80, 1.0, 1.0]),
        _sph("add", "belly", 0.09, [0.20, 0.06, 0.31], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [-0.20, 0.06, 0.31], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [0.20, 0.06, -0.29], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [-0.20, 0.06, -0.29], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "fur_dark", 0.115, [0, 0.735, -0.12], segments=6, stacks=3, scale=[1.35, 0.28, 0.36]),
        _sph("add", "fur_dark", 0.115, [0, 0.755, 0.04], segments=6, stacks=3, scale=[1.45, 0.28, 0.32]),
        _sph("add", "fur_dark", 0.105, [0, 0.735, 0.20], segments=6, stacks=3, scale=[1.30, 0.28, 0.32]),
        _sph("add", "fur_dark", 0.105, [0.335, 0.54, 0.02], segments=6, stacks=3, scale=[0.34, 0.90, 0.34]),
        _sph("add", "fur_dark", 0.105, [-0.335, 0.54, 0.02], segments=6, stacks=3, scale=[0.34, 0.90, 0.34]),
        _sph("add", "fur_dark", 0.10, [0.33, 0.54, -0.20], segments=6, stacks=3, scale=[0.34, 0.85, 0.30]),
        _sph("add", "fur_dark", 0.10, [-0.33, 0.54, -0.20], segments=6, stacks=3, scale=[0.34, 0.85, 0.30]),
        _cyl("add", "collar", 0.225, 0.06, [0, 0.635, 0.31], segments=10, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.056, [0, 0.59, 0.48], segments=6, stacks=3),
    ]
    head = [
        _sph("base", "fur", 0.31, [0, 0.06, 0], segments=10, stacks=6, scale=[1.08, 0.94, 1.0]),
        _sph("add", "fur", 0.11, [0.22, 0.30, -0.02], segments=6, stacks=3, scale=[0.90, 0.90, 0.55]),
        _sph("add", "fur", 0.11, [-0.22, 0.30, -0.02], segments=6, stacks=3, scale=[0.90, 0.90, 0.55]),
        _sph("add", "inner_ear", 0.06, [0.22, 0.30, 0.03], segments=5, stacks=3, scale=[0.70, 0.70, 0.40]),
        _sph("add", "inner_ear", 0.06, [-0.22, 0.30, 0.03], segments=5, stacks=3, scale=[0.70, 0.70, 0.40]),
        _sph("add", "white", 0.13, [0.22, -0.03, 0.12], segments=8, stacks=4, scale=[0.90, 0.85, 0.80]),
        _sph("add", "white", 0.13, [-0.22, -0.03, 0.12], segments=8, stacks=4, scale=[0.90, 0.85, 0.80]),
        _sph("add", "belly", 0.14, [0, -0.04, 0.25], segments=8, stacks=4, scale=[1.05, 0.78, 0.75]),
        _sph("add", "nose", 0.042, [0, 0.005, 0.355], segments=6, stacks=3, scale=[1.15, 0.80, 0.70]),
        _box("add", "mouth", [0.08, 0.02, 0.025], [0, -0.08, 0.33]),
        _sph("add", "eye", 0.05, [0.115, 0.075, 0.265], segments=6, stacks=3, scale=[0.85, 1.05, 0.50]),
        _sph("add", "eye", 0.05, [-0.115, 0.075, 0.265], segments=6, stacks=3, scale=[0.85, 1.05, 0.50]),
        _sph("add", "white", 0.016, [0.10, 0.092, 0.293], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.13, 0.092, 0.293], segments=5, stacks=3),
        _sph("add", "fur_dark", 0.06, [0.11, 0.19, 0.22], segments=5, stacks=3, scale=[1.1, 0.35, 0.50]),
        _sph("add", "fur_dark", 0.06, [-0.11, 0.19, 0.22], segments=5, stacks=3, scale=[1.1, 0.35, 0.50]),
        _box("add", "fur_dark", [0.055, 0.16, 0.03], [0, 0.21, 0.26]),
        _box("add", "fur_dark", [0.045, 0.13, 0.03], [0.075, 0.20, 0.25]),
        _box("add", "fur_dark", [0.045, 0.13, 0.03], [-0.075, 0.20, 0.25]),
        _box("add", "white", [0.20, 0.012, 0.012], [0.27, -0.04, 0.22], rot=[0, 0, 8]),
        _box("add", "white", [0.20, 0.012, 0.012], [-0.27, -0.04, 0.22], rot=[0, 0, -8]),
    ]
    tail = [
        _sph("base", "fur", 0.085, [0, 0.06, 0], segments=6, stacks=3),
        _sph("add", "fur", 0.09, [0, 0.16, -0.10], segments=6, stacks=3),
        _sph("add", "fur_dark", 0.082, [0, 0.24, -0.22], segments=6, stacks=3),
        _sph("add", "fur", 0.085, [0, 0.30, -0.36], segments=6, stacks=3),
        _sph("add", "fur_dark", 0.075, [0, 0.34, -0.50], segments=6, stacks=3),
        _sph("add", "belly", 0.07, [0, 0.35, -0.62], segments=6, stacks=3),
    ]
    return psm.new_spec("tiger", TIGER_PALETTES["rare"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- aslan (mythic)
LION_PALETTES = {
    "mythic": {
        "name": "Aslan", "fur": [238, 178, 70], "fur_light": [252, 214, 120],
        "fur_dark": [178, 112, 34], "mane": [146, 80, 28], "mane_light": [196, 120, 42],
        "belly": [255, 238, 196], "eye": [92, 52, 16], "nose": [104, 62, 44],
        "inner_ear": [222, 170, 120], "white": [255, 248, 226], "mouth": [96, 52, 36],
        "collar": [148, 48, 56], "bell": [255, 226, 130],
    },
}


def _lion_spec() -> dict:
    body = [
        _sph("base", "fur", 0.38, [0, 0.44, 0], segments=10, stacks=5, scale=[0.86, 0.80, 1.18]),
        _sph("add", "belly", 0.22, [0, 0.38, 0.27], segments=8, stacks=4, scale=[0.85, 0.90, 0.62]),
        _sph("add", "belly", 0.16, [0, 0.58, 0.25], segments=8, stacks=4, scale=[0.90, 0.70, 0.55]),
        _sph("add", "fur", 0.13, [0.20, 0.16, 0.25], segments=8, stacks=4, scale=[0.82, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [-0.20, 0.16, 0.25], segments=8, stacks=4, scale=[0.82, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [0.20, 0.16, -0.23], segments=8, stacks=4, scale=[0.82, 1.0, 1.0]),
        _sph("add", "fur", 0.13, [-0.20, 0.16, -0.23], segments=8, stacks=4, scale=[0.82, 1.0, 1.0]),
        _sph("add", "belly", 0.09, [0.20, 0.06, 0.31], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [-0.20, 0.06, 0.31], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [0.20, 0.06, -0.29], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _sph("add", "belly", 0.09, [-0.20, 0.06, -0.29], segments=6, stacks=3, scale=[0.95, 0.65, 1.15]),
        _cyl("add", "collar", 0.225, 0.06, [0, 0.635, 0.28], segments=10, scale=[1.0, 1.0, 0.85]),
        _sph("add", "bell", 0.056, [0, 0.59, 0.45], segments=6, stacks=3),
    ]
    head = [
        _sph("base", "mane", 0.42, [0, 0.06, -0.08], segments=10, stacks=6, scale=[1.14, 1.12, 0.88]),
        _sph("add", "mane_light", 0.17, [0, 0.40, -0.04], segments=6, stacks=3, scale=[1.0, 0.90, 0.80]),
        _sph("add", "mane_light", 0.18, [0.35, 0.20, -0.03], segments=6, stacks=3, scale=[0.90, 1.0, 0.80]),
        _sph("add", "mane_light", 0.18, [-0.35, 0.20, -0.03], segments=6, stacks=3, scale=[0.90, 1.0, 0.80]),
        _sph("add", "mane", 0.17, [0.34, -0.06, -0.02], segments=6, stacks=3, scale=[0.90, 1.0, 0.80]),
        _sph("add", "mane", 0.17, [-0.34, -0.06, -0.02], segments=6, stacks=3, scale=[0.90, 1.0, 0.80]),
        _sph("add", "mane_light", 0.15, [0.20, -0.26, 0.0], segments=6, stacks=3, scale=[0.90, 0.90, 0.80]),
        _sph("add", "mane_light", 0.15, [-0.20, -0.26, 0.0], segments=6, stacks=3, scale=[0.90, 0.90, 0.80]),
        _sph("add", "fur", 0.30, [0, 0.06, 0.10], segments=10, stacks=6, scale=[1.0, 0.94, 0.88]),
        _sph("add", "fur", 0.09, [0.23, 0.28, 0.08], segments=6, stacks=3, scale=[0.90, 0.90, 0.50]),
        _sph("add", "fur", 0.09, [-0.23, 0.28, 0.08], segments=6, stacks=3, scale=[0.90, 0.90, 0.50]),
        _sph("add", "inner_ear", 0.05, [0.23, 0.28, 0.12], segments=5, stacks=3, scale=[0.70, 0.70, 0.40]),
        _sph("add", "inner_ear", 0.05, [-0.23, 0.28, 0.12], segments=5, stacks=3, scale=[0.70, 0.70, 0.40]),
        _sph("add", "belly", 0.14, [0, -0.03, 0.33], segments=8, stacks=4, scale=[1.05, 0.78, 0.75]),
        _sph("add", "nose", 0.042, [0, 0.02, 0.43], segments=6, stacks=3, scale=[1.15, 0.80, 0.70]),
        _box("add", "mouth", [0.08, 0.02, 0.025], [0, -0.085, 0.405]),
        _sph("add", "eye", 0.05, [0.115, 0.075, 0.325], segments=6, stacks=3, scale=[0.85, 1.05, 0.50]),
        _sph("add", "eye", 0.05, [-0.115, 0.075, 0.325], segments=6, stacks=3, scale=[0.85, 1.05, 0.50]),
        _sph("add", "white", 0.016, [0.10, 0.092, 0.353], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.13, 0.092, 0.353], segments=5, stacks=3),
        _sph("add", "fur_dark", 0.06, [0.11, 0.19, 0.28], segments=5, stacks=3, scale=[1.1, 0.35, 0.50]),
        _sph("add", "fur_dark", 0.06, [-0.11, 0.19, 0.28], segments=5, stacks=3, scale=[1.1, 0.45, 0.50]),
        _box("add", "white", [0.20, 0.012, 0.012], [0.27, -0.04, 0.30], rot=[0, 0, 8]),
        _box("add", "white", [0.20, 0.012, 0.012], [-0.27, -0.04, 0.30], rot=[0, 0, -8]),
    ]
    tail = [
        _sph("base", "fur", 0.085, [0, 0.06, 0], segments=6, stacks=3),
        _sph("add", "fur", 0.09, [0, 0.15, -0.11], segments=6, stacks=3),
        _sph("add", "fur", 0.085, [0, 0.22, -0.24], segments=6, stacks=3),
        _sph("add", "fur", 0.08, [0, 0.26, -0.37], segments=6, stacks=3),
        _sph("add", "fur_light", 0.10, [0, 0.28, -0.48], segments=6, stacks=3, scale=[0.90, 1.10, 0.95]),
        _sph("add", "mane", 0.09, [0, 0.27, -0.59], segments=6, stacks=3, scale=[0.90, 1.05, 0.95]),
    ]
    return psm.new_spec("lion", LION_PALETTES["mythic"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- dinozor (mythic)
DINO_PALETTES = {
    "mythic": {
        "name": "Dinozor", "fur": [86, 150, 96], "fur_light": [134, 190, 116],
        "fur_dark": [52, 102, 72], "belly": [230, 220, 150], "eye": [250, 196, 48],
        "nose": [40, 70, 52], "white": [255, 252, 236], "spike": [246, 196, 72],
        "mouth": [120, 42, 52], "collar": [148, 48, 56], "bell": [255, 226, 130],
    },
}


def _dino_spec() -> dict:
    body = [
        _sph("base", "fur", 0.40, [0, 0.52, 0], segments=10, stacks=6, scale=[0.72, 0.78, 1.22]),
        _sph("add", "belly", 0.30, [0, 0.46, 0.20], segments=8, stacks=5, scale=[0.66, 0.74, 0.85]),
        _cyl("add", "spike", 0.11, 0.22, [0, 0.87, -0.05], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.10, 0.20, [0, 0.77, -0.26], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.09, 0.18, [0, 0.64, -0.44], segments=5, top_radius=0.012),
        _sph("add", "fur", 0.15, [0.24, 0.30, -0.06], segments=8, stacks=4, scale=[0.72, 1.05, 0.95]),
        _sph("add", "fur", 0.15, [-0.24, 0.30, -0.06], segments=8, stacks=4, scale=[0.72, 1.05, 0.95]),
        _sph("add", "fur", 0.11, [0.25, 0.14, 0.06], segments=8, stacks=4, scale=[0.68, 1.0, 0.75]),
        _sph("add", "fur", 0.11, [-0.25, 0.14, 0.06], segments=8, stacks=4, scale=[0.68, 1.0, 0.75]),
        _sph("add", "fur_light", 0.15, [0.25, 0.055, 0.16], segments=8, stacks=4, scale=[0.85, 0.50, 1.35]),
        _sph("add", "fur_light", 0.15, [-0.25, 0.055, 0.16], segments=8, stacks=4, scale=[0.85, 0.50, 1.35]),
        _sph("add", "white", 0.05, [0.25, 0.035, 0.35], segments=5, stacks=3, scale=[1.2, 0.6, 1.1]),
        _sph("add", "white", 0.05, [-0.25, 0.035, 0.35], segments=5, stacks=3, scale=[1.2, 0.6, 1.1]),
        _sph("add", "fur", 0.08, [0.35, 0.56, 0.22], segments=6, stacks=3, scale=[0.55, 0.55, 1.25]),
        _sph("add", "fur", 0.08, [-0.35, 0.56, 0.22], segments=6, stacks=3, scale=[0.55, 0.55, 1.25]),
        _sph("add", "white", 0.035, [0.35, 0.55, 0.33], segments=5, stacks=3, scale=[0.7, 0.7, 1.1]),
        _sph("add", "white", 0.035, [-0.35, 0.55, 0.33], segments=5, stacks=3, scale=[0.7, 0.7, 1.1]),
    ]
    head = [
        _sph("base", "fur", 0.30, [0, 0.10, 0], segments=10, stacks=5, scale=[0.95, 0.85, 1.05]),
        _sph("add", "fur", 0.24, [0, 0.06, 0.28], segments=8, stacks=4, scale=[0.82, 0.62, 1.15]),
        _sph("add", "fur_dark", 0.07, [0.16, 0.27, 0.14], segments=6, stacks=3, scale=[1.0, 0.50, 0.80]),
        _sph("add", "fur_dark", 0.07, [-0.16, 0.27, 0.14], segments=6, stacks=3, scale=[1.0, 0.50, 0.80]),
        _sph("add", "belly", 0.20, [0, -0.10, 0.24], segments=8, stacks=4, scale=[0.78, 0.42, 1.05]),
        _sph("add", "mouth", 0.14, [0, -0.05, 0.30], segments=6, stacks=3, scale=[0.75, 0.35, 1.0]),
        _sph("add", "nose", 0.028, [0.055, 0.12, 0.505], segments=5, stacks=3, scale=[1.0, 0.70, 0.60]),
        _sph("add", "nose", 0.028, [-0.055, 0.12, 0.505], segments=5, stacks=3, scale=[1.0, 0.70, 0.60]),
        _sph("add", "eye", 0.062, [0.165, 0.20, 0.205], segments=6, stacks=3, scale=[0.85, 1.0, 0.55]),
        _sph("add", "eye", 0.062, [-0.165, 0.20, 0.205], segments=6, stacks=3, scale=[0.85, 1.0, 0.55]),
        _sph("add", "white", 0.018, [0.145, 0.215, 0.238], segments=5, stacks=3),
        _sph("add", "white", 0.018, [-0.185, 0.215, 0.238], segments=5, stacks=3),
        _box("add", "white", [0.04, 0.075, 0.03], [0.06, -0.025, 0.40]),
        _box("add", "white", [0.04, 0.075, 0.03], [-0.06, -0.025, 0.40]),
        _box("add", "white", [0.04, 0.065, 0.03], [0.155, -0.015, 0.35]),
        _box("add", "white", [0.04, 0.065, 0.03], [-0.155, -0.015, 0.35]),
        _cyl("add", "spike", 0.075, 0.20, [0.16, 0.40, -0.02], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.075, 0.20, [-0.16, 0.40, -0.02], segments=5, top_radius=0.012),
    ]
    tail = [
        _sph("base", "fur", 0.20, [0, 0.05, 0], segments=8, stacks=4, scale=[0.85, 0.85, 1.10]),
        _sph("add", "fur", 0.18, [0, 0.16, -0.14], segments=8, stacks=4, scale=[0.85, 0.85, 1.15]),
        _sph("add", "fur", 0.15, [0, 0.25, -0.32], segments=8, stacks=4, scale=[0.85, 0.85, 1.15]),
        _sph("add", "fur", 0.12, [0, 0.31, -0.50], segments=8, stacks=4, scale=[0.85, 0.85, 1.15]),
        _sph("add", "fur", 0.09, [0, 0.34, -0.66], segments=6, stacks=3, scale=[0.85, 0.85, 1.15]),
        _sph("add", "fur", 0.065, [0, 0.35, -0.79], segments=6, stacks=3, scale=[0.85, 0.85, 1.20]),
        _cyl("add", "spike", 0.09, 0.16, [0, 0.42, -0.18], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.08, 0.14, [0, 0.47, -0.42], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.07, 0.12, [0, 0.48, -0.62], segments=5, top_radius=0.012),
    ]
    return psm.new_spec("dino", DINO_PALETTES["mythic"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- hamam böceği
ROACH_PALETTES = {
    "common": {
        "name": "Hamam Böceği", "fur": [116, 74, 42], "fur_light": [170, 118, 68],
        "fur_dark": [72, 44, 26], "belly": [192, 138, 82], "eye": [28, 22, 18],
        "nose": [54, 36, 26], "white": [255, 246, 224], "leg": [86, 54, 34],
    },
}


def _roach_spec() -> dict:
    body = [
        _sph("base", "fur", 0.30, [0, 0.28, 0], segments=10, stacks=5, scale=[0.95, 0.42, 1.30]),
        _sph("add", "fur_light", 0.28, [0, 0.33, -0.06], segments=10, stacks=4, scale=[0.88, 0.30, 1.12]),
        _sph("add", "fur_dark", 0.22, [0, 0.385, -0.08], segments=6, stacks=3, scale=[0.14, 0.18, 1.05]),
        _box("add", "leg", [0.42, 0.055, 0.07], [0.42, 0.11, 0.24], rot=[0, 18, 0]),
        _box("add", "leg", [0.42, 0.055, 0.07], [-0.42, 0.11, 0.24], rot=[0, -18, 0]),
        _box("add", "leg", [0.44, 0.055, 0.07], [0.44, 0.10, 0.0], rot=[0, 0, 0]),
        _box("add", "leg", [0.44, 0.055, 0.07], [-0.44, 0.10, 0.0], rot=[0, 0, 0]),
        _box("add", "leg", [0.42, 0.055, 0.07], [0.42, 0.11, -0.24], rot=[0, -18, 0]),
        _box("add", "leg", [0.42, 0.055, 0.07], [-0.42, 0.11, -0.24], rot=[0, 18, 0]),
    ]
    head = [
        _sph("base", "fur", 0.15, [0, 0.0, 0.0], segments=8, stacks=4, scale=[0.98, 0.82, 0.92]),
        _sph("add", "eye", 0.055, [0.10, 0.06, 0.10], segments=6, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "eye", 0.055, [-0.10, 0.06, 0.10], segments=6, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "white", 0.016, [0.088, 0.075, 0.135], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.112, 0.075, 0.135], segments=5, stacks=3),
        _box("add", "fur_dark", [0.035, 0.38, 0.035], [0.14, 0.22, 0.18], rot=[-35, 0, -22]),
        _box("add", "fur_dark", [0.035, 0.38, 0.035], [-0.14, 0.22, 0.18], rot=[-35, 0, 22]),
        _box("add", "nose", [0.07, 0.04, 0.06], [0, -0.06, 0.13]),
    ]
    return psm.new_spec("roach", ROACH_PALETTES["common"], {"body": body, "head": head, "tail": []})


# --------------------------------------------------------------------------- kırkayak
CENTIPEDE_PALETTES = {
    "rare": {
        "name": "Kırkayak", "fur": [196, 92, 52], "fur_light": [248, 170, 88],
        "fur_dark": [122, 48, 36], "belly": [255, 214, 150], "eye": [34, 24, 20],
        "nose": [70, 36, 28], "white": [255, 246, 224], "leg": [238, 192, 98],
    },
}


def _centipede_spec() -> dict:
    body = [
        _sph("base", "fur", 0.17, [0, 0.23, 0.52], segments=8, stacks=4, scale=[1.0, 0.72, 0.95]),
        _sph("add", "fur_light", 0.165, [0, 0.23, 0.33], segments=8, stacks=4, scale=[1.02, 0.72, 0.95]),
        _sph("add", "fur", 0.16, [0, 0.23, 0.14], segments=8, stacks=4, scale=[1.02, 0.72, 0.95]),
        _sph("add", "fur_light", 0.155, [0, 0.22, -0.05], segments=8, stacks=4, scale=[1.0, 0.70, 0.95]),
        _sph("add", "fur", 0.15, [0, 0.22, -0.24], segments=8, stacks=4, scale=[0.98, 0.70, 0.95]),
        _sph("add", "fur_light", 0.14, [0, 0.21, -0.43], segments=8, stacks=4, scale=[0.94, 0.68, 0.95]),
        _sph("add", "fur", 0.12, [0, 0.20, -0.60], segments=6, stacks=3, scale=[0.9, 0.65, 0.95]),
        _sph("add", "fur_dark", 0.095, [0, 0.19, -0.74], segments=6, stacks=3, scale=[0.85, 0.62, 0.95]),
    ]
    for i in range(5):
        z = 0.42 - i * 0.24
        body.append(_box("add", "leg", [0.34, 0.05, 0.06], [0.27, 0.09, z], rot=[0, 14, 0]))
        body.append(_box("add", "leg", [0.34, 0.05, 0.06], [-0.27, 0.09, z], rot=[0, -14, 0]))
    body.append(_box("add", "leg", [0.32, 0.05, 0.06], [0.24, 0.09, -0.64], rot=[0, -16, 0]))
    body.append(_box("add", "leg", [0.32, 0.05, 0.06], [-0.24, 0.09, -0.64], rot=[0, 16, 0]))
    head = [
        _sph("base", "fur", 0.18, [0, 0.0, 0.0], segments=8, stacks=4, scale=[1.05, 0.84, 0.95]),
        _sph("add", "eye", 0.05, [0.10, 0.06, 0.12], segments=6, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "eye", 0.05, [-0.10, 0.06, 0.12], segments=6, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "white", 0.016, [0.087, 0.076, 0.152], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.113, 0.076, 0.152], segments=5, stacks=3),
        _box("add", "fur_dark", [0.04, 0.44, 0.04], [0.14, 0.24, 0.18], rot=[-30, 0, -24]),
        _box("add", "fur_dark", [0.04, 0.44, 0.04], [-0.14, 0.24, 0.18], rot=[-30, 0, 24]),
        _box("add", "white", [0.055, 0.11, 0.055], [0.075, -0.12, 0.12], rot=[-18, 0, -12]),
        _box("add", "white", [0.055, 0.11, 0.055], [-0.075, -0.12, 0.12], rot=[-18, 0, 12]),
    ]
    return psm.new_spec("centipede", CENTIPEDE_PALETTES["rare"], {"body": body, "head": head, "tail": []})


# --------------------------------------------------------------------------- akrep
SCORPION_PALETTES = {
    "legendary": {
        "name": "Akrep", "fur": [62, 48, 62], "fur_light": [114, 88, 114],
        "fur_dark": [34, 26, 38], "belly": [126, 98, 106], "eye": [255, 210, 80],
        "nose": [36, 26, 34], "white": [255, 246, 224], "glow": [255, 144, 68],
    },
}


def _scorpion_spec() -> dict:
    body = [
        _sph("base", "fur", 0.28, [0, 0.30, -0.02], segments=10, stacks=5, scale=[0.85, 0.55, 1.15]),
        _sph("add", "fur_light", 0.22, [0, 0.34, -0.18], segments=8, stacks=4, scale=[0.80, 0.46, 0.95]),
        _sph("add", "fur", 0.20, [0, 0.33, -0.34], segments=8, stacks=4, scale=[0.72, 0.44, 0.86]),
        _sph("add", "fur_light", 0.16, [0, 0.31, -0.48], segments=8, stacks=4, scale=[0.62, 0.40, 0.74]),
        _sph("add", "fur", 0.13, [0.30, 0.28, 0.30], segments=6, stacks=3, scale=[0.72, 0.72, 1.20]),
        _sph("add", "fur", 0.13, [-0.30, 0.28, 0.30], segments=6, stacks=3, scale=[0.72, 0.72, 1.20]),
        _sph("add", "fur_light", 0.17, [0.27, 0.28, 0.50], segments=7, stacks=4, scale=[0.95, 0.62, 0.95]),
        _sph("add", "fur_light", 0.17, [-0.27, 0.28, 0.50], segments=7, stacks=4, scale=[0.95, 0.62, 0.95]),
        _sph("add", "glow", 0.075, [0.19, 0.27, 0.64], segments=6, stacks=3, scale=[1.0, 0.6, 1.1]),
        _sph("add", "glow", 0.075, [-0.19, 0.27, 0.64], segments=6, stacks=3, scale=[1.0, 0.6, 1.1]),
    ]
    for i in range(3):
        z = 0.16 - i * 0.16
        body.append(_box("add", "fur_dark", [0.36, 0.05, 0.06], [0.34, 0.11, z], rot=[0, 12, 0]))
        body.append(_box("add", "fur_dark", [0.36, 0.05, 0.06], [-0.34, 0.11, z], rot=[0, -12, 0]))
    head = [
        _sph("base", "fur", 0.14, [0, 0.0, -0.04], segments=7, stacks=4, scale=[1.05, 0.70, 0.85]),
        _sph("add", "eye", 0.045, [0.085, 0.055, 0.04], segments=5, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "eye", 0.045, [-0.085, 0.055, 0.04], segments=5, stacks=3, scale=[0.85, 1.0, 0.6]),
        _sph("add", "white", 0.015, [0.073, 0.07, 0.068], segments=4, stacks=3),
        _sph("add", "white", 0.015, [-0.097, 0.07, 0.068], segments=4, stacks=3),
    ]
    tail = [
        _sph("base", "fur", 0.11, [0, 0.02, -0.05], segments=6, stacks=3),
        _sph("add", "fur", 0.12, [0, 0.20, -0.18], segments=6, stacks=3),
        _sph("add", "fur_light", 0.12, [0, 0.38, -0.20], segments=6, stacks=3),
        _sph("add", "fur", 0.11, [0, 0.54, -0.12], segments=6, stacks=3),
        _sph("add", "fur_light", 0.10, [0, 0.62, 0.02], segments=6, stacks=3),
        _sph("add", "fur", 0.09, [0, 0.60, 0.14], segments=6, stacks=3),
        _cyl("add", "glow", 0.075, 0.26, [0, 0.56, 0.30], segments=5, top_radius=0.01, rot=[-40, 0, 0]),
    ]
    return psm.new_spec("scorpion", SCORPION_PALETTES["legendary"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- kum solucanı (mythic)
SANDWORM_PALETTES = {
    "mythic": {
        "name": "Kum Solucanı", "fur": [214, 178, 118], "fur_light": [246, 222, 168],
        "fur_dark": [166, 126, 80], "belly": [236, 206, 152], "mouth": [142, 62, 62],
        "eye": [120, 232, 224], "nose": [84, 58, 44], "white": [255, 250, 236], "glow": [255, 214, 130],
    },
}


def _sandworm_spec() -> dict:
    body = [
        _sph("base", "fur", 0.28, [0, 0.14, 0], segments=10, stacks=5, scale=[1.0, 0.72, 1.05]),
        _sph("add", "fur_light", 0.27, [0, 0.36, 0.03], segments=10, stacks=5, scale=[0.95, 0.74, 0.95]),
        _sph("add", "fur", 0.26, [0, 0.58, -0.02], segments=10, stacks=5, scale=[0.92, 0.74, 0.92]),
        _sph("add", "fur_light", 0.24, [0, 0.78, 0.03], segments=10, stacks=5, scale=[0.90, 0.72, 0.90]),
        _sph("add", "fur", 0.22, [0, 0.96, 0.02], segments=10, stacks=5, scale=[0.88, 0.70, 0.88]),
        _sph("add", "belly", 0.16, [0, 0.40, -0.22], segments=8, stacks=4, scale=[0.85, 0.9, 0.55]),
        _sph("add", "belly", 0.15, [0, 0.70, -0.22], segments=8, stacks=4, scale=[0.8, 0.9, 0.55]),
        _sph("add", "fur_dark", 0.12, [0, 0.50, 0.24], segments=6, stacks=3, scale=[1.10, 0.42, 0.36]),
        _sph("add", "fur_dark", 0.11, [0, 0.80, 0.22], segments=6, stacks=3, scale=[1.05, 0.40, 0.34]),
    ]
    head = [
        _sph("base", "fur_light", 0.34, [0, 0, 0], segments=10, stacks=5, scale=[1.0, 1.0, 0.92]),
        _sph("add", "mouth", 0.25, [0, -0.02, 0.14], segments=10, stacks=4, scale=[0.95, 0.95, 0.55]),
        _sph("add", "fur_dark", 0.16, [0, -0.03, 0.25], segments=8, stacks=4, scale=[0.92, 0.92, 0.5]),
        _sph("add", "mouth", 0.10, [0, -0.03, 0.31], segments=6, stacks=3),
        _sph("add", "eye", 0.055, [0.24, 0.20, 0.10], segments=6, stacks=3, scale=[0.9, 1.0, 0.6]),
        _sph("add", "eye", 0.055, [-0.24, 0.20, 0.10], segments=6, stacks=3, scale=[0.9, 1.0, 0.6]),
        _sph("add", "glow", 0.026, [0.24, 0.20, 0.145], segments=4, stacks=3),
        _sph("add", "glow", 0.026, [-0.24, 0.20, 0.145], segments=4, stacks=3),
    ]
    import math as _m
    for k in range(6):
        a = k * _m.pi / 3.0 + 0.26
        cx_, cy_ = _m.cos(a) * 0.18, _m.sin(a) * 0.18
        head.append(_sph("add", "white", 0.055, [cx_, cy_ - 0.02, 0.245], segments=5, stacks=3,
                         scale=[0.7, 0.7, 1.25]))
    return psm.new_spec("sandworm", SANDWORM_PALETTES["mythic"], {"body": body, "head": head, "tail": []})


# --------------------------------------------------------------------------- papağan
PARROT_PALETTES = {
    "common": {
        "name": "Papağan", "fur": [62, 168, 92], "fur_light": [132, 222, 136],
        "fur_dark": [34, 110, 74], "belly": [255, 206, 78], "eye": [30, 24, 22],
        "nose": [248, 190, 80], "white": [255, 250, 236], "red": [228, 74, 62],
        "blue": [72, 150, 220], "wing": [58, 132, 202], "leg": [162, 134, 98],
    },
}


def _parrot_spec() -> dict:
    body = [
        _sph("base", "fur", 0.32, [0, 0.44, 0], segments=10, stacks=5, scale=[0.72, 0.98, 1.0]),
        _sph("add", "belly", 0.22, [0, 0.40, 0.18], segments=8, stacks=4, scale=[0.70, 0.86, 0.62]),
        _sph("add", "red", 0.14, [0, 0.62, 0.20], segments=7, stacks=4, scale=[0.75, 0.65, 0.55]),
        _sph("add", "wing", 0.25, [0.31, 0.48, -0.04], segments=8, stacks=4, scale=[0.32, 0.88, 0.95], rot=[0, 0, -10]),
        _sph("add", "wing", 0.25, [-0.31, 0.48, -0.04], segments=8, stacks=4, scale=[0.32, 0.88, 0.95], rot=[0, 0, 10]),
        _sph("add", "fur_light", 0.16, [0.33, 0.40, -0.16], segments=6, stacks=3, scale=[0.30, 0.7, 0.9]),
        _sph("add", "fur_light", 0.16, [-0.33, 0.40, -0.16], segments=6, stacks=3, scale=[0.30, 0.7, 0.9]),
        _cyl("add", "leg", 0.045, 0.16, [0.12, 0.09, 0.06], segments=6),
        _cyl("add", "leg", 0.045, 0.16, [-0.12, 0.09, 0.06], segments=6),
        _box("add", "leg", [0.14, 0.04, 0.18], [0.12, 0.02, 0.13]),
        _box("add", "leg", [0.14, 0.04, 0.18], [-0.12, 0.02, 0.13]),
    ]
    head = [
        _sph("base", "fur", 0.23, [0, 0, 0], segments=10, stacks=5, scale=[1.0, 0.95, 1.0]),
        _sph("add", "belly", 0.17, [0, -0.02, 0.13], segments=8, stacks=4, scale=[0.86, 0.82, 0.55]),
        _sph("add", "red", 0.10, [0, 0.24, -0.04], segments=6, stacks=3, scale=[0.8, 0.9, 0.8]),
        _sph("add", "blue", 0.08, [0, 0.24, -0.18], segments=6, stacks=3, scale=[0.7, 0.9, 0.8]),
        _sph("add", "red", 0.075, [0.16, 0.12, -0.06], segments=6, stacks=3),
        _sph("add", "red", 0.075, [-0.16, 0.12, -0.06], segments=6, stacks=3),
        _sph("add", "nose", 0.11, [0, 0.02, 0.23], segments=8, stacks=4, scale=[0.86, 0.9, 1.10]),
        _sph("add", "nose", 0.075, [0, -0.09, 0.20], segments=6, stacks=3, scale=[0.7, 0.5, 0.9]),
        _sph("add", "eye", 0.05, [0.135, 0.07, 0.135], segments=6, stacks=3, scale=[0.85, 1.0, 0.55]),
        _sph("add", "eye", 0.05, [-0.135, 0.07, 0.135], segments=6, stacks=3, scale=[0.85, 1.0, 0.55]),
        _sph("add", "white", 0.017, [0.12, 0.085, 0.162], segments=5, stacks=3),
        _sph("add", "white", 0.017, [-0.15, 0.085, 0.162], segments=5, stacks=3),
    ]
    tail = [
        _sph("base", "red", 0.11, [0, 0.02, -0.10], segments=6, stacks=3, scale=[0.48, 1.25, 0.90]),
        _sph("add", "belly", 0.10, [0, -0.12, -0.18], segments=6, stacks=3, scale=[0.45, 1.20, 0.85]),
        _sph("add", "blue", 0.09, [0, -0.25, -0.24], segments=6, stacks=3, scale=[0.42, 1.15, 0.85]),
    ]
    return psm.new_spec("parrot", PARROT_PALETTES["common"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- gekko
GECKO_PALETTES = {
    "rare": {
        "name": "Gekko", "fur": [88, 190, 130], "fur_light": [164, 234, 178],
        "fur_dark": [46, 124, 96], "belly": [244, 240, 170], "eye": [250, 200, 70],
        "nose": [40, 70, 56], "white": [255, 250, 236], "spot": [246, 150, 80],
    },
}


def _gecko_spec() -> dict:
    body = [
        _sph("base", "fur", 0.30, [0, 0.28, 0], segments=10, stacks=5, scale=[0.85, 0.55, 1.25]),
        _sph("add", "belly", 0.22, [0, 0.24, 0.16], segments=8, stacks=4, scale=[0.80, 0.42, 0.95]),
        _sph("add", "spot", 0.095, [0.16, 0.43, 0.14], segments=6, stacks=3, scale=[0.95, 0.28, 0.85]),
        _sph("add", "spot", 0.09, [-0.14, 0.43, -0.08], segments=6, stacks=3, scale=[0.95, 0.28, 0.85]),
        _sph("add", "spot", 0.085, [0.10, 0.43, -0.28], segments=6, stacks=3, scale=[0.95, 0.28, 0.85]),
        _sph("add", "fur_light", 0.13, [0.34, 0.15, 0.22], segments=7, stacks=4, scale=[1.15, 0.55, 0.78]),
        _sph("add", "fur_light", 0.13, [-0.34, 0.15, 0.22], segments=7, stacks=4, scale=[1.15, 0.55, 0.78]),
        _sph("add", "fur_light", 0.13, [0.34, 0.15, -0.18], segments=7, stacks=4, scale=[1.15, 0.55, 0.78]),
        _sph("add", "fur_light", 0.13, [-0.34, 0.15, -0.18], segments=7, stacks=4, scale=[1.15, 0.55, 0.78]),
        _sph("add", "fur", 0.075, [0.42, 0.11, 0.30], segments=6, stacks=3, scale=[1.0, 0.7, 1.2]),
        _sph("add", "fur", 0.075, [-0.42, 0.11, 0.30], segments=6, stacks=3, scale=[1.0, 0.7, 1.2]),
        _sph("add", "fur", 0.075, [0.42, 0.11, -0.26], segments=6, stacks=3, scale=[1.0, 0.7, 1.2]),
        _sph("add", "fur", 0.075, [-0.42, 0.11, -0.26], segments=6, stacks=3, scale=[1.0, 0.7, 1.2]),
    ]
    head = [
        _sph("base", "fur", 0.24, [0, 0, 0], segments=10, stacks=5, scale=[1.12, 0.85, 1.0]),
        _sph("add", "belly", 0.15, [0, -0.045, 0.15], segments=8, stacks=4, scale=[1.0, 0.62, 0.75]),
        _sph("add", "eye", 0.085, [0.165, 0.075, 0.105], segments=7, stacks=4, scale=[0.86, 1.0, 0.60]),
        _sph("add", "eye", 0.085, [-0.165, 0.075, 0.105], segments=7, stacks=4, scale=[0.86, 1.0, 0.60]),
        _sph("add", "nose", 0.035, [0.168, 0.075, 0.165], segments=5, stacks=3),
        _sph("add", "nose", 0.035, [-0.168, 0.075, 0.165], segments=5, stacks=3),
        _sph("add", "white", 0.020, [0.145, 0.095, 0.185], segments=4, stacks=3),
        _sph("add", "white", 0.020, [-0.190, 0.095, 0.185], segments=4, stacks=3),
        _sph("add", "nose", 0.022, [0.045, 0.015, 0.29], segments=4, stacks=3),
        _sph("add", "nose", 0.022, [-0.045, 0.015, 0.29], segments=4, stacks=3),
        _box("add", "fur_dark", [0.16, 0.018, 0.025], [0, -0.07, 0.25]),
    ]
    tail = [
        _sph("base", "fur", 0.13, [0, 0.0, -0.06], segments=6, stacks=3),
        _sph("add", "fur", 0.105, [0.02, -0.02, -0.20], segments=6, stacks=3),
        _sph("add", "fur_light", 0.08, [0.06, -0.04, -0.33], segments=6, stacks=3),
        _sph("add", "fur_light", 0.055, [0.10, -0.05, -0.44], segments=5, stacks=3),
    ]
    return psm.new_spec("gecko", GECKO_PALETTES["rare"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- anakonda
ANACONDA_PALETTES = {
    "legendary": {
        "name": "Anakonda", "fur": [78, 140, 82], "fur_light": [134, 186, 104],
        "fur_dark": [42, 86, 62], "belly": [228, 216, 150], "spot": [30, 42, 34],
        "eye": [250, 204, 72], "nose": [48, 40, 36], "white": [255, 250, 236],
        "mouth": [140, 50, 56],
    },
}


def _anaconda_spec() -> dict:
    import math as _m
    body = [
        _sph("base", "belly", 0.36, [0, 0.16, 0], segments=12, stacks=5, scale=[1.0, 0.42, 1.0]),
    ]
    for k in range(6):
        a = k * _m.pi / 3.0
        cx_, cz_ = _m.cos(a) * 0.32, _m.sin(a) * 0.32
        body.append(_sph("add", "fur" if k % 2 == 0 else "fur_light", 0.17, [cx_, 0.20, cz_],
                         segments=8, stacks=4, scale=[1.0, 0.85, 1.0]))
        if k % 2 == 0:
            body.append(_sph("add", "spot", 0.075, [cx_ * 0.95, 0.34, cz_ * 0.95],
                             segments=5, stacks=3, scale=[1.0, 0.4, 0.9]))
    for k in range(4):
        a = k * _m.pi / 2.0 + 0.6
        cx_, cz_ = _m.cos(a) * 0.21, _m.sin(a) * 0.21
        body.append(_sph("add", "fur_light" if k % 2 else "fur", 0.155, [cx_, 0.42, cz_],
                         segments=8, stacks=4, scale=[1.0, 0.9, 1.0]))
    body.append(_sph("add", "fur", 0.17, [0, 0.60, 0.02], segments=8, stacks=4, scale=[0.86, 1.08, 0.9]))
    head = [
        _sph("base", "fur", 0.23, [0, 0, 0], segments=10, stacks=5, scale=[1.08, 0.72, 1.15]),
        _sph("add", "fur_light", 0.17, [0, -0.01, 0.18], segments=8, stacks=4, scale=[0.86, 0.62, 0.95]),
        _sph("add", "eye", 0.062, [0.135, 0.075, 0.10], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _sph("add", "eye", 0.062, [-0.135, 0.075, 0.10], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _sph("add", "spot", 0.026, [0.135, 0.075, 0.145], segments=4, stacks=3, scale=[0.55, 1.35, 0.6]),
        _sph("add", "spot", 0.026, [-0.135, 0.075, 0.145], segments=4, stacks=3, scale=[0.55, 1.35, 0.6]),
        _sph("add", "white", 0.014, [0.115, 0.09, 0.158], segments=4, stacks=3),
        _sph("add", "white", 0.014, [-0.155, 0.09, 0.158], segments=4, stacks=3),
        _box("add", "mouth", [0.20, 0.018, 0.025], [0, -0.06, 0.24]),
        _box("add", "mouth", [0.03, 0.022, 0.18], [0.028, -0.075, 0.34]),
        _box("add", "mouth", [0.03, 0.022, 0.18], [-0.028, -0.075, 0.34]),
    ]
    tail = [
        _sph("base", "fur", 0.13, [0, 0.0, -0.04], segments=6, stacks=3),
        _sph("add", "fur_light", 0.11, [0.02, -0.02, -0.18], segments=6, stacks=3),
        _sph("add", "fur", 0.09, [0.05, -0.04, -0.31], segments=6, stacks=3),
        _sph("add", "spot", 0.04, [0.02, 0.06, -0.18], segments=4, stacks=3, scale=[1.0, 0.4, 0.9]),
        _sph("add", "fur", 0.065, [0.09, -0.055, -0.43], segments=5, stacks=3),
        _sph("add", "fur_light", 0.042, [0.13, -0.065, -0.53], segments=5, stacks=3),
    ]
    return psm.new_spec("anaconda", ANACONDA_PALETTES["legendary"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- ejderha (mythic)
DRAGON_PALETTES = {
    "mythic": {
        "name": "Ejderha", "fur": [168, 46, 58], "fur_light": [222, 86, 86],
        "fur_dark": [98, 26, 36], "belly": [255, 206, 120], "eye": [255, 232, 90],
        "nose": [70, 24, 30], "white": [255, 250, 236], "spike": [255, 196, 72],
        "horn": [255, 238, 196], "wing": [124, 30, 44], "mouth": [255, 140, 50],
        "collar": [60, 20, 60], "bell": [255, 214, 96],
    },
}


def _dragon_spec() -> dict:
    body = [
        _sph("base", "fur", 0.38, [0, 0.50, 0], segments=10, stacks=5, scale=[0.76, 0.82, 1.15]),
        _sph("add", "belly", 0.28, [0, 0.44, 0.20], segments=8, stacks=4, scale=[0.68, 0.78, 0.82]),
        _sph("add", "belly", 0.18, [0, 0.62, 0.25], segments=8, stacks=4, scale=[0.80, 0.70, 0.55]),
        _sph("add", "fur", 0.14, [0.22, 0.20, 0.24], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [-0.22, 0.20, 0.24], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [0.22, 0.20, -0.22], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [-0.22, 0.20, -0.22], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "spike", 0.06, [0.22, 0.045, 0.35], segments=5, stacks=3, scale=[1.1, 0.7, 1.1]),
        _sph("add", "spike", 0.06, [-0.22, 0.045, 0.35], segments=5, stacks=3, scale=[1.1, 0.7, 1.1]),
        _sph("add", "wing", 0.30, [0.50, 0.72, -0.06], segments=8, stacks=4, scale=[0.20, 1.15, 0.85], rot=[0, 0, -26]),
        _sph("add", "wing", 0.30, [-0.50, 0.72, -0.06], segments=8, stacks=4, scale=[0.20, 1.15, 0.85], rot=[0, 0, 26]),
        _sph("add", "fur_dark", 0.20, [0.62, 0.92, -0.12], segments=6, stacks=3, scale=[0.16, 0.85, 0.62], rot=[0, 0, -26]),
        _sph("add", "fur_dark", 0.20, [-0.62, 0.92, -0.12], segments=6, stacks=3, scale=[0.16, 0.85, 0.62], rot=[0, 0, 26]),
        _cyl("add", "spike", 0.105, 0.24, [0, 0.93, -0.08], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.095, 0.22, [0, 0.84, -0.30], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.085, 0.20, [0, 0.72, -0.46], segments=5, top_radius=0.012),
    ]
    head = [
        _sph("base", "fur", 0.28, [0, 0, 0], segments=10, stacks=5, scale=[1.0, 0.9, 1.0]),
        _sph("add", "fur_light", 0.22, [0, -0.02, 0.24], segments=8, stacks=4, scale=[0.80, 0.62, 1.05]),
        _sph("add", "belly", 0.16, [0, -0.12, 0.22], segments=7, stacks=4, scale=[0.74, 0.40, 0.95]),
        _sph("add", "mouth", 0.10, [0, -0.06, 0.30], segments=6, stacks=3, scale=[0.7, 0.38, 0.9]),
        _sph("add", "nose", 0.03, [0.05, 0.04, 0.37], segments=5, stacks=3),
        _sph("add", "nose", 0.03, [-0.05, 0.04, 0.37], segments=5, stacks=3),
        _cyl("add", "horn", 0.085, 0.34, [0.16, 0.27, -0.02], segments=6, top_radius=0.015, rot=[-28, 0, 16]),
        _cyl("add", "horn", 0.085, 0.34, [-0.16, 0.27, -0.02], segments=6, top_radius=0.015, rot=[-28, 0, -16]),
        _cyl("add", "spike", 0.065, 0.18, [0.23, 0.15, -0.04], segments=5, top_radius=0.01, rot=[0, 0, 55]),
        _cyl("add", "spike", 0.065, 0.18, [-0.23, 0.15, -0.04], segments=5, top_radius=0.01, rot=[0, 0, -55]),
        _cyl("add", "spike", 0.06, 0.16, [0, 0.26, 0.02], segments=5, top_radius=0.01),
        _sph("add", "eye", 0.062, [0.15, 0.10, 0.17], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _sph("add", "eye", 0.062, [-0.15, 0.10, 0.17], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _sph("add", "nose", 0.026, [0.15, 0.10, 0.215], segments=4, stacks=3, scale=[0.55, 1.3, 0.6]),
        _sph("add", "nose", 0.026, [-0.15, 0.10, 0.215], segments=4, stacks=3, scale=[0.55, 1.3, 0.6]),
        _box("add", "fur_dark", [0.15, 0.045, 0.06], [0.15, 0.165, 0.16], rot=[0, 0, -18]),
        _box("add", "fur_dark", [0.15, 0.045, 0.06], [-0.15, 0.165, 0.16], rot=[0, 0, 18]),
        _box("add", "white", [0.035, 0.085, 0.03], [0.10, -0.075, 0.34]),
        _box("add", "white", [0.035, 0.085, 0.03], [-0.10, -0.075, 0.34]),
        _box("add", "white", [0.032, 0.07, 0.03], [0.17, -0.055, 0.29]),
        _box("add", "white", [0.032, 0.07, 0.03], [-0.17, -0.055, 0.29]),
    ]
    tail = [
        _sph("base", "fur", 0.17, [0, 0.02, 0], segments=8, stacks=4),
        _sph("add", "fur", 0.15, [0, 0.10, -0.16], segments=8, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "fur", 0.13, [0, 0.16, -0.34], segments=8, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "fur_light", 0.11, [0, 0.20, -0.52], segments=7, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "fur", 0.09, [0, 0.22, -0.68], segments=6, stacks=3, scale=[0.9, 0.9, 1.1]),
        _sph("add", "spike", 0.10, [0, 0.23, -0.84], segments=6, stacks=3, scale=[0.6, 0.9, 1.35]),
        _cyl("add", "spike", 0.095, 0.18, [0, 0.32, -0.16], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.085, 0.16, [0, 0.38, -0.42], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.07, 0.14, [0, 0.40, -0.64], segments=5, top_radius=0.012),
    ]
    return psm.new_spec("dragon", DRAGON_PALETTES["mythic"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- buz dünyası petleri
PENGUIN_PALETTES = {
    "common": {
        "name": "Penguen", "fur": [44, 62, 92], "fur_light": [214, 238, 250],
        "fur_dark": [30, 44, 68], "belly": [248, 252, 255], "eye": [24, 22, 26],
        "nose": [248, 158, 44], "white": [255, 255, 255], "wing": [36, 52, 80],
    },
    "mythic": {
        "name": "Ayaz Pengueni", "fur": [96, 176, 240], "fur_light": [196, 240, 255],
        "fur_dark": [60, 120, 200], "belly": [250, 254, 255], "eye": [20, 40, 70],
        "nose": [255, 180, 60], "white": [255, 255, 255], "wing": [80, 150, 225],
    },
}


def _penguin_spec() -> dict:
    body = [
        _sph("base", "fur", 0.34, [0, 0.46, 0], segments=12, stacks=6, scale=[0.78, 1.08, 0.88]),
        _sph("add", "belly", 0.25, [0, 0.42, 0.17], segments=10, stacks=5, scale=[0.72, 0.98, 0.62]),
        _sph("add", "wing", 0.20, [0.28, 0.52, -0.02], segments=8, stacks=4, scale=[0.28, 0.95, 0.72], rot=[0, 0, -14]),
        _sph("add", "wing", 0.20, [-0.28, 0.52, -0.02], segments=8, stacks=4, scale=[0.28, 0.95, 0.72], rot=[0, 0, 14]),
        _box("add", "nose", [0.16, 0.045, 0.24], [0.13, 0.03, 0.12]),
        _box("add", "nose", [0.16, 0.045, 0.24], [-0.13, 0.03, 0.12]),
        _sph("add", "fur_light", 0.09, [0, 0.80, 0.05], segments=7, stacks=3, scale=[1.2, 0.5, 0.8]),
    ]
    head = [
        _sph("base", "fur", 0.26, [0, 0, 0], segments=12, stacks=6),
        _sph("add", "belly", 0.18, [0, -0.03, 0.13], segments=10, stacks=5, scale=[0.85, 0.78, 0.55]),
        _cyl("add", "nose", 0.075, 0.20, [0, -0.01, 0.28], segments=8, top_radius=0.012, rot=[90, 0, 0]),
        _sph("add", "eye", 0.052, [0.11, 0.05, 0.21], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "eye", 0.052, [-0.11, 0.05, 0.21], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "white", 0.016, [0.095, 0.025, 0.245], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.125, 0.025, 0.245], segments=5, stacks=3),
        _sph("add", "fur_light", 0.07, [0.15, 0.20, 0.02], segments=6, stacks=3, scale=[0.5, 1.1, 0.5], rot=[0, 0, -24]),
        _sph("add", "fur_light", 0.07, [-0.15, 0.20, 0.02], segments=6, stacks=3, scale=[0.5, 1.1, 0.5], rot=[0, 0, 24]),
    ]
    tail = [
        _sph("base", "fur_dark", 0.13, [0, 0.10, -0.08], segments=8, stacks=4, scale=[1.15, 0.45, 0.8]),
    ]
    return psm.new_spec("penguin", PENGUIN_PALETTES["common"], {"body": body, "head": head, "tail": tail})


SEAL_PALETTES = {
    "rare": {
        "name": "Fok", "fur": [150, 164, 178], "fur_light": [196, 208, 220],
        "fur_dark": [104, 120, 140], "belly": [236, 242, 248], "eye": [28, 32, 40],
        "nose": [36, 38, 48], "white": [255, 252, 246],
    },
    "mythic": {
        "name": "Buzul Foku", "fur": [168, 220, 250], "fur_light": [220, 246, 255],
        "fur_dark": [110, 180, 225], "belly": [250, 254, 255], "eye": [24, 48, 80],
        "nose": [48, 70, 110], "white": [255, 255, 255],
    },
}


def _seal_spec() -> dict:
    body = [
        _sph("base", "fur", 0.34, [0, 0.32, 0], segments=12, stacks=6, scale=[0.88, 0.62, 1.32]),
        _sph("add", "belly", 0.26, [0, 0.22, 0.12], segments=10, stacks=5, scale=[0.80, 0.55, 1.15]),
        _sph("add", "fur_dark", 0.08, [0.14, 0.50, 0.10], segments=6, stacks=3, scale=[1.0, 0.35, 1.0]),
        _sph("add", "fur_dark", 0.08, [-0.10, 0.52, -0.14], segments=6, stacks=3, scale=[1.0, 0.35, 1.0]),
        _sph("add", "fur_light", 0.14, [0.30, 0.18, 0.28], segments=8, stacks=4, scale=[0.45, 0.5, 1.05], rot=[0, 28, 0]),
        _sph("add", "fur_light", 0.14, [-0.30, 0.18, 0.28], segments=8, stacks=4, scale=[0.45, 0.5, 1.05], rot=[0, -28, 0]),
    ]
    head = [
        _sph("base", "fur", 0.25, [0, 0, 0], segments=12, stacks=6, scale=[1.0, 0.9, 0.95]),
        _sph("add", "belly", 0.15, [0, -0.06, 0.14], segments=10, stacks=5, scale=[0.95, 0.65, 0.6]),
        _sph("add", "nose", 0.045, [0, 0.02, 0.27], segments=7, stacks=3, scale=[1.25, 0.75, 0.7]),
        _sph("add", "eye", 0.055, [0.12, 0.06, 0.18], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "eye", 0.055, [-0.12, 0.06, 0.18], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "white", 0.016, [0.105, 0.035, 0.21], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.135, 0.035, 0.21], segments=5, stacks=3),
        _box("add", "white", [0.20, 0.014, 0.014], [0.20, -0.03, 0.22], rot=[0, 0, 6]),
        _box("add", "white", [0.20, 0.014, 0.014], [-0.20, -0.03, 0.22], rot=[0, 0, -6]),
        _box("add", "white", [0.16, 0.012, 0.012], [0.18, -0.07, 0.21], rot=[0, 0, -6]),
        _box("add", "white", [0.16, 0.012, 0.012], [-0.18, -0.07, 0.21], rot=[0, 0, 6]),
    ]
    tail = [
        _sph("base", "fur_light", 0.13, [0.11, 0.02, -0.10], segments=8, stacks=4, scale=[0.7, 0.35, 1.0], rot=[0, -32, 0]),
        _sph("add", "fur_light", 0.13, [-0.11, 0.02, -0.10], segments=8, stacks=4, scale=[0.7, 0.35, 1.0], rot=[0, 32, 0]),
    ]
    return psm.new_spec("seal", SEAL_PALETTES["rare"], {"body": body, "head": head, "tail": tail})


WALRUS_PALETTES = {
    "legendary": {
        "name": "Mors", "fur": [150, 104, 78], "fur_light": [196, 146, 110],
        "fur_dark": [104, 68, 50], "belly": [226, 182, 140], "eye": [30, 22, 20],
        "nose": [58, 38, 34], "white": [255, 250, 235], "tusk": [252, 246, 226],
    },
}


def _walrus_spec() -> dict:
    body = [
        _sph("base", "fur", 0.38, [0, 0.42, 0], segments=12, stacks=6, scale=[1.02, 0.82, 1.18]),
        _sph("add", "belly", 0.27, [0, 0.34, 0.18], segments=10, stacks=5, scale=[0.85, 0.7, 0.8]),
        _sph("add", "fur_light", 0.16, [0.36, 0.22, 0.26], segments=8, stacks=4, scale=[0.5, 0.55, 1.0], rot=[0, 25, 0]),
        _sph("add", "fur_light", 0.16, [-0.36, 0.22, 0.26], segments=8, stacks=4, scale=[0.5, 0.55, 1.0], rot=[0, -25, 0]),
        _sph("add", "fur_dark", 0.20, [0.22, 0.16, -0.30], segments=8, stacks=4, scale=[0.7, 0.6, 0.9]),
        _sph("add", "fur_dark", 0.20, [-0.22, 0.16, -0.30], segments=8, stacks=4, scale=[0.7, 0.6, 0.9]),
    ]
    head = [
        _sph("base", "fur", 0.28, [0, 0, 0], segments=12, stacks=6, scale=[1.05, 0.92, 0.95]),
        _sph("add", "belly", 0.17, [0, -0.08, 0.15], segments=10, stacks=5, scale=[1.05, 0.7, 0.65]),
        _sph("add", "nose", 0.055, [0, 0.05, 0.26], segments=8, stacks=4, scale=[1.5, 0.8, 0.7]),
        _cyl("add", "tusk", 0.055, 0.34, [0.13, -0.22, 0.24], segments=8, top_radius=0.012, rot=[180, 0, 0]),
        _cyl("add", "tusk", 0.055, 0.34, [-0.13, -0.22, 0.24], segments=8, top_radius=0.012, rot=[180, 0, 0]),
        _sph("add", "eye", 0.055, [0.14, 0.08, 0.19], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "eye", 0.055, [-0.14, 0.08, 0.19], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "white", 0.016, [0.125, 0.055, 0.22], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.155, 0.055, 0.22], segments=5, stacks=3),
        _sph("add", "fur_dark", 0.028, [0.10, -0.05, 0.30], segments=5, stacks=3),
        _sph("add", "fur_dark", 0.028, [-0.06, -0.06, 0.31], segments=5, stacks=3),
        _sph("add", "fur_dark", 0.028, [0.02, -0.04, 0.31], segments=5, stacks=3),
    ]
    tail = [
        _sph("base", "fur_dark", 0.13, [0, 0.02, -0.08], segments=8, stacks=4, scale=[1.3, 0.4, 0.85]),
    ]
    return psm.new_spec("walrus", WALRUS_PALETTES["legendary"], {"body": body, "head": head, "tail": tail})


SNOWOWL_PALETTES = {
    "common": {
        "name": "Kar Baykuşu", "fur": [240, 244, 248], "fur_light": [214, 224, 236],
        "fur_dark": [120, 130, 146], "belly": [252, 253, 255], "eye": [255, 184, 64],
        "nose": [248, 158, 44], "white": [255, 255, 255], "wing": [200, 214, 230],
    },
}


def _snowowl_spec() -> dict:
    body = [
        _sph("base", "fur", 0.33, [0, 0.46, 0], segments=12, stacks=6, scale=[0.84, 1.02, 0.88]),
        _sph("add", "belly", 0.24, [0, 0.42, 0.16], segments=10, stacks=5, scale=[0.75, 0.98, 0.6]),
        _sph("add", "wing", 0.22, [0.29, 0.50, -0.01], segments=8, stacks=4, scale=[0.3, 1.0, 0.75], rot=[0, 0, -12]),
        _sph("add", "wing", 0.22, [-0.29, 0.50, -0.01], segments=8, stacks=4, scale=[0.3, 1.0, 0.75], rot=[0, 0, 12]),
        _sph("add", "fur_dark", 0.035, [0.10, 0.52, 0.30], segments=5, stacks=3, scale=[1.0, 1.4, 0.35]),
        _sph("add", "fur_dark", 0.035, [-0.08, 0.42, 0.31], segments=5, stacks=3, scale=[1.0, 1.4, 0.35]),
        _sph("add", "fur_dark", 0.035, [0.04, 0.30, 0.30], segments=5, stacks=3, scale=[1.0, 1.4, 0.35]),
        _box("add", "nose", [0.15, 0.04, 0.20], [0.12, 0.03, 0.10]),
        _box("add", "nose", [0.15, 0.04, 0.20], [-0.12, 0.03, 0.10]),
    ]
    head = [
        _sph("base", "fur", 0.27, [0, 0, 0], segments=12, stacks=6, scale=[1.05, 0.92, 0.92]),
        _sph("add", "belly", 0.20, [0, -0.01, 0.11], segments=10, stacks=5, scale=[0.95, 0.85, 0.55]),
        _cyl("add", "fur", 0.07, 0.20, [0.17, 0.24, 0.0], segments=7, top_radius=0.012, rot=[0, 0, -22]),
        _cyl("add", "fur", 0.07, 0.20, [-0.17, 0.24, 0.0], segments=7, top_radius=0.012, rot=[0, 0, 22]),
        _sph("add", "eye", 0.065, [0.11, 0.05, 0.20], segments=8, stacks=4, scale=[0.9, 1.15, 0.45]),
        _sph("add", "eye", 0.065, [-0.11, 0.05, 0.20], segments=8, stacks=4, scale=[0.9, 1.15, 0.45]),
        _sph("add", "fur_dark", 0.028, [0.11, 0.05, 0.245], segments=6, stacks=3),
        _sph("add", "fur_dark", 0.028, [-0.11, 0.05, 0.245], segments=6, stacks=3),
        _cyl("add", "nose", 0.05, 0.13, [0, -0.05, 0.24], segments=7, top_radius=0.01, rot=[115, 0, 0]),
    ]
    tail = [
        _sph("base", "wing", 0.13, [0, 0.04, -0.10], segments=8, stacks=4, scale=[0.9, 0.35, 1.05]),
        _sph("add", "fur_dark", 0.045, [0.08, 0.10, -0.16], segments=5, stacks=3, scale=[1.0, 0.5, 1.2]),
        _sph("add", "fur_dark", 0.045, [-0.08, 0.10, -0.16], segments=5, stacks=3, scale=[1.0, 0.5, 1.2]),
    ]
    return psm.new_spec("snowowl", SNOWOWL_PALETTES["common"], {"body": body, "head": head, "tail": tail})


POLARBEAR_PALETTES = {
    "rare": {
        "name": "Kutup Ayısı", "fur": [242, 244, 246], "fur_light": [252, 253, 255],
        "fur_dark": [190, 198, 206], "belly": [252, 253, 255], "eye": [32, 30, 34],
        "nose": [34, 30, 34], "white": [255, 255, 255], "inner_ear": [238, 196, 196],
    },
    "mythic": {
        "name": "Kutup Kralı", "fur": [226, 240, 255], "fur_light": [250, 254, 255],
        "fur_dark": [150, 190, 230], "belly": [252, 254, 255], "eye": [24, 44, 80],
        "nose": [30, 44, 72], "white": [255, 255, 255], "inner_ear": [190, 220, 250],
    },
}


def _polarbear_spec() -> dict:
    body = [
        _sph("base", "fur", 0.42, [0, 0.48, 0], segments=12, stacks=6, scale=[0.98, 0.82, 1.28]),
        _sph("add", "belly", 0.28, [0, 0.38, 0.22], segments=10, stacks=5, scale=[0.85, 0.6, 0.95]),
        _sph("add", "fur", 0.15, [0.24, 0.17, 0.34], segments=8, stacks=4, scale=[0.75, 1.15, 0.75]),
        _sph("add", "fur", 0.15, [-0.24, 0.17, 0.34], segments=8, stacks=4, scale=[0.75, 1.15, 0.75]),
        _sph("add", "fur", 0.16, [0.24, 0.17, -0.34], segments=8, stacks=4, scale=[0.75, 1.15, 0.75]),
        _sph("add", "fur", 0.16, [-0.24, 0.17, -0.34], segments=8, stacks=4, scale=[0.75, 1.15, 0.75]),
        _sph("add", "fur_dark", 0.12, [0, 0.78, -0.10], segments=8, stacks=4, scale=[1.5, 0.35, 0.6]),
    ]
    head = [
        _sph("base", "fur", 0.29, [0, 0, 0], segments=12, stacks=6, scale=[1.02, 0.92, 0.98]),
        _sph("add", "fur", 0.11, [0.20, 0.23, 0.0], segments=8, stacks=4, scale=[1.0, 1.0, 0.45]),
        _sph("add", "fur", 0.11, [-0.20, 0.23, 0.0], segments=8, stacks=4, scale=[1.0, 1.0, 0.45]),
        _sph("add", "inner_ear", 0.06, [0.20, 0.23, 0.045], segments=6, stacks=3, scale=[1.0, 1.0, 0.4]),
        _sph("add", "inner_ear", 0.06, [-0.20, 0.23, 0.045], segments=6, stacks=3, scale=[1.0, 1.0, 0.4]),
        _sph("add", "belly", 0.16, [0, -0.06, 0.16], segments=10, stacks=5, scale=[0.9, 0.65, 0.65]),
        _sph("add", "nose", 0.045, [0, 0.03, 0.30], segments=8, stacks=4, scale=[1.35, 0.8, 0.7]),
        _sph("add", "eye", 0.055, [0.13, 0.07, 0.20], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "eye", 0.055, [-0.13, 0.07, 0.20], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "white", 0.016, [0.115, 0.045, 0.235], segments=5, stacks=3),
        _sph("add", "white", 0.016, [-0.145, 0.045, 0.235], segments=5, stacks=3),
        _box("add", "nose", [0.025, 0.10, 0.025], [0, -0.04, 0.30]),
    ]
    tail = [
        _sph("base", "fur", 0.11, [0, 0.08, -0.04], segments=8, stacks=4, scale=[0.9, 0.9, 0.9]),
    ]
    return psm.new_spec("polarbear", POLARBEAR_PALETTES["rare"], {"body": body, "head": head, "tail": tail})


FROSTWYRM_PALETTES = {
    "legendary": {
        "name": "Ayaz Ejderi", "fur": [120, 196, 245], "fur_light": [190, 232, 255],
        "fur_dark": [70, 140, 210], "belly": [248, 252, 255], "eye": [255, 236, 140],
        "nose": [50, 90, 140], "white": [255, 255, 255], "spike": [238, 250, 255],
        "horn": [230, 246, 255], "wing": [150, 210, 250], "mouth": [170, 240, 255],
    },
}


def _frostwyrm_spec() -> dict:
    body = [
        _sph("base", "fur", 0.38, [0, 0.50, 0], segments=10, stacks=5, scale=[0.78, 0.84, 1.15]),
        _sph("add", "belly", 0.27, [0, 0.44, 0.20], segments=8, stacks=4, scale=[0.66, 0.78, 0.82]),
        _sph("add", "fur", 0.14, [0.22, 0.20, 0.24], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [-0.22, 0.20, 0.24], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [0.22, 0.20, -0.22], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "fur", 0.14, [-0.22, 0.20, -0.22], segments=8, stacks=4, scale=[0.82, 1.10, 1.0]),
        _sph("add", "wing", 0.30, [0.50, 0.72, -0.06], segments=8, stacks=4, scale=[0.20, 1.15, 0.85], rot=[0, 0, -26]),
        _sph("add", "wing", 0.30, [-0.50, 0.72, -0.06], segments=8, stacks=4, scale=[0.20, 1.15, 0.85], rot=[0, 0, 26]),
        _sph("add", "fur_light", 0.20, [0.62, 0.92, -0.12], segments=6, stacks=3, scale=[0.16, 0.85, 0.62], rot=[0, 0, -26]),
        _sph("add", "fur_light", 0.20, [-0.62, 0.92, -0.12], segments=6, stacks=3, scale=[0.16, 0.85, 0.62], rot=[0, 0, 26]),
        _cyl("add", "spike", 0.105, 0.24, [0, 0.93, -0.08], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.095, 0.22, [0, 0.84, -0.30], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.085, 0.20, [0, 0.72, -0.46], segments=5, top_radius=0.012),
    ]
    head = [
        _sph("base", "fur", 0.28, [0, 0, 0], segments=10, stacks=5, scale=[1.0, 0.9, 1.0]),
        _sph("add", "fur_light", 0.22, [0, -0.02, 0.24], segments=8, stacks=4, scale=[0.80, 0.62, 1.05]),
        _sph("add", "mouth", 0.10, [0, -0.06, 0.30], segments=6, stacks=3, scale=[0.7, 0.38, 0.9]),
        _cyl("add", "horn", 0.085, 0.34, [0.16, 0.27, -0.02], segments=6, top_radius=0.015, rot=[-28, 0, 16]),
        _cyl("add", "horn", 0.085, 0.34, [-0.16, 0.27, -0.02], segments=6, top_radius=0.015, rot=[-28, 0, -16]),
        _cyl("add", "spike", 0.06, 0.16, [0, 0.26, 0.02], segments=5, top_radius=0.01),
        _sph("add", "eye", 0.062, [0.15, 0.10, 0.17], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _sph("add", "eye", 0.062, [-0.15, 0.10, 0.17], segments=6, stacks=3, scale=[0.85, 1.0, 0.58]),
        _box("add", "white", [0.035, 0.085, 0.03], [0.10, -0.075, 0.34]),
        _box("add", "white", [0.035, 0.085, 0.03], [-0.10, -0.075, 0.34]),
    ]
    tail = [
        _sph("base", "fur", 0.17, [0, 0.02, 0], segments=8, stacks=4),
        _sph("add", "fur", 0.15, [0, 0.10, -0.16], segments=8, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "fur", 0.13, [0, 0.16, -0.34], segments=8, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "fur_light", 0.11, [0, 0.20, -0.52], segments=7, stacks=4, scale=[0.9, 0.9, 1.1]),
        _sph("add", "spike", 0.10, [0, 0.23, -0.84], segments=6, stacks=3, scale=[0.6, 0.9, 1.35]),
        _cyl("add", "spike", 0.095, 0.18, [0, 0.32, -0.16], segments=5, top_radius=0.012),
        _cyl("add", "spike", 0.085, 0.16, [0, 0.38, -0.42], segments=5, top_radius=0.012),
    ]
    return psm.new_spec("frostwyrm", FROSTWYRM_PALETTES["legendary"], {"body": body, "head": head, "tail": tail})


# --------------------------------------------------------------------------- dijital dünya petleri
PYTHON_PALETTES = {
    "rare": {
        "name": "Python", "fur": [52, 140, 96], "fur_light": [110, 200, 140],
        "fur_dark": [30, 92, 62], "belly": [220, 240, 210], "spot": [24, 60, 44],
        "eye": [255, 196, 64], "nose": [30, 40, 36], "white": [255, 252, 240],
        "mouth": [214, 60, 80],
    },
}


def _python_spec() -> dict:
    import math as _m
    body = [
        _sph("base", "belly", 0.36, [0, 0.16, 0], segments=12, stacks=5, scale=[1.0, 0.42, 1.0]),
    ]
    for k in range(6):
        a = k * _m.pi / 3.0
        cx_, cz_ = _m.cos(a) * 0.32, _m.sin(a) * 0.32
        body.append(_sph("add", "fur" if k % 2 == 0 else "fur_light", 0.17, [cx_, 0.20, cz_],
                         segments=8, stacks=4, scale=[1.0, 0.85, 1.0]))
        if k % 2 == 0:
            body.append(_sph("add", "spot", 0.075, [cx_ * 0.95, 0.34, cz_ * 0.95],
                             segments=5, stacks=3, scale=[1.0, 0.4, 0.9]))
    for k in range(4):
        a = k * _m.pi / 2.0 + 0.5
        cx_, cz_ = _m.cos(a) * 0.20, _m.sin(a) * 0.20
        body.append(_sph("add", "fur_light" if k % 2 else "fur", 0.155, [cx_, 0.42, cz_],
                         segments=8, stacks=4, scale=[1.0, 0.9, 1.0]))
    body.append(_sph("add", "fur", 0.17, [0, 0.60, 0.02], segments=8, stacks=4, scale=[0.86, 1.08, 0.9]))
    body.append(_sph("add", "belly", 0.10, [0, 0.58, 0.16], segments=7, stacks=4, scale=[0.9, 1.0, 0.6]))
    head = [
        _sph("base", "fur", 0.23, [0, 0, 0], segments=10, stacks=5, scale=[1.08, 0.78, 1.12]),
        _sph("add", "belly", 0.16, [0, -0.04, 0.14], segments=8, stacks=4, scale=[0.9, 0.6, 0.95]),
        _sph("add", "eye", 0.06, [0.135, 0.075, 0.10], segments=7, stacks=4, scale=[0.85, 1.1, 0.58]),
        _sph("add", "eye", 0.06, [-0.135, 0.075, 0.10], segments=7, stacks=4, scale=[0.85, 1.1, 0.58]),
        _sph("add", "nose", 0.026, [0.135, 0.075, 0.145], segments=4, stacks=3, scale=[0.55, 1.35, 0.6]),
        _sph("add", "nose", 0.026, [-0.135, 0.075, 0.145], segments=4, stacks=3, scale=[0.55, 1.35, 0.6]),
        _box("add", "mouth", [0.03, 0.02, 0.16], [0.035, -0.06, 0.30]),
        _box("add", "mouth", [0.03, 0.02, 0.16], [-0.035, -0.06, 0.30]),
        _box("add", "mouth", [0.09, 0.018, 0.025], [0, -0.06, 0.36]),
        _sph("add", "spot", 0.05, [0.14, 0.16, -0.05], segments=5, stacks=3, scale=[1.0, 0.35, 0.8]),
        _sph("add", "spot", 0.045, [-0.12, 0.15, 0.06], segments=5, stacks=3, scale=[1.0, 0.35, 0.8]),
    ]
    tail = [
        _sph("base", "fur", 0.13, [0, 0.0, -0.04], segments=8, stacks=4),
        _sph("add", "fur_light", 0.10, [0.02, -0.02, -0.18], segments=7, stacks=4, scale=[0.9, 0.8, 1.1]),
        _sph("add", "fur", 0.08, [0.04, -0.03, -0.30], segments=6, stacks=3, scale=[0.9, 0.7, 1.1]),
        _sph("add", "spot", 0.04, [0.03, 0.05, -0.20], segments=5, stacks=3, scale=[1.0, 0.4, 0.9]),
    ]
    return psm.new_spec("python", PYTHON_PALETTES["rare"], {"body": body, "head": head, "tail": tail})


DISCORD_PALETTES = {
    "legendary": {
        "name": "Discord", "fur": [88, 101, 242], "fur_light": [140, 165, 255],
        "fur_dark": [58, 66, 180], "belly": [240, 244, 255], "eye": [30, 28, 44],
        "nose": [40, 42, 80], "white": [255, 255, 255], "horn": [245, 248, 255],
    },
}


def _discord_spec() -> dict:
    body = [
        _sph("base", "fur", 0.36, [0, 0.42, 0], segments=12, stacks=6, scale=[0.95, 0.92, 1.05]),
        _sph("add", "belly", 0.24, [0, 0.38, 0.20], segments=10, stacks=5, scale=[0.82, 0.9, 0.62]),
        _sph("add", "fur_light", 0.12, [0.34, 0.30, 0.16], segments=8, stacks=4, scale=[0.5, 1.05, 0.6], rot=[0, 0, -18]),
        _sph("add", "fur_light", 0.12, [-0.34, 0.30, 0.16], segments=8, stacks=4, scale=[0.5, 1.05, 0.6], rot=[0, 0, 18]),
        _sph("add", "fur", 0.13, [0.18, 0.10, 0.26], segments=8, stacks=4, scale=[0.85, 0.55, 1.1]),
        _sph("add", "fur", 0.13, [-0.18, 0.10, 0.26], segments=8, stacks=4, scale=[0.85, 0.55, 1.1]),
        _box("add", "fur_dark", [0.20, 0.06, 0.26], [0.18, 0.03, 0.32]),
        _box("add", "fur_dark", [0.20, 0.06, 0.26], [-0.18, 0.03, 0.32]),
    ]
    head = [
        _sph("base", "fur", 0.28, [0, 0, 0], segments=12, stacks=6, scale=[1.06, 0.92, 0.96]),
        _cyl("add", "horn", 0.07, 0.22, [0.19, 0.26, 0.0], segments=7, top_radius=0.012, rot=[0, 0, -26]),
        _cyl("add", "horn", 0.07, 0.22, [-0.19, 0.26, 0.0], segments=7, top_radius=0.012, rot=[0, 0, 26]),
        _sph("add", "fur_dark", 0.09, [0.28, -0.02, -0.02], segments=7, stacks=4, scale=[0.45, 0.9, 0.7]),
        _sph("add", "fur_dark", 0.09, [-0.28, -0.02, -0.02], segments=7, stacks=4, scale=[0.45, 0.9, 0.7]),
        _sph("add", "belly", 0.17, [0, -0.05, 0.15], segments=10, stacks=5, scale=[1.0, 0.68, 0.62]),
        _sph("add", "white", 0.095, [0.115, 0.06, 0.21], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "white", 0.095, [-0.115, 0.06, 0.21], segments=8, stacks=4, scale=[0.85, 1.1, 0.5]),
        _sph("add", "eye", 0.045, [0.115, 0.06, 0.26], segments=7, stacks=4, scale=[0.8, 1.1, 0.5]),
        _sph("add", "eye", 0.045, [-0.115, 0.06, 0.26], segments=7, stacks=4, scale=[0.8, 1.1, 0.5]),
        _sph("add", "nose", 0.032, [0.055, -0.02, 0.28], segments=6, stacks=3),
        _sph("add", "nose", 0.032, [-0.055, -0.02, 0.28], segments=6, stacks=3),
        _box("add", "nose", [0.16, 0.025, 0.025], [0, -0.115, 0.27]),
    ]
    tail = [
        _sph("base", "fur_light", 0.12, [0.10, 0.06, -0.08], segments=8, stacks=4, scale=[0.7, 0.5, 1.0], rot=[0, -30, 0]),
        _sph("add", "fur_light", 0.10, [-0.08, 0.05, -0.08], segments=7, stacks=4, scale=[0.7, 0.5, 1.0], rot=[0, 30, 0]),
    ]
    return psm.new_spec("discord", DISCORD_PALETTES["legendary"], {"body": body, "head": head, "tail": tail})


DDOS_PALETTES = {
    "mythic": {
        "name": "DDOS", "fur": [42, 48, 70], "fur_light": [96, 210, 255],
        "fur_dark": [24, 28, 44], "belly": [14, 22, 40], "eye": [120, 235, 255],
        "nose": [16, 18, 28], "white": [240, 250, 255], "spike": [255, 64, 92],
        "mouth": [255, 64, 92],
    },
}


def _ddos_spec() -> dict:
    body = [
        _box("base", "fur", [0.62, 0.62, 0.52], [0, 0.48, 0]),
        _box("add", "belly", [0.44, 0.40, 0.06], [0, 0.46, 0.27]),
        _box("add", "fur_light", [0.30, 0.05, 0.03], [0, 0.56, 0.305]),
        _box("add", "spike", [0.34, 0.05, 0.03], [0, 0.38, 0.305]),
        _box("add", "fur", [0.16, 0.52, 0.18], [0.40, 0.44, 0.02], rot=[0, 0, -8]),
        _box("add", "fur", [0.16, 0.52, 0.18], [-0.40, 0.44, 0.02], rot=[0, 0, 8]),
        _cyl("add", "spike", 0.06, 0.20, [0.44, 0.14, 0.06], segments=6, top_radius=0.012, rot=[180, 0, 0]),
        _cyl("add", "spike", 0.06, 0.20, [-0.44, 0.14, 0.06], segments=6, top_radius=0.012, rot=[180, 0, 0]),
        _box("add", "fur_dark", [0.18, 0.30, 0.20], [0.19, 0.15, 0.02]),
        _box("add", "fur_dark", [0.18, 0.30, 0.20], [-0.19, 0.15, 0.02]),
        _box("add", "fur_light", [0.22, 0.06, 0.28], [0.19, 0.03, 0.06]),
        _box("add", "fur_light", [0.22, 0.06, 0.28], [-0.19, 0.03, 0.06]),
        _cyl("add", "fur_dark", 0.05, 0.28, [0.18, 0.92, -0.05], segments=6),
        _cyl("add", "fur_dark", 0.05, 0.28, [-0.18, 0.92, -0.05], segments=6),
    ]
    head = [
        _box("base", "fur", [0.66, 0.56, 0.56], [0, 0, 0]),
        _box("add", "belly", [0.52, 0.42, 0.06], [0, -0.01, 0.28]),
        _cyl("add", "fur_light", 0.035, 0.30, [0, 0.42, 0], segments=6),
        _sph("add", "spike", 0.075, [0, 0.62, 0], segments=8, stacks=4),
        _box("add", "fur_dark", [0.10, 0.30, 0.30], [0.38, 0.02, 0]),
        _box("add", "fur_dark", [0.10, 0.30, 0.30], [-0.38, 0.02, 0]),
        _sph("add", "eye", 0.075, [0.14, 0.07, 0.30], segments=8, stacks=4, scale=[0.9, 1.15, 0.4]),
        _sph("add", "eye", 0.075, [-0.14, 0.07, 0.30], segments=8, stacks=4, scale=[0.9, 1.15, 0.4]),
        _box("add", "mouth", [0.26, 0.045, 0.03], [0, -0.12, 0.31]),
        _box("add", "white", [0.05, 0.09, 0.03], [0.09, -0.17, 0.31]),
        _box("add", "white", [0.05, 0.09, 0.03], [-0.09, -0.17, 0.31]),
        _box("add", "fur_light", [0.20, 0.04, 0.03], [0, 0.20, 0.31]),
    ]
    tail = [
        _box("base", "fur_dark", [0.30, 0.22, 0.14], [0, 0.06, -0.10]),
        _cyl("add", "fur_light", 0.045, 0.28, [0, 0.24, -0.12], segments=6, rot=[-24, 0, 0]),
        _sph("add", "spike", 0.06, [0, 0.36, -0.18], segments=7, stacks=4),
    ]
    return psm.new_spec("ddos", DDOS_PALETTES["mythic"], {"body": body, "head": head, "tail": tail})


def _egg_stand_digital_spec() -> dict:
    return _ice_stand_spec("egg_stand_digital", {
        "ice": [40, 70, 120], "ice_dark": [24, 40, 80], "snow": [30, 56, 104],
        "egg": [52, 90, 160], "spot": [110, 230, 255], "accent": [255, 92, 200],
    })


# --------------------------------------------------------------------------- altın sandığı
def _chest_spec() -> dict:
    palette = {
        "wood": [118, 76, 46], "wood_dark": [84, 54, 32], "gold": [255, 196, 64],
        "gold_dark": [204, 136, 30], "gold_light": [255, 228, 120], "lock": [76, 52, 34],
    }
    pieces = [
        _box("base", "wood", [1.6, 0.80, 0.95], [0, 0.40, 0]),
        _box("subtract", None, [1.24, 0.50, 0.12], [0, 0.43, 0.47]),
        _box("add", "gold", [1.24, 0.065, 0.085], [0, 0.715, 0.455]),
        _box("add", "gold_dark", [1.24, 0.065, 0.085], [0, 0.15, 0.455]),
        _box("add", "gold", [0.085, 0.60, 0.085], [-0.62, 0.43, 0.455]),
        _box("add", "gold", [0.085, 0.60, 0.085], [0.62, 0.43, 0.455]),
        _box("add", "gold_dark", [1.72, 0.14, 1.04], [0, 0.07, 0]),
        _cyl("add", "wood", 0.43, 1.6, [0, 0.80, 0], segments=16, rot=[0, 0, 90]),
        _cyl("add", "gold", 0.445, 0.12, [-0.56, 0.80, 0], segments=16, rot=[0, 0, 90]),
        _cyl("add", "gold", 0.445, 0.12, [0.56, 0.80, 0], segments=16, rot=[0, 0, 90]),
        _box("add", "gold", [0.28, 0.30, 0.10], [0, 0.74, 0.46]),
        _cyl("subtract", None, 0.052, 0.30, [0, 0.76, 0.54], segments=8, rot=[90, 0, 0]),
        _cyl("add", "gold_light", 0.11, 0.045, [-0.55, 0.045, 0.63], segments=10),
        _cyl("add", "gold_light", 0.10, 0.045, [-0.37, 0.06, 0.69], segments=10),
        _sph("add", "gold_light", 0.08, [0.58, 0.08, 0.63], segments=8, stacks=4),
    ]
    return psm.new_spec("gold_chest", palette, {"default": pieces})


# --------------------------------------------------------------------------- altın varili
def _barrel_spec() -> dict:
    palette = {
        "wood": [124, 82, 50], "wood_dark": [84, 54, 34], "gold": [255, 196, 64],
        "gold_dark": [186, 124, 34], "gold_light": [255, 230, 128],
    }
    pieces = [
        _cyl("base", "wood", 0.56, 1.15, [0, 0.575, 0], segments=14),
        _cyl("subtract", None, 0.44, 1.25, [0, 0.85, 0], segments=14),
        _cyl("add", "gold_dark", 0.59, 0.075, [0, 0.22, 0], segments=14),
        _cyl("subtract", None, 0.455, 0.30, [0, 0.22, 0], segments=12),
        _cyl("add", "gold_dark", 0.59, 0.075, [0, 0.92, 0], segments=14),
        _cyl("subtract", None, 0.455, 0.30, [0, 0.92, 0], segments=12),
        _cyl("add", "wood_dark", 0.61, 0.10, [0, 1.15, 0], segments=14),
        _cyl("subtract", None, 0.455, 0.35, [0, 1.15, 0], segments=12),
        _cyl("add", "gold", 0.435, 0.55, [0, 0.55, 0], segments=14),
        _sph("add", "gold_light", 0.43, [0, 0.83, 0], segments=12, stacks=6, scale=[1.0, 0.42, 1.0]),
        _sph("add", "gold", 0.075, [-0.22, 0.93, 0.08], segments=8, stacks=4),
        _sph("add", "gold_light", 0.07, [0.18, 0.95, -0.10], segments=8, stacks=4),
        _sph("add", "gold_light", 0.065, [0.02, 0.985, 0.12], segments=8, stacks=4),
        _sph("add", "gold", 0.07, [0.28, 0.90, -0.20], segments=8, stacks=4),
    ]
    return psm.new_spec("gold_barrel", palette, {"default": pieces})


# --------------------------------------------------------------------------- yumurta standı
def _egg_stand_spec() -> dict:
    palette = {
        "stone": [150, 140, 128], "stone_light": [186, 176, 160], "stone_dark": [108, 100, 94],
        "nest": [190, 140, 72], "nest_dark": [132, 90, 46], "egg": [255, 238, 196],
        "egg_spot": [236, 158, 64], "gold": [255, 200, 72], "leaf": [108, 146, 82],
    }
    pieces = [
        _cyl("base", "stone_dark", 0.86, 0.16, [0, 0.08, 0], segments=16),
        _cyl("add", "stone", 0.47, 0.56, [0, 0.42, 0], segments=14),
        _cyl("add", "gold", 0.585, 0.07, [0, 0.73, 0], segments=16),
        _cyl("add", "stone_light", 0.76, 0.14, [0, 0.82, 0], segments=16),
        _sph("add", "nest", 0.60, [0, 1.00, 0], segments=14, stacks=6, scale=[1.0, 0.36, 1.0]),
        _sph("subtract", None, 0.43, [0, 1.13, 0], segments=12, stacks=5, scale=[1.0, 0.55, 1.0]),
        _sph("add", "egg", 0.46, [0, 1.24, 0], segments=14, stacks=8, scale=[0.86, 1.08, 0.86]),
        _sph("add", "egg_spot", 0.085, [0.16, 1.46, 0.305], segments=8, stacks=4, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.085, [-0.20, 1.31, 0.292], segments=8, stacks=4, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.08, [0.02, 1.14, 0.352], segments=8, stacks=4, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.075, [-0.10, 1.60, 0.24], segments=8, stacks=4, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.08, [0.245, 1.24, 0.27], segments=8, stacks=4, scale=[1.0, 0.75, 0.35]),
        _sph("add", "leaf", 0.09, [0.42, 1.06, 0.30], segments=8, stacks=4, scale=[1.4, 0.35, 0.7], rot=[0, 35, 20]),
        _sph("add", "leaf", 0.09, [-0.42, 1.03, -0.25], segments=8, stacks=4, scale=[1.4, 0.35, 0.7], rot=[0, -30, -18]),
    ]
    return psm.new_spec("egg_stand", palette, {"default": pieces})


# --------------------------------------------------------------------------- kraliyet yumurta kasası
def _royal_egg_stand_spec() -> dict:
    palette = {
        "marble": [214, 220, 230], "marble_dark": [150, 160, 178], "royal": [46, 96, 170],
        "royal_dark": [28, 62, 120], "gold": [255, 196, 64], "gold_light": [255, 228, 128],
        "gold_dark": [186, 124, 34], "egg": [255, 244, 214], "egg_spot": [120, 176, 236],
        "gem": [96, 220, 210],
    }
    pieces = [
        _cyl("base", "marble_dark", 0.98, 0.18, [0, 0.09, 0], segments=14),
        _cyl("add", "marble", 0.84, 0.10, [0, 0.23, 0], segments=14),
        _cyl("add", "royal", 0.62, 0.10, [0, 0.33, 0], segments=12),
        _cyl("add", "marble", 0.40, 0.52, [0, 0.64, 0], segments=12),
        _cyl("add", "gold", 0.50, 0.075, [0, 0.90, 0], segments=12),
        _cyl("add", "marble", 0.72, 0.14, [0, 0.995, 0], segments=14),
        _sph("add", "royal", 0.62, [0, 1.10, 0], segments=12, stacks=5, scale=[1.0, 0.34, 1.0]),
        _sph("add", "egg", 0.46, [0, 1.30, 0], segments=12, stacks=6, scale=[0.86, 1.10, 0.86]),
        _sph("add", "egg_spot", 0.085, [0.16, 1.52, 0.30], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.085, [-0.20, 1.36, 0.28], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.078, [0.04, 1.19, 0.335], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _cyl("add", "gold", 0.30, 0.10, [0, 1.88, 0], segments=10),
        _cyl("add", "gold", 0.072, 0.24, [0.25, 2.02, 0.0], segments=5, top_radius=0.012),
        _cyl("add", "gold", 0.072, 0.24, [0.077, 2.02, 0.238], segments=5, top_radius=0.012),
        _cyl("add", "gold", 0.072, 0.24, [-0.202, 2.02, 0.147], segments=5, top_radius=0.012),
        _cyl("add", "gold", 0.072, 0.24, [-0.202, 2.02, -0.147], segments=5, top_radius=0.012),
        _cyl("add", "gold", 0.072, 0.24, [0.077, 2.02, -0.238], segments=5, top_radius=0.012),
        _sph("add", "gem", 0.055, [0, 1.89, 0.295], segments=6, stacks=3),
        _sph("add", "gem", 0.07, [0, 0.32, 0.76], segments=6, stacks=3),
        _sph("add", "gem", 0.055, [0.62, 0.32, 0.42], segments=6, stacks=3),
    ]
    return psm.new_spec("egg_stand_royal", palette, {"default": pieces})


# --------------------------------------------------------------------------- orman yumurta kasası (Forest Crate)
def _egg_stand_forest_spec() -> dict:
    palette = {
        "wood": [132, 92, 56], "wood_dark": [88, 58, 36], "wood_light": [176, 132, 86],
        "moss": [96, 150, 84], "leaf": [68, 128, 72], "leaf_light": [128, 184, 96],
        "egg": [240, 248, 214], "egg_spot": [86, 160, 88], "gold": [255, 204, 80],
        "flower": [255, 180, 96],
    }
    pieces = [
        _cyl("base", "wood_dark", 0.92, 0.20, [0, 0.10, 0], segments=14),
        _sph("add", "wood_dark", 0.22, [0.62, 0.14, 0.42], segments=7, stacks=4, scale=[1.4, 0.80, 1.0]),
        _sph("add", "wood_dark", 0.22, [-0.62, 0.14, 0.42], segments=7, stacks=4, scale=[1.4, 0.80, 1.0]),
        _sph("add", "wood_dark", 0.20, [0.0, 0.14, -0.70], segments=7, stacks=4, scale=[1.3, 0.80, 1.1]),
        _cyl("add", "wood", 0.62, 0.62, [0, 0.52, 0], segments=14, top_radius=0.56),
        _cyl("add", "wood_light", 0.63, 0.05, [0, 0.35, 0], segments=14),
        _cyl("add", "wood_dark", 0.60, 0.05, [0, 0.58, 0], segments=12),
        _cyl("add", "moss", 0.68, 0.10, [0, 0.88, 0], segments=14),
        _sph("add", "leaf", 0.28, [0.30, 1.02, 0.20], segments=7, stacks=4, scale=[1.2, 0.25, 0.85]),
        _sph("add", "leaf", 0.28, [-0.30, 1.02, 0.20], segments=7, stacks=4, scale=[1.2, 0.25, 0.85]),
        _sph("add", "leaf_light", 0.26, [0.0, 1.02, -0.30], segments=7, stacks=4, scale=[1.1, 0.25, 0.9]),
        _sph("subtract", None, 0.42, [0, 1.08, 0], segments=12, stacks=5, scale=[1.0, 0.50, 1.0]),
        _sph("add", "egg", 0.46, [0, 1.24, 0], segments=12, stacks=7, scale=[0.84, 1.08, 0.84]),
        _sph("add", "egg_spot", 0.085, [0.15, 1.46, 0.30], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.08, [-0.19, 1.30, 0.28], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.075, [0.03, 1.13, 0.34], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _cyl("add", "leaf", 0.16, 0.50, [0.52, 1.22, 0.0], segments=6, top_radius=0.012, rot=[0, 0, -20]),
        _cyl("add", "leaf", 0.16, 0.50, [-0.52, 1.22, 0.0], segments=6, top_radius=0.012, rot=[0, 0, 20]),
        _cyl("add", "leaf_light", 0.10, 0.34, [0.60, 1.10, 0.14], segments=5, top_radius=0.01, rot=[0, 0, -32]),
        _cyl("add", "leaf_light", 0.10, 0.34, [-0.60, 1.10, 0.14], segments=5, top_radius=0.01, rot=[0, 0, 32]),
        _sph("add", "gold", 0.07, [0.20, 0.98, 0.46], segments=6, stacks=3),
        _sph("add", "flower", 0.055, [-0.24, 0.99, 0.44], segments=6, stacks=3),
    ]
    return psm.new_spec("egg_stand_forest", palette, {"default": pieces})


# --------------------------------------------------------------------------- çöl yumurtası kasası
def _egg_stand_desert_spec() -> dict:
    palette = {
        "sand": [218, 178, 112], "sand_dark": [166, 124, 76], "sand_light": [244, 214, 156],
        "clay": [190, 108, 72], "gold": [255, 200, 88], "gold_dark": [190, 134, 42],
        "egg": [255, 240, 200], "egg_spot": [228, 124, 62],
        "cactus": [92, 158, 96], "cactus_dark": [58, 112, 72],
    }
    pieces = [
        _cyl("base", "sand_dark", 0.96, 0.18, [0, 0.09, 0], segments=14),
        _cyl("add", "sand", 0.82, 0.14, [0, 0.25, 0], segments=14),
        _box("add", "sand", [1.45, 0.16, 1.45], [0, 0.42, 0]),
        _box("add", "clay", [1.15, 0.16, 1.15], [0, 0.58, 0]),
        _cyl("add", "sand_light", 0.55, 0.30, [0, 0.80, 0], segments=12),
        _cyl("add", "gold", 0.62, 0.07, [0, 0.97, 0], segments=12),
        _sph("add", "sand_light", 0.62, [0, 1.06, 0], segments=12, stacks=5, scale=[1.0, 0.30, 1.0]),
        _sph("subtract", None, 0.40, [0, 1.12, 0], segments=12, stacks=5, scale=[1.0, 0.50, 1.0]),
        _sph("add", "egg", 0.46, [0, 1.26, 0], segments=12, stacks=6, scale=[0.84, 1.08, 0.84]),
        _sph("add", "egg_spot", 0.085, [0.16, 1.48, 0.30], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.08, [-0.20, 1.32, 0.28], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.075, [0.04, 1.15, 0.335], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _cyl("add", "cactus", 0.14, 0.62, [-0.66, 1.26, 0.20], segments=7, top_radius=0.11),
        _cyl("add", "cactus", 0.085, 0.30, [-0.84, 1.20, 0.20], segments=6, rot=[0, 0, -50]),
        _sph("add", "cactus", 0.11, [-0.98, 1.34, 0.20], segments=6, stacks=3),
        _cyl("add", "cactus_dark", 0.10, 0.38, [0.66, 1.05, 0.18], segments=6, top_radius=0.08),
        _sph("add", "gold", 0.075, [0, 0.44, 0.74], segments=6, stacks=3),
        _sph("add", "gold_dark", 0.065, [0.66, 1.44, 0.18], segments=6, stacks=3),
    ]
    return psm.new_spec("egg_stand_desert", palette, {"default": pieces})


# --------------------------------------------------------------------------- yağmur ormanı kasası
def _egg_stand_rainforest_spec() -> dict:
    palette = {
        "stone": [150, 158, 142], "stone_dark": [96, 106, 94], "moss": [86, 142, 78],
        "leaf": [52, 118, 68], "leaf_light": [118, 182, 94], "wood": [124, 84, 52],
        "wood_dark": [82, 54, 34], "flower": [246, 110, 150], "flower2": [255, 196, 72],
        "egg": [236, 248, 220], "egg_spot": [70, 170, 150], "gold": [255, 204, 90],
    }
    pieces = [
        _cyl("base", "stone_dark", 0.98, 0.18, [0, 0.09, 0], segments=14),
        _box("add", "stone", [1.6, 0.20, 1.6], [0, 0.28, 0]),
        _cyl("add", "stone", 0.70, 0.16, [0, 0.46, 0], segments=12),
        _cyl("add", "wood_dark", 0.48, 0.58, [0, 0.82, 0], segments=12, top_radius=0.44),
        _cyl("add", "gold", 0.56, 0.06, [0, 1.01, 0], segments=12),
        _cyl("add", "moss", 0.54, 0.08, [0, 1.09, 0], segments=12),
        _sph("add", "leaf", 0.30, [0.46, 1.18, 0.08], segments=7, stacks=4, scale=[1.25, 0.22, 0.72]),
        _sph("add", "leaf", 0.30, [-0.46, 1.18, 0.08], segments=7, stacks=4, scale=[1.25, 0.22, 0.72]),
        _sph("add", "leaf_light", 0.26, [0.0, 1.18, -0.34], segments=7, stacks=4, scale=[1.1, 0.22, 0.9]),
        _sph("add", "leaf", 0.34, [0.64, 1.60, 0.12], segments=7, stacks=4, scale=[0.50, 1.35, 0.28], rot=[0, 0, 24]),
        _sph("add", "leaf", 0.34, [-0.64, 1.60, 0.12], segments=7, stacks=4, scale=[0.50, 1.35, 0.28], rot=[0, 0, -24]),
        _sph("add", "leaf_light", 0.20, [0.74, 1.66, 0.10], segments=6, stacks=3, scale=[0.40, 1.30, 0.24], rot=[0, 0, 34]),
        _sph("add", "leaf_light", 0.20, [-0.74, 1.66, 0.10], segments=6, stacks=3, scale=[0.40, 1.30, 0.24], rot=[0, 0, -34]),
        _sph("subtract", None, 0.40, [0, 1.20, 0], segments=12, stacks=5, scale=[1.0, 0.50, 1.0]),
        _sph("add", "egg", 0.46, [0, 1.38, 0], segments=12, stacks=6, scale=[0.84, 1.08, 0.84]),
        _sph("add", "egg_spot", 0.085, [0.16, 1.60, 0.30], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.08, [-0.20, 1.44, 0.28], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "egg_spot", 0.075, [0.04, 1.27, 0.335], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "flower", 0.10, [0.30, 1.24, 0.42], segments=6, stacks=3),
        _sph("add", "flower2", 0.085, [-0.30, 1.22, 0.40], segments=6, stacks=3),
        _sph("add", "gold", 0.08, [0, 0.36, 0.82], segments=6, stacks=3),
    ]
    return psm.new_spec("egg_stand_rainforest", palette, {"default": pieces})


# --------------------------------------------------------------------------- buz kasaları
def _ice_stand_spec(name: str, palette: dict) -> dict:
    pieces = [
        _cyl("base", "ice_dark", 0.98, 0.18, [0, 0.09, 0], segments=14),
        _box("add", "ice", [1.6, 0.22, 1.6], [0, 0.29, 0]),
        _cyl("add", "ice", 0.70, 0.16, [0, 0.48, 0], segments=12),
        _cyl("add", "snow", 0.54, 0.14, [0, 0.62, 0], segments=12),
        _sph("add", "snow", 0.58, [0, 0.72, 0], segments=12, stacks=5, scale=[1.0, 0.34, 1.0]),
        _sph("subtract", None, 0.40, [0, 0.78, 0], segments=12, stacks=5, scale=[1.0, 0.5, 1.0]),
        _sph("add", "egg", 0.46, [0, 0.98, 0], segments=12, stacks=7, scale=[0.84, 1.08, 0.84]),
        _sph("add", "spot", 0.085, [0.16, 1.24, 0.30], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "spot", 0.085, [-0.20, 1.08, 0.28], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _sph("add", "spot", 0.075, [0.04, 0.90, 0.335], segments=6, stacks=3, scale=[1.0, 0.75, 0.35]),
        _cyl("add", "ice", 0.07, 0.42, [0.55, 0.30, 0.62], segments=6, top_radius=0.012, rot=[180, 0, 0]),
        _cyl("add", "ice", 0.06, 0.34, [0.18, 0.34, 0.70], segments=6, top_radius=0.012, rot=[180, 0, 0]),
        _cyl("add", "ice", 0.06, 0.34, [-0.22, 0.34, 0.68], segments=6, top_radius=0.012, rot=[180, 0, 0]),
        _sph("add", "accent", 0.08, [0.32, 0.98, 0.40], segments=6, stacks=3),
        _sph("add", "accent", 0.065, [-0.34, 0.86, 0.36], segments=6, stacks=3),
    ]
    return psm.new_spec(name, palette, {"default": pieces})


def _egg_stand_ice_spec() -> dict:
    return _ice_stand_spec("egg_stand_ice", {
        "ice": [170, 220, 250], "ice_dark": [110, 170, 215], "snow": [244, 250, 255],
        "egg": [220, 244, 255], "spot": [90, 190, 245], "accent": [255, 214, 96],
    })


def _egg_stand_snow_spec() -> dict:
    return _ice_stand_spec("egg_stand_snow", {
        "ice": [196, 232, 252], "ice_dark": [140, 190, 228], "snow": [250, 253, 255],
        "egg": [250, 253, 255], "spot": [120, 175, 235], "accent": [150, 220, 255],
    })


def _egg_stand_frost_spec() -> dict:
    return _ice_stand_spec("egg_stand_frost", {
        "ice": [130, 190, 240], "ice_dark": [80, 140, 205], "snow": [230, 244, 255],
        "egg": [165, 215, 255], "spot": [245, 252, 255], "accent": [255, 120, 190],
    })


# --------------------------------------------------------------------------- tüccar tezgâhları
def _merchant_stall_spec(name: str, palette: dict, skate: bool = False) -> dict:
    pieces = [
        _box("base", "wood", [2.6, 0.95, 1.15], [0, 0.48, 0]),
        _box("add", "wood_dark", [2.8, 0.12, 1.35], [0, 1.02, 0]),
        _box("add", "accent", [2.8, 0.10, 0.18], [0, 0.92, 0.64]),
        _cyl("add", "wood_dark", 0.09, 2.1, [1.25, 1.05, 0.45], segments=8),
        _cyl("add", "wood_dark", 0.09, 2.1, [-1.25, 1.05, 0.45], segments=8),
        _cyl("add", "wood_dark", 0.09, 1.7, [1.25, 0.85, -0.48], segments=8),
        _cyl("add", "wood_dark", 0.09, 1.7, [-1.25, 0.85, -0.48], segments=8),
        _box("add", "canopy", [3.1, 0.10, 1.7], [0, 2.18, 0], rot=[8, 0, 0]),
        _box("add", "accent", [3.1, 0.07, 0.22], [0, 2.02, 0.82]),
        _box("add", "sign", [1.7, 0.42, 0.08], [0, 1.72, 0.62]),
        _sph("add", "accent", 0.11, [1.05, 1.86, 0.55], segments=7, stacks=4),
        _sph("add", "accent", 0.11, [-1.05, 1.86, 0.55], segments=7, stacks=4),
        _box("add", "wood_light", [0.55, 0.55, 0.55], [1.05, 0.28, 0.85]),
        _box("add", "wood_light", [0.45, 0.45, 0.45], [-1.08, 0.23, 0.82]),
        _sph("add", "gold", 0.09, [0.62, 1.15, 0.30], segments=6, stacks=3),
        _sph("add", "gold", 0.09, [-0.45, 1.15, 0.35], segments=6, stacks=3),
    ]
    if skate:
        pieces += [
            _box("add", "sign2", [1.05, 0.07, 0.30], [0.15, 1.14, 0.10], rot=[0, -18, 4]),
            _cyl("add", "wood_dark", 0.055, 0.06, [0.42, 1.10, 0.22], segments=8, rot=[0, 0, 90]),
            _cyl("add", "wood_dark", 0.055, 0.06, [-0.14, 1.10, -0.04], segments=8, rot=[0, 0, 90]),
        ]
    return psm.new_spec(name, palette, {"default": pieces})


def _merchant_slot_spec() -> dict:
    return _merchant_stall_spec("merchant_slot", {
        "wood": [138, 96, 58], "wood_dark": [94, 62, 38], "wood_light": [180, 134, 86],
        "canopy": [58, 128, 84], "accent": [255, 204, 80], "sign": [240, 248, 214],
        "gold": [255, 204, 80],
    })


def _merchant_skate_spec() -> dict:
    return _merchant_stall_spec("merchant_skate", {
        "wood": [120, 96, 74], "wood_dark": [82, 64, 52], "wood_light": [170, 150, 120],
        "canopy": [96, 180, 240], "accent": [255, 224, 120], "sign": [235, 248, 255],
        "sign2": [80, 210, 230], "gold": [255, 210, 96],
    }, skate=True)


# --------------------------------------------------------------------------- kaykay
def _skateboard_spec() -> dict:
    palette = {
        "deck": [64, 200, 235], "deck_dark": [36, 140, 190], "stripe": [255, 255, 255],
        "wheel": [28, 30, 38], "truck": [150, 152, 160],
    }
    pieces = [
        _box("base", "deck", [0.52, 0.07, 1.45], [0, 0.17, 0]),
        _box("add", "stripe", [0.30, 0.025, 1.30], [0, 0.215, 0]),
        _box("add", "deck_dark", [0.52, 0.06, 0.34], [0, 0.21, 0.82], rot=[-24, 0, 0]),
        _box("add", "deck_dark", [0.52, 0.06, 0.34], [0, 0.21, -0.82], rot=[24, 0, 0]),
        _box("add", "truck", [0.40, 0.06, 0.16], [0, 0.10, 0.50]),
        _box("add", "truck", [0.40, 0.06, 0.16], [0, 0.10, -0.50]),
        _cyl("add", "wheel", 0.095, 0.07, [0.24, 0.095, 0.50], segments=10, rot=[0, 0, 90]),
        _cyl("add", "wheel", 0.095, 0.07, [-0.24, 0.095, 0.50], segments=10, rot=[0, 0, 90]),
        _cyl("add", "wheel", 0.095, 0.07, [0.24, 0.095, -0.50], segments=10, rot=[0, 0, 90]),
        _cyl("add", "wheel", 0.095, 0.07, [-0.24, 0.095, -0.50], segments=10, rot=[0, 0, 90]),
    ]
    return psm.new_spec("skateboard", palette, {"default": pieces})


# --------------------------------------------------------------------------- geçit kemeri
def _gate_arch_spec() -> dict:
    palette = {
        "stone": [140, 136, 128], "stone_dark": [92, 90, 86], "stone_light": [180, 172, 158],
        "gold": [255, 200, 84], "gold_dark": [190, 140, 44], "gem": [96, 220, 210],
    }
    pieces = [
        _box("base", "stone_dark", [1.9, 0.60, 1.75], [0, 0.30, -3.25]),
        _box("add", "stone", [1.5, 5.60, 1.35], [0, 3.40, -3.25]),
        _box("add", "stone_light", [1.85, 0.55, 1.65], [0, 6.45, -3.25]),
        _box("add", "stone_dark", [1.9, 0.60, 1.75], [0, 0.30, 3.25]),
        _box("add", "stone", [1.5, 5.60, 1.35], [0, 3.40, 3.25]),
        _box("add", "stone_light", [1.85, 0.55, 1.65], [0, 6.45, 3.25]),
        _box("add", "stone", [2.0, 1.25, 8.10], [0, 7.345, 0]),
        _box("add", "gold_dark", [2.1, 0.16, 8.2], [0, 6.78, 0]),
        _box("add", "gold", [1.62, 0.30, 0.26], [0, 4.90, -2.52]),
        _box("add", "gold", [1.62, 0.30, 0.26], [0, 4.90, 2.52]),
        _box("add", "gold", [0.10, 4.2, 0.28], [-0.78, 3.0, -3.25]),
        _box("add", "gold", [0.10, 4.2, 0.28], [-0.78, 3.0, 3.25]),
        _sph("add", "gem", 0.24, [-1.06, 7.34, 0.0], segments=7, stacks=4),
        _sph("add", "gem", 0.16, [-0.88, 5.60, 0.0], segments=6, stacks=3),
    ]
    return psm.new_spec("gate_arch", palette, {"default": pieces})


# --------------------------------------------------------------------------- lobi (kare konferans salonu)
def _lobby_spec() -> dict:
    palette = {
        "stone": [158, 148, 136], "stone_light": [190, 180, 164], "stone_dark": [100, 94, 90],
        "stone_warm": [204, 178, 132], "gold": [230, 170, 56], "gold_dark": [172, 118, 34],
        "carpet_red": [164, 64, 52], "carpet_blue": [46, 96, 170], "carpet_green": [52, 128, 88],
        "carpet_sand": [208, 162, 96], "column": [206, 198, 184],
    }
    pieces = [
        _box("base", "stone_dark", [28.0, 0.55, 22.0], [0, 0.275, 0]),
        _box("add", "stone", [27.2, 0.06, 21.2], [0, 0.58, 0]),
        _box("add", "gold_dark", [27.8, 0.03, 0.30], [0, 0.60, 10.82]),
        _box("add", "gold_dark", [27.8, 0.03, 0.30], [0, 0.60, -10.82]),
        _box("add", "gold_dark", [0.30, 0.03, 21.4], [13.82, 0.60, 0]),
        _box("add", "gold_dark", [0.30, 0.03, 21.4], [-13.82, 0.60, 0]),
        # 180 derece dondugunde: local -9.6 -> dunya +9.6 (col), -3.2 -> forest, +3.2 -> kraliyet, +9.6 -> standart
        _box("add", "carpet_sand", [2.4, 0.018, 14.1], [-9.6, 0.619, 1.15]),
        _box("add", "carpet_green", [2.4, 0.018, 14.1], [-3.2, 0.619, 1.15]),
        _box("add", "carpet_blue", [2.4, 0.018, 14.1], [3.2, 0.619, 1.15]),
        _box("add", "carpet_red", [2.4, 0.018, 14.1], [9.6, 0.619, 1.15]),
        _box("add", "gold", [0.30, 0.019, 14.1], [-9.6, 0.6205, 1.15]),
        _box("add", "gold", [0.30, 0.019, 14.1], [-3.2, 0.6205, 1.15]),
        _box("add", "gold", [0.30, 0.019, 14.1], [3.2, 0.6205, 1.15]),
        _box("add", "gold", [0.30, 0.019, 14.1], [9.6, 0.6205, 1.15]),
        _box("add", "stone_dark", [1.3, 0.34, 1.3], [12.6, 0.78, -9.2]),
        _cyl("add", "column", 0.34, 3.8, [12.6, 2.85, -9.2], segments=10),
        _box("add", "stone_light", [1.12, 0.28, 1.12], [12.6, 4.89, -9.2]),
        _box("add", "stone_dark", [1.3, 0.34, 1.3], [-12.6, 0.78, -9.2]),
        _cyl("add", "column", 0.34, 3.8, [-12.6, 2.85, -9.2], segments=10),
        _box("add", "stone_light", [1.12, 0.28, 1.12], [-12.6, 4.89, -9.2]),
        _box("add", "stone_dark", [1.3, 0.34, 1.3], [12.6, 0.78, 9.2]),
        _cyl("add", "column", 0.34, 3.8, [12.6, 2.85, 9.2], segments=10),
        _box("add", "stone_light", [1.12, 0.28, 1.12], [12.6, 4.89, 9.2]),
        _box("add", "stone_dark", [1.3, 0.34, 1.3], [-12.6, 0.78, 9.2]),
        _cyl("add", "column", 0.34, 3.8, [-12.6, 2.85, 9.2], segments=10),
        _box("add", "stone_light", [1.12, 0.28, 1.12], [-12.6, 4.89, 9.2]),
        _box("add", "stone_light", [18.0, 0.50, 0.48], [0, 0.25, 11.24]),
        _box("add", "stone_light", [18.0, 0.38, 0.48], [0, 0.19, 11.72]),
        _box("add", "stone_light", [18.0, 0.26, 0.48], [0, 0.13, 12.20]),
        _box("add", "stone_light", [18.0, 0.14, 0.48], [0, 0.07, 12.68]),
    ]
    return psm.new_spec("lobby_platform", palette, {"default": pieces})


# --------------------------------------------------------------------------- maden girişi
def _mine_gate_spec() -> dict:
    palette = {
        "rock0": [108, 100, 92], "rock1": [126, 116, 104], "rock2": [88, 82, 78],
        "rock3": [144, 130, 112], "wood": [120, 80, 48], "wood_dark": [86, 56, 34],
        "dark": [20, 18, 22], "gold": [255, 196, 64], "gold_light": [255, 228, 128],
    }
    pieces = [
        _box("base", "rock1", [5.8, 6.8, 2.4], [0, 3.4, 0]),
        _cyl("subtract", None, 1.85, 7.0, [0, 1.55, 0], segments=16, rot=[90, 0, 0]),
        _box("subtract", None, [3.7, 1.7, 7.0], [0, 0.85, 0]),
        _box("add", "rock0", [2.3, 1.05, 2.05], [-1.75, 6.45, 0.0], rot=[0, 8, 5]),
        _box("add", "rock2", [1.9, 0.95, 1.9], [1.55, 6.65, -0.1], rot=[0, -11, -6]),
        _box("add", "rock3", [1.5, 0.85, 1.75], [0.15, 7.25, 0.1], rot=[0, 18, 8]),
        _box("add", "rock0", [1.05, 3.8, 1.65], [-3.0, 1.9, 0.45], rot=[0, 0, -6]),
        _box("add", "rock2", [1.10, 3.2, 1.55], [3.0, 1.6, 0.45], rot=[0, 0, 7]),
        _box("add", "dark", [3.55, 3.05, 0.20], [0, 1.5, -0.85]),
        _box("add", "wood", [0.26, 3.05, 0.30], [-1.93, 1.52, 0.98]),
        _box("add", "wood", [0.26, 3.05, 0.30], [1.93, 1.52, 0.98]),
        _box("add", "wood_dark", [4.7, 0.32, 0.36], [0, 3.42, 0.98]),
        _box("add", "wood", [0.22, 1.6, 0.26], [-2.52, 2.95, 0.96], rot=[0, 0, 35]),
        _box("add", "wood", [0.22, 1.6, 0.26], [2.52, 2.95, 0.96], rot=[0, 0, -35]),
        _sph("add", "gold", 0.20, [-2.5, 4.65, 0.92], segments=8, stacks=4),
        _sph("add", "gold_light", 0.15, [2.35, 4.15, 1.02], segments=8, stacks=4),
        _sph("add", "gold", 0.13, [-2.72, 2.62, 1.18], segments=8, stacks=4),
    ]
    return psm.new_spec("mine_gate", palette, {"default": pieces})


# --------------------------------------------------------------------------- kayıt / yükleme
def all_specs() -> dict[str, dict]:
    return {
        "explorer.psm": _character_spec(),
        "cat.psm": _cat_spec(),
        "rabbit.psm": _rabbit_spec(),
        "fox.psm": _fox_spec(),
        "monkey.psm": _monkey_spec(),
        "tiger.psm": _tiger_spec(),
        "lion.psm": _lion_spec(),
        "dino.psm": _dino_spec(),
        "roach.psm": _roach_spec(),
        "centipede.psm": _centipede_spec(),
        "scorpion.psm": _scorpion_spec(),
        "sandworm.psm": _sandworm_spec(),
        "parrot.psm": _parrot_spec(),
        "gecko.psm": _gecko_spec(),
        "anaconda.psm": _anaconda_spec(),
        "dragon.psm": _dragon_spec(),
        "penguin.psm": _penguin_spec(),
        "seal.psm": _seal_spec(),
        "walrus.psm": _walrus_spec(),
        "snowowl.psm": _snowowl_spec(),
        "polarbear.psm": _polarbear_spec(),
        "frostwyrm.psm": _frostwyrm_spec(),
        "python.psm": _python_spec(),
        "discord.psm": _discord_spec(),
        "ddos.psm": _ddos_spec(),
        "gold_chest.psm": _chest_spec(),
        "gold_barrel.psm": _barrel_spec(),
        "egg_stand.psm": _egg_stand_spec(),
        "egg_stand_royal.psm": _royal_egg_stand_spec(),
        "egg_stand_forest.psm": _egg_stand_forest_spec(),
        "egg_stand_desert.psm": _egg_stand_desert_spec(),
        "egg_stand_rainforest.psm": _egg_stand_rainforest_spec(),
        "egg_stand_ice.psm": _egg_stand_ice_spec(),
        "egg_stand_snow.psm": _egg_stand_snow_spec(),
        "egg_stand_frost.psm": _egg_stand_frost_spec(),
        "egg_stand_digital.psm": _egg_stand_digital_spec(),
        "merchant_slot.psm": _merchant_slot_spec(),
        "merchant_skate.psm": _merchant_skate_spec(),
        "skateboard.psm": _skateboard_spec(),
        "gate_arch.psm": _gate_arch_spec(),
        "lobby_platform.psm": _lobby_spec(),
        "mine_gate.psm": _mine_gate_spec(),
    }


def ensure_models(force: bool = False) -> dict[str, Path]:
    """Tüm tanımlı modelleri assets/models altına .psm olarak yazar (güncel değilse yeniler)."""
    paths: dict[str, Path] = {}
    for filename, spec in all_specs().items():
        path = ASSET_DIR / filename
        write_needed = force or not path.exists()
        if not write_needed:
            try:
                write_needed = psm.read_psm(path) != spec
            except Exception:
                write_needed = True
        if write_needed:
            psm.write_psm(path, spec)
        paths[filename] = path
    return paths
