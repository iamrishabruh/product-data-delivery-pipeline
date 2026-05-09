# Product data delivery pipeline

A practical Python batch pipeline for **validated ingest**, **Postgres persistence**, **chunked CSV handoffs**, and **Google Sheets delivery**—with **tests** and **idempotency** so reruns do not multiply database rows or duplicate spreadsheet uploads.

---

## 1. Problem

Supplier product feeds arrive as messy CSVs. Downstream partners need **clean, consistent columns**, **traceability**, and **repeatable runs** when files are refreshed. This tool:

- Validates every raw row before transformation.
- Upserts a canonical `products` table in PostgreSQL keyed by `product_id`.
- Splits the processed dataset into fixed-size deliverables.
- Uploads each deliverable to Google Sheets **once per input file hash and chunk index**, so retries are safe.

---

## 2. Pipeline overview

| Step | What happens |
|------|----------------|
| Parse | Header normalization, `csv.DictReader`, row-level Pydantic validation |
| Transform | Beauty / personal-care filter, brand & size extraction, category split |
| Persist | `CREATE TABLE IF NOT EXISTS` + upsert into `products` |
| Chunk | Split processed rows into `--chunk-size` slices |
| Deliver | Write `deliverable_{n}.csv`; optionally create/update Sheets |

Entry point: `main.py` (CLI).

---

## 3. Data flow

See [docs/architecture.md](docs/architecture.md) for a Mermaid diagram and module map. At a glance:

**Raw CSV → validated models → transformed DataFrame → Postgres (`products`) → chunked CSV files → (optional) Google Sheets**, with a **`sheet_deliverables`** registry keyed by **SHA-256 of the input file** plus **chunk index**.

---

## 4. Schema / validation

### Raw CSV (required columns)

After normalization, these headers must exist:

- `barcode_number` → becomes `product_id`
- `barcode_formats` → `upc_ean`
- `title` → split into `brand` (first two words) and `product_name` (remainder)
- `category` → truncated to three segments for `category`; remainder in `subcategory`
- `size` (optional) → combined with size-like tokens detected in the title

Pydantic models live in `pipeline/models.py`. **Any invalid row fails the run** (exit code 1) so bad files are not silently partial-loaded.

### Processed output columns

`product_id`, `upc_ean`, `brand`, `product_name`, `category`, `subcategory`, `size`

---

## 5. Idempotency and reruns

- **Postgres:** `product_id` is `UNIQUE`. Inserts use `ON CONFLICT (product_id) DO UPDATE`, so rerunning the same logical product refreshes attributes without creating extra rows.
- **Google Sheets:** Before creating a spreadsheet, the pipeline looks up `sheet_deliverables` for `(input_content_sha256, chunk_index)`. If found, it logs and **skips** a new upload.

Changing the input file changes the SHA-256, so a **new** batch of Sheet uploads is expected for that version.

Operational detail and failure modes: [docs/operational-notes.md](docs/operational-notes.md).

---

## 6. Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with Postgres and (if needed) Google OAuth client path
```

PostgreSQL: create an empty database matching `PGDATABASE`. The pipeline creates `products` and `sheet_deliverables` if missing.

Google Sheets: place the OAuth **Desktop app** client JSON where `GOOGLE_SHEETS_CREDENTIALS` points; first run opens a browser for consent and writes `GOOGLE_TOKEN_PATH` (default `token.pickle`).

---

## 7. Running with sample data

```bash
python3 main.py \
  --input examples/raw_product_data_sample.csv \
  --chunk-size 2 \
  --max-deliverables 2 \
  --log-level INFO
```

Useful flags:

| Flag | Purpose |
|------|---------|
| `--dry-run` | No Postgres or Sheets; still writes deliverable CSVs |
| `--skip-sheets` | Postgres + CSV only |
| `--max-deliverables N` | Only first *N* chunks |
| `--log-level` | e.g. `DEBUG`, `INFO` |

Logs are **JSON lines** on stdout (timestamp, level, message, structured fields).

---

## 8. Testing

```bash
python3 -m pytest -v
```

Coverage includes CSV parsing, Pydantic validation errors, transformation helpers, chunk splitting, **Postgres upsert paths via mocks**, and **Sheets API calls via mocks**. CI runs the same command (see `.github/workflows/ci.yml`).

---

## 9. Operational limitations

- **Row-based chunks**, not byte caps—unusually wide rows can still mean large API payloads.
- **No built-in retries** for transient Postgres or Google errors; use your job runner’s retry policy.
- **OAuth** requires a desktop-style flow unless a valid token pickle already exists.
- Deliverable files are written to the **current working directory** (`deliverable_*.csv` is gitignored).

---

## 10. Future improvements

- Configurable output directory for deliverables and structured run manifests.
- Pluggable sinks (S3, SFTP) alongside Sheets.
- Optional “quarantine” mode for invalid rows instead of fail-fast.
- Migration tooling (Alembic) if the schema grows beyond the two bootstrap tables.

---

## License

See [LICENSE](LICENSE).
