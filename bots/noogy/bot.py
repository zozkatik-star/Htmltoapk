import os
import re
import time
import json
import random
import sqlite3
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

import telebot
from telebot import types

# =========================================================
# 1. البيانات والإعدادات الأساسية
# =========================================================
BOT_TOKEN = os.getenv("BOT_TOKEN", "9201436075:AAHDhoN9tCge8_WfZmBUoSR1SZABWlCn90E")
ADMIN_ID = int(os.getenv("ADMIN_ID", "9082930529"))

DEFAULT_FORCE_CHANNEL = os.getenv("DEFAULT_FORCE_CHANNEL", "@codeline1")
DEFAULT_FORCE_CHANNEL_URL = os.getenv("DEFAULT_FORCE_CHANNEL_URL", "https://t.me/codeline1")

DEFAULT_OTP_CHANNEL = os.getenv("DEFAULT_OTP_CHANNEL", "@otp_cl")
DEFAULT_OTP_CHANNEL_URL = os.getenv("DEFAULT_OTP_CHANNEL_URL", "https://t.me/otp_cl")

DB_PATH = os.getenv("DB_PATH", "bot_database.db")

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# ذاكرة مؤقتة لحالات الأدمن والمستخدمين أثناء التوليد
ADMIN_STATES: Dict[int, Dict[str, Any]] = {}
USER_ACTIVE_NUMBERS: Dict[int, Dict[str, Any]] = {}
DB_LOCK = threading.Lock()

# التطبيقات وأوزانها (أفضلية أعلى لواتساب وتليجرام)
APPS_WEIGHTED: List[Tuple[str, int]] = [
    ("واتساب (WhatsApp)", 30),
    ("تليجرام (Telegram)", 28),
    ("فيسبوك (Facebook)", 8),
    ("جوجل (Google)", 7),
    ("تيك توك (TikTok)", 7),
    ("إنستجرام (Instagram)", 5),
    ("تويتر / X", 4),
    ("سناب شات (Snapchat)", 3),
    ("فايبر (Viber)", 2),
    ("إيمو (IMO)", 2),
    ("بلايستيشن (PlayStation)", 2),
]

