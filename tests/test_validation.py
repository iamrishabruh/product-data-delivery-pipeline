from __future__ import annotations

import pytest
from pydantic import ValidationError

from pipeline.models import RawProductRow


def test_raw_product_row_rejects_empty_barcode() -> None:
    with pytest.raises(ValidationError) as exc:
        RawProductRow(
            barcode_number="",
            barcode_formats="EAN-13",
            title="Some Title",
            category="Beauty",
        )
    assert "barcode_number" in str(exc.value)


def test_raw_product_row_accepts_optional_size_none() -> None:
    row = RawProductRow(
        barcode_number="1",
        barcode_formats="EAN-13",
        title="T",
        category="Beauty",
        size=None,
    )
    assert row.size is None


def test_raw_product_row_strips_whitespace_fields() -> None:
    row = RawProductRow(
        barcode_number="  123  ",
        barcode_formats="  EAN-13 ",
        title="  Name ",
        category=" Beauty ",
    )
    assert row.barcode_number == "123"
    assert row.barcode_formats == "EAN-13"
