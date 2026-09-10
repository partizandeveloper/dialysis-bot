"""Load data/content_seed.json into the database as Category + Content rows.

Safe to run once on a fresh database (local SQLite or the server's Postgres —
whatever DATABASE_URL in .env points to). Does nothing if categories already
exist, so it won't silently duplicate content if run twice by mistake.

Usage:
    uv run python scripts/seed_content.py
"""
import asyncio
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import async_session
from app.models import Category, Content
from sqlalchemy import func, select

SEED_FILE = PROJECT_ROOT / "data" / "content_seed.json"


async def main() -> None:
    categories = json.loads(SEED_FILE.read_text(encoding="utf-8"))

    async with async_session() as session:
        existing = (await session.execute(select(func.count()).select_from(Category))).scalar_one()
        if existing:
            print(f"Database already has {existing} categories — not touching it. "
                  f"Delete them first in the admin panel if you want to reseed.")
            return

        total_items = 0
        for cat_sort, c in enumerate(categories):
            category = Category(
                title=f"{c['em']} {c['name']}", sort_order=cat_sort, is_active=True
            )
            session.add(category)
            await session.flush()  # need category.id for the content rows below

            for item_sort, it in enumerate(c["items"]):
                session.add(Content(
                    category_id=category.id,
                    title=it["t"],
                    text_body=it["body"].strip(),
                    sort_order=item_sort,
                    is_active=True,
                ))
                total_items += 1

        await session.commit()
        print(f"Inserted {len(categories)} categories and {total_items} content items.")


if __name__ == "__main__":
    asyncio.run(main())
