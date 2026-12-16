# -*- coding: utf-8 -*-
"""Ana menü arkasındaki canlı 3B diorama (lobi, karakter, kediler, altınlar, maden girişi).

Diorama, ekranın sağ tarafındaki boş alana ortalanacak şekilde kameranın
bakış noktası sola kaydırılır; böylece sol taraftaki menü arayüzü sahneyi
kesmez.
"""
from __future__ import annotations

import math

import pyray as rl

from game.mesh_prims import add_disc
from game.render_base import TriMesh
from game.world_render import AX_Y, WHITE, WorldRenderer, draw_model_ex

PLATFORM_SCALE = 0.44
TOP_Y = 0.61 * PLATFORM_SCALE  # kare salon zemininin üst yüzey yüksekliği

SCENE_CENTER = (0.10, 1.25, -1.10)
VIEW_SHIFT_X = 5.4      # diorama menü panelinin sağına ortalanır
VIEW_SHIFT_Y = -0.50    # diorama ekran merkezinin biraz üstünde durur
CAM_DIST = 17.3

SHOWCASE_LIGHT = {
    "sun_dir": (-0.46, -0.78, -0.42),
    "sun_color": (1.32, 1.02, 0.78, 1.0),
    "ambient_sky": (0.46, 0.54, 0.68, 1.0),
    "ambient_ground": (0.34, 0.27, 0.22, 1.0),
    "haze_color": (0.86, 0.68, 0.52, 0.72),
    "haze_start": 16.0,
    "haze_end": 46.0,
}


