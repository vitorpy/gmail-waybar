from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx

from gmail_waybar.auth import async_exchange_refresh_token
from gmail_waybar.config import Account

GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


@dataclass
class AccountStatus:
    alias: str
    unread: int
    error: str | None = None


@dataclass
class MessageSummary:
    sender: str
    subject: str
    timestamp_ms: int


async def get_unread_count(
    client: httpx.AsyncClient, account: Account
) -> AccountStatus:
    try:
        access_token = await async_exchange_refresh_token(client, account)
        headers = {"Authorization": f"Bearer {access_token}"}
        resp = await client.get(
            f"{GMAIL_API}/labels/INBOX",
            headers=headers,
        )
        if resp.status_code != 200:
            return AccountStatus(
                alias=account.alias, unread=0, error=resp.text[:200]
            )
        data = resp.json()
        return AccountStatus(
            alias=account.alias,
            unread=data.get("messagesUnread", 0),
        )
    except Exception as e:
        return AccountStatus(alias=account.alias, unread=0, error=str(e))


async def get_all_unread_counts(
    accounts: list[Account],
) -> list[AccountStatus]:
    async with httpx.AsyncClient(timeout=15) as client:
        tasks = [get_unread_count(client, acc) for acc in accounts]
        return await asyncio.gather(*tasks)


async def get_recent_unread(
    account: Account, count: int = 5
) -> list[MessageSummary]:
    async with httpx.AsyncClient(timeout=15) as client:
        access_token = await async_exchange_refresh_token(client, account)
        headers = {"Authorization": f"Bearer {access_token}"}

        # List unread messages in INBOX
        resp = await client.get(
            f"{GMAIL_API}/messages",
            headers=headers,
            params={
                "q": "is:unread in:inbox",
                "maxResults": count,
            },
        )
        resp.raise_for_status()
        messages_list = resp.json().get("messages", [])

        summaries: list[MessageSummary] = []
        for msg_ref in messages_list:
            msg_resp = await client.get(
                f"{GMAIL_API}/messages/{msg_ref['id']}",
                headers=headers,
                params={"format": "metadata", "metadataHeaders": ["From", "Subject"]},
            )
            msg_resp.raise_for_status()
            msg = msg_resp.json()

            headers_list = msg.get("payload", {}).get("headers", [])
            sender = ""
            subject = ""
            for h in headers_list:
                if h["name"] == "From":
                    sender = h["value"]
                elif h["name"] == "Subject":
                    subject = h["value"]

            summaries.append(
                MessageSummary(
                    sender=sender,
                    subject=subject,
                    timestamp_ms=int(msg.get("internalDate", "0")),
                )
            )

        return summaries
