from datetime import datetime
import json
import os
import telebot

# ================= KONFIGURASI =================
BOT_TOKEN = "9180477328:AAFMbhnojqkzs-rH41HVm4VuvUp5zvjD67c"
ADMIN_CHAT_ID = 8968833326
LOG_CHANNEL_ID = 0  # Opsional: isi ID channel/grup (contoh: -1001234567890) jika mau masuk channel juga

DATA_FILE = "data_referral_ezzcuan.json"
BONUS_REFERRAL = 5000

bot = telebot.TeleBot(BOT_TOKEN)


# ================= DATA & FORMAT =================
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def format_rp(nominal):
    return "Rp " + f"{int(nominal):,}".replace(",", ".")


def format_nama_user(user_id, username="", nama=""):
    if nama:
        return nama
    if username:
        return f"@{username}"
    return f"User {user_id}"


def get_bot_username():
    try:
        return bot.get_me().username or "bot"
    except Exception:
        return "bot"


def kirim_notif(target_id, teks):
    if not target_id:
        return
    try:
        bot.send_message(target_id, teks, parse_mode="HTML")
    except Exception as e:
        print(f"Gagal kirim notif ke {target_id}: {e}")


# ================= HANDLER /START =================
@bot.message_handler(commands=["start"])
def on_start(message):
    user_id = message.from_user.id
    uid = str(user_id)
    username = message.from_user.username or ""
    nama = message.from_user.first_name or ""

    data = load_data()
    is_new_user = uid not in data

    if is_new_user:
        data[uid] = {
            "id": user_id,
            "username": username,
            "nama": nama,
            "total_referral": 0,
            "total_bonus": 0,
            "referred_by": None,
            "terdaftar_pada": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }
        save_data(data)
    else:
        if username:
            data[uid]["username"] = username
        if nama:
            data[uid]["nama"] = nama
        save_data(data)

    parts = (message.text or "").split(maxsplit=1)
    payload = parts[1].strip() if len(parts) == 2 else ""

    if is_new_user and payload.isdigit():
        ref_id = int(payload)
        ref_uid = str(ref_id)
        if ref_id != user_id and ref_uid in data:
            ref_data = data[ref_uid]
            ref_data["total_referral"] = ref_data.get("total_referral", 0) + 1
            ref_data["total_bonus"] = ref_data.get("total_bonus", 0) + BONUS_REFERRAL
            data[uid]["referred_by"] = ref_id
            save_data(data)

            nama_baru = format_nama_user(user_id, username, nama)
            teks_notif = (
                "🎉 <b>REFERRAL BARU MASUK!</b>\n\n"
                f"👤 <b>User Baru:</b> {nama_baru} (<code>{user_id}</code>)\n"
                f"👥 <b>Diundang Oleh:</b> <code>{ref_id}</code>\n"
                f"💰 <b>Bonus Diberikan:</b> {format_rp(BONUS_REFERRAL)}"
            )

            kirim_notif(ADMIN_CHAT_ID, teks_notif)
            if LOG_CHANNEL_ID:
                kirim_notif(LOG_CHANNEL_ID, teks_notif)

    username_bot = get_bot_username()
    link_ref = f"https://t.me/{username_bot}?start={user_id}"

    bot.send_message(
        message.chat.id,
        "👋 <b>EZZ CUAN — NOTIF REFERRAL</b>\n\n"
        f"🔗 <b>Link Referral Kamu:</b>\n{link_ref}\n\n"
        f"👥 <b>Total Referral:</b> {data[uid].get('total_referral', 0)} orang",
        parse_mode="HTML",
    )


if __name__ == "__main__":
    print("Bot notifikasi referral EZZ CUAN berjalan...")
    bot.infinity_polling(skip_pending=True)
