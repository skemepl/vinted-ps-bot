import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

class Database:
    def __init__(self, db_path: str = "seen_items.db"):
        self.is_memory = (db_path == ":memory:")
        self.db_path = ":memory:" if self.is_memory else Path(db_path)
        self._conn = sqlite3.connect(":memory:") if self.is_memory else None
        self._init_db()

    def _get_connection(self):
        if self.is_memory and self._conn is not None:
            return self._conn
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS seen_items (
                    item_id INTEGER PRIMARY KEY,
                    title TEXT,
                    price REAL,
                    url TEXT,
                    target_name TEXT,
                    is_free_shipping INTEGER DEFAULT 0,
                    final_price REAL DEFAULT 0,
                    seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS active_deals (
                    item_id INTEGER PRIMARY KEY,
                    target_name TEXT,
                    title TEXT,
                    price REAL,
                    currency TEXT DEFAULT 'PLN',
                    final_price REAL DEFAULT 0.0,
                    url TEXT,
                    checkout_url TEXT,
                    is_steal INTEGER DEFAULT 0,
                    is_free_shipping INTEGER DEFAULT 0,
                    is_bundle INTEGER DEFAULT 0,
                    discount_pct INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS bot_state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

            # Migracje dla seen_items
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(seen_items)")
            columns = [col[1] for col in cursor.fetchall()]
            if "is_free_shipping" not in columns:
                cursor.execute("ALTER TABLE seen_items ADD COLUMN is_free_shipping INTEGER DEFAULT 0")
            if "final_price" not in columns:
                cursor.execute("ALTER TABLE seen_items ADD COLUMN final_price REAL DEFAULT 0")
            conn.commit()

    def is_item_seen(self, item_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM seen_items WHERE item_id = ?", (item_id,))
            return cursor.fetchone() is not None

    def mark_item_seen(self, item_id: int, title: str, price: float, url: str, target_name: str, is_free_shipping: bool = False, final_price: float = 0.0):
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO seen_items (item_id, title, price, url, target_name, is_free_shipping, final_price, seen_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (item_id, title, price, url, target_name, 1 if is_free_shipping else 0, final_price, datetime.now().isoformat()))
            conn.commit()

    def save_deal(self, item_id: int, target_name: str, title: str, price: float, currency: str,
                  final_price: float, url: str, checkout_url: str, is_steal: bool = False,
                  is_free_shipping: bool = False, is_bundle: bool = False, discount_pct: int = 0):
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO active_deals (
                    item_id, target_name, title, price, currency, final_price,
                    url, checkout_url, is_steal, is_free_shipping, is_bundle, discount_pct, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item_id, target_name, title, price, currency, final_price,
                url, checkout_url, 1 if is_steal else 0, 1 if is_free_shipping else 0,
                1 if is_bundle else 0, discount_pct, datetime.now().isoformat()
            ))
            conn.commit()

    def get_top_deals(self, limit: int = 15) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM active_deals
                ORDER BY is_steal DESC, discount_pct DESC, final_price ASC, created_at DESC
                LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def get_seen_count(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM seen_items")
            return cursor.fetchone()[0]

    def get_state(self, key: str) -> Optional[str]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM bot_state WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else None

    def set_state(self, key: str, value: str):
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO bot_state (key, value)
                VALUES (?, ?)
            """, (key, value))
            conn.commit()
