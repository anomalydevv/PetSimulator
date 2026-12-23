# -*- coding: utf-8 -*-
"""2B arayüz katmanı: fontlar, çizim yardımcıları, butonlar, metin girişleri.

Tüm arayüz 1280x720 sanal tuvalde tasarlanır; pencere boyutundan bağımsız
olarak ölçeklenir ve ortalanır.
"""
from __future__ import annotations

import math
import os
from pathlib import Path

import pyray as rl
from pyray import ffi

BASE_W = 1280.0
BASE_H = 720.0

# --------------------------------------------------------------------------- renk paleti
def c(rgb, a=None):
    """(r,g,b) veya (r,g,b,a) tonundan rl.Color üretir; 4. bileşen alfa sayılır."""
    alpha = rgb[3] if len(rgb) >= 4 and a is None else (255 if a is None else a)
    return rl.Color(max(0, min(255, int(rgb[0]))), max(0, min(255, int(rgb[1]))),
                    max(0, min(255, int(rgb[2]))), max(0, min(255, int(alpha))))


INK = c((17, 20, 26))
INK_SOFT = c((26, 30, 38))
PANEL = c((25, 29, 37, 238))
PANEL_SOLID = c((27, 31, 39, 255))
PANEL_LIGHT = c((38, 43, 54, 240))
LINE = c((255, 255, 255, 26))
LINE_STRONG = c((255, 255, 255, 54))
CREAM = c((247, 240, 226))
CREAM_DIM = c((199, 190, 174))
MUTED = c((148, 140, 128))
GOLD = c((255, 196, 64))
GOLD_BRIGHT = c((255, 224, 128))
GOLD_DEEP = c((203, 134, 34))
GOLD_INK = c((48, 32, 8))
CORAL = c((228, 96, 74))
CORAL_DARK = c((128, 44, 38))
TEAL = c((48, 146, 138))
TEAL_DARK = c((26, 88, 86))
BLUE = c((88, 136, 196))
GREEN = c((104, 176, 108))
PINK = c((226, 120, 134))
SHADOW = c((0, 0, 0, 110))

# --------------------------------------------------------------------------- fontlar
_TURKISH_EXTRA = (
    list(range(0x2010, 0x2028)) + list(range(0x2190, 0x2194)) + [0x25A0, 0x25AA, 0x25B8, 0x25CF, 0x25CB]
    + [0x2605, 0x2606, 0x2713, 0x2715, 0x20BA, 0x2665, 0x2666, 0x2663]
)
_CODEPOINTS = sorted(set(list(range(32, 127)) + list(range(160, 384)) + _TURKISH_EXTRA))
_keepalive = []


class _UI:
    def __init__(self):
        self.fonts = {}
        self.ready = False
        self.active_field: str | None = None
        self.click_consumed = False
        self._pressed = False
        self._down = False
        self.ox = 0.0
        self.oy = 0.0
        self.s = 1.0
        self.vw = BASE_W
        self.vh = BASE_H
        self.mx = 0.0
        self.my = 0.0
        self.screen_mx = 0.0
        self.screen_my = 0.0


UI = _UI()


def _font_file(names, fallback=None):
    windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for n in names:
        p = windir / n
        if p.exists():
            return str(p)
    return str(fallback) if fallback else None


def init():
    """Fontları yükler (Türkçe karakterler dahil)."""
    if UI.ready:
        return
    picks = {
        "body": (["segoeui.ttf", "arial.ttf"], 36),
        "bold": (["segoeuib.ttf", "arialbd.ttf"], 36),
        "title": (["bahnschrift.ttf", "seguibl.ttf", "arialbd.ttf"], 96),
        "mono": (["consola.ttf", "cour.ttf"], 28),
    }
    cps_buf = ffi.new(f"int[{len(_CODEPOINTS)}]", _CODEPOINTS)
    _keepalive.append(cps_buf)
    # pyray sarmalayıcısı dizi cdata'sını otomatik olarak int(*)[N]'e çeviriyor;
    # load_font_ex int* beklediği için açıkça işaretçiye dönüştürülür.
    cps = ffi.cast("int *", ffi.addressof(cps_buf, 0))
    for key, (names, base_size) in picks.items():
        path = _font_file(names)
        font = None
        if path:
            try:
                font = rl.load_font_ex(path, base_size, cps, len(_CODEPOINTS))
                if font.texture.id == 0 or font.glyphCount < 50:
                    font = None
            except Exception:
                font = None
        if font is None:
            try:
                font = rl.load_font_ex(_font_file(["segoeui.ttf", "arial.ttf"]), base_size, cps, len(_CODEPOINTS))
            except Exception:
                font = rl.get_font_default()
        if key == "title":
            # Başlık fontu yoksa kalın gövde fontuna düş
            if font.texture.id == 0:
                font = UI.fonts.get("bold") or rl.get_font_default()
        UI.fonts[key] = font
    UI.ready = True


def begin_frame():
    """Her karede çağrılır: sanal tuval ölçeğini ve fare konumunu günceller."""
    w = max(1, rl.get_screen_width())
    h = max(1, rl.get_screen_height())
    s = min(w / BASE_W, h / BASE_H)
    UI.s = s
    UI.vw = w / s
    UI.vh = h / s
    UI.ox = (w - BASE_W * s) / 2.0
    UI.oy = (h - BASE_H * s) / 2.0
    mp = rl.get_mouse_position()
    UI.screen_mx, UI.screen_my = float(mp.x), float(mp.y)
    UI.mx = (UI.screen_mx - UI.ox) / s
    UI.my = (UI.screen_my - UI.oy) / s
    UI.click_consumed = False
    UI._pressed = bool(rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT))
    UI._down = bool(rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT))


def is_typing() -> bool:
    return UI.active_field is not None


def clear_focus():
    UI.active_field = None


def to_virtual(px, py):
    return ((px - UI.ox) / UI.s, (py - UI.oy) / UI.s)


def _rect(x, y, w, h):
    return rl.Rectangle(UI.ox + x * UI.s, UI.oy + y * UI.s, w * UI.s, h * UI.s)


