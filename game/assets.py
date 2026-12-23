# -*- coding: utf-8 -*-
"""PSM dosyalarından yüklenen tüm GPU modelleri."""
from __future__ import annotations

from config import ASSET_DIR
from game import model_defs, psm
from game.mesh_prims import make_gold_pile_model, make_shadow_model
from game.render_base import TriMesh

PSM_FILES = (
    "explorer.psm", "cat.psm", "rabbit.psm", "fox.psm", "monkey.psm", "tiger.psm", "lion.psm",
    "dino.psm", "roach.psm", "centipede.psm", "scorpion.psm", "sandworm.psm",
    "parrot.psm", "gecko.psm", "anaconda.psm", "dragon.psm", "penguin.psm", "seal.psm",
    "walrus.psm", "snowowl.psm", "polarbear.psm", "frostwyrm.psm", "python.psm", "discord.psm",
    "ddos.psm", "gold_chest.psm", "gold_barrel.psm",
    "egg_stand.psm", "egg_stand_royal.psm", "egg_stand_forest.psm", "egg_stand_desert.psm",
    "egg_stand_rainforest.psm", "egg_stand_ice.psm", "egg_stand_snow.psm", "egg_stand_frost.psm",
    "egg_stand_digital.psm",
    "merchant_slot.psm", "merchant_skate.psm", "skateboard.psm",
    "gate_arch.psm", "lobby_platform.psm", "mine_gate.psm",
)

PET_FILES = {
    "cat": "cat.psm", "rabbit": "rabbit.psm", "fox": "fox.psm", "monkey": "monkey.psm",
    "tiger": "tiger.psm", "lion": "lion.psm", "dino": "dino.psm", "roach": "roach.psm",
    "centipede": "centipede.psm", "scorpion": "scorpion.psm", "sandworm": "sandworm.psm",
    "parrot": "parrot.psm", "gecko": "gecko.psm", "anaconda": "anaconda.psm", "dragon": "dragon.psm",
    "penguin": "penguin.psm", "seal": "seal.psm", "walrus": "walrus.psm",
    "snowowl": "snowowl.psm", "polarbear": "polarbear.psm", "frostwyrm": "frostwyrm.psm",
    "python": "python.psm", "discord": "discord.psm", "ddos": "ddos.psm",
}
PET_PALETTES = {
    "cat": model_defs.CAT_PALETTES,
    "rabbit": model_defs.RABBIT_PALETTES,
    "fox": model_defs.FOX_PALETTES,
    "monkey": model_defs.MONKEY_PALETTES,
    "tiger": model_defs.TIGER_PALETTES,
    "lion": model_defs.LION_PALETTES,
    "dino": model_defs.DINO_PALETTES,
    "roach": model_defs.ROACH_PALETTES,
    "centipede": model_defs.CENTIPEDE_PALETTES,
    "scorpion": model_defs.SCORPION_PALETTES,
    "sandworm": model_defs.SANDWORM_PALETTES,
    "parrot": model_defs.PARROT_PALETTES,
    "gecko": model_defs.GECKO_PALETTES,
    "anaconda": model_defs.ANACONDA_PALETTES,
    "dragon": model_defs.DRAGON_PALETTES,
    "penguin": model_defs.PENGUIN_PALETTES,
    "seal": model_defs.SEAL_PALETTES,
    "walrus": model_defs.WALRUS_PALETTES,
    "snowowl": model_defs.SNOWOWL_PALETTES,
    "polarbear": model_defs.POLARBEAR_PALETTES,
    "frostwyrm": model_defs.FROSTWYRM_PALETTES,
    "python": model_defs.PYTHON_PALETTES,
    "discord": model_defs.DISCORD_PALETTES,
    "ddos": model_defs.DDOS_PALETTES,
}


