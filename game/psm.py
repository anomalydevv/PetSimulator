# -*- coding: utf-8 -*-
"""PSM (PetSim Model) - PetSimulator'un kendi model dosya biçimi.

Uzantı: `.psm`  |  Biçim: UTF-8 JSON  |  Sürüm: 1

Bir PSM dosyası bir palet ve bir veya birden fazla "mesh" içerir. Her mesh,
sırayla uygulanan CSG parçalarından (piece) oluşur:

    {
      "format": "PSM", "version": 1, "name": "gold_chest",
      "palette": {"wood": [116, 74, 44], "gold": "#FFC640"},
      "meshes": {
        "default": [
          {"op": "base",     "shape": {"type": "box", "size": [1.5, 0.8, 0.9]},
           "pos": [0, 0.4, 0], "rot": [0, 0, 0], "scale": [1, 1, 1], "color": "wood"},
          {"op": "subtract", "shape": {"type": "box", "size": [1.0, 0.3, 0.4]},
           "pos": [0, 0.5, 0.3]},
          {"op": "add",      "shape": {"type": "cylinder", "radius": 0.4, "height": 1.55,
                                       "segments": 12, "top_radius": 0.4},
           "pos": [0, 0.8, 0], "rot": [0, 0, 90], "color": "#FFC640"}
        ]
      }
    }

Operasyonlar: base, add (union), subtract, intersect.
Şekiller: box (size), cylinder (radius, height, segments, top_radius),
sphere (radius, segments, stacks), wedge (size).
`pos` [x,y,z] metre, `rot` [x,y,z] derece (X→Y→Z sırası), `scale` [x,y,z].
Renkler palet anahtarı, "#RRGGBB" veya [r,g,b] olabilir. `subtract` ve
`intersect` parçalarında renk yok sayılır. Modelin sonucu CSG motoruyla
hesaplanır ve üçgenlere ayrılarak GPU'ya aktarılır.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pickle
from pathlib import Path

from game import csg

FORMAT = "PSM"
VERSION = 1
VALID_OPS = {"base", "add", "subtract", "intersect"}
VALID_SHAPES = {"box", "cylinder", "sphere", "wedge"}


def parse_color(value, fallback=(200, 200, 200)):
    """Palet değerini (r,g,b) 0-255 üçlüsüne çevirir."""
    if isinstance(value, str):
        s = value.strip()
        if s.startswith("#") and len(s) == 7:
            try:
                return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
            except ValueError:
                return fallback
        return fallback
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return (int(value[0]), int(value[1]), int(value[2]))
    return fallback


def resolve_color(palette: dict, color):
    if color is None:
        return fallback_gray(180)
    if isinstance(color, (list, tuple)):
        return parse_color(color)
    if isinstance(color, str) and color in palette:
        return parse_color(palette[color])
    return parse_color(color)


def fallback_gray(v=180):
    return (v, v, v)


def validate_spec(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise ValueError("PSM: kök nesne olmalı")
    if spec.get("format") != FORMAT:
        raise ValueError("PSM: 'format' alanı 'PSM' olmalı")
    if int(spec.get("version", 0)) != VERSION:
        raise ValueError(f"PSM: desteklenmeyen sürüm {spec.get('version')!r}")
    meshes = spec.get("meshes")
    if not isinstance(meshes, dict) or not meshes:
        raise ValueError("PSM: en az bir mesh gerekli")
    for mesh_name, pieces in meshes.items():
        if not isinstance(pieces, list):
            raise ValueError(f"PSM: '{mesh_name}' mesh'i liste olmalı")
        if not pieces:
            continue
        for i, piece in enumerate(pieces):
            if not isinstance(piece, dict):
                raise ValueError(f"PSM: {mesh_name}[{i}] nesne olmalı")
            op = piece.get("op", "add")
            if op not in VALID_OPS:
                raise ValueError(f"PSM: {mesh_name}[{i}] geçersiz op {op!r}")
            shape = piece.get("shape")
            if not isinstance(shape, dict) or shape.get("type") not in VALID_SHAPES:
                raise ValueError(f"PSM: {mesh_name}[{i}] geçersiz şekil")


def write_psm(path, spec: dict) -> None:
    validate_spec(spec)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_psm(path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_spec(spec)
    return spec


def compile_mesh(pieces: list[dict]) -> list[tuple]:
    """Parça listesini CSG ile işleyip [(a,b,c,color_token), ...] döndürür."""
    result: csg.CSG | None = None
    last_color = None
    for piece in pieces:
        op = piece.get("op", "add")
        shape = dict(piece.get("shape", {}))
        for key in ("pos", "rot", "scale"):
            if key in piece and key not in shape:
                shape[key] = piece[key]
        token = piece.get("color")
        if token is None and op in ("subtract", "intersect"):
            token = last_color
        elif token is not None:
            last_color = token
        solid = csg.shape_from_spec(shape, color=token)
        if result is None:
            result = solid
            continue
        if op == "base":
            result = solid
        elif op == "add":
            result = csg.CSG.union(result, solid)
        elif op == "subtract":
            result = csg.CSG.subtract(result, solid)
        elif op == "intersect":
            result = csg.CSG.intersect(result, solid)
    if result is None:
        return []
    return result.triangles()


def compile_spec(spec: dict) -> dict[str, list[tuple]]:
    validate_spec(spec)
    return {name: compile_mesh(pieces) for name, pieces in spec["meshes"].items()}


def load_compiled(path) -> tuple[dict, dict[str, list[tuple]]]:
    """PSM dosyasını okur; CSG derlemesini içerik hash'li önbellekten yükler."""
    path = Path(path)
    spec = read_psm(path)
    try:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()[:20]
        cache_dir = path.parent / ".cache"
        cache_file = cache_dir / f"{path.stem}_{digest}.pkl"
        if cache_file.exists():
            with cache_file.open("rb") as fh:
                comp = pickle.load(fh)
            if isinstance(comp, dict):
                return spec, comp
    except Exception:
        cache_file = None
    comp = compile_spec(spec)
    if cache_file is not None:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_suffix(".tmp")
            with tmp.open("wb") as fh:
                pickle.dump(comp, fh, protocol=4)
            os.replace(tmp, cache_file)
        except Exception:
            pass
    return spec, comp


def clone_spec(spec: dict, palette_updates: dict | None = None, name: str | None = None) -> dict:
    out = copy.deepcopy(spec)
    if palette_updates:
        out.setdefault("palette", {}).update(palette_updates)
    if name:
        out["name"] = name
    return out


def new_spec(name: str, palette: dict, meshes: dict) -> dict:
    spec = {
        "format": FORMAT,
        "version": VERSION,
        "name": name,
        "units": "meters",
        "palette": palette,
        "meshes": meshes,
    }
    validate_spec(spec)
    return spec
