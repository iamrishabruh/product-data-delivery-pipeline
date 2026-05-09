# Architecture

This repository implements a small, explicit **batch pipeline** for B2B-style handoffs: ingest a supplier CSV, validate rows, normalize fields, persist a canonical product table in PostgreSQL, split the result into deliverable chunks, and optionally push each chunk to a new Google Sheet.

## Data flow

```mermaid
flowchart LR
  CSV[Raw CSV file] --> Parse[Parse + Pydantic validation]
  Parse --> XForm[Transform + category filter]
  XForm --> PG[(PostgreSQL products)]
  XForm --> Chunk[Chunk by row count]
  Chunk --> Files[deliverable_N.csv]
  Chunk --> Reg[(sheet_deliverables registry)]
  Reg --> Sheets[Google Sheets API]
  Files --> Sheets
```

### Stages

1. **Ingest** — Read UTF-8 CSV with a header row. Column names are normalized (trimmed, lowercased, spaces → underscores).
2. **Validate** — Each row is validated as a `RawProductRow` (Pydantic). Any invalid row fails the run so bad supplier files surface early.
3. **Transform** — Rows are filtered to beauty / personal-care-related categories, titles are split into brand vs product name, and size-like tokens are extracted.
4. **Persist** — Rows are **upserted** into `products` on `product_id`, so reruns refresh attributes without inserting duplicates.
5. **Deliverables** — The processed frame is split into fixed-size chunks. Each chunk is written to `deliverable_{i}.csv` in the working directory.
6. **Sheets** — For each chunk index `i`, the pipeline checks `sheet_deliverables` for `(input_content_sha256, chunk_index)`. If present, the upload is skipped and the existing `spreadsheet_id` is logged; otherwise a new spreadsheet is created and the registry row is inserted.

### Idempotency keys

| Concern | Key | Behavior |
|--------|-----|----------|
| Database rows | `product_id` (unique) | `ON CONFLICT DO UPDATE` upsert |
| Sheet uploads | SHA-256 of **file bytes** + `chunk_index` | Skip create if registry row exists |

The content hash ensures that changing the input file creates a new logical batch for Sheets while leaving historical uploads discoverable in the registry.

## Module layout

| Path | Role |
|------|------|
| `main.py` | CLI wiring, orchestration, exit codes |
| `pipeline/parse.py` | CSV → validated models |
| `pipeline/models.py` | Pydantic schemas |
| `pipeline/transform.py` | Size extraction, category split, beauty filter |
| `pipeline/chunks.py` | DataFrame chunking |
| `pipeline/db.py` | Schema ensure, upserts, sheet registry |
| `pipeline/sheets.py` | Google API client wrapper |
| `pipeline/logging_config.py` | JSON line logging to stdout |
| `pipeline/hashing.py` | SHA-256 of input file |

## Operational boundaries

- The pipeline is **single-process** and optimized for clarity over throughput (batch DB writes are used, but there is no distributed queue).
- Google OAuth requires an interactive browser on first run unless a valid `token.pickle` is already present.
- Deliverable CSV paths are relative to the process working directory; production deployments should run from a dedicated job directory or extend the CLI with an output path if needed.