# =========================================================
# 2. قاعدة بيانات الدول الأساسية + توليد 500 دولة إضافية
# =========================================================
BASE_COUNTRIES: List[Dict[str, Any]] = [
    # الدول العربية
    {"name": "مصر", "flag": "🇪🇬", "prefix": "+20", "carriers": ["010", "011", "012", "015"], "length": 10, "stock": 120},
    {"name": "السعودية", "flag": "🇸🇦", "prefix": "+966", "carriers": ["050", "053", "054", "055", "056", "057", "058", "059"], "length": 9, "stock": 110},
    {"name": "الإمارات", "flag": "🇦🇪", "prefix": "+971", "carriers": ["050", "052", "054", "055", "056", "058"], "length": 9, "stock": 95},
    {"name": "العراق", "flag": "🇮🇶", "prefix": "+964", "carriers": ["077", "078", "075"], "length": 10, "stock": 90},
    {"name": "الأردن", "flag": "🇯🇴", "prefix": "+962", "carriers": ["077", "078", "079"], "length": 9, "stock": 80},
    {"name": "الكويت", "flag": "🇰🇼", "prefix": "+965", "carriers": ["5", "6", "9"], "length": 8, "stock": 75},
    {"name": "قطر", "flag": "🇶🇦", "prefix": "+974", "carriers": ["33", "55", "66", "77"], "length": 8, "stock": 70},
    {"name": "البحرين", "flag": "🇧🇭", "prefix": "+973", "carriers": ["32", "33", "36", "39"], "length": 8, "stock": 65},
    {"name": "عمان", "flag": "🇴🇲", "prefix": "+968", "carriers": ["91", "92", "94", "95", "96", "97", "99"], "length": 8, "stock": 65},
    {"name": "لبنان", "flag": "🇱🇧", "prefix": "+961", "carriers": ["03", "70", "71", "76", "78", "79", "81"], "length": 8, "stock": 60},
    {"name": "سوريا", "flag": "🇸🇾", "prefix": "+963", "carriers": ["093", "094", "095", "096", "098", "099"], "length": 9, "stock": 60},
    {"name": "فلسطين", "flag": "🇵🇸", "prefix": "+970", "carriers": ["056", "059"], "length": 9, "stock": 55},
    {"name": "اليمن", "flag": "🇾🇪", "prefix": "+967", "carriers": ["70", "71", "73", "77", "78"], "length": 9, "stock": 55},
    {"name": "الجزائر", "flag": "🇩🇿", "prefix": "+213", "carriers": ["05", "06", "07"], "length": 9, "stock": 85},
    {"name": "المغرب", "flag": "🇲🇦", "prefix": "+212", "carriers": ["06", "07"], "length": 9, "stock": 85},
    {"name": "تونس", "flag": "🇹🇳", "prefix": "+216", "carriers": ["2", "5", "9"], "length": 8, "stock": 75},
    {"name": "ليبيا", "flag": "🇱🇾", "prefix": "+218", "carriers": ["091", "092", "093", "094"], "length": 9, "stock": 60},
    {"name": "السودان", "flag": "🇸🇩", "prefix": "+249", "carriers": ["09", "01"], "length": 9, "stock": 50},
    {"name": "موريتانيا", "flag": "🇲🇷", "prefix": "+222", "carriers": ["2", "3", "4"], "length": 8, "stock": 45},
    {"name": "الصومال", "flag": "🇸🇴", "prefix": "+252", "carriers": ["61", "63", "68", "77", "90"], "length": 8, "stock": 45},
    {"name": "جيبوتي", "flag": "🇩🇯", "prefix": "+253", "carriers": ["77"], "length": 8, "stock": 40},
    {"name": "جزر القمر", "flag": "🇰🇲", "prefix": "+269", "carriers": ["3", "4"], "length": 7, "stock": 40},

    # بقية الدول الإفريقية
    {"name": "نيجيريا", "flag": "🇳🇬", "prefix": "+234", "carriers": ["070", "080", "081", "090", "091"], "length": 10, "stock": 90},
    {"name": "جنوب إفريقيا", "flag": "🇿🇦", "prefix": "+27", "carriers": ["060", "071", "072", "073", "074", "081", "082", "083", "084"], "length": 9, "stock": 80},
    {"name": "كينيا", "flag": "🇰🇪", "prefix": "+254", "carriers": ["070", "071", "072", "074", "079", "011"], "length": 9, "stock": 75},
    {"name": "إثيوبيا", "flag": "🇪🇹", "prefix": "+251", "carriers": ["09", "07"], "length": 9, "stock": 65},
    {"name": "غانا", "flag": "🇬🇭", "prefix": "+233", "carriers": ["020", "024", "050", "054", "055"], "length": 9, "stock": 65},
    {"name": "تنزانيا", "flag": "🇹🇿", "prefix": "+255", "carriers": ["062", "065", "067", "068", "071", "074", "075", "076"], "length": 9, "stock": 60},
    {"name": "أوغندا", "flag": "🇺🇬", "prefix": "+256", "carriers": ["070", "074", "075", "077", "078"], "length": 9, "stock": 55},
    {"name": "السنغال", "flag": "🇸🇳", "prefix": "+221", "carriers": ["70", "76", "77", "78"], "length": 9, "stock": 50},
    {"name": "ساحل العاج", "flag": "🇨🇮", "prefix": "+225", "carriers": ["01", "05", "07"], "length": 10, "stock": 50},
    {"name": "الكاميرون", "flag": "🇨🇲", "prefix": "+237", "carriers": ["65", "67", "68", "69"], "length": 9, "stock": 50},
    {"name": "أنغولا", "flag": "🇦🇴", "prefix": "+244", "carriers": ["91", "92", "93", "94"], "length": 9, "stock": 45},
    {"name": "موزمبيق", "flag": "🇲🇿", "prefix": "+258", "carriers": ["82", "83", "84", "85", "86", "87"], "length": 9, "stock": 45},
    {"name": "مدغشقر", "flag": "🇲🇬", "prefix": "+261", "carriers": ["32", "33", "34", "38"], "length": 9, "stock": 45},
    {"name": "زامبيا", "flag": "🇿🇲", "prefix": "+260", "carriers": ["95", "96", "97", "76", "77"], "length": 9, "stock": 40},
    {"name": "زيمبابوي", "flag": "🇿🇼", "prefix": "+263", "carriers": ["71", "73", "77", "78"], "length": 9, "stock": 40},
    {"name": "مالي", "flag": "🇲🇱", "prefix": "+223", "carriers": ["50", "60", "70", "90"], "length": 8, "stock": 40},
    {"name": "بوركينا فاسو", "flag": "🇧🇫", "prefix": "+226", "carriers": ["50", "60", "70"], "length": 8, "stock": 40},
    {"name": "النيجر", "flag": "🇳🇪", "prefix": "+227", "carriers": ["80", "90", "96", "97"], "length": 8, "stock": 40},
    {"name": "تشاد", "flag": "🇹🇩", "prefix": "+235", "carriers": ["60", "62", "63", "66", "99"], "length": 8, "stock": 40},
    {"name": "غينيا", "flag": "🇬🇳", "prefix": "+224", "carriers": ["62", "65", "66"], "length": 9, "stock": 40},
    {"name": "رواندا", "flag": "🇷🇼", "prefix": "+250", "carriers": ["78", "79"], "length": 9, "stock": 40},
    {"name": "بوروندي", "flag": "🇧🇮", "prefix": "+257", "carriers": ["61", "68", "69", "71", "79"], "length": 8, "stock": 35},
    {"name": "بنين", "flag": "🇧🇯", "prefix": "+229", "carriers": ["60", "61", "66", "90", "97"], "length": 8, "stock": 35},
    {"name": "توغو", "flag": "🇹🇬", "prefix": "+228", "carriers": ["90", "91", "92", "93", "70"], "length": 8, "stock": 35},
    {"name": "سيراليون", "flag": "🇸🇱", "prefix": "+232", "carriers": ["25", "30", "76", "77", "78", "79"], "length": 8, "stock": 35},
    {"name": "ليبيريا", "flag": "🇱🇷", "prefix": "+231", "carriers": ["55", "77", "88"], "length": 9, "stock": 35},
    {"name": "ناميبيا", "flag": "🇳🇦", "prefix": "+264", "carriers": ["81", "85"], "length": 9, "stock": 35},
    {"name": "بوتسوانا", "flag": "🇧🇼", "prefix": "+267", "carriers": ["71", "72", "73", "74", "75", "76"], "length": 8, "stock": 35},
    {"name": "ملاوي", "flag": "🇲🇼", "prefix": "+265", "carriers": ["88", "99"], "length": 9, "stock": 35},
    {"name": "ليسوتو", "flag": "🇱🇸", "prefix": "+266", "carriers": ["50", "58", "59", "62", "63"], "length": 8, "stock": 30},
    {"name": "إسواتيني", "flag": "🇸🇿", "prefix": "+268", "carriers": ["76", "78", "79"], "length": 8, "stock": 30},
    {"name": "موريشيوس", "flag": "🇲🇺", "prefix": "+230", "carriers": ["52", "54", "57", "58", "59"], "length": 8, "stock": 30},
    {"name": "سيشل", "flag": "🇸🇨", "prefix": "+248", "carriers": ["25", "26", "27", "28"], "length": 7, "stock": 30},
    {"name": "الرأس الأخضر", "flag": "🇨🇻", "prefix": "+238", "carriers": ["58", "59", "91", "92", "95", "97", "98", "99"], "length": 7, "stock": 30},
    {"name": "ساو تومي وبرينسيبي", "flag": "🇸🇹", "prefix": "+239", "carriers": ["90", "99"], "length": 7, "stock": 30},
    {"name": "غينيا الاستوائية", "flag": "🇬🇶", "prefix": "+240", "carriers": ["222", "551"], "length": 9, "stock": 30},
    {"name": "الغابون", "flag": "🇬🇦", "prefix": "+241", "carriers": ["02", "03", "04", "05", "06", "07"], "length": 8, "stock": 30},
    {"name": "الكونغو", "flag": "🇨🇬", "prefix": "+242", "carriers": ["04", "05", "06"], "length": 9, "stock": 30},
    {"name": "الكونغو الديمقراطية", "flag": "🇨🇩", "prefix": "+243", "carriers": ["81", "82", "84", "85", "89", "90", "97", "99"], "length": 9, "stock": 35},
    {"name": "إفريقيا الوسطى", "flag": "🇨🇫", "prefix": "+236", "carriers": ["70", "72", "75"], "length": 8, "stock": 30},
    {"name": "إريتريا", "flag": "🇪🇷", "prefix": "+291", "carriers": ["07", "01"], "length": 7, "stock": 30},
    {"name": "غينيا بيساو", "flag": "🇬🇼", "prefix": "+245", "carriers": ["95", "96", "97"], "length": 7, "stock": 30},

    # دول العالم الرئيسية
    {"name": "الولايات المتحدة", "flag": "🇺🇸", "prefix": "+1", "carriers": ["202", "212", "305", "310", "415", "646", "702", "718"], "length": 10, "stock": 140},
    {"name": "كندا", "flag": "🇨🇦", "prefix": "+1", "carriers": ["416", "438", "514", "604", "647", "778"], "length": 10, "stock": 100},
    {"name": "المملكة المتحدة", "flag": "🇬🇧", "prefix": "+44", "carriers": ["074", "075", "077", "078", "079"], "length": 10, "stock": 110},
    {"name": "ألمانيا", "flag": "🇩🇪", "prefix": "+49", "carriers": ["151", "152", "157", "160", "170", "171"], "length": 10, "stock": 95},
    {"name": "فرنسا", "flag": "🇫🇷", "prefix": "+33", "carriers": ["06", "07"], "length": 9, "stock": 95},
    {"name": "إيطاليا", "flag": "🇮🇹", "prefix": "+39", "carriers": ["320", "330", "340", "350", "360", "380"], "length": 10, "stock": 85},
    {"name": "إسبانيا", "flag": "🇪🇸", "prefix": "+34", "carriers": ["600", "610", "620", "630", "640", "650"], "length": 9, "stock": 85},
    {"name": "هولندا", "flag": "🇳🇱", "prefix": "+31", "carriers": ["06"], "length": 9, "stock": 75},
    {"name": "بلجيكا", "flag": "🇧🇪", "prefix": "+32", "carriers": ["046", "047", "048", "049"], "length": 9, "stock": 70},
    {"name": "السويد", "flag": "🇸🇪", "prefix": "+46", "carriers": ["070", "072", "073", "076"], "length": 9, "stock": 70},
    {"name": "النرويج", "flag": "🇳🇴", "prefix": "+47", "carriers": ["40", "41", "45", "46", "47", "90", "91"], "length": 8, "stock": 65},
    {"name": "سويسرا", "flag": "🇨🇭", "prefix": "+41", "carriers": ["076", "077", "078", "079"], "length": 9, "stock": 70},
    {"name": "روسيا", "flag": "🇷🇺", "prefix": "+7", "carriers": ["900", "903", "905", "910", "916", "926"], "length": 10, "stock": 105},
    {"name": "تركيا", "flag": "🇹🇷", "prefix": "+90", "carriers": ["050", "053", "054", "055"], "length": 10, "stock": 105},
    {"name": "الهند", "flag": "🇮🇳", "prefix": "+91", "carriers": ["98", "99", "97", "96", "88", "70"], "length": 10, "stock": 120},
    {"name": "الصين", "flag": "🇨🇳", "prefix": "+86", "carriers": ["130", "131", "135", "136", "138", "139", "150", "188"], "length": 11, "stock": 100},
    {"name": "اليابان", "flag": "🇯🇵", "prefix": "+81", "carriers": ["070", "080", "090"], "length": 10, "stock": 85},
    {"name": "كوريا الجنوبية", "flag": "🇰🇷", "prefix": "+82", "carriers": ["010"], "length": 10, "stock": 80},
    {"name": "البرازيل", "flag": "🇧🇷", "prefix": "+55", "carriers": ["119", "219", "319", "419", "519"], "length": 11, "stock": 95},
    {"name": "الأرجنتين", "flag": "🇦🇷", "prefix": "+54", "carriers": ["911", "922", "926", "935"], "length": 10, "stock": 75},
    {"name": "المكسيك", "flag": "🇲🇽", "prefix": "+52", "carriers": ["55", "33", "81"], "length": 10, "stock": 80},
    {"name": "أستراليا", "flag": "🇦🇺", "prefix": "+61", "carriers": ["040", "041", "042", "043", "044", "045"], "length": 9, "stock": 85},
    {"name": "إندونيسيا", "flag": "🇮🇩", "prefix": "+62", "carriers": ["081", "082", "085", "087", "088"], "length": 10, "stock": 95},
    {"name": "ماليزيا", "flag": "🇲🇾", "prefix": "+60", "carriers": ["010", "011", "012", "013", "016", "017", "019"], "length": 9, "stock": 80},
    {"name": "باكستان", "flag": "🇵🇰", "prefix": "+92", "carriers": ["030", "031", "032", "033", "034"], "length": 10, "stock": 90},
    {"name": "بنغلاديش", "flag": "🇧🇩", "prefix": "+880", "carriers": ["013", "014", "015", "016", "017", "018", "019"], "length": 10, "stock": 75},
    {"name": "أوكرانيا", "flag": "🇺🇦", "prefix": "+380", "carriers": ["50", "63", "66", "67", "68", "93", "95", "96", "97", "98", "99"], "length": 9, "stock": 75},
    {"name": "بولندا", "flag": "🇵🇱", "prefix": "+48", "carriers": ["50", "51", "53", "57", "60", "66", "69", "72", "73", "78", "79", "88"], "length": 9, "stock": 75},
    {"name": "البرتغال", "flag": "🇵🇹", "prefix": "+351", "carriers": ["91", "92", "93", "96"], "length": 9, "stock": 70},
    {"name": "اليونان", "flag": "🇬🇷", "prefix": "+30", "carriers": ["690", "693", "694", "695", "697", "698"], "length": 10, "stock": 65},
    {"name": "النمسا", "flag": "🇦🇹", "prefix": "+43", "carriers": ["650", "660", "664", "676", "680", "699"], "length": 10, "stock": 65},
    {"name": "أيرلندا", "flag": "🇮🇪", "prefix": "+353", "carriers": ["83", "85", "86", "87", "89"], "length": 9, "stock": 65},
    {"name": "الدنمارك", "flag": "🇩🇰", "prefix": "+45", "carriers": ["20", "30", "40", "50", "60", "71", "81", "91"], "length": 8, "stock": 60},
    {"name": "فنلندا", "flag": "🇫🇮", "prefix": "+358", "carriers": ["40", "41", "44", "45", "50"], "length": 9, "stock": 60},
    {"name": "التشيك", "flag": "🇨🇿", "prefix": "+420", "carriers": ["601", "602", "603", "604", "605", "606", "607", "608", "72", "73", "77"], "length": 9, "stock": 60},
    {"name": "رومانيا", "flag": "🇷🇴", "prefix": "+40", "carriers": ["072", "073", "074", "075", "076", "077", "078"], "length": 9, "stock": 60},
    {"name": "المجر", "flag": "🇭🇺", "prefix": "+36", "carriers": ["20", "30", "31", "50", "70"], "length": 9, "stock": 55},
    {"name": "تايلاند", "flag": "🇹🇭", "prefix": "+66", "carriers": ["06", "08", "09"], "length": 9, "stock": 70},
    {"name": "فيتنام", "flag": "🇻🇳", "prefix": "+84", "carriers": ["03", "05", "07", "08", "09"], "length": 9, "stock": 70},
    {"name": "الفلبين", "flag": "🇵🇭", "prefix": "+63", "carriers": ["905", "906", "915", "916", "917", "926", "927", "935"], "length": 10, "stock": 70},
    {"name": "كولومبيا", "flag": "🇨🇴", "prefix": "+57", "carriers": ["300", "301", "310", "311", "312", "313", "314", "315", "320", "321"], "length": 10, "stock": 65},
    {"name": "تشيلي", "flag": "🇨🇱", "prefix": "+56", "carriers": ["9"], "length": 9, "stock": 60},
    {"name": "بيرو", "flag": "🇵🇪", "prefix": "+51", "carriers": ["9"], "length": 9, "stock": 55},
    {"name": "فنزويلا", "flag": "🇻🇪", "prefix": "+58", "carriers": ["412", "414", "416", "424", "426"], "length": 10, "stock": 55},
    {"name": "نيوزيلندا", "flag": "🇳🇿", "prefix": "+64", "carriers": ["21", "22", "27", "28", "29"], "length": 9, "stock": 60},
    {"name": "إيران", "flag": "🇮🇷", "prefix": "+98", "carriers": ["901", "902", "910", "912", "919", "930", "935", "936", "937", "938", "939"], "length": 10, "stock": 70},
    {"name": "أفغانستان", "flag": "🇦🇫", "prefix": "+93", "carriers": ["70", "72", "73", "74", "76", "77", "78", "79"], "length": 9, "stock": 50},
    {"name": "كازاخستان", "flag": "🇰🇿", "prefix": "+7", "carriers": ["700", "701", "702", "705", "707", "708", "747", "771", "775", "776", "777", "778"], "length": 10, "stock": 55},
    {"name": "أوزبكستان", "flag": "🇺🇿", "prefix": "+998", "carriers": ["90", "91", "93", "94", "95", "97", "98", "99"], "length": 9, "stock": 55},
    {"name": "أذربيجان", "flag": "🇦🇿", "prefix": "+994", "carriers": ["50", "51", "55", "60", "70", "77", "99"], "length": 9, "stock": 50},
    {"name": "جورجيا", "flag": "🇬🇪", "prefix": "+995", "carriers": ["514", "551", "555", "557", "558", "568", "571", "574", "577", "579", "591", "592", "593", "595", "596", "597", "598", "599"], "length": 9, "stock": 50},
]

