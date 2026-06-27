"""
Telegram Video Poster Bot
=========================
3-channel support | Bold captions | Remove header/footer | Command menu
Owner: 5556197868
"""

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

BASE_DIR   = Path(__file__).parent
CONFIG_DIR = BASE_DIR / "config"
CONFIG_DIR.mkdir(exist_ok=True)

SETTINGS_FILE = CONFIG_DIR / "settings.json"
COUNTER_FILE  = CONFIG_DIR / "counter.txt"

OWNER_ID       = 5556197868
FALLBACK_TOKEN = "YOUR_BOT_TOKEN_HERE"

(
    STATE_SET_HEADER,
    STATE_SET_FOOTER,
    STATE_SET_TEMPLATE,
    STATE_SET_POST_NUMBER,
    STATE_PANEL_SET_HEADER,
    STATE_PANEL_SET_FOOTER,
    STATE_PANEL_SET_POST,
) = range(7)

DEFAULT_SETTINGS = {
    "channel_1": "-1004364716437",
    "channel_2": "-1004433068331",
    "channel_3": "-1004377505674",
    "active_channel": "1",
    "header": "",
    "footer": "",
    "post_number_enabled": True,
    "part_number_enabled": True,
    "template": "{post}\n\n{header}\n\n👇 𝗙𝗨𝗟𝗟 𝗩𝗜𝗗𝗘𝗢 𝗟𝗜𝗡𝗞 👇\n\n{link}\n\n{footer}",
    "total_posts": 0,
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_settings() -> dict:
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {**DEFAULT_SETTINGS, **data}
        except Exception as e:
            logger.error(f"load_settings: {e}")
    return DEFAULT_SETTINGS.copy()


def save_settings(s: dict) -> None:
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"save_settings: {e}")


def load_counter() -> int:
    if COUNTER_FILE.exists():
        try:
            return int(COUNTER_FILE.read_text(encoding="utf-8").strip())
        except Exception:
            pass
    return 1


def save_counter(v: int) -> None:
    try:
        COUNTER_FILE.write_text(str(v), encoding="utf-8")
    except Exception as e:
        logger.error(f"save_counter: {e}")


def is_owner(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id == OWNER_ID)


URL_REGEX = re.compile(r"https?://[^\s\)\]>\"\']+", re.IGNORECASE)

