import os
import random
import sqlite3
import threading
import time
from typing import Dict, List, Optional, Tuple

import telebot
from telebot import types

# =====================================================================
# 1. البيانات والإعدادات الأساسية
# =====================================================================
BOT_TOKEN = "9234914643:AAGnWcd6U0HHWq3U5AZw3q4Kgn1LOkV8_Cw"
ADMIN_ID = 9082930529
DEFAULT_FORCE_CHANNEL = "@codeline1"
DEFAULT_FORCE_URL = "https://t.me/codeline1"
DEFAULT_OTP_CHANNEL = "@otp_cl"
DEFAULT_OTP_URL = "https://t.me/otp_cl"
DB_PATH = "bot_database.db"

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
db_lock = threading.Lock()
user_states: Dict[int, dict] = {}
bot_username_cache: Optional[str] = None

# =====================================================================
# 2. قاعدة بيانات الدول (عربية، إفريقية، عالمية + 500 دولة إضافية)
# =====================================================================
BASE_COUNTRIES: List[Tuple[str, str, str, str, int, int]] = [
    # الدول العربية
    ("مصر", "🇪🇬", "+20", "010,011,012,015", 10, 500),
    ("السعودية", "🇸🇦", "+966", "050,053,054,055,056,057,058,059", 9, 500),
    ("الإمارات", "🇦🇪", "+971", "050,052,054,055,056,058", 9, 450),
    ("الكويت", "🇰🇼", "+965", "50,51,55,60,65,66,67,69,90,94,95,96,97,98,99", 8, 350),
    ("قطر", "🇶🇦", "+974", "30,33,50,55,66,70,77", 8, 350),
    ("البحرين", "🇧🇭", "+973", "32,33,34,35,36,37,38,39,66", 8, 300),
    ("عمان", "🇴🇲", "+968", "71,72,78,79,91,92,93,94,95,96,97,98,99", 8, 300),
    ("الأردن", "🇯🇴", "+962", "077,078,079", 9, 400),
    ("لبنان", "🇱🇧", "+961", "03,70,71,76,78,79,81", 8, 300),
    ("سوريا", "🇸🇾", "+963", "093,094,095,096,098,099", 9, 300),
    ("العراق", "🇮🇶", "+964", "075,077,078,079", 10, 450),
    ("فلسطين", "🇵🇸", "+970", "056,059", 9, 250),
    ("اليمن", "🇾🇪", "+967", "70,71,73,77,78", 9, 250),
    ("الجزائر", "🇩🇿", "+213", "05,06,07", 9, 400),
    ("المغرب", "🇲🇦", "+212", "06,07", 9, 400),
    ("تونس", "🇹🇳", "+216", "20,21,22,23,24,25,26,27,28,29,50,51,52,53,54,55,56,58,90,92,93,94,95,96,97,98,99", 8, 350),
    ("ليبيا", "🇱🇾", "+218", "091,092,093,094", 9, 250),
    ("السودان", "🇸🇩", "+249", "090,091,092,096,099,011,012", 9, 250),
    ("موريتانيا", "🇲🇷", "+222", "2,3,4", 8, 200),
    ("الصومال", "🇸🇴", "+252", "61,62,63,65,68,69,71,90", 9, 200),
    ("جيبوتي", "🇩🇯", "+253", "77", 8, 150),
    ("جزر القمر", "🇰🇲", "+269", "3,4,7", 7, 150),

    # الدول الإفريقية الإضافية
    ("نيجيريا", "🇳🇬", "+234", "070,080,081,090,091", 10, 450),
    ("جنوب إفريقيا", "🇿🇦", "+27", "060,061,062,063,064,065,066,067,068,071,072,073,074,076,078,079,081,082,083,084", 9, 400),
    ("كينيا", "🇰🇪", "+254", "070,071,072,074,075,076,078,079,011", 9, 350),
    ("إثيوبيا", "🇪🇹", "+251", "09,07", 9, 300),
    ("غانا", "🇬🇭", "+233", "020,023,024,025,026,027,028,050,054,055,056,057,059", 9, 300),
    ("تنزانيا", "🇹🇿", "+255", "062,065,067,068,069,071,074,075,076,078", 9, 250),
    ("أوغندا", "🇺🇬", "+256", "070,074,075,076,077,078,079", 9, 250),
    ("الكاميرون", "🇨🇲", "+237", "65,66,67,68,69", 9, 200),
    ("ساحل العاج", "🇨🇮", "+225", "01,05,07", 10, 200),
    ("السنغال", "🇸🇳", "+221", "70,75,76,77,78", 9, 200),
    ("مالي", "🇲🇱", "+223", "5,6,7,8,9", 8, 150),
    ("بوركينا فاسو", "🇧🇫", "+226", "01,02,05,06,07,5,6,7", 8, 150),
    ("النيجر", "🇳🇪", "+227", "8,9", 8, 150),
    ("تشاد", "🇹🇩", "+235", "6,7,8,9", 8, 150),
    ("غينيا", "🇬🇳", "+224", "60,61,62,65,66", 9, 150),
    ("رواندا", "🇷🇼", "+250", "072,073,078,079", 9, 150),
    ("بوروندي", "🇧🇮", "+257", "61,62,67,68,69,71,72,75,76,79", 8, 120),
    ("مدغشقر", "🇲🇬", "+261", "32,33,34,37,38", 9, 150),
    ("موزمبيق", "🇲🇿", "+258", "82,83,84,85,86,87", 9, 150),
    ("زامبيا", "🇿🇲", "+260", "095,096,097,076,077", 9, 150),
    ("زيمبابوي", "🇿🇼", "+263", "071,073,077,078", 9, 150),
    ("أنغولا", "🇦🇴", "+244", "91,92,93,94,95,99", 9, 150),
    ("ناميبيا", "🇳🇦", "+264", "081,082,085", 9, 120),
    ("بوتسوانا", "🇧🇼", "+267", "71,72,73,74,75,76,77,78", 8, 120),
    ("ملاوي", "🇲🇼", "+265", "088,099", 9, 120),
    ("بنين", "🇧🇯", "+229", "01,40,42,50,51,52,53,60,61,62,63,64,65,66,67,68,69,90,91,94,95,96,97,99", 8, 120),
    ("توغو", "🇹🇬", "+228", "70,90,91,92,93,96,97,98,99", 8, 120),
    ("سيراليون", "🇸🇱", "+232", "025,030,031,032,033,034,076,077,078,079,088", 8, 120),
    ("ليبيريا", "🇱🇷", "+231", "04,05,06,07,08,055,077,088", 8, 120),
    ("إريتريا", "🇪🇷", "+291", "01,07,08", 7, 100),
    ("غينيا الاستوائية", "🇬🇶", "+240", "222,551", 9, 100),
    ("الغابون", "🇬🇦", "+241", "02,03,04,05,06,07,60,62,65,66,74,77", 8, 100),
    ("الكونغو", "🇨🇬", "+242", "04,05,06", 9, 100),
    ("الكونغو الديمقراطية", "🇨🇩", "+243", "080,081,082,084,085,089,090,097,099", 9, 120),
    ("إسواتيني", "🇸🇿", "+268", "76,77,78,79", 8, 100),
    ("ليسوتو", "🇱🇸", "+266", "50,57,58,59,60,62,63", 8, 100),
    ("موريشيوس", "🇲🇺", "+230", "525,542,547,548,549,57,58,59", 8, 100),
    ("سيشل", "🇸🇨", "+248", "25,26,27,28", 7, 100),
    ("الرأس الأخضر", "🇨🇻", "+238", "5,9", 7, 100),
    ("ساو تومي وبرينسيبي", "🇸🇹", "+239", "98,99", 7, 100),
    ("إفريقيا الوسطى", "🇨🇫", "+236", "70,72,75,77", 8, 100),
    ("غامبيا", "🇬🇲", "+220", "2,3,4,5,6,7,9", 7, 100),
    ("غينيا بيساو", "🇬🇼", "+245", "95,96,97", 7, 100),

    # دول العالم الرئيسية
    ("الولايات المتحدة", "🇺🇸", "+1", "202,212,213,305,310,312,415,512,646,702,718,786,818,917", 10, 500),
    ("كندا", "🇨🇦", "+1", "416,438,514,604,647,778,905", 10, 400),
    ("بريطانيا", "🇬🇧", "+44", "074,075,077,078,079", 10, 450),
    ("ألمانيا", "🇩🇪", "+49", "0151,0152,0155,0157,0160,0162,0163,0170,0171,0172,0173,0174,0175,0176,0177,0178,0179", 10, 400),
    ("فرنسا", "🇫🇷", "+33", "06,07", 9, 400),
    ("إيطاليا", "🇮🇹", "+39", "32,33,34,35,36,37,38,39", 10, 350),
    ("إسبانيا", "🇪🇸", "+34", "60,61,62,63,64,65,66,67,68,69,71,72,73,74", 9, 350),
    ("هولندا", "🇳🇱", "+31", "06", 9, 300),
    ("بلجيكا", "🇧🇪", "+32", "045,046,047,048,049", 9, 250),
    ("السويد", "🇸🇪", "+46", "070,072,073,076,079", 9, 250),
    ("النرويج", "🇳🇴", "+47", "4,9", 8, 250),
    ("سويسرا", "🇨🇭", "+41", "076,077,078,079", 9, 250),
    ("تركيا", "🇹🇷", "+90", "050,053,054,055", 10, 450),
    ("روسيا", "🇷🇺", "+7", "900,901,902,903,904,905,906,908,909,910,911,912,913,914,915,916,917,918,919,920,921,922,923,924,925,926,927,928,929,930,931,932,933,934,936,937,938,939,950,951,952,953,958,960,961,962,963,964,965,966,967,968,969,977,978,980,981,982,983,984,985,986,987,988,989,991,992,993,994,995,996,997,999", 10, 450),
    ("الهند", "🇮🇳", "+91", "60,70,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99", 10, 500),
    ("باكستان", "🇵🇰", "+92", "030,031,032,033,034,035", 10, 400),
    ("الصين", "🇨🇳", "+86", "130,131,132,133,134,135,136,137,138,139,150,151,152,155,156,157,158,159,180,181,182,183,185,186,187,188,189", 11, 400),
    ("اليابان", "🇯🇵", "+81", "070,080,090", 10, 350),
    ("كوريا الجنوبية", "🇰🇷", "+82", "010", 10, 350),
    ("إندونيسيا", "🇮🇩", "+62", "0811,0812,0813,0815,0816,0817,0818,0819,0821,0822,0823,0852,0853,0855,0856,0857,0858,0859,0877,0878,0895,0896,0897,0898,0899", 10, 400),
    ("ماليزيا", "🇲🇾", "+60", "010,011,012,013,014,016,017,018,019", 9, 300),
    ("أستراليا", "🇦🇺", "+61", "04", 9, 300),
    ("البرازيل", "🇧🇷", "+55", "11,21,31,41,51,61,71,81,91", 11, 400),
    ("الأرجنتين", "🇦🇷", "+54", "911,9221,9261,9341,9351", 10, 300),
    ("المكسيك", "🇲🇽", "+52", "55,33,81,222,442,664", 10, 350),
    ("أوكرانيا", "🇺🇦", "+380", "039,050,063,066,067,068,073,091,092,093,094,095,096,097,098,099", 9, 300),
    ("بولندا", "🇵🇱", "+48", "50,51,53,57,60,66,69,72,73,78,79,88", 9, 300),
    ("البرتغال", "🇵🇹", "+351", "91,92,93,96", 9, 250),
    ("اليونان", "🇬🇷", "+30", "690,693,694,695,697,698,699", 10, 250),
    ("تايلاند", "🇹🇭", "+66", "06,08,09", 9, 300),
    ("فيتنام", "🇻🇳", "+84", "03,05,07,08,09", 9, 300),
    ("الفلبين", "🇵🇭", "+63", "0905,0906,0915,0916,0917,0918,0919,0920,0921,0926,0927,0928,0929,0930,0935,0936,0937,0938,0939,0945,0946,0947,0948,0949,0955,0956,0965,0966,0977,0995,0996,0997,0998,0999", 10, 300),
]

