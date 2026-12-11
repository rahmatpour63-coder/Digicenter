import sqlite3
from contextlib import closing
from pathlib import Path

from config import DB_PATH


def init_db(db_path: Path = DB_PATH) -> None:
    """Initialize SQLite database for deduplicating published Digikala products."""
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS published_products (
                    digikala_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    affiliate_url TEXT NOT NULL,
                    price_toman INTEGER DEFAULT 0,
                    published_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )


def is_published(digikala_id: str, db_path: Path = DB_PATH) -> bool:
    """Return True if the product ID has already been published."""
    with closing(sqlite3.connect(db_path)) as conn:
        cur = conn.execute(
            "SELECT 1 FROM published_products WHERE digikala_id = ? LIMIT 1",
            (str(digikala_id),),
        )
        return cur.fetchone() is not None


def mark_published(
    digikala_id: str,
    title: str,
    affiliate_url: str,
    price_toman: int = 0,
    db_path: Path = DB_PATH,
) -> None:
    """Record a product as published in SQLite."""
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO published_products (digikala_id, title, affiliate_url, price_toman)
                VALUES (?, ?, ?, ?)
                """,
                (str(digikala_id), title, affiliate_url, int(price_toman)),
            )
