from __future__ import annotations

import http.server
import secrets
import sys
import threading
import urllib.parse
import webbrowser

import httpx
import keyring

from gmail_waybar.config import Account

KEYRING_SERVICE = "gmail-waybar"
SCOPES = "https://www.googleapis.com/auth/gmail.readonly"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REDIRECT_PORT = 8484
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}"


def store_refresh_token(account: Account, token: str) -> None:
    keyring.set_password(KEYRING_SERVICE, account.email, token)


def load_refresh_token(account: Account) -> str | None:
    return keyring.get_password(KEYRING_SERVICE, account.email)


def exchange_refresh_token(account: Account) -> str:
    """Exchange stored refresh token for a fresh access token."""
    refresh_token = load_refresh_token(account)
    if refresh_token is None:
        print(
            f"No refresh token for '{account.alias}'. "
            f"Run: gmail-waybar auth {account.alias}",
            file=sys.stderr,
        )
        sys.exit(1)

    resp = httpx.post(
        TOKEN_URL,
        data={
            "client_id": account.client_id,
            "client_secret": account.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )
    body = resp.json()
    if resp.status_code != 200 or "access_token" not in body:
        error = body.get("error_description", body.get("error", resp.text))
        print(
            f"Token refresh failed for '{account.alias}': {error}",
            file=sys.stderr,
        )
        sys.exit(1)
    return body["access_token"]


async def async_exchange_refresh_token(
    client: httpx.AsyncClient, account: Account
) -> str:
    """Async version of token exchange for parallel status queries."""
    refresh_token = load_refresh_token(account)
    if refresh_token is None:
        raise RuntimeError(
            f"No refresh token for '{account.alias}'. "
            f"Run: gmail-waybar auth {account.alias}"
        )

    resp = await client.post(
        TOKEN_URL,
        data={
            "client_id": account.client_id,
            "client_secret": account.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )
    body = resp.json()
    if resp.status_code != 200 or "access_token" not in body:
        error = body.get("error_description", body.get("error", resp.text))
        raise RuntimeError(f"Token refresh failed for '{account.alias}': {error}")
    return body["access_token"]


def run_oauth_flow(account: Account) -> None:
    """Run the full OAuth2 consent flow with a local redirect server."""
    state = secrets.token_urlsafe(32)

    params = {
        "client_id": account.client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }

    auth_redirect = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"

    authorization_code: str | None = None
    received_state: str | None = None
    server_error: str | None = None

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            nonlocal authorization_code, received_state, server_error
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

            if "error" in qs:
                server_error = qs["error"][0]
                self._respond("Authorization failed. You can close this tab.")
                return

            authorization_code = qs.get("code", [None])[0]
            received_state = qs.get("state", [None])[0]
            self._respond("Authorization successful! You can close this tab.")

        def _respond(self, message: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                f"<html><body><p>{message}</p></body></html>".encode()
            )

        def log_message(self, format: str, *args: object) -> None:
            pass  # suppress request logging

    server = http.server.HTTPServer(("localhost", REDIRECT_PORT), CallbackHandler)

    print(f"Opening browser for OAuth consent for '{account.alias}'...")
    print(f"If the browser doesn't open, visit:\n{auth_redirect}\n")
    webbrowser.open(auth_redirect)

    # Handle one request (the callback)
    server_thread = threading.Thread(target=server.handle_request)
    server_thread.start()
    server_thread.join(timeout=120)
    server.server_close()

    if server_error:
        print(f"Authorization error: {server_error}", file=sys.stderr)
        sys.exit(1)
    if authorization_code is None:
        print("No authorization code received (timed out?).", file=sys.stderr)
        sys.exit(1)
    if received_state != state:
        print("State mismatch — possible CSRF. Aborting.", file=sys.stderr)
        sys.exit(1)

    # Exchange authorization code for tokens
    resp = httpx.post(
        TOKEN_URL,
        data={
            "client_id": account.client_id,
            "client_secret": account.client_secret,
            "code": authorization_code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
        },
    )
    body = resp.json()
    if resp.status_code != 200 or "refresh_token" not in body:
        error = body.get("error_description", body.get("error", resp.text))
        print(f"Token exchange failed: {error}", file=sys.stderr)
        sys.exit(1)

    store_refresh_token(account, body["refresh_token"])
    print(f"Refresh token stored for '{account.alias}' ({account.email}).")
