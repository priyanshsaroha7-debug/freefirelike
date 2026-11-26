#!/usr/bin/env python3
"""
𝐌𝐄𝐃𝐔𝐒𝐀 𝐋𝐈𝐊𝐄 𝐁𝐎𝐓 — Premium 4-API Fallback Edition
"""
import json, os, logging, asyncio, sys, threading, shutil, time as _time, re, random
from datetime import datetime, date, time, timedelta, timezone

import aiohttp
from dotenv import load_dotenv
try:
    from telegram import CopyTextButton
except ImportError:          # very old python-telegram-bot
    CopyTextButton = None
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand, BotCommandScopeChat,
    ReactionTypeEmoji, ForceReply, ChatMemberLeft, ChatMemberBanned, LinkPreviewOptions
)
from telegram.ext import (
    Application, CommandHandler, ContextTypes, ExtBot,
    MessageHandler, filters, CallbackQueryHandler, ChatMemberHandler,
    TypeHandler, ApplicationHandlerStop
)
from telegram.request import HTTPXRequest
from telegram.constants import ParseMode

load_dotenv()

# ══════════════════════════════════════════════════
#  LOGGING
# ══════════════════════════════════════════════════
logging.basicConfig(
    format='%(asctime)s | %(levelname)s | %(message)s',
    level=logging.INFO,
    handlers=[logging.FileHandler('bot.log', encoding='utf-8')]
)
for _n in ('httpx', 'httpcore', 'telegram', 'urllib3', 'aiohttp', 'apscheduler'):
    logging.getLogger(_n).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════
#  TERMINAL UI
# ══════════════════════════════════════════════════
_FONT = {
    "M": ["█   █", "██ ██", "█ █ █", "█   █", "█   █"],
    "E": ["█████", "█    ", "████ ", "█    ", "█████"],
    "D": ["████ ", "█   █", "█   █", "█   █", "████ "],
    "U": ["█   █", "█   █", "█   █", "█   █", " ███ "],
    "S": [" ████", "█    ", " ███ ", "    █", "████ "],
    "A": [" ███ ", "█   █", "█████", "█   █", "█   █"],
}
_ICE = (231, 195, 159, 123, 87)          # top se bottom: white ice → blue ice

def _c(n): return f"\033[38;5;{n}m"
_R = "\033[0m"

_DIG = {
    "0": ["███", "█ █", "█ █", "█ █", "███"],
    "1": [" █ ", "██ ", " █ ", " █ ", "███"],
    "2": ["███", "  █", "███", "█  ", "███"],
    "3": ["███", "  █", "███", "  █", "███"],
    "4": ["█ █", "█ █", "███", "  █", "  █"],
    "5": ["███", "█  ", "███", "  █", "███"],
    "6": ["███", "█  ", "███", "█ █", "███"],
    "7": ["███", "  █", "  █", "  █", "  █"],
    "8": ["███", "█ █", "███", "█ █", "███"],
    "9": ["███", "█ █", "███", "  █", "███"],
    ":": [" ", "█", " ", "█", " "],
}
_CLOCK_ICE = (195, 159, 123, 87, 51)

def _stretch(line, h):
    return "".join(ch * h for ch in line)

def clock_lines(w, wide):
    """badi digital clock (IST time) — 5 lines, center mein aligned."""
    tm = now_bd().strftime("%H:%M:%S")
    h = 2 if wide else 1
    out = []
    for r in range(5):
        row = " ".join(_stretch(_DIG[ch][r], h) for ch in tm)
        pad = " " * max(0, (w - len(row)) // 2)
        out.append(pad + "\033[1m" + _c(_CLOCK_ICE[r]) + row + _R)
    return out


def print_banner():
    """Large red ERIX LIKE startup banner with live clock space."""
    try:
        if not sys.stdout.isatty():
            return None

        w, rows = shutil.get_terminal_size((40, 24))
        red = "\033[1;38;5;196m"
        white = "\033[1;97m"
        reset = "\033[0m"

        art = [
            "███████╗██████╗ ██╗██╗  ██╗",
            "██╔════╝██╔══██╗██║╚██╗██╔╝",
            "█████╗  ██████╔╝██║ ╚███╔╝",
            "██╔══╝  ██╔══██╗██║ ██╔██╗",
            "███████╗██║  ██║██║██╔╝ ██╗",
            "╚══════╝╚═╝  ╚═╝╚═╝╚═╝  ╚═╝",
            "",
            "██╗     ██╗██╗  ██╗███████╗",
            "██║     ██║██║ ██╔╝██╔════╝",
            "██║     ██║█████╔╝ █████╗",
            "██║     ██║██╔═██╗ ██╔══╝",
            "███████╗██║██║  ██╗███████╗",
            "╚══════╝╚═╝╚═╝  ╚═╝╚══════╝",
        ]

        lines = [""]
        for line in art:
            if line:
                pad = " " * max(0, (w - len(line)) // 2)
                lines.append(pad + red + line + reset)
            else:
                lines.append("")

        tag = "⚡ TELEGRAM AUTO LIKE BOT ⚡"
        lines.append("")
        lines.append(" " * max(0, (w - len(tag)) // 2) + white + tag + reset)
        lines.append("")
        clock_row = len(lines) + 1
        lines += [""] * 5
        lines.append("")

        sys.stdout.write("\033[2J\033[H" + "\n".join(lines) + "\n")
        sys.stdout.flush()
        return clock_row, w >= 72

    except Exception:
        return None

class TermUI:
    """upar ERIX banner, sabse neeche status bar (scroll region mein fixed)."""
    def __init__(self):
        self._lock = threading.RLock()
        self._status = ""
        self._running = False
        self._thread = None
        self._rows = 0
        self._tty = False
        self._clock = None            # (row, wide)

    def _size_rows(self):
        return shutil.get_terminal_size((40, 24)).lines

    def _render(self):
        if not self._tty: return
        with self._lock:
            try:
                rows = self._size_rows()
                out = "\0337"                                   # cursor save
                if rows != self._rows:                           # keyboard open/close hone par
                    if self._rows:                               # purana bar clear karna (stale time display nahi rahega)
                        out += f"\033[{self._rows};1H\033[2K"
                    self._rows = rows
                out += f"\033[1;{max(1, rows - 1)}r"            # scroll region ko har baar sahi set rakhna
                if self._clock:
                    crow, wide = self._clock
                    if crow + 4 < rows:                          # jagah ho to badi clock draw karna
                        w = shutil.get_terminal_size((40, 24)).columns
                        for i, ln in enumerate(clock_lines(w, wide and w >= 72)):
                            out += f"\033[{crow + i};1H\033[2K" + ln
                bar = "\033[48;5;17m" + self._status + "\033[K\033[0m"
                out += f"\033[{rows};1H" + bar + "\0338"       # neeche wali line par bar, cursor restore
                sys.stdout.write(out); sys.stdout.flush()
            except Exception:
                pass

    def _loop(self):
        while self._running:
            try:
                refresh_status()
            except Exception:
                pass
            self._render()
            _time.sleep(1)

    def start(self):
        if self._running: return
        self._tty = sys.stdout.isatty()
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if not self._tty: return
        with self._lock:
            try:
                rows = self._size_rows()
                sys.stdout.write(f"\033[r\033[{rows};1H\033[2K\n")
                sys.stdout.flush()
            except Exception:
                pass

    def set_clock(self, info):
        with self._lock:
            self._clock = info

    def set_status(self, text):
        with self._lock:
            self._status = text

    def log(self, msg):
        with self._lock:
            try:
                sys.stdout.write(msg + "\n"); sys.stdout.flush()
            except Exception:
                pass

term = TermUI()

# ══════════════════════════════════════════════════
#  ══════════ 4 API CONFIG ══════════
# ══════════════════════════════════════════════════
def _norm(u):
    u = (u or "").strip()
    return u + "/" if u and not u.endswith("/") else u

APIS = []
for i in range(1, 5):
    url = _norm(os.getenv(f"API_{i}_URL", ""))
    key = os.getenv(f"API_{i}_KEY", "").strip()
    if url and key:
        APIS.append({"name": f"API-{i}", "num": i, "url": url, "key": key})

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Premium APIs (separate from the 4 public APIs): used for credit/coin auto-likes and /max.
# Tried in order: PREMIUM_API_1 first, when it cannot give likes -> PREMIUM_API_2.
PREMIUM_APIS = []
for i in range(1, 3):
    url = _norm(os.getenv(f"PREMIUM_API_{i}_URL", ""))
    key = os.getenv(f"PREMIUM_API_{i}_KEY", "").strip()
    if url and key:
        PREMIUM_APIS.append({"name": f"PREMIUM-{i}", "num": i, "url": url, "key": key})
if not PREMIUM_APIS:            # legacy MAX_API_* still works as Premium API 1
    _mu = _norm(os.getenv("MAX_API_URL", "")); _mk = os.getenv("MAX_API_KEY", "").strip()
    if _mu and _mk:
        PREMIUM_APIS.append({"name": "PREMIUM-1", "num": 1, "url": _mu, "key": _mk})


def _parse_ids(*vals):
    out = []
    for v in vals:
        for x in (v or "").replace(";", ",").split(","):
            x = x.strip()
            if x.lstrip("-").isdigit() and int(x) not in out:
                out.append(int(x))
    return out

# ADMIN_1_ID (or ADMIN_IDS) = the owner. There is no second admin any more.
OWNER_IDS = _parse_ids(os.getenv("ADMIN_1_ID"), os.getenv("ADMIN_IDS")) or [8728427543]
_CO_IDS = []                 # Admin 2 feature removed — only the owner is an admin
ADMIN_IDS = list(OWNER_IDS)

BD_TZ = timezone(timedelta(hours=6))
IST_TZ = timezone(timedelta(hours=5, minutes=30))   # India Standard Time (UTC+5:30)
PUB_VIP_LIMIT = 3
BOT_USERNAME = ""
LINE = "━━━━━━━━━━━━━━━━━━━━━━"

FILE_100 = '100like_state.json'
FILE_PUB = 'public_state.json'
FILE_PHOTO = 'like_photo.json'
FILE_BLOCKED = 'blocked_groups.json'
FILE_MUTED = 'muted_groups.json'
FILE_REFER = 'referrals.json'
FILE_REFER_GOAL = 'refer_10plus.json'
REFER_GOAL = 10     # ye number poora hone par refer_10plus.json mein jayega + owner ko notification
OWNER_LINK = "https://t.me/UK_ERIX"
GROUP_LINK = "https://t.me/freefireindia0like"   # Official Like Group

# ══════════════════════════════════════════════════
#  CUSTOM EMOJI (animated) — from user-provided IDs
# ══════════════════════════════════════════════════
CUSTOM_EMOJI = {
    "sent":     ("🔴", "6113924871144605986"),
    "user":     ("🏆", "6192627406654671561"),
    "name":     ("🎖",  "6114165835989784354"),
    "uid":      ("🏆", "6143453887996108269"),
    "region":   ("🌍", "6098266184887572126"),
    "before":   ("📊", "5463274047771000031"),
    "given":    ("🎯", "5244837092042750681"),
    "after":    ("📈", "5175181110572745347"),
    "days":     ("⌛", "6053240981866683172"),
    "expiry":   ("🗓",  "5389118804590604722"),
    "api":      ("🔫", "6096180729157260119"),
    "owner":    ("❤️", "6113924871144605986"),
}

def tg_emoji(key, fallback=None):
    fb, eid = CUSTOM_EMOJI.get(key, (fallback or "✨", None))
    if eid:
        return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'
    return fb
DEFAULT_LIKE_REGION = "ind"
ALLOWED_REGIONS = {
    "ind", "pk", "sg", "id", "br",
    "us", "ru", "th", "vn", "tw", "me", "cis"
}

# ══════════════════════════════════════════════════
#  STATE
# ══════════════════════════════════════════════════
like100 = {"config": {"status": "on", "public": False, "limit": 1},
           "groups": {}, "channels": {}, "vip": {}, "users": {}, "stats": {}}
public = {"config": {"status": "on", "mode": "public", "limit": 1},
          "groups": {}, "chats": {}, "force_join": {"groups": [], "channels": []},
          "vip": {}, "banned": {}, "users": {}, "stats": {}, "names": {}, "started": {}}
photo_state = {"file_id": None, "set_by": None, "date": None}
blocked_groups = {}
referral = {"users": {}, "referred": {}, "pending": {}, "notified": [], "penalized": []}
muted_groups = {}      # /like_bot_mute diye gaye groups — bot wahan bilkul silent rahega

# ══════════════════════════════════════════════════
#  ⏰ AUTO-LIKE (4:01 AM IST daily)
# ══════════════════════════════════════════════════
BLOCKED_AUTO_LIKE_UIDS = {"11214489525"}
auto_like_ids = {}          # uid -> {"added_at": str, "last_run": str, "total": int}
AUTO_LIKE_FILE = 'auto_like_ids.json'
AUTO_LIKE_CHANNEL = "@freefireindia0like"
auto_like_lock = asyncio.Lock()

# ══════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════
def now_bd(): return datetime.now().astimezone().replace(tzinfo=None)
def today_str(): return str(now_bd().date())
def is_admin(uid): return uid in ADMIN_IDS
def is_owner(uid): return uid in OWNER_IDS

def admin_only(fn):
    async def w(update, context):
        if not update.effective_user or not is_admin(update.effective_user.id): return
        return await fn(update, context)
    w.__name__ = fn.__name__
    return w

def owner_only(fn):
    """group/channel management command — koi aur chalaye to bot silent rahega"""
    async def w(update, context):
        if not update.effective_user or not is_owner(update.effective_user.id): return
        return await fn(update, context)
    w.__name__ = fn.__name__
    return w

def build_status():
    t = today_str()
    s1 = like100.get("stats", {}).get(t, {}).get("total", 0)
    s2 = public.get("stats", {}).get(t, {}).get("total", 0)
    b1 = "🟢" if like100["config"]["status"] == "on" else "🔴"
    b2 = "🟢" if public["config"]["status"] == "on" else "🔴"
    tm = now_bd().strftime("%H:%M:%S")
    ph = "📸" if photo_state.get("file_id") else "🚫"
    bl = f"🚫{len(blocked_groups)}" if blocked_groups else ""
    sep = f"\033[38;5;75m │ \033[38;5;231m"
    return ("\033[38;5;231m" + f" ⏰ {tm}{sep}{b1} 100:{s1}{sep}{b2} Pub:{s2}{sep}"
            f"🔌{len(active_apis())}/{len(APIS)}{sep}{ph} {bl} ")
def refresh_status(): term.set_status(build_status())

def load_json(p, d):
    if not os.path.exists(p): return d
    try:
        with open(p, 'r', encoding='utf-8') as f: return json.load(f)
    except Exception as e:
        logger.error(f"load {p}: {e} — corrupt file backed up")
        try: os.replace(p, p + ".corrupt")
        except Exception: pass
        return d
_save_lock = threading.Lock()
def save_json(p, d):
    try:
        with _save_lock:
            tmp = p + ".tmp"
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(d, f, indent=2, ensure_ascii=False)
            os.replace(tmp, p)   # atomic — beech mein process band ho tab bhi file corrupt nahi hogi
    except Exception as e: logger.error(f"save {p}: {e}")

def load_data():
    global like100, public, photo_state, blocked_groups, muted_groups, referral, shop, auto_like_ids
    like100 = load_json(FILE_100, like100)
    public = load_json(FILE_PUB, public)
    photo_state = load_json(FILE_PHOTO, photo_state)
    blocked_groups = load_json(FILE_BLOCKED, {})
    muted_groups = load_json(FILE_MUTED, {})
    auto_like_ids = load_json(AUTO_LIKE_FILE, {})
    _blocked_removed = False
    for _uid in BLOCKED_AUTO_LIKE_UIDS:
        if _uid in auto_like_ids:
            auto_like_ids.pop(_uid, None)
            _blocked_removed = True
    if _blocked_removed:
        save_json(AUTO_LIKE_FILE, auto_like_ids)
    _old = [g for g, c in muted_groups.items() if isinstance(c, dict) and c.get("auto")]
    for g in _old: muted_groups.pop(g, None)          # purana low-like auto-mute hatao
    if _old: save_json(FILE_MUTED, muted_groups)
    referral = load_json(FILE_REFER, referral)
    for k in ("users", "referred", "pending"): referral.setdefault(k, {})
    referral.setdefault("notified", [])   # users already notified at the referral goal
    referral.setdefault("penalized", [])  # referred users who left force-join (coin already deducted)
    public.setdefault("chats", {}); public.setdefault("groups", {})
    public.setdefault("banned", {}); public.setdefault("vip", {}); public.setdefault("names", {})
    if not isinstance(public.get("started"), dict): public["started"] = {}
    for _u in referral.get("referred", {}):          # people who came through a referral link did press /start
        public["started"].setdefault(str(_u), {"name": public["names"].get(str(_u), ""), "date": today_str()})
    for k in ("groups", "channels", "vip", "users", "stats"): like100.setdefault(k, {})
    like100.setdefault("config", {}); like100["config"].setdefault("status", "on")
    like100["config"].setdefault("public", False); like100["config"].setdefault("limit", 1)
    public.setdefault("force_join", {"groups": [], "channels": []})
    public["config"].setdefault("mode", "public")
    photo_state.setdefault("file_id", None)
    shop = load_json(FILE_SHOP, shop)
    if not isinstance(shop, dict):
        shop = {"users": {}, "auto": {}, "auto_groups": {}}
    shop.setdefault("users", {}); shop.setdefault("auto", {}); shop.setdefault("auto_groups", {})
    if not isinstance(shop["users"], dict): shop["users"] = {}
    if not isinstance(shop["auto"], dict): shop["auto"] = {}
    if not isinstance(shop["auto_groups"], dict): shop["auto_groups"] = {}

def save_100(): save_json(FILE_100, like100)
def save_pub(): save_json(FILE_PUB, public)
def save_photo(): save_json(FILE_PHOTO, photo_state)
def save_blocked(): save_json(FILE_BLOCKED, blocked_groups)
def save_muted(): save_json(FILE_MUTED, muted_groups)
def save_auto_like(): save_json(AUTO_LIKE_FILE, auto_like_ids)
def save_all(): save_100(); save_pub(); save_photo(); save_blocked(); save_muted(); save_auto_like(); save_refer(); save_shop()

# ══════════════════════════════════════════════════
#  ⏰ AUTO-LIKE CORE
# ══════════════════════════════════════════════════
def next_reset_str():
    now = now_bd()
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    s = int((nxt - now).total_seconds())
    return f"{s//3600}h {(s%3600)//60}m"
def mask_key(k):
    if not k: return "—"
    if len(k) <= 4: return "*"*len(k)
    return k[:2] + "*"*(len(k)-4) + k[-2:]
def is_group_blocked(cid): return str(cid) in blocked_groups
def is_group_muted(cid): return str(cid) in muted_groups

# ══════════════════════════════════════════════════
#  DESIGNED BUTTONS + EXT BOT
# ══════════════════════════════════════════════════
def add_group_url(): return f"https://t.me/{BOT_USERNAME}?startgroup=true"
def cbtn(text, style="success", **kw):
    try: return InlineKeyboardButton(text, style=style, **kw)
    except TypeError: return InlineKeyboardButton(text, api_kwargs={"style": style}, **kw)

def owner_button():
    return cbtn("👑 ✨ 𝗢𝗪𝗡𝗘𝗥 ✨ 💎", "danger", url=OWNER_LINK)

def group_button():
    return cbtn("💎 ᴏꜰꜰɪᴄɪᴀʟ ʟɪᴋᴇ ɢʀᴏᴜᴘ", "primary", url=GROUP_LINK)

def is_store_markup(markup):
    rows = markup.inline_keyboard
    return len(rows) == 1 and len(rows[0]) == 1 and getattr(rows[0][0], "url", None) == OWNER_LINK

def with_add_button(markup, chat_id=None):
    """Add default buttons everywhere; customize only FF India Like Group."""
    if markup is not None and not isinstance(markup, InlineKeyboardMarkup):
        return markup

    rows = [list(r) for r in markup.inline_keyboard] if markup else []

    if str(chat_id) in ("-1003918755224", "@ffindialike1"):
        remove_urls = {
            "https://t.me/ffindialike1",
            "https://t.me/UK_ERIX",
        }
        rows = [
            [b for b in row if getattr(b, "url", None) not in remove_urls]
            for row in rows
        ]
        rows = [row for row in rows if row]
        links = [
            ("⚡ 𝐄𝐑𝐈𝐗 𝐀𝐔𝐓𝐎 𝐋𝐈𝐊𝐄 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 ⚡", "success", "https://t.me/freefireindia0like"),
            ("👑✨ 𝐎𝐖𝐍𝐄𝐑 ✨💎", "danger", "https://t.me/UK_ERIX"),
        ]
    elif str(chat_id) in ("@freefireindia0like", "-1003936762333"):
        remove_urls = {
            "https://t.me/freefireindia0like",
            "https://t.me/ffindialike1",
            "https://t.me/UK_ERIX",
        }
        rows = [
            [b for b in row if getattr(b, "url", None) not in remove_urls]
            for row in rows
        ]
        rows = [row for row in rows if row]
        links = [
            ("💎 𝐄𝐑𝐈𝐗 𝐋𝐈𝐊𝐄 𝐆𝐑𝐎𝐔𝐏 💎", "primary", "https://t.me/ffindialike1"),
            ("👑✨ 𝐎𝐖𝐍𝐄𝐑 ✨💎", "danger", "https://t.me/UK_ERIX"),
        ]
    else:
        links = [
            ("💎 𝐉𝐎𝐈𝐍 𝐄𝐑𝐈𝐗 𝐋𝐈𝐊𝐄 𝐆𝐑𝐎𝐔𝐏", "success", "https://t.me/ffindialike1"),
            ("⚡ 𝐄𝐑𝐈𝐗 𝐀𝐔𝐓𝐎 𝐋𝐈𝐊𝐄 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 ⚡", "success", "https://t.me/freefireindia0like"),
            ("🤖 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐎𝐖𝐍 𝐁𝐎𝐓", "primary", "https://t.me/UK_ERIX"),
        ]

    existing_urls = {
        getattr(button, "url", None)
        for row in rows for button in row
    }

    for label, style, url in links:
        if url not in existing_urls:
            rows.append([cbtn(label, style, url=url)])
            existing_urls.add(url)

    return InlineKeyboardMarkup(rows)

def _cid(a, kw):
    return kw.get("chat_id") if kw.get("chat_id") is not None else (a[0] if a else None)

class AddGroupBot(ExtBot):
    async def send_message(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), _cid(a, kw))
        return await super().send_message(*a, **kw)
    async def edit_message_text(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), _cid(a, kw))
        return await super().edit_message_text(*a, **kw)
    async def send_photo(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), _cid(a, kw))
        return await super().send_photo(*a, **kw)
    async def edit_message_caption(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), _cid(a, kw))
        return await super().edit_message_caption(*a, **kw)
    async def set_message_reaction(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        return await super().set_message_reaction(*a, **kw)
    async def copy_message(self, *a, **kw):
        if is_group_muted(kw.get("chat_id")): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), kw.get("chat_id"))
        return await super().copy_message(*a, **kw)
    async def send_document(self, *a, **kw):
        if is_group_muted(_cid(a, kw)): return None
        kw["reply_markup"] = with_add_button(kw.get("reply_markup"), _cid(a, kw))
        return await super().send_document(*a, **kw)

# ══════════════════════════════════════════════════
#  LIMIT / USED
# ══════════════════════════════════════════════════
def get_100_limit(uid):
    if is_owner(uid): return 999999
    if uid in _CO_IDS: return 10
    vip = like100["vip"].get(str(uid))
    if vip:
        pd = vip.get("per_day")
        return 999999 if (pd is None or int(pd) <= 0) else int(pd)
    return like100["config"]["limit"]
def get_100_used(uid):
    t = today_str(); u = like100["users"].get(str(uid))
    if not u or u.get("date") != t: return 0
    return u.get("count", 0)
def can_100_like(uid):
    if is_owner(uid): return True
    return get_100_used(uid) < get_100_limit(uid)
def update_100_used(uid):
    if is_owner(uid): return
    t = today_str(); k = str(uid)
    u = like100["users"].setdefault(k, {"date": t, "count": 0})
    if u.get("date") != t: u["date"] = t; u["count"] = 0
    u["count"] += 1
    st = like100["stats"].setdefault(t, {"total": 0, "users": {}})
    st["total"] += 1
    st["users"][k] = st["users"].get(k, 0) + 1
    save_100()

def get_pub_limit(uid):
    if uid in _CO_IDS and not is_owner(uid): return 10
    base = _pub_base_limit(uid)
    if base >= 999999 or str(uid) in public["banned"]: return base
    return base + shop_bonus(uid)      # 🛍 MyShop se kharida gaya +limit

def _pub_base_limit(uid):
    if is_owner(uid): return 999999
    if uid in _CO_IDS: return 10
    if str(uid) in public["banned"]: return 0
    v = public["vip"].get(str(uid))
    if v:
        pd = v.get("per_day") if isinstance(v, dict) else None
        return PUB_VIP_LIMIT if pd is None else (999999 if int(pd) <= 0 else int(pd))
    return public["config"]["limit"]
def get_pub_used(uid):
    t = today_str(); u = public["users"].get(str(uid))
    if not u or u.get("date") != t: return 0
    return u.get("count", 0)
def can_pub_like(uid):
    if is_owner(uid): return True
    if str(uid) in public["banned"]: return False
    return get_pub_used(uid) < get_pub_limit(uid)
def update_pub_used(uid):
    if is_owner(uid): return
    t = today_str(); k = str(uid)
    u = public["users"].setdefault(k, {"date": t, "count": 0})
    if u.get("date") != t: u["date"] = t; u["count"] = 0
    u["count"] += 1
    st = public["stats"].setdefault(t, {"total": 0, "users": {}})
    st["total"] += 1
    st["users"][k] = st["users"].get(k, 0) + 1
    save_pub()

def _is_member(m):
    if m.status in ("member", "administrator", "creator"): return True
    if m.status == "restricted": return bool(getattr(m, "is_member", False))
    return False

async def user_in_100_community(bot, uid):
    if not like100["groups"] and not like100["channels"]: return False
    for gid in list(like100["groups"].keys()):
        try:
            m = await bot.get_chat_member(int(gid), uid)
            if _is_member(m): return True
        except: continue
    for uname, info in like100["channels"].items():
        try:
            cid = info.get("id")
            if cid: m = await bot.get_chat_member(cid, uid)
            else:
                chat = await bot.get_chat(uname)
                m = await bot.get_chat_member(chat.id, uid)
            if _is_member(m): return True
        except: continue
    return False

def pub_join_keyboard(missing=None):
    """missing dene par sirf unke buttons dikhata hai jinhe user ne abhi join nahi kiya"""
    fj = public["force_join"]
    if missing is None:
        missing = fj.get("groups", []) + fj.get("channels", [])
    rows = []
    for c in missing:
        is_ch = c in fj.get("channels", [])
        label = c.get("title") or ("ᴄʜᴀɴɴᴇʟ" if is_ch else "ɢʀᴏᴜᴘ")
        rows.append([cbtn(f"➤ ᴊᴏɪɴ {label[:25]}", "primary", url=c['invite_link'])])
    if rows:
        rows.append([cbtn("✅ ᴠᴇʀɪꜰʏ", "success", callback_data="verify_join")])
    return InlineKeyboardMarkup(rows) if rows else None

_join_ok = {}          # uid -> expiry (sab force-join complete hone par)
_join_ok_chats = {}    # uid -> kis chat-set ke liye cache (list badalne par cache invalidate)
def _chat_sig(chats): return tuple(sorted(c.get("chat_id", 0) for c in chats))

