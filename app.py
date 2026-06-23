import asyncio
import sqlite3
import os
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.network.connection import ConnectionTcpMTProxyRandomizedIntermediate

# ========== USER CONFIGURATION ==========
API_ID = 39242275
API_HASH = 'a66c4182aa03a47772a3f18064c31b0a'
PHONE = '+989352200168'

# ========== PROXY SETTINGS ==========
# Set USE_PROXY = False if you are using a VPN (recommended)
# Set USE_PROXY = True and provide valid MTProto proxy details if you don't have VPN
USE_PROXY = False

# Only needed if USE_PROXY = True
PROXY_SERVER = "example.com"
PROXY_PORT = 443
PROXY_SECRET = "your_secret_here"
# ======================================

DB_NAME = 'channels.db'
DOWNLOAD_DIR = 'downloads'
MAX_RETRIES = 5
TIMEOUT = 90

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS channels (
        url TEXT PRIMARY KEY,
        last_msg INTEGER DEFAULT 0
    )''')
    conn.commit()
    conn.close()

def add_channel(url):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO channels (url) VALUES (?)", (url,))
    conn.commit()
    conn.close()
    print(f"✅ Channel {url} added.")

def list_channels():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT url, last_msg FROM channels")
    rows = c.fetchall()
    conn.close()
    if not rows:
        print("No channels found.")
    for url, last in rows:
        print(f"📢 {url} (Last message: {last})")

async def create_client():
    if USE_PROXY:
        return TelegramClient(
            'session', API_ID, API_HASH,
            connection=ConnectionTcpMTProxyRandomizedIntermediate,
            proxy=(PROXY_SERVER, PROXY_PORT, PROXY_SECRET),
            timeout=TIMEOUT
        )
    else:
        return TelegramClient('session', API_ID, API_HASH, timeout=TIMEOUT)

async def connect_with_retry():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            client = await create_client()
            await client.start(PHONE)
            print(f"✅ Connected (attempt {attempt})")
            return client
        except Exception as e:
            print(f"⚠️ Attempt {attempt} failed: {e}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(5 * attempt)
    print("❌ Cannot connect. Please check your VPN or proxy.")
    return None

async def download_new(channel_url, last_msg):
    client = await connect_with_retry()
    if not client:
        return last_msg
    try:
        entity = await client.get_entity(channel_url)
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        new_last = last_msg
        count = 0
        async for msg in client.iter_messages(entity, offset_id=last_msg):
            if msg.id <= last_msg:
                break
            if msg.media:
                try:
                    path = await msg.download_media(file=DOWNLOAD_DIR)
                    if path:
                        count += 1
                        print(f"🎵 Downloaded: {os.path.basename(path)}")
                except Exception as e:
                    print(f"⚠️ Download error for {msg.id}: {e}")
            if msg.id > new_last:
                new_last = msg.id
        print(f"📊 From {channel_url}: {count} new file(s).")
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE channels SET last_msg = ? WHERE url = ?", (new_last, channel_url))
        conn.commit()
        conn.close()
    except FloodWaitError as e:
        print(f"⏳ Flood wait: {e.seconds} seconds. Sleeping...")
        await asyncio.sleep(e.seconds)
    except Exception as e:
        print(f"❌ Error processing {channel_url}: {e}")
    finally:
        await client.disconnect()
    return new_last

async def main():
    init_db()
    while True:
        print("\n--- Main Menu ---")
        print("1. Add channel")
        print("2. List channels")
        print("3. Start download")
        print("4. Exit")
        choice = input("Choose: ").strip()
        if choice == '1':
            url = input("Channel link (e.g., https://t.me/username): ").strip()
            add_channel(url)
        elif choice == '2':
            list_channels()
        elif choice == '3':
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT url, last_msg FROM channels")
            channels = c.fetchall()
            conn.close()
            if not channels:
                print("⚠️ No channels registered.")
                continue
            for url, last in channels:
                print(f"\n🔍 Checking {url}")
                await download_new(url, last)
            print("✅ All channels processed.")
        elif choice == '4':
            print("👋 Goodbye.")
            break
        else:
            print("❌ Invalid choice.")

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Stopped by user.")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")