from __future__ import annotations

import logging
import os
import pickle
from typing import Any

import pandas as pd
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_token_path() -> str:
    return os.getenv("GOOGLE_TOKEN_PATH", "token.pickle")


def get_sheets_service() -> Any:
    creds = None
    token_pickle = get_token_path()
    if os.path.exists(token_pickle):
        with open(token_pickle, "rb") as token:
            creds = pickle.load(token)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
            if not credentials_path:
                raise RuntimeError(
                    "GOOGLE_SHEETS_CREDENTIALS is not set (path to OAuth client JSON)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_pickle, "wb") as token:
            pickle.dump(creds, token)
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def upload_chunk_to_sheet(
    service: Any,
    chunk_df: pd.DataFrame,
    title: str,
    *,
    dry_run: bool = False,
) -> str | None:
    """
    Create a spreadsheet and populate Sheet1!A1 from the chunk. Returns spreadsheetId.
    When dry_run is True, performs no API calls and returns None.
    """
    if dry_run:
        logger.info(
            "sheets_upload_skipped_dry_run",
            extra={"pipeline_extra": {"title": title, "rows": len(chunk_df)}},
        )
        return None

    spreadsheet = {"properties": {"title": title}}
    created = (
        service.spreadsheets()
        .create(body=spreadsheet, fields="spreadsheetId")
        .execute()
    )
    spreadsheet_id = created.get("spreadsheetId")
    data = [chunk_df.columns.tolist()] + chunk_df.astype(str).values.tolist()
    body = {"values": data}
    service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range="A1",
        valueInputOption="RAW",
        body=body,
    ).execute()
    logger.info(
        "sheets_upload_complete",
        extra={"pipeline_extra": {"spreadsheet_id": spreadsheet_id, "title": title}},
    )
    return spreadsheet_id
