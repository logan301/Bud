"""Discord side of Bud Premium: /premium and the 'this is a Premium feature' replies."""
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
    sid = P.steam_id(bot.cfg)
    if pm.active:
        e = discord.Embed(title="⭐ Bud Premium is active", color=GOLD,
                          description="Everything is unlocked. Thanks for supporting Bud!")
        if pm.checked_at:
            e.add_field(name="Last checked", value=f"<t:{int(pm.checked_at)}:R>", inline=True)
        if pm.last and not pm.last.definite:
            e.add_field(name="Note", value=f"{pm.last.reason} Premium keeps working for up to 3 days while "
                                           "the Bud website can't be reached.", inline=False)
    else:
        e = discord.Embed(title="Bud: free version", color=GREY,
                          description=f"**Free:** {_free_list(bot)}\n\n⭐ **Premium unlocks everything else:**\n"
                                      f"{P.FEATURES}")
        e.add_field(name="How to get it", inline=False, value=(
            f"Press **Get Premium**, pay {P.PRICE_TEXT} with PayPal or a card, and that's it: Bud turns Premium "
            "on by itself within a minute. Your Steam account is already filled in on the page. One payment, "
            "yours forever. No subscription."))
        if pm.last and not pm.last.ok and pm.last.reason and "doesn't have Premium" not in pm.last.reason:
            e.add_field(name="Last check", value=pm.last.reason[:1024], inline=False)
    e.add_field(name="Steam account", value=f"`{sid}`" if sid else "unknown (finish the Steam login)", inline=True)
    if note:
        e.set_footer(text=note)
    return e


def locked_embed(bot: "Bot", what: str) -> discord.Embed:
    return discord.Embed(
        title=f"⭐ {what} is a Premium feature", color=GOLD,
        description=f"The free version has {_free_list(bot)}.\n\n**Premium unlocks:** {P.FEATURES}\n\n"
                    f"Press **Get Premium**, pay {P.PRICE_TEXT}, and Bud unlocks itself within a minute. No subscription.")


def status_locked_embed(bot: "Bot") -> discord.Embed:
    e = locked_embed(bot, "The live status panel")
    e.set_footer(text="This message comes back to life by itself once Premium is on.")
    return e


def buy_view(bot: "Bot") -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Get Premium", emoji="⭐", url=P.buy_url(bot.cfg)))
    return v


async def send_locked(i: discord.Interaction, bot: "Bot", what: str) -> None:
    """Reply (only visible to whoever asked) that `what` needs Premium, with the buy button."""
    bot.premium.watch()
    kwargs = {"embed": locked_embed(bot, what), "view": PremiumView(bot), "ephemeral": True}
    if i.response.is_done():
        await i.followup.send(**kwargs)
    else:
        await i.response.send_message(**kwargs)


class PremiumView(discord.ui.View):
    def __init__(self, bot: "Bot"):
        super().__init__(timeout=1800)
        self.bot = bot
        if not bot.premium.active:
            self.add_item(discord.ui.Button(label="Get Premium", emoji="⭐", url=P.buy_url(bot.cfg)))
            paid = discord.ui.Button(label="I've paid - check now", emoji="🔄", style=discord.ButtonStyle.secondary)
            paid.callback = self.check_now
            self.add_item(paid)

    async def check_now(self, i: discord.Interaction) -> None:
        await i.response.defer(ephemeral=True, thinking=True)
        was = self.bot.premium.active
        res = await self.bot.premium.check()
        if res.ok:
            note = "✅ Premium is on!"
        elif not res.definite:
            note = f"⚠️ {res.reason} Try again in a minute."
        else:
            note = "Not yet. PayPal can take a minute; Bud keeps checking by itself."
            self.bot.premium.watch()
        await i.followup.send(embed=premium_embed(self.bot, note), view=PremiumView(self.bot), ephemeral=True)
        if self.bot.premium.active != was:
            await self.bot.on_premium_change(res)
