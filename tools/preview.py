# -*- coding: utf-8 -*-
"""Gelistirme araci: ekran goruntusu ve duman testi (oyun mantigini degistirmez)."""
import sys, time, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
import pyray as rl
from app import App
from config import SCREENSHOT_DIR, HNET_TCP_PORT
from game import layout, ui

def main():
    SCREENSHOT_DIR.mkdir(exist_ok=True)
    app = App()
    def shot(name, frames=4):
        rl.take_screenshot('screenshots/' + name)
        for _ in range(frames):
            app.tick(1/60); app.render()
        print('shot', name)
    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.tick(1/60); app.render()
            time.sleep(1/120)
    # Menu
    pump(0.5)
    shot('01_menu.png', 6)
    # Worlds (create a demo world)
    existing = app.store.list_worlds()
    test_world = None
    if not existing:
        test_world = app.store.create_world('Altin Vadisi', 4242)
    app.enter_worlds(); pump(0.2)
    shot('02_worlds_emptyish.png', 4)
    # create modal
    app.create_open = True; app.new_name = 'OKUL MADENI'; app.new_seed = '2026'
    shot('03_worlds_create.png', 4)
    app.create_open = False
    # host test world
    wl = app.store.list_worlds()
    target = next((w for w in wl if w['name'] == 'Altin Vadisi'), wl[0])
    ok = app.start_host(target['id'])
    print('host start', ok)
    pump(1.0)
    shot('04_play_spawn.png', 6)
    play = app.play
    if play is not None and play.snapshot:
        node = play.snapshot['gold'][0]
        # move player next to first gold node for the screenshot
        play.pos[0] = node['x'] - 2.6; play.pos[2] = node['z'] + 1.5
        play.pos[1] = 0.0
        play.cam_yaw = -0.45; play.cam_pitch = 0.28; play.cam_dist = 9.0
        pump(0.6)
        shot('05_play_gold.png', 6)
        # pets: give gold via server runtime and buy eggs near station
        srv = play.server
        p = srv._players.get('p001') if srv else None
        if p:
            p['gold'] = 5000
            play.pos[0] = layout.EGG_STATION_X; play.pos[2] = layout.EGG_STATION_Z + 3.0; play.pos[1] = layout.LOBBY_Y
            play.cam_yaw = 0.0; play.cam_pitch = 0.30; play.cam_dist = 11.0
            pump(0.3)
            for _ in range(5):
                play.client.send_intent({'t': 'buy_egg'})
                pump(0.35)
                if play.egg_result is not None:
                    break
            # collect remaining results quickly
            pump(0.5)
            shot('06_egg_modal.png', 4)
            play.egg_result = None
            # buy more to fill inventory
            for _ in range(4):
                play.client.send_intent({'t': 'buy_egg'}); pump(0.15); play.egg_result = None
            pump(0.3)
            play.egg_panel_open = True; play.egg_scroll = 0
            shot('07_pet_panel.png', 4)
            play.egg_panel_open = False
            play.pause_open = True
            shot('08_pause.png', 4)
            play.pause_open = False
        # back to worlds
        play._leave('Dunya kaydedildi.', 'ok')
        pump(0.5)
        shot('09_worlds_after.png', 6)
    # logs
    app.logs_open = True
    shot('10_logs.png', 4)
    app.logs_open = False
    app.enter_menu(); pump(0.2)
    app.help_open = True
    shot('11_help.png', 4)
    app.help_open = False
    # cleanup demo artifacts created by this tool
    if test_world is not None:
        app.store.delete_world(test_world['id'])
    app.shutdown()
    print('PREVIEW DONE')

if __name__ == '__main__':
    main()