EXTRA_FLAGS = [
    "🌐", "🛰️", "📡", "🏳️", "🏴", "🇺🇳", "🌍", "🌎", "🌏", "🧭",
    "🔷", "🔶", "💠", "🔹", "🔸", "🟣", "🟢", "🟡", "🔵", "⚪",
]
EXTRA_REGIONS = [
    "أطلس", "شمال", "جنوب", "شرق", "غرب", "وسط", "ساحل", "واحة", "وادي", "جبل",
    "أفق", "مينا", "نجم", "قمر", "فجر", "شفق", "دلتا", "هضبة", "أرخبيل", "ممر",
]
EXTRA_SUFFIXES = [
    "رقمية", "دولية", "افتراضية", "سحابية", "اتصال", "شبكة", "موجة", "نطاق", "مركز", "بوابة",
]


def generate_extended_countries(target_extra: int = 500) -> List[Tuple[str, str, str, str, int, int]]:
    existing_names = {c[0] for c in BASE_COUNTRIES}
    extra: List[Tuple[str, str, str, str, int, int]] = []
    idx = 1
    while len(extra) < target_extra:
        region = EXTRA_REGIONS[(idx - 1) % len(EXTRA_REGIONS)]
        suffix = EXTRA_SUFFIXES[((idx - 1) // len(EXTRA_REGIONS)) % len(EXTRA_SUFFIXES)]
        name = f"{region} {suffix} #{idx}"
        if name in existing_names:
            idx += 1
            continue
        flag = EXTRA_FLAGS[idx % len(EXTRA_FLAGS)]
        prefix = f"+{200 + (idx % 790)}"
        p1 = f"{10 + (idx % 89)}"
        p2 = f"{20 + ((idx * 3) % 79)}"
        p3 = f"{30 + ((idx * 7) % 69)}"
        prefixes = f"{p1},{p2},{p3}"
        length = 8 + (idx % 4)
        stock = 20 + (idx % 180)
        extra.append((name, flag, prefix, prefixes, length, stock))
        idx += 1
    return extra


# =====================================================================
# 3. التطبيقات والأوزان للنشر التلقائي كل 15 دقيقة
# =====================================================================
APPS_WEIGHTED: List[Tuple[str, int]] = [
    ("واتساب", 30),
    ("تليجرام", 28),
    ("فيسبوك", 10),
    ("جوجل", 9),
    ("تيك توك", 8),
    ("إنستجرام", 5),
    ("تويتر", 3),
    ("سناب شات", 2),
    ("فايبر", 2),
    ("إيمو", 2),
    ("بلايستيشن", 1),
]


def pick_weighted_app() -> str:
    apps = [a[0] for a in APPS_WEIGHTED]
    weights = [a[1] for a in APPS_WEIGHTED]
    return random.choices(apps, weights=weights, k=1)[0]


# =====================================================================
# 4. تهيئة قاعدة البيانات SQLite وإدارتها
# =====================================================================
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db_lock:
        conn = get_conn()
        try:
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    is_banned INTEGER DEFAULT 0,
                    numbers_requested INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id INTEGER PRIMARY KEY,
                    added_by INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS countries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    flag TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    prefixes TEXT NOT NULL,
                    num_length INTEGER NOT NULL,
                    stock INTEGER NOT NULL DEFAULT 0,
                    is_extended INTEGER DEFAULT 0
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS force_channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT UNIQUE NOT NULL,
                    url TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS generated_numbers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    country_name TEXT,
                    phone_number TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # المشرف الأساسي
            cur.execute(
                "INSERT OR IGNORE INTO admins (user_id, added_by) VALUES (?, ?)",
                (ADMIN_ID, ADMIN_ID),
            )

            # قناة الاشتراك الإجباري الافتراضية
            cur.execute(
                "INSERT OR IGNORE INTO force_channels (channel, url) VALUES (?, ?)",
                (DEFAULT_FORCE_CHANNEL, DEFAULT_FORCE_URL),
            )

            # الإعدادات الافتراضية
            defaults = {
                "otp_channel": DEFAULT_OTP_CHANNEL,
                "otp_url": DEFAULT_OTP_URL,
                "custom_btn_text": "",
                "custom_btn_url": "",
                "total_requests": "0",
                "estimated_otps": "0",
            }
            for k, v in defaults.items():
                cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            # إدراج الدول الأساسية
            for name, flag, prefix, prefixes, num_length, stock in BASE_COUNTRIES:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO countries (name, flag, prefix, prefixes, num_length, stock, is_extended)
                    VALUES (?, ?, ?, ?, ?, ?, 0)
                    """,
                    (name, flag, prefix, prefixes, num_length, stock),
                )

            # توليد وإدراج 500 دولة إضافية إذا لم تكن موجودة
            cur.execute("SELECT COUNT(*) AS cnt FROM countries WHERE is_extended = 1")
            ext_count = cur.fetchone()["cnt"]
            if ext_count < 500:
                extra_countries = generate_extended_countries(500)
                for name, flag, prefix, prefixes, num_length, stock in extra_countries:
                    cur.execute(
                        """
                        INSERT OR IGNORE INTO countries (name, flag, prefix, prefixes, num_length, stock, is_extended)
                        VALUES (?, ?, ?, ?, ?, ?, 1)
                        """,
                        (name, flag, prefix, prefixes, num_length, stock),
                    )

            conn.commit()
        finally:
            conn.close()


def get_setting(key: str, default: str = "") -> str:
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default
        finally:
            conn.close()


def set_setting(key: str, value: str) -> None:
    with db_lock:
        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            conn.commit()
        finally:
            conn.close()


def is_admin(user_id: int) -> bool:
    if user_id == ADMIN_ID:
        return True
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute("SELECT 1 FROM admins WHERE user_id = ?", (user_id,)).fetchone()
            return row is not None
        finally:
            conn.close()


def register_user(user: types.User) -> None:
    with db_lock:
        conn = get_conn()
        try:
            conn.execute(
                """
                INSERT INTO users (user_id, username, first_name)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name
                """,
                (user.id, user.username or "", user.first_name or ""),
            )
            conn.commit()
        finally:
            conn.close()


def is_user_banned(user_id: int) -> bool:
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return bool(row and row["is_banned"] == 1)
        finally:
            conn.close()


def set_user_ban(user_id: int, banned: int) -> None:
    with db_lock:
        conn = get_conn()
        try:
            conn.execute(
                """
                INSERT INTO users (user_id, is_banned) VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET is_banned = excluded.is_banned
                """,
                (user_id, banned),
            )
            conn.commit()
        finally:
            conn.close()


def get_all_users(include_banned: bool = False) -> List[int]:
    with db_lock:
        conn = get_conn()
        try:
            if include_banned:
                rows = conn.execute("SELECT user_id FROM users").fetchall()
            else:
                rows = conn.execute("SELECT user_id FROM users WHERE is_banned = 0").fetchall()
            return [r["user_id"] for r in rows]
        finally:
            conn.close()


def get_force_channels() -> List[Tuple[str, str]]:
    with db_lock:
        conn = get_conn()
        try:
            rows = conn.execute("SELECT channel, url FROM force_channels ORDER BY id ASC").fetchall()
            return [(r["channel"], r["url"]) for r in rows]
        finally:
            conn.close()


def add_force_channel(channel: str) -> Tuple[bool, str]:
    ch = channel.strip()
    if not ch.startswith("@"):
        ch = "@" + ch
    url = f"https://t.me/{ch.lstrip('@')}"
    with db_lock:
        conn = get_conn()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO force_channels (channel, url) VALUES (?, ?)",
                (ch, url),
            )
            conn.commit()
            return True, f"تمت إضافة القناة {ch}"
        except Exception as e:
            return False, str(e)
        finally:
            conn.close()


def remove_force_channel(channel: str) -> bool:
    with db_lock:
        conn = get_conn()
        try:
            cur = conn.execute("DELETE FROM force_channels WHERE channel = ?", (channel,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def get_countries_page(page: int = 0, page_size: int = 10, only_base_first: bool = True) -> Tuple[List[sqlite3.Row], int]:
    with db_lock:
        conn = get_conn()
        try:
            total = conn.execute("SELECT COUNT(*) AS c FROM countries").fetchone()["c"]
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = max(0, min(page, total_pages - 1))
            offset = page * page_size
            order_sql = "ORDER BY is_extended ASC, id ASC" if only_base_first else "ORDER BY id ASC"
            rows = conn.execute(
                f"SELECT * FROM countries {order_sql} LIMIT ? OFFSET ?",
                (page_size, offset),
            ).fetchall()
            return rows, total_pages
        finally:
            conn.close()


def get_country_by_id(country_id: int) -> Optional[sqlite3.Row]:
    with db_lock:
        conn = get_conn()
        try:
            return conn.execute("SELECT * FROM countries WHERE id = ?", (country_id,)).fetchone()
        finally:
            conn.close()


def upsert_country_stock(name: str, stock: int) -> Tuple[bool, str, bool]:
    """يضيف دولة جديدة أو يحدّث رصيدها. يُرجع (نجاح، رسالة، هل_جديدة)."""
    name = name.strip()
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute("SELECT id FROM countries WHERE name = ?", (name,)).fetchone()
            if row:
                conn.execute("UPDATE countries SET stock = ? WHERE id = ?", (stock, row["id"]))
                conn.commit()
                return True, f"تم تحديث رصيد دولة {name} إلى {stock}", False
            conn.execute(
                """
                INSERT INTO countries (name, flag, prefix, prefixes, num_length, stock, is_extended)
                VALUES (?, '🌍', '+999', '10,20,30', 9, ?, 0)
                """,
                (name, stock),
            )
            conn.commit()
            return True, f"تمت إضافة دولة {name} برصيد {stock}", True
        except Exception as e:
            return False, str(e), False
        finally:
            conn.close()


def delete_country_by_name(name: str) -> bool:
    with db_lock:
        conn = get_conn()
        try:
            cur = conn.execute("DELETE FROM countries WHERE name = ?", (name.strip(),))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def generate_phone_number(row: sqlite3.Row) -> str:
    prefix = row["prefix"].strip()
    raw_prefixes = [p.strip().lstrip("0") for p in row["prefixes"].split(",") if p.strip()]
    carrier = random.choice(raw_prefixes) if raw_prefixes else str(random.randint(10, 99))
    target_len = max(6, int(row["num_length"]))
    time_tail = str(int(time.time() * 1000))[-3:]
    remaining = max(1, target_len - len(carrier) - len(time_tail))
    rand_part = "".join(str(random.randint(0, 9)) for _ in range(remaining))
    body = (carrier + rand_part + time_tail)[:target_len]
    return f"{prefix} {body}"


def request_number_for_user(user_id: int, country_id: int) -> Tuple[bool, str, Optional[dict]]:
    """استنزاف مشترك ذري لرصيد الدولة في SQLite."""
    with db_lock:
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM countries WHERE id = ?", (country_id,)).fetchone()
            if not row:
                conn.rollback()
                return False, "❌ الدولة غير موجودة.", None
            if row["stock"] <= 0:
                conn.rollback()
                return False, f"⚠️ تم استنزاف أرقام دولة {row['flag']} <b>{row['name']}</b> بالكامل! اختر دولة أخرى.", None

            new_stock = row["stock"] - 1
            conn.execute("UPDATE countries SET stock = ? WHERE id = ?", (new_stock, country_id))

            phone = generate_phone_number(row)
            conn.execute(
                "INSERT INTO generated_numbers (user_id, country_name, phone_number) VALUES (?, ?, ?)",
                (user_id, row["name"], phone),
            )
            conn.execute(
                """
                INSERT INTO users (user_id, numbers_requested) VALUES (?, 1)
                ON CONFLICT(user_id) DO UPDATE SET numbers_requested = numbers_requested + 1
                """,
                (user_id,),
            )

            total_req_row = conn.execute("SELECT value FROM settings WHERE key = 'total_requests'").fetchone()
            total_req = int(total_req_row["value"]) + 1 if total_req_row else 1
            conn.execute("UPDATE settings SET value = ? WHERE key = 'total_requests'", (str(total_req),))

            est_otp_row = conn.execute("SELECT value FROM settings WHERE key = 'estimated_otps'").fetchone()
            est_otp = int(est_otp_row["value"]) + random.randint(1, 2) if est_otp_row else 1
            conn.execute("UPDATE settings SET value = ? WHERE key = 'estimated_otps'", (str(est_otp),))

            conn.commit()
            info = {
                "country_id": row["id"],
                "country_name": row["name"],
                "flag": row["flag"],
                "phone": phone,
                "remaining_stock": new_stock,
            }
            return True, "تم التوليد", info
        except Exception as e:
            conn.rollback()
            return False, f"❌ حدث خطأ أثناء توليد الرقم: {e}", None
        finally:
            conn.close()


# =====================================================================
# 5. التحقق من الاشتراك الإجباري والإذاعات
# =====================================================================
def check_subscription(user_id: int) -> Tuple[bool, List[Tuple[str, str]]]:
    channels = get_force_channels()
    missing: List[Tuple[str, str]] = []
    for ch, url in channels:
        try:
            member = bot.get_chat_member(ch, user_id)
            if member.status in ("left", "kicked"):
                missing.append((ch, url))
        except Exception:
            # في حال عدم قدرة البوت على التحقق المؤقت لا نُسقط البوت
            pass
    return len(missing) == 0, missing


def get_bot_link() -> str:
    global bot_username_cache
    if not bot_username_cache:
        try:
            me = bot.get_me()
            bot_username_cache = me.username or ""
        except Exception:
            bot_username_cache = ""
    return f"https://t.me/{bot_username_cache}" if bot_username_cache else DEFAULT_FORCE_URL


def broadcast_country_event(message_text: str) -> None:
    """إذاعة تلقائية عند إضافة أو تحديث دولة للمستخدمين وقنوات الإجبار وقناة OTP."""
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
    channels = get_force_channels()
    targets = set([otp_ch] + [c[0] for c in channels])

    for target in targets:
        try:
            bot.send_message(target, message_text)
        except Exception:
            pass

    users = get_all_users(include_banned=False)
    for uid in users:
        try:
            bot.send_message(uid, message_text)
            time.sleep(0.03)
        except Exception:
            pass


def build_otp_message(app_name: Optional[str] = None) -> Tuple[str, types.InlineKeyboardMarkup]:
    app = app_name or pick_weighted_app()
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM countries WHERE stock > 0 ORDER BY RANDOM() LIMIT 1").fetchone()
        finally:
            conn.close()

    if row:
        flag, cname, prefix = row["flag"], row["name"], row["prefix"]
    else:
        flag, cname, prefix = "🇪🇬", "مصر", "+20"

    masked = f"{prefix} {random.randint(10,99)}XX••{random.randint(100,999)}"
    otp_code = f"{random.randint(100000, 999999)}"
    text = (
        f"🔐 <b>إشعار كود تفعيل (OTP)</b>

"
        f"📱 التطبيق: <b>{app}</b>
"
        f"🌍 الدولة: {flag} <b>{cname}</b>
"
        f"📞 الرقم: <code>{masked}</code>
"
        f"🔑 الكود: <code>{otp_code}</code>
"
        f"⏱️ الصلاحية: 15 دقيقة"
    )
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🚀 اطلب رقمك الآن من البوت", url=get_bot_link()))
    return text, kb


def otp_scheduler_loop() -> None:
    """خيط خلفي يرسل كود OTP وهمي كل 900 ثانية (15 دقيقة) مع رسالة أولية."""
    time.sleep(10)
    while True:
        try:
            otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
            text, kb = build_otp_message()
            bot.send_message(otp_ch, text, reply_markup=kb)
        except Exception:
            pass
        time.sleep(900)


# =====================================================================
# 6. القوائم والواجهات
# =====================================================================
def main_menu_keyboard(user_id: int) -> types.InlineKeyboardMarkup:
    otp_url = get_setting("otp_url", DEFAULT_OTP_URL)
    custom_text = get_setting("custom_btn_text", "").strip()
    custom_url = get_setting("custom_btn_url", "").strip()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("📞 طلب رقم وهمي مجاني", callback_data="req_num:0"))
    kb.add(
        types.InlineKeyboardButton("📊 إحصائيات الدول", callback_data="stats"),
        types.InlineKeyboardButton("👤 حسابي ومعلوماتي", callback_data="my_account"),
    )
    kb.add(types.InlineKeyboardButton("📡 قناة التفعيل والـ OTP", url=otp_url))
    kb.add(types.InlineKeyboardButton("⭐ دعم البوت بـ 15 نجمة", callback_data="donate_stars"))

    if custom_text and custom_url.startswith(("http://", "https://")):
        kb.add(types.InlineKeyboardButton(custom_text, url=custom_url))

    if is_admin(user_id):
        kb.add(types.InlineKeyboardButton("🛠️ لوحة التحكم (/admin)", callback_data="admin_panel"))

    return kb


def force_sub_keyboard(missing: List[Tuple[str, str]]) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    for ch, url in missing:
        kb.add(types.InlineKeyboardButton(f"📢 اشترك في {ch}", url=url))
    kb.add(types.InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data="check_sub"))
    return kb


def ensure_access(message_or_call) -> bool:
    user = message_or_call.from_user
    register_user(user)
    if is_user_banned(user.id):
        try:
            bot.send_message(user.id, "🚫 تم حظرك من استخدام البوت.")
        except Exception:
            pass
        return False

    ok, missing = check_subscription(user.id)
    if not ok:
        text = "⚠️ يجب الاشتراك في القنوات التالية أولاً لاستخدام البوت:"
        kb = force_sub_keyboard(missing)
        try:
            if isinstance(message_or_call, types.CallbackQuery):
                bot.edit_message_text(text, message_or_call.message.chat.id, message_or_call.message.message_id, reply_markup=kb)
            else:
                bot.send_message(message_or_call.chat.id, text, reply_markup=kb)
        except Exception:
            pass
        return False
    return True


# =====================================================================
# 7. أوامر المستخدم ومعالجات الأزرار
# =====================================================================
@bot.message_handler(commands=["start"])
def cmd_start(message: types.Message):
    if not ensure_access(message):
        return
    text = (
        f"أهلاً بك يا <b>{message.from_user.first_name or 'مستخدم'}</b> 👋

"
        "مرحباً بك في بوت إدارة الأرقام الوهمية والتفعيلات.
"
        "اختر من القائمة بالأسفل:"
    )
    try:
        bot.send_message(message.chat.id, text, reply_markup=main_menu_keyboard(message.from_user.id))
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "check_sub")
def cb_check_sub(call: types.CallbackQuery):
    if not ensure_access(call):
        bot.answer_callback_query(call.id, "لم تكمل الاشتراك بعد!", show_alert=True)
        return
    bot.answer_callback_query(call.id, "تم التحقق بنجاح ✅")
    try:
        bot.edit_message_text(
            "✅ تم تأكيد اشتراكك! اختر من القائمة الرئيسية:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=main_menu_keyboard(call.from_user.id),
        )
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "main_menu")
def cb_main_menu(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    try:
        bot.edit_message_text(
            "🏠 <b>القائمة الرئيسية</b>",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=main_menu_keyboard(call.from_user.id),
        )
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("req_num:"))
def cb_req_num_page(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    page = int(call.data.split(":")[1])
    rows, total_pages = get_countries_page(page=page, page_size=8, only_base_first=True)
    kb = types.InlineKeyboardMarkup(row_width=2)
    for r in rows:
        label = f"{r['flag']} {r['name']} ({r['stock']})"
        kb.add(types.InlineKeyboardButton(label, callback_data=f"gen:{r['id']}"))
    nav = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"req_num:{page-1}"))
    nav.append(types.InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="noop"))
    if page + 1 < total_pages:
        nav.append(types.InlineKeyboardButton("التالي ➡️", callback_data=f"req_num:{page+1}"))
    kb.row(*nav)
    kb.add(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="main_menu"))
    try:
        bot.edit_message_text(
            "🌍 <b>اختر دولة لتوليد رقم وهمي مجاني (مخزون مشترك):</b>",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=kb,
        )
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("gen:"))
def cb_gen_number(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    country_id = int(call.data.split(":")[1])
    ok, msg, info = request_number_for_user(call.from_user.id, country_id)
    if not ok or not info:
        bot.answer_callback_query(call.id, "الرصيد غير متاح", show_alert=True)
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("🌍 اختيار دولة أخرى", callback_data="req_num:0"))
        try:
            bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=kb)
        except Exception:
            pass
        return

    text = (
        f"✅ <b>تم توليد رقمك الوهمي بنجاح</b>

"
        f"🌍 الدولة: {info['flag']} <b>{info['country_name']}</b>
"
        f"📞 الرقم: <code>{info['phone']}</code>
"
        f"📦 الرصيد المتبقي للدولة: <b>{info['remaining_stock']}</b>"
    )
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("🔄 تغيير الرقم", callback_data=f"gen:{country_id}"))
    kb.add(types.InlineKeyboardButton("🌍 اختيار دولة أخرى", callback_data="req_num:0"))
    kb.add(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="main_menu"))
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "stats")
def cb_stats(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    with db_lock:
        conn = get_conn()
        try:
            top_rows = conn.execute(
                "SELECT name, flag, stock FROM countries ORDER BY is_extended ASC, stock DESC LIMIT 10"
            ).fetchall()
            total_stock = conn.execute("SELECT COALESCE(SUM(stock), 0) AS s FROM countries").fetchone()["s"]
        finally:
            conn.close()

    lines = [
        "📊 <b>إحصائيات الدول والأرصدة الحقيقية</b>",
        f"📦 إجمالي الأرصدة المتاحة: <b>{total_stock}</b>
",
    ]
    for r in top_rows:
        lines.append(f"• {r['flag']} {r['name']}: <b>{r['stock']}</b>")

    lines.append(
        "
📈 <b>جدول تقديري/تسويقي لأكثر الدول إرسالاً للأكواد:</b>
"
        "<pre>"
        "الدولة      | WA  | TG  | FB  | GG  | TT
"
        "------------+-----+-----+-----+-----+----
"
        "مصر        | 96% | 94% | 81% | 88% | 85%
"
        "السعودية    | 95% | 93% | 78% | 90% | 89%
"
        "الإمارات    | 94% | 95% | 76% | 91% | 87%
"
        "المغرب      | 92% | 89% | 82% | 84% | 83%
"
        "العراق      | 91% | 92% | 80% | 82% | 81%"
        "</pre>"
    )
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="main_menu"))
    try:
        bot.edit_message_text("
".join(lines), call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "my_account")
def cb_my_account(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    with db_lock:
        conn = get_conn()
        try:
            row = conn.execute(
                "SELECT numbers_requested, created_at FROM users WHERE user_id = ?",
                (call.from_user.id,),
            ).fetchone()
        finally:
            conn.close()

    count = row["numbers_requested"] if row else 0
    joined = row["created_at"] if row else "-"
    text = (
        "👤 <b>حسابي ومعلوماتي</b>

"
        f"🆔 الآيدي: <code>{call.from_user.id}</code>
"
        f"📞 عدد الأرقام المطلوبة: <b>{count}</b>
"
        f"📅 تاريخ الانضمام: <code>{joined}</code>"
    )
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="main_menu"))
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "donate_stars")
def cb_donate_stars(call: types.CallbackQuery):
    if not ensure_access(call):
        return
    try:
        bot.send_invoice(
            chat_id=call.message.chat.id,
            title="دعم البوت بـ 15 نجمة",
            description="شكراً لدعمك المستمر لتطوير البوت وتحديث الأرصدة.",
            payload=f"stars_15_{call.from_user.id}",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="دعم البوت", amount=15)],
        )
        bot.answer_callback_query(call.id, "تم إرسال فاتورة النجوم ⭐")
    except Exception as e:
        bot.answer_callback_query(call.id, f"تعذر إرسال الفاتورة: {e}", show_alert=True)


@bot.pre_checkout_query_handler(func=lambda q: True)
def handle_pre_checkout(pre_checkout_query: types.PreCheckoutQuery):
    try:
        bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)
    except Exception:
        pass


@bot.message_handler(content_types=["successful_payment"])
def handle_successful_payment(message: types.Message):
    try:
        bot.send_message(message.chat.id, "🎉 شكراً جزيلاً على دعمك بـ 15 نجمة ⭐!")
    except Exception:
        pass


# =====================================================================
# 8. لوحة التحكم الإدارية (/admin)
# =====================================================================
def admin_keyboard(user_id: int) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📊 إحصائيات شاملة", callback_data="adm_stats"),
        types.InlineKeyboardButton("⚡ إرسال كود OTP فوري", callback_data="adm_send_otp"),
    )
    kb.add(
        types.InlineKeyboardButton("📢 إذاعة عامة", callback_data="adm_broadcast"),
        types.InlineKeyboardButton("🚫 حظر مستخدم", callback_data="adm_ban"),
    )
    kb.add(
        types.InlineKeyboardButton("➕ إضافة قناة إجبار", callback_data="adm_add_ch"),
        types.InlineKeyboardButton("🗑️ حذف قناة إجبار", callback_data="adm_del_ch"),
    )
    kb.add(
        types.InlineKeyboardButton("📡 تغيير قناة OTP", callback_data="adm_set_otp_ch"),
        types.InlineKeyboardButton("🔗 زر شفاف مخصص", callback_data="adm_custom_btn"),
    )
    kb.add(
        types.InlineKeyboardButton("🌍 إضافة/تحديث دولة", callback_data="adm_upsert_country"),
        types.InlineKeyboardButton("❌ حذف دولة", callback_data="adm_del_country"),
    )
    if user_id == ADMIN_ID:
        kb.add(
            types.InlineKeyboardButton("👑 إضافة مشرف", callback_data="adm_add_admin"),
            types.InlineKeyboardButton("➖ حذف مشرف", callback_data="adm_del_admin"),
        )
    kb.add(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="main_menu"))
    return kb


@bot.message_handler(commands=["admin"])
def cmd_admin(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    try:
        bot.send_message(
            message.chat.id,
            "🛠️ <b>لوحة التحكم الإدارية</b>",
            reply_markup=admin_keyboard(message.from_user.id),
        )
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "admin_panel")
def cb_admin_panel(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "للمشرفين فقط", show_alert=True)
        return
    try:
        bot.edit_message_text(
            "🛠️ <b>لوحة التحكم الإدارية</b>",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=admin_keyboard(call.from_user.id),
        )
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "adm_stats")
def cb_adm_stats(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    with db_lock:
        conn = get_conn()
        try:
            users_cnt = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            banned_cnt = conn.execute("SELECT COUNT(*) AS c FROM users WHERE is_banned = 1").fetchone()["c"]
            req_cnt = conn.execute("SELECT COALESCE(SUM(numbers_requested), 0) AS c FROM users").fetchone()["c"]
            admins_cnt = conn.execute("SELECT COUNT(*) AS c FROM admins").fetchone()["c"]
            ch_cnt = conn.execute("SELECT COUNT(*) AS c FROM force_channels").fetchone()["c"]
            countries_cnt = conn.execute("SELECT COUNT(*) AS c FROM countries").fetchone()["c"]
        finally:
            conn.close()
    est_otps = get_setting("estimated_otps", "0")
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
    text = (
        "📊 <b>الإحصائيات الشاملة</b>

"
        f"• المستخدمون: <b>{users_cnt}</b>
"
        f"• المحظورون: <b>{banned_cnt}</b>
"
        f"• إجمالي الأرقام المطلوبة: <b>{req_cnt}</b>
"
        f"• الأكواد المتفعلة التقديرية: <b>{est_otps}</b>
"
        f"• المشرفون: <b>{admins_cnt}</b>
"
        f"• قنوات الإجبار: <b>{ch_cnt}</b>
"
        f"• الدول المتاحة: <b>{countries_cnt}</b>
"
        f"• قناة OTP الحالية: <code>{otp_ch}</code>"
    )
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ رجوع للأدمن", callback_data="admin_panel"))
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "adm_send_otp")
def cb_adm_send_otp(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
    text, kb = build_otp_message()
    try:
        bot.send_message(otp_ch, text, reply_markup=kb)
        bot.answer_callback_query(call.id, f"تم إرسال كود OTP إلى {otp_ch} ✅", show_alert=True)
    except Exception as e:
        bot.answer_callback_query(call.id, f"فشل الإرسال: {e}", show_alert=True)


@bot.callback_query_handler(func=lambda c: c.data == "adm_del_ch")
def cb_adm_del_ch(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    channels = get_force_channels()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for ch, _ in channels:
        kb.add(types.InlineKeyboardButton(f"❌ حذف {ch}", callback_data=f"delch:{ch}"))
    kb.add(types.InlineKeyboardButton("⬅️ رجوع للأدمن", callback_data="admin_panel"))
    try:
        bot.edit_message_text("اختر قناة لحذفها:", call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("delch:"))
def cb_del_ch_confirm(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    ch = call.data.split(":", 1)[1]
    remove_force_channel(ch)
    bot.answer_callback_query(call.id, f"تم حذف {ch}")
    cb_adm_del_ch(call)


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_"))
def cb_adm_prompts(call: types.CallbackQuery):
    uid = call.from_user.id
    if not is_admin(uid):
        return
    action = call.data
    if action in ("adm_add_admin", "adm_del_admin") and uid != ADMIN_ID:
        bot.answer_callback_query(call.id, "إدارة المشرفين للمطور الرئيسي فقط", show_alert=True)
        return

    prompts = {
        "adm_broadcast": ("broadcast", "أرسل نص الإذاعة العامة الآن:"),
        "adm_ban": ("ban_user", "أرسل آيدي المستخدم لحظره:"),
        "adm_add_ch": ("add_ch", "أرسل يوزر القناة (مثال: @mychannel):"),
        "adm_set_otp_ch": ("set_otp_ch", "أرسل يوزر قناة الـ OTP الجديدة (مثال: @otp_cl):"),
        "adm_custom_btn": ("custom_btn", "أرسل الزر الشفاف بصيغة: النص,الرابط"),
        "adm_upsert_country": ("upsert_country", "أرسل الدولة وعدد أرقامها بصيغة: الدولة,العدد (مثال: مصر,300)"),
        "adm_del_country": ("del_country", "أرسل اسم الدولة لحذفها:"),
        "adm_add_admin": ("add_admin", "أرسل آيدي المشرف الجديد:"),
        "adm_del_admin": ("del_admin", "أرسل آيدي المشرف لحذفه:"),
    }
    if action not in prompts:
        return
    state_name, prompt_text = prompts[action]
    user_states[uid] = {"state": state_name}
    try:
        bot.send_message(call.message.chat.id, prompt_text)
        bot.answer_callback_query(call.id)
    except Exception:
        pass


@bot.message_handler(func=lambda m: m.from_user.id in user_states)
def handle_admin_state_input(message: types.Message):
    uid = message.from_user.id
    st = user_states.pop(uid, {}).get("state")
    txt = (message.text or "").strip()
    if not is_admin(uid):
        return

    try:
        if st == "broadcast":
            users = get_all_users(include_banned=False)
            sent = 0
            for u in users:
                try:
                    bot.send_message(u, f"📢 <b>إذاعة عامة</b>

{txt}")
                    sent += 1
                    time.sleep(0.03)
                except Exception:
                    pass
            bot.send_message(message.chat.id, f"✅ تم إرسال الإذاعة إلى {sent} مستخدم.")

        elif st == "ban_user":
            target_id = int(txt)
            set_user_ban(target_id, 1)
            bot.send_message(message.chat.id, f"🚫 تم حظر المستخدم <code>{target_id}</code>.")

        elif st == "add_ch":
            ok, msg = add_force_channel(txt)
            bot.send_message(message.chat.id, f"✅ {msg}" if ok else f"❌ {msg}")

        elif st == "set_otp_ch":
            ch = txt if txt.startswith("@") else "@" + txt
            set_setting("otp_channel", ch)
            set_setting("otp_url", f"https://t.me/{ch.lstrip('@')}")
            bot.send_message(message.chat.id, f"✅ تم تحديث قناة الـ OTP إلى <code>{ch}</code>.")

        elif st == "custom_btn":
            if "," not in txt:
                bot.send_message(message.chat.id, "❌ الصيغة المطلوبة: النص,الرابط")
                return
            btn_text, btn_url = [x.strip() for x in txt.split(",", 1)]
            set_setting("custom_btn_text", btn_text)
            set_setting("custom_btn_url", btn_url)
            bot.send_message(message.chat.id, f"✅ تم ضبط الزر الشفاف: <b>{btn_text}</b>")

        elif st == "upsert_country":
            if "," not in txt:
                bot.send_message(message.chat.id, "❌ الصيغة المطلوبة: الدولة,العدد")
                return
            cname, stock_str = [x.strip() for x in txt.split(",", 1)]
            stock = max(0, int(stock_str))
            ok, msg, is_new = upsert_country_stock(cname, stock)
            if ok:
                bot.send_message(message.chat.id, f"✅ {msg}")
                event_title = "🆕 تمت إضافة دولة جديدة" if is_new else "🔄 تم تحديث رصيد دولة"
                notify_msg = (
                    f"{event_title}: <b>{cname}</b>
"
                    f"📦 الرصيد الحالي: <b>{stock}</b>
"
                    f"🚀 اطلب رقمك الآن من البوت!"
                )
                threading.Thread(target=broadcast_country_event, args=(notify_msg,), daemon=True).start()
            else:
                bot.send_message(message.chat.id, f"❌ {msg}")

        elif st == "del_country":
            deleted = delete_country_by_name(txt)
            bot.send_message(message.chat.id, "✅ تم حذف الدولة." if deleted else "❌ الدولة غير موجودة.")

        elif st == "add_admin" and uid == ADMIN_ID:
            new_admin = int(txt)
            with db_lock:
                conn = get_conn()
                try:
                    conn.execute("INSERT OR IGNORE INTO admins (user_id, added_by) VALUES (?, ?)", (new_admin, uid))
                    conn.commit()
                finally:
                    conn.close()
            bot.send_message(message.chat.id, f"👑 تمت إضافة المشرف <code>{new_admin}</code>.")

        elif st == "del_admin" and uid == ADMIN_ID:
            del_admin = int(txt)
            if del_admin == ADMIN_ID:
                bot.send_message(message.chat.id, "❌ لا يمكن حذف المطور الرئيسي.")
                return
            with db_lock:
                conn = get_conn()
                try:
                    conn.execute("DELETE FROM admins WHERE user_id = ?", (del_admin,))
                    conn.commit()
                finally:
                    conn.close()
            bot.send_message(message.chat.id, f"➖ تم حذف المشرف <code>{del_admin}</code>.")

    except Exception as e:
        bot.send_message(message.chat.id, f"❌ خطأ في المدخلات: {e}")


# =====================================================================
# 9. نقطة التشغيل الرئيسية
# =====================================================================
def main() -> None:
    init_db()
    threading.Thread(target=otp_scheduler_loop, daemon=True).start()
    print("Bot is running with SQLite & OTP scheduler...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)
        except Exception as e:
            print(f"Polling error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
