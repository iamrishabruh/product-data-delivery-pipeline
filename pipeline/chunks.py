from __future__ import annotations

import pandas as pd


def split_into_chunks(df: pd.DataFrame, chunk_size: int) -> list[pd.DataFrame]:
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1")
    if len(df) == 0:
        return []
    num_chunks = (len(df) + chunk_size - 1) // chunk_size
    return [df.iloc[i * chunk_size : (i + 1) * chunk_size] for i in range(num_chunks)]
