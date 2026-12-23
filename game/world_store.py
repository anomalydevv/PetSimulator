# -*- coding: utf-8 -*-
"""Dünya kayıtları ve oyuncu profili.

Her dünya `data/worlds/<id>.json` dosyasında saklanır. Dosyada harita
tohumu, altın yığınlarının güncel durumu ve oyuncu kayıtları (isim, altın,
petler, takılı petler, renk) bulunur. Oyuncu kimliği istemcinin sabit
client_id'sine bağlıdır (IP değişse de kayıt korunur); client_id göndermeyen
eski istemcilerde IP anahtarı yedek olarak kullanılır ve ilk bağlantıda
kayıt client_id anahtarına taşınır.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
import uuid
from pathlib import Path

from config import DATA_DIR, MAX_EQUIPPED, WORLD_DIR
from hnet.logging_system import log

_WORLD_ID_RE = re.compile(r"^w_[a-f0-9]{6,12}$")


def now_ts() -> float:
    return time.time()


def sanitize_name(name: object, fallback: str = "Oyuncu", max_len: int = 18) -> str:
    s = str(name or "").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    s = "".join(ch for ch in s if ch.isprintable()).strip()
    s = re.sub(r"\s+", " ", s)
    if not s:
        return fallback
    return s[:max_len]


def sanitize_world_name(name: object, fallback: str = "Yeni Dünya") -> str:
    s = sanitize_name(name, fallback=fallback, max_len=28)
    return s or fallback


def _safe_int(value, fallback: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(fallback)
        except (TypeError, ValueError):
            return 0


_CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _write_json_atomic(path: Path, data: dict) -> None:
    """Atomik + dayanıklı yazma: fsync'li tmp, eski dosyanın .bak yedeği, os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{uuid.uuid4().hex[:6]}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=1))
            fh.flush()
            os.fsync(fh.fileno())
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    try:
        if path.exists():
            shutil.copy2(path, path.with_suffix(".bak"))
    except OSError:
        pass  # yedek alınamazsa yazmaya engel olma
    os.replace(tmp, path)


