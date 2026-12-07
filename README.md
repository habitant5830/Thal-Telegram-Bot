# Thal Telegram Bot

A lightweight Python bot for collecting articles from RSS feeds and publishing them to a Telegram channel.

Thal Telegram Bot automates the process of monitoring selected sources, identifying recent articles, and delivering formatted notifications without requiring a continuously running server.

## 📡 Features

- **RSS monitoring** — Collects articles from configured RSS and Atom feeds.
- **Recent article filtering** — Processes entries within a configurable publication window.
- **Telegram publishing** — Sends formatted article notifications directly to a channel.
- **Duplicate prevention** — Uses SQLite to track previously published article links.
- **Automated execution** — Runs through GitHub Actions using `workflow_dispatch`.
- **External scheduling** — Supports services such as cron-job.org for scheduled workflow triggers.
- **Lightweight architecture** — No dedicated server or continuously running process required.

## ⚙️ Technology

- Python
- Telegram Bot API
- Feedparser
- Requests
- SQLite
- GitHub Actions

## 🔧 Configuration

The bot uses environment variables for its Telegram credentials:

| Variable             | Description                                 |
| -------------------- | ------------------------------------------- |
| `TELEGRAM_BOT_TOKEN` | Telegram bot API token                      |
| `TELEGRAM_CHAT_ID`   | Destination Telegram channel ID or username |

For local execution, credentials can be provided through a `.env` file.

For GitHub Actions, configure both values as repository secrets.

See `.env.example` for the expected configuration format.

## 🔄 How it works

1. The bot retrieves entries from the configured RSS feeds.
2. Recent articles are selected based on their publication dates.
3. Previously published links are skipped using SQLite.
4. New articles are formatted and sent to the configured Telegram channel.
5. Publication history is updated and persisted between executions.

GitHub Actions handles execution, while an external scheduler can trigger the workflow through its `workflow_dispatch` event.

## 💻 Running locally

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Configure the required environment variables, then execute:

```bash
python bot.py
```

## 🚀 Automation

The repository includes a GitHub Actions workflow that can be triggered manually or through an external scheduling service.

The workflow executes the bot and commits the updated SQLite database to preserve publication history between runs.

## 📄 License

See the [LICENSE](LICENSE) file for licensing information.