EXTRA_FLAGS = [
    "🌐", "🏳️", "🏴", "🇺🇳", "🌍", "🌎", "🌏", "🛰️", "📡", "📶",
    "🇪🇬", "🇸🇦", "🇦🇪", "🇺🇸", "🇬🇧", "🇩🇪", "🇫🇷", "🇯🇵", "🇰🇷", "🇧🇷",
    "🇨🇦", "🇦🇺", "🇮🇹", "🇪🇸", "🇳🇱", "🇸🇪", "🇳🇴", "🇨🇭", "🇹🇷", "🇮🇳",
]

REGIONS = [
    "شمال", "جنوب", "شرق", "غرب", "وسط", "أطلنطي", "متوسطي", "محيطي", "جبلي", "ساحلي"
]


def generate_500_extra_countries() -> List[Dict[str, Any]]:
    """توليد 500 دولة افتراضية متنوعة بأعلام ورموز دولية وبادئات خطوط."""
    extra: List[Dict[str, Any]] = []
    rng = random.Random(20261226)
    for i in range(1, 501):
        region = REGIONS[(i - 1) % len(REGIONS)]
        flag = EXTRA_FLAGS[(i - 1) % len(EXTRA_FLAGS)]
        prefix = f"+{100 + (i % 899)}"
        carriers = [
            f"{rng.randint(10, 99)}",
            f"{rng.randint(100, 999)}",
            f"{rng.randint(10, 99)}",
        ]
        length = rng.choice([8, 9, 10])
        stock = rng.choice([15, 25, 35, 50, 75, 100])
        extra.append({
            "name": f"دولة {region} #{i:03d}",
            "flag": flag,
            "prefix": prefix,
            "carriers": carriers,
            "length": length,
            "stock": stock,
        })
    return extra