def extract_first_url(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    m = URL_REGEX.search(text)
    return m.group(0) if m else None

def extract_all_urls(text: Optional[str]) -> list[str]:
    if not text:
        return []
    return URL_REGEX.findall(text)


# Bold Unicode digits for Part numbers
BOLD_DIGITS = {
    '0': '𝟬', '1': '𝟭', '2': '𝟮', '3': '𝟯', '4': '𝟰',
    '5': '𝟱', '6': '𝟲', '7': '𝟳', '8': '𝟴', '9': '𝟵'
}

def bold_number(n: int) -> str:
    return ''.join(BOLD_DIGITS[d] for d in str(n))

def build_multilink_block(urls: list[str], show_part: bool) -> str:
    """Part ON: Part N 👇\nLink  |  Part OFF: links separated by blank line."""
    if show_part:
        parts = []
        for i, url in enumerate(urls, start=1):
            parts.append(f"𝗣𝗮𝗿𝘁 {bold_number(i)} 👇\n{url}")
        return "\n".join(parts)
    else:
        return "\n\n".join(urls)


def build_caption_multilink(settings: dict, post_number: int, urls: list[str]) -> str:
    """Caption builder: single URL uses old template, multiple URLs uses part/link format."""
    if len(urls) == 1:
        return build_caption(settings, post_number, urls[0])

    header      = settings.get("header", "")
    footer      = settings.get("footer", "")
    post_line   = f"🔥 𝗣𝗼𝘀𝘁 - {post_number} 🔥" if settings.get("post_number_enabled", True) else ""
    show_part   = settings.get("part_number_enabled", True)
    link_block  = build_multilink_block(urls, show_part)

    parts = []
    if post_line:
        parts.append(post_line)
    if header:
        parts.append(header)
    parts.append(f"👇 𝗙𝗨𝗟𝗟 𝗩𝗜𝗗𝗘𝗢 𝗟𝗜𝗡𝗞 👇\n{link_block}")
    if footer:
        parts.append(footer)

    caption = "\n\n".join(parts)
    caption = re.sub(r"\n{3,}", "\n\n", caption).strip()
    return caption


def build_caption(settings: dict, post_number: int, link: str) -> str:
    template = settings.get("template", DEFAULT_SETTINGS["template"])
    header   = settings.get("header", "")
    footer   = settings.get("footer", "")
    post_line = f"🔥 𝗣𝗼𝘀𝘁 - {post_number} 🔥" if settings.get("post_number_enabled", True) else ""
    caption = template.format(post=post_line, header=header, link=link, footer=footer)
    # Remove extra blank lines (e.g. when header/footer is empty)
    caption = re.sub(r"\n{3,}", "\n\n", caption).strip()
    return caption


def get_active_channel_ids(settings: dict) -> list[str]:
    active = settings.get("active_channel", "1")
    if active == "all":
        return [settings["channel_1"], settings["channel_2"], settings["channel_3"]]
    return [settings[f"channel_{active}"]]


def active_channel_label(settings: dict) -> str:
    active = settings.get("active_channel", "1")
    if active == "all":
        return "📡 All 3 Channels"
    cid = settings.get(f"channel_{active}", "?")
    return f"Channel {active} ({cid})"

# ---------------------------------------------------------------------------
# Panel keyboard
# ---------------------------------------------------------------------------

def panel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📌 Set Post No",    callback_data="panel_setpost"),
            InlineKeyboardButton("🔄 Toggle Post No", callback_data="panel_toggle"),
        ],
        [
            InlineKeyboardButton("🔢 Part No ON",  callback_data="panel_parton"),
            InlineKeyboardButton("🔢 Part No OFF", callback_data="panel_partoff"),
        ],
        [
            InlineKeyboardButton("✏️ Set Header",    callback_data="panel_header"),
            InlineKeyboardButton("🗑 Remove Header",  callback_data="panel_rmheader"),
        ],
        [
            InlineKeyboardButton("✏️ Set Footer",    callback_data="panel_footer"),
            InlineKeyboardButton("🗑 Remove Footer",  callback_data="panel_rmfooter"),
        ],
        [
            InlineKeyboardButton("📡 Channel 1", callback_data="panel_ch1"),
            InlineKeyboardButton("📡 Channel 2", callback_data="panel_ch2"),
            InlineKeyboardButton("📡 Channel 3", callback_data="panel_ch3"),
        ],
        [InlineKeyboardButton("📡 All Channels", callback_data="panel_chall")],
        [
            InlineKeyboardButton("👁 Preview",  callback_data="panel_preview"),
            InlineKeyboardButton("📊 Stats",    callback_data="panel_stats"),
        ],
        [
            InlineKeyboardButton("💾 Backup",   callback_data="panel_backup"),
            InlineKeyboardButton("♻️ Restore",  callback_data="panel_restore"),
        ],
        [InlineKeyboardButton("❌ Cancel", callback_data="panel_cancel")],
    ])

# ---------------------------------------------------------------------------
# Register bot commands (shows in "/" menu)
# ---------------------------------------------------------------------------

async def set_bot_commands(app: Application) -> None:
    commands = [
        BotCommand("start",         "Bot start karo"),
        BotCommand("panel",         "Control panel kholо"),
        BotCommand("stats",         "Sari settings dekho"),
        BotCommand("channels",      "Channels dekho"),
        BotCommand("setchannel",    "Channel select karo (1/2/3/all)"),
        BotCommand("setheader",     "Header set karo"),
        BotCommand("header",        "Current header dekho"),
        BotCommand("removeheader",  "Header hata do"),
        BotCommand("setfooter",     "Footer set karo"),
        BotCommand("footer",        "Current footer dekho"),
        BotCommand("removefooter",  "Footer hata do"),
        BotCommand("settemplate",   "Caption template change karo"),
        BotCommand("preview",       "Caption preview dekho"),
        BotCommand("setpost",       "Post number set karo"),
        BotCommand("postno",        "Current post number dekho"),
        BotCommand("poston",        "Post number ON karo"),
        BotCommand("postoff",       "Post number OFF karo"),
        BotCommand("cancel",        "Current action cancel karo"),
    ]
    await app.bot.set_my_commands(commands)
    logger.info("Bot commands registered.")

# ---------------------------------------------------------------------------
# /start
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized.")
        return
    await update.message.reply_text(
        "👋 *Video Poster Bot is running!*\n\n"
        "Video bhejo caption mein URL ke saath → channel pe post ho jayega.\n\n"
        "👇 *Commands:*\n"
        "/panel — Control panel\n"
        "/stats — Sari settings\n"
        "/channels — Channel setup",
        parse_mode=ParseMode.MARKDOWN,
    )

