from __future__ import annotations

import logging
import os
from typing import Any

import psycopg2
from psycopg2.extensions import connection as PGConnection  # type: ignore[import-untyped]
from psycopg2.extras import execute_batch

logger = logging.getLogger(__name__)


def get_connection() -> PGConnection:
    return psycopg2.connect(
        host=os.getenv("PGHOST"),
        database=os.getenv("PGDATABASE"),
        user=os.getenv("PGUSER"),
        password=os.getenv("PGPASSWORD"),
        port=os.getenv("PGPORT") or 5432,
    )


def ensure_schema(conn: PGConnection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                product_id TEXT NOT NULL UNIQUE,
                upc_ean TEXT,
                brand TEXT,
                product_name TEXT,
                category TEXT,
                subcategory TEXT,
                size TEXT,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sheet_deliverables (
                id SERIAL PRIMARY KEY,
                input_content_hash TEXT NOT NULL,
                chunk_index INT NOT NULL,
                chunk_row_count INT NOT NULL,
                spreadsheet_id TEXT NOT NULL,
                sheet_title TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                UNIQUE (input_content_hash, chunk_index)
            );
            """
        )
    conn.commit()


def upsert_products(
    conn: PGConnection | None, rows: list[tuple[Any, ...]], *, dry_run: bool
) -> int:
    """
    Upsert product rows. Each tuple:
    (product_id, upc_ean, brand, product_name, category, subcategory, size)
    """
    if dry_run:
        logger.info(
            "db_upsert_skipped_dry_run",
            extra={"pipeline_extra": {"row_count": len(rows)}},
        )
        return 0

    if conn is None:
        raise ValueError("database connection is required when dry_run is False")

    sql = """
    INSERT INTO products (product_id, upc_ean, brand, product_name, category, subcategory, size)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (product_id) DO UPDATE SET
        upc_ean = EXCLUDED.upc_ean,
        brand = EXCLUDED.brand,
        product_name = EXCLUDED.product_name,
        category = EXCLUDED.category,
        subcategory = EXCLUDED.subcategory,
        size = EXCLUDED.size,
        updated_at = NOW();
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, rows, page_size=500)
    conn.commit()
    logger.info("db_upsert_complete", extra={"pipeline_extra": {"row_count": len(rows)}})
    return len(rows)


def dataframe_to_tuples(df) -> list[tuple[Any, ...]]:
    tuples: list[tuple[Any, ...]] = []
    for _, row in df.iterrows():
        tuples.append(
            (
                row["product_id"],
                row["upc_ean"],
                row["brand"],
                row["product_name"],
                row["category"],
                row["subcategory"],
                row["size"],
            )
        )
    return tuples


def fetch_sheet_deliverable(
    conn: PGConnection, input_content_hash: str, chunk_index: int
) -> str | None:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT spreadsheet_id FROM sheet_deliverables
            WHERE input_content_hash = %s AND chunk_index = %s
            """,
            (input_content_hash, chunk_index),
        )
        row = cur.fetchone()
    return row[0] if row else None


def record_sheet_deliverable(
    conn: PGConnection,
    *,
    input_content_hash: str,
    chunk_index: int,
    chunk_row_count: int,
    spreadsheet_id: str,
    sheet_title: str,
    dry_run: bool,
) -> None:
    if dry_run:
        logger.info(
            "sheet_registry_skipped_dry_run",
            extra={
                "pipeline_extra": {
                    "chunk_index": chunk_index,
                    "spreadsheet_id": spreadsheet_id,
                }
            },
        )
        return

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO sheet_deliverables (
                input_content_hash, chunk_index, chunk_row_count, spreadsheet_id, sheet_title
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (input_content_hash, chunk_index) DO NOTHING;
            """,
            (input_content_hash, chunk_index, chunk_row_count, spreadsheet_id, sheet_title),
        )
    conn.commit()
