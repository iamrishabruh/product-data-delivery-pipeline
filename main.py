from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from pipeline.chunks import split_into_chunks
from pipeline.db import (
    dataframe_to_tuples,
    ensure_schema,
    fetch_sheet_deliverable,
    get_connection,
    record_sheet_deliverable,
    upsert_products,
)
from pipeline.hashing import sha256_file
from pipeline.logging_config import configure_logging, log_extra
from pipeline.parse import parse_raw_csv
from pipeline.sheets import get_sheets_service, upload_chunk_to_sheet
from pipeline.transform import transform_validated_rows

logger = logging.getLogger(__name__)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "B2B product data pipeline: validate a raw CSV, upsert into Postgres, "
            "write chunked deliverables, and upload to Google Sheets with idempotency."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to the raw product CSV file.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=1000,
        help="Maximum rows per deliverable chunk (default: 1000).",
    )
    parser.add_argument(
        "--max-deliverables",
        type=int,
        default=None,
        help="Process only the first N chunks (CSV + Sheets). Omit for all chunks.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse, validate, and transform only; no database or Sheets side effects.",
    )
    parser.add_argument(
        "--skip-sheets",
        action="store_true",
        help="Persist to Postgres and write CSV chunks, but do not call Google Sheets.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="Logging level (e.g. DEBUG, INFO, WARNING, ERROR).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = build_arg_parser().parse_args(argv)
    configure_logging(args.log_level)

    input_path = Path(args.input)
    if not input_path.is_file():
        logger.error("input_not_found", extra=log_extra(path=str(input_path.resolve())))
        return 1

    content_hash = sha256_file(input_path)
    logger.info(
        "pipeline_start",
        extra=log_extra(
            input=str(input_path.resolve()),
            content_sha256=content_hash,
            dry_run=args.dry_run,
            skip_sheets=args.skip_sheets,
        ),
    )

    valid_rows, val_errors = parse_raw_csv(input_path)
    if val_errors:
        logger.error(
            "validation_failed",
            extra=log_extra(
                invalid_row_count=len(val_errors),
                first_error=val_errors[0].model_dump(),
            ),
        )
        return 1

    df = transform_validated_rows(valid_rows)
    logger.info("transform_complete", extra=log_extra(row_count=len(df)))

    tuples = dataframe_to_tuples(df)
    conn = None
    try:
        if not args.dry_run:
            conn = get_connection()
            ensure_schema(conn)
            upsert_products(conn, tuples, dry_run=False)
        else:
            upsert_products(None, tuples, dry_run=True)

        chunks = split_into_chunks(df, args.chunk_size)
        logger.info(
            "chunks_prepared",
            extra=log_extra(chunk_count=len(chunks), chunk_size=args.chunk_size),
        )

        for idx, chunk in enumerate(chunks, start=1):
            if args.max_deliverables is not None and idx > args.max_deliverables:
                break

            csv_name = f"deliverable_{idx}.csv"
            chunk.to_csv(csv_name, index=False)
            logger.info(
                "wrote_deliverable_csv",
                extra=log_extra(path=csv_name, chunk_index=idx, row_count=len(chunk)),
            )

            if args.skip_sheets:
                logger.info("sheets_skipped_flag", extra=log_extra(chunk_index=idx))
                continue
            if args.dry_run:
                logger.info("sheets_skipped_dry_run", extra=log_extra(chunk_index=idx))
                continue

            assert conn is not None
            title = f"Deliverable {idx}"
            existing_id = fetch_sheet_deliverable(conn, content_hash, idx)
            if existing_id:
                logger.info(
                    "sheet_upload_idempotent_skip",
                    extra=log_extra(
                        chunk_index=idx,
                        spreadsheet_id=existing_id,
                        content_sha256=content_hash,
                    ),
                )
                continue

            service = get_sheets_service()
            spreadsheet_id = upload_chunk_to_sheet(service, chunk, title, dry_run=False)
            if spreadsheet_id:
                record_sheet_deliverable(
                    conn,
                    input_content_hash=content_hash,
                    chunk_index=idx,
                    chunk_row_count=len(chunk),
                    spreadsheet_id=spreadsheet_id,
                    sheet_title=title,
                    dry_run=False,
                )

        logger.info("pipeline_complete", extra=log_extra(content_sha256=content_hash))
        return 0
    except Exception:
        logger.exception("pipeline_failed", extra=log_extra(content_sha256=content_hash))
        return 1
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    sys.exit(main())
