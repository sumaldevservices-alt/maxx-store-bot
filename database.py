import sqlite3
import asyncio
from typing import Optional, List, Dict, Any
from config import DB_PATH, DEFAULT_UPI_ID, DEFAULT_PAYEE_NAME


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _init_db_sync():
    with _get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stock_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            is_sold INTEGER DEFAULT 0,
            sold_to_user_id INTEGER,
            order_id INTEGER,
            sold_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            username TEXT,
            product_id INTEGER NOT NULL REFERENCES products(id),
            amount REAL NOT NULL,
            status TEXT DEFAULT 'PENDING',
            utr TEXT UNIQUE,
            stock_item_id INTEGER REFERENCES stock_items(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS used_utrs (
            utr TEXT PRIMARY KEY,
            order_id INTEGER,
            user_id INTEGER,
            amount REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('upi_id', ?)",
            (DEFAULT_UPI_ID,),
        )
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('payee_name', ?)",
            (DEFAULT_PAYEE_NAME,),
        )
        conn.commit()


async def init_db():
    await asyncio.to_thread(_init_db_sync)


def _get_setting_sync(key: str, default: str) -> str:
    with _get_connection() as conn:
        cur = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cur.fetchone()
        return row["value"] if row else default


async def get_setting(key: str, default: str = "") -> str:
    return await asyncio.to_thread(_get_setting_sync, key, default)


def _set_setting_sync(key: str, value: str):
    with _get_connection() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


async def set_setting(key: str, value: str):
    await asyncio.to_thread(_set_setting_sync, key, value)


def _record_user_sync(user_id: int, username: Optional[str], first_name: Optional[str]):
    with _get_connection() as conn:
        conn.execute(
            """INSERT INTO users (user_id, username, first_name)
               VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                   username = excluded.username,
                   first_name = excluded.first_name,
                   last_active = CURRENT_TIMESTAMP""",
            (user_id, username or "", first_name or ""),
        )
        conn.commit()


async def record_user(user_id: int, username: Optional[str], first_name: Optional[str]):
    await asyncio.to_thread(_record_user_sync, user_id, username, first_name)


def _get_all_user_ids_sync() -> List[int]:
    with _get_connection() as conn:
        cur = conn.execute("SELECT user_id FROM users")
        return [r["user_id"] for r in cur.fetchall()]


async def get_all_user_ids() -> List[int]:
    return await asyncio.to_thread(_get_all_user_ids_sync)


def _add_product_sync(name: str, description: str, price: float, category_id: Optional[int]) -> int:
    with _get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO products (name, description, price, category_id) VALUES (?, ?, ?, ?)",
            (name, description, price, category_id),
        )
        conn.commit()
        return cur.lastrowid


async def add_product(name: str, description: str, price: float, category_id: Optional[int] = None) -> int:
    return await asyncio.to_thread(_add_product_sync, name, description, price, category_id)


def _delete_product_sync(product_id: int) -> bool:
    with _get_connection() as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
        return cur.rowcount > 0


async def delete_product(product_id: int) -> bool:
    return await asyncio.to_thread(_delete_product_sync, product_id)


def _get_products_sync() -> List[Dict[str, Any]]:
    with _get_connection() as conn:
        cur = conn.execute("""
            SELECT p.id, p.name, p.description, p.price, p.created_at,
                   COUNT(CASE WHEN s.is_sold = 0 THEN 1 END) AS stock_count
            FROM products p
            LEFT JOIN stock_items s ON p.id = s.product_id
            GROUP BY p.id
            ORDER BY p.id ASC
        """)
        return [dict(r) for r in cur.fetchall()]


async def get_products() -> List[Dict[str, Any]]:
    return await asyncio.to_thread(_get_products_sync)


def _get_product_sync(product_id: int) -> Optional[Dict[str, Any]]:
    with _get_connection() as conn:
        cur = conn.execute("""
            SELECT p.id, p.name, p.description, p.price, p.created_at,
                   COUNT(CASE WHEN s.is_sold = 0 THEN 1 END) AS stock_count
            FROM products p
            LEFT JOIN stock_items s ON p.id = s.product_id
            WHERE p.id = ?
            GROUP BY p.id
        """, (product_id,))
        row = cur.fetchone()
        return dict(row) if row else None


async def get_product(product_id: int) -> Optional[Dict[str, Any]]:
    return await asyncio.to_thread(_get_product_sync, product_id)


def _add_stock_items_sync(product_id: int, items: List[str]) -> int:
    added = 0
    with _get_connection() as conn:
        for item in items:
            clean = item.strip()
            if clean:
                conn.execute(
                    "INSERT INTO stock_items (product_id, content) VALUES (?, ?)",
                    (product_id, clean),
                )
                added += 1
        conn.commit()
    return added


async def add_stock_items(product_id: int, items: List[str]) -> int:
    return await asyncio.to_thread(_add_stock_items_sync, product_id, items)


