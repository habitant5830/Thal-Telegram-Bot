from html import escape, unescape
from html.parser import HTMLParser
import os
import feedparser
import sqlite3
import logging
import requests
from dotenv import load_dotenv

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

load_dotenv()

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

FEEDS = [
    "https://www.omgubuntu.co.uk/feed",
    "https://www.phoronix.com/rss.php",
    "https://lwn.net/headlines/newrss",
    "https://www.gamingonlinux.com/article_rss.php",
    "https://archlinux.org/feeds/news/",
    "https://bits.debian.org/feeds/atom.xml",
]

POSTING_WINDOW_HOURS = 24
DB_PATH = "bot.db"


def validate_config():
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be configured."
        )

def publish_message(message):
    endpoint = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }

    try:
        response = requests.post(
            endpoint,
            data=payload,
            timeout=15,
        )
        response.raise_for_status()
        result = response.json()

    except (requests.RequestException, ValueError):
        logging.error("Telegram message delivery failed.")
        return False

    if not result.get("ok"):
        logging.error(
            "Telegram API rejected the message: %s",
            result.get("description", "Unknown error"),
        )
        return False

    logging.info("Telegram message published successfully.")
    return True

def init_db():
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS posted_links (
                link TEXT PRIMARY KEY,
                posted_at TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending'
            )
        """)


def reserve_link(link):
    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO posted_links (link, posted_at)
            VALUES (?, ?)
            """,
            (link, datetime.now(timezone.utc).isoformat()),
        )

        return cursor.rowcount == 1


def mark_as_posted(link):
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            UPDATE posted_links
            SET state = 'posted'
            WHERE link = ?
            """,
            (link,),
        )


def release_link(link):
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            DELETE FROM posted_links
            WHERE link = ? AND state = 'pending'
            """,
            (link,),
        )

def main():
    validate_config()
    init_db()

    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=POSTING_WINDOW_HOURS
    )

    for feed_url in FEEDS:
        process_feed(feed_url, cutoff)

def fetch_feed(url):
    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()

    except requests.RequestException as exc:
        logging.warning("Failed to fetch feed %s: %s", url, exc)
        return None

    parsed_feed = feedparser.parse(response.content)

    if parsed_feed.bozo:
        logging.warning(
            "Feed parsing issue for %s: %s",
            url,
            parsed_feed.bozo_exception,
        )

    return parsed_feed

def parse_publication_date(entry):
    parsed_tuple = entry.get("published_parsed") or entry.get("updated_parsed")

    if parsed_tuple:
        return datetime(*parsed_tuple[:6], tzinfo=timezone.utc)

    date_text = entry.get("published") or entry.get("updated")

    if not date_text:
        return None

    try:
        parsed_date = parsedate_to_datetime(date_text)
    except (TypeError, ValueError, OverflowError):
        try:
            parsed_date = datetime.fromisoformat(
                date_text.replace("Z", "+00:00")
            )
        except (TypeError, ValueError):
            return None

    if parsed_date.tzinfo is None:
        parsed_date = parsed_date.replace(tzinfo=timezone.utc)

    return parsed_date.astimezone(timezone.utc)

def get_recent_entries(parsed_feed, cutoff):
    for entry in parsed_feed.entries:
        published_at = parse_publication_date(entry)

        if published_at is None:
            continue

        if published_at >= cutoff:
            yield entry

class SummaryParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean_summary(value):
    parser = SummaryParser()
    parser.feed(value)
    parser.close()

    text = " ".join(parser.parts)
    return " ".join(unescape(text).split())

def format_article(entry, source):
    title = escape(entry.get("title", "Untitled article").strip())
    link = entry.get("link", "").strip()

    if not link:
        return None

    summary = clean_summary(entry.get("summary", ""))

    if len(summary) > 300:
        summary = summary[:297].rsplit(" ", 1)[0] + "..."

    source = escape(source or "Linux & Open Source")
    safe_link = escape(link, quote=True)

    lines = [
        f"📰 <b>{title}</b>",
        "",
        f"📡 <i>{source}</i>",
    ]

    if summary:
        lines.extend(["", escape(summary)])

    lines.extend([
        "",
        f'🔗 <a href="{safe_link}">Read full article</a>'
    ])

    return "\n".join(lines)

def process_feed(url, cutoff):
    parsed_feed = fetch_feed(url)

    if parsed_feed is None:
        return

    source = parsed_feed.feed.get("title", "Linux & Open Source")

    for entry in get_recent_entries(parsed_feed, cutoff):
        link = entry.get("link", "").strip()

        if not link:
            continue

        if not reserve_link(link):
            logging.info("Skipping previously processed article: %s", link)
            continue

        message = format_article(entry, source)

        if message is None:
            release_link(link)
            continue

        if publish_message(message):
            mark_as_posted(link)
        else:
            release_link(link)

if __name__ == "__main__":
    main()