# -*- coding: utf-8 -*-
"""Yumurta kasaları, pet tanımları ve tıklama ekonomisi."""
from __future__ import annotations

import random
from collections import OrderedDict

from config import (
    CLICK_BASE, DIGITAL_EGG_COST, EGG_COST, FOREST_EGG_COST, FROST_EGG_COST, ICE_EGG_COST,
    MAX_EQUIPPED, PET_SLOT_BASE_COST, PET_SLOT_COST_STEP, ROYAL_EGG_COST, SNOW_EGG_COST,
)

# --------------------------------------------------------------------------- eski kedi petleri (kayıtlı oyunlarla uyumluluk)
PETS = OrderedDict([
    ("sarman", {
        "id": "sarman", "name": "Sarman", "model": "cat", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 2, "weight": 75, "palette": "common", "crate": None,
        "desc": "Tembel ama sevimli sokak kedisi. Tıklama başına +2 altın.",
    }),
    ("gumus_tekir", {
        "id": "gumus_tekir", "name": "Gümüş Tekir", "model": "cat", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 3, "weight": 22, "palette": "rare", "crate": None,
        "desc": "Keskin bakışlı gümüş kürklü avcı. Tıklama başına +3 altın.",
    }),
    ("altin_kedi", {
        "id": "altin_kedi", "name": "Altın Kedi", "model": "cat", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 10, "weight": 3, "palette": "legendary", "crate": None,
        "desc": "Eski kasalardan çıkan efsanevi kedi. Tıklama başına +10 altın!",
    }),
    # ------------------------------------------------------------------ Tavşan (Standart kasa)
    ("tavsan", {
        "id": "tavsan", "name": "Tavşan", "model": "rabbit", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 2, "weight": 75, "palette": "common", "crate": "standart",
        "desc": "Standart kasadan çıkan sevimli tavşan. Tıklama başına +2 altın.",
    }),
    ("gumus_tavsan", {
        "id": "gumus_tavsan", "name": "Gümüş Tavşan", "model": "rabbit", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 3, "weight": 22, "palette": "rare", "crate": "standart",
        "desc": "Gümüş tüylü nadir tavşan. Tıklama başına +3 altın.",
    }),
    ("altin_tavsan", {
        "id": "altin_tavsan", "name": "Altın Tavşan", "model": "rabbit", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 10, "weight": 3, "palette": "legendary", "crate": "standart",
        "desc": "Standart kasadan çok nadir çıkan altın tavşan. Tıklama başına +10 altın!",
    }),
    # ------------------------------------------------------------------ Tilki (Kraliyet kasası)
    ("tilki", {
        "id": "tilki", "name": "Tilki", "model": "fox", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 150, 92), "text_color": (58, 30, 12),
        "bonus": 4, "weight": 62, "palette": "common", "crate": "kraliyet",
        "desc": "Kraliyet kasasından çıkan kurnaz tilki. Tıklama başına +4 altın.",
    }),
    ("gumus_tilki", {
        "id": "gumus_tilki", "name": "Gümüş Tilki", "model": "fox", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 7, "weight": 30, "palette": "rare", "crate": "kraliyet",
        "desc": "Gümüş kürklü nadir tilki. Tıklama başına +7 altın.",
    }),
    ("altin_tilki", {
        "id": "altin_tilki", "name": "Altın Tilki", "model": "fox", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 16, "weight": 8, "palette": "legendary", "crate": "kraliyet",
        "desc": "Kraliyet kasasının efsanevi avcısı. Tıklama başına +16 altın!",
    }),
    # ------------------------------------------------------------------ Orman petleri (Forest Crate)
    ("maymun", {
        "id": "maymun", "name": "Maymun", "model": "monkey", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 6, "weight": 60, "palette": "common", "crate": "forest",
        "desc": "Forest Crate'in yaramaz maymunu. Tıklama başına +6 altın.",
    }),
    ("kaplan", {
        "id": "kaplan", "name": "Kaplan", "model": "tiger", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 12, "weight": 28, "palette": "rare", "crate": "forest",
        "desc": "Çizgili, güçlü orman avcısı. Tıklama başına +12 altın.",
    }),
    ("aslan", {
        "id": "aslan", "name": "Aslan", "model": "lion", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 24, "weight": 8, "palette": "mythic", "crate": "forest",
        "desc": "Altın yeleli orman kralı. Tıklama başına +24 altın!",
    }),
    ("dinozor", {
        "id": "dinozor", "name": "Dinozor", "model": "dino", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 40, "weight": 4, "palette": "mythic", "crate": "forest",
        "desc": "Forest Crate'in en nadir mythic peti. Tıklama başına +40 altın!",
    }),
    # ------------------------------------------------------------------ Çöl yumurtası petleri
    ("hamam_bocegi", {
        "id": "hamam_bocegi", "name": "Hamam Böceği", "model": "roach", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 8, "weight": 60, "palette": "common", "crate": "desert",
        "desc": "Çöl yumurtasının dayanıklı böceği. Tıklama başına +8 altın.",
    }),
    ("kirkayak", {
        "id": "kirkayak", "name": "Kırkayak", "model": "centipede", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 16, "weight": 28, "palette": "rare", "crate": "desert",
        "desc": "Çok ayaklı, hızlı çöl avcısı. Tıklama başına +16 altın.",
    }),
    ("akrep", {
        "id": "akrep", "name": "Akrep", "model": "scorpion", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 32, "weight": 8, "palette": "legendary", "crate": "desert",
        "desc": "Kıvrık zehirli kuyruklu efsanevi akrep. Tıklama başına +32 altın!",
    }),
    ("kum_solucani", {
        "id": "kum_solucani", "name": "Kum Solucanı", "model": "sandworm", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 56, "weight": 4, "palette": "mythic", "crate": "desert",
        "desc": "Kumların altından yükselen mythic canavar. Tıklama başına +56 altın!",
    }),
    # ------------------------------------------------------------------ Yağmur ormanı petleri
    ("papagan", {
        "id": "papagan", "name": "Papağan", "model": "parrot", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 14, "weight": 58, "palette": "common", "crate": "rainforest",
        "desc": "Renkli tüylü orman kuşu. Tıklama başına +14 altın.",
    }),
    ("gekko", {
        "id": "gekko", "name": "Gekko", "model": "gecko", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 26, "weight": 30, "palette": "rare", "crate": "rainforest",
        "desc": "Yapışkan ayaklı nadir orman kertenkelesi. Tıklama başına +26 altın.",
    }),
    ("anakonda", {
        "id": "anakonda", "name": "Anakonda", "model": "anaconda", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 48, "weight": 9, "palette": "legendary", "crate": "rainforest",
        "desc": "Kıvrılan dev efsanevi yılan. Tıklama başına +48 altın!",
    }),
    ("ejderha", {
        "id": "ejderha", "name": "Ejderha", "model": "dragon", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 90, "weight": 3, "palette": "mythic", "crate": "rainforest",
        "desc": "Ağzından alev püskürten mythic ejderha. Tıklama başına +90 altın!",
    }),
    # ------------------------------------------------------------------ Buz dünyası petleri
    ("penguen", {
        "id": "penguen", "name": "Penguen", "model": "penguin", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 90, "weight": 62, "palette": "common", "crate": "ice",
        "desc": "Buz Yumurtası'nın sevimli pengueni. Tıklama başına +90 altın.",
    }),
    ("fok", {
        "id": "fok", "name": "Fok", "model": "seal", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 170, "weight": 28, "palette": "rare", "crate": "ice",
        "desc": "Buz üstünde kayan nadir fok. Tıklama başına +170 altın.",
    }),
    ("mors", {
        "id": "mors", "name": "Mors", "model": "walrus", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 320, "weight": 10, "palette": "legendary", "crate": "ice",
        "desc": "Dişleri buzdan farksız efsanevi mors. Tıklama başına +320 altın!",
    }),
    ("kar_baykusu", {
        "id": "kar_baykusu", "name": "Kar Baykuşu", "model": "snowowl", "rarity": "common", "rarity_name": "Normal",
        "rarity_color": (236, 190, 132), "text_color": (58, 38, 18),
        "bonus": 210, "weight": 60, "palette": "common", "crate": "snow",
        "desc": "Kar Yumurtası'nın sessiz avcısı. Tıklama başına +210 altın.",
    }),
    ("kutup_ayisi", {
        "id": "kutup_ayisi", "name": "Kutup Ayısı", "model": "polarbear", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 400, "weight": 30, "palette": "rare", "crate": "snow",
        "desc": "Karların beyaz devi. Tıklama başına +400 altın.",
    }),
    ("ayaz_ejderi", {
        "id": "ayaz_ejderi", "name": "Ayaz Ejderi", "model": "frostwyrm", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 750, "weight": 10, "palette": "legendary", "crate": "snow",
        "desc": "Ağzından buz püskürten efsanevi ejder. Tıklama başına +750 altın!",
    }),
    ("ayaz_penguen", {
        "id": "ayaz_penguen", "name": "Ayaz Pengueni", "model": "penguin", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 950, "weight": 55, "palette": "mythic", "crate": "frost",
        "desc": "Buz kristalleriyle parlayan mythic penguen. Tıklama başına +950 altın!",
    }),
    ("buzul_foku", {
        "id": "buzul_foku", "name": "Buzul Foku", "model": "seal", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 1400, "weight": 30, "palette": "mythic", "crate": "frost",
        "desc": "Kristal kürklü mythic fok. Tıklama başına +1400 altın!",
    }),
    ("kutup_krali", {
        "id": "kutup_krali", "name": "Kutup Kralı", "model": "polarbear", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 2100, "weight": 15, "palette": "mythic", "crate": "frost",
        "desc": "Ayaz Yumurtası'nın en nadir mythic devi. Tıklama başına +2100 altın!",
    }),
    # ------------------------------------------------------------------ Dijital dünya petleri
    ("python_pet", {
        "id": "python_pet", "name": "Python", "model": "python", "rarity": "rare", "rarity_name": "Nadir",
        "rarity_color": (126, 178, 232), "text_color": (16, 34, 60),
        "bonus": 2800, "weight": 62, "palette": "rare", "crate": "digital",
        "desc": "Dijital Yumurta'nın kod yılanı Python. Tıklama başına +2800 altın.",
    }),
    ("discord_pet", {
        "id": "discord_pet", "name": "Discord", "model": "discord", "rarity": "legendary", "rarity_name": "Efsanevi",
        "rarity_color": (255, 204, 80), "text_color": (62, 38, 4),
        "bonus": 5200, "weight": 30, "palette": "legendary", "crate": "digital",
        "desc": "Mor ışıltılı efsanevi Discord yaratığı. Tıklama başına +5200 altın!",
    }),
    ("ddos_pet", {
        "id": "ddos_pet", "name": "DDOS", "model": "ddos", "rarity": "mythic", "rarity_name": "Mythic",
        "rarity_color": (255, 92, 138), "text_color": (58, 8, 28),
        "bonus": 9800, "weight": 8, "palette": "mythic", "crate": "digital",
        "desc": "Dijital Yumurta'nın mythic kabusu DDOS. Tıklama başına +9800 altın!",
    }),
])