async def get_missing_joins(bot, uid):
    """un force-join groups/channels ki list jinmein user abhi nahi hai"""
    fj = public["force_join"]
    chats = fj.get("groups", []) + fj.get("channels", [])
    now = _time.time()
    # joined user ko 5 minute tak dobara check nahi karte (Telegram calls bachti hain)
    if _join_ok.get(uid, 0) > now and _join_ok_chats.get(uid) == _chat_sig(chats):
        return []

    async def one(c):
        try:
            m = await asyncio.wait_for(bot.get_chat_member(c['chat_id'], uid), timeout=6)
            return None if _is_member(m) else c
        except Exception as e:
            # bot us chat mein na ho/network issue ho to users ko block karne ke bajay sirf log rakha jata hai
            logger.warning(f"pub_join chat={c.get('chat_id')} uid={uid}: {e.__class__.__name__}")
            return None
    # sabhi groups/channels ek saath check (pehle ek-ek karke hote the)
    res = await asyncio.gather(*(one(c) for c in chats))
    missing = [c for c in res if c]
    if not missing:
        _join_ok[uid] = now + 300
        _join_ok_chats[uid] = _chat_sig(chats)
        if len(_join_ok) > 5000:
            for k in [k for k, v in _join_ok.items() if v < now]:
                _join_ok.pop(k, None); _join_ok_chats.pop(k, None)
    return missing

async def check_pub_join(bot, uid):
    return not await get_missing_joins(bot, uid)

# ══════════════════════════════════════════════════
#  ══════════ 4-API FALLBACK CALL (Fixed) ══════════
# ══════════════════════════════════════════════════
QUOTA_FALLBACK = os.getenv("QUOTA_FALLBACK", "1").strip() != "0"
QUOTA_TTL = 900                 # sabhi APIs limit par hon to 15 minute tak dobara API call nahi hoti
_quota_cache = {}               # (region, uid) -> expiry
_bad_uid = {}                   # (region, uid) -> expiry: the APIs said this UID does not exist (asked again after 1 hour)
_inflight = set()               # same user ki ek saath multiple requests rokna

def _to_int(v):
    try: return int(v or 0)
    except (TypeError, ValueError): return 0

def md_escape(t):
    return re.sub(r'([_*`\[])', r'\\\1', str(t))

_api_session = None
_api_down = {}          # api name -> is time tak skip (timeout/error hone par 45 seconds)
API_DOWN_SECS = 120      # timeout/error dene wali API ko itni der skip — next users ko wait nahi karna padta
HEDGE_SECS = float(os.getenv("HEDGE_SECS", "0"))   # 0 = strict one-by-one (the next API starts only after the current one answered or timed out)   # current API itni der mein response na de to next API bhi start (pehli ko cancel kiye bina)
_api_liked = {}          # (api name, uid) -> date: aaj is API ne is UID ko likes diye (baad mein limit kahe to woh UID ki limit hai, API ki nahi)
_uid_quota = {}          # (api name, uid) -> time of the refusal (asked again after UID_QUOTA_TTL seconds)
API_TIMEOUT = 8          # har API ka maximum wait (seconds) — slow ho to next API par jayega

def get_api_session():
    """ek hi shared session — har like par naya TLS handshake nahi karna padta"""
    global _api_session
    if _api_session is None or _api_session.closed:
        _api_session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(limit=100, ttl_dns_cache=300, keepalive_timeout=60))
    return _api_session

async def _call_one_api(session, api, region, uid):
    """ek API ko call. Return: (name, info_dict, raw_data_or_None)"""
    name = api["name"]
    try:
        async with session.get(
                f"{api['url']}like",
                params={"uid": uid, ("server_name" if name == "API-4" else "region"): region, **({"key": api["key"]} if name != "API-4" else {})},
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT, connect=3)) as r:
            if r.status != 200:
                _api_down[name] = _time.time() + API_DOWN_SECS
                return name, {"status": "error", "likes": 0, "error": f"HTTP {r.status}"}, None
            data = await r.json(content_type=None)
    except asyncio.CancelledError:
        raise
    except asyncio.TimeoutError:
        _api_down[name] = _time.time() + API_DOWN_SECS
        return name, {"status": "error", "likes": 0, "error": "timeout"}, None
    except Exception as e:
        # e ke text mein key wala URL ho sakta hai, isliye sirf type log hota hai
        _api_down[name] = _time.time() + API_DOWN_SECS
        logger.warning(f"{name} request failed: {e.__class__.__name__}")
        return name, {"status": "error", "likes": 0, "error": e.__class__.__name__}, None

    if not isinstance(data, dict):
        return name, {"status": "error", "likes": 0, "error": "bad response"}, None

    st = _to_int(data.get("status"))
    given = _to_int(data.get("LikesGivenByAPI"))
    _api_down.pop(name, None)                      # response diya = API phir se healthy
    if st == 1 and given > 0:
        return name, {"status": "ok", "likes": given}, data
    if st not in (1, 2):                           # the API says the UID itself is wrong
        if looks_invalid_uid(data.get("error") or data.get("message") or data.get("msg")):
            return name, {"status": "invalid_uid", "likes": 0}, data
    if st in (1, 2):                               # likes 0 / status 2 = limit khatam
        return name, {"status": "quota", "likes": 0}, data
    return name, {"status": "error", "likes": 0,
                  "error": str(data.get("error") or f"status {st}")[:60]}, data

# ── API health: lagatar API_MAX_FAILS baar fail hone par us din ke liye API band (IST mein raat 12 baje reset) ──
API_MAX_FAILS = 0        # 0 = auto-disable system OFF (pehle ki tarah sab APIs hamesha chalengi) | 4 = lagatar 4 baar fail hone par us din ke liye band
FILE_API_HEALTH = "api_health.json"
API_QUOTA_STRIKES = int(os.getenv("API_QUOTA_STRIKES", "5") or 5)    # (was 1 = switched an API off after ONE refusal)  # itne alag UIDs par (ye API like nahi de payi, lekin next API de payi) → API ka aaj ka quota khatam maan kar band. 1 = turant band
_BOT_REF = None          # post_init mein set hota hai — owner ko notice bhejne ke liye
_api_health = load_json(FILE_API_HEALTH, {"date": "", "fails": {}, "disabled": [], "quota": {}})
if not isinstance(_api_health, dict): _api_health = {"date": "", "fails": {}, "disabled": [], "quota": {}}
_api_health.setdefault("fails", {}); _api_health.setdefault("disabled", []); _api_health.setdefault("quota", {})
_api_health.setdefault("allq", []); _api_health.setdefault("cursor", 0); _api_health.setdefault("liked", {})
_api_health.setdefault("served", 0)
API_ROTATE_EVERY = int(os.getenv("API_ROTATE_EVERY", "25") or 25)   # each public API gives this many likes, then the next API takes over (1 -> 2 -> 3 -> 4 -> 1 ...)
UID_QUOTA_TTL = int(os.getenv("UID_QUOTA_TTL", "1800") or 1800)   # an API that refused a UID is asked again for it after this many seconds
CLOSE_STRIKES = int(os.getenv("CLOSE_STRIKES", "10") or 10)   # this many DIFFERENT UIDs refused by every public API in a row (no success between) = all limits finished -> bot closes until 04:00 AM

API_RESET_HOUR = 4        # public APIs reopen every day at 04:00 AM (ind)
def api_day():
    """The 'API day' starts at 04:00 AM ind — all public APIs reopen then."""
    return str((now_bd() - timedelta(hours=API_RESET_HOUR)).date())

def _health_roll():
    """New API day (04:00 AM ind) -> every public API is enabled again."""
    t = api_day()
    if _api_health.get("date") != t:
        _api_health.update({"date": t, "fails": {}, "disabled": [], "quota": {}, "allq": [], "cursor": 0, "served": 0, "liked": {}, "stats": {}})
        save_json(FILE_API_HEALTH, _api_health)

# "this API already liked this UID today" survives a restart (Termux restarts often)
if _api_health.get("date") == api_day():
    for _n, _us in (_api_health.get("liked") or {}).items():
        for _u in _us: _api_liked[(_n, str(_u))] = api_day()
_last_health_save = [0.0]

def _mark_liked(name, uid):
    d = api_day(); u = str(uid)
    if _api_liked.get((name, u)) == d: return
    _api_liked[(name, u)] = d
    lst = _api_health.setdefault("liked", {}).setdefault(name, [])
    if len(lst) < 20000: lst.append(u)
    if _time.time() - _last_health_save[0] > 15:
        _last_health_save[0] = _time.time(); save_json(FILE_API_HEALTH, _api_health)

def api_cursor():
    _health_roll()
    return int(_api_health.get("cursor", 0)) % max(1, len(APIS))

def api_order(apis):
    """The current API (cursor) first, then the following ones, wrapping around."""
    if not APIS: return list(apis)
    c = api_cursor(); names = [a["name"] for a in APIS]
    rot = names[c:] + names[:c]
    return sorted(apis, key=lambda a: rot.index(a["name"]) if a["name"] in rot else 99)

def _advance_cursor_after(name):
    """The current API is finished -> the next enabled API becomes the current one."""
    if not APIS: return
    names = [a["name"] for a in APIS]
    i = names.index(name) if name in names else 0
    for k in range(1, len(names) + 1):
        cand = names[(i + k) % len(names)]
        if cand not in _api_health["disabled"]:
            _api_health["cursor"] = names.index(cand); _api_health["served"] = 0; return

def _stat(name, key):
    st = _api_health.setdefault("stats", {}).setdefault(name, {"ok": 0, "quota": 0, "error": 0})
    st[key] = int(st.get(key, 0)) + 1
    if _time.time() - _last_health_save[0] > 15:
        _last_health_save[0] = _time.time(); save_json(FILE_API_HEALTH, _api_health)

def _count_served(name):
    """The current API gave one more like. After API_ROTATE_EVERY likes the next API becomes the current one."""
    if not APIS or API_ROTATE_EVERY <= 0: return
    if name != APIS[api_cursor()]["name"]: return          # likes given by a fallback API do not count for the current one
    _api_health["served"] = int(_api_health.get("served", 0)) + 1
    if _api_health["served"] >= API_ROTATE_EVERY:
        logger.info(f"{name} gave {API_ROTATE_EVERY} likes -> next API")
        _advance_cursor_after(name)
    save_json(FILE_API_HEALTH, _api_health)

def api_disabled(name):
    _health_roll()
    return name in _api_health["disabled"]

def active_apis():
    return [a for a in APIS if not api_disabled(a["name"])]

def api_record(name, ok):
    """success par counter 0; fail par +1, lagatar 4 baar par aaj ke liye band."""
    if API_MAX_FAILS <= 0: return
    _health_roll()
    if ok:
        if _api_health["fails"].get(name): 
            _api_health["fails"][name] = 0
            save_json(FILE_API_HEALTH, _api_health)
        return
    n = _api_health["fails"].get(name, 0) + 1
    _api_health["fails"][name] = n
    if n >= API_MAX_FAILS and name not in _api_health["disabled"]:
        _api_health["disabled"].append(name)
        logger.warning(f"{name} disabled for today after {n} consecutive failures")
    save_json(FILE_API_HEALTH, _api_health)

def _notify_owner(text):
    """owner ke inbox mein notice (background mein, like ko block nahi karta)."""
    if _BOT_REF is None: return
    async def _send():
        for oid in OWNER_IDS:
            try: await _BOT_REF.send_message(oid, text)
            except Exception as e: logger.warning(f"notify owner {oid}: {e.__class__.__name__}")
    try: asyncio.get_running_loop().create_task(_send())
    except RuntimeError: pass

def api_quota_clear(name):
    if _api_health["quota"].pop(name, None) is not None:
        save_json(FILE_API_HEALTH, _api_health)

def api_quota_hit(name, uid):
    """API likes nahi de payi lekin next API ne diye. Alag-alag UIDs par API_QUOTA_STRIKES baar hone par
       maan liya jata hai ki us API ka aaj ka quota khatam → aaj ke liye band + owner ko notice."""
    _health_roll()
    if name in _api_health["disabled"]: return
    if _api_liked.get((name, str(uid))) == api_day(): return   # this API already liked this UID today -> UID limit, not an API limit
    q = _api_health["quota"].setdefault(name, [])
    if str(uid) not in q: q.append(str(uid))
    if len(q) >= API_QUOTA_STRIKES:
        _api_health["disabled"].append(name)
        _api_health["quota"].pop(name, None)
        logger.warning(f"{name} disabled for today (daily limit finished)")
        _advance_cursor_after(name)
        left = [a["name"] for a in APIS if a["name"] not in _api_health["disabled"]]
        _notify_owner(
            f"⚠️ {name} — today's like limit is finished!\n"
            f"This API is switched off until 04:00 AM (ind).\n"
            f"✅ Still active: {', '.join(left) if left else 'none — the bot is closed for today!'}\n"
            f"♻️ Force it back on: /apireset {name[-1]}")
    save_json(FILE_API_HEALTH, _api_health)

def api_reset(name=None):
    _health_roll()
    if name is None:
        _api_health.update({"fails": {}, "disabled": [], "quota": {}, "allq": []})
    else:
        _api_health["fails"].pop(name, None); _api_health["quota"].pop(name, None)
        if name in _api_health["disabled"]: _api_health["disabled"].remove(name)
    save_json(FILE_API_HEALTH, _api_health)

async def _call_with_retry(session, api, region, uid, retries=0):
    """Ask the API again (after a short pause) before believing 'no likes left' / a temporary error."""
    name, info, data = await _call_one_api(session, api, region, uid)
    n = 0
    while info["status"] == "quota" and n < retries and _api_liked.get((name, str(uid))) != api_day():
        n += 1
        await asyncio.sleep(1.2)
        name, info, data = await _call_one_api(session, api, region, uid)
    return name, info, data

async def call_api_with_fallback(region, uid):
    """Public APIs are used in order (API-1, then API-2 ...). When an API's daily limit is finished
       it is switched off and the next one takes over. When all of them are finished the bot is
       closed for the day and reopens at 04:00 AM (ind)."""
    if not APIS:
        return {"error": "No API configured in .env"}

    ck = (region, str(uid))
    if _bad_uid.get(ck, 0) > _time.time():
        return {"invalid_uid": True, "UID": str(uid), "per_api": {}}
    if _quota_cache.get(ck, 0) > _time.time():
        return {"status": 2, "cached": True,
                "per_api": {a["name"]: {"status": "quota", "likes": 0} for a in APIS}}

    enabled = api_order(active_apis())          # current API (cursor) first
    if not enabled:
        return {"error": "CLOSED", "closed": True,
                "per_api": {a["name"]: {"status": "disabled", "likes": 0} for a in APIS}}

    session = get_api_session()
    _now = _time.time()
    # kuch der pehle down API ko skip (sabhi down hon to sabhi ko try)
    live = [a for a in enabled if _api_down.get(a["name"], 0) <= _now] or list(enabled)

    # aaj is UID par jis API ne pehle hi "limit" diya hai use dobara call nahi karte (time bachta hai)
    _t = api_day()
    if len(_uid_quota) > 5000:
        for k in [k for k, v in _uid_quota.items() if _now - v > UID_QUOTA_TTL]: _uid_quota.pop(k, None)
    tryable = [a for a in live if _now - _uid_quota.get((a["name"], str(uid)), 0) > UID_QUOTA_TTL]
    if not tryable:
        return {"status": 2, "per_api": {a["name"]: {"status": "quota", "likes": 0} for a in APIS}}

    # strict order: API-1 -> API-2 -> API-3 -> API-4 (the next one is used only when the current one cannot give likes)
    per_api = {}
    winner = None
    running = {}                       # task -> api
    queue = list(tryable)

    _first = [True]
    invalid_hits = [0]
    def _start_next():
        api = queue.pop(0)
        # the current API is asked twice before we move on (it may just be a hiccup)
        t = asyncio.create_task(_call_with_retry(session, api, region, uid, 1 if _first[0] else 0))
        _first[0] = False
        running[t] = api

    try:
        _start_next()
        while running and winner is None and invalid_hits[0] < min(2, len(tryable)):
            # running API response na de to HEDGE_SECS ke baad next API bhi start (agar available ho); warna wait jari
            wait_t = HEDGE_SECS if (queue and HEDGE_SECS > 0) else None
            done, _ = await asyncio.wait(list(running), timeout=wait_t, return_when=asyncio.FIRST_COMPLETED)
            if not done:
                _start_next(); continue
            for t in done:
                api = running.pop(t)
                try:
                    name, info, data = t.result()
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    name = api["name"]
                    info, data = {"status": "error", "likes": 0, "error": e.__class__.__name__}, None
                per_api[name] = info
                if info["status"] == "invalid_uid": invalid_hits[0] += 1
                if info["status"] == "quota":
                    _uid_quota[(name, str(uid))] = _time.time()
                if info["status"] == "ok" and winner is None:
                    winner = (name, info, data)
            if winner is None and not running and queue:
                _start_next()          # fail hua → turant next API, bina wait
    finally:
        for t in running:              # baaki running requests cancel
            t.cancel()
        if running:
            await asyncio.gather(*running, return_exceptions=True)

    if winner is None and invalid_hits[0] and invalid_hits[0] >= min(2, len(tryable)):
        _bad_uid[ck] = _time.time() + 3600
        return {"invalid_uid": True, "UID": str(uid), "per_api": per_api}

    # health update: error ko hamesha failure gina jata hai. quota ko failure tabhi gina jata hai jab next API likes de payi
    # (sabhi APIs quota dein to samjho UID ki apni limit khatam hai — API ki galti nahi).
    if winner:
        if _api_health.get("allq"):
            _api_health["allq"] = []; save_json(FILE_API_HEALTH, _api_health)
    elif (len(per_api) == len(enabled)
          and all(v["status"] == "quota" for v in per_api.values())
          and not any(_api_liked.get((a["name"], str(uid))) == api_day() for a in APIS)):
        # every active public API refused this UID: either the UID is maxed, or all API limits are finished.
        q = _api_health.setdefault("allq", [])
        if str(uid) not in q: q.append(str(uid))
        if len(q) >= CLOSE_STRIKES:
            for a in enabled:
                if a["name"] not in _api_health["disabled"]: _api_health["disabled"].append(a["name"])
            _api_health["allq"] = []
            save_json(FILE_API_HEALTH, _api_health)
            logger.warning("All public APIs finished for today — bot closed until 04:00 AM (ind)")
            _notify_owner("🔴 All public APIs are finished for today.\n"
                          "The bot is closed and reopens automatically at 04:00 AM (ind).\n"
                          "♻️ Force it open: /apireset")
            return {"error": "CLOSED", "closed": True,
                    "per_api": {a["name"]: {"status": "disabled", "likes": 0} for a in APIS}}
        save_json(FILE_API_HEALTH, _api_health)
    _health_roll()
    for name, info in per_api.items():
        if info["status"] in ("ok", "quota", "error"): _stat(name, info["status"])
        if info["status"] == "ok":
            api_record(name, True); api_quota_clear(name); _mark_liked(name, uid); _count_served(name)
        elif info["status"] == "error": api_record(name, False)
        elif info["status"] == "quota" and winner: api_quota_hit(name, uid)

    for other in APIS:
        if api_disabled(other["name"]) and other["name"] not in per_api:
            per_api[other["name"]] = {"status": "disabled", "likes": 0}
        elif other not in live and other["name"] not in per_api:   # down hone ki wajah se skip
            per_api[other["name"]] = {"status": "error", "likes": 0, "error": "temporarily down"}
        per_api.setdefault(other["name"], {"status": "skipped", "likes": 0})

    if winner:
        name, info, data = winner
        return {
            "status": 1, "used_api": name,
            "PlayerNickname": data.get("PlayerNickname") or "Unknown",
            "Level": data.get("Level", data.get("level", "N/A")),
            "UID": data.get("UID", uid), "Region": region,
            "LikesbeforeCommand": _to_int(data.get("LikesbeforeCommand")),
            "LikesafterCommand": _to_int(data.get("LikesafterCommand")),
            "LikesGivenByAPI": info["likes"], "per_api": per_api,
        }

    if any(v["status"] == "quota" for v in per_api.values()):
        if all(v["status"] in ("quota", "disabled") for v in per_api.values()):
            _quota_cache[ck] = _time.time() + QUOTA_TTL
        return {"status": 2, "per_api": per_api}
    return {"error": "All API servers are having issues. Please try again in a moment.", "per_api": per_api}

# ══════════════════════════════════════════════════
async def call_premium_apis(region, uid):
    """Premium APIs (2): PREMIUM-1 first; when it cannot give likes, PREMIUM-2.
       Works exactly like the public APIs but there is NO daily shutdown / 04:00 AM system."""
    if not PREMIUM_APIS:
        return {"error": "Premium API is not configured (PREMIUM_API_1_URL / PREMIUM_API_1_KEY in .env)."}
    session = get_api_session()
    per_api = {}
    for api in PREMIUM_APIS:
        name, info, data = await _call_one_api_t(session, api, region, uid, 15)
        per_api[name] = info
        if info["status"] == "ok" and data:
            return {
                "status": 1, "used_api": name,
                "PlayerNickname": data.get("PlayerNickname") or "Unknown",
            "Level": data.get("Level", data.get("level", "N/A")),
                "UID": data.get("UID", uid), "Region": region,
                "LikesbeforeCommand": _to_int(data.get("LikesbeforeCommand")),
                "LikesafterCommand": _to_int(data.get("LikesafterCommand")),
                "LikesGivenByAPI": info["likes"], "per_api": per_api}
    if any(v["status"] == "quota" for v in per_api.values()):
        return {"status": 2, "per_api": per_api}
    return {"error": "Premium servers are busy. Please try again in a moment.", "per_api": per_api}

async def _call_one_api_t(session, api, region, uid, total):
    name = api["name"]
    try:
        async with session.get(f"{api['url']}like",
                params={"uid": uid, ("server_name" if name == "API-4" else "region"): region, **({"key": api["key"]} if name != "API-4" else {})},
                timeout=aiohttp.ClientTimeout(total=total, connect=5)) as r:
            if r.status != 200:
                return name, {"status": "error", "likes": 0, "error": f"HTTP {r.status}"}, None
            data = await r.json(content_type=None)
    except asyncio.TimeoutError:
        return name, {"status": "error", "likes": 0, "error": "timeout"}, None
    except Exception as e:
        logger.warning(f"{name} request failed: {e.__class__.__name__}")
        return name, {"status": "error", "likes": 0, "error": e.__class__.__name__}, None
    if not isinstance(data, dict):
        return name, {"status": "error", "likes": 0, "error": "bad response"}, None
    st = _to_int(data.get("status")); given = _to_int(data.get("LikesGivenByAPI"))
    if st == 1 and given > 0: return name, {"status": "ok", "likes": given}, data
    if st in (1, 2): return name, {"status": "quota", "likes": 0}, data
    return name, {"status": "error", "likes": 0, "error": str(data.get("error") or f"status {st}")[:60]}, data

async def call_all_four_apis(region, uid):
    """(legacy, unused) call every public API and aggregate."""
    apis = active_apis()
    if not apis:
        return {"error": "No active API (all disabled for today or not configured)."}

    async def one(session, api):
        name = api["name"]
        try:
            async with session.get(
                f"{api['url']}like",
                params={"uid": uid, ("server_name" if name == "API-4" else "region"): region, **({"key": api["key"]} if name != "API-4" else {})},
                timeout=aiohttp.ClientTimeout(total=15, connect=5),
            ) as resp:
                if resp.status != 200:
                    return name, {"status": "error", "likes": 0, "error": f"HTTP {resp.status}"}, None
                data = await resp.json(content_type=None)
            if not isinstance(data, dict):
                return name, {"status": "error", "likes": 0, "error": "bad response"}, None
            status = _to_int(data.get("status"))
            given = _to_int(data.get("LikesGivenByAPI"))
            if status == 1 and given > 0:
                return name, {"status": "ok", "likes": given}, data
            if status in (1, 2):
                return name, {"status": "quota", "likes": 0}, data
            return name, {"status": "error", "likes": 0,
                          "error": str(data.get("error") or f"status {status}")[:60]}, data
        except asyncio.TimeoutError:
            return name, {"status": "error", "likes": 0, "error": "timeout"}, None
        except Exception as exc:
            logger.warning("%s auto API failed: %s", name, exc.__class__.__name__)
            return name, {"status": "error", "likes": 0, "error": exc.__class__.__name__}, None

    session = get_api_session()
    results = await asyncio.gather(*(one(session, api) for api in apis))

    per_api = {name: info for name, info, _ in results}
    successes = [(name, data, info["likes"]) for name, info, data in results
                 if info.get("status") == "ok" and data]
    if not successes:
        if any(info.get("status") == "quota" for info in per_api.values()):
            return {"status": 2, "per_api": per_api}
        return {"error": "All Like API servers are unavailable.", "per_api": per_api}

    first = successes[0][1]
    total_given = sum(item[2] for item in successes)
    before = _to_int(first.get("LikesbeforeCommand"))
    return {
        "status": 1, "used_api": ", ".join(item[0] for item in successes),
        "PlayerNickname": first.get("PlayerNickname") or "Unknown",
        "Level": first.get("Level", first.get("level", "N/A")),
        "UID": first.get("UID", uid), "Region": region,
        "LikesbeforeCommand": before, "LikesafterCommand": before + total_given,
        "LikesGivenByAPI": total_given, "per_api": per_api,
    }

#  UI HELPERS
# ══════════════════════════════════════════════════
async def reply(update, text, **kw):
    try:
        await update.effective_message.reply_text(
            text, parse_mode=ParseMode.MARKDOWN,
            link_preview_options=LinkPreviewOptions(is_disabled=True), **kw)
    except Exception:
        try: await update.effective_message.reply_text(text, **kw)
        except Exception as e: logger.error(f"reply: {e}")

async def react(update, emoji="🎉"):
    try:
        await update.effective_message.set_reaction(reaction=[ReactionTypeEmoji(emoji=emoji)])
    except: pass

# ══════════════════════════════════════════════════
#  FORMATTERS
# ══════════════════════════════════════════════════
def fmt_success(used_api, player, uid, region, before, given, after, per_api=None):
    per_api = per_api or {}
    api_lines = []
    for api in APIS:
        name = api["name"]
        info = per_api.get(name, {"status": "off", "likes": 0})
        st = info.get("status")
        likes = info.get("likes", 0)
        if st == "ok":
            api_lines.append(f"{name} = {likes} ✅")
        elif st == "quota":
            api_lines.append(f"{name} = 0 ⏰")
        elif st == "error":
            api_lines.append(f"{name} = 0 ❌")
        elif st == "skipped":
            api_lines.append(f"{name} = skip ⚪")
        elif st == "disabled":
            api_lines.append(f"{name} = off today 🚫")
        elif st == "empty":
            api_lines.append(f"{name} = 0 ⚪")
        else:
            api_lines.append(f"{name} = 0 ⚪")
    api_block = "\n".join(api_lines)
    return (
        f"✅ 𝗟𝗜𝗞𝗘𝗦 𝗦𝗘𝗡𝗧 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟𝗟𝗬\n{LINE}\n"
        f"🔌 𝗨𝘀𝗲𝗱 𝗔𝗣𝗜 : {used_api}\n"
        f"👤 𝗡𝗔𝗠𝗘 : {md_escape(player)}\n"
        f"🆔 𝗨𝗜𝗗 : `{uid}`\n"
        f"📈 𝗟𝗘𝗩𝗘𝗟: {per_api.get('level','N/A')}\n"
        f"🌐 𝗦𝗘𝗥𝗩𝗘𝗥 : {region.upper()}\n{LINE}\n"
        f"📊 𝗕𝗘𝗙𝗢𝗥𝗘 : {before}\n"
        f"💎 𝗔𝗗𝗗𝗘𝗗 : +{given}\n"
        f"🔥 𝗔𝗙𝗧𝗘𝗥 : {after}\n{LINE}\n"
        f"🔢 𝗔𝗣𝗜 𝗕𝗥𝗘𝗔𝗞𝗗𝗢𝗪𝗡\n{api_block}\n{LINE}\n"
        f"👑 𝗬𝗢𝗨𝗥 𝗟𝗜𝗠𝗜𝗧 : ♾ ∞ 𝗨𝗡𝗟𝗜𝗠𝗜𝗧𝗘𝗗\n"
        f"▰▰▰▰▰▰▰▰▰▰  ✨ @UK_ERIX\n{LINE}"
    )

