# Dialysis Education Bot

A Persian-language educational chatbot for people receiving dialysis, with a web admin panel for managing lessons, categories, and broadcasts. The bot defaults to Bale and can be configured to use the Telegram Bot API.

## Requirements

- Python 3.12 or later and [uv](https://docs.astral.sh/uv/).
- A bot token from Telegram or Bale.

## Local setup

From the repository root, install the dependencies and create your local configuration.

```powershell
uv sync
Copy-Item .env.example .env
```

In `.env`, set `ADMIN_USERNAME` and `ADMIN_PASSWORD` for the admin panel and use a long random value for `SECRET_KEY`. Keep `ADMIN_COOKIE_SECURE=false` for local HTTP. Set it to `true` when the admin panel is served over HTTPS. Keep `.env` and your bot token private.

### Connect to Telegram

1. Open [@BotFather](https://t.me/BotFather) in Telegram and send `/newbot`. Follow the prompts to choose a display name and username, then copy the bot token. See [Telegram's bot creation guide](https://core.telegram.org/bots/features#creating-a-new-bot).
2. Set these values in the same `.env` file. Replace the placeholder with the BotFather token. The project uses the existing `BALE_` setting names for both platforms.

   ```dotenv
   BALE_BOT_TOKEN=YOUR_BOTFATHER_TOKEN
   BALE_API_BASE=https://api.telegram.org
   ```

3. If you already run a Bale instance, give Telegram its own database so each platform has its own subscriber list. For local SQLite, set `DATABASE_URL=sqlite+aiosqlite:///./dialysis-telegram.db` for the Telegram instance before running migrations.
4. Initialize the database and run the bot as shown below. Open your new bot's chat in Telegram and send `/start`. It should reply with the Persian lesson menu. Keep one polling process running per token. If the token was previously used with a webhook, remove the webhook before starting polling. See [Telegram's polling documentation](https://core.telegram.org/bots/api#getupdates).

The bot and the admin panel must use the same settings for a given instance because the admin panel uses them to send broadcasts.

### Connect to Bale

Create a bot in Bale and put its token in `BALE_BOT_TOKEN`. Omit `BALE_API_BASE` to use the default Bale endpoint, `https://tapi.bale.ai`. After starting the bot, open its chat in Bale and send `/start`.

### Initialize the database

```powershell
uv run alembic upgrade head
uv run python scripts/seed_content.py
```

The seed script imports 11 categories and 47 lessons from [`data/content_seed.json`](data/content_seed.json). It skips any database that already has categories.

### Run the bot and admin panel

Open two terminals in the repository root. Both processes use the same database and media directory.

**Terminal 1 · Bot**

```powershell
uv run python -m bot.main
```

**Terminal 2 · Admin panel**

```powershell
uv run uvicorn admin.main:app --reload
```

Open the [local admin panel](http://127.0.0.1:8000/admin) and sign in with `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

## Manage lessons and broadcasts

1. In the admin panel, create categories and select a parent when creating a subcategory.
2. Add lessons to categories with no subcategories. Each lesson can contain text, a photo, a video, and an audio file. Use the edit link in the content list to update an existing lesson.
3. Send `/start` in your bot's chat to open the lesson menu and browse categories.
4. To send a broadcast, compose a message with text, media, or both. You can add buttons that show a custom pop-up response when tapped. Send to all subscribers or a selected group, then track delivery in the broadcast history.

## Current limitations

- The admin panel lists categories with their full paths and supports filtering by parent. Empty a category of subcategories and lessons before deleting it.
- An admin restart interrupts an in-progress broadcast. Interrupted broadcasts require manual follow-up.
- One administrator account is configured through `.env`.
- The bot uses long polling. Webhook deployment is outside the current setup.
- Lessons support up to one file per media type. The lesson text provides the description for its attachments. Replaced or removed files remain under `media/`.
- Use [`send_media`](bot/media.py) for uploads. It handles the multipart format required by Bale and attaches keyboards in a separate API call.
