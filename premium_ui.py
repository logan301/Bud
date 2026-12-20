"""Discord side of RustBot Premium: /premium, the key box, and the 'this is a Premium feature' replies."""
from __future__ import annotations

from typing import TYPE_CHECKING

import discord

import premium as P

if TYPE_CHECKING:
    from bot import Bot

GOLD, GREY = 0xF1C40F, 0x555555


def _free_list(bot: "Bot") -> str:
    p = bot.cfg["prefix"]
    return f"`{p}help` `{p}pop` `{p}time`"


def premium_embed(bot: "Bot", note: str = "") -> discord.Embed:
    pm = bot.premium
    if pm.active:
        e = discord.Embed(title="⭐ RustBot Premium is active", color=GOLD,
                          description="Everything is unlocked. Thanks for supporting RustBot!")
        e.add_field(name="Key", value=f"`…{pm.key[-4:]}`" if pm.key else "saved", inline=True)
        if pm.checked_at:
            e.add_field(name="Last checked", value=f"<t:{int(pm.checked_at)}:R>", inline=True)
        if pm.last and not pm.last.definite:
            e.add_field(name="Note", value=f"{pm.last.reason} Premium keeps working for up to 3 days while "
                                           "Gumroad can't be reached.", inline=False)
    else:
        e = discord.Embed(title="RustBot: free version", color=GREY,
                          description=f"**Free:** {_free_list(bot)}\n\n⭐ **Premium unlocks everything else:**\n"
                                      f"{P.FEATURES}")
        e.add_field(name="How to get it", inline=False, value=(
            f"1. {P.buy_text()} (monthly subscription; cancel any time on Gumroad).\n"
            "2. Copy the key from your Gumroad receipt email.\n"
            "3. Press **Enter key** below (bot owner or a server admin), or double-click "
            "**Enter Premium Key.bat** on the PC that runs the bot."))
        if pm.last and not pm.last.ok and pm.key:
            e.add_field(name="Last key check", value=pm.last.reason[:1024], inline=False)
    if note:
        e.set_footer(text=note)
    return e


def locked_embed(bot: "Bot", what: str) -> discord.Embed:
    return discord.Embed(
        title=f"⭐ {what} is a Premium feature", color=GOLD,
        description=f"The free version has {_free_list(bot)}.\n\n**Premium unlocks:** {P.FEATURES}\n\n"
                    f"{P.buy_text()}, then use **/premium** to enter your key.")


def status_locked_embed(bot: "Bot") -> discord.Embed:
    e = locked_embed(bot, "The live status panel")
    e.set_footer(text="This message comes back to life by itself once a Premium key is entered.")
    return e


def buy_view() -> discord.ui.View | None:
    if not P.BUY_URL:
        return None
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Get RustBot Premium", emoji="⭐", url=P.BUY_URL))
    return v


async def send_locked(i: discord.Interaction, bot: "Bot", what: str) -> None:
    """Reply (only visible to whoever asked) that `what` needs Premium, with Buy / Enter key buttons."""
    kwargs = {"embed": locked_embed(bot, what), "view": PremiumView(bot), "ephemeral": True}
    if i.response.is_done():
        await i.followup.send(**kwargs)
    else:
        await i.response.send_message(**kwargs)


class PremiumView(discord.ui.View):
    def __init__(self, bot: "Bot"):
        super().__init__(timeout=600)
        self.bot = bot
        if P.BUY_URL and not bot.premium.active:
            self.add_item(discord.ui.Button(label="Get Premium", emoji="⭐", url=P.BUY_URL))
        enter = discord.ui.Button(label="Change key" if bot.premium.key else "Enter key", emoji="🔑",
                                  style=discord.ButtonStyle.success)
        enter.callback = self.enter
        self.add_item(enter)
        if bot.premium.key:
            remove = discord.ui.Button(label="Remove key", style=discord.ButtonStyle.danger)
            remove.callback = self.remove
            self.add_item(remove)

    async def _allowed(self, i: discord.Interaction) -> bool:
        from update_ui import can_install
        if await can_install(self.bot, i.user):
            return True
        await i.response.send_message("Only the bot's owner or a server admin can change the Premium key.",
                                      ephemeral=True)
        return False

    async def enter(self, i: discord.Interaction) -> None:
        if await self._allowed(i):
            await i.response.send_modal(KeyModal(self.bot))

    async def remove(self, i: discord.Interaction) -> None:
        if not await self._allowed(i):
            return
        was = self.bot.premium.active
        self.bot.premium.remove()
        await i.response.edit_message(embed=premium_embed(self.bot, "Key removed from this bot."),
                                      view=PremiumView(self.bot))
        if was:
            await self.bot.on_premium_change(None)


class KeyModal(discord.ui.Modal, title="Enter your RustBot Premium key"):
    key = discord.ui.TextInput(label="Key (from your Gumroad receipt email)", min_length=8, max_length=100,
                               placeholder="XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX")

    def __init__(self, bot: "Bot"):
        super().__init__()
        self.bot = bot

    async def on_submit(self, i: discord.Interaction) -> None:
        await i.response.defer(ephemeral=True, thinking=True)
        was = self.bot.premium.active
        res = await self.bot.premium.check(str(self.key.value))
        note = "✅ Key accepted - Premium is on." if res.ok else f"❌ {res.reason}"
        await i.followup.send(embed=premium_embed(self.bot, note), view=PremiumView(self.bot), ephemeral=True)
        if self.bot.premium.active != was:
            await self.bot.on_premium_change(res)
