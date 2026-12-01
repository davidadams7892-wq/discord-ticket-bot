#!/usr/bin/env python3
"""Ticket bot with real buttons (gateway bot — run it live on a host).

This is the live version of the ticket bot: a panel with a real
"Open a Ticket" button in #order-chipotle, and a "Close Ticket" button
inside each ticket. It must stay running to catch button clicks, so run
it on a host (Replit / any free Python host, ~50-150 MB RAM is plenty)
or on your own PC. If it stops, the buttons stop working.

Setup:
  1. pip install -r requirements.txt
  2. Set the DISCORD_TOKEN env var / secret to your bot token.
     (Same token as the other bots. Never paste it in chat.)
  3. In the Discord Developer Portal, open your app -> Bot and turn ON
     "Message Content Intent" — only needed for the !ticket / !close
     text commands. The buttons work without it.
  4. Run: python ticket_button_bot.py
  5. The bot posts the ticket panel in #order-chipotle on first start.

While this bot runs, turn OFF the polling ticket bot (cron
discord-ticket-bot) or both will answer !ticket and make duplicate
tickets. Tell Maren when this one is live and she'll stop the other.
"""
import asyncio
import json
import os
import re

import discord
from discord.ext import commands

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_STATE_FILE = os.path.join(HERE, "panel_state.json")
TICKETS_FILE = os.path.join(HERE, "tickets.json")

GUILD_ID = 1577402360257581188
PANEL_CHANNEL_ID = 1577402821782016231  # #order-chipotle
TICKET_CATEGORY_ID = 1577402361239044231  # "Text Channels" category

PANEL_COLOR = 0xA81621  # chipotle red


def sanitize(name):
    name = re.sub(r"[^a-z0-9-]", "-", name.lower())
    name = re.sub(r"-+", "-", name).strip("-")
    return name[:90] or "user"


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f)


def panel_embed():
    embed = discord.Embed(
        title="🎫 Open a Ticket",
        description=(
            "Need help with an order? Hit the button below and I'll open a "
            "private ticket channel just for you.\n\n"
            "You can also type `!ticket` + what you need instead."
        ),
        color=PANEL_COLOR,
    )
    embed.add_field(
        name="How it works",
        value=(
            "1️⃣ Hit **Open a Ticket** (or type `!ticket`)\n"
            "2️⃣ A private channel opens for you\n"
            "3️⃣ Hit **Close Ticket** there when you're done"
        ),
        inline=False,
    )
    embed.set_footer(text="Tickets are private — only you and staff can see them.")
    return embed


async def create_ticket(guild, member, reason=""):
    """Create a private ticket channel. Returns the channel, or the
    existing open ticket if the member already has one."""
    tickets = load_json(TICKETS_FILE, {})
    existing_id = tickets.get(str(member.id))
    if existing_id:
        existing = guild.get_channel(int(existing_id))
        if existing is not None:
            return existing, True
        tickets.pop(str(member.id), None)

    category = discord.utils.get(guild.categories, id=TICKET_CATEGORY_ID)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
    }
    channel = await guild.create_text_channel(
        f"ticket-{sanitize(member.name)}",
        category=category,
        overwrites=overwrites,
    )
    tickets[str(member.id)] = str(channel.id)
    save_json(TICKETS_FILE, tickets)

    welcome = f"hi {member.mention}, this is your ticket."
    if reason:
        welcome += f"\n**what you need:** {reason}"
    welcome += "\nHit **Close Ticket** below when you're done."
    await channel.send(welcome, view=TicketCloseView())
    return channel, False


