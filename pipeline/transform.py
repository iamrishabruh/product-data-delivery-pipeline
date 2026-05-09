from __future__ import annotations

import re

import pandas as pd

from pipeline.models import RawProductRow


def extract_size_tokens(text: str) -> tuple[str, str]:
    """
    Split a string into cleaned text vs tokens that look like sizes
    (units, pack-of-N, etc.).
    """
    if not text:
        return "", ""

    raw_tokens = text.split()
    merged_tokens: list[str] = []
    i = 0
    while i < len(raw_tokens):
        token = raw_tokens[i]
        lower_token = token.lower()

        if lower_token in ["pack", "case", "set", "box"] and (i + 2) < len(raw_tokens):
            next_token = raw_tokens[i + 1].lower()
            after_next = raw_tokens[i + 2]
            if next_token == "of" and re.match(r"^\d+(\.\d+)?$", after_next):
                merged_tokens.append(f"{token}_{next_token}_{after_next}")
                i += 3
                continue
        merged_tokens.append(token)
        i += 1

    size_pattern = re.compile(
        r"""
        ^(?:
            \d+(\.\d+)?\s*
            (?:oz\.?|lb\.?|g|grams?|kg|gm|ml|mL|L|liter|litre|fl\.?\s*oz\.?|syringes|shots|bottles?|count|ct|pcs?|pieces?|set|kit|jar|trays?){1}
            (?:\s*\(.*?\))?  |
            (?:pack|case|set|box)_of_\d+  |
            x\s*\d+(\.\d+)?  |
            \d+(\.\d+)?\s*x
        )$
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    kept_tokens: list[str] = []
    size_tokens: list[str] = []
    for token in merged_tokens:
        if size_pattern.match(token.strip()):
            size_tokens.append(token)
        else:
            kept_tokens.append(token)

    return " ".join(kept_tokens), " ".join(size_tokens)


def split_title_into_brand_productname(title: str) -> tuple[str, str]:
    if not isinstance(title, str) or not title.strip():
        return "", ""
    words = title.split()
    first_two = words[:2]
    rest = words[2:]
    return " ".join(first_two), " ".join(rest)


def split_category(cat: str) -> tuple[str, str]:
    if not isinstance(cat, str):
        return "", ""
    segments = [c.strip() for c in cat.split(">")]
    if len(segments) <= 3:
        return " > ".join(segments), ""
    return " > ".join(segments[:3]), " > ".join(segments[3:])


def raw_rows_to_dataframe(rows: list[RawProductRow]) -> pd.DataFrame:
    return pd.DataFrame([r.model_dump() for r in rows])


def transform_raw_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply category filter and field derivations. Expects lowercase columns matching RawProductRow.
    """
    final_columns = [
        "product_id",
        "upc_ean",
        "brand",
        "product_name",
        "category",
        "subcategory",
        "size",
    ]
    if len(df) == 0:
        return pd.DataFrame(columns=final_columns)

    allowed_keywords = ["beauty", "personal care", "cosmetics", "skincare"]
    df_filtered = df[
        df["category"].astype(str).str.lower().apply(
            lambda x: any(keyword in x for keyword in allowed_keywords)
        )
    ].copy()

    df_filtered["product_id"] = df_filtered["barcode_number"].astype(str)
    df_filtered["upc_ean"] = df_filtered["barcode_formats"].astype(str)

    df_filtered[["brand", "product_name"]] = df_filtered["title"].apply(
        lambda x: pd.Series(split_title_into_brand_productname(str(x)))
    )

    def extract_size_from_brand_product_and_raw(row: pd.Series) -> pd.Series:
        cleaned_brand, size_brand = extract_size_tokens(str(row["brand"]))
        cleaned_product, size_product = extract_size_tokens(str(row["product_name"]))
        extracted_size = " ".join(filter(None, [size_brand, size_product])).strip()

        raw_size = ""
        if "size" in row.index and pd.notna(row["size"]):
            raw_size = str(row["size"]).strip()

        if raw_size:
            combined_size = raw_size + (" " + extracted_size if extracted_size else "")
        else:
            combined_size = extracted_size

        return pd.Series([cleaned_brand, cleaned_product, combined_size])

    df_filtered[["brand", "product_name", "size"]] = df_filtered.apply(
        extract_size_from_brand_product_and_raw, axis=1
    )

    df_filtered[["category_temp", "subcategory"]] = df_filtered["category"].apply(
        lambda x: pd.Series(split_category(str(x)))
    )
    df_filtered["category"] = df_filtered["category_temp"]
    df_filtered.drop(columns=["category_temp"], inplace=True)

    for col in final_columns:
        if col not in df_filtered.columns:
            df_filtered[col] = ""

    return df_filtered[final_columns]


def transform_validated_rows(rows: list[RawProductRow]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(
            columns=[
                "product_id",
                "upc_ean",
                "brand",
                "product_name",
                "category",
                "subcategory",
                "size",
            ]
        )
    df = raw_rows_to_dataframe(rows)
    return transform_raw_dataframe(df)

