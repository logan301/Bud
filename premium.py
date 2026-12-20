"""RustBot Premium: the license key check.

The free version has !help, !pop and !time. Everything else needs a RustBot Premium key, bought on Gumroad.
The key lives in premium.key next to this file (never uploaded to git). The bot checks it with Gumroad when it
starts, whenever premium.key changes, and every 6 hours. If Gumroad can't be reached, a key that checked out
in the last 3 days keeps working, so a Gumroad outage doesn't switch off anyone's raid alarms.

This file is covered by the RustBot license (LICENSE): don't remove or get around the key check.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

log = logging.getLogger("premium")

# ---- set these to your Gumroad product (Gumroad -> Products -> your product -> "License key" section) ----
GUMROAD_PRODUCT_ID = ""          # the product_id Gumroad shows next to "Generate a unique license key"
BUY_URL = ""                     # the product's link, e.g. https://yourname.gumroad.com/l/rustbot
# -----------------------------------------------------------------------------------------------------------

VERIFY_URL = "https://api.gumroad.com/v2/licenses/verify"
HERE = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(HERE, "premium.key")
FREE_COMMANDS = {"help", "pop", "time", "premium", "update"}   # /update stays free so everyone gets fixes
MAX_INSTALLS = 5                 # one key works on this many installs (each new install counts as one)
RECHECK_EVERY = 6 * 3600
OFFLINE_GRACE = 3 * 86400        # a key that checked out keeps working this long if Gumroad is unreachable
RETRY_OFFLINE = 300

FEATURES = ("Smart switches, alarms and storage monitors · raid alarm pings with camera snapshots · "
            "TC upkeep · live Discord status panel with buttons · /camera · map · timers · team "
            "logins/deaths/AFK · night warning · team chat ↔ Discord relay · bot-down DMs · multiple servers")


@dataclass
class Check:
    ok: bool
    reason: str                  # plain words for the user
    definite: bool = True        # False = Gumroad couldn't be reached, so we don't know
    email: str = ""
    uses: int = 0


def buy_text() -> str:
    return f"Get it at {BUY_URL}" if BUY_URL else "It isn't on sale yet"


def read_key() -> str:
    try:
        with open(KEY_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def write_key(key: str) -> None:
    if key:
        with open(KEY_FILE, "w", encoding="utf-8") as f:
            f.write(key.strip() + "\n")
    else:
        try:
            os.remove(KEY_FILE)
        except OSError:
            pass


def _key_id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _sig(key: str, until: int) -> str:
    return hmac.new(f"rustbot:{key}".encode(), f"{until}:{_key_id(key)}".encode(), hashlib.sha256).hexdigest()[:32]


def verify(key: str, count_install: bool = False, timeout: float = 15) -> Check:
    """Ask Gumroad whether `key` is a paid, active RustBot Premium key. Blocking (run it in an executor)."""
    key = key.strip()
    if not GUMROAD_PRODUCT_ID:
        return Check(False, "RustBot Premium isn't on sale yet.")
    if not key:
        return Check(False, "No key entered.")
    data = urllib.parse.urlencode({"product_id": GUMROAD_PRODUCT_ID, "license_key": key,
                                   "increment_uses_count": "true" if count_install else "false"}).encode()
    req = urllib.request.Request(VERIFY_URL, data=data, headers={"User-Agent": "RustBot"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code >= 500:
            return Check(False, f"Gumroad is having problems (error {e.code}).", definite=False)
        try:
            body = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return Check(False, f"Gumroad answered with error {e.code}.", definite=False)
    except Exception as e:
        return Check(False, f"Couldn't reach Gumroad ({e.__class__.__name__}).", definite=False)

    if not body.get("success"):
        return Check(False, "That key isn't a valid RustBot Premium key. Copy it again from your Gumroad "
                            "receipt email (or your Gumroad library).")
    p = body.get("purchase") or {}
    uses = int(body.get("uses") or 0)
    email = p.get("email") or ""
    if p.get("refunded") or p.get("chargebacked") or (p.get("disputed") and not p.get("dispute_won")):
        return Check(False, "This key's purchase was refunded or disputed, so it no longer works.", email=email)
    if p.get("subscription_ended_at"):
        return Check(False, "This key's subscription has ended. Subscribe again on Gumroad to turn Premium "
                            "back on.", email=email)
    if p.get("subscription_failed_at"):
        return Check(False, "The last payment for this key failed. Update your card on Gumroad (link in your "
                            "receipt email) and Premium comes back on by itself.", email=email)
    if count_install and uses > MAX_INSTALLS:
        return Check(False, f"This key has already been used on {MAX_INSTALLS} installs, which is the limit. "
                            "Contact the seller through Gumroad if that's wrong.", email=email, uses=uses)
    return Check(True, "Premium is active.", email=email, uses=uses)


def cached_active(cfg: dict, key: str | None = None) -> bool:
    """True if `key` checked out recently enough (no network). Used at startup and by watchdog.py."""
    key = read_key() if key is None else key
    st = cfg.get("premium") or {}
    try:
        until = int(st.get("until", 0))
    except (TypeError, ValueError):
        return False
    return bool(key) and until > time.time() and hmac.compare_digest(str(st.get("sig", "")), _sig(key, until))


class Premium:
    """Premium state for the running bot. `active` is what every premium feature checks."""

    def __init__(self, cfg: dict, save) -> None:
        self.cfg = cfg
        self._save = save
        self.key = read_key()
        self.active = cached_active(cfg, self.key)
        self.last: Check | None = None
        self.checked_at = 0.0
        self._mtime = self._key_mtime()
        self._lock = asyncio.Lock()

    @staticmethod
    def _key_mtime() -> float:
        try:
            return os.path.getmtime(KEY_FILE)
        except OSError:
            return 0.0

    @property
    def state(self) -> dict:
        return self.cfg.setdefault("premium", {})

    async def check(self, key: str | None = None) -> Check:
        """Check `key` (default: the saved one) with Gumroad and update `active`. Saves a new key if it's valid."""
        async with self._lock:
            new_key = key is not None
            key = (key if new_key else read_key()).strip()
            first = bool(key) and self.state.get("activated") != _key_id(key)
            res = await asyncio.get_running_loop().run_in_executor(None, verify, key, first)
            self.last, self.checked_at = res, time.time()
            if res.ok:
                if new_key:
                    write_key(key)
                    self._mtime = self._key_mtime()
                self.key = key
                until = int(time.time() + OFFLINE_GRACE)
                self.state.update(activated=_key_id(key), until=until, sig=_sig(key, until), email=res.email)
                self.active = True
            elif res.definite:
                if not new_key:          # the saved key stopped working; a wrong new key leaves things as they were
                    self.state.update(until=0, sig="")
                    self.active = False
            elif not new_key:            # offline: a recent good check keeps working for a while
                self.active = cached_active(self.cfg, key)
            self._save(self.cfg)
            log.info("Premium check: %s (%s)", "active" if self.active else "free version", res.reason)
            return res

    def remove(self) -> None:
        write_key("")
        self._mtime = 0.0
        self.key = ""
        self.active = False
        self.state.update(until=0, sig="", email="")
        self._save(self.cfg)

    async def loop(self, on_change) -> None:
        """Recheck every few hours, right away when premium.key changes, and every 5 min while offline."""
        while True:
            await asyncio.sleep(60)
            try:
                mtime = self._key_mtime()
                due = time.time() - self.checked_at >= RECHECK_EVERY
                offline = self.last is not None and not self.last.definite
                if mtime != self._mtime or due or (offline and time.time() - self.checked_at >= RETRY_OFFLINE):
                    self._mtime = mtime
                    before = self.active
                    res = await self.check()
                    if self.active != before:
                        await on_change(res)
            except Exception:
                log.exception("premium check")