def limit_footer(uid, is_100=False):
    """like success message ke neeche user ki daily limit (admin = ∞ Unlimited)"""
    lim = get_100_limit(uid) if is_100 else get_pub_limit(uid)
    used = get_100_used(uid) if is_100 else get_pub_used(uid)
    if lim >= 999999:
        return (f"👑 *𝗬𝗢𝗨𝗥 𝗟𝗜𝗠𝗜𝗧* : ♾ *∞ 𝗨𝗡𝗟𝗜𝗠𝗜𝗧𝗘𝗗*\n"
                f"▰▰▰▰▰▰▰▰▰▰  ✨ _Owner @UK_ERIX_\n{LINE}")
    left = max(0, lim - used)
    n = 10
    filled = n if lim <= 0 else min(n, round(n * min(used, lim) / lim))
    bar = "▰" * filled + "▱" * (n - filled)
    tail = ("🔒 _Limit finished — resets 12 AM (ind)_" if left == 0
            else "🛍 _Need more? /myshop → buy +1 limit_")
    return (f"🎫 *𝗬𝗢𝗨𝗥 𝗗𝗔𝗜𝗟𝗬 𝗟𝗜𝗠𝗜𝗧*\n"
            f"📊 𝗨𝘀𝗲𝗱 : *{used}*  │  ⏳ 𝗟𝗲𝗳𝘁 : *{left}*  │  🎯 𝗧𝗼𝘁𝗮𝗹 : *{lim}*\n"
            f"{bar}\n{tail}\n{LINE}")

def next_api_reset_str():
    now = now_bd()
    nxt = now.replace(hour=API_RESET_HOUR, minute=0, second=0, microsecond=0)
    if nxt <= now: nxt += timedelta(days=1)
    sec = int((nxt - now).total_seconds())
    return f"{sec // 3600}h {(sec % 3600) // 60}m"

def fmt_already(player="Unknown", uid="N/A", level="N/A", region="IND"):
    return (f"⏰ *𝗟𝗜𝗞𝗘 𝗟𝗜𝗠𝗜𝗧 𝗥𝗘𝗔𝗖𝗛𝗘𝗗*\n{LINE}\n"
            f"👤 𝗡𝗔𝗠𝗘 : {md_escape(player)}\n"
            f"🆔 𝗨𝗜𝗗 : `{uid}`\n"
            f"📈 𝗟𝗘𝗩𝗘𝗟 : {level}\n"
            f"🌐 𝗦𝗘𝗥𝗩𝗘𝗥 : {region.upper()}\n{LINE}\n"
            f"This UID cannot receive more likes right now.\n"
            f"🕐 𝗡𝗘𝗫𝗧 𝗥𝗘𝗦𝗘𝗧 : *{next_api_reset_str()}* (04:00 AM ind)\n{LINE}\n"
            f"💡 Try again after the reset")


def fmt_limit_done():
    return (f"🔒 *𝗗𝗔𝗜𝗟𝗬 𝗟𝗜𝗠𝗜𝗧 𝗙𝗜𝗡𝗜𝗦𝗛𝗘𝗗*\n{LINE}\n"
            f"🕐 Your daily limit resets in *{next_reset_str()}* (12:00 AM ind)\n{LINE}\n"
            f"🛍 Need more? Open /myshop and buy +1 limit")

def fmt_closed():
    return (f"🔴 *𝗕𝗢𝗧 𝗖𝗟𝗢𝗦𝗘𝗗 𝗙𝗢𝗥 𝗧𝗢𝗗𝗔𝗬*\n{LINE}\n"
            f"⏰ Today's like limit of all servers is finished.\n"
            f"🔓 The bot reopens at *04:00 AM (ind time)*.\n{LINE}\n"
            f"💎 Premium Auto Like keeps running — see /myshop")

def fmt_error(msg):
    return f"❌ *𝗘𝗥𝗥𝗢𝗥*\n{LINE}\n{msg}"

# ══════════════════════════════════════════════════
#  🎨 /START
# ══════════════════════════════════════════════════
def start_design(name, chat_type, uid):
    is_admin_user = is_admin(uid)
    lpub = get_pub_limit(uid); upub = get_pub_used(uid)
    is_vippub = str(uid) in public["vip"]
    vippub_tag = "💠 𝗩𝗜𝗣" if is_vippub else ""

    if chat_type != "private" and not is_admin_user:
        return (
            f"✨ 𝗘𝗥𝗜𝗫 𝗟𝗜𝗞𝗘 𝗕𝗢𝗧 ✨\n{LINE}\n"
            f"🌐 `/like <uid>` – ind only\n"
            f"🌐 `/like <region> <uid>` – any region\n"
            f"📌 Regions: `{' '.join(sorted(ALLOWED_REGIONS))}`\n"
            f"📌 Example: `/like ind 11214489525`\n{LINE}\n"
            f"📊 `/myinfo` – Your limit\n"
            f"🆔 `/id` – Reply to a message to get that user's ID\n{LINE}"
        )

    if is_admin_user:
        return (
            f"👑 𝗔𝗗𝗠𝗜𝗡 𝗖𝗢𝗡𝗧𝗥𝗢𝗟 𝗣𝗔𝗡𝗘𝗟 👑\n{LINE}\n"
            f"👋 Welcome, *{name}*\n\n"
            f"🔌 *Public APIs Loaded* : `{len(APIS)}/4`\n"
            f"💎 *Premium APIs Loaded* : `{len(PREMIUM_APIS)}/2`\n"
            f"📸 *Like Photo* : {'✅ Set' if photo_state.get('file_id') else '❌ Not set'}\n\n"
            f"🌐 *Public* : `{public['config']['status'].upper()}` | "
            f"lim=`{public['config']['limit']}`\n{LINE}\n"
            f"📋 /help – all commands\n"
            f"⚙️ /admin – panel"
        )

    return (
        f"🐍 𝗪𝗘𝗟𝗖𝗢𝗠𝗘 𝗧𝗢 𝗘𝗥𝗜𝗫 𝗟𝗜𝗞𝗘 𝗕𝗢𝗧 🐍\n{LINE}\n"
        f"❤️ *Welcome, Free Fire Players!*\n\n"
        f"🔥 Join our Official Group to get free Likes on your Free Fire ID and "
        f"exchange Likes with other players.\n\n"
        f"💎 *𝗘𝗥𝗜𝗫 𝗟𝗜𝗞𝗘 𝗚𝗥𝗢𝗨𝗣*\n"
        f"🎁 Free Like Community\n"
        f"⚡ Easy & Fast Like Service\n"
        f"🤝 Friendly Gaming Community\n\n"
        f"👇 *𝗝𝗢𝗜𝗡 𝗢𝗨𝗥 𝗢𝗙𝗙𝗜𝗖𝗜𝗔𝗟 𝗚𝗥𝗢𝗨𝗣 𝗡𝗢𝗪* 👇\n"
        f"🔗 [https://t.me/freefireindia0like](https://t.me/freefireindia0like)\n{LINE}\n"
        f"👋 Hello, *{name}*\n"
        f"🆔 *Your Telegram ID* : `{uid}`\n\n"
        f"🌐 *𝗣𝘂𝗯𝗹𝗶𝗰-𝗟𝗶𝗸𝗲 (𝗜𝗡𝗗)* {vippub_tag}\n"
        f"   `/like <uid>`  → ind\n"
        f"   `/like <region> <uid>`  → any region\n"
        f"   📅 {upub}/{lpub if lpub<999999 else '∞'}\n{LINE}\n"
        f"📖 `/help` – Full guide\n"
        f"🎁 `/myrefer` – Referral link & profile\n"
        f"🛍 `/myshop` – Premium MyShop\n"
        f"💰 `/bal` – Your credits & coins\n"
        f"🏆 `/leaderboard` – Referral leaderboard\n"
        f"📊 `/myinfo` – Your limit\n"
        f"🆔 `/id` – Reply to a message to get that user's ID\n"
        f"🆔 `/g_id` – Group ID\n{LINE}\n"
        f"🎨 *Want to build your own bot?* Tap the button below 👇\n{LINE}\n"
        f"❤️ *𝗧𝗛𝗔𝗡𝗞 𝗬𝗢𝗨 𝗙𝗢𝗥 𝗨𝗦𝗜𝗡𝗚 𝗘𝗥𝗜𝗫 𝗕𝗢𝗧!* 🐍"
    )

def start_keyboard():
    row0 = [cbtn("💎 𝐉𝐎𝐈𝐍 𝐄𝐑𝐈𝐗 𝐋𝐈𝐊𝐄 𝐆𝐑𝐎𝐔𝐏", "success", url="https://t.me/ffindialike1")]
    row1 = [cbtn("⚡ 𝐄𝐑𝐈𝐗 𝐀𝐔𝐓𝐎 𝐋𝐈𝐊𝐄 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 ⚡", "success", url="https://t.me/freefireindia0like")]
    row2 = [cbtn("🤖 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐎𝐖𝐍 𝐁𝐎𝐓", "primary", url="https://t.me/UK_ERIX")]
    return InlineKeyboardMarkup([row0, row1, row2])

def register_started(user):
    """Remember everybody who pressed /start in the bot's inbox (needed before getting likes + for /broadcast)."""
    k = str(user.id)
    st = public.setdefault("started", {})
    if k not in st:
        st[k] = {"name": (user.full_name or "User")[:40],
                 "username": user.username or "", "date": today_str()}
        save_pub()

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    name = update.effective_user.first_name or "User"
    chat_type = update.effective_chat.type
    if chat_type == "private" and not update.effective_user.is_bot:
        register_started(update.effective_user)

    if chat_type == "private" and context.args and context.args[0].startswith("ref_"):
        refer_register(update.effective_user, context.args[0])

    if chat_type == "private" and not is_admin(uid):
        missing = await get_missing_joins(context.bot, uid)
        if missing:
            await update.message.reply_text(
                f"🔒 *𝗝𝗢𝗜𝗡 𝗥𝗘𝗤𝗨𝗜𝗥𝗘𝗗*\n{LINE}\n"
                f"To use this bot, please join the groups/channels below\n"
                f"and then tap *Verify*.\n\n👇",
                parse_mode=ParseMode.MARKDOWN, reply_markup=pub_join_keyboard(missing)
            )
            await send_pack_sticker(update, context, JOIN_STICKER_PACK)
            return
        await refer_credit(context, update.effective_user)

    if chat_type == "private" and context.args and context.args[0] == "shop_cplan":
        context.user_data["auto_days"] = COIN_PLAN_DAYS
        context.user_data["auto_pay"] = "n"
        await shop_auto_start(update, context); return
    if chat_type == "private" and context.args and context.args[0].startswith("shop_auto"):
        payload = context.args[0].split("_")
        context.user_data["auto_days"] = int(payload[2]) if len(payload) > 2 and payload[2].isdigit() else None
        context.user_data["auto_pay"] = "c"
        await shop_auto_start(update, context); return

    text = start_design(name, chat_type, uid)
    await reply(update, text, reply_markup=start_keyboard())

# ══════════════════════════════════════════════════
#  📖 /HELP (Full Guide)
# ══════════════════════════════════════════════════
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    lines = [
        "📖 𝗖𝗢𝗠𝗠𝗔𝗡𝗗 𝗚𝗨𝗜𝗗𝗘 📖", LINE, "",
        "👤 *𝗨𝘀𝗲𝗿 𝗖𝗼𝗺𝗺𝗮𝗻𝗱𝘀*", LINE,
        "`/start` – Bot start karo",
        "`/help` – Command guide",
        "`/like <uid>` – Free Fire likes (daily limit ke andar)",
        "`/like <region> <uid>` – Region ke saath likes",
        "`/myinfo` – Apni daily limit, used likes aur balance dekho",
        "`/myrefer` – Referral link aur coins",
        "`/myshop` – Coins se limit / Premium Auto Like kharido",
        "`/bal` – Credits aur coins dekho",
        "`/leaderboard` – Referral leaderboard",
        "`/id` – User ID dekho",
        "`/g_id` – Group ID dekho",
        "`/top` – Aaj ke top like users",
        "`/stats` – Aaj ke stats",
        "`/user_like` – Aaj ke users ki like details",
        "",
        "💰 *𝗖𝗢𝗜𝗡 𝗦𝗬𝗦𝗧𝗘𝗠*", LINE,
        "• 1 successful referral = 1 coin",
        "• MyShop mein coins se +1 daily like limit kharido",
        "• +1 limit ki starting price 2 coins hai; next upgrades ki price badhti hai",
        "• Premium Auto Like: 5 days = 10 coins",
        "• Daily like limit khatam hone par next reset ka wait karo ya MyShop se limit upgrade karo",
        "",
        "📌 *𝗟𝗜𝗞𝗘 𝗥𝗨𝗟𝗘𝗦*", LINE,
        "• Likes daily limit ke andar hi milenge",
        "• Force-join verification aur group rules apply ho sakte hain",
        "• `/myinfo` se remaining limit check karo",
        "• Limit reset: 12:00 AM India time",
        "",
    ]

    if is_admin(uid):
        lines += [
            "👑 *𝗢𝘄𝗻𝗲𝗿 / 𝗔𝗱𝗺𝗶𝗻 𝗖𝗼𝗺𝗺𝗮𝗻𝗱𝘀*", LINE, "",
            "💳 *𝗖𝗿𝗲𝗱𝗶𝘁 / 𝗥𝗲𝗳𝗲𝗿*", LINE,
            "`/med_x <id> +10/-10` – Credits add/remove",
            "`/all_user_refer` – Users ki referral list",
            "",
            "⚙️ *𝗔𝗣𝗜 / 𝗟𝗶𝗸𝗲*", LINE,
            "`/api` – API information",
            "`/api_check` – API server check",
            "`/apistatus` – Public API status",
            "`/apireset` – Public API reset",
            "`/next_api` – Next API select karo",
            "`/restart` – Bot restart",
            "`/max <uid>` – Max likes",
            "",
            "🤖 *𝗔𝗱𝗺𝗶𝗻 𝗔𝘂𝘁𝗼 𝗟𝗶𝗸𝗲*", LINE,
            "`/autolike <uid> [total]` – UID register",
            "`/autolike_list` – Auto-like UID list",
        "`/autolike_result_off` – Auto Like public results OFF",
        "`/autolike_result_on` – Auto Like public results ON",
            "`/runautolike` – Auto-like manually run",
            "`/autolist` – Auto-like list",
            "`/autorm <uid>` – Auto-like UID remove",
            "`/testfailedlog` – Failure channel test",
            "",
            "📸 *𝗣𝗵𝗼𝘁𝗼*", LINE,
            "`/set_like_photo_ms` – Like result photo set",
            "`/remove_photo` – Like photo remove",
            "",
            "🌐 *𝗣𝘂𝗯𝗹𝗶𝗰 𝗕𝗼𝘁*", LINE,
            "`/public_bot_on` – Public bot ON",
            "`/public_bot_off` – Public bot OFF",
            "`/public_bot_allow` – Group allow karo",
            "`/setlimitpub <n>` – Public limit set karo",
            "`/groups` – Groups list",
            "",
            "💎 *𝗩𝗜𝗣*", LINE,
            "`/VIP <id> <limit>` – VIP add",
            "`/banvip <id>` – VIP remove",
            "`/vip_list` – VIP list",
            "",
            "🛡 *𝗙𝗼𝗿𝗰𝗲 𝗝𝗼𝗶𝗻*", LINE,
            "`/add_group @username` – Group add",
            "`/xxx_add_group @username` – Group remove",
            "`/add_channel @username` – Channel add",
            "`/xxx_add_channel @username` – Channel remove",
            "",
            "⛔ *𝗕𝗮𝗻 / 𝗨𝗻𝗯𝗮𝗻*", LINE,
            "`/ban_user <id>` – User ban",
            "`/unban_user <id>` – User unban",
            "`/public_like_ban <id>` – Public like ban",
            "`/public_like_unban <id>` – Public like unban",
            "",
            "🔇 *𝗠𝘂𝘁𝗲*", LINE,
            "`/like_bot_mute` – Group mein bot mute",
            "`/like_bot_unmute` – Bot unmute",
            "`/muted_groups` – Muted groups list",
            "",
            "📢 *𝗢𝘁𝗵𝗲𝗿 𝗔𝗱𝗺𝗶𝗻*", LINE,
            "`/admin` – Admin panel",
            "`/broadcast` – Broadcast message",
            "`/backup` – Data backup inbox mein",
            "`/cancel` – Current action cancel karo",
            "",
        ]

    lines.append(LINE)
    try:
        await reply(update, "\n".join(lines))
    except Exception as e:
        logger.error(f"Help command error: {e}")
        await update.effective_message.reply_text("\n".join(lines))
# ══════════════════════════════════════════════════
#  📸 PHOTO
# ══════════════════════════════════════════════════
async def set_photo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/set_like_photo_ms — run the command, then send the photo you want to show with like results."""
    uid = update.effective_user.id
    if not is_owner(uid): return
    msg = update.effective_message
    target = None
    if msg.reply_to_message and msg.reply_to_message.photo:
        target = msg.reply_to_message.photo[-1].file_id
    elif msg.photo:
        target = msg.photo[-1].file_id
    elif msg.reply_to_message and msg.reply_to_message.document:
        if (msg.reply_to_message.document.mime_type or "").startswith("image/"):
            target = msg.reply_to_message.document.file_id
    if not target:
        context.user_data["photo_wait"] = _time.time()
        await reply(update,
            f"📸 *𝗦𝗘𝗧 𝗟𝗜𝗞𝗘 𝗣𝗛𝗢𝗧𝗢*\n{LINE}\n"
            f"📤 Now send the photo you want to show with the like result.\n"
            f"❌ Cancel: /cancel")
        return
    await _save_like_photo(update, context, target)

async def _save_like_photo(update, context, file_id):
    uid = update.effective_user.id
    context.user_data.pop("photo_wait", None)
    photo_state["file_id"] = file_id
    photo_state["set_by"] = uid
    photo_state["date"] = today_str()
    save_photo()
    await reply(update,
        f"✅ *𝗟𝗜𝗞𝗘 𝗣𝗛𝗢𝗧𝗢 𝗦𝗘𝗧*\n{LINE}\n"
        f"📸 This photo will now be shown with every like result.\n"
        f"📅 Date: `{today_str()}`\n{LINE}\n"
        f"Remove: `/remove_photo`")

async def photo_wait_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """The photo sent right after /set_like_photo_ms becomes the like photo."""
    w = context.user_data.get("photo_wait")
    m = update.effective_message
    user = update.effective_user
    if not w or not m or not user or not is_owner(user.id): return
    if _time.time() - w > 600:
        context.user_data.pop("photo_wait", None); return
    fid = None
    if m.photo: fid = m.photo[-1].file_id
    elif m.document and (m.document.mime_type or "").startswith("image/"): fid = m.document.file_id
    if not fid: return
    await _save_like_photo(update, context, fid)
    raise ApplicationHandlerStop

async def remove_photo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return
    old = photo_state.get("file_id")
    photo_state["file_id"] = None
    save_photo()
    await reply(update, f"🗑 *𝗣𝗛𝗢𝗧𝗢 𝗥𝗘𝗠𝗢𝗩𝗘𝗗*\n{LINE}\n"
                        f"{'Photo removed.' if old else 'No photo was set.'}")

# ══════════════════════════════════════════════════
#  🆔 /id
# ══════════════════════════════════════════════════
async def g_id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/g_id — group ID (the old /id)"""
    chat = update.effective_chat
    user = update.effective_user
    msg = update.effective_message
    if chat.type == "private":
        text = (f"🆔 *𝗜𝗗 𝗜𝗡𝗙𝗢*\n{LINE}\n"
                f"👤 *Your User ID* : `{user.id}`\n"
                f"📛 *Name* : {user.full_name}\n"
                f"🔗 *Username* : {'@'+user.username if user.username else '—'}\n"
                f"💬 *Chat Type* : Private\n{LINE}")
        if msg.reply_to_message and msg.reply_to_message.from_user:
            t = msg.reply_to_message.from_user
            text += (f"\n👤 *Replied User ID* : `{t.id}`\n"
                     f"📛 *Name* : {t.full_name}\n"
                     f"🔗 *Username* : {'@'+t.username if t.username else '—'}\n")
    else:
        blocked = " 🚫 BLOCKED" if is_group_blocked(chat.id) else ""
        text = (f"🆔 *𝗚𝗥𝗢𝗨𝗣 𝗜𝗗{blocked}*\n{LINE}\n"
                f"📛 *Name* : {chat.title}\n"
                f"🆔 *Chat ID* : `{chat.id}`\n"
                f"🔗 *Username* : {'@'+chat.username if chat.username else '—'}\n"
                f"💬 *Type* : {chat.type}\n"
                f"👤 *Your ID* : `{user.id}`\n{LINE}")
        if msg.reply_to_message and msg.reply_to_message.from_user:
            t = msg.reply_to_message.from_user
            text += (f"\n👤 *Replied User ID* : `{t.id}`\n"
                     f"📛 *Name* : {t.full_name}\n"
                     f"🔗 *Username* : {'@'+t.username if t.username else '—'}\n")
    await reply(update, text)

async def id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/id — reply to someone's message to get their ID (without a reply: your own ID)"""
    msg = update.effective_message
    if not msg: return
    target = msg.reply_to_message
    if target is None:
        u = update.effective_user
        await reply(update, f"🆔 *𝗬𝗢𝗨𝗥 𝗜𝗗*\n{LINE}\n👤 {md_escape(u.full_name)}\n🆔 `{u.id}`\n{LINE}\n"
                            f"💡 Reply to someone's message with /id to get their ID")
        return
    u = target.from_user
    if not u:
        await reply(update, "❌ Couldn't find an ID for this message."); return
    un = f"@{u.username}" if u.username else "—"
    await reply(update, f"🆔 *𝗨𝗦𝗘𝗥 𝗜𝗗*\n{LINE}\n👤 {md_escape(u.full_name)}\n🔖 {md_escape(un)}\n🆔 `{u.id}`")

# ══════════════════════════════════════════════════
#  📊 /myinfo
# ══════════════════════════════════════════════════
@admin_only
async def apistatus_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _health_roll()
    cur = APIS[api_cursor()]["name"] if APIS else ""
    lines = [f"🔌 *𝗔𝗣𝗜 𝗦𝗧𝗔𝗧𝗨𝗦*\n{LINE}"]
    for a in APIS:
        n = a["name"]
        mark = "▶️ " if n == cur else ""
        if n == cur and n not in _api_health["disabled"]:
            mark = f"▶️ ({int(_api_health.get('served', 0))}/{API_ROTATE_EVERY}) "
        if n in _api_health["disabled"]:
            lines.append(f"{mark}`{n}` — 🚫 OFF until 04:00 AM (limit finished)")
        else:
            k = len(_api_health["quota"].get(n, []))
            extra = f" — ⚠️ no-likes strike {k}/{API_QUOTA_STRIKES}" if k else ""
            lines.append(f"{mark}`{n}` — 🟢 ON{extra}")
        st = _api_health.get("stats", {}).get(n)
        if st: lines.append(f"      ✅ {st.get('ok', 0)} likes given · 🚫 {st.get('quota', 0)} refused · ❌ {st.get('error', 0)} errors (today)")
    for a in PREMIUM_APIS:
        lines.append(f"`{a['name']}` — 💎 premium (always on)")
    lines.append(f"{LINE}\n▶️ = current API | `/next_api` – switch to the next one\n"
                 f"♻️ `/apireset` – all on | `/apireset 2` – only API-2\n"
                 f"🔁 Every API gives {API_ROTATE_EVERY} likes, then the next one takes over.\n"
                 f"ℹ️ An API is switched off only after {API_QUOTA_STRIKES} different UIDs in a row got no likes from it.")
    await reply(update, "\n".join(lines))