def hover(x, y, w, h) -> bool:
    return x <= UI.mx <= x + w and y <= UI.my <= y + h


def mouse_wheel() -> float:
    return float(rl.get_mouse_wheel_move())


# --------------------------------------------------------------------------- şekiller
def rect(x, y, w, h, color):
    if w <= 0 or h <= 0:
        return
    rl.draw_rectangle_rec(_rect(x, y, w, h), color)


def rect_outline(x, y, w, h, color, thickness=1.0):
    if w <= 0 or h <= 0:
        return
    rl.draw_rectangle_lines_ex(_rect(x, y, w, h), max(1.0, thickness * UI.s), color)


def panel(x, y, w, h, fill=PANEL, border=None, radius=14.0, shadow=False, line=1.2):
    if w <= 0 or h <= 0:
        return
    r = min(0.5, max(0.0, radius / max(1.0, min(w, h))))
    if shadow:
        rl.draw_rectangle_rounded(_rect(x + 2, y + 6, w, h), r, 10, c((0, 0, 0), 80))
    rl.draw_rectangle_rounded(_rect(x, y, w, h), r, 10, fill)
    if border is not None:
        rl.draw_rectangle_rounded_lines_ex(_rect(x, y, w, h), r, 10, max(1.0, line * UI.s), border)


def line(x1, y1, x2, y2, color, thickness=1.0):
    rl.draw_line_ex(rl.Vector2(UI.ox + x1 * UI.s, UI.oy + y1 * UI.s),
                    rl.Vector2(UI.ox + x2 * UI.s, UI.oy + y2 * UI.s),
                    max(1.0, thickness * UI.s), color)


def gradient_h(x, y, w, h, left, right):
    rl.draw_rectangle_gradient_h(int(UI.ox + x * UI.s), int(UI.oy + y * UI.s),
                                 int(w * UI.s), int(h * UI.s), left, right)


def scrim(alpha=150, color=(10, 13, 18)):
    rl.draw_rectangle(int(UI.ox), int(UI.oy), int(BASE_W * UI.s), int(BASE_H * UI.s), c(color, alpha))


# --------------------------------------------------------------------------- metin
def _f(key):
    return UI.fonts.get(key) or UI.fonts.get("body") or rl.get_font_default()


def measure(text, size, font="body", spacing=0.0):
    m = rl.measure_text_ex(_f(font), str(text), size * UI.s, spacing * UI.s)
    return m.x / UI.s, m.y / UI.s


def text(txt, x, y, size, color=CREAM, font="body", spacing=0.0):
    rl.draw_text_ex(_f(font), str(txt), rl.Vector2(UI.ox + x * UI.s, UI.oy + y * UI.s),
                    size * UI.s, spacing * UI.s, color)


def text_center(txt, cx, y, size, color=CREAM, font="body", spacing=0.0):
    w, _ = measure(txt, size, font, spacing)
    text(txt, cx - w / 2.0, y, size, color, font, spacing)
    return w


def text_right(txt, rx, y, size, color=CREAM, font="body", spacing=0.0):
    w, _ = measure(txt, size, font, spacing)
    text(txt, rx - w, y, size, color, font, spacing)
    return w


def text_shadow(txt, x, y, size, color=CREAM, font="title", offset=2.0, shadow_color=None):
    text(txt, x + offset, y + offset, size, shadow_color or c((0, 0, 0), 120), font)
    text(txt, x, y, size, color, font)


def badge(label, x, y, fill, text_color, size=13, pad_x=9, pad_y=4, border=None):
    w, h = measure(label, size, "bold")
    bw, bh = w + pad_x * 2, h + pad_y * 2
    panel(x, y, bw, bh, fill=fill, border=border, radius=bh / 2.0, line=1.0)
    text(label, x + pad_x, y + pad_y - 1, size, text_color, "bold")
    return bw, bh


def wrap_text(txt, size, max_width, font="body", spacing=0.0):
    words = str(txt).split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if measure(trial, size, font, spacing)[0] <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [""]


def paragraph(txt, x, y, size, max_width, color=CREAM_DIM, font="body", line_h=None, align="left"):
    lh = line_h or size * 1.35
    for i, ln in enumerate(wrap_text(txt, size, max_width, font)):
        if align == "center":
            text_center(ln, x + max_width / 2.0, y + i * lh, size, color, font)
        else:
            text(ln, x, y + i * lh, size, color, font)
    return y + len(wrap_text(txt, size, max_width, font)) * lh


# --------------------------------------------------------------------------- ikonlar
def coin(cx, cy, r, dim=False):
    a = 255 if not dim else 150
    rl.draw_circle(int(UI.ox + cx * UI.s), int(UI.oy + cy * UI.s), (r + 2) * UI.s, c((92, 56, 12), a))
    rl.draw_circle(int(UI.ox + cx * UI.s), int(UI.oy + cy * UI.s), r * UI.s, c((236, 168, 40), a) if dim else GOLD)
    rl.draw_circle(int(UI.ox + (cx - r * 0.18) * UI.s), int(UI.oy + (cy - r * 0.22) * UI.s), r * 0.58 * UI.s,
                   c((255, 226, 128), 170 if not dim else 80))
    rl.draw_ring(rl.Vector2(UI.ox + cx * UI.s, UI.oy + cy * UI.s), (r * 0.58) * UI.s, (r * 0.72) * UI.s,
                 0, 360, 20, c((170, 108, 24), 210 if not dim else 100))