def _create_order_sync(order_code: str, user_id: int, username: str, product_id: int, amount: float) -> int:
    with _get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO orders (order_code, user_id, username, product_id, amount, status) VALUES (?, ?, ?, ?, ?, 'PENDING')",
            (order_code, user_id, username or "", product_id, amount),
        )
        conn.commit()
        return cur.lastrowid


async def create_order(order_code: str, user_id: int, username: str, product_id: int, amount: float) -> int:
    return await asyncio.to_thread(_create_order_sync, order_code, user_id, username, product_id, amount)


def _get_pending_order_for_user_sync(user_id: int) -> Optional[Dict[str, Any]]:
    with _get_connection() as conn:
        cur = conn.execute("""
            SELECT o.id, o.order_code, o.user_id, o.username, o.product_id, o.amount, o.status, o.created_at,
                   p.name AS product_name
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.user_id = ? AND o.status = 'PENDING'
            ORDER BY o.id DESC
            LIMIT 1
        """, (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None


async def get_pending_order_for_user(user_id: int) -> Optional[Dict[str, Any]]:
    return await asyncio.to_thread(_get_pending_order_for_user_sync, user_id)


def _cancel_pending_orders_for_user_sync(user_id: int):
    with _get_connection() as conn:
        conn.execute(
            "UPDATE orders SET status = 'CANCELLED' WHERE user_id = ? AND status = 'PENDING'",
            (user_id,),
        )
        conn.commit()


async def cancel_pending_orders_for_user(user_id: int):
    await asyncio.to_thread(_cancel_pending_orders_for_user_sync, user_id)


def _is_utr_used_sync(utr: str) -> bool:
    with _get_connection() as conn:
        cur = conn.execute("SELECT 1 FROM used_utrs WHERE utr = ?", (utr.strip(),))
        return cur.fetchone() is not None


async def is_utr_used(utr: str) -> bool:
    return await asyncio.to_thread(_is_utr_used_sync, utr)


def _complete_order_and_claim_stock_sync(order_id: int, utr: str) -> Optional[str]:
    clean_utr = utr.strip()
    with _get_connection() as conn:
        cur = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cur.fetchone()
        if not order or order["status"] != "PENDING":
            return None

        # Find 1 available stock
        cur = conn.execute(
            "SELECT id, content FROM stock_items WHERE product_id = ? AND is_sold = 0 ORDER BY id ASC LIMIT 1",
            (order["product_id"],),
        )
        stock = cur.fetchone()
        if not stock:
            return None

        stock_id = stock["id"]
        content = stock["content"]

        # Mark stock as sold
        conn.execute(
            "UPDATE stock_items SET is_sold = 1, sold_to_user_id = ?, order_id = ?, sold_at = CURRENT_TIMESTAMP WHERE id = ?",
            (order["user_id"], order_id, stock_id),
        )

        # Record UTR
        conn.execute(
            "INSERT INTO used_utrs (utr, order_id, user_id, amount) VALUES (?, ?, ?, ?)",
            (clean_utr, order_id, order["user_id"], order["amount"]),
        )

        # Complete Order
        conn.execute(
            "UPDATE orders SET status = 'COMPLETED', utr = ?, stock_item_id = ?, completed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (clean_utr, stock_id, order_id),
        )

        conn.commit()
        return content


async def complete_order_and_claim_stock(order_id: int, utr: str) -> Optional[str]:
    return await asyncio.to_thread(_complete_order_and_claim_stock_sync, order_id, utr)


def _get_user_orders_sync(user_id: int, limit: int) -> List[Dict[str, Any]]:
    with _get_connection() as conn:
        cur = conn.execute("""
            SELECT o.id, o.order_code, o.amount, o.status, o.utr, o.created_at,
                   p.name AS product_name, s.content AS delivered_content
            FROM orders o
            JOIN products p ON o.product_id = p.id
            LEFT JOIN stock_items s ON o.stock_item_id = s.id
            WHERE o.user_id = ?
            ORDER BY o.id DESC
            LIMIT ?
        """, (user_id, limit))
        return [dict(r) for r in cur.fetchall()]


async def get_user_orders(user_id: int, limit: int = 5) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(_get_user_orders_sync, user_id, limit)


def _get_store_stats_sync() -> Dict[str, Any]:
    with _get_connection() as conn:
        total_users = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
        total_products = conn.execute("SELECT COUNT(*) AS total FROM products").fetchone()["total"]
        active_stock = conn.execute("SELECT COUNT(*) AS total FROM stock_items WHERE is_sold = 0").fetchone()["total"]
        row = conn.execute("SELECT COUNT(*) AS total_orders, COALESCE(SUM(amount), 0) AS total_revenue FROM orders WHERE status = 'COMPLETED'").fetchone()

        return {
            "total_users": total_users,
            "total_products": total_products,
            "active_stock": active_stock,
            "total_orders": row["total_orders"],
            "total_revenue": row["total_revenue"],
        }


async def get_store_stats() -> Dict[str, Any]:
    return await asyncio.to_thread(_get_store_stats_sync)
