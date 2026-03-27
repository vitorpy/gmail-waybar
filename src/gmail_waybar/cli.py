from __future__ import annotations

import asyncio
import json
import sys
import time

import click

from gmail_waybar.auth import run_oauth_flow
from gmail_waybar.config import get_account, load_config
from gmail_waybar.gmail import get_all_unread_counts, get_recent_unread


@click.group()
def main() -> None:
    """Gmail integration for Waybar."""


@main.command()
@click.argument("alias")
def auth(alias: str) -> None:
    """Run OAuth2 consent flow for an account."""
    account = get_account(alias)
    run_oauth_flow(account)


@main.command()
def status() -> None:
    """Output Waybar-compatible JSON for all accounts."""
    accounts = load_config()
    results = asyncio.run(get_all_unread_counts(accounts))

    total = sum(r.unread for r in results)

    tooltip_lines: list[str] = []
    for r in results:
        if r.error:
            tooltip_lines.append(f"{r.alias}: error")
        elif r.unread > 0:
            tooltip_lines.append(f"{r.alias}: {r.unread} unread")

    if not tooltip_lines:
        tooltip = "No unread mail"
    else:
        tooltip = "\n".join(tooltip_lines)

    output = {
        "text": f"󰇮 {total}" if total > 0 else "",
        "tooltip": tooltip,
        "class": "unread" if total > 0 else "read",
    }
    print(json.dumps(output))


@main.command()
@click.argument("alias")
def show(alias: str) -> None:
    """Show recent unread messages for an account."""
    account = get_account(alias)
    try:
        messages = asyncio.run(get_recent_unread(account))
    except Exception as e:
        print(f"Error fetching messages for '{alias}': {e}", file=sys.stderr)
        sys.exit(1)

    if not messages:
        print(f"No unread messages for '{alias}'.")
        return

    now_ms = int(time.time() * 1000)
    for msg in messages:
        age_seconds = (now_ms - msg.timestamp_ms) / 1000
        age_str = _format_age(age_seconds)
        print(f"  From:    {msg.sender}")
        print(f"  Subject: {msg.subject}")
        print(f"  When:    {age_str}")
        print()


def _format_age(seconds: float) -> str:
    if seconds < 60:
        return "just now"
    minutes = int(seconds / 60)
    if minutes < 60:
        return f"{minutes}m ago"
    hours = int(minutes / 60)
    if hours < 24:
        return f"{hours}h ago"
    days = int(hours / 24)
    return f"{days}d ago"
