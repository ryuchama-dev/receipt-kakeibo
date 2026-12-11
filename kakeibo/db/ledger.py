"""記帳係：確認済みのレシートを SQLite に登録する。AI は使わない。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from kakeibo.agents.schemas import ClassifiedReceipt

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"


class DuplicateReceipt(Exception):
    """同じ店・同じ日・同じ合計のレシートがもう登録されている。"""


class Ledger:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_db(self) -> None:
        """schema.sql を流す（何度実行しても大丈夫）。"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    def categories(self) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT name FROM categories ORDER BY id").fetchall()
        return [r[0] for r in rows]

    def is_duplicate(self, receipt: ClassifiedReceipt) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM receipts WHERE store IS ? AND purchased_at IS ? AND total IS ?",
                (receipt.store, receipt.purchased_at, receipt.total),
            ).fetchone()
        return row is not None

    def record(self, receipt: ClassifiedReceipt, image_path: str | None = None) -> int:
        """レシート1枚と品目を1つのトランザクションで登録し、receipts.id を返す。"""
        conn = self.connect()
        try:
            with conn:
                category_ids = dict(conn.execute("SELECT name, id FROM categories").fetchall())
                try:
                    cur = conn.execute(
                        "INSERT INTO receipts (store, purchased_at, total, image_path, status)"
                        " VALUES (?, ?, ?, ?, 'confirmed')",
                        (receipt.store, receipt.purchased_at, receipt.total, image_path),
                    )
                except sqlite3.IntegrityError as e:
                    raise DuplicateReceipt(str(e)) from e
                receipt_id = cur.lastrowid
                conn.executemany(
                    "INSERT INTO items (receipt_id, name, price, category_id) VALUES (?, ?, ?, ?)",
                    [
                        (receipt_id, it.name, it.price, category_ids.get(it.category))
                        for it in receipt.items
                    ],
                )
            return receipt_id
        finally:
            conn.close()
