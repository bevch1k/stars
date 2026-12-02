from pathlib import Path
import sqlite3
from typing import Any
import aiosqlite


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL UNIQUE,
    username TEXT,
    full_name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price_usdt REAL NOT NULL,
    price_gram REAL NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    currency TEXT NOT NULL CHECK (currency IN ('USDT', 'GRAM')),
    amount REAL NOT NULL,
    memo_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'expired')),
    tx_hash TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users (id),
    FOREIGN KEY (product_id) REFERENCES products (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_tx_hash_unique
    ON orders(tx_hash)
    WHERE tx_hash IS NOT NULL;
"""

from app.stars_catalog import STARS_DEFAULT_PRODUCTS

DEFAULT_PRODUCTS = STARS_DEFAULT_PRODUCTS


async def _ensure_products_slug_column(db: aiosqlite.Connection) -> None:
    """Add slug column to existing products table if migrating from earlier schema."""
    async with db.execute("PRAGMA table_info(products);") as cursor:
        columns = {row[1] for row in await cursor.fetchall()}
    if "slug" not in columns:
        await db.execute("ALTER TABLE products ADD COLUMN slug TEXT;")
        await db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_products_slug ON products(slug);")


_UPSERT_PRODUCT_SQL = """
    INSERT INTO products (slug, title, description, price_usdt, price_gram, is_active)
    VALUES (?, ?, ?, ?, 0.0, 1)
    ON CONFLICT(slug) DO UPDATE SET
        title = excluded.title,
        description = excluded.description,
        price_usdt = excluded.price_usdt,
        is_active = 1
"""


async def _seed_default_products(db: aiosqlite.Connection) -> None:
    """Ensure the default services exist in the products table."""
    for slug, title, description, price_usdt in DEFAULT_PRODUCTS:
        await db.execute(_UPSERT_PRODUCT_SQL, (slug, title, description, price_usdt))


async def upsert_product(
    db_path: str,
    slug: str,
    title: str,
    description: str,
    price_usdt: float,
) -> None:
    """Insert or update a dynamic product (e.g., custom TG Stars amount)."""
    async with aiosqlite.connect(db_path) as db:
        await db.execute(_UPSERT_PRODUCT_SQL, (slug, title, description, price_usdt))
        await db.commit()


async def init_db(db_path: str) -> None:
    """Initialize SQLite database schema and seed default products."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.executescript(SCHEMA_SQL)
        await _ensure_products_slug_column(db)
        await _seed_default_products(db)
        await db.commit()


async def upsert_user(
    db_path: str,
    tg_id: int,
    username: str | None,
    full_name: str,
) -> None:
    """Insert a new Telegram user or update their profile fields."""
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """
            INSERT INTO users (tg_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (tg_id, username, full_name),
        )
        await db.commit()


async def get_active_products(db_path: str) -> list[dict[str, Any]]:
    """Return all active products ordered by ID."""
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT id, slug, title, description, price_usdt FROM products WHERE is_active = 1 ORDER BY id ASC;"
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_product_by_id(db_path: str, product_id: int) -> dict[str, Any] | None:
    """Fetch a single active product by ID."""
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT id, slug, title, description, price_usdt FROM products WHERE id = ? AND is_active = 1;",
            (product_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_product_by_slug(db_path: str, slug: str) -> dict[str, Any] | None:
    """Fetch a single active product by slug."""
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT id, slug, title, description, price_usdt FROM products WHERE slug = ? AND is_active = 1;",
            (slug,),
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def create_order(
    db_path: str,
    tg_id: int,
    product_id: int,
    currency: str,
    amount: float,
    memo_code: str,
) -> int:
    """Create a pending payment order for a Telegram user."""
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        async with db.execute("SELECT id FROM users WHERE tg_id = ?;", (tg_id,)) as cursor:
            user_row = await cursor.fetchone()
        if user_row is None:
            raise ValueError(f"User with tg_id={tg_id} not found")

        user_id = user_row[0]
        cursor = await db.execute(
            """
            INSERT INTO orders (user_id, product_id, currency, amount, memo_code, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            (user_id, product_id, currency, amount, memo_code),
        )
        await db.commit()
        return int(cursor.lastrowid)


async def get_order_by_id(db_path: str, order_id: int) -> dict[str, Any] | None:
    """Fetch order details joined with product title and user tg_id."""
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT
                o.id, o.user_id, o.product_id, o.currency, o.amount,
                o.memo_code, o.status, o.tx_hash, o.created_at,
                p.title AS product_title, p.slug AS product_slug,
                u.tg_id AS user_tg_id
            FROM orders o
            JOIN products p ON p.id = o.product_id
            JOIN users u ON u.id = o.user_id
            WHERE o.id = ?;
            """,
            (order_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def mark_order_paid(db_path: str, order_id: int, tx_hash: str) -> bool:
    """Mark a pending order as paid atomically; DB unique index blocks tx_hash replay."""
    async with aiosqlite.connect(db_path) as db:
        try:
            cursor = await db.execute(
                """
                UPDATE orders
                SET status = 'paid', tx_hash = ?
                WHERE id = ? AND status = 'pending';
                """,
                (tx_hash, order_id),
            )
            await db.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            await db.rollback()
            return False
