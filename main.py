# -*- coding: utf-8 -*-
"""PetSimulator giriş noktası. Çalıştırma: run.bat veya py main.py"""
from __future__ import annotations


def main():
    try:
        from updater import check_and_update
        check_and_update()
    except Exception:
        pass
    from app import App
    App().run()


if __name__ == "__main__":
    main()
