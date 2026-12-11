import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, BotCommand

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is missing!")

bot = telebot.TeleBot(BOT_TOKEN)

class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"DiskWala Bot is running!")

    def log_message(self, format, *args):
        return

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

try:
    bot.set_my_commands([
        BotCommand("start", "Bot ko chalu karein"),
        BotCommand("download", "DiskWala link se video download karein"),
        BotCommand("help", "Bot use karne ka tarika dekhein")
    ])
except Exception as e:
    print(f"Command registration warning: {e}")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Referer": "https://www.diskwala.com/",
    "Origin": "https://www.diskwala.com"
}

def extract_diskwala_video(share_url):
    try:
        match = re.search(r'diskwala\.com/(?:app|web|share)/([a-zA-Z0-9_-]+)', share_url)
        if not match:
            match = re.search(r'diskwala\.com/([a-zA-Z0-9_-]+)', share_url)
        if not match:
            return None

        video_id = match.group(1)
        session = requests.Session()
        resp = session.get(share_url, headers=HEADERS, timeout=15)
        html = resp.text

        mp4_match = re.search(r'(https?://[^\s"\'<>]+?\.mp4[^\s"\'<>]*)', html)
        m3u8_match = re.search(r'(https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*)', html)
        title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)

        title = title_match.group(1).replace("- DiskWala", "").strip() if title_match else f"DiskWala_Video_{video_id}"

        if mp4_match:
            return {"title": title, "url": mp4_match.group(1).replace("\\u0026", "&"), "type": "MP4 Direct"}
        elif m3u8_match:
            return {"title": title, "url": m3u8_match.group(1).replace("\\u0026", "&"), "type": "HLS Stream"}

        api_url = f"https://api.diskwala.com/api/v1/file/info?id={video_id}"
        api_resp = session.get(api_url, headers=HEADERS, timeout=10)
        if api_resp.status_code == 200:
            data = api_resp.json()
            dl = data.get("data", {}).get("downloadUrl") or data.get("download_url")
            if dl:
                return {"title": data.get("data", {}).get("name", title), "url": dl, "type": "Direct Link"}

        return None
    except Exception:
        return None

def process_link(message, url):
    wait_msg = bot.reply_to(message, "Video link check ho raha hai, thoda intezar karein...")
    result = extract_diskwala_video(url)

    if result and result.get("url"):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Download Video", url=result["url"]))

        caption = (
            f"**Title:** {result['title']}\n"
            f"**Format:** {result['type']}\n\n"
            f"Download karne ke liye niche button par click karein:"
        )
        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text=caption,
            parse_mode="Markdown",
            reply_markup=markup
        )
    else:
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Open in Browser", url=url))
        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text="Is link par DiskWala ka protection laga hai, direct download link extract nahi ho paya. Niche button se browser mein kholein:",
            reply_markup=markup
        )

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(
        message,
        "Namaste! Mujhe koi bhi DiskWala video link bhejein (ya `/download link` likhein), main aapko download option dunga.",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['help'])
def send_help(message):
    bot.reply_to(
        message,
        "**Use karne ka tarika:**\n1. DiskWala app ya website se video ka link copy karein.\n2. Yahan seedha link paste karke send karein.\n3. Bot aapko **Download Video** button dega.",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['download'])
def download_command(message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or "diskwala.com" not in parts[1]:
        bot.reply_to(message, "Command ke saath link bhi bhejein. Jaise:\n`/download https://www.diskwala.com/...`", parse_mode="Markdown")
        return
    process_link(message, parts[1].strip())

@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    if not message.text:
        return
    text = message.text.strip()
    if "diskwala.com" in text:
        url_match = re.search(r'(https?://[^\s]*diskwala\.com[^\s]*)', text)
        if url_match:
            process_link(message, url_match.group(1))
        else:
            bot.reply_to(message, "Valid DiskWala link nahi mila.")
    else:
        bot.reply_to(message, "Kripya DiskWala video ka link bhejein.")

if __name__ == "__main__":
    threading.Thread(target=run_health_server, daemon=True).start()
    print("Bot chal raha hai...")
    bot.infinity_polling(skip_pending=True)