RARITY_ORDER = ["common", "rare", "legendary", "mythic"]
RARITY_LABELS = {"common": "Normal", "rare": "Nadir", "legendary": "Efsanevi", "mythic": "Mythic"}
RARITY_COLORS = {
    "common": (236, 190, 132),
    "rare": (126, 178, 232),
    "legendary": (255, 204, 80),
    "mythic": (255, 92, 138),
}
RARITY_TEXT_COLORS = {
    "common": (58, 38, 18),
    "rare": (16, 34, 60),
    "legendary": (62, 38, 4),
    "mythic": (58, 8, 28),
}

CRATES = OrderedDict([
    ("standart", {
        "id": "standart", "name": "Standart Yumurta Kasası", "cost": EGG_COST,
        "pet_ids": ("tavsan", "gumus_tavsan", "altin_tavsan"),
        "weights": (75, 22, 3),
        "desc": "Ucuz kasa · tavşan çıkarır",
        "accent": (236, 190, 132),
    }),
    ("kraliyet", {
        "id": "kraliyet", "name": "Kraliyet Yumurta Kasası", "cost": ROYAL_EGG_COST,
        "pet_ids": ("tilki", "gumus_tilki", "altin_tilki"),
        "weights": (62, 30, 8),
        "desc": "Tilki çıkarır · yüksek tık gücü",
        "accent": (126, 178, 232),
    }),
    ("forest", {
        "id": "forest", "name": "Forest Crate", "cost": FOREST_EGG_COST,
        "pet_ids": ("maymun", "kaplan", "aslan", "dinozor"),
        "weights": (60, 28, 8, 4),
        "desc": "Maymun, Kaplan, Aslan, Dinozor",
        "accent": (108, 170, 96),
    }),
    ("desert", {
        "id": "desert", "name": "Çöl Yumurtası", "cost": 1500,
        "pet_ids": ("hamam_bocegi", "kirkayak", "akrep", "kum_solucani"),
        "weights": (60, 28, 8, 4),
        "desc": "Hamam Böceği, Kırkayak, Akrep, Kum Solucanı",
        "accent": (228, 168, 96),
    }),
    ("rainforest", {
        "id": "rainforest", "name": "Yağmur Ormanı Kasası", "cost": 3000,
        "pet_ids": ("papagan", "gekko", "anakonda", "ejderha"),
        "weights": (58, 30, 9, 3),
        "desc": "Papağan, Gekko, Anakonda, Ejderha",
        "accent": (86, 180, 120),
    }),
    ("ice", {
        "id": "ice", "name": "Buz Yumurtası", "cost": ICE_EGG_COST,
        "pet_ids": ("penguen", "fok", "mors"),
        "weights": (62, 28, 10),
        "desc": "Penguen, Fok, Mors",
        "accent": (140, 210, 250),
    }),
    ("snow", {
        "id": "snow", "name": "Kar Yumurtası", "cost": SNOW_EGG_COST,
        "pet_ids": ("kar_baykusu", "kutup_ayisi", "ayaz_ejderi"),
        "weights": (60, 30, 10),
        "desc": "Kar Baykuşu, Kutup Ayısı, Ayaz Ejderi",
        "accent": (190, 230, 255),
    }),
    ("frost", {
        "id": "frost", "name": "Ayaz Yumurtası", "cost": FROST_EGG_COST,
        "pet_ids": ("ayaz_penguen", "buzul_foku", "kutup_krali"),
        "weights": (55, 30, 15),
        "desc": "Ayaz Pengueni, Buzul Foku, Kutup Kralı",
        "accent": (110, 190, 255),
    }),
    ("digital", {
        "id": "digital", "name": "Dijital Yumurta", "cost": DIGITAL_EGG_COST,
        "pet_ids": ("python_pet", "discord_pet", "ddos_pet"),
        "weights": (62, 30, 8),
        "desc": "Python, Discord, DDOS",
        "accent": (90, 200, 255),
    }),
])