class GameAssets:
    def __init__(self, shader):
        self.shader = getattr(shader, "shader", shader)
        self._owned = []
        model_defs.ensure_models(force=False)
        compiled = {}
        for filename in PSM_FILES:
            path = ASSET_DIR / filename
            if not path.exists():
                spec = model_defs.all_specs()[filename]
                psm.write_psm(path, spec)
            compiled[filename] = psm.load_compiled(path)

        spec, comp = compiled["explorer.psm"]
        self.characters: list[dict] = []
        for variant in model_defs.CHARACTER_PALETTES:
            palette = dict(model_defs.CHARACTER_BASE_PALETTE)
            palette.update({k: v for k, v in variant.items() if k != "name"})
            parts = {}
            for part in ("leg", "arm", "body", "head"):
                mesh = TriMesh()
                mesh.add_psm_triangles(comp[part], palette)
                parts[part] = self._own(mesh.to_model(self.shader))
            self.characters.append(parts)

        self.pets: dict[str, dict[str, dict]] = {}
        for species, filename in PET_FILES.items():
            _spec, comp = compiled[filename]
            variants: dict[str, dict] = {}
            for rarity, palette in PET_PALETTES[species].items():
                parts = {}
                for part in ("body", "head", "tail"):
                    mesh = TriMesh()
                    mesh.add_psm_triangles(comp[part], palette)
                    parts[part] = self._own(mesh.to_model(self.shader))
                variants[rarity] = parts
            self.pets[species] = variants
        self.cats = self.pets["cat"]

        self.chest = self._prop(compiled["gold_chest.psm"])
        self.barrel = self._prop(compiled["gold_barrel.psm"])
        self.egg_stand = self._prop(compiled["egg_stand.psm"])
        self.egg_stand_royal = self._prop(compiled["egg_stand_royal.psm"])
        self.egg_stand_forest = self._prop(compiled["egg_stand_forest.psm"])
        self.egg_stand_desert = self._prop(compiled["egg_stand_desert.psm"])
        self.egg_stand_rainforest = self._prop(compiled["egg_stand_rainforest.psm"])
        self.egg_stand_ice = self._prop(compiled["egg_stand_ice.psm"])
        self.egg_stand_snow = self._prop(compiled["egg_stand_snow.psm"])
        self.egg_stand_frost = self._prop(compiled["egg_stand_frost.psm"])
        self.egg_stand_digital = self._prop(compiled["egg_stand_digital.psm"])
        self.merchant_slot = self._prop(compiled["merchant_slot.psm"])
        self.merchant_skate = self._prop(compiled["merchant_skate.psm"])
        self.skateboard = self._prop(compiled["skateboard.psm"])
        self.gate_arch = self._prop(compiled["gate_arch.psm"])
        self.egg_crates = {
            "standart": self.egg_stand, "kraliyet": self.egg_stand_royal,
            "forest": self.egg_stand_forest, "desert": self.egg_stand_desert,
            "rainforest": self.egg_stand_rainforest,
            "ice": self.egg_stand_ice, "snow": self.egg_stand_snow, "frost": self.egg_stand_frost,
            "digital": self.egg_stand_digital,
        }
        self.lobby_platform = self._prop(compiled["lobby_platform.psm"])
        self.mine_gate = self._prop(compiled["mine_gate.psm"])

        self.gold_piles = [self._own(make_gold_pile_model(t, self.shader)) for t in range(5)]
        self.shadow = self._own(make_shadow_model(self.shader))

    def pet_parts(self, species: str, rarity: str) -> dict:
        variants = self.pets.get(species) or self.pets["cat"]
        return variants.get(rarity) or variants.get("common") or next(iter(variants.values()))

    def _own(self, model):
        if model is not None:
            self._owned.append(model)
        return model

    def _prop(self, entry):
        spec, comp = entry
        palette = spec.get("palette", {})
        mesh = TriMesh()
        for tris in comp.values():
            mesh.add_psm_triangles(tris, palette)
        return self._own(mesh.to_model(self.shader))

    def gold_model(self, kind: str, tier: int):
        if kind == "pile":
            return self.gold_piles[max(0, min(len(self.gold_piles) - 1, int(tier)))]
        if kind == "chest":
            return self.chest
        return self.barrel