@owner_only
async def next_api_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/next_api — move to the next public API (…→3→4→1→…). The chosen API is switched on and used first."""
    if not APIS:
        await reply(update, "⚠️ No public API configured."); return
    _health_roll()
    old = api_cursor()
    new = (old + 1) % len(APIS)
    api_reset(APIS[new]["name"])               # choosing an API = switch it on
    _api_health["cursor"] = new; _api_health["served"] = 0
    save_json(FILE_API_HEALTH, _api_health)
    order = " → ".join(("▶️" if a["name"] == APIS[new]["name"] else "") + a["name"] for a in api_order(APIS))
    await reply(update, f"🔀 *𝗔𝗣𝗜 𝗦𝗪𝗜𝗧𝗖𝗛𝗘𝗗*\n{LINE}\n"
                        f"⏹ Before : `{APIS[old]['name']}`\n▶️ Now : `{APIS[new]['name']}`\n{LINE}\n"
                        f"Order : {order}\n_Send /next_api again for the next one._")

@admin_only
async def apireset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args and context.args[0].isdigit():
        api_reset(f"API-{context.args[0]}")
        await reply(update, f"♻️ API-{context.args[0]} is back on.")
    else:
        api_reset()
        await reply(update, "♻️ All APIs are back on.")

async def myinfo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    lpub, upub = get_pub_limit(uid), get_pub_used(uid)
    tagpub = "👑 𝗔𝗗𝗠𝗜𝗡" if is_admin(uid) else ("💎 𝗩𝗜𝗣" if str(uid) in public["vip"] else ("🚫 𝗕𝗔𝗡𝗡𝗘𝗗" if str(uid) in public["banned"] else "🆓 𝗣𝗨𝗕𝗟𝗜𝗖"))
    msg = (f"📊 *𝗬𝗢𝗨𝗥 𝗜𝗡𝗙𝗢*\n{LINE}\n"
           f"🆔 𝗨𝗜𝗗 : `{uid}`\n{LINE}\n"
           f"🌐 *𝗣𝘂𝗯𝗹𝗶𝗰-𝗟𝗶𝗸𝗲* ({tagpub})\n"
           f"  📅 𝗟𝗶𝗺𝗶𝘁 : *{lpub if lpub<999999 else '∞'}*\n"
           f"  ✅ 𝗨𝘀𝗲𝗱 : *{upub}*\n"
           f"  🎯 𝗥𝗲𝗺𝗮𝗶𝗻 : *{max(0, lpub-upub) if lpub<999999 else '∞'}*\n{LINE}\n"
           f"💳 𝗖𝗿𝗲𝗱𝗶𝘁𝘀 : *{credit_balance(uid)}*   🪙 𝗖𝗼𝗶𝗻𝘀 : *{coin_balance(uid)}*\n{LINE}\n"
           f"⏰ 𝗥𝗲𝘀𝗲𝘁 : *{next_reset_str()}*")
    await reply(update, msg)

# ══════════════════════════════════════════════════
#  ══════════ /VIP & /banvip ══════════
# ══════════════════════════════════════════════════
async def vip_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only."); return
    if len(context.args) != 2:
        await reply(update,
            f"💎 *𝗩𝗜𝗣 𝗦𝗘𝗧𝗨𝗣*\n{LINE}\n"
            f"📌 Usage:\n`/VIP <telegram_id> <limit>`\n\n"
            f"📝 Examples:\n"
            f"`/VIP 8433104172 5` → 5 likes per day\n"
            f"`/VIP 8433104172 999999` → unlimited\n{LINE}")
        return
    uid_str, limit_str = context.args
    if not uid_str.isdigit() or not limit_str.isdigit():
        await reply(update, "❌ Both values must be numbers."); return
    uid = int(uid_str); limit = int(limit_str)
    like100["vip"][str(uid)] = {"per_day": limit, "by": update.effective_user.id, "date": today_str()}
    public["vip"][str(uid)] = {"per_day": limit, "by": update.effective_user.id, "date": today_str()}
    save_100(); save_pub()
    await reply(update,
        f"💎 *𝗩𝗜𝗣 𝗔𝗗𝗗𝗘𝗗*\n{LINE}\n"
        f"👤 User ID : `{uid}`\n"
        f"📅 Daily Limit : *{limit if limit < 999999 else '∞'}*\n"
        f"✅ From now this user can take "
        f"*{limit if limit < 999999 else 'unlimited'}* likes per day.\n{LINE}\n"
        f"Remove: `/banvip {uid}`")

async def banvip_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only."); return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await reply(update, "❌ `/banvip <telegram_id>`"); return
    uid = int(context.args[0])
    removed = False
    if str(uid) in like100["vip"]:
        del like100["vip"][str(uid)]; removed = True
    if str(uid) in public["vip"]:
        del public["vip"][str(uid)]; removed = True
    if not removed:
        await reply(update, f"ℹ️ `{uid}` is not in the VIP list."); return
    save_100(); save_pub()
    await reply(update,
        f"🚫 *𝗩𝗜𝗣 𝗥𝗘𝗠𝗢𝗩𝗘𝗗*\n{LINE}\n"
        f"👤 User ID : `{uid}`\n"
        f"❌ No longer a VIP.\n{LINE}")

async def vip_list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only."); return
    vips = set(list(like100["vip"].keys()) + list(public["vip"].keys()))
    if not vips:
        await reply(update, f"💎 *𝗩𝗜𝗣 𝗟𝗜𝗦𝗧*\n{LINE}\n❌ No VIP users."); return
    lines = [f"💎 *𝗩𝗜𝗣 𝗟𝗜𝗦𝗧* ({len(vips)})\n{LINE}"]
    for i, uid in enumerate(sorted(vips), 1):
        info = like100["vip"].get(uid) or public["vip"].get(uid, {})
        lim = info.get("per_day", "∞")
        lines.append(f"{i}. `{uid}` — {lim if (lim and lim < 999999) else '∞'}/day")
    lines.append(LINE)
    await reply(update, "\n".join(lines))

# ══════════════════════════════════════════════════
#  ══════════ FORCE-JOIN ADD/REMOVE ══════════
# ══════════════════════════════════════════════════
async def _resolve_chat(bot, uname):
    uname = uname.strip()
    if uname.startswith("https://t.me/"):
        uname = "@" + uname.split("https://t.me/")[-1].split("?")[0].strip("/")
    if not uname.startswith("@"):
        uname = "@" + uname
    return await bot.get_chat(uname)

@owner_only
async def add_group_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await reply(update, f"❌ *𝗨𝘀𝗮𝗴𝗲*\n`/add_group @username`"); return
    target = context.args[0]
    try:
        chat = await _resolve_chat(context.bot, target)
    except Exception as e:
        await reply(update, f"❌ Chat not found: `{e}`"); return
    if chat.type not in ("group", "supergroup"):
        await reply(update, "❌ This is not a group."); return
    invite = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else None)
    if not invite:
        try:
            inv = await context.bot.create_chat_invite_link(chat.id)
            invite = inv.invite_link
        except Exception as e:
            await reply(update, f"❌ Could not create an invite link: `{e}`\nMake the bot an admin."); return

    for g in public["force_join"]["groups"]:
        if g.get("chat_id") == chat.id:
            await reply(update, "ℹ️ This group is already added."); return
    public["force_join"]["groups"].append({
        "chat_id": chat.id, "title": chat.title,
        "invite_link": invite,
        "username": chat.username
    })
    save_pub()
    tail = f"Remove: `/xxx_add_group @{chat.username}`" if chat.username else f"Remove: `/xxx_add_group {chat.id}`"
    await reply(update,
        f"✅ *𝗚𝗥𝗢𝗨𝗣 𝗔𝗗𝗗𝗘𝗗*\n{LINE}\n"
        f"📛 {chat.title}\n🆔 `{chat.id}`\n"
        f"🔗 {invite}\n{LINE}\n"
        f"Users must now join this group.\n{tail}")

@owner_only
async def xxx_add_group_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await reply(update, "❌ `/xxx_add_group @username`"); return
    raw = context.args[0].strip()
    removed = None
    if raw.lstrip("-").isdigit():
        cid = int(raw)
        for g in list(public["force_join"]["groups"]):
            if g.get("chat_id") == cid:
                public["force_join"]["groups"].remove(g); removed = g; break
    else:
        uname = raw.lower().lstrip("@")
        for g in list(public["force_join"]["groups"]):
            if (g.get("username") or "").lower() == uname:
                public["force_join"]["groups"].remove(g); removed = g; break
    if not removed:
        await reply(update, f"ℹ️ `{raw}` is not in the list."); return
    save_pub()
    await reply(update,
        f"✅ *𝗚𝗥𝗢𝗨𝗣 𝗥𝗘𝗠𝗢𝗩𝗘𝗗*\n{LINE}\n"
        f"📛 {removed.get('title')}\n"
        f"🆔 `{removed.get('chat_id')}`\n{LINE}")

@owner_only
async def add_channel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await reply(update, "❌ `/add_channel @username`"); return
    try:
        chat = await _resolve_chat(context.bot, context.args[0])
    except Exception as e:
        await reply(update, f"❌ Not found: `{e}`"); return
    if chat.type != "channel":
        await reply(update, "❌ This is not a channel."); return
    invite = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else None)
    if not invite:
        try:
            inv = await context.bot.create_chat_invite_link(chat.id)
            invite = inv.invite_link
        except Exception as e:
            await reply(update, f"❌ Could not create an invite link: `{e}`\nMake the bot an admin."); return
    for c in public["force_join"]["channels"]:
        if c.get("chat_id") == chat.id:
            await reply(update, "ℹ️ Already added."); return
    public["force_join"]["channels"].append({
        "chat_id": chat.id, "title": chat.title,
        "invite_link": invite, "username": chat.username
    })
    save_pub()
    tail = f"`@{chat.username}`" if chat.username else f"`{chat.id}`"
    await reply(update,
        f"✅ *𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗔𝗗𝗗𝗘𝗗*\n{LINE}\n"
        f"📛 {chat.title}\n🆔 `{chat.id}`\n🔗 {invite}\n{LINE}\n"
        f"Remove: `/xxx_add_channel {tail}`")

@owner_only
async def xxx_add_channel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await reply(update, "❌ `/xxx_add_channel @username`"); return
    raw = context.args[0].strip()
    removed = None
    if raw.lstrip("-").isdigit():
        cid = int(raw)
        for c in list(public["force_join"]["channels"]):
            if c.get("chat_id") == cid:
                public["force_join"]["channels"].remove(c); removed = c; break
    else:
        uname = raw.lower().lstrip("@")
        for c in list(public["force_join"]["channels"]):
            if (c.get("username") or "").lower() == uname:
                public["force_join"]["channels"].remove(c); removed = c; break
    if not removed:
        await reply(update, f"ℹ️ `{raw}` is not in the list."); return
    save_pub()
    await reply(update,
        f"✅ *𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗥𝗘𝗠𝗢𝗩𝗘𝗗*\n{LINE}\n"
        f"📛 {removed.get('title')}\n🆔 `{removed.get('chat_id')}`\n{LINE}")

# ══════════════════════════════════════════════════
#  LIKE COMMANDS
# ══════════════════════════════════════════════════
async def safe_edit(proc, text):
    """Markdown break hone par bhi (nickname mein _ * ho) message nahi atkega"""
    for pm in (ParseMode.HTML, ParseMode.MARKDOWN, None):
        t = text if pm else text.replace("*", "").replace("`", "").replace("<", "").replace(">", "")
        try:
            if proc.photo: await proc.edit_caption(caption=t, parse_mode=pm)
            else: await proc.edit_text(t, parse_mode=pm)
            return True
        except Exception as e:
            if "not modified" in str(e).lower(): return True
            if "too long" in str(e).lower() and proc.photo:      # photo caption 1024 se zyada ho to naye message mein bhejo
                try: await proc.reply_text(t, parse_mode=pm); return True
                except Exception: pass
    return False

def remember_name(user):
    try:
        public.setdefault("names", {})[str(user.id)] = (user.full_name or "User")[:40]
    except Exception: pass

async def _do_like(update, context, target, region, is_100=False):
    uid = update.effective_user.id
    # same user ek saath kai commands dekar limit cross nahi kar payega
    if not is_admin(uid):
        if uid in _inflight:
            await reply(update, "⏳ Your previous request is still processing, please wait."); return
        _inflight.add(uid)
    try:
        await _do_like_inner(update, context, target, region, is_100)
    finally:
        _inflight.discard(uid)

# ══════════════════════════════════════════════════
#  💎 PREMIUM LOADING + 🎴 like se pehle sticker
# ══════════════════════════════════════════════════
LIKE_STICKER_PACK = "Haffffffff8"      # likes were given (sent at the end of the like)
FAIL_STICKER_PACK = "AlyaBottss"       # likes could not be given
JOIN_STICKER_PACK = "AlyaBotss"        # user is asked to join a group/channel
ADMIN_STICKER_PACK = "ascccccuy"       # the owner took a like
INVALID_STICKER_PACK = "Asdfffff8"     # the user typed a wrong UID
_STK = {}                              # pack -> {"ids": [...], "t": ts}
LOAD_SECS = 3.0          # bar lagbhag itne time mein 95% tak pahunchta hai (API finish hote hi result dikhata hai)
LOAD_TICK = 2.0           # kitne seconds ke interval par message edit (flood limit se bachne ke liye)
_SPIN = ("◐", "◓", "◑", "◒")
_STAGES = (
    (0,  "🔌 Connecting to premium servers"),
    (22, "🔐 Verifying UID & region"),
    (45, "🚀 Sending likes"),
    (70, "📡 Syncing results"),
    (88, "💎 Finalizing"),
)

async def _pick_like_sticker(bot, pack=None):
    """pack se random sticker (pack 1 hour cache)."""
    pack = pack or LIKE_STICKER_PACK
    try:
        c = _STK.get(pack) or {"ids": [], "t": 0.0}
        if not c["ids"] or _time.time() - c["t"] > 3600:
            st = await bot.get_sticker_set(pack)
            ids = [x.file_id for x in st.stickers]
            if ids: c = _STK[pack] = {"ids": ids, "t": _time.time()}
        if c["ids"]:
            import random
            return random.choice(c["ids"])
    except Exception as e:
        logger.warning(f"sticker pack {pack}: {e}")
    return None

async def send_pack_sticker(update, context, pack):
    return
    """pack se random sticker reply mein bhejta hai (delete nahi hota). Error ho to quietly skip."""
    try:
        sid = await asyncio.wait_for(_pick_like_sticker(context.bot, pack), timeout=4)
        if sid:
            await update.effective_message.reply_sticker(sticker=sid)
    except Exception as e:
        logger.warning(f"sticker {pack}: {e.__class__.__name__}")

def _bar(pct, n=12):
    f = int(round(n * pct / 100))
    return "▰" * f + "▱" * (n - f)

def _loading_text(target, region, pct, tick, api_name=None):
    stage = [t for p, t in _STAGES if pct >= p][-1]
    api_label = api_name or f"{len(APIS)} API"
    return (f"💎 *𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗟𝗜𝗞𝗘 𝗘𝗡𝗚𝗜𝗡𝗘*\n{LINE}\n"
            f"🆔 `{target}`   🌐 {region.upper()}   🔌 {api_label}\n{LINE}\n"
            f"{_SPIN[tick % 4]} {stage}...\n\n"
            f"`{_bar(pct)}` *{pct}%*\n{LINE}\n"
            f"✨ Please wait, your likes are on the way")

async def _loading_anim(proc, target, region, api_name=None):
    """API call ke dauran selected API ka loading bar dikhata hai."""
    t0 = _time.time(); tick = 0
    try:
        while True:
            await asyncio.sleep(LOAD_TICK)
            tick += 1
            pct = min(95, int((_time.time() - t0) / LOAD_SECS * 95))
            txt = _loading_text(target, region, pct, tick, api_name)
            try:
                if proc.photo: await proc.edit_caption(caption=txt, parse_mode=ParseMode.MARKDOWN)
                else: await proc.edit_text(txt, parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                m = str(e).lower()
                if "retry" in m or "flood" in m: await asyncio.sleep(3)
    except asyncio.CancelledError:
        pass

async def _do_like_inner(update, context, target, region, is_100):
    stk_holder = []
    try:
        ok = await _do_like_core(update, context, target, region, is_100, stk_holder)
        if ok is not None:                                # result dikhane ke baad sticker
            pass
    finally:
        for m in stk_holder:
            try: await m.delete()
            except Exception: pass

async def _do_like_core(update, context, target, region, is_100, stk_holder):
    uid = update.effective_user.id
    proc_text = _loading_text(target, region, 0, 0)
    # API start karne se pehle sticker load ka wait kiye bina turant loading message dikhaya jata hai.
    stk_msg = None
    fid = photo_state.get("file_id")
    try:
        if fid:
            proc = await update.effective_message.reply_photo(
                photo=fid, caption=proc_text, parse_mode=ParseMode.MARKDOWN)
        else:
            proc = await update.effective_message.reply_text(proc_text, parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"proc send: {e}")
        try: proc = await update.effective_message.reply_text(proc_text, parse_mode=ParseMode.MARKDOWN)
        except Exception as e2:
            logger.error(f"proc send fallback: {e2}"); return None

    anim = asyncio.create_task(_loading_anim(proc, target, region))
    try:
        data = await call_api_with_fallback(region, target)
    except Exception as e:
        logger.error(f"call_api crashed: {e}", exc_info=True)
        data = {"error": "Internal error, please try again."}
    finally:
        anim.cancel()
        try: await anim
        except Exception: pass

    if data and data.get("closed"):
        await react(update, "😐")
        await safe_edit(proc, fmt_closed())
        return False
    if data and data.get("invalid_uid"):
        await react(update, "😐")
        await safe_edit(proc, fmt_invalid_uid(target, region))
        return "invalid"
    if not data or "error" in data:
        await react(update, "😐")
        await safe_edit(proc, fmt_error(f"`{(data or {}).get('error', 'unknown')}`"))
        return False

    st = data.get("status")
    if st == 1 and data.get("LikesGivenByAPI", 0) > 0:
        given = data["LikesGivenByAPI"]
        remember_name(update.effective_user)
        if is_100: update_100_used(uid)
        else: update_pub_used(uid)
        if is_admin(uid): save_pub()
        msg = fmt_success(data.get("used_api", "?"),
            data.get("PlayerNickname", "Unknown"),
            data.get("UID", target), region,
            data.get("LikesbeforeCommand", 0), given,
            data.get("LikesafterCommand", 0),
            data.get("per_api", {}))
        await safe_edit(proc, msg)
        await react(update, "🎉")
        try:
            await context.bot.send_message(AUTO_LIKE_CHANNEL, msg, parse_mode=ParseMode.HTML)
        except Exception as e:
            logger.warning(f"normal like channel notify failed: {e}")
        return True
    elif st in (1, 2):
        await react(update, "😐")
        await safe_edit(proc, fmt_already())
    else:
        await react(update, "😐")
        await safe_edit(proc, fmt_error(f"*status:* `{st}`"))
    return False

UID_MIN_LEN, UID_MAX_LEN = 8, 12          # a real Free Fire UID has 8-12 digits

def uid_format_ok(u):
    u = str(u)
    return u.isdigit() and UID_MIN_LEN <= len(u) <= UID_MAX_LEN and not u.startswith("0")

_INVALID_WORDS = [w.strip() for w in os.getenv(
    "INVALID_UID_WORDS", "invalid,not found,wrong,incorrect,does not exist,doesn't exist,no player,player not,unknown uid,uid not,not exist,no such").split(",") if w.strip()]
_NOT_INVALID_WORDS = ("key", "token", "auth", "limit", "quota", "expired", "permission", "rate", "forbidden", "unauthor", "maintenance")

def looks_invalid_uid(msg):
    """Does an API error text say that the UID itself is wrong (and not that the API key / limit is the problem)?"""
    m = str(msg or "").lower()
    if not m: return False
    if any(w in m for w in _NOT_INVALID_WORDS): return False
    return any(w in m for w in _INVALID_WORDS)

def fmt_invalid_uid(uid, region):
    shown = re.sub(r"[`*_\[\]]", "", str(uid))[:20] or "—"
    return (f"❌ *𝗜𝗡𝗩𝗔𝗟𝗜𝗗 𝗨𝗜𝗗*\n{LINE}\n"
            f"🚫 *𝗬𝗢𝗨𝗥 𝗨𝗜𝗗 𝗜𝗦 𝗪𝗥𝗢𝗡𝗚!*\n\n"
            f"🆔 *𝗨𝗜𝗗* : `{shown}`\n"
            f"🌐 *𝗦𝗘𝗥𝗩𝗘𝗥* : *{str(region).upper()}*\n{LINE}\n"
            f"💡 *𝗖𝗵𝗲𝗰𝗸 𝘆𝗼𝘂𝗿 𝗙𝗿𝗲𝗲 𝗙𝗶𝗿𝗲 𝗜𝗗 𝗮𝗻𝗱 𝘁𝗿𝘆 𝗮𝗴𝗮𝗶𝗻.*\n"
            f"📌 `/like <uid>`  •  `/like <region> <uid>`\n{LINE}")

LIKE_USAGE = (
    "❌ *𝗨𝗦𝗔𝗚𝗘*\n"
    "`/like <uid>` → ind server\n"
    "`/like <region> <uid>` → any region\n"
    f"📌 Regions: `{' '.join(sorted(ALLOWED_REGIONS))}`\n"
    "📝 Example: `/like 11214489525`\n"
    "          `/like ind 11214489525`"
)

def parse_like_args(args):
    """Return: (uid, region) ya None.
       - 1 argument ho to → sirf ind
       - 2 hon to → region+uid (sirf /like <region> <uid>)
       - region ALLOWED_REGIONS ke andar hona chahiye"""
    args = [a.strip() for a in args if a.strip()]
    if len(args) == 1:
        return (args[0], DEFAULT_LIKE_REGION) if args[0].isdigit() else None
    if len(args) == 2:
        a, b = args
        # /like <region> <uid>
        if a.isalpha() and b.isdigit():
            reg = a.lower()
            if reg in ALLOWED_REGIONS:
                return b, reg
            return None
    return None

# ══════════════════════════════════════════════════
#  ⏰ /autolike <uid> — register for daily 4:01 AM IST auto-like
# ══════════════════════════════════════════════════
async def autolike_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only."); return
    if len(context.args) < 1 or len(context.args) > 2 or not context.args[0].isdigit():
        await reply(update, "❌ Usage: `/autolike <uid> [total_likes]`\nExample: `/autolike 11214489525 500`"); return
    target = context.args[0].strip()
    if target in BLOCKED_AUTO_LIKE_UIDS:
        await reply(update, "⛔ Auto Like is disabled for this UID.")
        return
    if not uid_format_ok(target):
        await reply(update, "❌ UID must be 8–12 digits and not start with 0."); return
    target_likes = None
    if len(context.args) == 2:
        if not context.args[1].isdigit():
            await reply(update, "❌ total_likes must be a number."); return
        target_likes = int(context.args[1])
    auto_like_ids[target] = {"added_at": today_str(), "last_run": None, "total": 0, "completed": False, "target": target_likes}
    save_auto_like()
    tinfo = f" target {target_likes} likes" if target_likes else ""
    await reply(update, f"✅ Auto-like registered for UID `{target}`{tinfo}\n⏰ Will run daily at 4:01 AM IST")

async def autolike_list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only."); return
    if not auto_like_ids:
        await reply(update, "📭 No auto-like IDs registered."); return
    lines = ["📅 Auto-Like IDs:"]
    for uid, info in auto_like_ids.items():
        st = "✅" if info.get('completed') else "🟢"
        tgt = info.get('target')
        tgt_str = f" target {tgt}" if tgt else ""
        lines.append(f"{st} `{uid}` — total: {info.get('total', 0)}{tgt_str}")
    await reply(update, "\n".join(lines))

async def runautolike_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await reply(update, "⛔ Admin only.")
        return
    if not auto_like_ids:
        await reply(update, "📭 No auto-like IDs registered.")
        return
    if not APIS:
        await reply(update, "❌ No public API configured.")
        return

    active = [
        str(uid) for uid, info in auto_like_ids.items()
        if not info.get("completed")
    ]
    if not active:
        await reply(update, "✅ All registered UIDs completed.")
        return

    for info in auto_like_ids.values():
        if not info.get("completed"):
            info["last_run"] = None
    save_auto_like()

    lines = [
        "⚡ ERIX AUTO LIKE",
        "━━━━━━━━━━━━━━━━━━",
        "🟢 STATUS : RUNNING",
        ""
    ]
    lines += ["🆔 UID : " + uid for uid in active]
    lines += ["", "🔄 Processing...", "━━━━━━━━━━━━━━━━━━", "👑 OWNER : @UK_ERIX"]

    msg = await update.message.reply_text(chr(10).join(lines))

    await auto_like_daily_job(context)

    finished = [
        "✅ ERIX AUTO LIKE",
        "━━━━━━━━━━━━━━━━━━",
        "🟢 STATUS : FINISHED",
        ""
    ]
    finished += ["🆔 UID : " + uid for uid in active]
    finished += ["", "📌 STATUS : Process completed", "━━━━━━━━━━━━━━━━━━", "👑 OWNER : @UK_ERIX"]

    try:
        await msg.edit_text(chr(10).join(finished), reply_markup=None)
    except Exception as e:
        logger.warning(f"Auto-like final message edit failed: {e}")


async def like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    chat = update.effective_chat
    if chat.type != "private" and is_group_blocked(chat.id):
        await react(update, "😐"); return
    if chat.type == "private" and not is_admin(uid):
        await reply(update, f"🚫 *𝗜𝗡𝗕𝗢𝗫 𝗡𝗢𝗧 𝗔𝗟𝗟𝗢𝗪𝗘𝗗*\n{LINE}\n"
                            f"This command only works in groups."); return
    # the bot only works in allowed groups (the owner can test anywhere)
    if chat.type != "private" and not is_owner(uid) and str(chat.id) not in public["groups"]: return
    if public["config"]["status"] == "off" and not is_admin(uid): return
    if str(uid) in public["banned"]:
        await react(update, "😐"); await reply(update, "🚫 *𝗬𝗢𝗨 𝗔𝗥𝗘 𝗕𝗔𝗡𝗡𝗘𝗗*"); return
    parsed = parse_like_args(context.args)
    if not parsed:
        la = [a.strip() for a in context.args if a.strip()]
        bad = None                                   # the person did type something as a UID, but it is not a number
        if len(la) == 1 and la[0].lower() not in ALLOWED_REGIONS:
            bad = (la[0], DEFAULT_LIKE_REGION)
        elif len(la) == 2 and la[0].lower() in ALLOWED_REGIONS and not la[1].isdigit():
            bad = (la[1], la[0].lower())
        if bad:
            await react(update, "😐"); await reply(update, fmt_invalid_uid(*bad))
            await send_pack_sticker(update, context, INVALID_STICKER_PACK); return
        await reply(update, LIKE_USAGE); return
    target, region = parsed
    if not uid_format_ok(target):                    # too short / too long / starts with 0 -> wrong UID
        await react(update, "😐"); await reply(update, fmt_invalid_uid(target, region))
        await send_pack_sticker(update, context, INVALID_STICKER_PACK); return
    if not is_admin(uid):
        missing = await get_missing_joins(context.bot, uid)
        if missing:
            await react(update, "😐")
            await update.message.reply_text(
                f"🔒 *𝗝𝗢𝗜𝗡 𝗥𝗘𝗤𝗨𝗜𝗥𝗘𝗗*\n{LINE}\nJoin the groups/channels below, then tap *Verify* 👇",
                parse_mode=ParseMode.MARKDOWN, reply_markup=pub_join_keyboard(missing))
            await send_pack_sticker(update, context, JOIN_STICKER_PACK)
            return
    # every public API finished for today -> bot is closed until 04:00 AM (ind)
    if APIS and not is_admin(uid) and not active_apis():
        await react(update, "😐"); await reply(update, fmt_closed()); return

    if not can_pub_like(uid):
        await react(update, "😐"); await reply(update, fmt_limit_done()); return

    await _do_like(update, context, target, region, is_100=False)

# ══════════════════════════════════════════════════
#  ⚡ MAX LIKE — Premium API, owner only
# ══════════════════════════════════════════════════
async def v1like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _vlike(update, context, 0)

async def v2like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _vlike(update, context, 1)

async def v3like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _vlike(update, context, 2)

async def v4like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _vlike(update, context, 3)

async def _vlike(update, context, api_idx):
    uid = update.effective_user.id
    chat = update.effective_chat

    if chat.type != "private" and is_group_blocked(chat.id):
        await react(update, "😐")
        return

    if chat.type == "private" and not is_admin(uid):
        await reply(update, f"🚫 *𝗜𝗡𝗕𝗢𝗫 𝗡𝗢𝗧 𝗔𝗟𝗟𝗢𝗪𝗘𝗗*\n{LINE}\nThis command only works in groups.")
        return

    if chat.type != "private" and not is_owner(uid) and str(chat.id) not in public["groups"]:
        return

    if public["config"]["status"] == "off" and not is_admin(uid):
        return

    if str(uid) in public["banned"]:
        await react(update, "😐")
        await reply(update, "🚫 *𝗬𝗢𝗨 𝗔𝗥𝗘 𝗕𝗔𝗡𝗡𝗘𝗗*")
        return

    parsed = parse_like_args(context.args)
    if not parsed:
        await reply(update, LIKE_USAGE)
        return

    target, region = parsed
    if not uid_format_ok(target):
        await react(update, "😐")
        await reply(update, fmt_invalid_uid(target, region))
        return

    if api_idx >= len(APIS):
        await reply(update, f"❌ API-{api_idx + 1} is not configured.")
        return

    if not is_admin(uid):
        missing = await get_missing_joins(context.bot, uid)
        if missing:
            await react(update, "😐")
            await update.effective_message.reply_text(
                f"🔒 *𝗝𝗢𝗜𝗡 𝗥𝗘𝗤𝗨𝗜𝗥𝗘𝗗*\n{LINE}\nJoin the groups/channels below, then tap *Verify* 👇",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=pub_join_keyboard(missing))
            await send_pack_sticker(update, context, JOIN_STICKER_PACK)
            return

        if not can_pub_like(uid):
            await react(update, "😐")
            await reply(update, fmt_limit_done())
            return

    if uid in _inflight:
        await reply(update, "⏳ Your previous request is still processing, please wait.")
        return

    _inflight.add(uid)
    try:
        api = APIS[api_idx]
        api_name = api.get('name', f'API {api_idx + 1}')
        proc_text = _loading_text(target, region, 0, 0, api_name)
        fid = photo_state.get("file_id")

        try:
            if fid:
                proc = await update.effective_message.reply_photo(
                    photo=fid, caption=proc_text,
                    parse_mode=ParseMode.MARKDOWN)
            else:
                proc = await update.effective_message.reply_text(
                    proc_text, parse_mode=ParseMode.MARKDOWN)
        except Exception as e:
            logger.error(f"vlike processing message: {e}")
            try:
                proc = await update.effective_message.reply_text(
                    proc_text, parse_mode=ParseMode.MARKDOWN)
            except Exception as e2:
                logger.error(f"vlike fallback message: {e2}")
                return

        anim = asyncio.create_task(_loading_anim(proc, target, region, api_name))
        try:
            name, info, data = await _call_one_api(
                get_api_session(), api, region, target)
        except Exception as e:
            logger.error(f"vlike API call failed: {e}", exc_info=True)
            name = api_name
            info = {"status": "error", "error": "Internal error, please try again."}
            data = None
        finally:
            anim.cancel()
            try:
                await anim
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

        if info.get("status") == "ok" and data:
            given = info.get("likes", 0)
            if not is_admin(uid):
                remember_name(update.effective_user)
                update_pub_used(uid)
            if is_admin(uid):
                save_pub()

            level = data.get("Level", data.get("level", "N/A"))
            msg = fmt_success(
                api_name,
                data.get("PlayerNickname", "Unknown"),
                data.get("UID", target),
                region,
                data.get("LikesbeforeCommand", 0),
                given,
                data.get("LikesafterCommand", 0),
                {
                    api_name: {"status": "ok", "likes": given},
                    "level": level
                }
            )
            await safe_edit(proc, msg)

            # Successful /v1 and /v2 results also go to the public group.
            try:
                await context.bot.send_message(
                    chat_id="@ffindialike1",
                    text=msg
                )
            except Exception as e:
                logger.error(f"vlike public result send failed: {e}")

            await react(update, "🎉")

        elif info.get("status") == "invalid_uid":
            await safe_edit(proc, fmt_invalid_uid(target, region))
            await react(update, "😐")

        elif info.get("status") == "quota":
            quota_data = data if isinstance(data, dict) else {}
            player = (quota_data.get("PlayerNickname") or quota_data.get("player")
                      or quota_data.get("name") or "Unknown")
            player_uid = quota_data.get("UID") or target
            player_level = quota_data.get("Level", quota_data.get("level", "N/A"))
            await safe_edit(proc, fmt_already(player, player_uid, player_level, region))
            await react(update, "😐")

        else:
            await safe_edit(
                proc, fmt_error(f"`{info.get('error', 'unknown')}`"))
            await react(update, "😐")

    finally:
        _inflight.discard(uid)

async def max_like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/max <uid> — owner-only combined ERIX max likes."""
    owner_id = update.effective_user.id
    if not is_owner(owner_id):
        return

    if len(context.args) != 1 or not context.args[0].isdigit():
        await reply(update, "❌ Usage: `/max <uid>`")
        return

    target = context.args[0]
    region = DEFAULT_LIKE_REGION

    if not uid_format_ok(target):
        await reply(update, fmt_invalid_uid(target, region))
        return

    if owner_id in _inflight:
        await reply(update, "⏳ Your previous request is still running.")
        return

    selected = [
        a for a in APIS
        if a.get("name") in ("API-1", "API-2", "API-3", "API-4")
    ]
    selected.sort(key=lambda a: a.get("num", 99))

    if not selected:
        await reply(update, "❌ No public APIs configured (API-1/2/3/4).")
        return

    _inflight.add(owner_id)
    proc = None

    async def max_safe_edit(text):
        try:
            if proc.photo:
                await proc.edit_caption(
                    caption=text, parse_mode=ParseMode.MARKDOWN
                )
            else:
                await proc.edit_text(
                    text, parse_mode=ParseMode.MARKDOWN
                )
            return True
        except Exception:
            plain = text.replace("*", "").replace("`", "")
            try:
                if proc.photo:
                    await proc.edit_caption(caption=plain)
                else:
                    await proc.edit_text(plain)
                return True
            except Exception:
                return False

    try:
        proc = await update.effective_message.reply_text(
            f"⚡ *𝗘𝗥𝗜𝗫 𝗠𝗔𝗫 𝗟𝗜𝗞𝗘*\n{LINE}\n"
            f"🆔 UID: `{target}`\n"
            f"🌍 Region: *{region.upper()}*\n"
            f"⏳ Processing 3 APIs...",
            parse_mode=ParseMode.MARKDOWN
        )

        results = {}
        total = 0
        session = get_api_session()

        for api in selected:
            name, info, raw = await _call_one_api(
                session, api, region, target
            )
            results[name] = (info, raw)
            if info.get("status") == "ok":
                total += _to_int(info.get("likes"))

        raw_data = [
            raw for name, (info, raw) in results.items()
            if isinstance(raw, dict)
        ]

        def first_value(keys, default="Unknown"):
            for item in raw_data:
                for key in keys:
                    value = item.get(key)
                    if value not in (None, ""):
                        return value
            return default

        name = md_escape(str(first_value(
            ("PlayerNickname", "Nickname", "nickname", "name")
        )))
        level = first_value(
            ("Level", "PlayerLevel", "level", "player_level")
        )
        response_region = first_value(
            ("Region", "region"), region
        )

        successful_raw = [
            raw for api_name, (info, raw) in results.items()
            if info.get("status") == "ok" and isinstance(raw, dict)
        ]
        before = (
            successful_raw[0].get("LikesbeforeCommand", "Unknown")
            if successful_raw else "Unknown"
        )
        after = (
            successful_raw[-1].get("LikesafterCommand", "Unknown")
            if successful_raw else "Unknown"
        )

        api_lines = []
        for api_name in ("API-1", "API-2", "API-3", "API-4"):
            if api_name not in results:
                api_lines.append(f"• {api_name}: Not configured")
                continue

            info, raw = results[api_name]
            if info.get("status") == "ok":
                api_lines.append(
                    f"• {api_name}: +{_to_int(info.get('likes'))} Likes"
                )
            elif info.get("status") == "quota":
                api_lines.append(f"• {api_name}: Limit reached")
            elif info.get("status") == "invalid_uid":
                api_lines.append(f"• {api_name}: Invalid UID")
            else:
                api_lines.append(
                    f"• {api_name}: Failed ({info.get('error', 'Error')})"
                )

        if total > 0:
            message = (
                f"⚡ *𝗘𝗥𝗜𝗫 𝗠𝗔𝗫 𝗟𝗜𝗞𝗘 𝗦𝗨𝗖𝗖𝗘𝗦𝗦*\n{LINE}\n"
                f"👤 Name: *{name}*\n"
                f"🆔 UID: `{target}`\n"
                f"🏆 Level: *{level}*\n"
                f"🌍 Region: *{str(response_region).upper()}*\n"
                f"{LINE}\n"
                f"📊 *API-WISE LIKES*\n"
                + "\n".join(api_lines)
                + f"\n{LINE}\n"
                f"💎 Total Added: *+{total} Likes*\n"
                f"📈 Before: *{before}*\n"
                f"🔥 After: *{after}*"
            )
            await max_safe_edit(message)
            await react(update, "🎉")

        elif results and all(
            info.get("status") == "invalid_uid"
            for info, raw in results.values()
        ):
            await max_safe_edit(fmt_invalid_uid(target, region))
            await react(update, "😐")

        else:
            message = (
                f"⚠️ *𝗘𝗥𝗜𝗫 𝗠𝗔𝗫 𝗟𝗜𝗞𝗘*\n{LINE}\n"
                f"🆔 UID: `{target}`\n"
                f"🌍 Region: *{region.upper()}*\n"
                + "\n".join(api_lines)
                + f"\n{LINE}\n❌ Total Added: *0 Likes*"
            )
            await max_safe_edit(message)
            await react(update, "😐")

    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("/max command failed: %s", exc.__class__.__name__)
        if proc is not None:
            await max_safe_edit("❌ /max request failed.")
        else:
            await reply(update, "❌ /max request failed.")
    finally:
        _inflight.discard(owner_id)



