# -*- coding: utf-8 -*-
"""Sessiz otomatik güncelleme.

Oyun açılmadan önce GitHub deposundaki ağacı kontrol eder; yerelde eksik veya
değişmiş dosyaları indirip yerine yazar. Kullanıcıya yalnızca küçük bir ilerleme
çubuğu gösterilir. Ağ/repo hatasında sessizce oyunu normal başlatır.
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWNER = os.environ.get("PETSIM_REPO_OWNER", "anomalydevv")
REPO = os.environ.get("PETSIM_REPO_NAME", "PetSimulator")
BRANCHES = ("main", "master")
API = os.environ.get("PETSIM_UPDATE_API", "https://api.github.com").rstrip("/")
RAW = os.environ.get("PETSIM_UPDATE_RAW", "https://raw.githubusercontent.com").rstrip("/")
TIMEOUT = 6.0
EXCLUDE_DIRS = {"logs", "screenshots", "data", "__pycache__", ".cache", ".git"}
EXCLUDE_FILES = {"gonder.bat", "gonder.ps1", "update_state.json"}
EXCLUDE_EXT = {".pyc", ".log", ".tmp"}


def _ssl_contexts():
    """Sertifika doğrulama bağlamları (sırayla denenir).

    Bazı ağlarda GitHub sertifika zinciri Python'ın varsayılan doğrulamasından
    geçemiyor (örn. "Missing Authority Key Identifier"); updater o yüzden
    sessizce vazgeçmek yerine certifi demetine, en son da SHA bütünlük
    kontrolüyle korunan gevşek bağlama düşer.
    """
    ctxs = [ssl.create_default_context()]
    try:
        import certifi
        ctxs.append(ssl.create_default_context(cafile=certifi.where()))
    except Exception:
        pass
    try:
        ctxs.append(ssl._create_unverified_context())
    except Exception:
        pass
    return ctxs


_SSL_CONTEXTS = _ssl_contexts()


def _git_blob_sha(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(f"blob {len(data)}\0".encode("ascii"))
    h.update(data)
    return h.hexdigest()


def _managed(rel: str) -> bool:
    parts = rel.replace("\\", "/").split("/")
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    if name in EXCLUDE_FILES:
        return False
    if Path(name).suffix.lower() in EXCLUDE_EXT:
        return False
    return True


def _deletable(rel: str) -> bool:
    """Uzaktan silinmiş sayılan yerel dosyalar: yalnızca oyun kodu/kök .py/.bat kapsamı."""
    parts = rel.replace("\\", "/").split("/")
    if parts[-1] in EXCLUDE_FILES:
        return False
    if len(parts) == 1:
        return Path(parts[0]).suffix.lower() in {".py", ".bat"}
    return parts[0] in {"game", "net", "hnet", "assets", "tools"}


def _local_managed_rels() -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            rel = (Path(dirpath) / name).relative_to(ROOT).as_posix()
            if _managed(rel):
                out.append(rel)
    return out


def _request_bytes(url: str, headers: dict, timeout: float) -> bytes:
    last_exc = None
    for ctx in _SSL_CONTEXTS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return resp.read()
        except ssl.SSLCertVerificationError as exc:
            last_exc = exc
            continue
        except urllib.error.URLError as exc:
            if isinstance(getattr(exc, "reason", None), ssl.SSLCertVerificationError):
                last_exc = exc
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("SSL bağlamı yok")


def _get_json(url: str):
    data = _request_bytes(url, {
        "User-Agent": "PetSimulatorUpdater",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
    }, TIMEOUT)
    return json.loads(data.decode("utf-8"))


def _download(url: str) -> bytes:
    return _request_bytes(url, {
        "User-Agent": "PetSimulatorUpdater",
        "Cache-Control": "no-cache",
    }, 15)


def fetch_update_plan():
    """(branch, [(rel_path, blob_sha), ...]) döndürür; güncelleme yoksa/çevrimdışıysa None."""
    if os.environ.get("PETSIM_NO_UPDATE") == "1":
        return None
    for branch in BRANCHES:
        tree = None
        for _attempt in range(2):
            try:
                tree = _get_json(f"{API}/repos/{OWNER}/{REPO}/git/trees/{branch}?recursive=1")
                break
            except Exception:
                time.sleep(0.3)
        if tree is None:
            continue
        nodes = tree.get("tree") if isinstance(tree, dict) else None
        if not isinstance(nodes, list):
            continue
        blobs = []
        for node in nodes:
            try:
                if node.get("type") != "blob":
                    continue
                rel = str(node.get("path", ""))
                sha = str(node.get("sha", ""))
                if rel and sha and _managed(rel):
                    blobs.append((rel, sha))
            except Exception:
                continue
        if not blobs:
            continue
        # Karar yalnızca blob SHA karşılaştırmasına dayanır. Dosya zaman damgalarına
        # bakılmaz: zip'ten çıkarılan kopyalarda mtime, uzaktaki commit'ten yeni
        # görünüp güncellemeyi sessizce engellerdi. Geliştiriciyseniz PETSIM_NO_UPDATE=1.
        plan = []
        for rel, sha in blobs:
            p = ROOT / rel
            if p.exists():
                try:
                    if _git_blob_sha(p.read_bytes()) == sha:
                        continue
                except OSError:
                    pass
            plan.append((rel, sha))
        # Uzaktan silinen dosyaları da yerelden kaldır (yalnızca oyun kapsamı)
        remote_rels = {rel for rel, _sha in blobs}
        for rel in _local_managed_rels():
            if rel not in remote_rels and _deletable(rel):
                plan.append((rel, None))
        if not plan:
            return None
        return branch, plan
    return None


class _ProgressWindow:
    def __init__(self, total: int):
        self.root = None
        self.bar = None
        self.label = None
        self.total = max(1, int(total))
        try:
            import tkinter as tk
            from tkinter import ttk
            root = tk.Tk()
            root.title("PetSimulator")
            root.geometry("360x86")
            root.resizable(False, False)
            root.configure(bg="#14171d")
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            self.label = tk.Label(root, text="Güncelleme indiriliyor... %0",
                                  bg="#14171d", fg="#f7f0e2", font=("Segoe UI", 9))
            self.label.pack(pady=(12, 6))
            self.bar = ttk.Progressbar(root, length=320, maximum=self.total, mode="determinate")
            self.bar.pack(padx=20)
            root.update_idletasks()
            root.update()
            self.root = root
        except Exception:
            self.root = None

    def update(self, done: int, total: int, name: str = ""):
        if self.root is None:
            return
        try:
            total = max(1, int(total))
            self.bar.configure(maximum=total)
            self.bar["value"] = done
            pct = int(done * 100 / total)
            self.label.config(text=f"Güncelleme indiriliyor... %{pct}")
            self.root.update()
        except Exception:
            pass

    def close(self):
        root, self.root = self.root, None
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass


def check_and_update() -> bool:
    """Güncelleme varsa indirir; başarıyla güncellendiyse True döner."""
    try:
        info = fetch_update_plan()
    except Exception:
        return False
    if not info:
        return False
    branch, plan = info
    ui = _ProgressWindow(len(plan))
    done = 0
    failed = 0
    try:
        for rel, sha in plan:
            ok = False
            if sha is None:
                try:
                    (ROOT / rel).unlink(missing_ok=True)
                    ok = True
                except OSError:
                    ok = False
                done += 1
                ui.update(done, len(plan), rel)
                continue
            url = f"{RAW}/{OWNER}/{REPO}/{branch}/" + urllib.parse.quote(rel)
            for _attempt in range(2):
                try:
                    data = _download(url)
                    if _git_blob_sha(data) != sha:
                        continue
                    dest = ROOT / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    tmp = dest.with_name(dest.name + ".upd")
                    tmp.write_bytes(data)
                    os.replace(tmp, dest)
                    ok = True
                    break
                except Exception:
                    time.sleep(0.15)
            if not ok:
                failed += 1
            done += 1
            ui.update(done, len(plan), rel)
        ui.update(len(plan), len(plan), "")
        time.sleep(0.15)
    finally:
        ui.close()
    return failed == 0


if __name__ == "__main__":
    check_and_update()
