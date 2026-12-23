import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = "9120809697:AAE9pZsctj6MOXoaWnVWUHrKii4flCSytok"
bot = telebot.TeleBot(BOT_TOKEN)


def build_keyboard(active: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup()
    if active:
        kb.add(InlineKeyboardButton("🟢 البوت شغال (دوس للتبديل)", callback_data="toggle_off"))
    else:
        kb.add(InlineKeyboardButton("⚪ وضع الاستعداد (دوس للتشغيل)", callback_data="toggle_on"))
    return kb


@bot.message_handler(commands=["start"])
def send_start(message):
    bot.send_message(
        message.chat.id,
        "أهلاً بك! اضغط على الزر لتغيير حالة البوت:",
        reply_markup=build_keyboard(False),
    )


@bot.callback_query_handler(func=lambda call: call.data in ("toggle_on", "toggle_off"))
def handle_toggle(call):
    is_on = call.data == "toggle_on"
    text = "✅ تم التفعيل — البوت شغال دلوقتي." if is_on else "⏸️ تم التحويل لوضع الاستعداد."
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=text,
            reply_markup=build_keyboard(is_on),
        )
    except Exception:
        pass
    bot.answer_callback_query(call.id, "تم التحديث!")


if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling(skip_pending=True)
