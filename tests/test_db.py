from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from pipeline import db as db_mod


def test_ensure_schema_runs_create_table_statements(mocker: pytest.MockFixture) -> None:
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    conn.cursor.return_value.__exit__.return_value = None

    db_mod.ensure_schema(conn)

    assert cur.execute.call_count == 2
    conn.commit.assert_called_once()


def test_upsert_products_dry_run_skips_db(mocker: pytest.MockFixture) -> None:
    mock_batch = mocker.patch("pipeline.db.execute_batch")
    count = db_mod.upsert_products(None, [("p1", "u", "b", "n", "c", "s", "z")], dry_run=True)
    assert count == 0
    mock_batch.assert_not_called()


def test_upsert_products_requires_connection_when_not_dry_run() -> None:
    with pytest.raises(ValueError, match="connection"):
        db_mod.upsert_products(None, [], dry_run=False)


def test_upsert_products_executes_batch(mocker: pytest.MockFixture) -> None:
    mock_batch = mocker.patch("pipeline.db.execute_batch")
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    conn.cursor.return_value.__exit__.return_value = None

    rows = [("p1", "u", "b", "n", "c", "sc", "sz")]
    db_mod.upsert_products(conn, rows, dry_run=False)

    mock_batch.assert_called_once()
    conn.commit.assert_called_once()


def test_fetch_sheet_deliverable_returns_spreadsheet_id() -> None:
    conn = MagicMock()
    cur = MagicMock()
    cur.fetchone.return_value = ("abc123",)
    conn.cursor.return_value.__enter__.return_value = cur
    conn.cursor.return_value.__exit__.return_value = None

    sid = db_mod.fetch_sheet_deliverable(conn, "hash", 1)
    assert sid == "abc123"


def test_record_sheet_deliverable_dry_run_no_execute() -> None:
    conn = MagicMock()
    db_mod.record_sheet_deliverable(
        conn,
        input_content_hash="h",
        chunk_index=1,
        chunk_row_count=10,
        spreadsheet_id="x",
        sheet_title="T",
        dry_run=True,
    )
    conn.cursor.assert_not_called()


def test_dataframe_to_tuples_shapes() -> None:
    import pandas as pd

    df = pd.DataFrame(
        [
            {
                "product_id": "1",
                "upc_ean": "u",
                "brand": "b",
                "product_name": "n",
                "category": "c",
                "subcategory": "s",
                "size": "z",
            }
        ]
    )
    t = db_mod.dataframe_to_tuples(df)
    assert t == [("1", "u", "b", "n", "c", "s", "z")]