def cat_face(cx, cy, r, color, alpha=255, dark=None):
    """Basit vektörel kedi yüzü ikonu."""
    dark = dark or c((40, 30, 22), alpha)
    col = c((color[0], color[1], color[2]), alpha)
    # kulaklar
    rl.draw_triangle(rl.Vector2(UI.ox + (cx - r * 0.85) * UI.s, UI.oy + (cy - r * 0.35) * UI.s),
                     rl.Vector2(UI.ox + (cx - r * 0.68) * UI.s, UI.oy + (cy - r * 1.25) * UI.s),
                     rl.Vector2(UI.ox + (cx - r * 0.15) * UI.s, UI.oy + (cy - r * 0.82) * UI.s), col)
    rl.draw_triangle(rl.Vector2(UI.ox + (cx + r * 0.85) * UI.s, UI.oy + (cy - r * 0.35) * UI.s),
                     rl.Vector2(UI.ox + (cx + r * 0.68) * UI.s, UI.oy + (cy - r * 1.25) * UI.s),
                     rl.Vector2(UI.ox + (cx + r * 0.15) * UI.s, UI.oy + (cy - r * 0.82) * UI.s), col)
    rl.draw_circle(int(UI.ox + cx * UI.s), int(UI.oy + cy * UI.s), r * UI.s, col)
    # gözler
    for sgn in (-1, 1):
        rl.draw_circle(int(UI.ox + (cx + sgn * r * 0.36) * UI.s), int(UI.oy + (cy - r * 0.08) * UI.s),
                       r * 0.12 * UI.s, dark)
    # burun
    rl.draw_circle(int(UI.ox + cx * UI.s), int(UI.oy + (cy + r * 0.26) * UI.s), r * 0.10 * UI.s, c((226, 122, 118), alpha))


