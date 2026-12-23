# -*- coding: utf-8 -*-
"""PetSimulator uygulama kabuğu: ana menü, dünya listesi, host/istemci başlatma."""
from __future__ import annotations

import math
import time

import pyray as rl

from config import (
    APP_NAME,
    APP_SUBTITLE,
    HNET_NAME,
    HNET_TCP_PORT,
    LOG_DIR,
    MIN_WINDOW_H,
    MIN_WINDOW_W,
    SCREENSHOT_DIR,
    WINDOW_H,
    WINDOW_W,
)
from game import layout, ui
from game.assets import GameAssets
from game.play import PlaySession, fmt_int, fmt_time, point_in_rect
from game.render_base import GameShader
from game.showcase import ShowcaseRenderer
from game.world_render import SKY_SHOWCASE, WorldRenderer, draw_sky
from game.world_store import Profile, WorldStore, sanitize_name, sanitize_world_name
from hnet.hydrogennet import LanDiscovery
from hnet.logging_system import get_log_lines, log, setup_logging
from net.client import GameClient
from net.server import GameServer

PLAYER_COLORS = [(224, 121, 61), (45, 142, 136), (201, 84, 107), (63, 120, 184)]


class App:
    def __init__(self):
        setup_logging()
        self.logger = setup_logging()
        log("INFO", f"{'=' * 18} {APP_NAME} başlatılıyor {'=' * 18}")
        rl.set_config_flags(rl.FLAG_WINDOW_RESIZABLE | rl.FLAG_MSAA_4X_HINT | rl.FLAG_VSYNC_HINT)
        rl.init_window(WINDOW_W, WINDOW_H, f"{APP_NAME} — {APP_SUBTITLE}")
        rl.set_exit_key(0)
        rl.set_target_fps(60)
        try:
            rl.set_window_min_size(MIN_WINDOW_W, MIN_WINDOW_H)
        except Exception:
            pass
        ui.init()
        self.shader = GameShader()
        t0 = time.time()
        self.assets = GameAssets(self.shader)
        self.renderer = WorldRenderer(self.shader, self.assets)
        self.showcase = ShowcaseRenderer(self.shader, self.assets, self.renderer)
        log("INFO", f"PSM modelleri ve CSG sahnesi yüklendi ({time.time() - t0:.2f} sn).")

        self.profile = Profile()
        self.name_edit = self.profile.name
        self._was_editing_name = False
        self.store = WorldStore()
        self.discovery = LanDiscovery()
        self.discovery.start()

        self.state = "menu"
        self.running = True
        self.play: PlaySession | None = None
        self.toast: dict | None = None
        self.logs_open = False
        self.help_open = False
        self._frame_t = 0.0

        # Dünya listesi ekranı durumu
        self.worlds: list[dict] = []
        self.create_open = False
        self.new_name = ""
        self.new_seed = ""
        self.create_error = ""
        self.delete_confirm: dict | None = None
        self.join_ip = self.profile.last_ip
        self.join_port = str(HNET_TCP_PORT)
        self.ws_scroll = 0.0
        self.lan_join_error = ""
        self._last_join_click = 0.0

        # Önizleme / test araçları için ekran geçiş kancası
        self._pending_capture = None

    # ------------------------------------------------------------- bildirim
    def set_toast(self, text, kind="info", ttl=4.0):
        if not text:
            return
        self.toast = {"text": str(text), "kind": kind, "age": 0.0, "ttl": float(ttl)}

    def _update_toast(self, dt):
        if self.toast is not None:
            self.toast["age"] += dt
            if self.toast["age"] >= self.toast["ttl"]:
                self.toast = None

    def _draw_toast(self):
        if self.toast is not None:
            age = self.toast["age"]
            y = 22.0 - (max(0.0, 1.0 - age / 0.18) * 10.0)
            ui.toast_box(self.toast["text"], 0.0, y, kind=self.toast["kind"], max_width=640.0, left=24.0)

    # ------------------------------------------------------------- isim / ekran geçişleri
    def _commit_name(self):
        clean = sanitize_name(self.name_edit, "Gezgin", 16)
        self.name_edit = clean
        if clean != self.profile.name:
            self.profile.set_name(clean)

    def enter_menu(self):
        ui.clear_focus()
        self._commit_name()
        self.state = "menu"
        self.help_open = False
        self.logs_open = False
        self.create_open = False
        self.delete_confirm = None

    def enter_worlds(self):
        ui.clear_focus()
        self._commit_name()
        self.state = "worlds"
        self.logs_open = False
        self.help_open = False
        self.refresh_worlds()
        self.create_open = False
        self.delete_confirm = None
        self.new_name = ""
        self.new_seed = ""
        self.create_error = ""
        self.lan_join_error = ""
        self.ws_scroll = 0.0
        self.join_ip = self.profile.last_ip or self.join_ip
        log("DEBUG", "Dünya listesi ekranı açıldı.")

    def refresh_worlds(self):
        self.worlds = self.store.list_worlds()
        if self.delete_confirm is not None:
            match = next((w for w in self.worlds if w["id"] == self.delete_confirm["id"]), None)
            self.delete_confirm = match

    # ------------------------------------------------------------- host / istemci
    def start_host(self, world_id: str) -> bool:
        self._commit_name()
        world = self.store.load_world(world_id)
        if world is None:
            self.set_toast("Dünya bulunamadı; liste yenilendi.", "error")
            self.refresh_worlds()
            return False
        server = None
        client = None
        try:
            server = GameServer(self.store, world_id, self.discovery, host_name=self.profile.name)
            server.start()
            client = GameClient(self.profile.name, self.profile.client_id)
            client.connect("127.0.0.1", server.port, timeout=2.0)
        except Exception as exc:
            log("ERROR", f"Host başlatılamadı ('{world.get('name')}'): {exc}")
            if client is not None:
                try:
                    client.close(send_bye=False)
                except Exception:
                    pass
            if server is not None:
                try:
                    server.stop()
                except Exception:
                    pass
            self.set_toast(f"Dünya açılamadı: {exc}", "error", 4.5)
            return False
        log("INFO", f"Host oturumu açıldı: '{world.get('name')}' | LAN adresi {self.discovery.ip}:{server.port}")
        self.state = "play"
        ui.clear_focus()
        self.play = PlaySession(self.profile, client, self.renderer, self.assets, self._on_play_exit,
                                server=server, is_host=True)
        return True

    def start_join(self, host_ip: str, port_text, world_name: str = "") -> bool:
        self._commit_name()
        host_ip = str(host_ip or "").strip()
        if ":" in host_ip and host_ip.count(":") == 1 and not str(port_text or "").strip().isdigit():
            host_part, port_part = host_ip.rsplit(":", 1)
            host_ip, port_text = host_part.strip(), port_part.strip()
        if not host_ip:
            self.lan_join_error = "Sunucu IP adresi boş olamaz."
            self.set_toast(self.lan_join_error, "error")
            return False
        try:
            port = int(str(port_text).strip())
        except (TypeError, ValueError):
            port = -1
        if not (1 <= port <= 65535):
            self.lan_join_error = "Geçerli bir TCP portu gir (1-65535)."
            self.set_toast(self.lan_join_error, "error")
            return False
        client = GameClient(self.profile.name, self.profile.client_id)
        try:
            client.connect(host_ip, port, timeout=2.0)
        except Exception as exc:
            log("WARNING", f"LAN bağlantısı kurulamadı ({host_ip}:{port}): {exc}")
            self.lan_join_error = f"{host_ip}:{port} adresine bağlanılamadı. Host'un açık ve aynı ağda olduğundan emin ol."
            self.set_toast(self.lan_join_error, "error", 5.0)
            return False
        self.lan_join_error = ""
        self.profile.set_last_ip(host_ip)
        self.join_ip = host_ip
        self.join_port = str(port)
        log("INFO", f"LAN dünyasına bağlanılıyor: '{world_name or '?'}' @ {host_ip}:{port}")
        self.state = "play"
        ui.clear_focus()
        self.play = PlaySession(self.profile, client, self.renderer, self.assets, self._on_play_exit,
                                server=None, is_host=False)
        return True

    def _on_play_exit(self, message=None, kind="info"):
        self.play = None
        self.enter_worlds()
        if message:
            self.set_toast(message, kind, 3.8)

    # ------------------------------------------------------------- güncelleme
    def update(self, dt: float):
        self._frame_t += dt
        self._update_toast(dt)
        if self._was_editing_name and ui.UI.active_field != "menu_name":
            self._commit_name()
        self._was_editing_name = ui.UI.active_field == "menu_name"

        if self.state == "play":
            if self.play is not None:
                self.play.update(dt)
                if self.play is None:
                    pass
            return
        if self.state == "menu":
            self._update_menu(dt)
        elif self.state == "worlds":
            self._update_worlds(dt)

    def _update_menu(self, dt):
        if self.logs_open:
            if rl.is_key_pressed(rl.KEY_ESCAPE) or rl.is_key_pressed(rl.KEY_F1):
                self.logs_open = False
            return
        if self.help_open:
            if rl.is_key_pressed(rl.KEY_ESCAPE):
                self.help_open = False
            elif rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
                mx, my = ui.UI.mx, ui.UI.my
                if not (286.0 <= mx <= 286.0 + 708.0 and 36.0 <= my <= 36.0 + 648.0):
                    self.help_open = False
            return
        if ui.is_typing() and rl.is_key_pressed(rl.KEY_ESCAPE):
            ui.clear_focus()
            return

    def _update_worlds(self, dt):
        if self.help_open:
            if rl.is_key_pressed(rl.KEY_ESCAPE):
                self.help_open = False
            elif rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
                mx, my = ui.UI.mx, ui.UI.my
                if not (286.0 <= mx <= 286.0 + 708.0 and 36.0 <= my <= 36.0 + 648.0):
                    self.help_open = False
            return
        if rl.is_key_pressed(rl.KEY_F1):
            self.logs_open = not self.logs_open
            if self.logs_open:
                self.create_open = False
                self.delete_confirm = None
                ui.clear_focus()
            return
        if self.logs_open:
            if rl.is_key_pressed(rl.KEY_ESCAPE):
                self.logs_open = False
            return
        esc = rl.is_key_pressed(rl.KEY_ESCAPE)
        if esc:
            if ui.is_typing():
                ui.clear_focus()
            elif self.create_open:
                self.create_open = False
            elif self.delete_confirm is not None:
                self.delete_confirm = None
            else:
                self.enter_menu()

    # ------------------------------------------------------------- ana döngü
    def run(self):
        try:
            while self.running and not rl.window_should_close():
                dt = rl.get_frame_time()
                self.tick(dt)
                self.render()
        finally:
            self.shutdown()

    def tick(self, dt: float):
        if rl.is_key_pressed(rl.KEY_F11):
            rl.toggle_fullscreen()
        ui.begin_frame()
        self.update(dt)

    def render(self):
        rl.begin_drawing()
        rl.clear_background(rl.BLACK)
        if self.state == "play" and self.play is not None:
            self.play.draw()
        else:
            t = rl.get_time()
            w, h = rl.get_screen_width(), rl.get_screen_height()
            draw_sky(w, h, SKY_SHOWCASE, sun_xy=(0.925, 0.10), clouds=True, t=t)
            self.showcase.draw(t)
            if self.logs_open:
                self._draw_logs()
            elif self.help_open:
                self._draw_help()
            elif self.state == "menu":
                self._draw_menu()
            else:
                self._draw_worlds()
            self._draw_toast()
        rl.end_drawing()

    def shutdown(self):
        log("INFO", f"{APP_NAME} kapatılıyor.")
        if self.play is not None:
            try:
                self.play._leave(None, "info")
            except Exception as exc:
                log("WARNING", f"Oynanış oturumu kapatılırken hata: {exc}")
            self.play = None
        try:
            self.discovery.stop()
        except Exception:
            pass
        try:
            rl.close_window()
        except Exception:
            pass
        log("INFO", f"{'=' * 18} {APP_NAME} kapandı {'=' * 18}")

    # ------------------------------------------------------------- ana menü çizimi
    def _draw_menu(self):
        # Sol tarafta okunabilirlik için koyu panel + dioramaya yumuşak geçiş
        ink = (11, 14, 20)
        ui.rect(0, 0, 580, 720, ui.c(ink))
        ui.gradient_h(580, 0, 270, 720, ui.c(ink), ui.c(ink, 0))

        # Başlık bloğu
        ui.text("HYDROGENNET İLE LAN'DA ÇOK OYUNCULU", 80.0, 80.0, 12.5, ui.GOLD, "bold", spacing=2.0)
        part1, part2 = "PET", "SIMULATOR"
        size = 86.0
        w1, _ = ui.measure(part1, size, "title")
        w2, _ = ui.measure(part2, size, "title")
        if w1 + w2 > 590.0:
            size *= 590.0 / (w1 + w2)
            w1, _ = ui.measure(part1, size, "title")
        ui.text_shadow(part1, 76.0, 108.0, size, ui.CREAM, "title", offset=4.0, shadow_color=ui.c((0, 0, 0), 150))
        ui.text_shadow(part2, 76.0 + w1 + 4.0, 108.0, size, ui.GOLD, "title", offset=4.0,
                       shadow_color=ui.c((0, 0, 0), 150))
        ui.text("ALTIN  MADENİ", 82.0, 196.0, 21.0, ui.CREAM_DIM, "bold", spacing=5.5)
        ui.line(82.0, 230.0, 430.0, 230.0, ui.c((255, 196, 64, 110)), 1.5)
        ui.paragraph("Kaya duvarların arasında altın kaz, tavşan ve tilkilerle tıklama gücünü artır, arkadaşlarınla aynı dünyada yumurta aç.",
                     82.0, 244.0, 14.5, 430.0, color=ui.CREAM_DIM, line_h=21.0)

        # Butonlar
        if ui.button("menu_worlds", 80.0, 316.0, 410.0, 70.0, "Dünya Listesi", variant="primary", size=24.0,
                     sublabel="Oyna  ·  Dünya oluştur  ·  Sil  ·  LAN'a ev sahipliği yap"):
            self.enter_worlds()
        if ui.button("menu_help", 80.0, 402.0, 199.0, 46.0, "Nasıl Oynanır?", variant="secondary", size=16.5):
            self.help_open = True
        if ui.button("menu_logs", 291.0, 402.0, 199.0, 46.0, "Sistem Günlüğü", variant="secondary", size=16.5):
            self.logs_open = True
        if ui.button("menu_quit", 80.0, 460.0, 128.0, 38.0, "Çıkış", variant="secondary", size=14.5, radius=10.0):
            self.running = False

        # Oyuncu adı
        ui.text("OYUNCU ADI", 82.0, 566.0, 12.0, ui.GOLD, "bold", spacing=1.8)
        new_val, submitted = ui.text_input("menu_name", 80.0, 588.0, 330.0, 48.0, self.name_edit,
                                           placeholder="Adını yaz...", max_len=16, size=20.0)
        self.name_edit = new_val
        ui.text("Bu isim yeni katıldığın dünyalarda kaydedilir; kayıtlı IP'lerde önceki ismin korunur.",
                82.0, 648.0, 11.5, ui.MUTED, "body")
        if submitted:
            self._commit_name()
            ui.clear_focus()

        # HydrogenNET durum kartı
        hosts = self.discovery.active_hosts()
        sx, sy, sw, sh = 952.0, 618.0, 304.0, 82.0
        ui.panel(sx, sy, sw, sh, fill=ui.c((19, 23, 30, 228)), border=ui.c((255, 255, 255, 36)), radius=16.0,
                 shadow=True, line=1.2)
        rl.draw_circle(int(ui.UI.ox + (sx + 24.0) * ui.UI.s), int(ui.UI.oy + (sy + 24.0) * ui.UI.s), 5.0 * ui.UI.s,
                       ui.GREEN)
        ui.text("HydrogenNET hazır", sx + 38.0, sy + 13.0, 16.0, ui.CREAM, "bold")
        ui.text(f"LAN IP  {self.discovery.ip}", sx + 20.0, sy + 38.0, 12.5, ui.CREAM_DIM, "body")
        ui.text(f"UDP {self.discovery.port}  ·  TCP {HNET_TCP_PORT}+  ·  {len(hosts)} LAN dünyası",
                sx + 20.0, sy + 56.0, 11.5, ui.MUTED, "body")

    # ------------------------------------------------------------- dünya listesi ekranı
    def _do_create_world(self):
        raw_name = self.new_name.strip()
        if not raw_name:
            self.create_error = "Dünya adı boş olamaz."
            return
        seed_text = self.new_seed.strip()
        seed = None
        if seed_text:
            if not seed_text.isdigit() or not (1 <= int(seed_text) <= 999999):
                self.create_error = "Tohum 1 ile 999999 arasında bir sayı olmalı (veya boş)."
                return
            seed = int(seed_text)
        try:
            world = self.store.create_world(sanitize_world_name(raw_name), seed)
        except Exception as exc:
            log("ERROR", f"Dünya oluşturulamadı: {exc}")
            self.create_error = f"Dünya oluşturulamadı: {exc}"
            return
        self.create_open = False
        self.create_error = ""
        self.new_name = ""
        self.new_seed = ""
        self.ws_scroll = 0.0
        ui.clear_focus()
        self.refresh_worlds()
        self.set_toast(f"'{world['name']}' oluşturuldu. 'Gir (Host)' ile açıp LAN'da paylaşabilirsin.", "ok", 4.5)

    def _do_delete_world(self):
        world = self.delete_confirm
        if world is None:
            return
        ok = self.store.delete_world(world["id"])
        self.delete_confirm = None
        self.refresh_worlds()
        if ok:
            self.set_toast(f"'{world['name']}' silindi.", "info", 3.2)
        else:
            self.set_toast("Dünya silinemedi; dosya bulunamadı.", "error")

    def _draw_worlds(self):
        if self.create_open:
            self._draw_create_modal()
            return
        if self.delete_confirm is not None:
            self._draw_delete_modal()
            return
        ui.scrim(188)
        t = rl.get_time()
        # Üst başlık
        ui.text("DÜNYALAR", 74.0, 34.0, 12.0, ui.GOLD, "bold", spacing=2.2)
        ui.text_shadow("Dünyalar", 72.0, 48.0, 48.0, ui.CREAM, "title", offset=3.0, shadow_color=ui.c((0, 0, 0), 110))
        ui.text("Yerel dünyalarını yönet; aynı ağdaki HydrogenNET dünyalarına katıl.", 74.0, 104.0, 13.5,
                ui.CREAM_DIM, "body")
        if ui.button("worlds_back", 1128.0, 48.0, 122.0, 42.0, "<  Ana Menü", variant="secondary", size=15.0):
            self.enter_menu()
            return
        if ui.button("worlds_refresh", 990.0, 48.0, 124.0, 42.0, "Yenile", variant="secondary", size=15.0):
            self.refresh_worlds()
            self.discovery.refresh()
            self.set_toast("Dünya listesi ve LAN taraması yenilendi.", "info", 2.2)

        # ---------------- Sol panel: yerel dünyalar
        lx, ly, lw, lh = 72.0, 140.0, 672.0, 548.0
        ui.panel(lx, ly, lw, lh, fill=ui.c((21, 25, 32, 238)), border=ui.c((255, 255, 255, 36)), radius=20.0,
                 shadow=True, line=1.3)
        ui.text("Yerel Dünyalar", lx + 24.0, ly + 20.0, 24.0, ui.CREAM, "title")
        cnt_txt = f"{len(self.worlds)} kayıt"
        cnt_w, _ = ui.measure(cnt_txt, 12.5, "body")
        ui.text(cnt_txt, lx + lw - 24.0 - 198.0 - cnt_w - 12.0, ly + 31.0, 12.5, ui.MUTED, "body")
        if ui.button("worlds_new", lx + lw - 24.0 - 188.0, ly + 20.0, 188.0, 42.0, "+  Yeni Dünya", variant="primary",
                     size=16.0, radius=11.0):
            self.create_open = True
            self.new_name = ""
            self.new_seed = ""
            self.create_error = ""
            self.delete_confirm = None
            ui.clear_focus()
        list_x, list_y, list_w, list_h = lx + 22.0, ly + 78.0, lw - 44.0, lh - 100.0
        card_h, gap = 88.0, 10.0
        content_h = len(self.worlds) * (card_h + gap) - gap if self.worlds else 0.0
        max_scroll = max(0.0, content_h - list_h)
        if ui.hover(list_x, list_y, list_w, list_h):
            wheel = ui.mouse_wheel()
            if abs(wheel) > 0.001:
                self.ws_scroll -= wheel * 56.0
        self.ws_scroll = max(0.0, min(max_scroll, self.ws_scroll))

        host_click_id = None
        delete_click_world = None
        if not self.worlds:
            ui.panel(list_x + 10.0, list_y + 46.0, list_w - 20.0, 262.0, fill=ui.c((255, 255, 255, 10)),
                     border=ui.c((255, 255, 255, 30)), radius=18.0, line=1.2)
            ui.coin(list_x + list_w / 2.0, list_y + 116.0, 24.0, dim=True)
            ui.text_center("Henüz dünya yok", list_x + list_w / 2.0, list_y + 158.0, 23.0, ui.CREAM, "title")
            ui.text_center("İlk dünyanı oluştur, altınları yerleştir ve arkadaşlarını LAN'dan davet et.",
                           list_x + list_w / 2.0, list_y + 196.0, 13.5, ui.CREAM_DIM, "body")
            if ui.button("worlds_empty_create", list_x + list_w / 2.0 - 110.0, list_y + 234.0, 220.0, 46.0,
                         "+  Dünya Oluştur", variant="primary", size=17.0):
                self.create_open = True
                self.new_name = ""
                self.new_seed = ""
                self.create_error = ""
                self.delete_confirm = None
                ui.clear_focus()
        else:
            sc_x = int(ui.UI.ox + list_x * ui.UI.s)
            sc_y = int(ui.UI.oy + list_y * ui.UI.s)
            sc_w = max(1, int(list_w * ui.UI.s))
            sc_h = max(1, int(list_h * ui.UI.s))
            rl.begin_scissor_mode(sc_x, sc_y, sc_w, sc_h)
            for i, wld in enumerate(self.worlds):
                cy = list_y + i * (card_h + gap) - self.ws_scroll
                if cy + card_h < list_y - 2.0 or cy > list_y + list_h + 2.0:
                    continue
                hovered = ui.hover(list_x, cy, list_w, card_h)
                ui.panel(list_x, cy, list_w, card_h, fill=ui.c((34, 39, 49, 238) if hovered else (29, 34, 43, 228)),
                         border=ui.c((255, 196, 64, 105) if hovered else (255, 255, 255, 26)), radius=15.0, line=1.2)
                # ikon kutusu
                ui.panel(list_x + 14.0, cy + 16.0, 56.0, 56.0, fill=ui.c((255, 196, 64, 22)),
                         border=ui.c((255, 196, 64, 65)), radius=13.0, line=1.1)
                ui.coin(list_x + 42.0, cy + 44.0, 15.0)
                name = wld["name"]
                if len(name) > 25:
                    name = name[:24] + "…"
                ui.text(name, list_x + 84.0, cy + 13.0, 20.0, ui.CREAM, "bold")
                meta = (f"Tohum {wld['seed']}  ·  {wld['player_count']} kayıtlı oyuncu  ·  "
                        f"{fmt_int(wld.get('gold_total', 0))} altın")
                ui.text(meta, list_x + 84.0, cy + 42.0, 12.5, ui.CREAM_DIM, "body")
                ui.text(f"Son değişiklik: {fmt_time(wld.get('updated', 0))}", list_x + 84.0, cy + 61.0, 11.0,
                        ui.MUTED, "body")
                if ui.button(f"host_{wld['id']}", list_x + list_w - 146.0, cy + 11.0, 132.0, 36.0, "Gir (Host)",
                             variant="primary", size=15.0, radius=10.0):
                    host_click_id = wld["id"]
                if ui.button(f"del_{wld['id']}", list_x + list_w - 146.0, cy + 51.0, 132.0, 28.0, "Sil",
                             variant="danger", size=13.0, radius=8.0):
                    delete_click_world = wld
            rl.end_scissor_mode()
            if max_scroll > 0.5 and not (host_click_id or delete_click_world):
                ui.text_center("Fare tekerleği ile kaydır", lx + lw / 2.0, ly + lh - 20.0, 11.0, ui.MUTED, "body")
        if host_click_id is not None:
            self.start_host(host_click_id)
            return
        if delete_click_world is not None:
            self.delete_confirm = delete_click_world
            self.create_open = False

        # ---------------- Sağ panel: LAN + doğrudan IP
        rx, ry, rw, rh = 768.0, 140.0, 440.0, 548.0
        ui.panel(rx, ry, rw, rh, fill=ui.c((21, 25, 32, 238)), border=ui.c((255, 255, 255, 36)), radius=20.0,
                 shadow=True, line=1.3)
        ui.text("LAN Dünyaları", rx + 22.0, ry + 20.0, 24.0, ui.CREAM, "title")
        bw, _ = ui.badge("HydrogenNET", rx + rw - 22.0 - 104.0, ry + 26.0, ui.c((70, 150, 112, 44)),
                         ui.c((176, 236, 198)), size=11.0, pad_x=9, pad_y=4,
                         border=ui.c((110, 200, 150, 100)))
        ui.text(f"LAN IP: {self.discovery.ip}  ·  aynı ağdaki host'lar otomatik bulunur", rx + 22.0, ry + 56.0, 12.0,
                ui.MUTED, "body")

        hosts = self.discovery.active_hosts()
        lan_x, lan_y, lan_w, lan_h = rx + 20.0, ry + 84.0, rw - 40.0, 254.0
        join_host = None
        if not hosts:
            ui.panel(lan_x, lan_y, lan_w, lan_h, fill=ui.c((255, 255, 255, 9)), border=ui.c((255, 255, 255, 26)),
                     radius=16.0, line=1.2)
            pulse = 0.5 + 0.5 * math.sin(t * 2.4)
            rl.draw_ring(rl.Vector2(ui.UI.ox + (lan_x + lan_w / 2.0) * ui.UI.s,
                                    ui.UI.oy + (lan_y + 78.0) * ui.UI.s),
                         22.0 * ui.UI.s, 30.0 * ui.UI.s, 0, 360, 36,
                         ui.c((96, 200, 150), int(90 + 120 * pulse)))
            for k in range(3):
                ang = t * 1.4 + k * 2.094
                px = lan_x + lan_w / 2.0 + math.cos(ang) * 26.0
                py = lan_y + 78.0 + math.sin(ang) * 26.0
                rl.draw_circle(int(ui.UI.ox + px * ui.UI.s), int(ui.UI.oy + py * ui.UI.s), 4.0 * ui.UI.s,
                               ui.c((176, 236, 198)))
            ui.text_center("LAN'da dünya bekleniyor" + "." * (1 + int(t * 2) % 3), lan_x + lan_w / 2.0,
                           lan_y + 122.0, 19.0, ui.CREAM, "title")
            ui.paragraph("Arkadaşın kendi bilgisayarında bir dünyayı 'Gir (Host)' ile açsın. Dünya birkaç saniye içinde burada belirir.",
                         lan_x + 34.0, lan_y + 160.0, 13.0, lan_w - 68.0, color=ui.CREAM_DIM, line_h=19.0, align="center")
        else:
            for i, host in enumerate(hosts[:3]):
                cy = lan_y + i * 86.0
                hovered = ui.hover(lan_x, cy, lan_w, 78.0)
                ui.panel(lan_x, cy, lan_w, 78.0, fill=ui.c((33, 41, 47, 238) if hovered else (28, 35, 41, 230)),
                         border=ui.c((110, 200, 150, 100) if hovered else (255, 255, 255, 28)), radius=14.0, line=1.2)
                nm = host.get("world", "Dünya")
                if len(nm) > 20:
                    nm = nm[:19] + "…"
                ui.text(nm, lan_x + 16.0, cy + 11.0, 18.5, ui.CREAM, "bold")
                who = host.get("host_name") or "Host"
                ui.text(f"{who}  ·  {host.get('players', 0)}/{host.get('max_players', 8)} oyuncu  ·  "
                        f"{host.get('ip', '?')}:{host.get('port', '?')}", lan_x + 16.0, cy + 38.0, 12.0,
                        ui.CREAM_DIM, "body")
                ui.text("HydrogenNET beacon aktif", lan_x + 16.0, cy + 55.0, 10.5, ui.c((150, 208, 172)), "body")
                if ui.button(f"lan_join_{host.get('instance', i)}", lan_x + lan_w - 102.0, cy + 20.0, 88.0, 38.0,
                             "Katıl", variant="teal", size=16.0, radius=10.0):
                    join_host = host
            if len(hosts) > 3:
                ui.text(f"+{len(hosts) - 3} daha fazla LAN dünyası", rx + rw - 22.0, ry + 342.0, 11.0, ui.MUTED,
                        "body")

        # Doğrudan IP ile katılma
        dy = ry + 350.0
        ui.line(rx + 22.0, dy, rx + rw - 22.0, dy, ui.c((255, 255, 255, 28)), 1.0)
        ui.text("Doğrudan IP ile Katıl", rx + 22.0, dy + 16.0, 18.0, ui.CREAM, "bold")
        ui.text("Otomatik bulunamazsa host ekranındaki LAN adresini yaz.", rx + 22.0, dy + 43.0, 12.0, ui.MUTED, "body")
        ip_w, port_w = 244.0, 122.0
        self.join_ip, ip_submit = ui.text_input("join_ip", rx + 22.0, dy + 70.0, ip_w, 45.0, self.join_ip,
                                                placeholder="192.168.1.25", max_len=40, size=17.0)
        self.join_port, port_submit = ui.text_input("join_port", rx + 22.0 + ip_w + 10.0, dy + 70.0, port_w, 45.0,
                                                    self.join_port, placeholder="47800", max_len=5, size=17.0,
                                                    allow=str.isdigit, prefix="Port")
        direct_click = ui.button("join_direct", rx + 22.0, dy + 126.0, rw - 44.0, 46.0, "Bağlan", variant="teal",
                                 size=18.0)
        if self.lan_join_error:
            err_lines = ui.wrap_text(self.lan_join_error, 11.5, rw - 48.0, "body")
            for i, ln in enumerate(err_lines[:2]):
                ui.text(ln, rx + 24.0, dy + 180.0 + i * 15.0, 11.5, ui.CORAL, "body")
        else:
            ui.text("Yönetici izni gerekmez  ·  TCP portu 47800'den başlar", rx + 24.0, dy + 182.0, 11.5, ui.MUTED,
                    "body")

        if join_host is not None:
            self.start_join(join_host.get("ip", ""), join_host.get("port", 0), join_host.get("world", ""))
            return
        if direct_click or ip_submit or port_submit:
            self.start_join(self.join_ip, self.join_port)
            return

    def _draw_create_modal(self):
        ui.scrim(120)
        px, py, pw, ph = 388.0, 166.0, 504.0, 388.0
        ui.panel(px, py, pw, ph, fill=ui.c((23, 27, 34, 254)), border=ui.c((255, 196, 64, 120)), radius=22.0,
                 shadow=True, line=1.5)
        ui.text_center("Yeni Dünya Oluştur", px + pw / 2.0, py + 24.0, 32.0, ui.CREAM, "title")
        ui.text_center("Kaya duvarlı, üstü açık yeni bir maden haritası üretilir.", px + pw / 2.0, py + 68.0, 13.0,
                       ui.CREAM_DIM, "body")
        ui.text("DÜNYA ADI", px + 32.0, py + 108.0, 12.0, ui.GOLD, "bold", spacing=1.6)
        self.new_name, submit_name = ui.text_input("create_name", px + 32.0, py + 130.0, pw - 64.0, 46.0, self.new_name,
                                                   placeholder="Örn. Arkadaşların Madeni", max_len=28, size=19.0)
        ui.text("TOHUM  (isteğe bağlı)", px + 32.0, py + 194.0, 12.0, ui.GOLD, "bold", spacing=1.6)
        self.new_seed, submit_seed = ui.text_input("create_seed", px + 32.0, py + 216.0, 220.0, 46.0, self.new_seed,
                                                   placeholder="Rastgele", max_len=6, size=19.0, allow=str.isdigit)
        ui.text("Boş bırakılırsa rastgele seçilir.\nAynı tohum aynı başlangıç düzenini verir.", px + 266.0, py + 222.0,
                11.5, ui.MUTED, "body")
        if self.create_error:
            ui.text(self.create_error, px + 32.0, py + 274.0, 13.0, ui.CORAL, "bold")
        if ui.button("create_cancel", px + 32.0, py + 316.0, 190.0, 48.0, "Vazgeç", variant="secondary", size=17.0):
            self.create_open = False
            self.create_error = ""
            ui.clear_focus()
            return
        if ui.button("create_ok", px + pw - 32.0 - 236.0, py + 316.0, 236.0, 48.0, "Dünyayı Oluştur",
                     variant="primary", size=18.0) or submit_name or submit_seed:
            self._do_create_world()

    def _draw_delete_modal(self):
        world = self.delete_confirm
        if world is None:
            return
        ui.scrim(140)
        px, py, pw, ph = 390.0, 210.0, 500.0, 296.0
        ui.panel(px, py, pw, ph, fill=ui.c((24, 26, 32, 254)), border=ui.c((228, 96, 74, 150)), radius=22.0,
                 shadow=True, line=1.5)
        ui.text_center("Dünya silinsin mi?", px + pw / 2.0, py + 24.0, 31.0, ui.CREAM, "title")
        nm = world.get("name", "Dünya")
        ui.text_center(f"'{nm}'", px + pw / 2.0, py + 76.0, 20.0, ui.GOLD, "bold")
        ui.paragraph("Bu işlem geri alınamaz. Dünya dosyası, içindeki altın düzeni ve IP'lere kayıtlı tüm oyuncu verileri kalıcı olarak silinir.",
                     px + 38.0, py + 114.0, 14.0, pw - 76.0, color=ui.CREAM_DIM, line_h=20.0, align="center")
        if ui.button("delete_cancel", px + 34.0, py + 214.0, 190.0, 48.0, "Vazgeç", variant="secondary", size=17.0):
            self.delete_confirm = None
            return
        if ui.button("delete_ok", px + pw - 34.0 - 224.0, py + 214.0, 224.0, 48.0, "Evet, Sil", variant="danger",
                     size=17.0):
            self._do_delete_world()

    # ------------------------------------------------------------- yardım paneli
    def _draw_help(self):
        ui.scrim(150)
        px, py, pw, ph = 286.0, 36.0, 708.0, 648.0
        ui.panel(px, py, pw, ph, fill=ui.c((22, 26, 33, 252)), border=ui.c((255, 255, 255, 46)), radius=22.0,
                 shadow=True, line=1.4)
        ui.text_center("Nasıl Oynanır?", 640.0, py + 22.0, 38.0, ui.CREAM, "title")
        if ui.button("help_close_top", px + pw - 148.0, py + 18.0, 122.0, 38.0, "Kapat  [ESC]",
                     variant="secondary", size=14.5):
            self.help_open = False
            ui.clear_focus()
            return
        y = py + 82.0
        sections = [
            ("AMAÇ", "Platformdaki yumurta kasalarından pet aç, altın yığınlarına tıklayarak altın kazan. "
                     "Altın yığını bitince kaybolur ve 10 saniye sonra haritanın başka bir yerinde yeniden çıkar."),
            ("KONTROLLER", "WASD: hareket  ·  Shift: hızlı koş  ·  Sağ tık + sürükle: kamera  ·  Fare tekerleği: yakınlaş/uzaklaş\n"
                            "Sol tık: altın yığınına vur  ·  E: envanter; kasa yanında kasa paneli; geçitte kapıyı açar  ·  "
                            "Tab: liderlik tablosu  ·  T: yakındaki oyuncuya takas teklifi  ·  ESC: duraklat / paneli kapat"),
            ("ALTIN VE PETLER", "Petsiz her tıklama +1 altın. Kasalar: Standart 100, Kraliyet 400, Forest 800, Çöl 1500, "
                                 "Yağmur Ormanı 3000, Buz 8K, Kar 40K, Ayaz 250K altın; kasa panellerinde her petin çıkma oranı "
                                 "yazar (1 veya 3 yumurta açılır). Petler gerçek değerinin 4'te birine satılır. Takılı petler "
                                 "tıkladığın altına 0,7 saniyede bir kendi saldırı tarzı ve efektiyle vurur; uzaklaşırsan seni "
                                 "takip eder. Başlangıçta en fazla 3 pet takılır; ormandaki tüccardan 50K karşılığı (+1 yuva, "
                                 "her alışta 25K artar) yeni yuva satın alınabilir. Doğu duvarındaki kilitli geçit 150K altınla "
                                 "açılır; ormanda daha çok altın, dev sandık ve Yağmur Ormanı Kasası vardır. Ormanın kuzeyindeki "
                                 "buz geçidi 750K altınla açılır; boyları büyümeyen altınların değeri her dünyada artar. "
                                 "Buz dünyasının tam ortasındaki dev yığını bitiren başarım kazanır; buzda kaykay tüccarından "
                                 "250K'ya kaykay alıp takarak hızlıca kayabilirsin (uçuş yok). Buzun kuzeyindeki dijital geçit 2.5M altınla açılır; "
                                 "mavi-siyah Dijital Dünya'da 1/0 desenleri, ortada dev sandık ve 500K'lık Dijital Yumurta vardır "
                                 "(Python nadir, Discord efsanevi, DDOS mythic çıkar)."),
            ("LAN'DA ÇOK OYUNCULU", "Bir oyuncu dünyayı 'Gir (Host)' ile açar. Diğerleri aynı ağdaysa 'LAN Dünyaları' listesinde "
                                    "görür; görünmezse host ekranındaki IP ve portu 'Doğrudan IP ile Katıl' alanına yazar. "
                                    "Aynı IP ile dönen oyuncuya dünyada kayıtlı ismi verilir; altınları ve petleri korunur."),
        ]
        for title, body in sections:
            ui.text(title, px + 36.0, y, 13.0, ui.GOLD, "bold", spacing=1.6)
            y += 22.0
            for part in body.split("\n"):
                y = ui.paragraph(part, px + 36.0, y, 14.0, pw - 72.0, color=ui.CREAM_DIM, line_h=20.0)
            y += 12.0
        if ui.button("help_close", px + pw / 2.0 - 110.0, py + ph - 62.0, 220.0, 44.0, "Anladım", variant="primary",
                     size=17.0):
            self.help_open = False

    # ------------------------------------------------------------- günlük paneli
    def _draw_logs(self):
        ui.scrim(175)
        px, py, pw, ph = 230.0, 70.0, 820.0, 580.0
        ui.panel(px, py, pw, ph, fill=ui.c((15, 18, 24, 254)), border=ui.c((255, 255, 255, 46)), radius=20.0,
                 shadow=True, line=1.4)
        ui.text("Sistem Günlüğü", px + 28.0, py + 18.0, 30.0, ui.CREAM, "title")
        bw, _ = ui.badge("HydrogenNET", px + pw - 186.0, py + 28.0, ui.c((255, 196, 64, 30)), ui.GOLD, size=11.0,
                         pad_x=10, pad_y=4, border=ui.c((255, 196, 64, 100)))
        ui.text(f"logs/hydrogennet.log  ·  en yeni kayıt üstte  ·  F1 / ESC kapat", px + 30.0, py + 58.0, 12.0,
                ui.MUTED, "body")
        ui.line(px + 24.0, py + 82.0, px + pw - 24.0, py + 82.0, ui.c((255, 255, 255, 28)), 1.0)
        entries = list(reversed(get_log_lines(40)))
        y = py + 94.0
        max_y = py + ph - 62.0
        shown = 0
        for ent in entries:
            lvl = ent.get("level", "INFO")
            col = {"ERROR": ui.CORAL, "WARNING": ui.GOLD, "CRITICAL": ui.CORAL, "DEBUG": ui.MUTED}.get(lvl, ui.CREAM)
            prefix = f"{ent.get('time', '--:--:--')}  {lvl:<7} "
            pw_, _ = ui.measure(prefix, 11.5, "mono")
            lines = ui.wrap_text(ent.get("text", ""), 11.5, pw - 60.0 - pw_, "mono")
            need = len(lines) * 16.5 + 5.0
            if y + need > max_y:
                break
            ui.text(prefix, px + 28.0, y, 11.5, col if lvl in ("ERROR", "WARNING", "CRITICAL") else ui.MUTED,
                    "mono")
            for j, ln in enumerate(lines[:3]):
                ui.text(ln, px + 28.0 + pw_, y + j * 16.5, 11.5, col, "mono")
            y += need
            shown += 1
        if shown == 0:
            ui.text("Henüz günlük kaydı yok.", px + 30.0, y, 13.0, ui.MUTED, "body")
        if ui.button("logs_close", px + pw - 152.0, py + ph - 54.0, 124.0, 38.0, "Kapat", variant="secondary",
                     size=15.0):
            self.logs_open = False
            return


def main():
    try:
        from updater import check_and_update
        check_and_update()
    except Exception:
        pass
    app = App()
    app.run()


if __name__ == "__main__":
    main()

