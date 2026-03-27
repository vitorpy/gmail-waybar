from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "gmail-waybar" / "config.toml"


@dataclass(frozen=True)
class Account:
    alias: str
    email: str
    client_id: str
    client_secret: str


def load_config() -> list[Account]:
    if not CONFIG_PATH.exists():
        print(
            f"Config file not found: {CONFIG_PATH}\n"
            "Create it with your account details. See README.md for the format.",
            file=sys.stderr,
        )
        sys.exit(1)

    raw = tomllib.loads(CONFIG_PATH.read_text())
    accounts_table = raw.get("accounts", {})
    if not accounts_table:
        print(f"No accounts configured in {CONFIG_PATH}", file=sys.stderr)
        sys.exit(1)

    accounts: list[Account] = []
    for alias, entry in accounts_table.items():
        for key in ("email", "client_id", "client_secret"):
            if key not in entry:
                print(
                    f"Account '{alias}' is missing required field '{key}' in {CONFIG_PATH}",
                    file=sys.stderr,
                )
                sys.exit(1)
        accounts.append(
            Account(
                alias=alias,
                email=entry["email"],
                client_id=entry["client_id"],
                client_secret=entry["client_secret"],
            )
        )
    return accounts


def get_account(alias: str) -> Account:
    accounts = load_config()
    for acc in accounts:
        if acc.alias == alias:
            return acc
    print(
        f"Account '{alias}' not found in {CONFIG_PATH}\n"
        f"Available accounts: {', '.join(a.alias for a in accounts)}",
        file=sys.stderr,
    )
    sys.exit(1)
