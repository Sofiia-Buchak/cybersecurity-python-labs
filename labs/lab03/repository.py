import sqlite3
from contextlib import closing
from typing import Any

from .database import get_connection

def dict_factory(cursor: sqlite3.Cursor, row: tuple) -> dict:
    """Перетворює рядки бази даних на словники для зручної роботи з Pydantic."""
    fields = [column[0] for column in cursor.description]
    return {key: value for key, value in zip(fields, row)}

# ==========================================
# ОПЕРАЦІЇ З КАТЕГОРІЯМИ
# ==========================================

def get_categories() -> list[dict]:
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        return conn.execute("SELECT id, name FROM categories ORDER BY id ASC").fetchall()

def create_category(name: str) -> dict:
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        with conn:  # Транзакція
            cursor = conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
            return conn.execute("SELECT id, name FROM categories WHERE id = ?", (cursor.lastrowid,)).fetchone()

def delete_category(category_id: int) -> bool:
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            return cursor.rowcount > 0

# ==========================================
# ОПЕРАЦІЇ ІЗ ЗАПИСАМИ (RECORDS)
# ==========================================

def get_record(record_id: int) -> dict | None:
    query = """
        SELECT r.id, r.code, r.title, r.category_id, r.value, r.status, c.name as category_name
        FROM records r
        JOIN categories c ON r.category_id = c.id
        WHERE r.id = ?
    """
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        return conn.execute(query, (record_id,)).fetchone()

def get_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0
) -> list[dict]:
    query = """
        SELECT r.id, r.code, r.title, r.category_id, r.value, r.status, c.name as category_name
        FROM records r
        JOIN categories c ON r.category_id = c.id
        WHERE 1=1
    """
    params: list[Any] = []
    
    if category_id is not None:
        query += " AND r.category_id = ?"
        params.append(category_id)
    if status is not None:
        query += " AND r.status = ?"
        params.append(status)
    if min_value is not None:
        query += " AND r.value >= ?"
        params.append(min_value)
    if q is not None:
        query += " AND instr(r.title, ?) > 0"
        params.append(q)
        
    query += " ORDER BY r.id ASC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        return conn.execute(query, params).fetchall()

def create_record(data: dict) -> dict:
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        with conn:
            cursor = conn.execute(
                "INSERT INTO records (code, title, category_id, value, status) VALUES (?, ?, ?, ?, ?)",
                (data["code"], data["title"], data["category_id"], data["value"], data["status"])
            )
            return get_record_internal(conn, cursor.lastrowid)

def update_record(record_id: int, data: dict) -> bool:
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                """
                UPDATE records 
                SET code = ?, title = ?, category_id = ?, value = ?, status = ? 
                WHERE id = ?
                """,
                (data["code"], data["title"], data["category_id"], data["value"], data["status"], record_id)
            )
            return cursor.rowcount > 0

def delete_record(record_id: int) -> bool:
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
            return cursor.rowcount > 0

def bulk_create_records(records_data: list[dict]) -> list[dict]:
    created_records = []
    with closing(get_connection()) as conn:
        conn.row_factory = dict_factory
        with conn:  # Єдина транзакція для всього пакета
            for data in records_data:
                cursor = conn.execute(
                    "INSERT INTO records (code, title, category_id, value, status) VALUES (?, ?, ?, ?, ?)",
                    (data["code"], data["title"], data["category_id"], data["value"], data["status"])
                )
                created_records.append(get_record_internal(conn, cursor.lastrowid))
        return created_records

def get_record_internal(conn: sqlite3.Connection, record_id: int) -> dict:
    """Допоміжна функція для отримання запису всередині відкритої транзакції."""
    query = """
        SELECT r.id, r.code, r.title, r.category_id, r.value, r.status, c.name as category_name
        FROM records r
        JOIN categories c ON r.category_id = c.id
        WHERE r.id = ?
    """
    return conn.execute(query, (record_id,)).fetchone()