# ---------------------------------------------------------------------------
# /channels  &  /setchannel
# ---------------------------------------------------------------------------

async def cmd_channels(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    active = s.get("active_channel", "1")
    def mark(n): return "✅" if (active == str(n) or active == "all") else "⬜"
    text = (
        f"📡 *Channel Setup*\n\n"
        f"{mark(1)} Channel 1: `{s['channel_1']}`\n"
        f"{mark(2)} Channel 2: `{s['channel_2']}`\n"
        f"{mark(3)} Channel 3: `{s['channel_3']}`\n\n"
        f"🎯 Active: *{active_channel_label(s)}*\n\n"
        f"`/setchannel 1` `/setchannel 2` `/setchannel 3` `/setchannel all`"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_setchannel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    if not context.args:
        await update.message.reply_text("Usage: /setchannel 1 | 2 | 3 | all"); return
    choice = context.args[0].lower().strip()
    if choice not in ("1", "2", "3", "all"):
        await update.message.reply_text("❌ Valid options: 1, 2, 3, all"); return
    s = load_settings()
    s["active_channel"] = choice
    save_settings(s)
    await update.message.reply_text(
        f"✅ Active channel: *{active_channel_label(s)}*", parse_mode=ParseMode.MARKDOWN
    )

# ---------------------------------------------------------------------------
# /stats
# ---------------------------------------------------------------------------

async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    counter = load_counter()
    post_no = "✅ ON" if s.get("post_number_enabled") else "❌ OFF"
    header_val = s.get("header") or "_(empty)_"
    footer_val = s.get("footer") or "_(empty)_"
    text = (
        f"📊 *Bot Stats*\n\n"
        f"🔢 Next Post No: `{counter}`\n"
        f"🔄 Post Number: {post_no}\n"
        f"📤 Total Posts: `{s.get('total_posts', 0)}`\n\n"
        f"📡 Channel 1: `{s['channel_1']}`\n"
        f"📡 Channel 2: `{s['channel_2']}`\n"
        f"📡 Channel 3: `{s['channel_3']}`\n"
        f"🎯 Active: *{active_channel_label(s)}*\n\n"
        f"*Header:* {header_val}\n"
        f"*Footer:* {footer_val}"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

# ---------------------------------------------------------------------------
# Post number commands
# ---------------------------------------------------------------------------

async def cmd_postno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    await update.message.reply_text(
        f"🔢 Next post number: *{load_counter()}*", parse_mode=ParseMode.MARKDOWN
    )

async def cmd_poston(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    s = load_settings(); s["post_number_enabled"] = True; save_settings(s)
    await update.message.reply_text("✅ Post numbering *ON*.", parse_mode=ParseMode.MARKDOWN)

async def cmd_postoff(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    s = load_settings(); s["post_number_enabled"] = False; save_settings(s)
    await update.message.reply_text("❌ Post numbering *OFF*.", parse_mode=ParseMode.MARKDOWN)

async def cmd_setpost(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update):
        await update.message.reply_text("You are not authorized."); return
    if not context.args:
        await update.message.reply_text("Usage: /setpost <number>"); return
    try:
        n = int(context.args[0])
        if n < 1: raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Positive integer chahiye."); return
    save_counter(n)
    await update.message.reply_text(f"✅ Post number set to *{n}*.", parse_mode=ParseMode.MARKDOWN)

# ---------------------------------------------------------------------------
# Header commands
# ---------------------------------------------------------------------------

async def cmd_header(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    val = s.get("header") or "_(empty)_"
    await update.message.reply_text(f"📌 *Current Header:*\n\n{val}", parse_mode=ParseMode.MARKDOWN)

async def cmd_removeheader(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings(); s["header"] = ""; save_settings(s)
    await update.message.reply_text("🗑 Header remove ho gaya!")

async def cmd_setheader_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return ConversationHandler.END
    await update.message.reply_text("✏️ Naya *header* bhejo:", parse_mode=ParseMode.MARKDOWN)
    return STATE_SET_HEADER

async def cmd_setheader_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    s = load_settings(); s["header"] = update.message.text.strip(); save_settings(s)
    await update.message.reply_text("✅ Header update ho gaya!")
    return ConversationHandler.END

# ---------------------------------------------------------------------------
# Footer commands
# ---------------------------------------------------------------------------

async def cmd_footer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    val = s.get("footer") or "_(empty)_"
    await update.message.reply_text(f"📌 *Current Footer:*\n\n{val}", parse_mode=ParseMode.MARKDOWN)

async def cmd_removefooter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings(); s["footer"] = ""; save_settings(s)
    await update.message.reply_text("🗑 Footer remove ho gaya!")

async def cmd_setfooter_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return ConversationHandler.END
    await update.message.reply_text("✏️ Naya *footer* bhejo:", parse_mode=ParseMode.MARKDOWN)
    return STATE_SET_FOOTER

async def cmd_setfooter_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    s = load_settings(); s["footer"] = update.message.text.strip(); save_settings(s)
    await update.message.reply_text("✅ Footer update ho gaya!")
    return ConversationHandler.END

# ---------------------------------------------------------------------------
# /settemplate
# ---------------------------------------------------------------------------

async def cmd_settemplate_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return ConversationHandler.END
    await update.message.reply_text(
        "✏️ Naya *template* bhejo.\n\nPlaceholders:\n"
        "`{post}` `{header}` `{link}` `{footer}`",
        parse_mode=ParseMode.MARKDOWN,
    )
    return STATE_SET_TEMPLATE

async def cmd_settemplate_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    s = load_settings(); s["template"] = update.message.text.strip(); save_settings(s)
    await update.message.reply_text("✅ Template update ho gaya!")
    return ConversationHandler.END

# ---------------------------------------------------------------------------
# /preview  /panel
# ---------------------------------------------------------------------------

async def cmd_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    caption = build_caption(s, load_counter(), "https://example.com/sample-video")
    await update.message.reply_text(f"👁 *Caption Preview:*\n\n{caption}", parse_mode=ParseMode.MARKDOWN)

async def cmd_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update): await update.message.reply_text("You are not authorized."); return
    s = load_settings()
    await update.message.reply_text(
        f"🎛 *Control Panel*\n🎯 Active: {active_channel_label(s)}",
        reply_markup=panel_keyboard(),
        parse_mode=ParseMode.MARKDOWN,
    )

async def conv_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Cancel ho gaya.")
    return ConversationHandler.END

# ---------------------------------------------------------------------------
# Panel callbacks
# ---------------------------------------------------------------------------

async def panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if not query.from_user or query.from_user.id != OWNER_ID:
        await query.edit_message_text("You are not authorized.")
        return ConversationHandler.END

    data = query.data
    s = load_settings()
    counter = load_counter()
    back_btn = InlineKeyboardMarkup([[InlineKeyboardButton("« Back", callback_data="panel_back")]])

    # Channel switches
    ch_map = {"panel_ch1": "1", "panel_ch2": "2", "panel_ch3": "3", "panel_chall": "all"}
    if data in ch_map:
        s["active_channel"] = ch_map[data]
        save_settings(s)
        await query.edit_message_text(
            f"✅ Active channel: *{active_channel_label(s)}*\n\nReturn to panel:",
            reply_markup=panel_keyboard(),
            parse_mode=ParseMode.MARKDOWN,
        )
        return ConversationHandler.END

    if data == "panel_stats":
        post_no = "✅ ON" if s.get("post_number_enabled") else "❌ OFF"
        header_val = s.get("header") or "_(empty)_"
        footer_val = s.get("footer") or "_(empty)_"
        text = (
            f"📊 *Stats*\n\n"
            f"🔢 Next Post No: `{counter}`\n"
            f"🔄 Post Number: {post_no}\n"
            f"📤 Total Posts: `{s.get('total_posts', 0)}`\n"
            f"🎯 Active: *{active_channel_label(s)}*\n\n"
            f"CH1: `{s['channel_1']}`\n"
            f"CH2: `{s['channel_2']}`\n"
            f"CH3: `{s['channel_3']}`\n\n"
            f"*Header:* {header_val}\n"
            f"*Footer:* {footer_val}"
        )
        await query.edit_message_text(text, reply_markup=back_btn, parse_mode=ParseMode.MARKDOWN)

    elif data == "panel_toggle":
        s["post_number_enabled"] = not s.get("post_number_enabled", True)
        save_settings(s)
        status = "✅ ON" if s["post_number_enabled"] else "❌ OFF"
        await query.edit_message_text(
            f"🔄 Post numbering is now *{status}*.",
            reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_parton":
        s["part_number_enabled"] = True
        save_settings(s)
        await query.edit_message_text(
            "✅ Part number *ON* — links ke saath Part 1, Part 2... aayega.",
            reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_partoff":
        s["part_number_enabled"] = False
        save_settings(s)
        await query.edit_message_text(
            "❌ Part number *OFF* — sirf links aayenge, beech mein ek blank line.",
            reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_preview":
        caption = build_caption(s, counter, "https://example.com/sample-video")
        await query.edit_message_text(
            f"👁 *Preview:*\n\n{caption}", reply_markup=back_btn, parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_backup":
        backup = json.dumps({"settings": s, "counter": counter}, indent=2, ensure_ascii=False)
        await query.edit_message_text(
            f"💾 *Backup:*\n\n```\n{backup}\n```", reply_markup=back_btn, parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_restore":
        save_settings(DEFAULT_SETTINGS.copy())
        save_counter(1)
        await query.edit_message_text(
            "♻️ Settings *default* pe restore ho gaye.",
            reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_rmheader":
        s["header"] = ""; save_settings(s)
        await query.edit_message_text(
            "🗑 Header remove ho gaya!", reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_rmfooter":
        s["footer"] = ""; save_settings(s)
        await query.edit_message_text(
            "🗑 Footer remove ho gaya!", reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_setpost":
        await query.edit_message_text("🔢 Naya post number bhejo (e.g. `500`):", parse_mode=ParseMode.MARKDOWN)
        return STATE_PANEL_SET_POST

    elif data == "panel_header":
        await query.edit_message_text("✏️ Naya *header* bhejo:", parse_mode=ParseMode.MARKDOWN)
        return STATE_PANEL_SET_HEADER

    elif data == "panel_footer":
        await query.edit_message_text("✏️ Naya *footer* bhejo:", parse_mode=ParseMode.MARKDOWN)
        return STATE_PANEL_SET_FOOTER

    elif data == "panel_back":
        s = load_settings()
        await query.edit_message_text(
            f"🎛 *Control Panel*\n🎯 Active: {active_channel_label(s)}",
            reply_markup=panel_keyboard(), parse_mode=ParseMode.MARKDOWN,
        )

    elif data == "panel_cancel":
        await query.edit_message_text("✅ Panel closed.")
        return ConversationHandler.END

    return ConversationHandler.END


async def panel_receive_post(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        n = int(update.message.text.strip())
        if n < 1: raise ValueError
        save_counter(n)
        await update.message.reply_text(f"✅ Post number set to *{n}*. /panel", parse_mode=ParseMode.MARKDOWN)
    except ValueError:
        await update.message.reply_text("❌ Invalid. /panel try karo.")
    return ConversationHandler.END

async def panel_receive_header(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    s = load_settings(); s["header"] = update.message.text.strip(); save_settings(s)
    await update.message.reply_text("✅ Header updated! /panel")
    return ConversationHandler.END

async def panel_receive_footer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    s = load_settings(); s["footer"] = update.message.text.strip(); save_settings(s)
    await update.message.reply_text("✅ Footer updated! /panel")
    return ConversationHandler.END

# ---------------------------------------------------------------------------
# Video handler
async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handles video, photo, document, GIF sent by owner.
    - Extracts first URL from caption
    - Posts fresh copy to active channel(s) — NO forward tag
    """
    if not is_owner(update):
        await update.message.reply_text("You are not authorized.")
        return

    message = update.message
    urls = extract_all_urls(message.caption or "")
    if not urls:
        await message.reply_text("⚠️ Caption mein valid URL nahi mili. URL ke saath bhejo.")
        return

    s = load_settings()
    counter = load_counter()
    caption = build_caption_multilink(s, counter, urls)
    targets = get_active_channel_ids(s)

    success = 0
    for ch_id in targets:
        try:
            if message.video:
                await context.bot.send_video(
                    chat_id=ch_id, video=message.video.file_id, caption=caption)
            elif message.photo:
                await context.bot.send_photo(
                    chat_id=ch_id, photo=message.photo[-1].file_id, caption=caption)
            elif message.animation:
                await context.bot.send_animation(
                    chat_id=ch_id, animation=message.animation.file_id, caption=caption)
            elif message.document:
                await context.bot.send_document(
                    chat_id=ch_id, document=message.document.file_id, caption=caption)
            else:
                await message.reply_text("⚠️ Media type support nahi hai.")
                return

            logger.info(f"Posted #{counter} → {ch_id} | {len(urls)} link(s)")
            success += 1

        except Exception as e:
            logger.error(f"Failed → {ch_id}: {e}")
            await message.reply_text(
                f"❌ Channel `{ch_id}` pe post fail:\n{e}", parse_mode=ParseMode.MARKDOWN)

    if success:
        save_counter(counter + 1)
        s["total_posts"] = s.get("total_posts", 0) + success
        save_settings(s)
        await message.reply_text(
            f"✅ *{success}/{len(targets)}* channel(s) pe post ho gaya!\n"
            f"🔢 Post No: *{counter}*\n"
            f"📡 Target: {active_channel_label(s)}",
            parse_mode=ParseMode.MARKDOWN,
        )

# ---------------------------------------------------------------------------
# Global error handler
# ---------------------------------------------------------------------------

async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error(f"Unhandled: {context.error}", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("⚠️ Error aaya, log mein save ho gaya.")
        except Exception:
            pass

# ---------------------------------------------------------------------------
# Build app
# ---------------------------------------------------------------------------

def build_application() -> Application:
    token = os.environ.get("BOT_TOKEN") or FALLBACK_TOKEN
    if not token or token == "YOUR_BOT_TOKEN_HERE":
        logger.critical("BOT_TOKEN set nahi hai!")
        sys.exit(1)

    app = Application.builder().token(token).build()

    # Register / menu on startup
    app.post_init = set_bot_commands

    setheader_conv = ConversationHandler(
        entry_points=[CommandHandler("setheader", cmd_setheader_start)],
        states={STATE_SET_HEADER: [MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_setheader_receive)]},
        fallbacks=[CommandHandler("cancel", conv_cancel)],
    )
    setfooter_conv = ConversationHandler(
        entry_points=[CommandHandler("setfooter", cmd_setfooter_start)],
        states={STATE_SET_FOOTER: [MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_setfooter_receive)]},
        fallbacks=[CommandHandler("cancel", conv_cancel)],
    )
    settemplate_conv = ConversationHandler(
        entry_points=[CommandHandler("settemplate", cmd_settemplate_start)],
        states={STATE_SET_TEMPLATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_settemplate_receive)]},
        fallbacks=[CommandHandler("cancel", conv_cancel)],
    )
    panel_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(panel_callback)],
        states={
            STATE_PANEL_SET_POST:   [MessageHandler(filters.TEXT & ~filters.COMMAND, panel_receive_post)],
            STATE_PANEL_SET_HEADER: [MessageHandler(filters.TEXT & ~filters.COMMAND, panel_receive_header)],
            STATE_PANEL_SET_FOOTER: [MessageHandler(filters.TEXT & ~filters.COMMAND, panel_receive_footer)],
        },
        fallbacks=[CommandHandler("cancel", conv_cancel)],
        per_message=False,
    )

    app.add_handler(CommandHandler("start",         cmd_start))
    app.add_handler(CommandHandler("stats",         cmd_stats))
    app.add_handler(CommandHandler("channels",      cmd_channels))
    app.add_handler(CommandHandler("setchannel",    cmd_setchannel))
    app.add_handler(CommandHandler("postno",        cmd_postno))
    app.add_handler(CommandHandler("poston",        cmd_poston))
    app.add_handler(CommandHandler("postoff",       cmd_postoff))
    app.add_handler(CommandHandler("setpost",       cmd_setpost))
    app.add_handler(CommandHandler("header",        cmd_header))
    app.add_handler(CommandHandler("removeheader",  cmd_removeheader))
    app.add_handler(CommandHandler("footer",        cmd_footer))
    app.add_handler(CommandHandler("removefooter",  cmd_removefooter))
    app.add_handler(CommandHandler("preview",       cmd_preview))
    app.add_handler(CommandHandler("panel",         cmd_panel))

    app.add_handler(setheader_conv)
    app.add_handler(setfooter_conv)
    app.add_handler(settemplate_conv)
    app.add_handler(panel_conv)

    # Handle all media types: video, photo, document, GIF — private chat only
    app.add_handler(MessageHandler(
        (filters.VIDEO | filters.PHOTO | filters.Document.ALL | filters.ANIMATION)
        & filters.ChatType.PRIVATE,
        handle_media,
    ))

    app.add_error_handler(global_error_handler)
    return app

# ---------------------------------------------------------------------------

def main() -> None:
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS.copy())
        logger.info("Created default settings.json")
    if not COUNTER_FILE.exists():
        save_counter(1)
        logger.info("Created counter.txt")

    app = build_application()
    logger.info("Bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
