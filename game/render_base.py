# -*- coding: utf-8 -*-
"""Raylib 3B temelleri: özel ışık shader'ı, üçgen mesh tamponu, model yükleme."""
from __future__ import annotations

import math

import pyray as rl
from pyray import ffi

from game import psm

MAX_MESH_VERTICES = 300000
# cffi tamponları mesh'e atandığında sahiplik devredilmez; GPU'ya yükleme sırasında
# çöp toplayıcı tarafından serbest bırakılmamaları için güçlü referans tutulur.
_MESH_BUFFER_KEEPALIVE: list[tuple] = []

# --------------------------------------------------------------------------- shader
LIT_VS = r"""
#version 330
in vec3 vertexPosition;
in vec3 vertexNormal;
in vec4 vertexColor;
uniform mat4 mvp;
uniform mat4 matModel;
uniform mat4 matNormal;
out vec3 fragPosition;
out vec3 fragNormal;
out vec4 fragColor;
void main()
{
    fragPosition = vec3(matModel * vec4(vertexPosition, 1.0));
    fragNormal = normalize(vec3(matNormal * vec4(vertexNormal, 0.0)));
    fragColor = vertexColor;
    gl_Position = mvp * vec4(vertexPosition, 1.0);
}
"""

LIT_FS = r"""
#version 330
in vec3 fragPosition;
in vec3 fragNormal;
in vec4 fragColor;
uniform vec3 viewPos;
uniform vec3 sunDir;
uniform vec4 sunColor;
uniform vec4 ambientSky;
uniform vec4 ambientGround;
uniform vec4 hazeColor;
uniform float hazeStart;
uniform float hazeEnd;
out vec4 finalColor;
void main()
{
    vec3 n = normalize(fragNormal);
    vec3 base = fragColor.rgb;
    vec3 toCam = viewPos - fragPosition;
    float camDist = length(toCam);
    vec3 L = normalize(-sunDir);
    float ndl = max(dot(n, L), 0.0);
    float wrap = max(dot(n, L) * 0.5 + 0.5, 0.0);
    float hemi = n.y * 0.5 + 0.5;
    vec3 amb = mix(ambientGround.rgb, ambientSky.rgb, hemi);
    vec3 sun = sunColor.rgb * (ndl * 0.82 + wrap * 0.26);
    vec3 V = normalize(toCam);
    float rim = pow(1.0 - max(dot(n, V), 0.0), 3.0);
    vec3 lit = base * (amb + sun);
    lit += base * rim * 0.22 + vec3(1.0, 0.80, 0.58) * rim * 0.10;
    float warm = clamp((base.r - base.b) * 1.7, 0.0, 1.0);
    lit += base * warm * 0.10 * (0.35 + 0.65 * ndl);
    float haze = smoothstep(hazeStart, hazeEnd, camDist);
    lit = mix(lit, hazeColor.rgb, haze * hazeColor.a);
    finalColor = vec4(lit, fragColor.a);
}
"""

# Sabah/öğleden sonra sıcak maden ışığı
DEFAULT_LIGHT = {
    "sun_dir": (-0.42, -0.82, -0.36),      # sağ-üst-önden sahneye inen ışık yönü
    "sun_color": (1.28, 1.04, 0.80, 1.0),
    "ambient_sky": (0.48, 0.56, 0.68, 1.0),
    "ambient_ground": (0.30, 0.24, 0.20, 1.0),
    "haze_color": (0.80, 0.74, 0.66, 0.85),
    "haze_start": 55.0,
    "haze_end": 165.0,
}


class GameShader:
    """Tüm 3B modellerin paylaştığı vertex renkli, özel ışıklı shader."""

    def __init__(self):
        self.shader = rl.load_shader_from_memory(LIT_VS, LIT_FS)
        self.locs = {}
        for name in ("viewPos", "sunDir", "sunColor", "ambientSky", "ambientGround",
                     "hazeColor", "hazeStart", "hazeEnd"):
            self.locs[name] = rl.get_shader_location(self.shader, name)

    def _set_vec3(self, name, v):
        rl.set_shader_value(self.shader, self.locs[name], ffi.new("float[3]", list(v)),
                            rl.SHADER_UNIFORM_VEC3)

    def _set_vec4(self, name, v):
        rl.set_shader_value(self.shader, self.locs[name], ffi.new("float[4]", list(v)),
                            rl.SHADER_UNIFORM_VEC4)

    def _set_float(self, name, v):
        rl.set_shader_value(self.shader, self.locs[name], ffi.new("float *", float(v)),
                            rl.SHADER_UNIFORM_FLOAT)

    def apply(self, camera, light: dict | None = None):
        cfg = dict(DEFAULT_LIGHT)
        if light:
            cfg.update(light)
        self._set_vec3("viewPos", (camera.position.x, camera.position.y, camera.position.z))
        self._set_vec3("sunDir", cfg["sun_dir"])
        self._set_vec4("sunColor", cfg["sun_color"])
        self._set_vec4("ambientSky", cfg["ambient_sky"])
        self._set_vec4("ambientGround", cfg["ambient_ground"])
        self._set_vec4("hazeColor", cfg["haze_color"])
        self._set_float("hazeStart", cfg["haze_start"])
        self._set_float("hazeEnd", cfg["haze_end"])