# ══════════════════════════════════════════════════
#  PUBLIC ADMIN
# ══════════════════════════════════════════════════
@admin_only
async def pub_on(update, context):
    public["config"]["status"] = "on"; save_pub()
    await reply(update, "🟢 *𝗣𝘂𝗯𝗹𝗶𝗰 𝗕𝗢𝗧 𝗢𝗡*")

@admin_only
async def pub_off(update, context):
    public["config"]["status"] = "off"; save_pub()
    await reply(update, "🔴 *𝗣𝘂𝗯𝗹𝗶𝗰 𝗕𝗢𝗧 𝗢𝗙𝗙*")

@owner_only
async def pub_allow(update, context):
    chat = update.effective_chat
    if chat.type == "private":
        await reply(update, "❌ Use this command inside a group."); return
    gid = str(chat.id)
    public["groups"][gid] = {
        'name': chat.title or gid,
        'username': f"@{chat.username}" if chat.username else None,
        'by': update.effective_user.id, 'date': today_str()
    }
    save_pub()
    await reply(update, f"✅ *𝗚𝗥𝗢𝗨𝗣 𝗔𝗟𝗟𝗢𝗪𝗘𝗗*\n{LINE}\n📛 {chat.title}\n🆔 `{gid}`\n{LINE}")

# ══════════════════════════════════════════════════
#  SHARED ADMIN
# ══════════════════════════════════════════════════
@admin_only
async def admin_cmd(update, context):
    if is_owner(update.effective_user.id):
        api_lines = "\n".join(
            f"  • {a['name']}: `{a['url']}` key=`{mask_key(a['key'])}`"
            for a in APIS) or "  ⚠️ No API"
        prem_lines = "\n".join(
            f"  • {a['name']}: `{a['url']}` key=`{mask_key(a['key'])}`"
            for a in PREMIUM_APIS) or "  ⚠️ No Premium API"
    else:
        api_lines = "\n".join(f"  • {a['name']}: ✅" for a in APIS) or "  ⚠️ No API"
        prem_lines = "\n".join(f"  • {a['name']}: ✅" for a in PREMIUM_APIS) or "  ⚠️ No Premium API"
    closed = "🔴 CLOSED until 04:00 AM" if (APIS and not active_apis()) else "🟢 OPEN"
    msg = (f"👑 *𝗔𝗗𝗠𝗜𝗡 𝗣𝗔𝗡𝗘𝗟*\n{LINE}\n"
           f"🔌 *Public APIs* : `{len(active_apis())}/{len(APIS)}` active — {closed}\n{api_lines}\n{LINE}\n"
           f"💎 *Premium APIs* : `{len(PREMIUM_APIS)}/2`\n{prem_lines}\n{LINE}\n"
           f"📸 *Photo* : {'✅' if photo_state.get('file_id') else '❌'}\n"
           f"👥 *Started users* : `{len(public.get('started', {}))}`\n"
           f"🏘 *Allowed groups* : `{len(public['groups'])}`\n"
           f"💎 *VIP* : `{len(set(list(like100['vip'].keys())+list(public['vip'].keys())))}`\n{LINE}\n"
           f"🌐 *Public* : `{public['config']['status'].upper()}` lim=`{public['config']['limit']}`\n{LINE}\n"
           f"`/help` – all commands")
    await reply(update, msg)

@admin_only
async def api_info(update, context):
    owner = is_owner(update.effective_user.id)
    lines = [f"🔌 *𝗔𝗣𝗜 𝗖𝗢𝗡𝗙𝗜𝗚*", LINE]
    for i in range(1, 5):
        url = _norm(os.getenv(f"API_{i}_URL", ""))
        key = os.getenv(f"API_{i}_KEY", "").strip()
        if url and key:
            if owner: lines.append(f"✅ *API-{i}*\n  URL: `{url}`\n  Key: `{mask_key(key)}`")
            else: lines.append(f"✅ *API-{i}*")
        else:
            lines.append(f"❌ *API-{i}* — missing")
    lines += [LINE,
              "🔄 *Fallback Order* : API-1 → API-2 → API-3 → API-4",
              f"📸 *Photo* : {'✅ Set' if photo_state.get('file_id') else '❌ Not set'}"]
    await reply(update, "\n".join(lines))

@admin_only
async def stats_cmd(update, context):
    t = today_str()
    s1 = like100["stats"].get(t, {"total":0, "users":{}})
    s2 = public["stats"].get(t, {"total":0, "users":{}})
    msg = (f"📊 *𝗧𝗢𝗗𝗔𝗬'𝗦 𝗦𝗧𝗔𝗧𝗦*\n{LINE}\n📅 `{t}`\n{LINE}\n"
           f"💎 *Premium-Like*\n  ❤️ Total : `{s1['total']}`\n  👥 Users : `{len(s1['users'])}`\n{LINE}\n"
           f"🌐 *Public*\n  ❤️ Total : `{s2['total']}`\n  👥 Users : `{len(s2['users'])}`\n{LINE}\n"
           f"🧮 *Grand Total* : `{s1['total'] + s2['total']}`\n"
           f"🚫 *Blocked* : `{len(blocked_groups)}`")
    await reply(update, msg)

@admin_only
async def user_like_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = today_str(); now = now_bd()
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    secs = int((nxt - now).total_seconds()); hrs, mins = secs // 3600, (secs % 3600) // 60
    s1 = like100.get("stats", {}).get(t, {"total":0, "users":{}})
    s2 = public.get("stats", {}).get(t, {"total":0, "users":{}})
    merged = {}
    for uid, cnt in s1.get("users", {}).items(): merged[uid] = merged.get(uid, 0) + int(cnt)
    for uid, cnt in s2.get("users", {}).items(): merged[uid] = merged.get(uid, 0) + int(cnt)
    header = (f"📊 *𝗔𝗟𝗟 𝗨𝗦𝗘𝗥𝗦 𝗧𝗢𝗗𝗔𝗬*\n{LINE}\n📅 `{t}` | ⏰ `{hrs}h {mins}m`\n"
              f"👥 Users : `{len(merged)}`\n❤️ Likes : `{s1.get('total',0)+s2.get('total',0)}`\n{LINE}\n")
    if not merged:
        await reply(update, header + "⚠️ Nobody took a like today."); return
    sorted_users = sorted(merged.items(), key=lambda x: (-x[1], x[0]))
    chunks, cur, idx = [], header, 1
    for uid, cnt in sorted_users:
        line = f"{idx}. `{uid}` — *{cnt}*\n"
        if len(cur) + len(line) > 3800: chunks.append(cur); cur = ""
        cur += line; idx += 1
    if cur: chunks.append(cur)
    for chunk in chunks:
        try: await update.effective_message.reply_text(chunk, parse_mode=ParseMode.MARKDOWN)
        except: pass
        await asyncio.sleep(0.3)

@admin_only
async def setlimit100_cmd(update, context):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await reply(update, "❌ `/setlimit_premium <n>`"); return
    like100["config"]["limit"] = int(context.args[0]); save_100()
    await reply(update, f"✅ *𝗣𝗿𝗲𝗺𝗶𝘂𝗺-𝗟𝗶𝗸𝗲 𝗟𝗶𝗺𝗶𝘁* : `{like100['config']['limit']}`")

@admin_only
async def setlimitpub_cmd(update, context):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await reply(update, "❌ `/setlimitpub <n>`"); return
    public["config"]["limit"] = int(context.args[0]); save_pub()
    await reply(update, f"✅ *𝗣𝘂𝗯𝗹𝗶𝗰 𝗟𝗶𝗺𝗶𝘁* : `{public['config']['limit']}`")

# ══════════════════════════════════════════════════
#  🔇 GROUP MUTE
# ══════════════════════════════════════════════════
STALE_SECS = int(os.getenv("STALE_SECS", "180") or 0)    # a command older than this is ignored (0 = off)

async def mute_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """1) The bot works ONLY in allowed groups — every update from any other group stops here
          (the owner can still use commands anywhere, e.g. /public_bot_allow).
       2) muted groups: the bot does nothing, not even a reaction (only the owner's /like_bot_unmute passes)."""
    # Old messages (sent while the bot was offline / network was down) get NO response — only fresh ones are answered.
    msg0 = update.message
    if STALE_SECS and msg0 and msg0.date:
        try:
            if (datetime.now(timezone.utc) - msg0.date).total_seconds() > STALE_SECS:
                raise ApplicationHandlerStop
        except TypeError:
            pass
    chat = update.effective_chat
    if not chat or chat.type == "private": return
    if update.my_chat_member or update.chat_member: return      # add/remove + force-join leave tracking keep working
    user = update.effective_user
    m = update.effective_message
    if chat.type in ("group", "supergroup") and not (user and is_owner(user.id)):
        if str(chat.id) not in public["groups"]:
            raise ApplicationHandlerStop
    if not is_group_muted(chat.id): return
    if (m and m.text and user and is_admin(user.id)
            and re.match(r"^/like_bot_unmute(@\w+)?(\s|$)", m.text, re.I)):
        return
    raise ApplicationHandlerStop

@admin_only
async def like_bot_mute_cmd(update, context):
    chat = update.effective_chat
    if chat.type == "private": return
    gid = str(chat.id)
    if gid in muted_groups: return
    muted_groups[gid] = {"name": chat.title or gid,
                         "username": f"@{chat.username}" if chat.username else None,
                         "by": update.effective_user.id, "date": today_str()}
    save_muted()
    # group mein kuch nahi likha jayega — sirf admin ko inbox mein bataya jayega (agar bot started ho)
    try:
        await context.bot.send_message(update.effective_user.id,
            f"🔇 Muted\n📛 {chat.title}\n🆔 {gid}\nUnmute: send /like_bot_unmute in the group")
    except Exception: pass

@admin_only
async def like_bot_unmute_cmd(update, context):
    chat = update.effective_chat
    if chat.type == "private": return
    if muted_groups.pop(str(chat.id), None) is None: return
    save_muted()
    await reply(update, f"🔊 *𝗕𝗢𝗧 𝗨𝗡𝗠𝗨𝗧𝗘𝗗*\n{LINE}\nThe bot is active again in this group.")

@admin_only
async def muted_groups_cmd(update, context):
    if not muted_groups:
        await reply(update, f"🔇 *𝗠𝗨𝗧𝗘𝗗*\n{LINE}\n✅ No muted groups."); return
    lines = [f"🔇 *𝗠𝗨𝗧𝗘𝗗 𝗚𝗥𝗢𝗨𝗣𝗦* ({len(muted_groups)})\n{LINE}"]
    for i, (gid, c) in enumerate(muted_groups.items(), 1):
        lines.append(f"{i}. {md_escape(c.get('name', gid))}\n   🆔 `{gid}`")
    await reply(update, "\n".join(lines))

# ══════════════════════════════════════════════════
#  ✨ NEW FEATURES
# ══════════════════════════════════════════════════
def _target_uid(update, context):
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user:
        return msg.reply_to_message.from_user.id
    if context.args and context.args[0].lstrip("-").isdigit():
        return int(context.args[0])
    return None

@admin_only
async def ban_user_cmd(update, context):
    t = _target_uid(update, context)
    if t is None:
        await reply(update, "❌ Use `/ban_user <id>` or reply to the user's message."); return
    if is_admin(t):
        await reply(update, "❌ An admin cannot be banned."); return
    public["banned"][str(t)] = {"by": update.effective_user.id, "date": today_str()}
    save_pub()
    await reply(update, f"⛔ *𝗨𝗦𝗘𝗥 𝗕𝗔𝗡𝗡𝗘𝗗*\n{LINE}\n🆔 `{t}`\nUnban: `/unban_user {t}`")

@admin_only
async def unban_user_cmd(update, context):
    t = _target_uid(update, context)
    if t is None:
        await reply(update, "❌ Use `/unban_user <id>` or reply to the user's message."); return
    if public["banned"].pop(str(t), None) is None:
        await reply(update, f"ℹ️ `{t}` is not banned."); return
    save_pub()
    await reply(update, f"✅ *𝗨𝗦𝗘𝗥 𝗨𝗡𝗕𝗔𝗡𝗡𝗘𝗗*\n{LINE}\n🆔 `{t}`")

@admin_only
async def public_mode_cmd(update, context):
    cur = public["config"].get("mode", "public")
    if len(context.args) != 1 or context.args[0].lower() not in ("public", "private"):
        await reply(update, f"🌐 *𝗣𝗨𝗕𝗟𝗜𝗖 𝗠𝗢𝗗𝗘* : `{cur}`\n{LINE}\n"
                            f"`/public_mode public` – (disabled — the bot only works in allowed groups)\n"
                            f"`/public_mode private` – allowed groups only"); return
    public["config"]["mode"] = context.args[0].lower(); save_pub()
    await reply(update, f"✅ *𝗠𝗢𝗗𝗘* : `{public['config']['mode']}`")

@admin_only
async def groups_cmd(update, context):
    chats = public.get("chats", {})
    if not chats:
        await reply(update, f"📋 *𝗚𝗥𝗢𝗨𝗣𝗦*\n{LINE}\n⚠️ No groups."); return
    head = f"📋 *𝗕𝗢𝗧 𝗚𝗥𝗢𝗨𝗣𝗦* ({len(chats)})\n{LINE}\n"
    cur = head
    for i, (gid, c) in enumerate(chats.items(), 1):
        blk = " 🚫" if is_group_blocked(gid) else ""
        line = f"{i}. {md_escape(c.get('name', gid))}{blk}\n   🆔 `{gid}`\n   🔗 {c.get('link') or '—'}\n"
        if len(cur) + len(line) > 3800:
            await reply(update, cur); cur = ""
        cur += line
    if cur: await reply(update, cur)

@admin_only
async def backup_cmd(update, context):
    if update.effective_chat.type != "private":
        await reply(update, "❌ Use this command in the bot's inbox."); return
    sent = 0
    for f in (FILE_100, FILE_PUB, FILE_PHOTO, FILE_BLOCKED, FILE_REFER, FILE_REFER_GOAL):
        if os.path.exists(f):
            try:
                with open(f, "rb") as fh:
                    await context.bot.send_document(update.effective_chat.id, fh, filename=f)
                sent += 1
            except Exception as e:
                logger.warning(f"backup {f}: {e}")
    await reply(update, f"💾 *𝗕𝗔𝗖𝗞𝗨𝗣* : `{sent}` files sent.")

async def top_cmd(update, context):
    chat = update.effective_chat
    if chat.type != "private" and is_group_blocked(chat.id): return
    t = today_str()
    merged = {}
    for src in (like100["stats"].get(t, {}), public["stats"].get(t, {})):
        for u, c in src.get("users", {}).items(): merged[u] = merged.get(u, 0) + int(c)
    if not merged:
        await reply(update, f"🏆 *𝗧𝗢𝗗𝗔𝗬'𝗦 𝗧𝗢𝗣*\n{LINE}\n⚠️ Nobody has taken a like yet today."); return
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"🏆 *𝗧𝗢𝗗𝗔𝗬'𝗦 𝗧𝗢𝗣*\n{LINE}"]
    for i, (u, c) in enumerate(sorted(merged.items(), key=lambda x: (-x[1], x[0]))[:10]):
        nm = md_escape(public.get("names", {}).get(u, f"User {u[-4:]}"))
        lines.append(f"{medals[i] if i < 3 else str(i+1)+'.'} {nm} — *{c}*")
    lines.append(LINE)
    await reply(update, "\n".join(lines))

@admin_only
async def api_check_cmd(update, context):
    owner = is_owner(update.effective_user.id)
    lines = [f"🩺 *𝗔𝗣𝗜 𝗛𝗘𝗔𝗟𝗧𝗛*\n{LINE}"]
    async with aiohttp.ClientSession() as s:
        for a in APIS:
            t0 = _time.time()
            try:
                async with s.get(a["url"], timeout=aiohttp.ClientTimeout(total=10)) as r:
                    ms = int((_time.time() - t0) * 1000)
                    ok = "✅" if r.status < 500 else "⚠️"
                    lines.append(f"{ok} *{a['name']}* — HTTP `{r.status}` — `{ms}ms`")
            except asyncio.TimeoutError:
                lines.append(f"❌ *{a['name']}* — timeout")
            except Exception as e:
                lines.append(f"❌ *{a['name']}* — {e.__class__.__name__}")
    if not APIS: lines.append("⚠️ No API")
    lines.append(LINE)
    await reply(update, "\n".join(lines))

async def daily_report(context):
    t = today_str()
    s1 = like100["stats"].get(t, {"total": 0, "users": {}})
    s2 = public["stats"].get(t, {"total": 0, "users": {}})
    users = set(s1["users"]) | set(s2["users"])
    await notify_admins(context.bot,
        f"📅 Daily Report — {t}\n{LINE}\n"
        f"💎 100-Like : {s1['total']}\n🌐 Public : {s2['total']}\n"
        f"🧮 Total : {s1['total'] + s2['total']}\n👥 Users : {len(users)}\n"
        f"🏘 Groups : {len(public.get('chats', {}))}")

# ══════════════════════════════════════════════════
#  BROADCAST
# ══════════════════════════════════════════════════
def broadcast_targets():
    """Groups only (never channels): allowed groups + groups the bot is a member of."""
    t = {}
    for src in (public.get("groups", {}), public.get("chats", {})):
        for gid, c in src.items():
            try: t.setdefault(int(gid), c.get("name", str(gid)))
            except: pass
    return {g: n for g, n in t.items() if not is_group_blocked(g) and not is_group_muted(g)}

def broadcast_users():
    """Everybody who pressed /start in the bot's inbox."""
    return [int(u) for u in public.get("started", {}) if str(u).isdigit()]

@owner_only
async def broadcast_cmd(update, context):
    if update.effective_chat.type != "private":
        await update.effective_message.reply_text("❌ Use this command in the bot's inbox."); return
    context.user_data["bc_wait"] = True
    await update.effective_message.reply_text(
        f"📢 *𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗠𝗢𝗗𝗘*\n{LINE}\n"
        f"Send me anything — it goes to *{len(broadcast_targets())} groups* and "
        f"*{len(broadcast_users())} inboxes* (people who started the bot). Channels are not included.\n"
        f"📌 You can choose to pin it before it is sent.\n"
        f"❌ Cancel: `/cancel`",
        parse_mode=ParseMode.MARKDOWN)

@admin_only
async def cancel_cmd(update, context):
    shop_flow = context.user_data.pop("auto_wait", None) or context.user_data.pop("auto_pending", None)
    context.user_data.pop("auto_pending", None)
    if shop_flow:
        await update.effective_message.reply_text("❌ Cancelled.")
    elif context.user_data.pop("gift_wait", None):
        await update.effective_message.reply_text("❌ Gift cancelled.")
    elif context.user_data.pop("photo_wait", None):
        await update.effective_message.reply_text("❌ Photo setup cancelled.")
    elif context.user_data.pop("bc_wait", None) or context.user_data.pop("bc_msg", None):
        await update.effective_message.reply_text("❌ Broadcast cancelled.")
    else:
        await update.effective_message.reply_text("ℹ️ Nothing to cancel.")

async def bc_capture(update, context):
    """The owner sent the broadcast content -> ask: send & pin, or send only."""
    m = update.effective_message
    context.user_data.pop("bc_wait", None)
    context.user_data["bc_msg"] = (m.chat_id, m.message_id)
    kb = InlineKeyboardMarkup([
        [cbtn("📌 ꜱᴇɴᴅ & ᴘɪɴ", "success", callback_data="bc:pin"),
         cbtn("📤 ꜱᴇɴᴅ ᴏɴʟʏ", "primary", callback_data="bc:send")],
        [cbtn("❌ ᴄᴀɴᴄᴇʟ", "danger", callback_data="bc:cancel")]])
    await m.reply_text(
        f"📢 *𝗥𝗘𝗔𝗗𝗬 𝗧𝗢 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧*\n{LINE}\n"
        f"👥 Groups : *{len(broadcast_targets())}*\n📥 Inboxes : *{len(broadcast_users())}*\n{LINE}\n"
        f"📌 *Pin* the message in every chat?",
        parse_mode=ParseMode.MARKDOWN, reply_markup=kb)

async def bc_callback(update, context):
    q = update.callback_query
    if not is_owner(q.from_user.id):
        await q.answer("⛔ Owner only.", show_alert=True); return
    act = (q.data or "").split(":")[1] if ":" in (q.data or "") else ""
    msg = context.user_data.pop("bc_msg", None)
    if act == "cancel" or not msg:
        await q.answer("Cancelled" if msg else "Expired — run /broadcast again.", show_alert=not msg)
        try: await q.message.edit_text("❌ Broadcast cancelled.")
        except Exception: pass
        return
    await q.answer("Sending…")
    try: await q.message.edit_text("📤 Broadcast started…")
    except Exception: pass
    context.application.create_task(
        do_broadcast(context.bot, q.message.chat_id, msg[0], msg[1], pin=(act == "pin")))

async def _bc_send_one(bot, chat_id, src_chat, src_msg, pin):
    sent = await bot.copy_message(chat_id=chat_id, from_chat_id=src_chat, message_id=src_msg)
    if pin and sent is not None:
        try: await bot.pin_chat_message(chat_id=chat_id, message_id=sent.message_id, disable_notification=True)
        except Exception as e: logger.info(f"broadcast pin {chat_id}: {e.__class__.__name__}")
    return sent

