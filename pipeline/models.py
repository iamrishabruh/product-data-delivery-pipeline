from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RawProductRow(BaseModel):
    """One row from the raw supplier CSV after header normalization."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    barcode_number: str = Field(..., min_length=1, description="Primary product / barcode identifier")
    barcode_formats: str = Field(..., description="Format label(s) for the barcode")
    title: str = Field(..., min_length=1, description="Product title")
    category: str = Field(..., min_length=1, description="Category path, often hierarchical")
    size: str | None = Field(default=None, description="Optional explicit size from source")

    @field_validator("barcode_number", "barcode_formats", "title", "category", mode="before")
    @classmethod
    def coerce_str(cls, v: Any) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @field_validator("size", mode="before")
    @classmethod
    def coerce_optional_str(cls, v: Any) -> str | None:
        if v is None:
            return None
        s = str(v).strip()
        return s if s else None


class ProcessedProductRow(BaseModel):
    """Canonical product row after category filtering and title/size normalization."""

    model_config = ConfigDict(str_strip_whitespace=True)

    product_id: str = Field(..., min_length=1)
    upc_ean: str
    brand: str
    product_name: str
    category: str
    subcategory: str
    size: str


class RowValidationError(BaseModel):
    """Captures a row index and validation failure details."""

    row_index: int
    errors: list[str]
