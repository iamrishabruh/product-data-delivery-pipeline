from __future__ import annotations

import pandas as pd

from pipeline.models import RawProductRow
from pipeline.transform import (
    extract_size_tokens,
    split_category,
    transform_raw_dataframe,
    transform_validated_rows,
)


def test_extract_size_tokens_moves_unit_to_size() -> None:
    cleaned, size = extract_size_tokens("Brand Name 50ml")
    assert "50ml" in size
    assert "50ml" not in cleaned


def test_split_category_three_vs_more_segments() -> None:
    cat, sub = split_category("A > B > C")
    assert cat == "A > B > C"
    assert sub == ""
    cat2, sub2 = split_category("A > B > C > D > E")
    assert cat2 == "A > B > C"
    assert sub2 == "D > E"


def test_transform_filters_non_beauty_categories() -> None:
    rows = [
        RawProductRow(
            barcode_number="1",
            barcode_formats="EAN-13",
            title="Gadget Thing",
            category="Electronics > Accessories",
        ),
        RawProductRow(
            barcode_number="2",
            barcode_formats="EAN-13",
            title="Lip Balm Nice",
            category="Beauty & Personal Care > Lips",
        ),
    ]
    df = transform_validated_rows(rows)
    assert len(df) == 1
    assert df.iloc[0]["product_id"] == "2"


def test_transform_derives_brand_and_product_name() -> None:
    rows = [
        RawProductRow(
            barcode_number="9",
            barcode_formats="UPC",
            title="Acme Labs Night Cream Rich",
            category="Beauty > Face > Creams",
            size="50ml",
        )
    ]
    df = transform_validated_rows(rows)
    assert df.iloc[0]["brand"] == "Acme Labs"
    assert "Night" in df.iloc[0]["product_name"]


def test_transform_raw_dataframe_empty() -> None:
    df = pd.DataFrame(columns=["barcode_number", "barcode_formats", "title", "category"])
    out = transform_raw_dataframe(df)
    assert len(out) == 0
