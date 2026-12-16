# -*- coding: utf-8 -*-
"""Sessiz otomatik güncelleme.

Oyun açılmadan önce GitHub deposundaki ağacı kontrol eder; yerelde eksik veya
değişmiş dosyaları indirip yerine yazar. Kullanıcıya yalnızca küçük bir ilerleme
çubuğu gösterilir. Ağ/repo hatasında sessizce oyunu normal başlatır.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWNER = os.environ.get("PETSIM_REPO_OWNER", "anomalydevv")
REPO = os.environ.get("PETSIM_REPO_NAME", "PetSimulator")
BRANCHES = ("main", "master")
API = os.environ.get("PETSIM_UPDATE_API", "https://api.github.com").rstrip("/")
RAW = os.environ.get("PETSIM_UPDATE_RAW", "https://raw.githubusercontent.com").rstrip("/")
TIMEOUT = 3.5
EXCLUDE_DIRS = {"logs", "screenshots", "data", "__pycache__", ".cache", ".git"}
EXCLUDE_FILES = {"gonder.bat", "gonder.ps1", "update_state.json"}
EXCLUDE_EXT = {".pyc", ".log", ".tmp"}
_CTX = ssl.create_default_context()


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


def _get_json(url: str):
    req = urllib.request.Request(url, headers={
        "User-Agent": "PetSimulatorUpdater",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": "PetSimulatorUpdater",
        "Cache-Control": "no-cache",
    })
    with urllib.request.urlopen(req, timeout=8, context=_CTX) as resp:
        return resp.read()


def _parse_iso(text: str) -> float | None:
    try:
        s = str(text).strip().replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def fetch_update_plan():
    """(branch, [(rel_path, blob_sha), ...]) döndürür; güncelleme yoksa/çevrimdışıysa None."""
    if os.environ.get("PETSIM_NO_UPDATE") == "1":
        return None
    for branch in BRANCHES:
        try:
            tree = _get_json(f"{API}/repos/{OWNER}/{REPO}/git/trees/{branch}?recursive=1")
        except Exception:
            continue
        commit_time = None
        try:
            commit = _get_json(f"{API}/repos/{OWNER}/{REPO}/commits/{branch}")
            commit_time = _parse_iso(commit["commit"]["committer"]["date"])
        except Exception:
            commit_time = None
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
        # Geliştirici koruması: yerel dosyalar uzak commit'ten belirgin yeniyse dokunma
        if commit_time is not None:
            newest_local = 0.0
            for rel, _sha in blobs:
                p = ROOT / rel
                try:
                    if p.exists():
                        newest_local = max(newest_local, p.stat().st_mtime)
                except OSError:
                    pass
            if newest_local > commit_time + 120.0:
                return None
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
