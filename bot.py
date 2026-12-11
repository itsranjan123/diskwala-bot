import os
import re
import json
import requests
from urllib.parse import quote
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Referer": "https://www.diskwala.com/",
    "Origin": "https://www.diskwala.com"
}

def extract_diskwala_video(share_url):
    try:
        # Link se video ID nikalna
        match = re.search(r'diskwala\.com/(?:app|web|share)/([a-zA-Z0-9_-]+)', share_url)
        if not match:
            match = re.search(r'diskwala\.com/([a-zA-Z0-9_-]+)', share_url)
        if not match:
            return None

        video_id = match.group(1)
        session = requests.Session()
        
        # Page fetch karke direct media/m3u8 ya mp4 link dhundhna
        resp = session.get(share_url, headers=HEADERS, timeout=15)
        html = resp.text

        # Direct MP4 ya M3U8 stream pattern check
        mp4_match = re.search(r'(https?://[^\s"\'<>]+?\.mp4[^\s"\'<>]*)', html)
        m3u8_match = re.search(r'(https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*)', html)
        title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
        
        title = title_match.group(1).replace("- DiskWala", "").strip() if title_match else f"DiskWala_Video_{video_id}"

        if mp4_match:
            return {"title": title, "url": mp4_match.group(1).replace("\\u0026", "&"), "type": "MP4 Direct"}
        elif m3u8_match:
            return {"title": title, "url": m3u8_match.group(1).replace("\\u0026", "&"), "type": "HLS Stream"}

        # Agar API endpoint JSON mein chhupa ho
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

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(
        message,
        "Namaste! Mujhe koi bhi DiskWala video link bhejein, main aapko download link dunga."
    )

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    text = message.text.strip()
    if "diskwala.com" not in text:
        bot.reply_to(message, "Kripya ek valid DiskWala link bhejein (jaise https://www.diskwala.com/...).")
        return

    wait_msg = bot.reply_to(message, "Video link nikala ja raha hai, thoda intezar karein...")
    result = extract_diskwala_video(text)

    if result and result.get("url"):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Download / Open Video", url=result["url"]))
        
        caption = (
            f"**Title:** {result['title']}\n"
            f"**Format:** {result['type']}\n\n"
            f"Download karne ke liye niche button par tap karein:"
        )
        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text=caption,
            parse_mode="Markdown",
            reply_markup=markup
        )
    else:
        # Fallback: Web player link option
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Open in Browser", url=text))
        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text="Is link par DiskWala ka app/token protection laga hai, isliye direct link extract nahi ho paya. Niche button se browser mein kholein:",
            reply_markup=markup
        )

print("Bot chal raha hai...")
bot.infinity_polling()
