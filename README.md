# gmail-waybar

Gmail integration for the Waybar status bar on Linux. Supports multiple Gmail accounts with OAuth2 authentication.

## Setup

### 1. Create Google Cloud OAuth2 credentials

For **each** Gmail account you want to monitor:

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (or reuse one).
3. Navigate to **APIs & Services > Library**, search for **Gmail API**, and enable it.
4. Go to **APIs & Services > Credentials**.
5. Click **Create Credentials > OAuth client ID**.
6. Select **Desktop app** as the application type.
7. Note the **Client ID** and **Client Secret**.

> **Advanced Protection users**: each Google account requires its own Cloud project and OAuth credentials — you cannot share a single client across accounts.

### 2. Configure accounts

Create `~/.config/gmail-waybar/config.toml`:

```toml
[accounts.personal]
email = "you@gmail.com"
client_id = "123456789-abc.apps.googleusercontent.com"
client_secret = "GOCSPX-..."

[accounts.work]
email = "you@work.com"
client_id = "987654321-xyz.apps.googleusercontent.com"
client_secret = "GOCSPX-..."
```

### 3. Install

```bash
uv tool install .
```

Or run directly during development:

```bash
uv run gmail-waybar --help
```

### 4. Authenticate each account

```bash
gmail-waybar auth personal
gmail-waybar auth work
```

This opens a browser for each account. After granting consent, the refresh token is stored in your system keyring (libsecret/secret-tool).

### 5. Test

```bash
# Waybar JSON output
gmail-waybar status

# Recent unread for one account
gmail-waybar show personal
```

## Waybar configuration

Add to `~/.config/waybar/config`:

```json
"custom/gmail": {
    "exec": "gmail-waybar status",
    "return-type": "json",
    "interval": 300,
    "on-click": "xdg-open https://mail.google.com"
}
```

Add to `~/.config/waybar/style.css`:

```css
#custom-gmail.unread {
    color: #e06c75;
}

#custom-gmail.read {
    color: #abb2bf;
}
```

## CLI reference

| Command | Description |
|---|---|
| `gmail-waybar auth <alias>` | Run OAuth2 flow and store refresh token |
| `gmail-waybar status` | Output Waybar JSON with unread counts |
| `gmail-waybar show <alias>` | Show 5 most recent unread messages |