def pet_icon(cx, cy, r, palette, species="cat", alpha=255):
    """3B pet modelinin görünümünü yansıtan vektörel mini ikon (tavşan/tilki/kedi)."""
    sp = str(species or "cat")
    scale_a = max(0.0, min(1.0, float(alpha) / 255.0))

    def col(key, default, a=255):
        rgb = palette.get(key, default) or default
        return rl.Color(int(rgb[0]), int(rgb[1]), int(rgb[2]), max(0, min(255, int(a * scale_a))))

    def X(v):
        return UI.ox + v * UI.s

    def Y(v):
        return UI.oy + v * UI.s

    def P(x, y):
        return rl.Vector2(X(x), Y(y))

    fur = col("fur", (224, 146, 64))
    fur_light = col("fur_light", (245, 188, 105))
    fur_dark = col("fur_dark", (166, 93, 38))
    inner = col("inner_ear", (240, 176, 180))
    eye = col("eye", (46, 36, 32))
    nose = col("nose", (219, 124, 112))
    white = col("white", (255, 250, 235))
    belly = col("belly", (252, 236, 206))
    glint = col("white", (255, 255, 255), 235)

    def circle(dx, dy, rr, color):
        rl.draw_circle(int(round(X(cx + dx * r))), int(round(Y(cy + dy * r))), max(0.6, rr * r * UI.s), color)

    def ellipse(dx, dy, rx, ry, color):
        rl.draw_ellipse(int(round(X(cx + dx * r))), int(round(Y(cy + dy * r))),
                        max(0.6, rx * r * UI.s), max(0.6, ry * r * UI.s), color)

    def tri(ax, ay, bx, by, dx, dy, color):
        rl.draw_triangle(P(cx + ax * r, cy + ay * r), P(cx + bx * r, cy + by * r),
                         P(cx + dx * r, cy + dy * r), color)

    def line(ax, ay, bx, by, thick, color):
        rl.draw_line_ex(P(cx + ax * r, cy + ay * r), P(cx + bx * r, cy + by * r),
                        max(1.0, thick * r * UI.s), color)

    if sp == "rabbit":
        # Uzun kulaklar
        for sgn in (-1, 1):
            ellipse(sgn * 0.42, -1.12, 0.27, 0.72, fur)
            ellipse(sgn * 0.42, -1.08, 0.13, 0.50, inner)
        ellipse(0, 0.08, 0.98, 0.90, fur)
        ellipse(0, -0.48, 0.36, 0.20, fur_light)
        ellipse(-0.52, 0.26, 0.30, 0.25, fur_light)
        ellipse(0.52, 0.26, 0.30, 0.25, fur_light)
        ellipse(0, 0.34, 0.46, 0.35, belly)
        ellipse(0, 0.15, 0.105, 0.078, nose)
        rl.draw_rectangle_rounded(rl.Rectangle(X(cx - 0.085 * r), Y(cy + 0.30 * r), 0.17 * r * UI.s, 0.17 * r * UI.s),
                                  0.3, 4, white)
        for sgn in (-1, 1):
            circle(sgn * 0.34, -0.02, 0.135, eye)
            circle(sgn * 0.31, -0.06, 0.048, glint)
            line(sgn * 0.42, 0.30, sgn * 0.95, 0.22, 0.035, col("white", (255, 250, 235), 190))
            line(sgn * 0.42, 0.36, sgn * 0.92, 0.42, 0.035, col("white", (255, 250, 235), 160))
    elif sp == "fox":
        # Sivri büyük kulaklar + koyu uçlar
        for sgn in (-1, 1):
            tri(sgn * 0.92, -0.18, sgn * 0.62, -1.28, sgn * 0.10, -0.62, fur)
            tri(sgn * 0.655, -0.98, sgn * 0.60, -1.28, sgn * 0.42, -1.00, fur_dark)
            tri(sgn * 0.78, -0.32, sgn * 0.62, -0.98, sgn * 0.28, -0.60, inner)
        circle(0, 0.02, 1.0, fur)
        ellipse(-0.48, 0.30, 0.46, 0.33, white)
        ellipse(0.48, 0.30, 0.46, 0.33, white)
        ellipse(0, 0.28, 0.36, 0.42, fur_light)
        ellipse(0, 0.34, 0.14, 0.10, nose)
        for sgn in (-1, 1):
            ellipse(sgn * 0.36, -0.22, 0.20, 0.08, fur_dark)
            circle(sgn * 0.34, -0.03, 0.145, eye)
            circle(sgn * 0.305, -0.075, 0.050, glint)
    elif sp == "monkey":
        for sgn in (-1, 1):
            circle(sgn * 0.92, 0.02, 0.34, fur)
            circle(sgn * 0.94, 0.02, 0.20, inner)
        circle(0, 0.04, 1.0, fur)
        ellipse(0, 0.10, 0.74, 0.74, col("belly", (236, 192, 150)))
        for sgn in (-1, 1):
            ellipse(sgn * 0.30, -0.44, 0.18, 0.07, fur_dark)
        ellipse(0, 0.38, 0.42, 0.30, col("belly", (236, 192, 150)))
        ellipse(0, 0.20, 0.11, 0.085, nose)
        line(-0.24, 0.48, 0.24, 0.48, 0.03, col("mouth", (110, 60, 48)))
        for sgn in (-1, 1):
            circle(sgn * 0.28, -0.02, 0.145, eye)
            circle(sgn * 0.25, -0.06, 0.05, glint)
    elif sp == "tiger":
        for sgn in (-1, 1):
            circle(sgn * 0.68, -0.82, 0.30, fur)
            circle(sgn * 0.68, -0.80, 0.17, inner)
        circle(0, 0.04, 1.0, fur)
        for dx, hh in ((0.0, 0.24), (-0.24, 0.19), (0.24, 0.19)):
            ellipse(dx, -0.56, 0.065, hh, fur_dark)
        ellipse(-0.50, 0.24, 0.36, 0.28, white)
        ellipse(0.50, 0.24, 0.36, 0.28, white)
        for sgn in (-1, 1):
            ellipse(sgn * 0.78, 0.08, 0.16, 0.055, fur_dark)
            ellipse(sgn * 0.80, 0.24, 0.14, 0.05, fur_dark)
        ellipse(0, 0.32, 0.46, 0.32, white)
        ellipse(0, 0.20, 0.125, 0.09, nose)
        line(0, 0.27, 0, 0.40, 0.035, fur_dark)
        for sgn in (-1, 1):
            circle(sgn * 0.30, -0.04, 0.145, eye)
            circle(sgn * 0.265, -0.085, 0.05, glint)
    elif sp == "lion":
        circle(0, 0.06, 1.30, col("mane", (146, 80, 28)))
        circle(0, 0.06, 1.10, col("mane_light", (196, 120, 42)))
        for sgn in (-1, 1):
            circle(sgn * 0.60, -0.62, 0.23, fur)
            circle(sgn * 0.60, -0.62, 0.12, inner)
        circle(0, 0.06, 0.88, fur)
        ellipse(0, 0.36, 0.42, 0.30, belly)
        ellipse(0, 0.20, 0.125, 0.09, nose)
        line(0, 0.27, 0, 0.40, 0.035, fur_dark)
        for sgn in (-1, 1):
            ellipse(sgn * 0.28, -0.22, 0.16, 0.055, fur_dark)
            circle(sgn * 0.28, -0.02, 0.135, eye)
            circle(sgn * 0.245, -0.06, 0.048, glint)
    elif sp == "dino":
        spike = col("spike", (246, 196, 72))
        tri(-0.30, -0.55, 0.0, -1.28, 0.30, -0.55, spike)
        tri(-0.78, -0.18, -0.62, -0.82, -0.28, -0.46, spike)
        tri(0.78, -0.18, 0.62, -0.82, 0.28, -0.46, spike)
        circle(0, 0.06, 0.95, fur)
        ellipse(0, 0.42, 0.66, 0.44, fur)
        ellipse(0, 0.58, 0.46, 0.20, belly)
        for sgn in (-1, 1):
            circle(sgn * 0.16, 0.36, 0.055, nose)
        line(-0.42, 0.46, 0.42, 0.46, 0.04, fur_dark)
        for dx in (-0.24, 0.0, 0.24):
            tri(dx - 0.09, 0.46, dx + 0.09, 0.46, dx, 0.34, white)
        for sgn in (-1, 1):
            circle(sgn * 0.36, -0.08, 0.165, eye)
            ellipse(sgn * 0.36, -0.08, 0.045, 0.12, fur_dark)
            circle(sgn * 0.315, -0.14, 0.045, glint)
    elif sp == "roach":
        for sgn in (-1, 1):
            line(sgn * 0.30, -0.55, sgn * 0.92, -1.38, 0.07, fur_dark)
            line(sgn * 0.82, 0.34, sgn * 1.42, 0.62, 0.07, col("leg", (86, 54, 34)))
            line(sgn * 0.82, 0.10, sgn * 1.46, 0.10, 0.07, col("leg", (86, 54, 34)))
            line(sgn * 0.82, -0.14, sgn * 1.42, -0.42, 0.07, col("leg", (86, 54, 34)))
        ellipse(0, 0.10, 1.0, 1.16, fur)
        ellipse(0, 0.02, 0.80, 0.86, fur_light)
        ellipse(0, -0.12, 0.12, 0.88, fur_dark)
        ellipse(0, 0.00, 0.55, 0.50, fur)
        for sgn in (-1, 1):
            circle(sgn * 0.32, -0.16, 0.15, eye)
            circle(sgn * 0.28, -0.21, 0.05, glint)
        line(-0.16, 0.36, 0.16, 0.36, 0.05, fur_dark)
    elif sp == "centipede":
        for sgn in (-1, 1):
            line(sgn * 0.26, -0.62, sgn * 0.92, -1.42, 0.065, fur_dark)
            line(sgn * 0.72, -0.12, sgn * 1.28, -0.30, 0.075, col("leg", (238, 192, 98)))
            line(sgn * 0.74, 0.14, sgn * 1.32, 0.14, 0.075, col("leg", (238, 192, 98)))
            line(sgn * 0.68, 0.40, sgn * 1.20, 0.62, 0.075, col("leg", (238, 192, 98)))
        for k in range(3):
            ellipse(0, 0.94 + k * 0.30, 0.66 - k * 0.10, 0.26, fur_light if k % 2 == 0 else fur)
        circle(0, -0.02, 0.92, fur)
        for sgn in (-1, 1):
            circle(sgn * 0.34, -0.12, 0.15, eye)
            circle(sgn * 0.30, -0.17, 0.05, glint)
            tri(sgn * 0.14, 0.40, sgn * 0.30, 0.42, sgn * 0.18, 0.82, white)
    elif sp == "scorpion":
        glow = col("glow", (255, 144, 68))
        # kıvrık kuyruk ve zehir ucu
        ellipse(0, -1.12, 0.24, 0.34, fur)
        ellipse(0, -1.42, 0.17, 0.24, fur_light)
        tri(-0.14, -1.52, 0.14, -1.52, 0.0, -1.94, glow)
        for sgn in (-1, 1):
            line(sgn * 0.55, 0.42, sgn * 1.34, 0.74, 0.12, fur_dark)
        circle(-0.82, 0.62, 0.46, fur_light)
        circle(0.82, 0.62, 0.46, fur_light)
        tri(-1.16, 0.46, -0.88, 0.32, -0.86, 0.78, fur)
        tri(1.16, 0.46, 0.88, 0.32, 0.86, 0.78, fur)
        circle(0, 0.02, 0.95, fur)
        ellipse(0, 0.24, 0.62, 0.42, fur_light)
        for sgn in (-1, 1):
            circle(sgn * 0.30, -0.08, 0.15, eye)
            ellipse(sgn * 0.30, -0.08, 0.045, 0.11, fur_dark)
            circle(sgn * 0.26, -0.14, 0.045, glow)
    elif sp == "sandworm":
        mouth = col("mouth", (142, 62, 62))
        glow = col("glow", (255, 214, 130))
        circle(0, 0.04, 1.06, fur)
        circle(0, 0.04, 0.86, fur_light)
        ellipse(0, 0.06, 0.66, 0.66, mouth)
        ellipse(0, 0.08, 0.40, 0.40, fur_dark)
        ellipse(0, 0.10, 0.20, 0.22, mouth)
        for k in range(8):
            ang = k * (2 * math.pi / 8) + 0.2
            cx_, cy_ = math.cos(ang) * 0.54, 0.06 + math.sin(ang) * 0.54
            tri(cx_ - 0.11, cy_ - 0.05, cx_ + 0.11, cy_ - 0.05, cx_ * 0.82, cy_ * 0.82 + 0.0, white)
        for sgn in (-1, 1):
            circle(sgn * 0.78, -0.60, 0.14, eye)
            circle(sgn * 0.73, -0.64, 0.055, glow)
    elif sp == "parrot":
        red = col("red", (228, 74, 62))
        blue = col("blue", (72, 150, 220))
        beak = col("nose", (248, 190, 80))
        for k, cc in enumerate((red, blue, red)):
            ellipse(-0.34 + k * 0.34, -1.12 - (0.08 if k == 1 else 0), 0.17, 0.42, cc)
        circle(0, 0.05, 0.96, fur)
        ellipse(0, 0.20, 0.62, 0.52, belly)
        ellipse(0, 0.42, 0.30, 0.30, nose)
        tri(-0.28, 0.42, 0.28, 0.42, 0.0, 0.86, beak)
        line(0, 0.46, 0, 0.72, 0.05, col("nose", (248, 190, 80), 200))
        for sgn in (-1, 1):
            circle(sgn * 0.36, -0.06, 0.15, eye)
            circle(sgn * 0.31, -0.11, 0.052, glint)
            ellipse(sgn * 0.72, 0.26, 0.22, 0.15, red)
    elif sp == "gecko":
        spot = col("spot", (246, 150, 80))
        ellipse(-0.96, 0.46, 0.20, 0.30, fur_light)
        ellipse(0.96, 0.46, 0.20, 0.30, fur_light)
        for sgn in (-1, 1):
            ellipse(sgn * 0.78, -0.52, 0.20, 0.16, spot)
        ellipse(0, 0.08, 1.08, 0.92, fur)
        ellipse(0, 0.34, 0.66, 0.40, belly)
        for sgn in (-1, 1):
            ellipse(sgn * 0.44, -0.14, 0.30, 0.30, eye)
            ellipse(sgn * 0.44, -0.14, 0.075, 0.20, fur_dark)
            circle(sgn * 0.39, -0.22, 0.048, glint)
        line(-0.28, 0.42, 0.28, 0.42, 0.045, fur_dark)
        circle(-0.12, 0.28, 0.035, nose)
        circle(0.12, 0.28, 0.035, nose)
    elif sp == "anaconda":
        mouth = col("mouth", (140, 50, 56))
        spot = col("spot", (30, 42, 34))
        circle(-0.68, -0.58, 0.26, fur_light)
        circle(0.68, -0.58, 0.26, fur_light)
        ellipse(0, 0.06, 1.14, 0.86, fur)
        for dx in (-0.55, 0.0, 0.55):
            ellipse(dx, -0.48, 0.16, 0.13, spot)
        for sgn in (-1, 1):
            ellipse(sgn * 0.42, -0.08, 0.24, 0.20, eye)
            ellipse(sgn * 0.42, -0.08, 0.055, 0.15, spot)
            circle(sgn * 0.37, -0.16, 0.04, glint)
            circle(sgn * 0.18, 0.22, 0.035, nose)
        line(-0.42, 0.38, 0.42, 0.38, 0.045, mouth)
        line(0, 0.40, 0, 0.66, 0.07, mouth)
        line(0, 0.64, -0.15, 0.84, 0.06, mouth)
        line(0, 0.64, 0.15, 0.84, 0.06, mouth)
    elif sp == "dragon":
        spike = col("spike", (255, 196, 72))
        horn = col("horn", (255, 238, 196))
        fire = col("mouth", (255, 140, 50))
        # boynuzlar ve yan dikenler
        tri(-0.62, -0.40, -0.42, -1.34, -0.14, -0.62, horn)
        tri(0.62, -0.40, 0.42, -1.34, 0.14, -0.62, horn)
        tri(-0.90, 0.02, -1.42, -0.24, -0.72, -0.42, spike)
        tri(0.90, 0.02, 1.42, -0.24, 0.72, -0.42, spike)
        tri(-0.20, -0.72, 0.20, -0.72, 0.0, -1.18, spike)
        circle(0, 0.06, 1.0, fur)
        ellipse(0, 0.36, 0.64, 0.44, fur_light)
        ellipse(0, 0.62, 0.42, 0.20, belly)
        for sgn in (-1, 1):
            tri(sgn * 0.10, 0.58, sgn * 0.30, 0.58, sgn * 0.20, 0.82, white)
            ellipse(sgn * 0.38, -0.06, 0.26, 0.19, eye)
            ellipse(sgn * 0.38, -0.06, 0.06, 0.15, nose)
            circle(sgn * 0.33, -0.14, 0.045, glint)
            ellipse(sgn * 0.42, 0.14, 0.20, 0.07, fur_dark)
        ellipse(-0.10, 0.34, 0.055, 0.045, nose)
        ellipse(0.10, 0.34, 0.055, 0.045, nose)
        # ağızdan çıkan alev kıvılcımı
        tri(-0.10, 0.74, 0.10, 0.74, 0.0, 1.02, fire)
    elif sp == "penguin":
        wing = col("wing", (36, 52, 80))
        for sgn in (-1, 1):
            ellipse(sgn * 0.88, 0.10, 0.30, 0.62, wing)
        ellipse(0, 0.08, 0.96, 1.08, fur)
        ellipse(0, 0.34, 0.62, 0.76, belly)
        for sgn in (-1, 1):
            ellipse(sgn * 0.34, 1.06, 0.20, 0.10, nose)
            circle(sgn * 0.34, -0.34, 0.145, eye)
            circle(sgn * 0.295, -0.40, 0.048, glint)
        tri(-0.16, 0.16, 0.16, 0.16, 0.0, 0.44, nose)
        ellipse(-0.52, -0.46, 0.16, 0.12, belly)
        ellipse(0.52, -0.46, 0.16, 0.12, belly)
    elif sp == "seal":
        ellipse(-0.92, 0.52, 0.34, 0.22, fur_light)
        ellipse(0.92, 0.52, 0.34, 0.22, fur_light)
        ellipse(0, 0.14, 1.14, 0.86, fur)
        ellipse(-0.42, -0.30, 0.20, 0.14, fur_dark)
        ellipse(0.30, -0.44, 0.18, 0.13, fur_dark)
        ellipse(0, 0.38, 0.62, 0.38, belly)
        ellipse(0, 0.22, 0.14, 0.09, nose)
        for sgn in (-1, 1):
            circle(sgn * 0.36, -0.08, 0.15, eye)
            circle(sgn * 0.315, -0.14, 0.05, glint)
            line(sgn * 0.22, 0.34, sgn * 0.52, 0.42, 0.03, white)
            line(sgn * 0.22, 0.42, sgn * 0.48, 0.54, 0.03, white)
    elif sp == "walrus":
        tusk = col("tusk", (252, 246, 226))
        circle(0, 0.04, 1.02, fur)
        ellipse(0, 0.36, 0.66, 0.42, belly)
        tri(-0.30, 0.42, -0.12, 0.42, -0.20, 0.92, tusk)
        tri(0.12, 0.42, 0.30, 0.42, 0.20, 0.92, tusk)
        ellipse(0, 0.20, 0.20, 0.13, nose)
        for sgn in (-1, 1):
            circle(sgn * 0.38, -0.10, 0.15, eye)
            circle(sgn * 0.335, -0.16, 0.05, glint)
            circle(sgn * 0.18, 0.38, 0.04, fur_dark)
            circle(sgn * 0.05, 0.44, 0.04, fur_dark)
    elif sp == "snowowl":
        wing = col("wing", (200, 214, 230))
        for sgn in (-1, 1):
            tri(sgn * 0.55, -0.80, sgn * 0.92, -1.30, sgn * 0.30, -0.78, fur)
            ellipse(sgn * 0.82, 0.30, 0.24, 0.52, wing)
        circle(0, 0.04, 1.0, fur)
        ellipse(0, 0.06, 0.80, 0.82, belly)
        for dx, dy in ((-0.24, 0.44), (0.22, 0.52), (0.0, 0.62)):
            ellipse(dx, dy, 0.07, 0.10, fur_dark)
        for sgn in (-1, 1):
            ellipse(sgn * 0.34, -0.10, 0.21, 0.24, eye)
            circle(sgn * 0.34, -0.10, 0.085, fur_dark)
            circle(sgn * 0.30, -0.16, 0.035, white)
        tri(-0.11, 0.24, 0.11, 0.24, 0.0, 0.46, nose)
    elif sp == "polarbear":
        for sgn in (-1, 1):
            circle(sgn * 0.68, -0.80, 0.30, fur)
            circle(sgn * 0.68, -0.78, 0.16, inner)
        circle(0, 0.04, 1.0, fur)
        ellipse(0, 0.36, 0.52, 0.38, belly)
        ellipse(0, 0.18, 0.20, 0.13, nose)
        line(0, 0.28, 0, 0.42, 0.035, fur_dark)
        for sgn in (-1, 1):
            circle(sgn * 0.36, -0.06, 0.145, eye)
            circle(sgn * 0.315, -0.12, 0.05, glint)
            ellipse(sgn * 0.70, 0.62, 0.20, 0.13, fur_light)
    elif sp == "frostwyrm":
        spike = col("spike", (238, 250, 255))
        horn = col("horn", (230, 246, 255))
        frost = col("mouth", (170, 240, 255))
        tri(-0.62, -0.40, -0.42, -1.34, -0.14, -0.62, horn)
        tri(0.62, -0.40, 0.42, -1.34, 0.14, -0.62, horn)
        tri(-0.90, 0.02, -1.42, -0.24, -0.72, -0.42, spike)
        tri(0.90, 0.02, 1.42, -0.24, 0.72, -0.42, spike)
        tri(-0.20, -0.72, 0.20, -0.72, 0.0, -1.18, spike)
        circle(0, 0.06, 1.0, fur)
        ellipse(0, 0.36, 0.64, 0.44, fur_light)
        ellipse(0, 0.62, 0.42, 0.20, belly)
        for sgn in (-1, 1):
            tri(sgn * 0.10, 0.58, sgn * 0.30, 0.58, sgn * 0.20, 0.82, white)
            ellipse(sgn * 0.38, -0.06, 0.26, 0.19, eye)
            ellipse(sgn * 0.38, -0.06, 0.06, 0.15, nose)
            circle(sgn * 0.33, -0.14, 0.045, glint)
        tri(-0.10, 0.74, 0.10, 0.74, 0.0, 1.02, frost)
    elif sp == "python":
        spot = col("spot", (24, 60, 44))
        mouth = col("mouth", (214, 60, 80))
        circle(-0.68, -0.58, 0.26, fur_light)
        circle(0.68, -0.58, 0.26, fur_light)
        ellipse(0, 0.06, 1.14, 0.86, fur)
        for dx in (-0.55, 0.0, 0.55):
            ellipse(dx, -0.48, 0.16, 0.13, spot)
        for sgn in (-1, 1):
            ellipse(sgn * 0.42, -0.08, 0.24, 0.20, eye)
            ellipse(sgn * 0.42, -0.08, 0.055, 0.15, spot)
            circle(sgn * 0.37, -0.16, 0.04, glint)
            circle(sgn * 0.18, 0.22, 0.035, nose)
        line(-0.42, 0.38, 0.42, 0.38, 0.045, mouth)
        line(0, 0.40, 0, 0.66, 0.07, mouth)
        line(0, 0.64, -0.15, 0.84, 0.06, mouth)
        line(0, 0.64, 0.15, 0.84, 0.06, mouth)
    elif sp == "discord":
        horn = col("horn", (245, 248, 255))
        for sgn in (-1, 1):
            tri(sgn * 0.45, -0.75, sgn * 0.85, -1.25, sgn * 0.70, -0.55, horn)
            ellipse(sgn * 0.92, 0.05, 0.20, 0.30, fur_dark)
            ellipse(sgn * 0.36, -0.12, 0.26, 0.30, white)
            circle(sgn * 0.36, -0.12, 0.12, eye)
            circle(sgn * 0.32, -0.18, 0.04, glint)
        circle(0, 0.04, 1.0, fur)
        ellipse(0, 0.38, 0.62, 0.40, belly)
        for sgn in (-1, 1):
            circle(sgn * 0.16, 0.24, 0.045, nose)
        line(-0.30, 0.52, 0.30, 0.52, 0.05, col("nose", (40, 42, 80)))
    elif sp == "ddos":
        glow = col("fur_light", (96, 210, 255))
        spike = col("spike", (255, 64, 92))
        # anten
        line(0, -1.05, 0, -1.45, 0.05, glow)
        circle(0, -1.52, 0.13, spike)
        rl.draw_rectangle_rounded(rl.Rectangle(X(cx - 0.85 * r), Y(cy - 0.95 * r), 1.7 * r * UI.s, 1.75 * r * UI.s),
                                  0.18, 4, fur)
        rl.draw_rectangle_rounded(rl.Rectangle(X(cx - 0.62 * r), Y(cy - 0.72 * r), 1.24 * r * UI.s, 1.3 * r * UI.s),
                                  0.14, 4, col("belly", (14, 22, 40)))
        for sgn in (-1, 1):
            ellipse(sgn * 0.30, -0.22, 0.17, 0.22, eye)
            circle(sgn * 0.26, -0.29, 0.045, white)
            tri(sgn * 0.10, 0.38, sgn * 0.30, 0.38, sgn * 0.20, 0.62, white)
        line(-0.30, 0.38, 0.30, 0.38, 0.06, spike)
        line(-0.45, -0.05, 0.45, -0.05, 0.045, glow)
        for sgn in (-1, 1):
            line(sgn * 0.85, -0.10, sgn * 0.85, 0.35, 0.09, fur_dark)
            tri(sgn * 0.78, 0.35, sgn * 0.92, 0.35, sgn * 0.85, 0.58, spike)
    else:
        # Kedi: üçgen kulaklar, burun ve bıyıklar
        for sgn in (-1, 1):
            tri(sgn * 0.86, -0.30, sgn * 0.66, -1.28, sgn * 0.12, -0.80, fur)
            tri(sgn * 0.68, -0.48, sgn * 0.58, -1.02, sgn * 0.28, -0.72, inner)
        circle(0, 0.02, 1.0, fur)
        # Alın çizgileri
        for dx in (-0.20, 0.0, 0.20):
            ellipse(dx, -0.56, 0.055, 0.17, fur_dark)
        ellipse(0, 0.30, 0.50, 0.36, belly)
        circle(0, 0.14, 0.11, nose)
        for sgn in (-1, 1):
            circle(sgn * 0.34, -0.04, 0.14, eye)
            circle(sgn * 0.305, -0.085, 0.048, glint)
            line(sgn * 0.45, 0.28, sgn * 0.96, 0.20, 0.035, col("white", (255, 250, 235), 190))
            line(sgn * 0.45, 0.34, sgn * 0.94, 0.40, 0.035, col("white", (255, 250, 235), 150))


