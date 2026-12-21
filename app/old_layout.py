"""Tidies installs from before the app folder (December 2026), when every file sat in the main folder.

Runs as soon as it's imported (first thing in bot.py, watchdog.py and the setup scripts):
  * moves your settings and downloads (config.json, last_push.json, items.json, your references/ pictures) into app/
  * removes the old copies of Bud's own files from the main folder, once app/ has the new ones
    (ZIP installs only: in a git checkout git already moved them)
Your settings are never deleted, only moved. After the first run there's nothing left to do, so it's instant.
"""
from __future__ import annotations

import os
import shutil

APP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP)

DATA = ("config.json", "last_push.json", "items.json", "installed.json")
# Bud's own files that used to be in the main folder (bot.py stays: old versions start the bot through it)
OLD_FILES = (
    "botctl.ps1", "camera.py", "camera_scene.py", "config.example.json", "config.py", "discord_ui.py",
    "down_alerts.py", "fcm.py", "fetch_items.py", "gemini_art.py", "helpers.py", "panel_ui.py", "premium.py",
    "premium_ui.py", "requirements.txt", "rustplus_client.py", "set_discord.py", "setup_pairing.py",
    "update_ui.py", "updater.py", "watchdog.py", "THIRD_PARTY_NOTICES.md", ".gitattributes", ".gitignore",
)
OLD_DIRS = {
    "rustplus_proto": ("__init__.py", "rustplus.proto", "rustplus_pb2.py"),
    "launcher": ("StartRustBot.cs", "build_launcher.ps1"),
    "tools": ("check_secrets.py",),
    "docs": ("bud-cover.png", "bud-premium-cover.png"),
}
OLD_LAUNCHERS = ("Start Bud.exe", "Start Rust Bot.exe")
# A launcher exe built before the app folder runs botctl.ps1 from the main folder; this passes it on.
FORWARD_PS1 = ("# Old launchers run this file; Bud's controls are in app\\botctl.ps1 now.\r\n"
               "& (Join-Path $PSScriptRoot 'app\\botctl.ps1') @args\r\n")


def _rm(path: str) -> None:
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _rmdir_if_empty(path: str) -> None:
    try:
        os.rmdir(path)
    except OSError:
        pass


def tidy() -> list[str]:
    """Returns what it did, in plain words (empty when there was nothing to do)."""
    done: list[str] = []
    for name in DATA:
        old, new = os.path.join(ROOT, name), os.path.join(APP, name)
        if os.path.isfile(old) and not os.path.exists(new):
            try:
                shutil.move(old, new)
                done.append(f"moved {name} into app")
            except OSError:
                pass

    old_refs, new_refs = os.path.join(ROOT, "references"), os.path.join(APP, "references")
    if os.path.isdir(old_refs):
        os.makedirs(new_refs, exist_ok=True)
        for name in os.listdir(old_refs):
            src, dst = os.path.join(old_refs, name), os.path.join(new_refs, name)
            if name == "README.md":
                _rm(src)
            elif not os.path.exists(dst):
                try:
                    shutil.move(src, dst)
                    done.append(f"moved references/{name} into app")
                except OSError:
                    pass
        _rmdir_if_empty(old_refs)

    # leftovers that are safe to remove in any install (stale process id, Python's cache)
    for name in ("bot.pid", "config.json.tmp", "__pycache__", os.path.join("rustplus_proto", "__pycache__")):
        if os.path.exists(os.path.join(ROOT, name)):
            _rm(os.path.join(ROOT, name))

    if not os.path.isdir(os.path.join(ROOT, ".git")):     # ZIP install: remove the old copies of Bud's files
        removed = 0
        old_launcher = os.path.join(ROOT, "launcher")
        old_exe = any(os.path.exists(os.path.join(ROOT, n)) for n in OLD_LAUNCHERS) or (
            os.path.isdir(old_launcher) and any(n.lower().endswith(".exe") for n in os.listdir(old_launcher)))
        for name in OLD_FILES:
            old, new = os.path.join(ROOT, name), os.path.join(APP, name)
            if not os.path.isfile(old):
                continue
            if name == "botctl.ps1" and old_exe:
                try:
                    with open(old, "w", encoding="utf-8") as f:
                        f.write(FORWARD_PS1)
                except OSError:
                    pass
                continue
            if os.path.exists(new) or name in (".gitattributes", ".gitignore", "THIRD_PARTY_NOTICES.md"):
                _rm(old)
                removed += 1
        for d, files in OLD_DIRS.items():
            for name in files:
                if os.path.isfile(os.path.join(ROOT, d, name)):
                    _rm(os.path.join(ROOT, d, name))
                    removed += 1
            _rmdir_if_empty(os.path.join(ROOT, d))
        site = os.path.join(ROOT, "website")              # the Bud website's source, only needed on GitHub
        try:
            with open(os.path.join(site, "wrangler.toml"), encoding="utf-8") as f:
                ours = 'name = "bud-premium"' in f.read()
        except OSError:
            ours = False
        if ours:
            _rm(site)
            removed += 1
        if removed:
            done.append(f"removed {removed} old copies of Bud's files from the main folder")
    for d in OLD_DIRS:                                  # git checkout: only empty folders are left
        _rmdir_if_empty(os.path.join(ROOT, d))
    return done


try:
    TIDIED = tidy()
except Exception:      # never stop the bot over housekeeping
    TIDIED = []
