import os, random, sqlite3, threading, time
from contextlib import closing
import telebot
from telebot.types import InlineKeyboardMarkup as KB, InlineKeyboardButton as Btn

TOKEN = os.environ["BOT_TOKEN"]
OWNER = int(os.environ["OWNER_ID"])
DB = "bot_database.db"
APPS = ["واتساب", "تليجرام", "فيسبوك", "جوجل", "تيك توك", "إنستجرام",
        "تويتر", "سناب شات", "فايبر", "إيمو", "بلايستيشن"]
TAG = "🧪 محاكاة غير حقيقية"
bot = telebot.TeleBot(TOKEN)

def query(sql, args=()):
    with closing(sqlite3.connect(DB, check_same_thread=False)) as con, con:
        return con.execute(sql, args).fetchall()

def init():
    query("CREATE TABLE IF NOT EXISTS countries(name TEXT PRIMARY KEY, stock INTEGER)")
    query("CREATE TABLE IF NOT EXISTS log(country TEXT, ts REAL)")
    for name in ["مصر", "السعودية", "المغرب"]:
        query("INSERT OR IGNORE INTO countries VALUES(?, 20)", (name,))

def fake_number():
    return f"SIM-{random.randint(0, 999999):06d}"

def menu():
    kb = KB()
    kb.add(Btn("📱 طلب رقم تجريبي", callback_data="list"))
    kb.add(Btn("📊 الإحصائيات", callback_data="stats"))
    return kb

def send(text, kb=None):
    try:
        bot.send_message(OWNER, f"{TAG}\n{text}", reply_markup=kb)
    except Exception as e:
        print("send error:", e)

@bot.message_handler(commands=["start"], func=lambda m: m.from_user.id == OWNER)
def start(m):
    send("أهلاً. للإدارة:\n/set الدولة,العدد\n/del الدولة", menu())

@bot.message_handler(commands=["set", "del"], func=lambda m: m.from_user.id == OWNER)
def admin(m):
    try:
        cmd, arg = m.text.split(maxsplit=1)
        if cmd.startswith("/del"):
            query("DELETE FROM countries WHERE name=?", (arg.strip(),))
        else:
            name, count = arg.split(",")
            query("INSERT OR REPLACE INTO countries VALUES(?, ?)",
                  (name.strip(), max(0, int(count))))
        send("✅ تم", menu())
    except ValueError:
        send("الصيغة: /set الدولة,العدد أو /del الدولة")

def take(name):
    with closing(sqlite3.connect(DB)) as con, con:
        cur = con.execute(
            "UPDATE countries SET stock=stock-1 WHERE name=? AND stock>0", (name,))
        if not cur.rowcount:
            return None
        con.execute("INSERT INTO log VALUES(?, ?)", (name, time.time()))
        return con.execute("SELECT stock FROM countries WHERE name=?", (name,)).fetchone()[0]

@bot.callback_query_handler(func=lambda c: c.from_user.id == OWNER)
def click(c):
    bot.answer_callback_query(c.id)
    if c.data == "list":
        kb = KB()
        for rowid, name, stock in query("SELECT rowid, name, stock FROM countries"):
            kb.add(Btn(f"{name} ({stock})", callback_data=f"get:{rowid}"))
        send("اختر دولة:", kb)
    elif c.data == "stats":
        rows = query("SELECT name, stock FROM countries")
        total = query("SELECT COUNT(*) FROM log")[0][0]
        send("\n".join(f"{n}: {s}" for n, s in rows) + f"\nإجمالي الطلبات: {total}", menu())
    elif c.data.startswith("get:"):
        rowid = c.data[4:]
        row = query("SELECT name FROM countries WHERE rowid=?", (rowid,))
        if not row:
            return send("الدولة غير موجودة", menu())
        left = take(row[0][0])
        if left is None:
            return send("نفدت أرقام هذه الدولة، اختر غيرها.", menu())
        kb = KB()
        kb.add(Btn("🔄 تغيير الرقم", callback_data=c.data))
        kb.add(Btn("🌍 دولة أخرى", callback_data="list"))
        send(f"{row[0][0]}: {fake_number()}\nالمتبقي: {left}", kb)

def fake_otp_loop():
    time.sleep(10)
    while True:
        app = random.choices(APPS, weights=[4, 4] + [1] * 9)[0]
        send(f"{app}\nالرقم: {fake_number()[:7]}***\nالكود: TEST-{random.randint(0, 9999):04d}")
        time.sleep(900)

if __name__ == "__main__":
    init()
    threading.Thread(target=fake_otp_loop, daemon=True).start()
    bot.infinity_polling()