async def do_broadcast(bot, admin_chat, src_chat, src_msg, pin=False):
    groups = broadcast_targets()
    users = broadcast_users()
    total = len(groups) + len(users)
    if not total:
        await bot.send_message(admin_chat, "⚠️ Nobody to broadcast to."); return
    status = await bot.send_message(admin_chat, f"📤 0/{total}")
    g_ok = u_ok = failed = dead = 0
    done = 0
    for gid, name in groups.items():
        try:
            await _bc_send_one(bot, gid, src_chat, src_msg, pin); g_ok += 1
        except Exception as e:
            failed += 1
            if any(k in str(e).lower() for k in ("kicked", "chat not found", "forbidden", "deactivated")):
                public["chats"].pop(str(gid), None); dead += 1
        done += 1
        if done % 10 == 0:
            try: await status.edit_text(f"📤 {done}/{total}")
            except Exception: pass
        await asyncio.sleep(0.1)
    gone = 0
    for uid in users:
        try:
            await _bc_send_one(bot, uid, src_chat, src_msg, pin); u_ok += 1
        except Exception as e:
            failed += 1
            if any(k in str(e).lower() for k in ("blocked", "deactivated", "chat not found", "forbidden")):
                public["started"].pop(str(uid), None); gone += 1
        done += 1
        if done % 25 == 0:
            try: await status.edit_text(f"📤 {done}/{total}")
            except Exception: pass
        await asyncio.sleep(0.05)
    if dead or gone: save_pub()
    try:
        await status.edit_text(
            f"✅ 𝗗𝗢𝗡𝗘{' (📌 pinned)' if pin else ''}\n"
            f"👥 Groups : {g_ok}/{len(groups)}\n📥 Inboxes : {u_ok}/{len(users)}\n❌ Failed : {failed}"
            + (f"\n🧹 {dead} dead groups removed from the list" if dead else "")
            + (f"\n🧹 {gone} users who blocked the bot removed from the inbox list" if gone else ""))
    except Exception: pass

# ══════════════════════════════════════════════════
#  GROUP TRACK
# ══════════════════════════════════════════════════
async def get_group_link(bot, chat):
    if chat.username: return f"https://t.me/{chat.username}"
    try:
        full = await bot.get_chat(chat.id)
        if full.username: return f"https://t.me/{full.username}"
        if full.invite_link: return full.invite_link
    except: pass
    try:
        inv = await bot.create_chat_invite_link(chat.id, name="Owner link")
        return inv.invite_link
    except: pass
    return None

def _who(user):
    if not user: return "?"
    nm = user.full_name or "User"
    un = f" @{user.username}" if user.username else ""
    return f"{nm}{un} ({user.id})"

async def notify_admins(bot, text):
    for aid in OWNER_IDS:
        try: await bot.send_message(aid, text)
        except Exception as e: logger.warning(f"notify {aid}: {e}")

async def on_my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ev = update.my_chat_member
    if not ev: return
    chat = ev.chat
    if chat.type not in ("group", "supergroup"): return
    gid = str(chat.id)
    new = ev.new_chat_member.status
    if new in ("member", "administrator"):
        rec = public["chats"].get(gid)
        first = rec is None
        link = rec.get("link") if rec else await get_group_link(context.bot, chat)
        public["chats"][gid] = {
            "name": chat.title or gid,
            "username": f"@{chat.username}" if chat.username else None,
            "by": ev.from_user.id if ev.from_user else None,
            "link": link,
            "date": (rec or {}).get("date", today_str())
        }
        save_pub()
        try: members = await context.bot.get_chat_member_count(chat.id)
        except: members = "?"
        allowed = "✅ allowed" if gid in public["groups"] else "🚫 NOT allowed — the bot stays silent there (run /public_bot_allow inside that group)"
        await notify_admins(context.bot,
            f"➕ Bot added\n📛 {chat.title}\n🆔 {gid}\n👥 {members}\n👤 {_who(ev.from_user)}\n🔗 {link or '—'}\n{allowed}")
    elif new in ("left", "kicked"):
        public["chats"].pop(gid, None); save_pub()
        await notify_admins(context.bot, f"➖ Bot removed\n📛 {chat.title}\n🆔 {gid}")

async def on_chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """A referred user left a force-join group/channel -> the referrer loses 1 coin and is told."""
    ev = update.chat_member
    if not ev: return
    fj = public["force_join"]
    ids = {c.get("chat_id") for c in fj.get("groups", []) + fj.get("channels", [])}
    if ev.chat.id not in ids: return
    uid = ev.new_chat_member.user.id
    _join_ok.pop(uid, None)                       # the 5-minute join cache must not hide the leave
    if not (_is_member(ev.old_chat_member) and not _is_member(ev.new_chat_member)): return
    s_uid = str(uid)
    rid = referral["referred"].get(s_uid)
    if rid is None or s_uid in referral["penalized"]: return
    referral["penalized"].append(s_uid)
    u = shop_user(rid)
    u["penalty"] = int(u.get("penalty", 0)) + 1
    save_refer(); save_shop()
    who = ev.new_chat_member.user.full_name or public.get("names", {}).get(s_uid) or s_uid
    try:
        await context.bot.send_message(
            rid, f"⚠️ *𝗖𝗢𝗜𝗡 𝗗𝗘𝗗𝗨𝗖𝗧𝗘𝗗*\n{LINE}\n"
                 f"Your referral user *{md_escape(who)}* left our required group/channel,\n"
                 f"so *1 coin* was deducted from your balance.\n"
                 f"🪙 Your coins: `{coin_balance(rid)}`",
            parse_mode=ParseMode.MARKDOWN)
    except Exception as ex:
        logger.warning(f"referral-left notify {rid}: {ex.__class__.__name__}")

# ══════════════════════════════════════════════════
#  CALLBACKS
# ══════════════════════════════════════════════════
async def callback_handler(update, context):
    q = update.callback_query
    uid = q.from_user.id
    if q.data == "verify_join":
        missing = [] if is_admin(uid) else await get_missing_joins(context.bot, uid)
        if not missing:
            await q.answer("✅ Verified!")
            in_private = bool(q.message and q.message.chat.type == "private")
            try:
                await q.message.edit_text(
                    f"✅ *𝗩𝗘𝗥𝗜𝗙𝗜𝗘𝗗*\n{LINE}\n"
                    + ("🌐 You can use the bot now." if in_private else "🌐 Verified! Now send your `/like <uid>` again.") + f"\n{LINE}",
                    parse_mode=ParseMode.MARKDOWN)
            except: pass
            await refer_credit(context, q.from_user)     # referrer +1 coin
            if in_private:                               # welcome card only in the inbox (verify works in the group too)
                try:
                    await context.bot.send_message(
                        uid, start_design(q.from_user.first_name or "User", "private", uid),
                        parse_mode=ParseMode.MARKDOWN, reply_markup=start_keyboard(),
                        link_preview_options=LinkPreviewOptions(is_disabled=True))
                except Exception as e:
                    logger.warning(f"verify welcome {uid}: {e}")
        else:
            await q.answer(f"❌ You still need to join {len(missing)} more!", show_alert=True)
            try: await q.message.edit_reply_markup(reply_markup=with_add_button(pub_join_keyboard(missing)))
            except Exception: pass   # button same ho to Telegram "not modified" deta hai — koi issue nahi
        return
    await q.answer()

# ══════════════════════════════════════════════════
#  PRIVATE FALLBACK
# ══════════════════════════════════════════════════
async def private_fallback(update, context):
    uid = update.effective_user.id
    w = context.user_data.get("auto_wait")
    if w:
        if _time.time() - w["ts"] > AUTO_WAIT_SECS:
            context.user_data.pop("auto_wait", None)
        else:
            await shop_uid_input(update, context, w); return
    if is_admin(uid):
        if context.user_data.get("bc_wait"):
            await bc_capture(update, context); return
        await admin_cmd(update, context); return
    kb = pub_join_keyboard(await get_missing_joins(context.bot, uid))
    if kb:
        await update.message.reply_text(
            f"🔒 *𝗝𝗢𝗜𝗡 𝗥𝗘𝗤𝗨𝗜𝗥𝗘𝗗*\n👇 Join, then tap *Verify*",
            parse_mode=ParseMode.MARKDOWN, reply_markup=kb)
        await send_pack_sticker(update, context, JOIN_STICKER_PACK)
    else:
        await update.message.reply_text("👋 Send `/start`", parse_mode=ParseMode.MARKDOWN)

async def photo_handler_auto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("bc_wait") and is_admin(update.effective_user.id):
        await bc_capture(update, context)

# ══════════════════════════════════════════════════
#  GLOBAL ERROR
# ══════════════════════════════════════════════════
async def global_error_handler(update, context):
    err = context.error
    try:
        if err.__class__.__name__ == "NetworkError":
            logger.warning(f"NetworkError: {err}"); return
        logger.error(f"Update error: {err}", exc_info=err)
    except: pass

# ══════════════════════════════════════════════════
#  RESET
# ══════════════════════════════════════════════════
@owner_only
async def restart_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/restart — restart the bot process. After the restart every old, unanswered command is ignored."""
    await reply(update, f"🔄 *𝗥𝗘𝗦𝗧𝗔𝗥𝗧𝗜𝗡𝗚*\n{LINE}\nOld commands will be ignored. Back in a few seconds.")
    context.application.create_task(_restart_soon())

async def _restart_soon():
    await asyncio.sleep(1.5)
    logger.info("♻️ /restart — restarting the process")
    try: term.stop()
    except Exception: pass
    os.execv(sys.executable, [sys.executable] + sys.argv)

async def reopen_apis(context):
    """04:00 AM (ind): every public API is back — the bot opens again."""
    api_reset()
    _quota_cache.clear(); _uid_quota.clear(); _api_down.clear()
    logger.info(f"✅ Public APIs reopened at {now_bd()}")
    await notify_admins(context.bot, "🔓 04:00 AM — all public APIs are back on. The bot is open again.")

async def reset_midnight(context):
    like100["users"] = {}; public["users"] = {}
    save_all()
    logger.info(f"✅ Daily reset at {now_bd()}")

async def autolist_cmd(update, context):
    items = [
        (uid, info) for uid, info in auto_like_ids.items()
        if isinstance(info, dict)
        and not info.get("completed")
        and (
            not info.get("target")
            or info.get("total", 0) < info.get("target", 0)
        )
    ]

    if not items:
        await update.effective_message.reply_text("✅ All Auto-Like targets completed. No active UIDs.")
        return

    active = len(items)
    completed = 0

    lines = [
        "📋 ERIX AUTO-LIKE MANAGER",
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"📊 TOTAL: {len(items)}  |  🟢 ACTIVE: {active}  |  ✅ DONE: {completed}",
        "━━━━━━━━━━━━━━━━━━━━━━"
    ]

    for i, (uid, info) in enumerate(items, 1):
        if not isinstance(info, dict):
            info = {}

        total = max(0, int(info.get("total", 0) or 0))
        target = max(0, int(info.get("target", 0) or 0))
        done = bool(info.get("completed"))

        percent = min(100, int(total * 100 / target)) if target else 0
        remaining = max(0, target - total)

        filled = min(10, percent // 10)
        bar = "▰" * filled + "▱" * (10 - filled)

        status = "✅ COMPLETED" if done else "🟢 ACTIVE"

        lines.extend([
            f"",
            f"┏━━ {i:02d}. UID: {uid}",
            f"┃ 💎 LIKES: {total:,} / {target:,}",
            f"┃ 📈 {bar} {percent}%",
            f"┃ 🎯 REMAINING: {remaining:,}",
            f"┃ 📌 STATUS: {status}",
            f"┃ 📅 LAST RUN: {info.get('last_run', 'Never')}",
            "┗━━━━━━━━━━━━━━━━━━━━━━"
        ])

    lines.extend([
        "",
        "👑 OWNER: @UK_ERIX",
        "⚡ ERIX AUTO-LIKE SYSTEM"
    ])

    message = "\n".join(lines)

    for i in range(0, len(message), 3500):
        await update.effective_message.reply_text(message[i:i + 3500])


async def autorm_cmd(update, context):
    if not context.args:
        await update.effective_message.reply_text(
            "❌ Usage:\n/autorm UID\n/autorm all"
        )
        return

    arg = context.args[0].strip().lower()

    if arg == "all":
        count = len(auto_like_ids)
        auto_like_ids.clear()
        save_auto_like()
        await update.effective_message.reply_text(
            f"⚡ 𝗘𝗥𝗜𝗫 𝗔𝗨𝗧𝗢𝗟𝗜𝗞𝗘 𝗖𝗟𝗘𝗔𝗥𝗘𝗗\n"
            f"━━━━━━━━━━━━━━\n"
            f"🗑️ Deleted: {count} UIDs\n"
            f"📂 Active: {len(auto_like_ids)}\n"
            f"👑 Owner: @UK_ERIX"
        )
        return

    uid = context.args[0].strip()

    if not uid.isdigit():
        await update.effective_message.reply_text("❌ Invalid UID.")
        return

    if uid not in auto_like_ids:
        await update.effective_message.reply_text(
            f"❌ UID {uid} not found in Auto-Like list."
        )
        return

    auto_like_ids.pop(uid)
    save_auto_like()

    await update.effective_message.reply_text(
            f"⚡ 𝗘𝗥𝗜𝗫 𝗔𝗨𝗧𝗢𝗟𝗜𝗞𝗘 𝗥𝗘𝗠𝗢𝗩𝗘𝗗\n"
            f"━━━━━━━━━━━━━━\n"
            f"🗑️ Deleted: {uid}\n"
            f"📂 Status: Removed\n"
            f"👑 Owner: @UK_ERIX"
        )


from zoneinfo import ZoneInfo

def now_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata"))

async def notify_auto_like_failed(bot, uid, reason):
    try:
        message = (
            "╔══════════════════════════╗\n"
            "       ❌ 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘 𝗙𝗔𝗜𝗟𝗘𝗗\n"
            "╚══════════════════════════╝\n\n"
            "🎮 𝗣𝗟𝗔𝗬𝗘𝗥 𝗗𝗘𝗧𝗔𝗜𝗟𝗦\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🆔 UID       : {uid}\n"
            f"🌍 REGION    : {DEFAULT_LIKE_REGION.upper()}\n\n"
            "⚠️ 𝗙𝗔𝗜𝗟𝗨𝗥𝗘 𝗗𝗘𝗧𝗔𝗜𝗟𝗦\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📌 REASON    : {str(reason)[:450]}\n"
            f"🕒 TIME      : {now_bd().strftime('%d %b %Y | %I:%M %p')}\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "👑 OWNER : @UK_ERIX\n"
            "🔗 CHANNEL : https://t.me/ERIX_AUTOLIKE_FAILED\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        )
        await bot.send_message("@ERIX_AUTOLIKE_FAILED", message)
        logger.info(f"auto-like failed channel notification sent: {uid}")
    except Exception as e:
        logger.exception(f"auto-like failed channel notification error: {e}")


async def testfailedlog_cmd(update, context):
    try:
        await context.bot.send_message(
            "@ERIX_AUTOLIKE_FAILED",
            "╔══════════════════════════╗\n"
            "       🧪 𝗘𝗥𝗜𝗫 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗧𝗘𝗦𝗧\n"
            "╚══════════════════════════╝\n\n"
            "✅ Channel connection successful!\n"
            "👑 OWNER : @UK_ERIX"
        )
        await update.effective_message.reply_text("✅ Premium channel test sent.")
    except Exception as e:
        logger.exception(f"channel test failed: {e}")
        await update.effective_message.reply_text(f"❌ {type(e).__name__}: {e}")


async def auto_like_daily_job(context):
    if not APIS:
        logger.warning("auto-like skipped: no public APIs configured")
        return

    for target, info in list(auto_like_ids.items()):
        if str(target) in BLOCKED_AUTO_LIKE_UIDS:
            auto_like_ids.pop(target, None)
            save_auto_like()
            continue
        if info.get("completed"):
            continue

        target_likes = info.get("target")
        if target_likes and info.get("total", 0) >= target_likes:
            info["completed"] = True
            auto_like_ids[target] = info
            save_auto_like()
            message = (
                "🏁 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘 𝗖𝗢𝗠𝗣𝗟𝗘𝗧𝗘𝗗\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🆔 UID : {target}\n"
                f"💎 TOTAL LIKES : {info['total']}\n"
                "✅ Target reached!\n"
                "👑 OWNER : @UK_ERIX"
            )
            if ADMIN_IDS:
                try:
                    await context.bot.send_message(ADMIN_IDS[0], message)
                except Exception as e:
                    logger.warning(f"completion notify failed: {e}")
            continue

        today = today_str()
        if info.get("last_run") == today:
            logger.info(f"auto-like skipped UID {target}: already run today")
            continue

        try:
            data = await call_api_with_fallback(DEFAULT_LIKE_REGION, target)
        except Exception as e:
            logger.exception(f"auto-like API crash for {target}: {e}")
            await notify_auto_like_failed(
                context.bot, target, f"API Exception: {type(e).__name__}: {e}"
            )
            continue

        status = data.get("status") if isinstance(data, dict) else None

        if status == 1 and _to_int(data.get("LikesGivenByAPI")) > 0:
            given = _to_int(data.get("LikesGivenByAPI"))
            before = _to_int(data.get("LikesbeforeCommand"))
            after = _to_int(data.get("LikesafterCommand"))
            nickname = str(data.get("PlayerNickname") or "Unknown")
            level = data.get("Level", "N/A")
            region = str(data.get("Region") or DEFAULT_LIKE_REGION).upper()

            info["total"] = _to_int(info.get("total")) + given
            info["last_run"] = today
            auto_like_ids[target] = info
            save_auto_like()

            message = (
                "✅ 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘𝗦 𝗦𝗘𝗡𝗧 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟𝗟𝗬\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"👤 𝗡𝗔𝗠𝗘 : {nickname}\n"
                f"🆔 𝗨𝗜𝗗 : {target}\n"
                f"📈 𝗟𝗘𝗩𝗘𝗟 : {level}\n"
                f"🌐 𝗦𝗘𝗥𝗩𝗘𝗥 : {region}\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📊 𝗕𝗘𝗙𝗢𝗥𝗘 : {before:,}\n"
                f"💎 𝗔𝗗𝗗𝗘𝗗 : +{given:,}\n"
                f"🔥 𝗔𝗙𝗧𝗘𝗥 : {after:,}\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "👑  𝗢𝗪𝗡𝗘𝗥\n"
                "       @uk_erix\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "💸 𝗬𝗢𝗨𝗥 𝗟𝗜𝗠𝗜𝗧 : ♾ ∞ 𝗨𝗡𝗟𝗜𝗠𝗜𝗧𝗘𝗗\n"
                "▰▰▰▰▰▰▰▰▰▰  ✨ Owner access\n"
                "━━━━━━━━━━━━━━━━━━━━━━"
            )

            if ADMIN_IDS:
                try:
                    await context.bot.send_message(ADMIN_IDS[0], message)
                except Exception as e:
                    logger.warning(f"auto-like owner notify failed: {e}")

            try:
                success_markup = InlineKeyboardMarkup([[
                    cbtn("💎 ᴏꜰꜰɪᴄɪᴀʟ ʟɪᴋᴇ ɢʀᴏᴜᴘ", "primary",
                         url="https://t.me/ffindialike1")
                ]])
                await context.bot.send_message(
                    AUTO_LIKE_CHANNEL, message, reply_markup=success_markup
                )
                logger.info(f"auto-like success channel notification sent: {target}")
            except Exception as e:
                logger.exception(f"auto-like success channel notification error: {e}")

        elif status == 2:
            info["last_run"] = today
            auto_like_ids[target] = info
            save_auto_like()
            await notify_auto_like_failed(
                context.bot, target,
                "No likes added — already maxed / daily limit reached (API status 2)."
            )

        else:
            reason = (
                data.get("error", "API failed or returned zero likes")
                if isinstance(data, dict)
                else "Empty or invalid API response"
            )
            await notify_auto_like_failed(context.bot, target, reason)


# ══════════════════════════════════════════════════
#  🎁 REFERRAL SYSTEM
#  /myrefer          → refer link + profile (sabke liye)
#  /all_user_refer   → sabki refer list (admin, inbox mein)
#  /med_x <id> <n>   → refer set / +badhao / -ghatao (admin)
# ══════════════════════════════════════════════════
def save_refer(): save_json(FILE_REFER, referral)

def refer_link(uid):
    return f"https://t.me/{BOT_USERNAME}?start=ref_{uid}" if BOT_USERNAME else "—"

def _ref_entry(uid, user=None):
    """user ki refer entry (na ho to banata hai), name/username update rakhta hai"""
    e = referral["users"].setdefault(str(uid), {
        "name": public.get("names", {}).get(str(uid), f"User {str(uid)[-4:]}"),
        "username": "", "count": 0, "since": today_str()})
    if user is not None:
        e["name"] = (user.full_name or e["name"])[:40]
        e["username"] = user.username or ""
    return e

def refer_count(uid):
    return int(referral["users"].get(str(uid), {}).get("count", 0))

def refer_rank(uid):
    ranked = sorted(referral["users"].items(), key=lambda x: (-int(x[1].get("count", 0)), x[0]))
    for i, (u, _) in enumerate(ranked, 1):
        if u == str(uid): return i, len(ranked)
    return len(ranked) + 1, len(ranked)

def refer_goal_users():
    out = []
    for u, e in referral["users"].items():
        if int(e.get("count", 0)) >= REFER_GOAL:
            out.append({"telegram_id": int(u), "name": e.get("name", ""),
                        "username": ("@" + e["username"]) if e.get("username") else "",
                        "refers": int(e["count"])})
    out.sort(key=lambda x: (-x["refers"], x["telegram_id"]))
    return out

def write_goal_file():
    """10+ referrers ki list refer_10plus.json mein save"""
    data = {"goal": REFER_GOAL, "updated": now_bd().strftime("%Y-%m-%d %H:%M:%S"),
            "total": 0, "users": refer_goal_users()}
    data["total"] = len(data["users"])
    save_json(FILE_REFER_GOAL, data)
    return data

def refer_bar(n):
    filled = min(10, int(n * 10 / REFER_GOAL)) if REFER_GOAL else 10
    return "▰" * filled + "▱" * (10 - filled)

def refer_register(user, payload):
    """/start ref_<id> — sirf naye user pending mein jayenge (join complete hone par count hoga)"""
    try:
        rid = int(payload[4:])
    except (ValueError, IndexError):
        return
    uid = user.id
    if rid == uid or user.is_bot or is_admin(uid): return
    s = str(uid)
    if s in referral["referred"] or s in referral["pending"]: return
    if s in public.get("names", {}): return            # pehle se bot ka user
    referral["pending"][s] = rid
    save_refer()

def profile_link(uid, username=""):
    return f"https://t.me/{username}" if username else f"tg://user?id={uid}"

async def goal_check(bot, uid):
    """refer REFER_GOAL (10) ya zyada hone par owner ko username + profile link ke saath notification (sirf ek baar)"""
    uid = int(uid)
    e = referral["users"].get(str(uid))
    if not e: return
    n = int(e.get("count", 0))
    if n < REFER_GOAL:
        if uid in referral["notified"]:           # kam karne par phir 10 pahunchne par dobara notify karega
            referral["notified"].remove(uid); save_refer()
        return
    if uid in referral["notified"] or is_admin(uid): return
    referral["notified"].append(uid); save_refer()
    write_goal_file()
    un = e.get("username", "")
    link = profile_link(uid, un)
    text = (f"🏆 {REFER_GOAL} referrals reached! 🏆\n{LINE}\n"
            f"👤 Name : {e.get('name','?')}\n"
            f"🔖 Username : {('@' + un) if un else '—'}\n"
            f"🆔 Telegram ID : {uid}\n"
            f"👥 Total referrals : {n}\n"
            f"🔗 Profile : {link}\n{LINE}\n"
            f"✅ Contact this user and complete the reward.")
    kb = InlineKeyboardMarkup([[cbtn("👤 ᴏᴘᴇɴ ᴘʀᴏꜰɪʟᴇ", "primary", url=link)]])
    for aid in OWNER_IDS:
        try: await bot.send_message(aid, text, reply_markup=kb,
                                    link_preview_options=LinkPreviewOptions(is_disabled=True))
        except Exception as ex: logger.warning(f"goal notify {aid}: {ex}")

async def refer_credit(context, user):
    """naya user force-join complete kare to referrer count +1 aur owner ko notification"""
    s = str(user.id)
    rid = referral["pending"].pop(s, None)
    if rid is None: return
    if s in referral["referred"]:
        save_refer(); return
    referral["referred"][s] = rid
    e = _ref_entry(rid)
    if e.get("name", "").startswith("User "):      # referrer ka naam pata na ho to Telegram se lao
        try:
            ch = await context.bot.get_chat(rid)
            e["name"] = (ch.full_name or e["name"])[:40]; e["username"] = ch.username or ""
        except Exception: pass
    e["count"] = int(e.get("count", 0)) + 1
    total = e["count"]
    save_refer()
    if total >= REFER_GOAL: write_goal_file()

    await notify_admins(context.bot,
        f"🎁 New referral!\n{LINE}\n"
        f"👤 Referrer : {e.get('name','?')} ({rid})\n"
        f"🆕 Joined : {_who(user)}\n"
        f"📊 Referrer total : {total}")
    await goal_check(context.bot, rid)
    try:
        await context.bot.send_message(
            rid, f"🎉 A new member joined through your link!\n"
                 f"👥 Your total referrals: {total}/{REFER_GOAL}")
    except Exception as ex:
        logger.warning(f"refer notify {rid}: {ex}")

def build_myrefer(user):
    e = _ref_entry(user.id, user)
    save_refer()
    n = int(e["count"])
    rank, total = refer_rank(user.id)
    link = refer_link(user.id)
    uname = f"@{user.username}" if user.username else "—"
    goal_line = ("🏆 *Goal reached! Congratulations* 🎉" if n >= REFER_GOAL
                 else f"🎯 Only `{REFER_GOAL - n}` more to reach {REFER_GOAL}")
    text = (
        f"🎁 𝗠𝗬 𝗥𝗘𝗙𝗘𝗥 𝗣𝗥𝗢𝗙𝗜𝗟𝗘 🎁\n{LINE}\n"
        f"👤 *Name* : {md_escape(user.full_name or 'User')}\n"
        f"🔖 *Username* : {md_escape(uname)}\n"
        f"🆔 *Telegram ID* : `{user.id}`\n"
        f"🏅 *Rank* : `#{rank}` / {total}\n{LINE}\n"
        f"👥 *Total Referrals* : `{n}`\n"
        f"{refer_bar(n)}  `{n}/{REFER_GOAL}`\n"
        f"{goal_line}\n{LINE}\n"
        f"🔗 *Your referral link* (tap to copy)\n`{link}`\n{LINE}\n"
        f"📌 Anyone new who joins the bot through this link counts as your referral.\n{LINE}\n"
        f"💰 *1 Referral = 1 Coin* — spend coins in 🛍 MyShop, or get\n"
        f"⚡ *{COIN_PLAN_DAYS} Days Premium Auto Like* (200+ likes/day) for *{COIN_PLAN_PRICE} coins* 👇"
    )
    rows = [[cbtn("🛍 ✨ ᴍʏꜱʜᴏᴘ ✨ 🪙", "success", callback_data=f"shop:open:{user.id}")],
            [cbtn(f"➕ ʙᴜʏ +1 ʟɪᴍɪᴛ  •  {limit_price(user.id)} 🪙", "success", callback_data=f"shop:lim:{user.id}:r")],
            [cbtn(f"⚡ {COIN_PLAN_DAYS} ᴅᴀʏꜱ ᴀᴜᴛᴏ ʟɪᴋᴇ  •  {COIN_PLAN_PRICE} 🪙", "primary", callback_data=f"shop:cplan:{user.id}")]]
    if BOT_USERNAME:
        share = ("https://t.me/share/url?url=" + link +
                 "&text=" + "🔥 ERIX LIKE BOT — Free Free Fire Likes! Join 👇")
        rows.append([cbtn("📤 ꜱʜᴀʀᴇ ʏᴏᴜʀ ʟɪɴᴋ", "primary", url=share)])
    if BOT_USERNAME and CopyTextButton is not None:       # tap = referral link copied to the clipboard
        rows.append([cbtn("📋 ᴄᴏᴘʏ ʀᴇꜰᴇʀ ʟɪɴᴋ", "success", copy_text=CopyTextButton(text=link))])
    return text, InlineKeyboardMarkup(rows)

async def myrefer_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    user = update.effective_user
    if chat.type != "private" and is_group_blocked(chat.id): return
    text, kb = build_myrefer(user)
    await reply(update, text, reply_markup=kb)

async def myshop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/myshop — sirf 🛍 MyShop dikhata hai (premium design)"""
    chat = update.effective_chat
    user = update.effective_user
    if chat.type != "private" and is_group_blocked(chat.id): return
    _ref_entry(user.id, user); save_refer()
    await reply(update, shop_text(user.id, user.first_name or "User"), reply_markup=shop_kb(user.id))