class ShowcaseRenderer:
    def __init__(self, shader, assets, renderer: WorldRenderer):
        self.shader = shader
        self.assets = assets
        self.renderer = renderer
        self.floor = self._make_floor(shader)
        self.gold_nodes = [
            {"id": "s1", "kind": "pile", "tier": 2, "capacity": 900, "x": -2.75, "z": 0.95, "rot": 25.0},
            {"id": "s2", "kind": "pile", "tier": 1, "capacity": 250, "x": 2.65, "z": 1.05, "rot": -18.0},
            {"id": "s3", "kind": "pile", "tier": 3, "capacity": 3500, "x": 0.10, "z": -1.95, "rot": 10.0},
        ]
        self.gold_scales = {"s1": 0.72, "s2": 0.84, "s3": 0.62}
        self.pet_slots = [
            ("rabbit", "common", -1.62, 1.55, -14.0, 0),
            ("fox", "rare", 1.62, 1.48, 14.0, 1),
            ("rabbit", "legendary", 0.90, 2.25, 6.0, 2),
        ]
        self.egg_xs = (-4.22, -1.41, 1.41, 4.22)
        self.egg_z = -3.17
        self.gate_pos = (0.15, 0.02, -12.4)
        self.gate_scale = 0.78
        self.props = (
            {"kind": "chest", "tier": 1, "x": -3.30, "z": -0.95, "rot": 22.0},
            {"kind": "barrel", "tier": 2, "x": 3.25, "z": -0.90, "rot": 0.0},
        )

    def _make_floor(self, shader):
        mesh = TriMesh()
        add_disc(mesh, (0.0, -0.070, -4.0), 58.0, (176, 138, 92), sides=48)
        add_disc(mesh, (0.0, -0.050, -2.0), 34.0, (190, 151, 98), sides=44)
        add_disc(mesh, (0.0, -0.032, 0.0), 17.0, (200, 160, 106), sides=40)
        add_disc(mesh, (-1.0, -0.018, 1.6), 11.0, (212, 174, 118), sides=34)
        add_disc(mesh, (5.5, -0.026, 5.0), 5.0, (190, 150, 98), sides=18)
        add_disc(mesh, (-8.0, -0.024, 3.0), 4.2, (188, 148, 96), sides=16)
        return mesh.to_model(shader)

    def camera(self, time: float) -> rl.Camera3D:
        yaw = 0.17 + math.sin(time * 0.11 + 0.4) * 0.10
        pitch = math.radians(11.5)
        cx, cy, cz = SCENE_CENTER
        cp = math.cos(pitch)
        cam_pos = rl.Vector3(
            cx + math.sin(yaw) * cp * CAM_DIST,
            cy + math.sin(pitch) * CAM_DIST,
            cz + math.cos(yaw) * cp * CAM_DIST,
        )
        rx, rz = math.cos(yaw), -math.sin(yaw)
        target = rl.Vector3(
            cx - rx * VIEW_SHIFT_X,
            cy + VIEW_SHIFT_Y,
            cz - rz * VIEW_SHIFT_X,
        )
        return rl.Camera3D(cam_pos, target, rl.Vector3(0, 1, 0), 38.0, rl.CAMERA_PERSPECTIVE)

    def draw(self, time: float) -> rl.Camera3D:
        camera = self.camera(time)
        self.shader.apply(camera, SHOWCASE_LIGHT)
        rl.begin_mode_3d(camera)
        # Zemin
        rl.draw_model(self.floor, rl.Vector3(0, 0, 0), 1.0, WHITE)
        # Maden girişi (arka fon)
        gx, gy, gz = self.gate_pos
        draw_model_ex(self.assets.shadow, (gx, 0.004, gz + 0.9), AX_Y, 0.0,
                      (self.gate_scale * 4.6, 1.0, self.gate_scale * 2.0))
        draw_model_ex(self.assets.mine_gate, self.gate_pos, AX_Y, 0.0, self.gate_scale)
        # Kare lobi salonu (podyum/merdiven öne bakar)
        draw_model_ex(self.assets.shadow, (0.0, 0.012, 0.3), AX_Y, 0.0, (7.7, 1.0, 6.3))
        draw_model_ex(self.assets.lobby_platform, (0.0, 0.0, 0.0), AX_Y, 0.0, PLATFORM_SCALE)
        # Dört yumurta kasası halı yollarının sonunda yan yana
        egg_models = (self.assets.egg_stand_desert, self.assets.egg_stand_forest,
                      self.assets.egg_stand_royal, self.assets.egg_stand)
        egg_scales = (0.40, 0.42, 0.42, 0.46)
        egg_shadows = (0.46, 0.48, 0.48, 0.42)
        for i, sx in enumerate(self.egg_xs):
            k = min(i, len(egg_models) - 1)
            bob = math.sin(time * 1.5 + i * 1.6) * 0.02
            draw_model_ex(self.assets.shadow, (sx, TOP_Y + 0.03, self.egg_z), AX_Y, 0.0,
                          (egg_shadows[k], 1.0, egg_shadows[k]))
            draw_model_ex(egg_models[k], (sx, TOP_Y + 0.014 + bob, self.egg_z), AX_Y, 0.0, egg_scales[k])
        # Sandık ve varil
        for node in self.props:
            draw_model_ex(self.assets.shadow, (node["x"], TOP_Y + 0.03, node["z"]), AX_Y, 0.0, (0.9, 1.0, 0.8))
            model = self.assets.gold_model(node["kind"], node["tier"])
            draw_model_ex(model, (node["x"], TOP_Y + 0.018, node["z"]), AX_Y, node["rot"], 0.92)
        # Altın yığınları (ölçekli)
        for node in self.gold_nodes:
            scale = self.gold_scales.get(node["id"], 0.8)
            r = WorldRenderer._gold_radius(node["kind"], node["tier"]) * 0.92 * scale
            draw_model_ex(self.assets.shadow, (node["x"], TOP_Y + 0.03, node["z"]), AX_Y, 0.0, (r, 1.0, r * 0.92))
            model = self.assets.gold_model(node["kind"], node["tier"])
            draw_model_ex(model, (node["x"], TOP_Y + 0.016, node["z"]), AX_Y, node["rot"], scale)
        # Karakter (platformun ortasında, kameraya dönük)
        self.renderer.draw_character(0, 0.05, TOP_Y, 0.35, -10.0 + math.sin(time * 0.4) * 5.0,
                                     phase=time * 1.5, moving=False, time=time, scale=1.0)
        # Üç pet (tavşan ve tilkiler) karakterin önünde
        for species, rarity, lx, lz, yaw, slot in self.pet_slots:
            self.renderer.draw_pet(rarity, lx, TOP_Y, lz, yaw + math.sin(time * 0.5 + slot) * 5.0,
                                   slot, time, scale=0.95, species=species)
        rl.end_mode_3d()
        return camera