def keycap(x, y, label, size=14):
    w, h = measure(label, size, "bold")
    kw = max(28.0, w + 16.0)
    panel(x, y, kw, 26, fill=c((255, 255, 255, 22)), border=c((255, 255, 255, 60)), radius=7.0, line=1.0)
    text_center(label, x + kw / 2.0, y + 5.0, size, CREAM, "bold")
    return kw


# --------------------------------------------------------------------------- buton
def button(uid, x, y, w, h, label, variant="primary", enabled=True, font="bold", size=20, sublabel=None,
           radius=12.0):
    """Tıklanırsa True döner. Basit ama belirgin hover/pressed geri bildirimi verir."""
    is_hover = hover(x, y, w, h)
    pressed = is_hover and UI._down
    click = is_hover and UI._pressed
    fill = border = text_col = shadow_col = None
    if variant == "primary":
        fill, border, text_col = GOLD, c((255, 240, 190)), GOLD_INK
        shadow_col = c((120, 74, 14))
        if not enabled:
            fill, text_col, shadow_col = c((98, 86, 62)), c((60, 52, 38)), None
        elif pressed:
            fill, shadow_col = GOLD_DEEP, None
        elif is_hover:
            fill = GOLD_BRIGHT
    elif variant == "secondary":
        fill, border, text_col = c((33, 38, 47, 242)), c((255, 255, 255, 46)), CREAM
        if not enabled:
            fill, text_col, border = c((28, 31, 38, 200)), MUTED, c((255, 255, 255, 18))
        elif pressed:
            fill = c((48, 54, 66, 255))
        elif is_hover:
            fill, border = c((46, 52, 64, 250)), GOLD
    elif variant == "teal":
        fill, border, text_col = TEAL, c((150, 236, 224)), c((240, 255, 250))
        shadow_col = c((16, 62, 60))
        if not enabled:
            fill, text_col, shadow_col = c((50, 74, 74)), MUTED, None
        elif pressed:
            fill, shadow_col = TEAL_DARK, None
        elif is_hover:
            fill = c((62, 172, 162))
    elif variant == "danger":
        fill, border, text_col = c((122, 44, 38, 245)), c((255, 150, 132, 120)), c((255, 234, 226))
        if not enabled:
            fill, text_col = c((52, 42, 40, 200)), MUTED
        elif pressed:
            fill = c((92, 30, 28))
        elif is_hover:
            fill, border = c((182, 66, 54, 250)), c((255, 200, 180, 200))
    else:  # ghost
        fill, border, text_col = c((255, 255, 255, 0)), None, CREAM_DIM
        if is_hover and enabled:
            fill, text_col = c((255, 255, 255, 20)), CREAM
        if not enabled:
            text_col = c((140, 134, 124))
    if not enabled:
        is_hover = False
        click = False
    off = 2.0 if pressed else 0.0
    if shadow_col is not None and enabled:
        panel(x, y + 4.0, w, h, fill=shadow_col, radius=radius)
    panel(x, y + off, w, h, fill=fill, border=border, radius=radius, line=1.3)
    ty = y + off + (h - measure(label, size, font)[1]) / 2.0 - 1.0
    if sublabel:
        ty -= 8.0
        text_center(label, x + w / 2.0, ty, size, text_col, font)
        sub_col = c((text_col.r, text_col.g, text_col.b, 170)) if variant == "primary" and enabled else c((CREAM_DIM.r, CREAM_DIM.g, CREAM_DIM.b, 210))
        text_center(sublabel, x + w / 2.0, ty + size + 5.0, 12, sub_col, "body")
    else:
        text_center(label, x + w / 2.0, ty, size, text_col, font)
    if click:
        UI.click_consumed = True
        UI.active_field = None
        return True
    return False