EGG_CRATE_NAME = CRATES["standart"]["name"]
_PET_BY_RARITY = {"common": "tavsan", "rare": "gumus_tavsan", "legendary": "altin_tavsan"}


# Nadirliğe göre kasa fiyatının satışa dönen yüzdesi (ekonomi dengeli: her rulonun
# beklenen satış getirisi kasa fiyatının ~%10-14'ü; al-sat kâr döngüsü oluşmaz)
SELL_FRACTION = {
    "common": 0.08,
    "rare": 0.15,
    "legendary": 0.30,
    "mythic": 0.60,
}


def _compute_sell_prices() -> dict:
    """Satış fiyatı: kasa fiyatının nadirliğe göre küçük bir yüzdesi."""
    prices: dict[str, int] = {}
    for crate in CRATES.values():
        for pet_id in crate["pet_ids"]:
            rarity = PETS[pet_id]["rarity"]
            frac = SELL_FRACTION.get(rarity, 0.08)
            prices[pet_id] = max(1, int(round(crate["cost"] * frac)))
    for pet_id, fallback in (("sarman", 5), ("gumus_tekir", 15), ("altin_kedi", 60)):
        prices.setdefault(pet_id, fallback)
    return prices


def mythic_rank(rarity: str) -> int:
    return rarity_rank(rarity)