# =========================================================
# 3. إدارة قاعدة بيانات SQLite
# =========================================================
def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    is_banned INTEGER DEFAULT 0,
                    requested_count INTEGER DEFAULT 0,
                    created_at TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id INTEGER PRIMARY KEY,
                    added_by INTEGER,
                    added_at TEXT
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
                CREATE TABLE IF NOT EXISTS countries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    flag TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    carriers_json TEXT NOT NULL,
                    length INTEGER NOT NULL DEFAULT 9,
                    stock INTEGER NOT NULL DEFAULT 0,
                    total_requested INTEGER NOT NULL DEFAULT 0
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            # إدخال المطور الرئيسي كأدمن
            cur.execute(
                "INSERT OR IGNORE INTO admins (user_id, added_by, added_at) VALUES (?, ?, ?)",
                (ADMIN_ID, ADMIN_ID, datetime.utcnow().isoformat())
            )

            # قناة الاشتراك الإجباري الافتراضية
            cur.execute(
                "INSERT OR IGNORE INTO force_channels (channel, url) VALUES (?, ?)",
                (DEFAULT_FORCE_CHANNEL, DEFAULT_FORCE_CHANNEL_URL)
            )

            # الإعدادات الافتراضية
            defaults = {
                "otp_channel": DEFAULT_OTP_CHANNEL,
                "otp_channel_url": DEFAULT_OTP_CHANNEL_URL,
                "custom_btn_text": "",
                "custom_btn_url": "",
                "estimated_otps": "0",
                "seeded_countries": "0",
            }
            for k, v in defaults.items():
                cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            # تعبئة الدول الأساسية + 500 دولة إضافية مرة واحدة
            cur.execute("SELECT value FROM settings WHERE key = 'seeded_countries'")
            row = cur.fetchone()
            if not row or row["value"] != "1":
                all_countries = BASE_COUNTRIES + generate_500_extra_countries()
                for c in all_countries:
                    cur.execute("""
                        INSERT OR IGNORE INTO countries (name, flag, prefix, carriers_json, length, stock, total_requested)
                        VALUES (?, ?, ?, ?, ?, ?, 0)
                    """, (
                        c["name"],
                        c["flag"],
                        c["prefix"],
                        json.dumps(c["carriers"], ensure_ascii=False),
                        int(c["length"]),
                        int(c["stock"]),
                    ))
                cur.execute("UPDATE settings SET value = '1' WHERE key = 'seeded_countries'")

            conn.commit()
        finally:
            conn.close()


