# 📹 Telegram Video Poster Bot

A production-ready Telegram bot that automatically forwards videos from your private chat to a Telegram channel — with formatted captions, post numbering, and full admin control.

---

## ✨ Features

- Send a video → bot extracts first URL from caption → posts to your channel
- Auto-generated caption with header, footer, and post number
- Full command interface + inline control panel (`/panel`)
- All settings persist across restarts (`config/settings.json`, `config/counter.txt`)
- Owner-only security — no one else can control the bot
- Works on Windows (local) and Railway (cloud)

---

## 🚀 Quick Start

### 1. Clone / Download

```bash
git clone https://github.com/youruser/yourbot.git
cd yourbot
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
```

Edit `.env`:

```
BOT_TOKEN=your_telegram_bot_token_here
```

Then open `config/settings.json` and set your channel:

```json
{
  "channel_id": "@YourActualChannel"
}
```

> ⚠️ The bot must be an **admin** in the channel with permission to post.

### 4. Run locally (Windows / Linux / Mac)

```bash
python bot.py
```

---

## 🚂 Deploy on Railway

1. Push project to GitHub.
2. Create a new **Railway** project → **Deploy from GitHub repo**.
3. Go to **Variables** → add:
   - `BOT_TOKEN` = your bot token
4. Railway will detect `Procfile` and run `python bot.py` as a worker.
5. No port needed — bot uses polling.

> Settings are stored in `config/` inside the container.  
> For persistence across Railway redeploys, use Railway **Volumes** mounted at `/app/config`.

---

## 🤖 Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/panel` | Open inline control panel |
| `/stats` | Show all current settings |
| `/setheader` | Set new header (conversation) |
| `/header` | Show current header |
| `/setfooter` | Set new footer (conversation) |
| `/footer` | Show current footer |
| `/settemplate` | Change full caption template |
| `/preview` | Preview caption without posting |
| `/setpost 500` | Set next post number to 500 |
| `/postno` | Show next post number |
| `/poston` | Enable post numbering |
| `/postoff` | Disable post numbering |
| `/cancel` | Cancel any active conversation |

---

## 📐 Caption Templates

Default template:

```
{post}

{header}

🎥 Click 👉 Video Link👇👇

{link}

{footer}
```

**Placeholders:**
- `{post}` → `Post no - 42` (or empty if post number is OFF)
- `{header}` → Your header text
- `{link}` → First URL extracted from video caption
- `{footer}` → Your footer text

Change it anytime with `/settemplate`.

---

## 🔒 Security

Only the owner (`5556197868`) can use any command.  
All other users receive: `"You are not authorized."`

---

## 📁 Project Structure

```
telegram_bot/
├── bot.py                  # Main bot code
├── requirements.txt        # Python dependencies
├── Procfile               # Railway/Heroku process file
├── .env.example           # Environment variable template
├── .gitignore             # Git ignore rules
├── README.md              # This file
└── config/
    ├── settings.json      # All settings (auto-created)
    └── counter.txt        # Post counter (auto-created)
```

---

## 🛠 Troubleshooting

**Bot doesn't post to channel:**
- Make sure the bot is added as an admin to the channel.
- Check `channel_id` in `config/settings.json` — use `@username` or numeric ID like `-1001234567890`.

**`BOT_TOKEN not set` error:**
- Make sure `.env` exists with the correct token, or set `BOT_TOKEN` in Railway variables.

**Video sent but no URL detected:**
- The caption must contain at least one `http://` or `https://` URL.
- Only the first URL is used; all other text is ignored.

---

## 📜 License

MIT — free to use and modify.
