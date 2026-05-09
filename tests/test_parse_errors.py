from __future__ import annotations

from pathlib import Path

from pipeline.parse import parse_raw_csv


def test_parse_collects_validation_errors_per_row(tmp_path: Path) -> None:
    p = tmp_path / "mixed.csv"
    p.write_text(
        "barcode_number,barcode_formats,title,category\n"
        ",EAN-13,Missing Barcode,Beauty\n"
        "123,EAN-13,Good Row Here,Beauty & Personal Care\n",
        encoding="utf-8",
    )
    valid, errors = parse_raw_csv(p)
    assert len(valid) == 1
    assert len(errors) == 1
    assert errors[0].row_index == 2