def get_setting(key: str, default: str = "") -> str:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cur.fetchone()
            return row["value"] if row else default
        finally:
            conn.close()


def set_setting(key: str, value: str) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """, (key, value))
            conn.commit()
        finally:
            conn.close()


def upsert_user(user: types.User) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO users (user_id, username, first_name, is_banned, requested_count, created_at)
                VALUES (?, ?, ?, 0, 0, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name
            """, (user.id, user.username or "", user.first_name or "", datetime.utcnow().isoformat()))
            conn.commit()
        finally:
            conn.close()


def is_user_banned(user_id: int) -> bool:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            return bool(row and row["is_banned"] == 1)
        finally:
            conn.close()


def set_user_ban(user_id: int, banned: int) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO users (user_id, username, first_name, is_banned, requested_count, created_at)
                VALUES (?, '', '', ?, 0, ?)
                ON CONFLICT(user_id) DO UPDATE SET is_banned = excluded.is_banned
            """, (user_id, banned, datetime.utcnow().isoformat()))
            conn.commit()
        finally:
            conn.close()


def is_admin(user_id: int) -> bool:
    if user_id == ADMIN_ID:
        return True
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM admins WHERE user_id = ?", (user_id,))
            return cur.fetchone() is not None
        finally:
            conn.close()


def get_force_channels() -> List[Dict[str, str]]:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, channel, url FROM force_channels ORDER BY id ASC")
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()


def add_force_channel(channel: str) -> Tuple[bool, str]:
    ch = channel.strip()
    if not ch.startswith("@"):
        ch = "@" + ch
    url = f"https://t.me/{ch.lstrip('@')}"
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("INSERT OR IGNORE INTO force_channels (channel, url) VALUES (?, ?)", (ch, url))
            conn.commit()
            return True, f"تمت إضافة القناة {ch}"
        except Exception as e:
            return False, f"خطأ: {e}"
        finally:
            conn.close()


def remove_force_channel(channel_id: int) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM force_channels WHERE id = ?", (channel_id,))
            conn.commit()
        finally:
            conn.close()


def get_countries_page(page: int = 0, page_size: int = 10, only_available: bool = False) -> Tuple[List[Dict[str, Any]], int]:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            where = "WHERE stock > 0" if only_available else ""
            cur.execute(f"SELECT COUNT(*) AS cnt FROM countries {where}")
            total = cur.fetchone()["cnt"]
            offset = page * page_size
            cur.execute(f"""
                SELECT id, name, flag, prefix, carriers_json, length, stock, total_requested
                FROM countries {where}
                ORDER BY id ASC
                LIMIT ? OFFSET ?
            """, (page_size, offset))
            rows = [dict(r) for r in cur.fetchall()]
            return rows, total
        finally:
            conn.close()


def get_country_by_id(country_id: int) -> Optional[Dict[str, Any]]:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, name, flag, prefix, carriers_json, length, stock, total_requested
                FROM countries WHERE id = ?
            """, (country_id,))
            row = cur.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def delete_country_by_name(name: str) -> bool:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM countries WHERE name = ?", (name.strip(),))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def upsert_country_stock(name: str, stock: int) -> Tuple[str, Dict[str, Any]]:
    clean_name = name.strip()
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM countries WHERE name = ?", (clean_name,))
            existing = cur.fetchone()
            if existing:
                cur.execute("UPDATE countries SET stock = ? WHERE id = ?", (stock, existing["id"]))
                action = "updated"
            else:
                carriers = ["010", "050", "070"]
                cur.execute("""
                    INSERT INTO countries (name, flag, prefix, carriers_json, length, stock, total_requested)
                    VALUES (?, '🌍', '+999', ?, 9, ?, 0)
                """, (clean_name, json.dumps(carriers), stock))
                action = "added"
            conn.commit()
            cur.execute("SELECT * FROM countries WHERE name = ?", (clean_name,))
            row = dict(cur.fetchone())
            return action, row
        finally:
            conn.close()


def deplete_and_generate_number(user_id: int, country_id: int) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """خصم 1 من مخزون الدولة بشكل ذري وتوليد رقم عشوائي غير مكرر نسبياً."""
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM countries WHERE id = ?", (country_id,))
            country = cur.fetchone()
            if not country:
                return False, "الدولة غير موجودة.", None

            if country["stock"] <= 0:
                return False, f"تم استنزاف أرقام {country['flag']} {country['name']} بالكامل! اختر دولة أخرى.", None

            new_stock = country["stock"] - 1
            cur.execute("""
                UPDATE countries
                SET stock = ?, total_requested = total_requested + 1
                WHERE id = ? AND stock > 0
            """, (new_stock, country_id))
            if cur.rowcount == 0:
                conn.commit()
                return False, f"تم استنزاف أرقام {country['flag']} {country['name']} بالكامل! اختر دولة أخرى.", None

            cur.execute("UPDATE users SET requested_count = requested_count + 1 WHERE user_id = ?", (user_id,))
            conn.commit()

            carriers = json.loads(country["carriers_json"])
            carrier = random.choice(carriers) if carriers else "00"
            prefix = country["prefix"]
            target_len = int(country["length"])

            # دمج طابع زمني وعشوائية لتقليل التكرار
            ts_tail = str(int(time.time() * 1000))[-3:]
            rand_part = "".join(str(random.randint(0, 9)) for _ in range(12))
            subscriber = (carrier + ts_tail + rand_part)[:target_len]
            full_number = f"{prefix}{subscriber}"

            payload = {
                "country_id": country["id"],
                "country_name": country["name"],
                "flag": country["flag"],
                "prefix": prefix,
                "carrier": carrier,
                "number": full_number,
                "stock_left": new_stock,
            }
            return True, "OK", payload
        finally:
            conn.close()