SELL_PRICES = _compute_sell_prices()


def pet_def(pet_id: str) -> dict:
    return PETS.get(pet_id, PETS["tavsan"])


def pet_sell_price(pet) -> int:
    pid = str(pet.get("pet_id", "")) if isinstance(pet, dict) else str(pet)
    return int(SELL_PRICES.get(pet_def(pid)["id"], 30))


def sell_pet(pets: list[dict], equipped: list[str], uid: str) -> tuple[bool, str, int, dict | None]:
    uid = str(uid)
    pet = next((p for p in pets if str(p.get("uid")) == uid), None)
    if pet is None:
        return False, "Bu pet envanterde yok.", 0, None
    price = pet_sell_price(pet)
    pets.remove(pet)
    while uid in equipped:
        equipped.remove(uid)
    name = str(pet.get("name", "Pet"))
    return True, f"{name} {price} altına satıldı.", price, pet


_VISUAL_TABLES = None


def pet_visual(pet) -> tuple[str, str, dict]:
    """Petin (tür, nadirlik, ikon paleti) bilgisini döndürür."""
    global _VISUAL_TABLES
    if _VISUAL_TABLES is None:
        from game import model_defs
        _VISUAL_TABLES = {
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
    pid = str(pet.get("pet_id", "")) if isinstance(pet, dict) else str(pet)
    info = pet_def(pid)
    species = info.get("model", "cat")
    rarity = (pet.get("rarity") if isinstance(pet, dict) else None) or info.get("rarity", "common")
    table = _VISUAL_TABLES.get(species) or _VISUAL_TABLES["cat"]
    palette = table.get(rarity) or table.get("common") or next(iter(table.values()))
    return species, rarity, palette


def pet_def_by_rarity(rarity: str) -> dict:
    return PETS[_PET_BY_RARITY.get(rarity, "tavsan")]


def rarity_rank(rarity: str) -> int:
    try:
        return RARITY_ORDER.index(str(rarity))
    except ValueError:
        return 0


def get_crate(crate_id: str | None) -> dict:
    return CRATES.get(str(crate_id or "standart"), CRATES["standart"])


def crate_odds(crate_id: str) -> dict:
    crate = get_crate(crate_id)
    total = float(sum(crate["weights"])) or 1.0
    out: dict[str, float] = {}
    for pid, weight in zip(crate["pet_ids"], crate["weights"]):
        rarity = PETS[pid]["rarity"]
        out[rarity] = out.get(rarity, 0.0) + weight / total
    return out


def odds_text(crate_id: str) -> str:
    odds = crate_odds(crate_id)
    return "  ·  ".join(f"{RARITY_LABELS[r]} %{round(odds[r] * 100)}"
                        for r in RARITY_ORDER if odds.get(r, 0.0) > 0.0)


def crate_infos() -> list[dict]:
    """İstemciye gönderilen kasa listesi (pet paletleri hariç)."""
    out = []
    for crate in CRATES.values():
        rarest = PETS[crate["pet_ids"][-1]]
        out.append({
            "id": crate["id"], "name": crate["name"], "cost": int(crate["cost"]),
            "desc": crate["desc"], "odds_text": odds_text(crate["id"]),
            "odds": crate_odds(crate["id"]), "accent": list(crate["accent"]),
            "icon": rarest.get("model", "cat"), "icon_pet": rarest["id"],
        })
    return out


def make_pet(pet_id: str, uid: int) -> dict:
    info = pet_def(pet_id)
    return {
        "uid": str(uid),
        "pet_id": info["id"],
        "name": info["name"],
        "rarity": info["rarity"],
        "model": info.get("model", "cat"),
        "bonus": info["bonus"],
    }


def roll_egg(crate_id: str = "standart", rng: random.Random | None = None) -> dict:
    """Seçilen yumurta kasasından pet çeker (nadirlik ağırlıkları kasaya göre)."""
    rng = rng or random
    crate = get_crate(crate_id)
    ids = list(crate["pet_ids"])
    weights = list(crate["weights"])
    chosen = rng.choices(ids, weights=weights, k=1)[0]
    info = PETS[chosen]
    return {
        "pet_id": chosen,
        "name": info["name"],
        "rarity": info["rarity"],
        "rarity_name": info["rarity_name"],
        "bonus": info["bonus"],
        "crate": crate["id"],
        "crate_name": crate["name"],
    }


def egg_odds(crate_id: str = "standart") -> dict:
    return crate_odds(crate_id)


def slot_limit(bonus: int = 0) -> int:
    """Temel yuvaya ek olarak satın alınan pet yuvalarıyla toplam takılabilir sayısı."""
    try:
        bonus = int(bonus)
    except (TypeError, ValueError):
        bonus = 0
    return MAX_EQUIPPED + max(0, bonus)


def slot_cost(bonus: int = 0) -> int:
    """Sonraki pet yuvasının fiyatı: ilk yuva 50K, her alışta 25K artar."""
    try:
        bonus = int(bonus)
    except (TypeError, ValueError):
        bonus = 0
    return int(PET_SLOT_BASE_COST) + max(0, bonus) * int(PET_SLOT_COST_STEP)


def equipped_bonus(pets: list[dict], equipped: list[str], limit: int = MAX_EQUIPPED) -> int:
    by_uid = {str(p.get("uid")): p for p in pets}
    total = 0
    for uid in equipped[:max(0, int(limit))]:
        pet = by_uid.get(str(uid))
        if pet:
            total += int(pet.get("bonus", 0))
    return total


def click_gain(pets: list[dict], equipped: list[str], limit: int = MAX_EQUIPPED) -> int:
    return int(CLICK_BASE) + equipped_bonus(pets, equipped, limit)


def inventory(pets: list[dict], equipped: list[str]) -> list[dict]:
    eq = {str(u) for u in equipped}
    return [p for p in pets if str(p.get("uid")) not in eq]


def equip_pet(pets: list[dict], equipped: list[str], uid: str, limit: int = MAX_EQUIPPED) -> tuple[bool, str]:
    uid = str(uid)
    if uid in equipped:
        return True, "Zaten takılı."
    if not any(str(p.get("uid")) == uid for p in pets):
        return False, "Bu pet envanterde yok."
    if len(equipped) >= int(limit):
        return False, f"En fazla {int(limit)} pet takabilirsin. Önce birini çıkar."
    equipped.append(uid)
    return True, "Pet takıldı."


def strongest_pets(pets: list[dict], limit: int = MAX_EQUIPPED) -> list[str]:
    """Envanterdeki en güçlü petlerin uid'lerini döndürür (bonus desc, sonra nadirlik)."""
    ordered = sorted(
        pets,
        key=lambda p: (-int(p.get("bonus", 0) or 0),
                       -rarity_rank(str(p.get("rarity", "common"))),
                       str(p.get("name", "")), str(p.get("uid", ""))),
    )
    return [str(p.get("uid")) for p in ordered[:max(0, int(limit))] if p.get("uid") is not None]


def unequip_pet(equipped: list[str], uid: str) -> tuple[bool, str]:
    uid = str(uid)
    if uid not in equipped:
        return False, "Bu pet takılı değil."
    equipped.remove(uid)
    return True, "Pet envanterine alındı."
