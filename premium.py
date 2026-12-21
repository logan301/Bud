"""Bud Premium: has this bot's Steam account bought Premium?

The free version has !help, !pop and !time. Everything else needs Bud Premium, a one-time purchase on the Bud
website with PayPal. The buyer enters their Steam ID at checkout, and Bud asks the website "does my Steam ID have Premium?"
when it starts, every 30 minutes while it's on the free version (every 30 seconds for a while after someone
opens the buy link), and every 6 hours once it has Premium. If the website can't be reached, Premium that was
confirmed in the last 3 days keeps working, so an outage doesn't switch off anyone's raid alarms.

Right now ENABLED is False: Bud is completely free, nothing is locked and the website is never asked.
Set it to True to bring back the free version + paid Premium.

This file is covered by the Bud license (LICENSE): don't remove or get around the Premium check.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

log = logging.getLogger("premium")

ENABLED = False                                # False = every feature is free (Premium switched off)
SITE = "https://bud-premium.logan-atkins19.workers.dev"        # the Bud website (checkout + "has this Steam ID paid?")
PRICE_TEXT = "$5 once"                         # shown in Discord / team chat; the website has the real price
FREE_COMMANDS = {"help", "pop", "time", "premium", "update"}   # /update stays free so everyone gets fixes
RECHECK_PREMIUM = 6 * 3600
RECHECK_FREE = 30 * 60
FAST_EVERY, FAST_FOR = 30, 30 * 60             # after someone opens the buy link: check every 30 s for 30 min
OFFLINE_GRACE = 3 * 86400
RETRY_OFFLINE = 300

FEATURES = ("Smart switches, alarms and storage monitors · raid alarm pings with camera snapshots · "
            "TC upkeep · live Discord status panel with buttons · /camera · map · timers · team "
            "logins/deaths/AFK · night warning · team chat ↔ Discord relay · bot-down DMs · multiple servers")


@dataclass
class Check:
    ok: bool
    reason: str                  # plain words for the user
    definite: bool = True        # False = the website couldn't be reached, so we don't know
    until: int = 0


def steam_id(cfg: dict) -> str:
    """The Steam account Bud runs on: from the paired server, else from the Steam login token."""
    servers = cfg.get("servers") or {}
    for s in [servers.get(cfg.get("active_server", "")) or {}, *servers.values()]:
        sid = str(s.get("player_id") or "")
        if sid.startswith("7656119") and len(sid) == 17:
            return sid
    try:
        part = str(cfg.get("rustplus_auth_token") or "").split(".")[0]
        data = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        sid = str(data.get("steamId") or "")
        return sid if sid.startswith("7656119") and len(sid) == 17 else ""
    except Exception:
        return ""


def buy_url(cfg: dict) -> str:
    sid = steam_id(cfg)
    return f"{SITE}/?steam={sid}" if sid else SITE


def buy_text(cfg: dict) -> str:
    return f"Get it at {buy_url(cfg)}"


def verify(sid: str, timeout: float = 15) -> Check:
    """Ask the Bud website whether Steam ID `sid` has Premium. Blocking (run it in an executor)."""
    if not sid:
        return Check(False, "Bud doesn't know its Steam account yet - finish the Steam login (install) first.")
    req = urllib.request.Request(f"{SITE}/api/check?{urllib.parse.urlencode({'steam': sid})}",
                                 headers={"User-Agent": "Bud"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code >= 500:
            return Check(False, f"The Bud website is having problems (error {e.code}).", definite=False)
        return Check(False, f"The Bud website answered with error {e.code}.", definite=False)
    except Exception as e:
        return Check(False, f"Couldn't reach the Bud website ({e.__class__.__name__}).", definite=False)
    if body.get("active"):
        return Check(True, "Premium is active.", until=int(body.get("until") or 0))
    status = body.get("status")
    if status == "PENDING":
        return Check(False, "PayPal is still processing the payment. Premium turns on by itself once it goes "
                            "through.")
    if status == "REFUNDED":
        return Check(False, "The Premium payment was refunded.")
    if status in ("DECLINED", "FAILED"):
        return Check(False, "The PayPal payment didn't go through. Nothing was charged; try buying again.")
    return Check(False, "This Steam account doesn't have Premium.")


def _sig(sid: str, until: int) -> str:
    return hmac.new(f"bud:{sid}".encode(), f"{until}".encode(), hashlib.sha256).hexdigest()[:32]


def cached_active(cfg: dict) -> bool:
    """True if Premium was confirmed recently for this Steam account (no network). Used at startup and by watchdog.py."""
    if not ENABLED:
        return True
    sid = steam_id(cfg)
    st = cfg.get("premium") or {}
    try:
        until = int(st.get("until", 0))
    except (TypeError, ValueError):
        return False
    return bool(sid) and until > time.time() and hmac.compare_digest(str(st.get("sig", "")), _sig(sid, until))


class Premium:
    """Premium state for the running bot. `active` is what every premium feature checks."""

    def __init__(self, cfg: dict, save) -> None:
        self.cfg = cfg
        self._save = save
        self.active = cached_active(cfg)          # always True while Premium is switched off (ENABLED = False)
        self.last: Check | None = None
        self.checked_at = 0.0
        self.fast_until = 0.0
        self._sid = steam_id(cfg)
        self._lock = asyncio.Lock()

    @property
    def state(self) -> dict:
        return self.cfg.setdefault("premium", {})

    def watch(self) -> None:
        """Someone is looking at the buy link: check often for a while so Premium turns on right after paying."""
        if ENABLED and not self.active:
            self.fast_until = time.time() + FAST_FOR

    async def check(self) -> Check:
        if not ENABLED:
            self.active, self.last, self.checked_at = True, Check(True, "Bud is free: everything is unlocked."), time.time()
            return self.last
        async with self._lock:
            sid = steam_id(self.cfg)
            self._sid = sid
            res = await asyncio.get_running_loop().run_in_executor(None, verify, sid)
            self.last, self.checked_at = res, time.time()
            if res.ok:
                until = int(time.time() + OFFLINE_GRACE)
                self.state.update(until=until, sig=_sig(sid, until))
                self.active = True
                self.fast_until = 0.0
            elif res.definite:
                self.state.update(until=0, sig="")
                self.active = False
            else:                        # website unreachable: a recent confirmation keeps working for a while
                self.active = cached_active(self.cfg)
            self._save(self.cfg)
            log.info("Premium check for %s: %s (%s)", sid or "?", "active" if self.active else "free version",
                     res.reason)
            return res

    def _due(self) -> bool:
        now = time.time()
        since = now - self.checked_at
        if steam_id(self.cfg) != self._sid:                      # Steam account changed (new login / pairing)
            return True
        if self.last is not None and not self.last.definite:
            return since >= RETRY_OFFLINE
        if not self.active and now < self.fast_until:
            return since >= FAST_EVERY
        return since >= (RECHECK_PREMIUM if self.active else RECHECK_FREE)

    async def loop(self, on_change) -> None:
        if not ENABLED:
            return
        while True:
            await asyncio.sleep(10)
            try:
                if self._due():
                    before = self.active
                    res = await self.check()
                    if self.active != before:
                        await on_change(res)
            except Exception:
                log.exception("premium check")