# =========================================================
# 4. التحقق من الاشتراك الإجباري والإذاعة التلقائية
# =========================================================
def check_force_subscription(user_id: int) -> Tuple[bool, List[Dict[str, str]]]:
    channels = get_force_channels()
    missing: List[Dict[str, str]] = []
    for ch in channels:
        try:
            member = bot.get_chat_member(ch["channel"], user_id)
            if member.status in ("left", "kicked"):
                missing.append(ch)
        except Exception:
            # في حال لم يكن البوت مشرفاً أو تعذر التحقق مؤقتاً لا نُعطل البوت
            continue
    return (len(missing) == 0), missing


def broadcast_country_event(action: str, country: Dict[str, Any]) -> None:
    """إذاعة تلقائية عند إضافة أو تحديث دولة للمستخدمين وقنوات الإجبار وقناة OTP."""
    label = "إضافة دولة جديدة" if action == "added" else "تحديث رصيد دولة"
    msg = (
        f"🔔 <b>{label}</b>\n\n"
        f"الدولة: {country['flag']} <b>{country['name']}</b>\n"
        f"الرمز الدولي: <code>{country['prefix']}</code>\n"
        f"الأرقام المتاحة: <b>{country['stock']}</b>\n\n"
        f"اطلب رقمك الآن من داخل البوت!"
    )

    # 1. قناة OTP
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
    try:
        bot.send_message(otp_ch, msg)
    except Exception:
        pass

    # 2. قنوات الاشتراك الإجباري
    for ch in get_force_channels():
        try:
            bot.send_message(ch["channel"], msg)
        except Exception:
            pass

    # 3. المستخدمون غير المحظورين (في خيط خلفي لتجنب التعليق)
    def _send_users() -> None:
        with DB_LOCK:
            conn = get_db_connection()
            try:
                cur = conn.cursor()
                cur.execute("SELECT user_id FROM users WHERE is_banned = 0")
                user_ids = [r["user_id"] for r in cur.fetchall()]
            finally:
                conn.close()

        for uid in user_ids:
            try:
                bot.send_message(uid, msg)
                time.sleep(0.05)
            except Exception:
                continue

    threading.Thread(target=_send_users, daemon=True).start()


# =========================================================
# 5. النشر التلقائي للأكواد الوهمية (كل 15 دقيقة)
# =========================================================
def pick_weighted_app() -> str:
    apps = [a for a, _ in APPS_WEIGHTED]
    weights = [w for _, w in APPS_WEIGHTED]
    return random.choices(apps, weights=weights, k=1)[0]


def generate_otp_message(custom_text: Optional[str] = None) -> Tuple[str, types.InlineKeyboardMarkup]:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM countries WHERE stock > 0 ORDER BY RANDOM() LIMIT 1")
            row = cur.fetchone()
            if not row:
                cur.execute("SELECT * FROM countries LIMIT 1")
                row = cur.fetchone()
            country = dict(row) if row else {
                "name": "مصر", "flag": "🇪🇬", "prefix": "+20", "carriers_json": '["010"]'
            }
        finally:
            conn.close()

    carriers = json.loads(country["carriers_json"])
    carrier = random.choice(carriers) if carriers else "010"
    tail_digits = "".join(str(random.randint(0, 9)) for _ in range(4))
    masked_number = f"{country['prefix']} {carrier}****{tail_digits}"
    otp_code = f"{random.randint(100, 999)}-{random.randint(100, 999)}"
    app_name = pick_weighted_app()

    current_otps = int(get_setting("estimated_otps", "0") or "0") + 1
    set_setting("estimated_otps", str(current_otps))

    bot_username = "bot"
    try:
        me = bot.get_me()
        if me and me.username:
            bot_username = me.username
    except Exception:
        pass

    header = custom_text or "⚡ <b>تفعيل OTP جديد (تلقائي)</b>"
    text = (
        f"{header}\n\n"
        f"📱 التطبيق: <b>{app_name}</b>\n"
        f"🌍 الدولة: {country['flag']} <b>{country['name']}</b>\n"
        f"📞 الرقم: <code>{masked_number}</code>\n"
        f"🔐 الكود: <code>{otp_code}</code>\n"
        f"🕒 الوقت: <code>{datetime.now().strftime('%Y-%m-%d %H:%M')}</code>"
    )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🚀 الدخول إلى البوت", url=f"https://t.me/{bot_username}"))
    return text, markup


def otp_background_worker() -> None:
    # إرسال رسالة أولية بعد بدء التشغيل بوقت قصير
    time.sleep(10)
    while True:
        try:
            otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
            text, markup = generate_otp_message()
            bot.send_message(otp_ch, text, reply_markup=markup)
        except Exception:
            pass
        time.sleep(900)  # 15 دقيقة


# =========================================================
# 6. القوائم والواجهات
# =========================================================
def build_main_menu(user_id: int) -> types.ReplyKeyboardMarkup:
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        types.KeyboardButton("📞 طلب رقم وهمي مجاني"),
        types.KeyboardButton("📊 إحصائيات الدول"),
    )
    kb.add(
        types.KeyboardButton("👤 حسابي ومعلوماتي"),
        types.KeyboardButton("📡 قناة التفعيل والـ OTP"),
    )
    kb.add(
        types.KeyboardButton("⭐ دعم البوت (15 نجمة)"),
    )
    custom_text = get_setting("custom_btn_text", "").strip()
    custom_url = get_setting("custom_btn_url", "").strip()
    if custom_text and custom_url.startswith(("http://", "https://")):
        kb.add(types.KeyboardButton(custom_text))
    if is_admin(user_id):
        kb.add(types.KeyboardButton("🛠 لوحة الأدمن (/admin)"))
    return kb


def build_subscribe_markup(missing: List[Dict[str, str]]) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=1)
    for ch in missing:
        markup.add(types.InlineKeyboardButton(f"📢 اشترك في {ch['channel']}", url=ch["url"]))
    markup.add(types.InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data="check_sub"))
    return markup


