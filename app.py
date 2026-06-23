import os
import logging
import sqlite3
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telethon import TelegramClient, events
import time

# ---------- تنظیمات ----------
TOKEN = "8914900693:AAFI3C9ug4X7BH4tL5OoymTQMrTtqAw4asg"
API_ID = 39242275  # از my.telegram.org بگیر
API_HASH = "a66c4182aa03a47772a3f18064c31b0a"  # از my.telegram.org بگیر
ADMIN_ID = 6747512673  # آیدی عددی خودت

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------- دیتابیس ----------
conn = sqlite3.connect("downloads.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS downloaded (
    file_id TEXT PRIMARY KEY,
    file_name TEXT,
    download_date DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")
conn.commit()

# ---------- توابع دیتابیس ----------
def is_downloaded(file_id):
    cursor.execute("SELECT * FROM downloaded WHERE file_id = ?", (file_id,))
    return cursor.fetchone() is not None

def save_downloaded(file_id, file_name):
    cursor.execute("INSERT INTO downloaded (file_id, file_name) VALUES (?, ?)", (file_id, file_name))
    conn.commit()

# ---------- کلاینت تلگرام (برای دانلود) ----------
client = TelegramClient('session', API_ID, API_HASH)

# ---------- ربات تلگرام ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎵 **به ربات دانلودر موزیک خوش آمدی!**\n\n"
        "لینک کانال یا گروه مورد نظر را بفرست تا تمام فایل‌های صوتی دانلود شوند.\n"
        "مثال: `https://t.me/joinchat/...` یا `@channel_username`\n\n"
        "برای دریافت لینک کانال، از بات **@username_to_id_bot** کمک بگیر.",
        parse_mode="Markdown"
    )

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    link = update.message.text.strip()
    chat_id = update.message.chat_id

    await update.message.reply_text("⏳ در حال اتصال به کانال... لطفاً صبر کن.")

    try:
        # دریافت اطلاعات کانال
        entity = await client.get_entity(link)
        channel_title = entity.title

        await update.message.reply_text(f"✅ به کانال **{channel_title}** متصل شدم.\nدر حال دریافت فایل‌ها...")

        # دریافت تاریخچه پیام‌ها
        total = 0
        downloaded = 0
        skipped = 0

        async for message in client.iter_messages(entity, limit=5000):
            if message.audio or message.voice or (message.document and message.document.mime_type and 'audio' in message.document.mime_type):
                total += 1
                file_id = str(message.id)

                if is_downloaded(file_id):
                    skipped += 1
                    continue

                try:
                    # دانلود فایل
                    file_name = f"{message.id}_{message.date.strftime('%Y%m%d')}.mp3"
                    await client.download_media(message, file=os.path.join("downloads", file_name))
                    save_downloaded(file_id, file_name)
                    downloaded += 1

                    # ارسال وضعیت هر ۱۰ فایل
                    if downloaded % 10 == 0:
                        await update.message.reply_text(f"📥 {downloaded} فایل دانلود شد...")

                except Exception as e:
                    logger.error(f"خطا در دانلود فایل {message.id}: {e}")

        # گزارش نهایی
        report = (
            f"✅ **دانلود کامل شد!**\n\n"
            f"📊 **آمار:**\n"
            f"کل فایل‌های صوتی: {total}\n"
            f"دانلود جدید: {downloaded}\n"
            f"تکراری (رد شده): {skipped}\n"
            f"📁 مسیر ذخیره: `downloads/`"
        )
        await update.message.reply_text(report, parse_mode="Markdown")

    except Exception as e:
        logger.error(f"خطا: {e}")
        await update.message.reply_text(f"❌ خطا: لینک معتبر نیست یا کانال خصوصی است.\n{e}")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cursor.execute("SELECT COUNT(*) FROM downloaded")
    count = cursor.fetchone()[0]
    await update.message.reply_text(f"📊 تعداد فایل‌های دانلود شده: {count}")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ عملیات دانلود لغو شد.")

# ---------- تابع اصلی ----------
def main():
    logger.info("🚀 ربات در حال اجراست...")

    # اطمینان از وجود پوشه دانلود
    os.makedirs("downloads", exist_ok=True)

    # اتصال کلاینت تلگرام
    client.start()

    # راه‌اندازی ربات
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))

    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
