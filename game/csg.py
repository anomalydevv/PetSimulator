# -*- coding: utf-8 -*-
"""Küçük ama gerçek bir BSP tabanlı CSG motoru.

csg.js algoritmasının saf Python uygulamasıdır: dışbükey poligon
kümeleri (kutu, silindir, koni, küre) BSP ağacına yerleştirilir;
union / subtract / intersect işlemleri poligonları düzlemlere göre
bölerek yeni sınır yüzeyini üretir. Renk etiketleri (palet anahtarları)
bölme sırasında korunur; sonuç üçgenlere ayrılarak render'a verilir.

Bu modül bilinçli olarak raylib'den bağımsızdır ve sunucu tarafında da
import edilebilir.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

EPSILON = 1e-5
COPLANAR, FRONT, BACK, SPANNING = 0, 1, 2, 3


# --------------------------------------------------------------------------- vektör
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _length(a):
    return math.sqrt(_dot(a, a))


def _normalize(a):
    ln = _length(a)
    if ln < 1e-12:
        return (0.0, 0.0, 0.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


# --------------------------------------------------------------------------- düzlem
class Plane:
    __slots__ = ("normal", "w")

    def __init__(self, normal, w):
        self.normal = normal
        self.w = float(w)

    @classmethod
    def from_points(cls, a, b, c):
        n = _normalize(_cross(_sub(b, a), _sub(c, a)))
        return cls(n, _dot(n, a))

    def clone(self):
        return Plane(self.normal, self.w)

    def flip(self):
        self.normal = (-self.normal[0], -self.normal[1], -self.normal[2])
        self.w = -self.w

    def split_polygon(self, polygon, coplanar_front, coplanar_back, front, back):
        types = []
        polygon_type = 0
        for v in polygon.vertices:
            t = _dot(self.normal, v) - self.w
            if t < -EPSILON:
                typ = BACK
            elif t > EPSILON:
                typ = FRONT
            else:
                typ = COPLANAR
            polygon_type |= typ
            types.append(typ)
        if polygon_type == COPLANAR:
            if _dot(self.normal, polygon.plane.normal) > 0:
                coplanar_front.append(polygon)
            else:
                coplanar_back.append(polygon)
        elif polygon_type == FRONT:
            front.append(polygon)
        elif polygon_type == BACK:
            back.append(polygon)
        else:
            f, b = [], []
            n = len(polygon.vertices)
            for i in range(n):
                j = (i + 1) % n
                ti, tj = types[i], types[j]
                vi, vj = polygon.vertices[i], polygon.vertices[j]
                if ti != BACK:
                    f.append(vi)
                if ti != FRONT:
                    b.append(vi)
                if (ti | tj) == SPANNING:
                    denom = _dot(self.normal, _sub(vj, vi))
                    if abs(denom) > 1e-12:
                        t = (self.w - _dot(self.normal, vi)) / denom
                        v = _lerp(vi, vj, t)
                        f.append(v)
                        b.append(v)
            if len(f) >= 3:
                front.append(Polygon(f, polygon.plane.clone(), polygon.color))
            if len(b) >= 3:
                back.append(Polygon(b, polygon.plane.clone(), polygon.color))


# --------------------------------------------------------------------------- poligon
def _newell_plane(vertices):
    nx = ny = nz = 0.0
    n = len(vertices)
    for i in range(n):
        x0, y0, z0 = vertices[i]
        x1, y1, z1 = vertices[(i + 1) % n]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    normal = _normalize((nx, ny, nz))
    cx = sum(v[0] for v in vertices) / n
    cy = sum(v[1] for v in vertices) / n
    cz = sum(v[2] for v in vertices) / n
    return Plane(normal, _dot(normal, (cx, cy, cz)))


def _clean_vertices(vertices):
    out = []
    for v in vertices:
        if not out or _length(_sub(v, out[-1])) > 1e-7:
            out.append((float(v[0]), float(v[1]), float(v[2])))
    if len(out) > 1 and _length(_sub(out[0], out[-1])) <= 1e-7:
        out.pop()
    return out


class Polygon:
    __slots__ = ("vertices", "plane", "color")

    def __init__(self, vertices, plane=None, color=None):
        self.vertices = _clean_vertices(vertices)
        self.plane = plane if plane is not None else _newell_plane(self.vertices)
        self.color = color

    def clone(self):
        return Polygon(list(self.vertices), self.plane.clone(), self.color)

    def flip(self):
        self.vertices.reverse()
        self.plane.flip()


# --------------------------------------------------------------------------- BSP düğümü
class Node:
    __slots__ = ("plane", "front", "back", "polygons")

    def __init__(self):
        self.plane = None
        self.front = None
        self.back = None
        self.polygons = []

    def clone(self):
        node = Node()
        node.plane = self.plane.clone() if self.plane is not None else None
        node.front = self.front.clone() if self.front is not None else None
        node.back = self.back.clone() if self.back is not None else None
        node.polygons = [p.clone() for p in self.polygons]
        return node

    def invert(self):
        for p in self.polygons:
            p.flip()
        if self.plane is not None:
            self.plane.flip()
        if self.front is not None:
            self.front.invert()
        if self.back is not None:
            self.back.invert()
        self.front, self.back = self.back, self.front

    def clip_polygons(self, polygons):
        if self.plane is None:
            return list(polygons)
        front, back = [], []
        for p in polygons:
            self.plane.split_polygon(p, front, back, front, back)
        if self.front is not None:
            front = self.front.clip_polygons(front)
        if self.back is not None:
            back = self.back.clip_polygons(back)
        else:
            back = []
        return front + back

    def clip_to(self, bsp):
        self.polygons = bsp.clip_polygons(self.polygons)
        if self.front is not None:
            self.front.clip_to(bsp)
        if self.back is not None:
            self.back.clip_to(bsp)

    def all_polygons(self):
        out = list(self.polygons)
        if self.front is not None:
            out.extend(self.front.all_polygons())
        if self.back is not None:
            out.extend(self.back.all_polygons())
        return out

    def build(self, polygons):
        if not polygons:
            return
        if self.plane is None:
            self.plane = polygons[0].plane.clone()
        front, back = [], []
        for p in polygons:
            self.plane.split_polygon(p, self.polygons, self.polygons, front, back)
        if front:
            if self.front is None:
                self.front = Node()
            self.front.build(front)
        if back:
            if self.back is None:
                self.back = Node()
            self.back.build(back)


# --------------------------------------------------------------------------- CSG nesnesi
class CSG:
    __slots__ = ("polygons",)

    def __init__(self, polygons: Iterable[Polygon] | None = None):
        self.polygons = list(polygons) if polygons else []

    def clone(self):
        return CSG([p.clone() for p in self.polygons])

    def to_polygons(self):
        return list(self.polygons)

    def triangles(self):
        """[(a, b, c, color), ...] üçgen listesi döndürür."""
        out = []
        for p in self.polygons:
            vs = p.vertices
            if len(vs) < 3:
                continue
            a = vs[0]
            for i in range(1, len(vs) - 1):
                b, c = vs[i], vs[i + 1]
                if _length(_cross(_sub(b, a), _sub(c, a))) > 1e-10:
                    out.append((a, b, c, p.color))
        return out

    # ------------------------------------------------------------ dönüşümler
    def transform(self, pos=(0.0, 0.0, 0.0), rot_deg=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
        sx, sy, sz = scale
        rx, ry, rz = (math.radians(float(a)) for a in rot_deg)
        cx, sxx = math.cos(rx), math.sin(rx)
        cy, syy = math.cos(ry), math.sin(ry)
        cz, szz = math.cos(rz), math.sin(rz)
        px, py, pz = pos
        new_polys = []
        for p in self.polygons:
            verts = []
            for (x, y, z) in p.vertices:
                x, y, z = x * sx, y * sy, z * sz
                # X ekseni
                y, z = y * cx - z * sxx, y * sxx + z * cx
                # Y ekseni
                x, z = x * cy + z * syy, -x * syy + z * cy
                # Z ekseni
                x, y = x * cz - y * szz, x * szz + y * cz
                verts.append((x + px, y + py, z + pz))
            if len(verts) >= 3:
                np = Polygon(verts, None, p.color)
                if _length(np.plane.normal) > 0.5:
                    new_polys.append(np)
        self.polygons = new_polys
        return self

    # ------------------------------------------------------------ boolean işlemler
    @staticmethod
    def _node(csg: "CSG") -> Node:
        node = Node()
        node.build([p.clone() for p in csg.polygons])
        return node

    @staticmethod
    def union(a: "CSG", b: "CSG") -> "CSG":
        if not a.polygons:
            return b.clone()
        if not b.polygons:
            return a.clone()
        na, nb = CSG._node(a), CSG._node(b)
        na.clip_to(nb)
        nb.clip_to(na)
        nb.invert()
        nb.clip_to(na)
        nb.invert()
        na.build(nb.all_polygons())
        return CSG(na.all_polygons())

    @staticmethod
    def subtract(a: "CSG", b: "CSG") -> "CSG":
        if not a.polygons or not b.polygons:
            return a.clone()
        na, nb = CSG._node(a), CSG._node(b)
        na.invert()
        na.clip_to(nb)
        nb.clip_to(na)
        nb.invert()
        nb.clip_to(na)
        nb.invert()
        na.build(nb.all_polygons())
        na.invert()
        return CSG(na.all_polygons())

    @staticmethod
    def intersect(a: "CSG", b: "CSG") -> "CSG":
        if not a.polygons or not b.polygons:
            return CSG()
        na, nb = CSG._node(a), CSG._node(b)
        na.invert()
        nb.clip_to(na)
        nb.invert()
        na.clip_to(nb)
        nb.clip_to(na)
        na.build(nb.all_polygons())
        na.invert()
        return CSG(na.all_polygons())


# --------------------------------------------------------------------------- temel şekiller
def box(size=(1.0, 1.0, 1.0), pos=(0.0, 0.0, 0.0), color=None) -> CSG:
    """Merkezi pos olan eksen hizalı kutu."""
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    x0, x1 = -hx, hx
    y0, y1 = -hy, hy
    z0, z1 = -hz, hz
    faces = [
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],  # +Z
        [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],  # -Z
        [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],  # +X
        [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],  # -X
        [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],  # +Y
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],  # -Y
    ]
    polys = [Polygon(f, None, color) for f in faces]
    csg = CSG(polys)
    if pos != (0.0, 0.0, 0.0):
        csg.transform(pos=pos)
    return csg


def cylinder(radius=1.0, height=1.0, segments=12, top_radius=None, pos=(0.0, 0.0, 0.0), color=None) -> CSG:
    """Y ekseni boyunca uzanan silindir/kesik koni (merkez pos)."""
    segments = max(3, int(segments))
    r1 = float(radius)
    r2 = float(radius if top_radius is None else top_radius)
    y0, y1 = -height / 2.0, height / 2.0
    rings0, rings1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        c, s = math.cos(a), math.sin(a)
        rings0.append((r1 * c, y0, r1 * s))
        rings1.append((r2 * c, y1, r2 * s))
    polys = []
    for i in range(segments):
        j = (i + 1) % segments
        p0, p1 = rings0[i], rings0[j]
        q0, q1 = rings1[i], rings1[j]
        if r2 <= 1e-7:
            polys.append(Polygon([p1, p0, (0.0, y1, 0.0)], None, color))
        elif r1 <= 1e-7:
            polys.append(Polygon([p1, (0.0, y0, 0.0), q0], None, color))
        else:
            polys.append(Polygon([p1, p0, q0, q1], None, color))
    if r1 > 1e-7:
        for i in range(segments):
            j = (i + 1) % segments
            polys.append(Polygon([(0.0, y0, 0.0), rings0[i], rings0[j]], None, color))
    if r2 > 1e-7:
        for i in range(segments):
            j = (i + 1) % segments
            polys.append(Polygon([(0.0, y1, 0.0), rings1[j], rings1[i]], None, color))
    csg = CSG(polys)
    if pos != (0.0, 0.0, 0.0):
        csg.transform(pos=pos)
    return csg


def sphere(radius=1.0, segments=12, stacks=6, pos=(0.0, 0.0, 0.0), color=None) -> CSG:
    """Enlem-boylam küresi; BSP için üçgen yüzeyli dışbükey yaklaşım."""
    segments = max(3, int(segments))
    stacks = max(2, int(stacks))
    r = float(radius)
    rings = []
    for s in range(1, stacks):
        phi = -math.pi / 2.0 + math.pi * s / stacks
        cp, sp = math.cos(phi), math.sin(phi)
        rings.append([(r * cp * math.cos(2 * math.pi * i / segments), r * sp,
                       r * cp * math.sin(2 * math.pi * i / segments)) for i in range(segments)])
    bottom = (0.0, -r, 0.0)
    top = (0.0, r, 0.0)
    tris = []
    first = rings[0]
    for i in range(segments):
        j = (i + 1) % segments
        tris.append((bottom, first[i], first[j]))
    for s in range(len(rings) - 1):
        a, b = rings[s], rings[s + 1]
        for i in range(segments):
            j = (i + 1) % segments
            tris.append((a[i], b[i], b[j]))
            tris.append((a[i], b[j], a[j]))
    last = rings[-1]
    for i in range(segments):
        j = (i + 1) % segments
        tris.append((last[i], top, last[j]))
    polys = [Polygon(list(t), None, color) for t in tris]
    csg = CSG(polys)
    if pos != (0.0, 0.0, 0.0):
        csg.transform(pos=pos)
    return csg


def wedge(size=(1.0, 1.0, 1.0), pos=(0.0, 0.0, 0.0), color=None) -> CSG:
    """Ön yüzü eğimli kama (çatı/rampa parçaları için)."""
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    b0, b1, b2, b3 = (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)
    t0, t1 = (-hx, hy, -hz), (hx, hy, -hz)
    faces = [
        [b1, b0, t0, t1],           # arka
        [b0, b1, b2, b3],           # taban
        [b3, b2, t1, t0],           # ön eğim
        [b2, b1, t1],               # sağ
        [b0, b3, t0],               # sol
    ]
    csg = CSG([Polygon(f, None, color) for f in faces])
    if pos != (0.0, 0.0, 0.0):
        csg.transform(pos=pos)
    return csg


def shape_from_spec(shape: dict, color=None) -> CSG:
    kind = str(shape.get("type", "box")).lower()
    pos = tuple(float(v) for v in shape.get("pos", (0.0, 0.0, 0.0)))
    rot = tuple(float(v) for v in shape.get("rot", (0.0, 0.0, 0.0)))
    scale = tuple(float(v) for v in shape.get("scale", (1.0, 1.0, 1.0)))
    if kind == "box":
        size = tuple(float(v) for v in shape.get("size", (1.0, 1.0, 1.0)))
        local = box(size=size, color=color)
    elif kind == "cylinder":
        local = cylinder(
            radius=float(shape.get("radius", 0.5)),
            height=float(shape.get("height", 1.0)),
            segments=int(shape.get("segments", 12)),
            top_radius=shape.get("top_radius"),
            color=color,
        )
    elif kind == "sphere":
        local = sphere(
            radius=float(shape.get("radius", 0.5)),
            segments=int(shape.get("segments", 12)),
            stacks=int(shape.get("stacks", 6)),
            color=color,
        )
    elif kind == "wedge":
        size = tuple(float(v) for v in shape.get("size", (1.0, 1.0, 1.0)))
        local = wedge(size=size, color=color)
    else:
        raise ValueError(f"Bilinmeyen PSM şekli: {kind!r}")
    if scale != (1.0, 1.0, 1.0) or rot != (0.0, 0.0, 0.0) or pos != (0.0, 0.0, 0.0):
        local.transform(pos=pos, rot_deg=rot, scale=scale)
    return local
