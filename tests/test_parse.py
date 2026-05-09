from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.parse import normalize_header, parse_raw_csv


def test_normalize_header_strips_and_lowercases() -> None:
    assert normalize_header(" Barcode Number ") == "barcode_number"


def test_parse_raw_csv_reads_sample_file() -> None:
    sample = Path(__file__).resolve().parent.parent / "examples" / "raw_product_data_sample.csv"
    rows, errors = parse_raw_csv(sample)
    assert not errors
    assert len(rows) == 4
    assert rows[0].barcode_number == "850012345678"
    assert rows[0].title.startswith("Luxe Skin")


def test_parse_raw_csv_missing_required_column_raises(tmp_path: Path) -> None:
    p = tmp_path / "bad.csv"
    p.write_text("title,category\nx,y\n", encoding="utf-8")
    with pytest.raises(KeyError, match="barcode_number"):
        parse_raw_csv(p)
