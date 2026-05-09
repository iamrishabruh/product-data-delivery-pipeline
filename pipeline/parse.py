from __future__ import annotations

import csv
import logging
from pathlib import Path

from pydantic import ValidationError

from pipeline.models import RawProductRow, RowValidationError

logger = logging.getLogger(__name__)


def normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def parse_raw_csv(path: str | Path) -> tuple[list[RawProductRow], list[RowValidationError]]:
    """
    Read a raw CSV and validate each data row with Pydantic.

    Returns validated rows and a list of per-row validation errors (does not raise).
    """
    p = Path(path)
    rows_out: list[RawProductRow] = []
    errors_out: list[RowValidationError] = []

    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            logger.warning("csv_empty_or_no_header", extra={"path": str(p)})
            return [], []

        field_map = {normalize_header(h): h for h in reader.fieldnames if h is not None}

        required_logical = ["barcode_number", "barcode_formats", "title", "category"]
        missing_headers = [c for c in required_logical if c not in field_map]
        if missing_headers:
            raise KeyError(
                f"Missing required columns after normalization: {missing_headers}. "
                f"Found: {list(field_map.keys())}"
            )

        for i, raw in enumerate(reader, start=2):  # 1-based header; first data row is line 2
            record: dict[str, str | None] = {}
            for logical, source_col in field_map.items():
                val = raw.get(source_col)
                record[logical] = val.strip() if isinstance(val, str) else val

            try:
                rows_out.append(RawProductRow.model_validate(record))
            except ValidationError as e:
                msgs = [f"{err['loc']}: {err['msg']}" for err in e.errors()]
                errors_out.append(RowValidationError(row_index=i, errors=msgs))
                logger.warning(
                    "row_validation_failed",
                    extra={
                        "pipeline_extra": {
                            "row_index": i,
                            "errors": msgs,
                        }
                    },
                )

    return rows_out, errors_out