# --------------------------------------------------------------------------- metin girişi
def text_input(uid, x, y, w, h, value, placeholder="", max_len=24, allow=None, size=20,
               prefix=None, hint=None):
    """(yeni_deger, enter_basildi) döndürür. Tıklanınca odaklanır."""
    is_hover = hover(x, y, w, h)
    active = UI.active_field == uid
    submitted = False
    if UI._pressed:
        if is_hover:
            UI.active_field = uid
            active = True
            UI.click_consumed = True
        elif active:
            UI.active_field = None
            active = False
    if active:
        while True:
            cp = rl.get_char_pressed()
            if cp <= 0:
                break
            ch = chr(cp)
            if cp < 32 or cp == 127:
                continue
            if allow is not None and not allow(ch):
                continue
            if len(value) < max_len:
                value += ch
        if rl.is_key_pressed(rl.KEY_BACKSPACE) and value:
            value = value[:-1]
        if rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_KP_ENTER):
            submitted = True
        UI.click_consumed = UI.click_consumed or True
    fill = c((14, 17, 22, 245)) if active else c((20, 24, 31, 235))
    border = GOLD if active else (LINE_STRONG if is_hover else c((255, 255, 255, 24)))
    panel(x, y, w, h, fill=fill, border=border, radius=10.0, line=1.4)
    tx = x + 14.0
    if prefix:
        pw, _ = measure(prefix, size, "body")
        text(prefix, tx, y + (h - measure(prefix, size, "body")[1]) / 2.0, size, MUTED, "body")
        tx += pw + 6.0
    inner_w = x + w - 14.0 - tx
    shown = value
    if value and measure(shown, size, "body")[0] > inner_w:
        while len(shown) > 1 and measure("…" + shown, size, "body")[0] > inner_w:
            shown = shown[1:]
        shown = "…" + shown
    ty = y + (h - measure("Ag", size, "body")[1]) / 2.0 - 1.0
    if shown:
        text(shown, tx, ty, size, CREAM, "body")
    elif placeholder and not active:
        text(placeholder, tx, ty, size, MUTED, "body")
    if active and math.sin(rl.get_time() * 6.0) > -0.2:
        cw = measure(shown, size, "body")[0] if shown else 0.0
        line(tx + cw + 2.0, y + h * 0.22, tx + cw + 2.0, y + h * 0.78, GOLD, 2.0)
    if hint:
        text(hint, x, y + h + 6.0, 12, MUTED, "body")
    return value, submitted