class TicketPanelView(discord.ui.View):
    """Persistent panel view — the Open Ticket button in #order-chipotle."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open a Ticket", emoji="🎫",
                       style=discord.ButtonStyle.primary, custom_id="ticket_open")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        channel, existed = await create_ticket(interaction.guild, interaction.user)
        if existed:
            await interaction.followup.send(
                f"you already have an open ticket: {channel.mention}", ephemeral=True)
        else:
            await interaction.followup.send(
                f"ticket created: {channel.mention}", ephemeral=True)


class ConfirmCloseView(discord.ui.View):
    """One-off confirm step for closing a ticket (not persistent)."""

    def __init__(self, channel):
        super().__init__(timeout=60)
        self.channel = channel

    @discord.ui.button(label="Yes, close it", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("closing this ticket...", ephemeral=True)
        tickets = load_json(TICKETS_FILE, {})
        for user_id, ch_id in list(tickets.items()):
            if ch_id == str(self.channel.id):
                tickets.pop(user_id, None)
        save_json(TICKETS_FILE, tickets)
        await asyncio.sleep(3)
        await self.channel.delete()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("ok, ticket stays open.", ephemeral=True)
        self.stop()


class TicketCloseView(discord.ui.View):
    """Persistent close button posted inside every ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close Ticket", emoji="🔒",
                       style=discord.ButtonStyle.danger, custom_id="ticket_close")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        tickets = load_json(TICKETS_FILE, {})
        owner_id = None
        for user_id, ch_id in tickets.items():
            if ch_id == str(interaction.channel_id):
                owner_id = int(user_id)
                break
        is_admin = interaction.user.guild_permissions.administrator
        if owner_id is not None and interaction.user.id != owner_id and not is_admin:
            await interaction.response.send_message(
                "only the ticket owner or an admin can close this ticket.", ephemeral=True)
            return
        await interaction.response.send_message(
            "are you sure you want to close this ticket?",
            view=ConfirmCloseView(interaction.channel), ephemeral=True)


class TicketBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # for !ticket / !close fallback
        super().__init__(command_prefix="!", intents=intents)
        self._panel_posted = False

    async def setup_hook(self):
        # Re-register the persistent views so buttons survive restarts.
        self.add_view(TicketPanelView())
        self.add_view(TicketCloseView())

    async def on_ready(self):
        print(f"logged in as {self.user} (id {self.user.id})")
        if self._panel_posted:
            return
        self._panel_posted = True
        guild = self.get_guild(GUILD_ID)
        if guild is None:
            print("ERROR: bot is not in the ticket guild", flush=True)
            return
        channel = guild.get_channel(PANEL_CHANNEL_ID)
        if channel is None:
            print("ERROR: panel channel not found", flush=True)
            return
        state = load_json(PANEL_STATE_FILE, {})
        panel_id = state.get("panel_message_id")
        if panel_id:
            try:
                await channel.fetch_message(int(panel_id))
                print(f"ticket panel already up ({panel_id})")
                return
            except discord.NotFound:
                print("old panel message gone, posting a new one")
        msg = await channel.send(embed=panel_embed(), view=TicketPanelView())
        save_json(PANEL_STATE_FILE, {"panel_message_id": str(msg.id)})
        print(f"posted ticket panel {msg.id}")


bot = TicketBot()


@bot.command(name="ticket")
async def ticket_command(ctx, *, reason=""):
    """Fallback: !ticket <what you need>"""
    if ctx.guild is None or ctx.guild.id != GUILD_ID:
        return
    channel, existed = await create_ticket(ctx.guild, ctx.author, reason)
    if existed:
        await ctx.reply(f"you already have an open ticket: {channel.mention}")
    else:
        await ctx.reply(f"ticket created: {channel.mention}")


@bot.command(name="close")
async def close_command(ctx):
    """Fallback: !close inside a ticket channel."""
    if ctx.guild is None or ctx.guild.id != GUILD_ID:
        return
    tickets = load_json(TICKETS_FILE, {})
    owner_id = None
    for user_id, ch_id in tickets.items():
        if ch_id == str(ctx.channel.id):
            owner_id = int(user_id)
            break
    if owner_id is None:
        await ctx.reply("this isn't a ticket channel.")
        return
    if ctx.author.id != owner_id and not ctx.author.guild_permissions.administrator:
        await ctx.reply("only the ticket owner or an admin can close this ticket.")
        return
    await ctx.reply("closing this ticket — the channel will be deleted shortly.")
    for user_id, ch_id in list(tickets.items()):
        if ch_id == str(ctx.channel.id):
            tickets.pop(user_id, None)
    save_json(TICKETS_FILE, tickets)
    await asyncio.sleep(3)
    await ctx.channel.delete()


if __name__ == "__main__":
    try:
        from keep_alive import keep_alive
        keep_alive()
    except Exception as e:
        print(f"keep-alive not started ({e})")
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN env var is not set")
    bot.run(token)
