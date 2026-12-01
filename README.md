# Discord Ticket Bot

A ticket bot for Discord with real buttons. Users hit **Open a Ticket** on a
panel, and the bot opens a private ticket channel just for them, with a
**Close Ticket** button inside (asks "are you sure?" first). `!ticket` and
`!close` also work as text commands.

Built with [discord.py](https://discordpy.readthedocs.io/). Uses roughly
50–150 MB of RAM — fine on a free 500 MB host.

## Files

- `ticket_button_bot.py` — the bot
- `keep_alive.py` — tiny web server so free hosts don't sleep the bot
- `requirements.txt` — dependencies

## Setup

1. `pip install -r requirements.txt`
2. Set the `DISCORD_TOKEN` env var / secret to your bot token. Get it from
   the [Discord Developer Portal](https://discord.com/developers/applications)
   → your app → Bot → Reset Token. **Never paste the token in chat or
   commit it — `.gitignore` keeps `.env` out of the repo.**
3. In the Developer Portal, on the same Bot page, turn ON **Message Content
   Intent** (under Privileged Gateway Intents) — only needed for the
   `!ticket` / `!close` text commands. The buttons work without it.
4. Run: `python ticket_button_bot.py`
5. The bot posts the ticket panel in the configured channel on first start.
   If it restarts, the same panel keeps working (persistent buttons).

The server and channel IDs are set at the top of `ticket_button_bot.py`
(`GUILD_ID`, `PANEL_CHANNEL_ID`, `TICKET_CATEGORY_ID`) — change them to
match your server.

## Keeping it awake on a free host

Free hosts often sleep an app with no web traffic. The bot runs a tiny web
server on port 8080 — point a free uptime monitor (e.g. UptimeRobot) at
your app's URL every 5 minutes and it'll stay awake.

## How it works

- The panel view and close-button view are **persistent views**
  (`timeout=None`, fixed `custom_id`s), re-registered in `setup_hook`, so
  buttons keep working across restarts.
- Open tickets are tracked in `tickets.json` so one user can't open two.