def send_force_sub_message(chat_id: int, missing: List[Dict[str, str]]) -> None:
    text = (
        "⚠️ <b>عذراً، يجب الاشتراك في القنوات التالية أولاً لاستخدام البوت:</b>\n\n"
        + "\n".join(f"• {c['channel']}" for c in missing)
    )
    try:
        bot.send_message(chat_id, text, reply_markup=build_subscribe_markup(missing))
    except Exception:
        pass


# =========================================================
# 7. أوامر ومعالجات المستخدم
# =========================================================
@bot.message_handler(commands=["start"])
def cmd_start(message: types.Message) -> None:
    user = message.from_user
    if not user:
        return
    upsert_user(user)
    if is_user_banned(user.id):
        bot.reply_to(message, "🚫 تم حظرك من استخدام البوت.")
        return

    ok, missing = check_force_subscription(user.id)
    if not ok:
        send_force_sub_message(message.chat.id, missing)
        return

    welcome = (
        f"أهلاً بك يا <b>{user.first_name or 'مستخدم'}</b> 👋\n\n"
        "مرحباً بك في بوت إدارة الأرقام الوهمية والتفعيلات.\n"
        "اختر من القائمة بالأسفل للبدء:"
    )
    try:
        bot.send_message(message.chat.id, welcome, reply_markup=build_main_menu(user.id))
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data == "check_sub")
def cb_check_sub(call: types.CallbackQuery) -> None:
    user = call.from_user
    if not user:
        return
    ok, missing = check_force_subscription(user.id)
    if ok:
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(call.message.chat.id, "✅ تم التحقق بنجاح! أهلاً بك.", reply_markup=build_main_menu(user.id))
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في جميع القنوات بعد.", show_alert=True)


@bot.message_handler(func=lambda m: m.text == "📞 طلب رقم وهمي مجاني")
def handle_request_number(message: types.Message) -> None:
    user = message.from_user
    if not user or is_user_banned(user.id):
        return
    ok, missing = check_force_subscription(user.id)
    if not ok:
        send_force_sub_message(message.chat.id, missing)
        return
    send_countries_keyboard(message.chat.id, page=0)


def send_countries_keyboard(chat_id: int, page: int = 0, message_id: Optional[int] = None) -> None:
    rows, total = get_countries_page(page=page, page_size=8, only_available=False)
    total_pages = max(1, (total + 7) // 8)

    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = []
    for c in rows:
        label = f"{c['flag']} {c['name']} ({c['stock']})"
        buttons.append(types.InlineKeyboardButton(label, callback_data=f"req_country:{c['id']}:{page}"))
    for i in range(0, len(buttons), 2):
        markup.row(*buttons[i:i + 2])

    nav = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"countries_page:{page - 1}"))
    nav.append(types.InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop"))
    if page + 1 < total_pages:
        nav.append(types.InlineKeyboardButton("التالي ➡️", callback_data=f"countries_page:{page + 1}"))
    markup.row(*nav)

    text = f"🌍 <b>اختر الدولة لطلب رقم وهمي</b> (الإجمالي: {total} دولة):"
    try:
        if message_id:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
        else:
            bot.send_message(chat_id, text, reply_markup=markup)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("countries_page:"))
def cb_countries_page(call: types.CallbackQuery) -> None:
    page = int(call.data.split(":")[1])
    send_countries_keyboard(call.message.chat.id, page=page, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda c: c.data.startswith("req_country:") or c.data.startswith("change_num:"))
def cb_generate_number(call: types.CallbackQuery) -> None:
    user = call.from_user
    if not user or is_user_banned(user.id):
        return
    parts = call.data.split(":")
    country_id = int(parts[1])
    page = int(parts[2]) if len(parts) > 2 else 0

    success, msg, payload = deplete_and_generate_number(user.id, country_id)
    if not success or not payload:
        bot.answer_callback_query(call.id, msg, show_alert=True)
        return

    USER_ACTIVE_NUMBERS[user.id] = payload
    text = (
        f"✅ <b>تم توليد رقم وهمي</b>\n\n"
        f"🌍 الدولة: {payload['flag']} <b>{payload['country_name']}</b>\n"
        f"📶 الخط: <code>{payload['carrier']}</code>\n"
        f"📞 الرقم: <code>{payload['number']}</code>\n"
        f"📦 المتبقي في المخزون: <b>{payload['stock_left']}</b>"
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("🔄 تغيير الرقم", callback_data=f"change_num:{country_id}:{page}"),
        types.InlineKeyboardButton("🌍 دولة أخرى", callback_data=f"countries_page:{page}"),
    )
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == "📊 إحصائيات الدول")
def handle_country_stats(message: types.Message) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(stock), 0) AS total_stock FROM countries")
            summary = cur.fetchone()
            cur.execute("SELECT name, flag, stock FROM countries WHERE stock > 0 ORDER BY stock DESC LIMIT 10")
            top_rows = cur.fetchall()
        finally:
            conn.close()

    lines = [f"• {r['flag']} {r['name']}: <b>{r['stock']}</b>" for r in top_rows]
    marketing_table = (
        "📈 <b>معدل استقبال الأكواد التقديري (تسويقي):</b>\n"
        "• واتساب: 🇪🇬 مصر | 🇸🇦 السعودية | 🇺🇸 أمريكا\n"
        "• تليجرام: 🇷🇺 روسيا | 🇪🇬 مصر | 🇮🇳 الهند\n"
        "• فيسبوك: 🇧🇷 البرازيل | 🇲🇽 المكسيك | 🇪🇬 مصر\n"
        "• جوجل: 🇺🇸 أمريكا | 🇬🇧 بريطانيا | 🇩🇪 ألمانيا\n"
        "• تيك توك: 🇮🇩 إندونيسيا | 🇹🇷 تركيا | 🇸🇦 السعودية"
    )
    text = (
        f"📊 <b>إحصائيات الدول</b>\n\n"
        f"🌐 عدد الدول: <b>{summary['cnt']}</b>\n"
        f"📦 إجمالي الأرقام المتاحة: <b>{summary['total_stock']}</b>\n\n"
        f"<b>أعلى 10 دول من حيث الرصيد:</b>\n" + "\n".join(lines) + "\n\n" + marketing_table
    )
    bot.send_message(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "👤 حسابي ومعلوماتي")
