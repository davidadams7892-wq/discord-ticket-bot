"""Tiny keep-alive web server for free hosts that sleep idle apps.

Some free hosts (e.g. Replit) shut down a repl that gets no web traffic.
This serves a plain "bot is alive" page so an uptime monitor (e.g.
UptimeRobot, free) can ping it every 5 minutes and keep the bot awake.

Only used if imported — ticket_button_bot.py starts it automatically.
"""
import threading

from flask import Flask

app = Flask(__name__)


@app.route("/")
def home():
    return "ticket bot is alive"


def _run():
    # nosec - local keep-alive listener for the host's port
    app.run(host="0.0.0.0", port=8080)


def keep_alive():
    threading.Thread(target=_run, daemon=True).start()