async def leaderboard_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/leaderboard — sabse zyada referrals wale ko top 1 par dikhata hai"""
    chat = update.effective_chat
    user = update.effective_user
    if chat.type != "private" and is_group_blocked(chat.id): return
    rows = sorted(((u, e) for u, e in referral["users"].items() if int(e.get("count", 0)) > 0),
                  key=lambda x: (-int(x[1].get("count", 0)), x[0]))
    if not rows:
        await reply(update, f"🏆 *𝗥𝗘𝗙𝗘𝗥 𝗟𝗘𝗔𝗗𝗘𝗥𝗕𝗢𝗔𝗥𝗗*\n{LINE}\n⚠️ Nobody has referred anyone yet.\n\n🎁 Use `/myrefer` to get your link and climb to the top!"); return
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"🏆 *𝗥𝗘𝗙𝗘𝗥 𝗟𝗘𝗔𝗗𝗘𝗥𝗕𝗢𝗔𝗥𝗗* 🏆\n{LINE}"]
    for i, (u, e) in enumerate(rows[:10], 1):
        n = int(e["count"])
        un = f" (@{e['username']})" if e.get("username") else ""
        star = " 🏅" if n >= REFER_GOAL else ""
        mark = medals[i-1] if i <= 3 else f"{i}."
        lines.append(f"{mark} *{md_escape(e.get('name','?'))}*{md_escape(un)}{star}\n      👥 Referrals : *{n}*")
    lines.append(LINE)
    me = referral["users"].get(str(user.id))
    if me and int(me.get("count", 0)) > 0:
        rank, total = refer_rank(user.id)
        lines.append(f"📍 *Your rank* : `#{rank}` / {total}  │  👥 `{int(me['count'])}`")
    else:
        lines.append("📍 You're not on the leaderboard yet — use `/myrefer` to get your link 🎁")
    lines.append(f"🏅 = {REFER_GOAL}+ referrals reached")
    await reply(update, "\n".join(lines))

@admin_only
async def all_user_refer_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        await reply(update, "❌ Use this command in the bot's inbox."); return
    rows = sorted(referral["users"].items(), key=lambda x: (-int(x[1].get("count", 0)), x[0]))
    rows = [(u, e) for u, e in rows if int(e.get("count", 0)) > 0]
    if not rows:
        await reply(update, f"📊 *𝗔𝗟𝗟 𝗥𝗘𝗙𝗘𝗥*\n{LINE}\n⚠️ Nobody has referred anyone yet."); return
    total_refs = sum(int(e["count"]) for _, e in rows)
    goal_n = len(refer_goal_users())
    head = (f"📊 *𝗔𝗟𝗟 𝗨𝗦𝗘𝗥 𝗥𝗘𝗙𝗘𝗥*\n{LINE}\n"
            f"👥 Referrers : `{len(rows)}`\n"
            f"🔗 Total referrals : `{total_refs}`\n"
            f"🏆 {REFER_GOAL}+ : `{goal_n}` users\n{LINE}\n")
    medals = ["🥇", "🥈", "🥉"]
    chunks, cur = [], head
    for i, (u, e) in enumerate(rows, 1):
        n = int(e["count"])
        un = f" @{e['username']}" if e.get("username") else ""
        mark = medals[i-1] if i <= 3 else f"{i}."
        star = " 🏆" if n >= REFER_GOAL else ""
        line = (f"{mark} *{md_escape(e.get('name','?'))}*{md_escape(un)}{star}\n"
                f"    🆔 `{u}` │ 👥 *{n}*\n")
        if len(cur) + len(line) > 3600:
            chunks.append(cur); cur = ""
        cur += line
    cur += f"{LINE}\n💳 `/med_x <id> +10` give credits | `/med_x <id> -10` remove"
    chunks.append(cur)
    for c in chunks:
        await reply(update, c)
    if goal_n:
        data = write_goal_file()
        try:
            with open(FILE_REFER_GOAL, "rb") as fh:
                await context.bot.send_document(
                    update.effective_chat.id, fh, filename=FILE_REFER_GOAL,
                    caption=f"🏆 {REFER_GOAL}+ referrals — {data['total']} users (with Telegram IDs)")
        except Exception as ex:
            logger.warning(f"refer goal file: {ex}")

@owner_only
async def med_x_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/med_x <telegram id> +n — give n CREDITS (the user gets a message). /med_x <telegram id> -n — remove n credits."""
    usage = (f"💳 *𝗠𝗘𝗗_𝗫 — 𝗚𝗜𝗩𝗘 𝗖𝗥𝗘𝗗𝗜𝗧*\n{LINE}\n"
             f"`/med_x <telegram id> +10` → give 10 credits\n"
             f"`/med_x <telegram id> -10` → remove 10 credits\n"
             f"🪙 Coins are gifted from /bal (reply to the user)")
    a = context.args
    if len(a) != 2 or not a[0].isdigit() or not re.fullmatch(r"[+-]\d+", a[1]) or int(a[1]) == 0:
        await reply(update, usage); return
    uid = int(a[0]); amt = int(a[1])
    u = shop_user(uid)
    if amt > 0:
        u["credit"] = int(u.get("credit", 0)) + amt
    else:
        u["credit"] = max(int(u.get("credit_spent", 0)), int(u.get("credit", 0)) + amt)
    save_shop()
    note = ""
    if amt > 0:
        try:
            await context.bot.send_message(
                uid, f"🎁 *The Owner has sent you {amt} credits!*\n{LINE}\n"
                     f"💳 Your credits : `{credit_balance(uid)}`\n🛍 Spend them on ⚡ Auto Like in /myshop",
                parse_mode=ParseMode.MARKDOWN)
        except Exception:
            note = "\n⚠️ The user has not started the bot, so no message could be delivered."
    await reply(update,
        f"✅ *𝗖𝗥𝗘𝗗𝗜𝗧 {'𝗦𝗘𝗡𝗧' if amt > 0 else '𝗥𝗘𝗠𝗢𝗩𝗘𝗗'}*\n{LINE}\n"
        f"🆔 `{uid}`\n💳 {'+' if amt > 0 else ''}`{amt}` credits\n"
        f"💳 Credits now : `{credit_balance(uid)}`{note}")

# ══════════════════════════════════════════════════
#  🛍 MYSHOP — referral coins  (1 referral = 1 coin)
#  ➕ +1 daily like limit ........ 2 coins
#  ⚡ 7 days Auto Like ........... 7 coins   (daily 04:10 AM ind time)
#  ⚡ Auto Like sirf MAIN bot (@UK_ERIX) se kharida ja sakta hai — doosre bot se main bot par bheja jata hai
#  coins = referral count - coins spent   (shop.json mein spent/bonus/auto save hota hai)
# ══════════════════════════════════════════════════
FILE_SHOP = 'shop.json'
SHOP_LIMIT_PRICE = 2                 # pehla +1 limit = 2 coins; uske baad har baar price +1 (2, 3, 4, 5 ...)
SHOP_AUTO_PRICE = 7                  # legacy default; selected duration is priced 1 coin/day
AUTO_DAY_OPTIONS = (7, 10, 15, 30, 60, 90, 120, 150, 180)   # bought with CREDITS: 1 credit = 1 day
MAIN_BOT_USERNAME = (os.getenv('MAIN_BOT_USERNAME') or 'UK_ERIX').lstrip('@')
MAIN_BOT_AUTO_URL = f"https://t.me/{MAIN_BOT_USERNAME}"
MAIN_BOT_CPLAN_URL = f"https://t.me/{MAIN_BOT_USERNAME}"
COIN_PLAN_DAYS = 5          # /myrefer: 5 days of Premium Auto Like ...
COIN_PLAN_PRICE = 10        # ... for 10 coins (coins only)
SHOP_CB_ACTS = ('lim', 'auto', 'days', 'back', 'srv', 'cancel', 'ok', 'home', 'cplan', 'store')   # ye callback ho to message Shop screen hota hai

def is_main_bot():
    return (BOT_USERNAME or "").strip().lstrip("@").lower() == MAIN_BOT_USERNAME.lower()

def is_shop_markup(markup):
    if not isinstance(markup, InlineKeyboardMarkup): return False
    for r in markup.inline_keyboard:
        for b in r:
            cd = getattr(b, 'callback_data', None) or ''
            p = cd.split(':')
            if len(p) >= 2 and p[0] == 'shop' and p[1] in SHOP_CB_ACTS: return True
    return False
SHOP_AUTO_DAYS = 7
AUTO_HOUR, AUTO_MINUTE = 4, 10       # IST time — pehle bot ki tarah 04:10 AM
AUTO_TIME_LABEL = "04:10 AM"
AUTO_MAX_TRIES = 3                   # ek din mein ek UID par maximum attempts
AUTO_WAIT_SECS = 600                 # UID dene ke liye 10 minute ka time
REGION_FLAGS = {"ind": "🇮🇳", "pk": "🇵🇰", "sg": "🇸🇬", "id": "🇮🇩", "br": "🇧🇷",
                "us": "🇺🇸", "ru": "🇷🇺", "th": "🇹🇭", "vn": "🇻🇳", "tw": "🇹🇼", "me": "🌍", "cis": "🌐"}

shop = {"users": {}, "auto": {}}
auto_tries = {}                      # (sub_key, date) -> attempt count
auto_lock = asyncio.Lock()

def save_shop(): save_json(FILE_SHOP, shop)

def shop_user(uid):
    u = shop.setdefault("users", {}).get(str(uid))
    if not isinstance(u, dict):
        u = {"spent": 0, "bonus": 0}
        shop["users"][str(uid)] = u
    u.setdefault("spent", 0); u.setdefault("bonus", 0); u.setdefault("gift", 0)
    u.setdefault("credit", 0); u.setdefault("credit_spent", 0); u.setdefault("penalty", 0)
    return u

def shop_bonus(uid):
    return int(shop["users"].get(str(uid), {}).get("bonus", 0))

def limit_price(uid):
    """agle +1 limit ka price = base price + ab tak kharide gaye limits ki sankhya"""
    return SHOP_LIMIT_PRICE + shop_bonus(uid)

def coin_balance(uid):
    """Coins = referrals + owner gifts - coins spent - penalties (a referred user left a force-join chat)."""
    u = shop["users"].get(str(uid), {})
    if not isinstance(u, dict): u = {}
    spent = int(u.get("spent", 0)); gift = int(u.get("gift", 0)); pen = int(u.get("penalty", 0))
    return max(0, refer_count(uid) + gift - spent - pen)

def credit_balance(uid):
    """Credits are given only by the owner (/med_x) after a purchase."""
    u = shop["users"].get(str(uid), {})
    if not isinstance(u, dict): u = {}
    return max(0, int(u.get("credit", 0)) - int(u.get("credit_spent", 0)))

def user_autos(uid, active_only=True):
    out = [v for v in shop["auto"].values() if v.get("owner") == uid]
    return [v for v in out if not v.get("completed")] if active_only else out

def shop_text(uid, name=None):
    lim = get_pub_limit(uid)
    bonus = shop_bonus(uid)
    lim_s = "∞" if lim >= 999999 else str(lim)
    lines = [
        "💎━━━━━━━━━━━━━━━━━━💎",
        "   🛍 ✨ 𝗠𝗬𝗦𝗛𝗢𝗣 ✨ 🛍",
        "      👑 ᴘʀᴇᴍɪᴜᴍ ꜱᴛᴏʀᴇ 👑",
        "💎━━━━━━━━━━━━━━━━━━💎",
    ]
    if name:
        lines.append(f"👋 Welcome, *{md_escape(name)}*")
        lines.append(LINE)
    lines += [
        f"💳 *Your Credits* : `{credit_balance(uid)}`",
        f"🪙 *Your Coins* : `{coin_balance(uid)}`",
        f"📅 *Daily Like Limit* : `{lim_s}`" + (f"  _(+{bonus} bought)_" if bonus else ""),
        LINE,
        "🛒 *𝗔𝗩𝗔𝗜𝗟𝗔𝗕𝗟𝗘 𝗜𝗧𝗘𝗠𝗦*",
        "",
        f"➕ *+1 Daily Like Limit*",
        f"     ╰─ 🪙 Next price : `{limit_price(uid)}` coins  _(+1 after every purchase)_",
        "",
        "⚡ *𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘*  _(Premium • 200+ likes/day)_",
        "     ╰─ Choose duration: 7 / 10 / 15 / 30 / 60 / 90 / 120 / 150 / 180 days",
        "     ╰─ 💳 Price: 1 credit per day",
        LINE,
    ]
    act = user_autos(uid)
    if act:
        lines.append("📋 *Your Active Auto Likes*")
        for v in act[:5]:
            lines.append(f"  ▸ `{v['uid']}` ({v['region'].upper()}) — {v['days_remaining']} day(s) left")
        lines.append(LINE)
    lines += [
        "📌 *Everyone keeps their current limit* — it never goes down.",
        f"⏰ Auto Like runs daily at *{AUTO_TIME_LABEL}* (ind time).",
        "🪙 *Coins* come only from referrals (1 Referral = 1 Coin) or Owner gifts — /myrefer",
        "💳 *Credits* are sold by the Owner — tap the button below to buy.",
        "💎━━━━━━━━━━━━━━━━━━💎",
    ]
    return "\n".join(lines)

def _mb(text):
    """ASCII letters/digits -> bold sans-serif unicode, so the whole store text looks bold in Telegram."""
    out = []
    for ch in text:
        o = ord(ch)
        if 65 <= o <= 90: out.append(chr(0x1D5D4 + o - 65))
        elif 97 <= o <= 122: out.append(chr(0x1D5EE + o - 97))
        elif 48 <= o <= 57: out.append(chr(0x1D7EC + o - 48))
        else: out.append(ch)
    return "".join(out)

_STORE_RAW = """💎 ERIX PREMIUM STORE 💎
━━━━━━━━━━━━━━━━━━━━━━

🔥 PREMIUM LIKE PACKAGES 🔥

❤️‍🔥 PER DAY ➜ 200+ LIKE

❤️‍🔥 7 DAY ➜ ₹73 INR
❤️‍🔥 15 DAY ➜ ₹157 INR
❤️‍🔥 30 DAY ➜ ₹315 INR
❤️‍🔥 60 DAY ➜ ₹629 INR
❤️‍🔥 90 DAY ➜ ₹944 INR
❤️‍🔥 120 DAY ➜ ₹1,258 INR

━━━━━━━━━━━━━━━━━━━━━━

💳 ERIX CREDIT PRICE LIST
━━━━━━━━━━━━━━━━━━━━━━

💳 1 CREDIT ➜ ₹10 INR
💳 7 CREDIT ➜ ₹73 INR
💳 10 CREDIT ➜ ₹105 INR
💳 50 CREDIT ➜ ₹525 INR
💳 100 CREDIT ➜ ₹1,049 INR
💳 200 CREDIT ➜ ₹2,098 INR
💳 300 CREDIT ➜ ₹3,147 INR

━━━━━━━━━━━━━━━━━━━━━━
🔥 BUY NOW • ENJOY PREMIUM! 💎"""
COIN_STORE_TEXT = _mb(_STORE_RAW)

def store_kb(uid=None, origin="h"):
    rows = [[cbtn("🛒 ✨ 𝗕𝗨𝗬 ✨ 💎", "success", url=OWNER_LINK)]]
    if uid is not None:      # Back button: to /myrefer (origin r) or to MyShop
        rows.append([cbtn("🔙 ʙᴀᴄᴋ", "danger",
                          callback_data=f"shop:{'back' if origin == 'r' else 'home'}:{uid}")])
    return InlineKeyboardMarkup(rows)

def buy_coins_btn(uid, origin="h"):
    return cbtn("💳 ⚡ 𝗕𝗨𝗬 𝗖𝗥𝗘𝗗𝗜𝗧 & 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘 💎", "primary", callback_data=f"shop:store:{uid}:{origin}")

def shop_kb(uid):
    return InlineKeyboardMarkup([
        [cbtn(f"➕ ʙᴜʏ +1 ʟɪᴍɪᴛ  •  {limit_price(uid)} 🪙", "success", callback_data=f"shop:lim:{uid}")],
        [cbtn("⚡ 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘", "primary", callback_data=f"shop:auto:{uid}")],
        [buy_coins_btn(uid)],
    ])

def auto_duration_screen(uid):
    rows = []
    for i in range(0, len(AUTO_DAY_OPTIONS), 3):
        rows.append([cbtn(f"💎 {d} ᴅᴀʏꜱ • {d} 💳", "primary",
                          callback_data=f"shop:days:{uid}:{d}") for d in AUTO_DAY_OPTIONS[i:i+3]])
    rows.append([cbtn("🔙 ʙᴀᴄᴋ", "danger", callback_data=f"shop:home:{uid}")])
    body = (f"🐍 *𝗘𝗥𝗜𝗫 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘𝗦*\n{LINE}\n"
            f"🔥 *𝗗𝗔𝗜𝗟𝗬 𝟮𝟬𝟬+ 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘𝗦*\n\n"
            "📅 Select how many days you want\n💳 1 day = 1 credit\n"
            f"💰 Your balance: *{credit_balance(uid)} credits*\n{LINE}\n"
            "💎 *𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗤𝗨𝗔𝗟𝗜𝗧𝗬 • 𝗔𝗨𝗧𝗢 𝗦𝗘𝗥𝗩𝗜𝗖𝗘*\n"
            "🐍 *𝗣𝗢𝗪𝗘𝗥𝗘𝗗 𝗕𝗬 𝗘𝗥𝗜𝗫*")
    return body, InlineKeyboardMarkup(rows)

# ── helpers: a plan is paid with credits (pay="c", 1 credit/day) or coins (pay="n", 5 days = 10 coins) ──
def plan_price(days, pay): return COIN_PLAN_PRICE if pay == "n" else int(days)
def plan_word(pay): return "coins" if pay == "n" else "credits"
def plan_icon(pay): return "🪙" if pay == "n" else "💳"
def plan_balance(uid, pay): return coin_balance(uid) if pay == "n" else credit_balance(uid)
def plan_valid(days, pay): return days == COIN_PLAN_DAYS if pay == "n" else days in AUTO_DAY_OPTIONS
def plan_cancel_cb(uid, pay): return f"shop:back:{uid}" if pay == "n" else f"shop:cancel:{uid}"

def auto_server_screen(uid, days, pay="c"):
    price = plan_price(days, pay)
    body = (f"⚡ *𝗘𝗥𝗜𝗫 {days} 𝗗𝗔𝗬𝗦 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘*\n{LINE}\n"
            f"💰 *Price* : `{price}` {plan_word(pay)}   |   Your {plan_word(pay)} : `{plan_balance(uid, pay)}`\n"
            f"🔥 200+ likes daily • Premium API\n"
            f"⏰ Daily at *{AUTO_TIME_LABEL}* (ind time)\n{LINE}\n"
            "🌐 *Select your Free Fire server* 👇")
    regs = ["ind"] + sorted(r for r in ALLOWED_REGIONS if r != "ind")
    btns = [cbtn(f"{REGION_FLAGS.get(r, '🌐')} {r.upper()}", "primary",
                 callback_data=f"shop:srv:{uid}:{r}:{days}:{pay}") for r in regs]
    rows = [btns[i:i + 3] for i in range(0, len(btns), 3)]
    rows.append([cbtn("❌ ᴄᴀɴᴄᴇʟ", "danger", callback_data=plan_cancel_cb(uid, pay))])
    return body, InlineKeyboardMarkup(rows)

async def shop_edit(q, text, kb):
    for pm in (ParseMode.MARKDOWN, None):
        t = text if pm else text.replace("*", "").replace("`", "")
        try:
            await q.edit_message_text(t, parse_mode=pm, reply_markup=kb,
                                      link_preview_options=LinkPreviewOptions(is_disabled=True))
            return True
        except Exception as e:
            if "not modified" in str(e).lower(): return True
    return False

def _main_only_text():
    return (f"⚡ *Auto Like can only be bought from official:*\n`@{MAIN_BOT_USERNAME}`\n"
            "👇 Tap the button below to open it.")

def _main_only_kb():
    return InlineKeyboardMarkup([[cbtn("💬 ᴄᴏɴᴛᴀᴄᴛꜱ ᴜꜱ", "success", url=MAIN_BOT_AUTO_URL)]])

def _no_coins_text(uid, price=SHOP_AUTO_PRICE, pay="c"):
    if pay == "n":
        return (f"❌ Not enough coins!\nYou need {price} coins, you have {coin_balance(uid)}.\n"
                f"🎁 1 Referral = 1 Coin — use /myrefer to invite friends.")
    return (f"❌ Not enough credits!\nYou need {price} credits, you have {credit_balance(uid)}.\n"
            f"💳 Buy credits from the Owner: /myshop → Buy Credit")

def premium_down_text():
    return ("⚠️ Premium Auto Like is not available right now.\n"
            "Please contact the Owner. Nothing was deducted from your balance.")

async def shop_auto_start(update, context):
    """From a group to the bot's inbox (/start shop_auto | shop_cplan) — choose the server"""
    uid = update.effective_user.id
    context.user_data.pop("auto_wait", None); context.user_data.pop("auto_pending", None)
    pay = context.user_data.pop("auto_pay", "c")
    if not is_main_bot():
        await reply(update, _main_only_text(), reply_markup=_main_only_kb()); return
    days = context.user_data.get("auto_days")
    if not PREMIUM_APIS:
        await update.message.reply_text(premium_down_text()); return
    if days is not None and plan_valid(days, pay):
        price = plan_price(days, pay)
        if plan_balance(uid, pay) < price:
            await update.message.reply_text(_no_coins_text(uid, price, pay)); return
        text, kb = auto_server_screen(uid, days, pay)
    else:
        text, kb = auto_duration_screen(uid)
    await reply(update, text, reply_markup=kb)

async def shop_uid_input(update, context, wait):
    uid = update.effective_user.id
    text = (update.message.text or "").strip()
    if not uid_format_ok(text):
        await reply(update, fmt_invalid_uid(text, wait.get("region", "ind")) + "\n_Send the correct UID, or /cancel to stop._")
        await send_pack_sticker(update, context, INVALID_STICKER_PACK); return
    region = wait["region"]
    pay = wait.get("pay", "c")
    days = int(wait.get("days", SHOP_AUTO_DAYS))
    price = plan_price(days, pay)
    if plan_balance(uid, pay) < price:
        context.user_data.pop("auto_wait", None)
        await update.message.reply_text(_no_coins_text(uid, price, pay)); return
    old = shop["auto"].get(f"{text}_{region}")
    if old and not old.get("completed"):
        context.user_data.pop("auto_wait", None)
        await reply(update, f"⚠️ *Auto Like is already active* on `{text}` ({region.upper()}).\n"
                            f"📅 {old['days_remaining']} day(s) left."); return
    context.user_data.pop("auto_wait", None)
    context.user_data["auto_pending"] = {"uid": text, "region": region, "days": days, "pay": pay, "ts": _time.time()}
    msg = (f"🧾 *𝗖𝗢𝗡𝗙𝗜𝗥𝗠 𝗣𝗨𝗥𝗖𝗛𝗔𝗦𝗘*\n{LINE}\n"
           f"🆔 *UID* : `{text}`\n"
           f"🌐 *Server* : *{region.upper()}* {REGION_FLAGS.get(region, '')}\n"
           f"📅 *Duration* : *{days} days*\n"
           f"🔥 *Likes* : 200+ daily (Premium API)\n"
           f"⏰ *Daily* : *{AUTO_TIME_LABEL}* (ind time)\n"
           f"💰 *Price* : *{price} {plan_word(pay)}*\n{LINE}\n"
           f"⚠️ Double-check your UID — {plan_word(pay)} are deducted when you confirm.")
    kb = InlineKeyboardMarkup([[
        cbtn(f"✅ ᴄᴏɴꜰɪʀᴍ  •  {price} {plan_icon(pay)}", "success", callback_data=f"shop:ok:{uid}:{days}"),
        cbtn("❌ ᴄᴀɴᴄᴇʟ", "danger", callback_data=plan_cancel_cb(uid, pay))]])
    await reply(update, msg, reply_markup=kb)