def handle_my_account(message: types.Message) -> None:
    user = message.from_user
    if not user:
        return
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT requested_count, is_banned FROM users WHERE user_id = ?", (user.id,))
            row = cur.fetchone()
            req_cnt = row["requested_count"] if row else 0
            banned = "محظور" if (row and row["is_banned"] == 1) else "نشط"
        finally:
            conn.close()

    text = (
        "👤 <b>حسابي ومعلوماتي</b>\n\n"
        f"🆔 الآيدي: <code>{user.id}</code>\n"
        f"📞 عدد الأرقام المطلوبة: <b>{req_cnt}</b>\n"
        f"📌 الحالة: <b>{banned}</b>"
    )
    bot.send_message(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "📡 قناة التفعيل والـ OTP")
def handle_otp_channel(message: types.Message) -> None:
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
    url = f"https://t.me/{otp_ch.lstrip('@')}"
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(f"📡 فتح {otp_ch}", url=url))
    bot.send_message(message.chat.id, f"قناة التفعيل والـ OTP الحالية: <b>{otp_ch}</b>", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == "⭐ دعم البوت (15 نجمة)")
def handle_stars_support(message: types.Message) -> None:
    prices = [types.LabeledPrice(label="دعم البوت (15 نجمة)", amount=15)]
    try:
        bot.send_invoice(
            chat_id=message.chat.id,
            title="دعم تطوير البوت",
            description="شكراً لدعمك البوت بـ 15 نجمة تليجرام.",
            invoice_payload="support_bot_15_stars",
            provider_token="",
            currency="XTR",
            prices=prices,
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ تعذر إنشاء فاتورة النجوم حالياً: {e}")


@bot.pre_checkout_query_handler(func=lambda q: True)
def handle_pre_checkout(pre_checkout_query: types.PreCheckoutQuery) -> None:
    bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@bot.message_handler(content_types=["successful_payment"])
def handle_successful_payment(message: types.Message) -> None:
    bot.send_message(message.chat.id, "🎉 تم استلام دعمك بنجاح! شكراً لك.")


# =========================================================
# 8. لوحة التحكم الإدارية (/admin)
# =========================================================
@bot.message_handler(commands=["admin"])
@bot.message_handler(func=lambda m: m.text == "🛠 لوحة الأدمن (/admin)")
def cmd_admin(message: types.Message) -> None:
    user = message.from_user
    if not user or not is_admin(user.id):
        return
    send_admin_panel(message.chat.id)


def send_admin_panel(chat_id: int) -> None:
    with DB_LOCK:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            users_cnt = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            banned_cnt = cur.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1").fetchone()[0]
            req_total = cur.execute("SELECT COALESCE(SUM(requested_count), 0) FROM users").fetchone()[0]
            admins_cnt = cur.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
            force_cnt = cur.execute("SELECT COUNT(*) FROM force_channels").fetchone()[0]
            countries_cnt = cur.execute("SELECT COUNT(*) FROM countries WHERE stock > 0").fetchone()[0]
        finally:
            conn.close()

    otp_est = get_setting("estimated_otps", "0")
    otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)

    text = (
        "🛠 <b>لوحة التحكم الإدارية</b>\n\n"
        f"👥 المستخدمون: <b>{users_cnt}</b> | 🚫 المحظورون: <b>{banned_cnt}</b>\n"
        f"📞 إجمالي الأرقام المطلوبة: <b>{req_total}</b>\n"
        f"🔐 الأكواد المتفعلة التقديرية: <b>{otp_est}</b>\n"
        f"👮‍♂️ المشرفون: <b>{admins_cnt}</b> | 📢 قنوات الإجبار: <b>{force_cnt}</b>\n"
        f"🌍 الدول المتاحة: <b>{countries_cnt}</b> | 📡 قناة OTP: <b>{otp_ch}</b>"
    )

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⚡ إرسال كود OTP فوري", callback_data="adm_send_otp"),
        types.InlineKeyboardButton("📣 إذاعة عامة", callback_data="adm_broadcast"),
    )
    markup.add(
        types.InlineKeyboardButton("🚫 حظر / فك حظر", callback_data="adm_ban"),
        types.InlineKeyboardButton("👮‍♂️ إدارة المشرفين", callback_data="adm_mods"),
    )
    markup.add(
        types.InlineKeyboardButton("📢 قنوات الاشتراك الإجباري", callback_data="adm_force_chs"),
        types.InlineKeyboardButton("📡 تغيير قناة OTP", callback_data="adm_set_otp_ch"),
    )
    markup.add(
        types.InlineKeyboardButton("🌍 إضافة/تحديث دولة", callback_data="adm_upsert_country"),
        types.InlineKeyboardButton("🗑 حذف دولة", callback_data="adm_del_country"),
    )
    markup.add(
        types.InlineKeyboardButton("🔘 ضبط الزر الشفاف", callback_data="adm_custom_btn"),
    )
    bot.send_message(chat_id, text, reply_markup=markup)


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_"))
def cb_admin_actions(call: types.CallbackQuery) -> None:
    user = call.from_user
    if not user or not is_admin(user.id):
        return
    action = call.data

    if action == "adm_send_otp":
        otp_ch = get_setting("otp_channel", DEFAULT_OTP_CHANNEL)
        text, markup = generate_otp_message("⚡ <b>كود OTP فوري (من الأدمن)</b>")
        try:
            bot.send_message(otp_ch, text, reply_markup=markup)
            bot.answer_callback_query(call.id, "✅ تم الإرسال لقناة OTP", show_alert=True)
        except Exception as e:
            bot.answer_callback_query(call.id, f"❌ خطأ: {e}", show_alert=True)

    elif action == "adm_broadcast":
        ADMIN_STATES[user.id] = {"step": "broadcast"}
        bot.send_message(call.message.chat.id, "أرسل نص الإذاعة العامة الآن:")

    elif action == "adm_ban":
        ADMIN_STATES[user.id] = {"step": "ban_user"}
        bot.send_message(call.message.chat.id, "أرسل الآيدي متبوعاً بـ 1 للحظر أو 0 لفك الحظر (مثال: <code>123456 1</code>):")

    elif action == "adm_mods":
        if user.id != ADMIN_ID:
            bot.answer_callback_query(call.id, "⛔ إدارة المشرفين مقتصرة على المطور الرئيسي.", show_alert=Tru