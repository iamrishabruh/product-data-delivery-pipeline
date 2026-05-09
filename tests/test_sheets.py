from __future__ import annotations

from unittest.mock import MagicMock

import pandas as pd

from pipeline.sheets import upload_chunk_to_sheet


def test_upload_chunk_to_sheet_dry_run_returns_none() -> None:
    service = MagicMock()
    df = pd.DataFrame([{"a": 1}])
    assert upload_chunk_to_sheet(service, df, "Title", dry_run=True) is None
    service.spreadsheets.assert_not_called()


def test_upload_chunk_to_sheet_calls_create_and_update() -> None:
    service = MagicMock()
    spreadsheets = service.spreadsheets.return_value
    create = spreadsheets.create.return_value
    create.execute.return_value = {"spreadsheetId": "sid-1"}

    values_api = spreadsheets.values.return_value.update.return_value
    values_api.execute.return_value = {}

    df = pd.DataFrame([{"product_id": "1", "size": "2"}])

    sid = upload_chunk_to_sheet(service, df, "Deliverable 1", dry_run=False)

    assert sid == "sid-1"
    spreadsheets.create.assert_called_once()
    spreadsheets.values.return_value.update.assert_called_once()
