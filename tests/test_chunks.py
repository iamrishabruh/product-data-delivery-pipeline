from __future__ import annotations

import pandas as pd
import pytest

from pipeline.chunks import split_into_chunks


def test_split_into_chunks_exact_multiple() -> None:
    df = pd.DataFrame({"a": range(10)})
    chunks = split_into_chunks(df, chunk_size=5)
    assert len(chunks) == 2
    assert len(chunks[0]) == 5 and len(chunks[1]) == 5


def test_split_into_chunks_with_remainder() -> None:
    df = pd.DataFrame({"a": range(7)})
    chunks = split_into_chunks(df, chunk_size=3)
    assert len(chunks) == 3
    assert [len(c) for c in chunks] == [3, 3, 1]


def test_split_empty_dataframe_returns_empty_list() -> None:
    df = pd.DataFrame()
    assert split_into_chunks(df, chunk_size=100) == []


def test_split_invalid_chunk_size() -> None:
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(ValueError):
        split_into_chunks(df, chunk_size=0)