def _install_fingerprint() -> str:
    """Bu makine/kurulumun sabit izi (kopyalanmış profili ayırt etmek için)."""
    seed = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as k:
            seed = str(winreg.QueryValueEx(k, "MachineGuid")[0] or "")
    except Exception:
        seed = ""
    if not seed:
        try:
            import getpass
            import platform
            seed = f"{platform.node()}|{getpass.getuser()}"
        except Exception:
            return ""
    return hashlib.sha256(("petsimulator-install|" + seed).encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- profil
class Profile:
    """Yerel oyuncu profili: görünen ad ve kalıcı istemci kimliği."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else (DATA_DIR / "profile.json")
        self.lock = threading.RLock()
        self.data = {"name": "Gezgin", "client_id": uuid.uuid4().hex, "last_ip": "",
                     "_install": _install_fingerprint()}
        self.load()

    def load(self) -> None:
        with self.lock:
            try:
                if self.path.exists():
                    raw = json.loads(self.path.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        self.data["name"] = sanitize_name(raw.get("name", "Gezgin"), "Gezgin")
                        cid = str(raw.get("client_id", "")).strip()
                        fp = _install_fingerprint()
                        saved_fp = str(raw.get("_install") or "")
                        changed = False
                        if not _CLIENT_ID_RE.match(cid):
                            cid = uuid.uuid4().hex
                            changed = True
                        elif fp and saved_fp and saved_fp != fp:
                            # Profil başka makineden kopyalanmış: ortak kimlik çakışmasını önle
                            cid = uuid.uuid4().hex
                            changed = True
                        self.data["client_id"] = cid
                        self.data["_install"] = fp or saved_fp
                        if fp and saved_fp != fp:
                            changed = True  # izi damgala (az önce üretilmiş/benimsenen kimlik)
                        self.data["last_ip"] = str(raw.get("last_ip", ""))[:64]
                        if changed:
                            self.save()
                        return
            except (OSError, ValueError) as exc:
                log("WARNING", f"Profil okunamadı, varsayılan kullanılacak: {exc}")
            self.save()

    def save(self) -> None:
        with self.lock:
            try:
                _write_json_atomic(self.path, dict(self.data))
            except OSError as exc:
                log("ERROR", f"Profil kaydedilemedi: {exc}")

    @property
    def name(self) -> str:
        return self.data["name"]

    @property
    def client_id(self) -> str:
        return self.data["client_id"]

    @property
    def last_ip(self) -> str:
        return self.data.get("last_ip", "")

    def set_name(self, name: str) -> str:
        clean = sanitize_name(name, "Gezgin", 16)
        with self.lock:
            self.data["name"] = clean
            self.save()
        return clean

    def set_last_ip(self, ip: str) -> None:
        with self.lock:
            self.data["last_ip"] = str(ip or "")[:64]
            self.save()


# --------------------------------------------------------------------------- dünya deposu
class WorldStore:
    def __init__(self, worlds_dir: Path | None = None):
        self.dir = Path(worlds_dir) if worlds_dir else WORLD_DIR
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    # ------------------------------------------------------------- yollar
    def _path(self, world_id: str) -> Path:
        if not _WORLD_ID_RE.match(str(world_id)):
            raise ValueError("Geçersiz dünya kimliği")
        return self.dir / f"{world_id}.json"

    def exists(self, world_id: str) -> bool:
        try:
            return self._path(world_id).exists()
        except ValueError:
            return False

    # ------------------------------------------------------------- CRUD
    def create_world(self, name: str, seed: int | None = None) -> dict:
        clean = sanitize_world_name(name)
        if seed is None:
            seed = secrets.randbelow(900000) + 100000
        try:
            seed = int(seed) % 1_000_000
            if seed <= 0:
                seed += 1
        except (TypeError, ValueError):
            seed = secrets.randbelow(900000) + 100000
        with self.lock:
            world_id = "w_" + uuid.uuid4().hex[:8]
            while (self.dir / f"{world_id}.json").exists():
                world_id = "w_" + uuid.uuid4().hex[:8]
            ts = now_ts()
            world = {
                "format": 1,
                "id": world_id,
                "name": clean,
                "seed": seed,
                "created": ts,
                "updated": ts,
                "players": {},
                "gold": [],
            }
            _write_json_atomic(self._path(world_id), world)
        log("INFO", f"Dünya oluşturuldu: '{clean}' (kimlik {world_id}, tohum {seed}).")
        return world

    def list_worlds(self) -> list[dict]:
        out = []
        with self.lock:
            for path in sorted(self.dir.glob("w_*.json")):
                try:
                    world = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(world, dict) or not world.get("id"):
                        continue
                    players = world.get("players") or {}
                    gold = world.get("gold") or []
                    total_gold = 0
                    for n in gold:
                        if isinstance(n, dict):
                            try:
                                total_gold += max(0, int(n.get("amount", 0)))
                            except (TypeError, ValueError):
                                pass
                    out.append({
                        "id": world["id"],
                        "name": sanitize_world_name(world.get("name", "Dünya")),
                        "seed": int(world.get("seed", 1) or 1),
                        "created": float(world.get("created", 0.0) or 0.0),
                        "updated": float(world.get("updated", 0.0) or 0.0),
                        "player_count": len(players) if isinstance(players, dict) else 0,
                        "gold_total": total_gold,
                    })
                except (OSError, ValueError) as exc:
                    log("WARNING", f"Dünya dosyası atlandı ({path.name}): {exc}")
        out.sort(key=lambda w: w.get("updated", 0.0), reverse=True)
        return out

    def delete_world(self, world_id: str) -> bool:
        with self.lock:
            try:
                path = self._path(world_id)
            except ValueError:
                return False
            if not path.exists():
                return False
            os.remove(path)
        log("INFO", f"Dünya silindi: {world_id}.")
        return True

    def load_world(self, world_id: str) -> dict | None:
        with self.lock:
            try:
                path = self._path(world_id)
            except ValueError:
                return None
            if not path.exists():
                return None
            world = None
            try:
                world = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                # Ana dosya bozuksa son iyi yedekten (.bak) kurtarmayı dene
                bak = path.with_suffix(".bak")
                try:
                    world = json.loads(bak.read_text(encoding="utf-8"))
                    log("WARNING", f"Dünya dosyası okunamadı ({world_id}): {exc}; .bak yedeğinden yüklendi.")
                except (OSError, ValueError):
                    log("ERROR", f"Dünya yüklenemedi ({world_id}): {exc}")
                    return None
            if not isinstance(world, dict):
                return None
            world.setdefault("players", {})
            world.setdefault("gold", [])
            return world

    # ------------------------------------------------------------- oyuncu kimliği
    def resolve_identity(self, world_id: str, ip: str, requested_name: str,
                         client_id: str | None = None) -> dict:
        """Oyuncuyu sabit client_id ile çözer (yoksa IP yedeği); kayıtlıysa onu döndürür.

        client_id anahtarlı kayıt yoksa eski IP kayıtlı kayıt taşınır (migran).
        Dönen sözlük: name, returning, gold, pets, equipped, next_pet_id, color,
        pet_slot_bonus, achievements, has_skateboard, skate_equipped, save_key,
        client_id, total_players, world_name.
        """
        ip = str(ip or "0.0.0.0")
        cid = str(client_id or "").strip()
        if not _CLIENT_ID_RE.match(cid):
            cid = ""
        key = f"cid:{cid}" if cid else ip
        with self.lock:
            world = self.load_world(world_id)
            if world is None:
                raise FileNotFoundError(f"Dünya bulunamadı: {world_id}")
            players = world.setdefault("players", {})
            rec = players.get(key)
            returning = bool(isinstance(rec, dict) and rec.get("name"))
            if not returning and cid:
                legacy = players.get(ip)
                if isinstance(legacy, dict) and legacy.get("name") and not legacy.get("client_id"):
                    rec = players.pop(ip)
                    rec["client_id"] = cid
                    rec["last_ip"] = ip
                    players[key] = rec
                    returning = True
                    log("INFO", f"Oyuncu kaydı IP anahtarından client_id anahtarına taşındı "
                                f"({world_id}, '{rec.get('name')}').")
            if returning:
                rec["last_seen"] = now_ts()
                name = sanitize_name(rec.get("name"), "Oyuncu", 16)
                rec["name"] = name
                gold = max(0, _safe_int(rec.get("gold", 0), 0))
                pets = [p for p in (rec.get("pets") or []) if isinstance(p, dict)]
                try:
                    pet_slot_bonus = max(0, int(rec.get("pet_slot_bonus", 0) or 0))
                except (TypeError, ValueError):
                    pet_slot_bonus = 0
                equipped = [str(u) for u in (rec.get("equipped") or [])][:MAX_EQUIPPED + pet_slot_bonus]
                valid = {str(p.get("uid")) for p in pets}
                equipped = [u for u in equipped if u in valid]
                next_pet_id = max(1, _safe_int(rec.get("next_pet_id", len(pets) + 1), len(pets) + 1))
                color = abs(_safe_int(rec.get("color", len(players) % 4), len(players) % 4)) % 4
                achievements = [str(a) for a in (rec.get("achievements") or []) if isinstance(a, str)]
                has_skateboard = bool(rec.get("has_skateboard", False))
                skate_equipped = bool(rec.get("skate_equipped", False)) and has_skateboard
                # Kapılar oyuncu başına: eski dünya-geneli bayraklar miras alınmaz
                gate_unlocked = bool(rec.get("gate_unlocked", False))
                ice_gate_unlocked = bool(rec.get("ice_gate_unlocked", False))
                digital_gate_unlocked = bool(rec.get("digital_gate_unlocked", False))
                rec.update({"gold": gold, "pets": pets, "equipped": equipped,
                            "next_pet_id": next_pet_id, "color": color,
                            "pet_slot_bonus": pet_slot_bonus, "achievements": achievements,
                            "has_skateboard": has_skateboard, "skate_equipped": skate_equipped,
                            "gate_unlocked": gate_unlocked, "ice_gate_unlocked": ice_gate_unlocked,
                            "digital_gate_unlocked": digital_gate_unlocked,
                            "client_id": cid or str(rec.get("client_id") or ""), "last_ip": ip})
            else:
                name = sanitize_name(requested_name, "Oyuncu", 16)
                if name == "Oyuncu":
                    name = f"Oyuncu{len(players) + 1}"
                gold = 0
                pets = []
                equipped = []
                next_pet_id = 1
                color = len(players) % 4
                pet_slot_bonus = 0
                achievements = []
                has_skateboard = False
                skate_equipped = False
                gate_unlocked = False
                ice_gate_unlocked = False
                digital_gate_unlocked = False
                rec = {
                    "name": name, "gold": gold, "pets": pets, "equipped": equipped,
                    "next_pet_id": next_pet_id, "color": color,
                    "pet_slot_bonus": pet_slot_bonus, "achievements": achievements,
                    "has_skateboard": has_skateboard, "skate_equipped": skate_equipped,
                    "gate_unlocked": gate_unlocked, "ice_gate_unlocked": ice_gate_unlocked,
                    "digital_gate_unlocked": digital_gate_unlocked,
                    "client_id": cid, "last_ip": ip,
                    "first_seen": now_ts(), "last_seen": now_ts(),
                }
                players[key] = rec
            world["updated"] = now_ts()
            _write_json_atomic(self._path(world_id), world)
        log("INFO", f"Kimlik çözüldü: {ip} -> '{name}' "
                    f"({'kayıtlı isim' if returning else 'yeni kayıt'}, dünya {world_id}).")
        return {
            "name": name, "returning": returning, "gold": gold, "pets": [dict(p) for p in pets],
            "equipped": list(equipped), "next_pet_id": next_pet_id, "color": color,
            "pet_slot_bonus": int(pet_slot_bonus), "achievements": list(achievements),
            "has_skateboard": bool(has_skateboard), "skate_equipped": bool(skate_equipped),
            "gate_unlocked": bool(gate_unlocked), "ice_gate_unlocked": bool(ice_gate_unlocked),
            "digital_gate_unlocked": bool(digital_gate_unlocked),
            "save_key": key, "client_id": cid,
            "total_players": len(players), "world_name": world.get("name", "Dünya"),
        }

    def save_runtime(self, world_id: str, runtime_players: list[dict],
                     gold_records: list[dict], extra: dict | None = None) -> bool:
        """Sunucudaki canlı durumu dünya dosyasına işler (çevrimdışı kayıtlar korunur)."""
        with self.lock:
            world = self.load_world(world_id)
            if world is None:
                log("WARNING", f"Kayıt atlandı; dünya dosyası yok: {world_id}")
                return False
            players = world.setdefault("players", {})
            for p in runtime_players:
                ip = str(p.get("ip", "0.0.0.0"))
                key = str(p.get("save_key") or ip)
                prev = players.get(key, {}) if isinstance(players.get(key), dict) else {}

                def _int_or(fkey, fallback):
                    return _safe_int(p.get(fkey, fallback), fallback)

                pet_slot_bonus = max(0, _int_or("pet_slot_bonus", prev.get("pet_slot_bonus", 0) or 0))
                achievements = [str(a) for a in (p.get("achievements") or prev.get("achievements") or [])
                                if isinstance(a, str)]
                has_skateboard = bool(p.get("has_skateboard", prev.get("has_skateboard", False)))
                skate_equipped = bool(p.get("skate_equipped", prev.get("skate_equipped", False))) and has_skateboard
                players[key] = {
                    "name": sanitize_name(p.get("name"), "Oyuncu", 16),
                    "gold": max(0, _int_or("gold", prev.get("gold", 0) or 0)),
                    "pets": [dict(pet) for pet in (p.get("pets") or [])],
                    "equipped": [str(u) for u in (p.get("equipped") or [])][:MAX_EQUIPPED + pet_slot_bonus],
                    "next_pet_id": max(1, _int_or("next_pet_id", prev.get("next_pet_id", 1) or 1)),
                    "color": abs(_int_or("color", prev.get("color", 0) or 0)) % 4,
                    "pet_slot_bonus": pet_slot_bonus,
                    "achievements": achievements,
                    "has_skateboard": has_skateboard,
                    "skate_equipped": skate_equipped,
                    "gate_unlocked": bool(p.get("gate_unlocked", prev.get("gate_unlocked", False))),
                    "ice_gate_unlocked": bool(p.get("ice_gate_unlocked", prev.get("ice_gate_unlocked", False))),
                    "digital_gate_unlocked": bool(p.get("digital_gate_unlocked", prev.get("digital_gate_unlocked", False))),
                    "client_id": str(p.get("client_id") or prev.get("client_id") or ""),
                    "last_ip": ip,
                    "first_seen": prev.get("first_seen", now_ts()),
                    "last_seen": now_ts(),
                }
            world["gold"] = gold_records
            if extra:
                world.update(extra)
            world["updated"] = now_ts()
            try:
                _write_json_atomic(self._path(world_id), world)
            except OSError as exc:
                log("ERROR", f"Dünya kaydedilemedi ({world_id}): {exc}")
                return False
        return True