# --------------------------------------------------------------------------- ilerleme çubuğu
def progress_bar(x, y, w, h, frac, fill=GOLD, bg=c((255, 255, 255, 26))):
    frac = max(0.0, min(1.0, float(frac)))
    panel(x, y, w, h, fill=bg, radius=h / 2.0)
    if frac > 0.005:
        rl.draw_rectangle_rounded(_rect(x, y, max(h, w * frac), h), 0.5, 8, fill)


def toast_box(txt, cx, y, kind="info", max_width=560, left=None):
    """Üstte beliren bilgi kutusu; yükseklik döndürür. left verilirse kutu sola sabitlenir."""
    color = {"info": GOLD, "error": CORAL, "ok": TEAL, "warn": GOLD_DEEP}.get(kind, GOLD)
    lines = wrap_text(txt, 16, max_width - 44, "body")
    h = 20 + len(lines) * 22
    w = min(max_width, max(300, max(measure(ln, 16, "body")[0] for ln in lines) + 48))
    x = float(left) if left is not None else cx - w / 2.0
    panel(x, y, w, h, fill=c((22, 25, 32, 246)), border=c((color.r, color.g, color.b, 150)), radius=12, shadow=True,
          line=1.3)
    panel(x, y, 6, h, fill=color, radius=3)
    for i, ln in enumerate(lines):
        text(ln, x + 22, y + 10 + i * 22, 16, CREAM, "body")
    return h
