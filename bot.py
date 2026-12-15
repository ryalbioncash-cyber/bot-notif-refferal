import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
import telebot

BOT_TOKEN = os.getenv("BOT_TOKEN", "9066834075:AAG353wpbmVQ5hagXeTtwpKovKEgSJl1KvM")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8968833326"))
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", "8968833326"))  # Bisa diganti ID channel (-100...)
DELAY_SECONDS = 300  # 5 menit
QUEUE_FILE = "pending_wd.json"

WIB = timezone(timedelta(hours=7))
bot = telebot.TeleBot(BOT_TOKEN)
file_lock = threading.Lock()


def now_wib_str():
    return datetime.now(WIB).strftime("%d/%m/%Y | %H:%M WIB")


def mask_phone(phone: str):
    digits = "".join(ch for ch in str(phone) if ch.isdigit())
    if len(digits) <= 6:
        return digits
    return f"{digits[:4]}****{digits[-4:]}"


def format_rupiah(amount):
    try:
        val = int(float(amount))
        return f"Rp {val:,}".replace(",", ".")
    except (ValueError, TypeError):
        return f"Rp {amount}"


def load_queue():
    if not os.path.exists(QUEUE_FILE):
        return []
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save_queue(items):
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


# --- FITUR 1: NOTIF REFERRAL ---
def build_referral_message(new_user_name, new_user_id, referrer_id, bonus_amount):
    return (
        "🎉 REFERRAL BARU MASUK!\n\n"
        f"👤 User Baru: {new_user_name} ({new_user_id})\n"
        f"👥 Diundang Oleh: {referrer_id}\n"
        f"💰 Bonus Diberikan: {format_rupiah(bonus_amount)}"
    )


def send_referral_notif(new_user_name, new_user_id, referrer_id, bonus_amount, chat_id=None):
    dest_id = int(chat_id) if chat_id is not None else TARGET_CHAT_ID
    bot.send_message(dest_id, build_referral_message(new_user_name, new_user_id, referrer_id, bonus_amount))


# --- FITUR 2: NOTIF WITHDRAW (PENDING -> 5 MENIT -> SUCCESSFUL) ---
def build_wd_message(data: dict, status_mode: str):
    wd_id = data.get("wd_id", "#0000")
    user_id = data.get("user_id", "-")
    amount_str = format_rupiah(data.get("amount", 0))
    method = str(data.get("method", "DANA")).upper()
    masked_no = mask_phone(data.get("number", ""))
    date_str = data.get("date_str") or now_wib_str()

    if status_mode == "pending":
        header = "NEW WITHDRAWAL PENDING"
        extra = "\n⏳ Status: MENUNGGU PROSES ADMIN"
    else:
        header = "NEW WITHDRAWAL SUCCESSFUL"
        extra = ""

    return (
        "INFO NOTIF WD\n"
        f"{header}\n"
        f"🆔 ID : {wd_id}\n"
        f"👤 User: {user_id}\n"
        f"💰 Amt : {amount_str}\n"
        f"💳 Met : {method}\n"
        f"📱 No : {masked_no}\n"
        f"📅 Date: {date_str}{extra}"
    )


def register_wd_pending(wd_id, user_id, amount, method, number, chat_id=None):
    dest_id = int(chat_id) if chat_id is not None else TARGET_CHAT_ID
    record = {
        "wd_id": str(wd_id),
        "user_id": str(user_id),
        "amount": amount,
        "method": method,
        "number": str(number),
        "date_str": now_wib_str(),
        "chat_id": dest_id,
        "complete_at": time.time() + DELAY_SECONDS,
    }

    bot.send_message(dest_id, build_wd_message(record, "pending"))

    with file_lock:
        items = load_queue()
        items.append(record)
        save_queue(items)


def wd_worker_loop():
    while True:
        try:
            now_ts = time.time()
            due_items = []
            remaining_items = []

            with file_lock:
                items = load_queue()
                for item in items:
                    if now_ts >= float(item.get("complete_at", 0)):
                        due_items.append(item)
                    else:
                        remaining_items.append(item)
                if due_items:
                    save_queue(remaining_items)

            for item in due_items:
                dest_id = int(item.get("chat_id", TARGET_CHAT_ID))
                bot.send_message(dest_id, build_wd_message(item, "success"))

        except Exception as e:
            print(f"[WD Worker Error] {e}")

        time.sleep(10)


# --- COMMAND ADMIN UNTUK TES ---
@bot.message_handler(commands=["start"])
def handle_start(message):
    if message.from_user and message.from_user.id == ADMIN_ID:
        bot.reply_to(
            message,
            "Bot Notif Gabungan (Referral + WD) aktif.\n\n"
            "Tes Referral:\n"
            "/testreff ca 8858808270 8968833326 5000\n\n"
            "Tes WD:\n"
            "/testwd #9621 8776876228 50000 DANA 081355555816",
        )


@bot.message_handler(commands=["testreff"])
def handle_test_reff(message):
    if not message.from_user or message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) < 5:
        bot.reply_to(message, "Format:\n/testreff ca 8858808270 8968833326 5000")
        return
    _, new_user_name, new_user_id, referrer_id, bonus_amount = parts[:5]
    send_referral_notif(new_user_name, new_user_id, referrer_id, bonus_amount, chat_id=message.chat.id)


@bot.message_handler(commands=["testwd"])
def handle_test_wd(message):
    if not message.from_user or message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) < 6:
        bot.reply_to(message, "Format:\n/testwd #9621 8776876228 50000 DANA 081355555816")
        return
    _, wd_id, user_id, amount, method, number = parts[:6]
    register_wd_pending(wd_id, user_id, amount, method, number, chat_id=message.chat.id)
    bot.reply_to(message, f"Notif PENDING {wd_id} dikirim. Status SUCCESSFUL terkirim dalam 5 menit.")


if __name__ == "__main__":
    t = threading.Thread(target=wd_worker_loop, daemon=True)
    t.start()
    while True:
        try:
            bot.infinity_polling(timeout=20, long_polling_timeout=15)
        except Exception as e:
            print(f"[Polling Error] {e}")
            time.sleep(5)
