# Bud — a Rust+ bot for your team

[![Bud Premium](docs/bud-premium-cover.png)](https://loganverse13.gumroad.com/l/bud)

A self-hosted [Rust+](https://rust.facepunch.com/companion) companion bot. It runs on your own PC, sits in your
team chat and your Discord, and gives you raid alarm pings, smart switch control, a live status panel, camera
snapshots, timers and more.

**Free version:** the basics, free forever. **Bud Premium:** everything, as a monthly subscription.

### ⭐ [Get Bud Premium](https://loganverse13.gumroad.com/l/bud)

📺 **Video guide:** [How to install and use Bud](https://youtu.be/8-s49CkWsYg) (3 minutes)

> Unofficial. Not affiliated with Facepunch Studios. It only uses the official Rust+ companion API
> (the same one the Rust+ phone app uses), so it doesn't touch the game client.

## Free vs Premium

| | Free | ⭐ Premium |
|---|:---:|:---:|
| `!pop` player count and queue | ✅ | ✅ |
| `!time` in-game time and time until day/night | ✅ | ✅ |
| `!help` | ✅ | ✅ |
| Updates from Discord and crash auto-restart | ✅ | ✅ |
| **Raid alarm pings** in Discord, with up to 3 camera snapshots | | ✅ |
| **Smart switches** from team chat or Discord buttons | | ✅ |
| **Storage monitors** and **TC upkeep** | | ✅ |
| **Live status panel** in Discord with buttons (switches, cameras, alarms, timers, team, settings) | | ✅ |
| **`/camera`** snapshots from CCTV, PTZ cameras, drones and turrets (plus optional AI style) | | ✅ |
| **Team alerts**: logins, logouts and deaths | | ✅ |
| `!team`, `!afk`, `!events`, `!wipe`, `!leader` | | ✅ |
| **Timers** announced in chat (`!timer 1h30m raid`) | | ✅ |
| **Night warning** about a minute before night and day | | ✅ |
| **Map** image in Discord | | ✅ |
| Team chat ↔ Discord relay | | ✅ |
| **Bot down DMs** if it loses the server or crashes | | ✅ |
| More than one paired server (`!servers`, `!server`) | | ✅ |

Premium is a monthly subscription on Gumroad; the price is on the
[store page](https://loganverse13.gumroad.com/l/bud). Cancel any time.

## Setup guide

### What you need

- Windows 10/11 (Linux works too, [see below](#linux))
- [Python 3.11+](https://www.python.org/downloads/): tick **"Add python.exe to PATH"** when installing
- Google Chrome or Microsoft Edge (only for the one-time Steam login)
- A Steam account that owns Rust
- A Discord server for the Discord features (optional, but most Premium features post there)

### Step 1: Install the bot

Prefer watching? Here's the [3-minute video guide](https://youtu.be/8-s49CkWsYg).

1. Download this repo (**Code → Download ZIP**) and unzip it somewhere permanent, e.g. `C:\Bud`.
2. Double-click **`install.bat`**. It:
   - creates a private Python environment (`.venv`) and installs the packages
   - downloads Rust item names
   - opens a browser window for the **Steam login**. Log in, and when Facepunch shows its
     third-party app warning, read it and click Continue yourself to allow Rust+.
   - asks if you want to set up Discord now (see step 2)
   - asks if you have a Premium key (see step 3)
3. Double-click **`Start Bot.bat`**. A window titled "Bud" opens with the log. Keep it open
   (closing it stops the bot).
4. In Rust: **ESC → Rust+ → Pair with Server**. The bot connects and says hello in team chat.
5. To pair devices (Premium), hold **E** on a smart switch / smart alarm / storage monitor / camera → **Pair**.

### Step 2: Connect Discord (optional)

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) → **New Application**.
2. **Bot** tab → **Reset Token** → copy the token. Turn on **Message Content Intent**.
3. **OAuth2 → URL Generator**: scopes `bot` + `applications.commands`; permissions *View Channels*,
   *Send Messages*, *Embed Links*, *Attach Files*, *Read Message History*. Open the URL and add the bot to
   your server.
4. In Discord, enable **Developer Mode** (Settings → Advanced), right-click your channel → **Copy Channel ID**.
5. Run `.venv\Scripts\python set_discord.py` (token input is hidden) or put both into `config.json` under
   `"discord"`, then restart the bot.

By default Discord only gets replies to commands typed in Discord. With Premium, turn on *Post events* or
*Relay team chat* (⚙️ Settings under `/status`) if you want alerts or team chat copied there too.

### Step 3: Get Premium and enter your key

1. Buy **[Bud Premium on Gumroad](https://loganverse13.gumroad.com/l/bud)**.
2. Gumroad emails you a **license key** (it's also in your Gumroad library). Copy it.
3. Enter it **one** of these ways:
   - **In Discord:** type `/premium` → **Enter key** → paste → Submit. Only the bot's owner or a server
     admin can do this, and only you see the reply.
   - **On the PC that runs the bot:** double-click **`Enter Premium Key.bat`** and paste the key.
   - **Linux:** `./rustbot.sh premium`
4. That's it. The bot checks the key with Gumroad and says "Bud Premium is on" in team chat and Discord.
   No restart needed.

`!premium` in team chat or `/premium` in Discord shows whether the bot has Premium.

### Everyday scripts

| Script | What it does |
|---|---|
| `Start Bot.bat` | Starts the bot in its own window |
| `Stop Bot.bat` | Stops it |
| `Restart Bot.bat` | Restart (after changing `config.json`) |
| `Is Bot Running.bat` | Shows if it's running |
| `Enter Premium Key.bat` | Enter or change your Bud Premium key |
| `Log In Again (every 14 days).bat` | Facepunch's Rust+ login expires after ~14 days. Run this to log in again |

Optional: run `launcher\build_launcher.ps1` to build a double-clickable **Start Bud.exe**.

### Linux

```bash
git clone https://github.com/logan301/RustBot.git && cd RustBot   # or download the ZIP
chmod +x rustbot.sh
./rustbot.sh install     # Python packages, Steam login, optional Discord and Premium key
./rustbot.sh start       # runs in the background and restarts itself after a crash
```

`./rustbot.sh stop | restart | status | log | login | discord | premium` do what they say (`login` every
~14 days). Needs Python 3.11+ with venv (`sudo apt install python3 python3-venv`). The Steam login opens Chrome
or Chromium, so on a server with no screen, log in on a desktop PC and copy `config.json` over.

## Premium FAQ

- **How do I cancel?** Use the link in your Gumroad receipt email (or your Gumroad library). Premium keeps
  working until the end of the month you paid for.
- **My payment failed.** Update your card on Gumroad. Premium switches itself back on at the next check
  (within 6 hours).
- **Can I use one key on more than one bot?** A key is for one team's bot. It works on up to 5 installs, so
  moving to a new PC or reinstalling is fine.
- **What if my internet or Gumroad is down?** A key that checked out in the last 3 days keeps working.
- **Where is my key stored?** In `premium.key` in the bot's folder. Don't share it. Updates never touch it.
- **Does my key give access to the code?** No. Premium unlocks features in the bot you already have.

## Commands

Type them in team chat with the prefix (`!` by default) or in the Discord channel.
`!help <command>` / `/help <command>` explains any command. ⭐ = Premium.

| Command | Description |
|---|---|
| `help [command]` | List commands or explain one |
| `pop` | Player count and queue |
| `time` | In-game time and real time until day/night |
| `premium` | Shows whether this bot has Premium |
| ⭐ `wipe` | Time since the last wipe |
| ⭐ `team` / `online` | Teammates: online, alive, grid, leader |
| ⭐ `afk` | Teammates who haven't moved for 5+ minutes |
| ⭐ `events` | Last 5 events (logins, deaths, alarms) |
| ⭐ `sw <name> [on\|off]` | Toggle a smart switch (partial names work) |
| ⭐ `switches` / `alarms` / `monitors` / `entities` | List paired devices |
| ⭐ `sm <name>` | Storage monitor contents (+ upkeep on a TC) |
| ⭐ `upkeep` | Upkeep time on every monitored TC |
| ⭐ `leader` | Make yourself team leader (the bot's account must be leader) |
| ⭐ `rename <id> <name>` | Rename a paired device |
| ⭐ `servers` / `server <n>` | List / switch paired servers |
| ⭐ `timer <time> [label]` / `timers` | Countdown timers announced in chat, e.g. `!timer 1h30m raid` |
| ⭐ `map` | Server map image (Discord only) |
| ⭐ `/alarm` | Discord panel: who gets pinged when a raid alarm goes off, and which cameras (max 3) to snapshot |
| ⭐ `/status` | Pinned status message (pop, day/night, wipe, team online, recent events) that updates every minute, with buttons for Switches, Cameras, Alarms, Timers, Team and Settings. `/status remove` deletes it |
| ⭐ `/camera <id> [style]` | Camera snapshot (see below) |
| `/premium` | See what Premium unlocks, or enter your key |
| `/update` | Check GitHub for a newer Bud and install it (owner or server admin) |

The **night warning** (⭐) is automatic. Turn it off, or also post it in Discord, with ⚙️ Settings under
`/status` (*Night warning* / *Night warning in Discord*) or `notify.night_warning` /
`notify.night_warning_discord` in `config.json`.

**Bot down DMs** (⭐) go to whoever owns the Discord bot application (or the user ids in `down_alerts.users`).
Turn them off with ⚙️ Settings → *Bot down DMs*. `Start Bot.bat` runs the bot through `watchdog.py`, which
restarts it after a crash (it gives up after 5 crashes in 10 minutes). Nothing can alert you if the whole PC
is off.

**Updates** (free): when there's a new version on GitHub the bot asks in Discord and installs it with one
button (your settings, logins and Premium key are kept). `/update` checks right away.

## What Rust+ no longer allows

Facepunch's Power Trip update (6 Aug 2026) stopped sending **vending machines and world events** (Cargo Ship,
Patrol Helicopter, Chinook/oil rig, Travelling Vendor) to every Rust+ app and bot; locked crates and explosions
were already removed in 2023. So Bud has no shop search or event alerts. No Rust+ bot can offer them
without reading the game client, which can get you banned.

## Cameras (⭐)

Set a camera's ID in game (hold **E** on it), then use `/camera <id>` in Discord.

- Rust+ only shows cameras while **your character is offline** (left the server).
- Monument cameras can't be viewed.
- Facepunch doesn't allow extensive automation of cameras through Rust+, so Bud only looks at cameras
  when you ask (`/camera`) or when a raid alarm goes off (max 3 cameras, with the alarm cooldown).
- The picture is rebuilt from Rust+'s low-resolution depth data. It's not a real screenshot.
  With **Rust+ premium** (Facepunch's, separate from Bud Premium) the bot also gets the objects in view, so
  walls/foundations are drawn with their real building grade, and each player's pose and clothing is listed.

### `style:ai` (optional, free AI)

`/camera <id> style:ai` sends the bot's picture to an AI image model that repaints it to look like Rust,
keeping the layout. It can invent details, so the accurate view is always shown next to it.

**Free option: Cloudflare Workers AI** (~80 pictures/day free, no card):
1. Create a free account at <https://dash.cloudflare.com/sign-up>.
2. Dashboard → **Workers AI** → **Use REST API**: copy the **Account ID** and click
   **Create a Workers AI API Token**.
3. Put both into `config.json` → `"cloudflare": {"account_id": "...", "api_token": "..."}`.

Alternative: Google Gemini (`"gemini": {"api_key": "..."}`). Needs billing enabled for image generation.

Optional: put your own Rust screenshots in `references/` to help the AI (see `references/README.md`).

## Configuration

`config.json` is created on first run (see `config.example.json` for every option). The bot reads it at
start, so restart after editing. **Never share `config.json`, `last_push.json` or `premium.key`**. They contain
your Rust+, Discord and AI tokens and your Premium key.

## Play fair

- The bot rate-limits itself to stay within Facepunch's Rust+ limits. Don't remove that.
- Don't use other people's tokens, and don't use the bot to spam team chat or Discord.
- Only use it on your own account.

## Credits

Written with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding assistant.

Built on the Rust+ protocol from [rustplus.js](https://github.com/liamcottle/rustplus.js) (MIT); camera
decoder ported from [RustPlusApi](https://github.com/HandyS11/RustPlusApi) (MIT). Item names from
[rustplusplus](https://github.com/alexemanuelol/rustplusplus) (downloaded at install). See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

Bud is free to download and use, and Premium needs a paid key. You may not remove the key check or share
copies. See [LICENSE](LICENSE) for the full terms. Versions released before Bud Premium stay under the MIT
license they were released with.