# --------------------------------------------------------------------------- renk yardımcıları
def clamp_byte(v) -> int:
    try:
        return max(0, min(255, int(round(float(v)))))
    except (TypeError, ValueError):
        return 0


def to_rl_color(rgb, alpha: int = 255) -> rl.Color:
    return rl.Color(clamp_byte(rgb[0]), clamp_byte(rgb[1]), clamp_byte(rgb[2]), clamp_byte(alpha))


def mix(a, b, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, float(t)))
    return (
        clamp_byte(a[0] + (b[0] - a[0]) * t),
        clamp_byte(a[1] + (b[1] - a[1]) * t),
        clamp_byte(a[2] + (b[2] - a[2]) * t),
    )


def scale_color(c, factor: float) -> tuple[int, int, int]:
    return (clamp_byte(c[0] * factor), clamp_byte(c[1] * factor), clamp_byte(c[2] * factor))


def shade(c, factor: float, add=(0, 0, 0)) -> tuple[int, int, int]:
    return (clamp_byte(c[0] * factor + add[0]), clamp_byte(c[1] * factor + add[1]),
            clamp_byte(c[2] * factor + add[2]))


# --------------------------------------------------------------------------- vektör yardımcıları
def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vnormalize(a):
    ln = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if ln < 1e-12:
        return (0.0, 1.0, 0.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


# --------------------------------------------------------------------------- üçgen mesh tamponu
class TriMesh:
    """Köşe renkli, düz yüzey normalli üçgen tamponu."""

    def __init__(self):
        self.vertices: list[float] = []
        self.normals: list[float] = []
        self.colors: bytearray = bytearray()
        self.triangle_count = 0

    @property
    def vertex_count(self) -> int:
        return self.triangle_count * 3

    def add_triangle(self, a, b, c, color, alpha: int = 255) -> None:
        n = vnormalize(vcross(vsub(b, a), vsub(c, a)))
        if n == (0.0, 0.0, 0.0):
            return
        self.vertices.extend((a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]))
        self.normals.extend((n[0], n[1], n[2]) * 3)
        self.colors.extend((clamp_byte(color[0]), clamp_byte(color[1]), clamp_byte(color[2]), clamp_byte(alpha)) * 3)
        self.triangle_count += 1

    def add_quad(self, a, b, c, d, color, alpha: int = 255) -> None:
        self.add_triangle(a, b, c, color, alpha)
        self.add_triangle(a, c, d, color, alpha)

    def add_psm_triangles(self, triangles, palette: dict | None = None) -> None:
        """PSM/CSG üçgenlerini (a, b, c, renk_etiketi) paletle renklendirerek ekler."""
        palette = palette or {}
        for a, b, c, token in triangles:
            color = psm.resolve_color(palette, token)
            self.add_triangle(a, b, c, color)

    def extend(self, other: "TriMesh") -> None:
        self.vertices.extend(other.vertices)
        self.normals.extend(other.normals)
        self.colors.extend(other.colors)
        self.triangle_count += other.triangle_count

    def to_model(self, shader=None):
        """Raylib Model üretir (vertex renkleri GPU'ya yüklenir)."""
        if self.triangle_count <= 0:
            return None
        if self.vertex_count > MAX_MESH_VERTICES:
            raise ValueError(f"Mesh çok büyük: {self.vertex_count} köşe (sınır {MAX_MESH_VERTICES})")
        if hasattr(shader, "shader"):
            shader = shader.shader
        n = self.vertex_count
        buffers = (
            ffi.new("float[]", self.vertices),
            ffi.new("float[]", self.normals),
            ffi.new(f"float[{n * 2}]", [0.0] * (n * 2)),
            ffi.new(f"unsigned char[{n * 4}]", bytes(self.colors)),
        )
        mesh = rl.Mesh()
        mesh.vertexCount = n
        mesh.triangleCount = self.triangle_count
        mesh.vertices, mesh.normals, mesh.texcoords, mesh.colors = buffers
        rl.upload_mesh(mesh, False)
        model = rl.load_model_from_mesh(mesh)
        _MESH_BUFFER_KEEPALIVE.append((mesh, buffers))
        if shader is not None:
            model.materials[0].shader = shader
        return model


def unload_models(models) -> None:
    for model in models:
        if model is not None:
            try:
                rl.unload_model(model)
            except Exception:
                pass