async def shop_callback(update, context):
    q = update.callback_query
    parts = (q.data or "").split(":")
    try:
        act, owner = parts[1], int(parts[2])
    except (IndexError, ValueError):
        await q.answer(); return
    user = q.from_user; uid = user.id
    if uid != owner:
        await q.answer("🚫 This button is not for you. Send /myshop to open your own.", show_alert=True); return
    extra = parts[3] if len(parts) > 3 else ""
    private = bool(q.message and q.message.chat.type == "private")

    if act in ("open", "home"):
        await q.answer(); await shop_edit(q, shop_text(uid), shop_kb(uid))

    elif act == "store":
        await q.answer()
        origin = parts[3] if len(parts) > 3 else "h"
        await shop_edit(q, COIN_STORE_TEXT, store_kb(uid, origin))

    elif act == "back":
        await q.answer()
        context.user_data.pop("auto_wait", None); context.user_data.pop("auto_pending", None)
        text, kb = build_myrefer(user); await shop_edit(q, text, kb)

    elif act == "cancel":
        context.user_data.pop("auto_wait", None); context.user_data.pop("auto_pending", None)
        await q.answer("Cancelled")
        await shop_edit(q, shop_text(uid), shop_kb(uid))

    elif act == "lim":
        if get_pub_limit(uid) >= 999999:
            await q.answer("♾ You already have unlimited likes!", show_alert=True); return
        price = limit_price(uid)
        if coin_balance(uid) < price:
            await q.answer(f"❌ Not enough coins! This limit costs {price}, you have {coin_balance(uid)}.", show_alert=True); return
        u = shop_user(uid)
        u["spent"] = int(u.get("spent", 0)) + price
        u["bonus"] = int(u.get("bonus", 0)) + 1
        save_shop()
        await q.answer(f"✅ Daily limit +1  →  now {get_pub_limit(uid)}  (next: {limit_price(uid)} coins)", show_alert=False)
        if extra == "r":                       # bought from /myrefer -> refresh /myrefer
            text, kb = build_myrefer(user); await shop_edit(q, text, kb)
        else:
            await shop_edit(q, shop_text(uid), shop_kb(uid))

    elif act in ("auto", "days", "srv", "ok", "cplan") and not is_main_bot():
        await q.answer()
        await shop_edit(q, _main_only_text(), _main_only_kb())

    elif act == "auto":
        if not private:
            try:
                await q.answer(url=MAIN_BOT_AUTO_URL)
            except Exception:
                await q.answer("Open the bot inbox to select your Auto Like duration.", show_alert=True)
            return
        if not PREMIUM_APIS:
            await q.answer(premium_down_text(), show_alert=True); return
        await q.answer()
        text, kb = auto_duration_screen(uid); await shop_edit(q, text, kb)

    elif act == "cplan":          # /myrefer: 5 days Premium Auto Like for 10 coins (coins only)
        if not private:
            try:
                await q.answer(url=MAIN_BOT_CPLAN_URL)
            except Exception:
                await q.answer("Open the bot inbox to buy the 5-day Auto Like.", show_alert=True)
            return
        if not PREMIUM_APIS:
            await q.answer(premium_down_text(), show_alert=True); return
        if coin_balance(uid) < COIN_PLAN_PRICE:
            await q.answer(f"❌ You need {COIN_PLAN_PRICE} coins. You have {coin_balance(uid)}.", show_alert=True); return
        await q.answer()
        text, kb = auto_server_screen(uid, COIN_PLAN_DAYS, "n"); await shop_edit(q, text, kb)

    elif act == "days":
        try: days = int(extra)
        except ValueError: days = 0
        if days not in AUTO_DAY_OPTIONS:
            await q.answer("Invalid duration", show_alert=True); return
        if credit_balance(uid) < days:
            await q.answer(f"❌ You need {days} credits. You have {credit_balance(uid)}.", show_alert=True); return
        await q.answer()
        text, kb = auto_server_screen(uid, days, "c"); await shop_edit(q, text, kb)

    elif act == "srv":
        region = extra.lower()
        try: days = int(parts[4])
        except (IndexError, ValueError): days = SHOP_AUTO_DAYS
        pay = parts[5] if len(parts) > 5 and parts[5] in ("c", "n") else "c"
        if region not in ALLOWED_REGIONS or not plan_valid(days, pay):
            await q.answer("Invalid server or duration", show_alert=True); return
        price = plan_price(days, pay)
        if plan_balance(uid, pay) < price:
            await q.answer(f"❌ You need {price} {plan_word(pay)}. You have {plan_balance(uid, pay)}.", show_alert=True); return
        await q.answer()
        context.user_data["auto_wait"] = {"region": region, "days": days, "pay": pay, "ts": _time.time()}
        text = (f"⚡ *{days} 𝗗𝗔𝗬𝗦 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘*\n{LINE}\n"
                f"🌐 *Server* : *{region.upper()}* {REGION_FLAGS.get(region, '')}\n{LINE}\n"
                "🆔 *Now send your Free Fire UID* 👇")
        kb = InlineKeyboardMarkup([[cbtn("❌ ᴄᴀɴᴄᴇʟ", "danger", callback_data=plan_cancel_cb(uid, pay))]])
        await shop_edit(q, text, kb)

    elif act == "ok":
        p = context.user_data.get("auto_pending")
        if not p or _time.time() - p["ts"] > AUTO_WAIT_SECS:
            context.user_data.pop("auto_pending", None)
            await q.answer("⌛ Expired. Open MyShop again.", show_alert=True); return
        if not PREMIUM_APIS:
            context.user_data.pop("auto_pending", None)
            await q.answer(premium_down_text(), show_alert=True); return
        pay = p.get("pay", "c")
        days = int(p.get("days", SHOP_AUTO_DAYS))
        price = plan_price(days, pay)
        if plan_balance(uid, pay) < price:
            context.user_data.pop("auto_pending", None)
            await q.answer(f"❌ You need {price} {plan_word(pay)}. You have {plan_balance(uid, pay)}.", show_alert=True); return
        key = f"{p['uid']}_{p['region']}"
        old = shop["auto"].get(key)
        if old and not old.get("completed"):
            context.user_data.pop("auto_pending", None)
            await q.answer("⚠️ Already active on this UID.", show_alert=True); return
        context.user_data.pop("auto_pending", None)
        u = shop_user(uid)
        if pay == "n": u["spent"] = int(u.get("spent", 0)) + price
        else: u["credit_spent"] = int(u.get("credit_spent", 0)) + price
        shop["auto"][key] = {
            "uid": p["uid"], "region": p["region"], "owner": uid, "days_total": days,
            "days_remaining": days, "added_at": today_str(), "last_liked": None,
            "last_auto_day": None, "total_likes": 0, "completed": False, "pay": pay}
        save_shop()
        await q.answer("✅ Auto Like activated!")
        now = now_bd()
        first = ("🚀 First like is being sent within a minute!" if (now.hour, now.minute) >= (AUTO_HOUR, AUTO_MINUTE)
                 else f"🚀 First like today at *{AUTO_TIME_LABEL}* (ind time).")
        text = (f"✅ *𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘 𝗔𝗖𝗧𝗜𝗩𝗔𝗧𝗘𝗗*\n{LINE}\n"
                f"🆔 *UID* : `{p['uid']}`\n"
                f"🌐 *Server* : *{p['region'].upper()}* {REGION_FLAGS.get(p['region'], '')}\n"
                f"📅 *Days* : *{days}*\n"
                f"🔥 *Likes* : 200+ daily (Premium API)\n"
                f"⏰ *Daily* : *{AUTO_TIME_LABEL}* (ind time)\n"
                f"💰 *{plan_word(pay).title()} left* : *{plan_balance(uid, pay)}*\n{LINE}\n{first}")
        back_cb = f"shop:back:{uid}" if pay == "n" else f"shop:home:{uid}"
        back_lbl = "🎁 ᴍʏʀᴇꜰᴇʀ" if pay == "n" else "🛍 ᴍʏꜱʜᴏᴘ"
        await shop_edit(q, text, InlineKeyboardMarkup([[cbtn(back_lbl, "success", callback_data=back_cb)]]))
        await notify_admins(context.bot,
            f"🛒 New Auto Like purchased!\n{LINE}\n👤 {_who(user)}\n"
            f"🆔 UID : {p['uid']}\n🌐 Server : {p['region'].upper()}\n📅 Days : {days}\n"
            f"💰 Paid : {price} {plan_word(pay)}")
    else:
        await q.answer()

# ══════════════════════════════════════════════════
#  💰 /bal — kisi ke message ka reply karke /bal = uske coins | admin 🎁 Gift Coins
# ══════════════════════════════════════════════════
GIFT_WAIT_SECS = 300

def bal_text(target):
    uid = target.id
    n = refer_count(uid)
    u = shop["users"].get(str(uid), {})
    if not isinstance(u, dict): u = {}
    gift = int(u.get("gift", 0)); spent = int(u.get("spent", 0)); pen = int(u.get("penalty", 0))
    uname = f"@{target.username}" if target.username else "—"
    lim = get_pub_limit(uid)
    lim_s = "∞" if lim >= 999999 else str(lim)
    autos = user_autos(uid)
    text = (f"💰 *𝗔𝗖𝗖𝗢𝗨𝗡𝗧 𝗕𝗔𝗟𝗔𝗡𝗖𝗘*\n{LINE}\n"
            f"👤 *Name* : {md_escape(target.full_name or 'User')}\n"
            f"🔖 *Username* : {md_escape(uname)}\n"
            f"🆔 *ID* : `{uid}`\n{LINE}\n"
            f"💳 *Credits* : `{credit_balance(uid)}`\n"
            f"🪙 *Coins* : `{coin_balance(uid)}`\n{LINE}\n"
            f"👥 Referrals : `{n}`  |  🎁 Gifted coins : `{gift}`\n"
            f"🛒 Coins spent : `{spent}`" + (f"  |  ⚠️ Penalty : `{pen}`" if pen else "") + "\n"
            f"📅 Daily like limit : `{lim_s}`  (used `{get_pub_used(uid)}`)\n"
            f"⚡ Active Auto Likes : `{len(autos)}`")
    for v in autos[:5]:
        text += f"\n   ▸ `{v['uid']}` ({v['region'].upper()}) — {v['days_remaining']} day(s) left"
    return text

async def bal_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat; me = update.effective_user
    if chat.type != "private" and is_group_blocked(chat.id): return
    m = update.effective_message
    target = m.reply_to_message.from_user if (m and m.reply_to_message and m.reply_to_message.from_user) else me
    if target.is_bot:
        await reply(update, "🤖 Bots have no coins."); return
    kb = None
    if is_owner(me.id):                          # 🎁 Coin gift sirf main owner ke liye
        kb = InlineKeyboardMarkup([[cbtn("🎁 ɢɪꜰᴛ ᴄᴏɪɴꜱ", "success", callback_data=f"bal:gift:{me.id}:{target.id}")]])
    await reply(update, bal_text(target), reply_markup=kb)

async def bal_callback(update, context):
    q = update.callback_query
    p = (q.data or "").split(":")
    try: act, admin_id, target_id = p[1], int(p[2]), int(p[3])
    except (IndexError, ValueError):
        await q.answer(); return
    if q.from_user.id != admin_id or not is_owner(q.from_user.id):
        await q.answer("⛔ Admin only.", show_alert=True); return
    if act == "gift":
        context.user_data["gift_wait"] = {"target": target_id, "chat": q.message.chat.id, "ts": _time.time()}
        await q.answer()
        try:
            await q.message.reply_text(
                f"🎁 How many coins do you want to gift? Send just the number 👇\n🆔 `{target_id}`\n(Cancel: /cancel)",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=ForceReply(selective=True, input_field_placeholder="Number of coins"))
        except Exception as e: logger.warning(f"gift prompt: {e}")
    else:
        await q.answer()

async def gift_input(update, context):
    """The number the owner sends next is added to that user's coins"""
    w = context.user_data.get("gift_wait")
    m = update.effective_message
    if not w or not m or not update.effective_user or not is_owner(update.effective_user.id): return
    if m.chat_id != w["chat"] or is_group_muted(m.chat_id): return
    if _time.time() - w["ts"] > GIFT_WAIT_SECS:
        context.user_data.pop("gift_wait", None); return
    t = (m.text or "").strip()
    if not t.isdigit() or not (1 <= int(t) <= 10_000_000):
        await reply(update, "❌ Send a number only (e.g. `5`). Cancel: /cancel")
        raise ApplicationHandlerStop
    amt = int(t); tid = w["target"]
    context.user_data.pop("gift_wait", None)
    u = shop_user(tid)
    if not isinstance(u, dict): u = shop["users"][str(tid)] = {"spent": 0, "bonus": 0}
    u["gift"] = int(u.get("gift", 0)) + amt
    save_shop()
    await reply(update, f"✅ *𝗖𝗢𝗜𝗡 𝗚𝗜𝗙𝗧 𝗦𝗘𝗡𝗧*\n{LINE}\n🆔 `{tid}`\n🎁 +`{amt}` coins\n🪙 Total now : `{coin_balance(tid)}`")
    try:
        await context.bot.send_message(tid, f"🎁 *The Owner has sent you {amt} coins!*\n🪙 Your coins : `{coin_balance(tid)}`\n🛍 Spend them in /myshop",
                                       parse_mode=ParseMode.MARKDOWN)
    except Exception: pass
    raise ApplicationHandlerStop

# ───────── daily auto-like (har din 04:10 AM IST) ─────────
async def _auto_send(bot, owner, text):
    plain = text.replace("*", "").replace("`", "")
    try:
        await bot.send_message(owner, text, parse_mode=ParseMode.MARKDOWN)
    except Exception:
        try: await bot.send_message(owner, plain)
        except Exception as e: logger.warning(f"auto notify {owner}: {e}")
    for gid, info in list(shop.get("auto_groups", {}).items()):
        try:
            if not isinstance(info, dict): info = {}
            title = md_escape(info.get("name") or "ERIX AUTO LIKE GROUP")
            header = f"🐍 *𝗘𝗥𝗜𝗫 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗔𝗨𝗧𝗢 𝗟𝗜𝗞𝗘*\n📢 *{title}*\n{LINE}\n"
            await bot.send_message(int(gid), header + text, parse_mode=ParseMode.MARKDOWN)
        except Exception as e:
            logger.warning(f"auto group notify {gid}: {e.__class__.__name__}")

def fmt_premium_success(data, region, uid, given):
    return (f"✅ *𝗟𝗜𝗞𝗘𝗦 𝗦𝗘𝗡𝗧 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟𝗟𝗬*\n{LINE}\n"
            f"💎 𝗨𝘀𝗲𝗱 𝗔𝗣𝗜 : *{data.get('used_api', 'Premium')}*\n"
            f"👤 𝗡𝗔𝗠𝗘 : *{md_escape(data.get('PlayerNickname', 'Unknown'))}*\n"
            f"🆔 𝗨𝗜𝗗 : `{data.get('UID', uid)}`\n"
            f"🌐 𝗦𝗘𝗥𝗩𝗘𝗥 : *{region.upper()}*\n{LINE}\n"
            f"📊 𝗕𝗘𝗙𝗢𝗥𝗘 : *{data.get('LikesbeforeCommand', 0)}*\n"
            f"💎 𝗔𝗗𝗗𝗘𝗗 : *+{given}*\n"
            f"🔥 𝗔𝗙𝗧𝗘𝗥 : *{data.get('LikesafterCommand', 0)}*\n{LINE}")

@owner_only
async def premiumlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    auto = shop.setdefault("auto", {})
    if not auto:
        await reply(update, "📭 No Premium Auto Like entries found.")
        return

    lines = ["⚡ PREMIUM AUTO LIKE LIST", LINE]
    for key, v in list(auto.items()):
        if not isinstance(v, dict):
            continue
        uid = str(v.get("uid", str(key).split("_")[0]))
        region = str(v.get("region", "unknown")).upper()
        days = int(v.get("days_remaining", 0) or 0)
        status = "COMPLETED" if v.get("completed") else "ACTIVE"
        owner = v.get("owner", "unknown")
        lines.append(
            f"UID: {uid}\nRegion: {region}\nDays left: {days}\n"
            f"Owner: {owner}\nStatus: {status}\nKey: {key}\n{LINE}"
        )

    msg = "\n".join(lines)
    for i in range(0, len(msg), 3500):
        await reply(update, msg[i:i+3500])


@owner_only
async def premiumrm_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await reply(update, "Usage:\n/premiumrm UID\n/premiumrm all")
        return

    target = str(context.args[0]).strip().lower()
    auto = shop.setdefault("auto", {})

    if target == "all":
        removed = list(auto.keys())
        auto.clear()
    else:
        if not target.isdigit():
            await reply(update, "❌ UID galat hai. Use /premiumrm UID")
            return

        removed = []
        for key, value in list(auto.items()):
            saved_uid = str(value.get("uid", "")) if isinstance(value, dict) else ""
            key_uid = str(key).split("_", 1)[0]
            if saved_uid == target or key_uid == target:
                removed.append(key)
                del auto[key]

    if not removed:
        await reply(update, f"❌ Premium Auto Like entry nahi mili: {target}")
        return

    save_shop()

    # Removed entries ke retry counters bhi clear karo.
    for item in list(auto_tries):
        if item[0] in removed:
            auto_tries.pop(item, None)

    await reply(
        update,
        "✅ PREMIUM AUTO LIKE REMOVED\n"
        f"Removed entries: {len(removed)}\n"
        + "\n".join(str(x) for x in removed[:30])
    )


async def _auto_one(context, key, today):
    v = shop["auto"].get(key)
    if not v or v.get("completed"):
        return

    uid, region, owner = v["uid"], v["region"], v["owner"]

    try:
        data = await call_premium_apis(region, uid)
    except Exception as e:
        logger.error(f"auto like crashed {uid}: {e}", exc_info=True)
        data = {"error": f"{type(e).__name__}: {e}"}

    if not isinstance(data, dict) or "error" in data or data.get("status") not in (1, 2):
        n = auto_tries.get((key, today), 0) + 1
        auto_tries[(key, today)] = n
        reason = data.get("error", str(data)) if isinstance(data, dict) else str(data)
        logger.warning(f"auto like failed uid={uid} try={n}: {reason}")

        if n >= AUTO_MAX_TRIES:
            fail_msg = (
                "❌ ERIX AUTO-LIKE FAILED\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🆔 UID: {uid}\n"
                f"🌐 REGION: {region.upper()}\n"
                f"⚠️ REASON: {str(reason)[:500]}\n"
                f"📅 DATE: {today}\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "👑 OWNER: @UK_ERIX"
            )
            await _auto_send(context.bot, owner, fail_msg)

            try:
                await context.bot.send_message(
                    chat_id="@ERIX_AUTOLIKE_FAILED",
                    text=fail_msg
                )
                logger.info(f"auto-like failed channel notification sent for UID {uid}")
            except Exception as e:
                logger.exception(f"failed channel notification error for UID {uid}: {e}")
        return

    given = _to_int(data.get("LikesGivenByAPI"))
    ok = data.get("status") == 1 and given > 0

    if ok:
        v["total_likes"] = int(v.get("total_likes", 0)) + given
        v["last_liked"] = today

    v["last_auto_day"] = today
    v["days_remaining"] = int(v["days_remaining"]) - 1
    done = v["days_remaining"] <= 0
    if done:
        v["completed"] = True
    save_shop()

    tail = (
        f"\n⚡ Auto Like — {max(0, v['days_remaining'])} day(s) left"
        if not done else
        f"\n🏁 Auto Like finished — total {v['total_likes']} likes sent. Thank you!"
    )

    if ok:
        msg = fmt_premium_success(data, region, uid, given) + tail
        await _auto_send(context.bot, owner, msg)

        success_channel = globals().get("AUTO_LIKE_CHANNEL", "@freefireindia0like")
        plain_msg = msg.replace("*", "").replace("`", "")
        if shop.get("auto_like_result_enabled", True):
            try:
                await context.bot.send_message(
                    chat_id=success_channel,
                    text=plain_msg
                )
                logger.info(f"auto-like success channel notification sent for UID {uid}")
            except Exception as e:
                logger.exception(f"success channel notification error for UID {uid}: {e}")
        else:
            logger.info("Auto Like public result is OFF.")
    else:
        msg = (
            f"⏭ Auto Like — no likes added to {uid} today "
            f"(already maxed / limit reached)." + tail
        )
        await _auto_send(context.bot, owner, msg)

async def auto_tick(context):
    now = now_bd()
    if (now.hour, now.minute) < (AUTO_HOUR, AUTO_MINUTE): return
    if auto_lock.locked(): return
    today = today_str()
    pending = [k for k, v in shop["auto"].items()
               if not v.get("completed") and v.get("last_auto_day") != today
               and auto_tries.get((k, today), 0) < AUTO_MAX_TRIES]
    if not pending: return
    async with auto_lock:
        for k in pending:
            await _auto_one(context, k, today)
            await asyncio.sleep(0.5)
    for kk in [x for x in auto_tries if x[1] != today]: auto_tries.pop(kk, None)



@owner_only
async def autolike_result_off_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    shop["auto_like_result_enabled"] = False
    save_shop()
    await reply(update, "⛔ Auto Like public results OFF. Owner notifications chalu rahengi.")

@owner_only
async def autolike_result_on_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    shop["auto_like_result_enabled"] = True
    save_shop()
    await reply(update, "✅ Auto Like public results ON.")

USER_MENU = [
    ("myrefer", "🎁 Referral link, coins & MyShop"),
    ("myshop", "🛍 MyShop — credits & coins store"),
    ("bal", "💰 Credits & coins (reply to someone to see theirs)"),
    ("leaderboard", "🏆 Referral leaderboard"),
    ("start", "Start the bot"),
    ("like", "Get free likes (ind)"),
    ("myinfo", "View my limit"),
    ("top", "Today's top users"),
    ("id", "User ID (reply to a message)"),
    ("g_id", "Group ID"),
    ("help", "Guide to all commands"),
]
ADMIN_MENU = USER_MENU + [
    ("all_user_refer", "👑 Referral list"),
    ("admin", "👑 Admin panel"),
    ("cancel", "Cancel"),
]
OWNER_MENU = ADMIN_MENU + [
    ("med_x", "👑 Give credits to a user"),
    ("max", "⚡ Max like (Premium API)"),
    ("restart", "🔄 Restart the bot (old commands are ignored)"),
    ("next_api", "🔀 Switch to the next public API"),
    ("broadcast", "📢 Broadcast to groups & inboxes"),
    ("set_like_photo_ms", "📸 Set the like photo"),
]

async def setup_command_menu(app):
    """'/' dabane par jo menu aata hai — /myrefer sabse upar"""
    try:
        await app.bot.set_my_commands([BotCommand(c, d) for c, d in USER_MENU])
    except Exception as e:
        logger.warning(f"set_my_commands: {e}")
    for aid in ADMIN_IDS:
        try:
            menu = OWNER_MENU if is_owner(aid) else USER_MENU + [("cancel", "Cancel")]
            await app.bot.set_my_commands([BotCommand(c, d) for c, d in menu],
                                          scope=BotCommandScopeChat(chat_id=aid))
        except Exception as e:      # admin ne pehle bot mein /start na kiya ho to ye fail hota hai — koi issue nahi
            logger.warning(f"admin menu {aid}: {e}")

# ══════════════════════════════════════════════════
#  POST_INIT
# ══════════════════════════════════════════════════
async def post_init(app):
    global BOT_USERNAME, _BOT_REF
    _BOT_REF = app.bot
    me = await app.bot.get_me()
    BOT_USERNAME = me.username or ""
    logger.info(f"Bot username: @{BOT_USERNAME}")
    await setup_command_menu(app)

# ══════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════
def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN missing in .env"); return
    load_data()
    term.set_clock(print_banner())
    term.start(); refresh_status()

    # bada connection pool: ek saath kai users ke messages/edits bhejne par "Pool timeout" nahi hoga
    req = HTTPXRequest(connection_pool_size=256, pool_timeout=10.0,
                       connect_timeout=15.0, read_timeout=20.0, write_timeout=20.0)
    bot = AddGroupBot(token=BOT_TOKEN, request=req)
    # concurrent_updates: pehle ek user ka like complete hone tak baaki sab line mein wait karte the
    app = (Application.builder().bot(bot).post_init(post_init)
           .concurrent_updates(256).build())

    if app.job_queue:
        app.job_queue.run_daily(reset_midnight,
                                time=time(hour=0, minute=0, second=0, tzinfo=BD_TZ),
                                days=tuple(range(7)))
        app.job_queue.run_daily(reopen_apis,
                                time=time(hour=API_RESET_HOUR, minute=0, second=0, tzinfo=BD_TZ),
                                days=tuple(range(7)))
        app.job_queue.run_daily(daily_report,
                                time=time(hour=23, minute=59, second=0, tzinfo=BD_TZ),
                                days=tuple(range(7)))
        app.job_queue.run_daily(auto_like_daily_job,
                                time=time(hour=4, minute=15, second=0, tzinfo=IST_TZ),
                                days=tuple(range(7)))

    if app.job_queue:
        app.job_queue.run_repeating(auto_tick, interval=60, first=20,
                                    job_kwargs={"misfire_grace_time": 60, "coalesce": True})

    # muted groups pehle filter hote hain (sabse pehle chalta hai)
    app.add_handler(TypeHandler(Update, mute_gate), group=-1)
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, photo_wait_handler), group=-2)

    # User commands
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("myinfo", myinfo_cmd))
    app.add_handler(CommandHandler("apistatus", apistatus_cmd))
    app.add_handler(CommandHandler("apireset", apireset_cmd))
    app.add_handler(CommandHandler("myrefer", myrefer_cmd))
    app.add_handler(CommandHandler("myshop", myshop_cmd))
    app.add_handler(CommandHandler("premiumlist", owner_only(premiumlist_cmd)))
    app.add_handler(CommandHandler("premiumrm", owner_only(premiumrm_cmd)))
    app.add_handler(CommandHandler("autolike_result_off", autolike_result_off_cmd))
    app.add_handler(CommandHandler("autolike_result_on", autolike_result_on_cmd))
    app.add_handler(CommandHandler("bal", bal_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, gift_input), group=-2)   # alag group: mute_gate (-1) aur baaki handlers ke saath conflict nahi hota
    app.add_handler(CallbackQueryHandler(bal_callback, pattern=r"^bal:"))
    app.add_handler(CommandHandler("leaderboard", leaderboard_cmd))
    app.add_handler(CommandHandler("all_user_refer", owner_only(all_user_refer_cmd)))
    app.add_handler(CommandHandler("med_x", owner_only(med_x_cmd)))
    app.add_handler(CommandHandler("autolike", autolike_cmd))
    app.add_handler(CommandHandler("autolike_list", autolike_list_cmd))
    app.add_handler(CommandHandler("runautolike", runautolike_cmd))
    app.add_handler(CommandHandler("v1", v1like_cmd))
    app.add_handler(CommandHandler("v2", v2like_cmd))
    app.add_handler(CommandHandler("v3", v3like_cmd))
    app.add_handler(CommandHandler("v4", v4like_cmd))
    app.add_handler(CommandHandler("max", max_like_cmd))
    app.add_handler(CommandHandler("restart", restart_cmd))
    app.add_handler(CommandHandler("next_api", next_api_cmd))
    app.add_handler(CommandHandler("id", id_cmd))
    app.add_handler(CommandHandler("g_id", g_id_cmd))

    # Photo
    app.add_handler(CommandHandler("set_like_photo_ms", owner_only(set_photo_cmd)))
    # the command also works as a photo caption (CommandHandler does not read captions)
    app.add_handler(MessageHandler(filters.PHOTO & filters.CaptionRegex(r"(?i)^/set_like_photo_ms"), owner_only(set_photo_cmd)))
    app.add_handler(CommandHandler("remove_photo", owner_only(remove_photo_cmd)))

    # Public
    app.add_handler(CommandHandler("public_bot_on", owner_only(pub_on)))
    app.add_handler(CommandHandler("public_bot_off", owner_only(pub_off)))
    app.add_handler(CommandHandler("public_bot_allow", owner_only(pub_allow)))

    # VIP
    app.add_handler(CommandHandler("VIP", owner_only(vip_cmd)))
    app.add_handler(CommandHandler("banvip", owner_only(banvip_cmd)))
    app.add_handler(CommandHandler("vip_list", owner_only(vip_list_cmd)))

    # Force-Join
    app.add_handler(CommandHandler("add_group", owner_only(add_group_cmd)))
    app.add_handler(CommandHandler("xxx_add_group", owner_only(xxx_add_group_cmd)))
    app.add_handler(CommandHandler("add_channel", owner_only(add_channel_cmd)))
    app.add_handler(CommandHandler("xxx_add_channel", owner_only(xxx_add_channel_cmd)))

    # Shared
    app.add_handler(CommandHandler("autolist", owner_only(autolist_cmd)))
    app.add_handler(CommandHandler("testfailedlog", owner_only(testfailedlog_cmd)))
    app.add_handler(CommandHandler("autorm", owner_only(autorm_cmd)))
    app.add_handler(CommandHandler("admin", owner_only(admin_cmd)))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("user_like", user_like_cmd))
    app.add_handler(CommandHandler("setlimitpub", owner_only(setlimitpub_cmd)))
    app.add_handler(CommandHandler("api", owner_only(api_info)))
    app.add_handler(CommandHandler("broadcast", owner_only(broadcast_cmd)))
    app.add_handler(CommandHandler("cancel", cancel_cmd))

    # Mute
    app.add_handler(CommandHandler("like_bot_mute", owner_only(like_bot_mute_cmd)))
    app.add_handler(CommandHandler("like_bot_unmute", owner_only(like_bot_unmute_cmd)))
    app.add_handler(CommandHandler("muted_groups", owner_only(muted_groups_cmd)))

    # New
    app.add_handler(CommandHandler(["ban_user", "public_like_ban"], ban_user_cmd))
    app.add_handler(CommandHandler(["unban_user", "public_like_unban"], unban_user_cmd))
    app.add_handler(CommandHandler("groups", owner_only(groups_cmd)))
    app.add_handler(CommandHandler("backup", owner_only(backup_cmd)))
    app.add_handler(CommandHandler("top", top_cmd))
    app.add_handler(CommandHandler("api_check", api_check_cmd))

    # Chat member
    app.add_handler(ChatMemberHandler(on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(ChatMemberHandler(on_chat_member_update, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(bc_callback, pattern=r"^bc:"))
    app.add_handler(CallbackQueryHandler(shop_callback, pattern=r"^shop:"))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, private_fallback))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler_auto))

    app.add_error_handler(global_error_handler)

    logger.info(f"🤖 Bot running — {len(APIS)} public APIs, {len(PREMIUM_APIS)} premium APIs")

    try:
        app.run_polling(allowed_updates=Update.ALL_TYPES, bootstrap_retries=-1, drop_pending_updates=True)   # commands sent while the bot was offline are never answered
    except KeyboardInterrupt:
        pass
    finally:
        term.stop()

if __name__ == "__main__":
    main()