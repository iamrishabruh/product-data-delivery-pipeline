# Operational notes

## Retries and failures

### Validation failures

If **any** row fails Pydantic validation, the CLI exits with a non-zero status after logging the first error payload. This is intentional: partial loads hide data-quality problems from downstream consumers.

**Mitigation:** fix the source file or preprocess rows before calling the pipeline. Use `--dry-run` to exercise parsing and transformation without side effects.

### PostgreSQL errors

Connection or query failures are logged with a stack trace (`pipeline_failed`). The process makes **no attempt** to retry transient DB errors automatically—wrap the CLI in your scheduler’s retry policy (e.g. exponential backoff for `OperationalError`).

**Idempotency:** successful product upserts are safe to repeat; `product_id` is the natural key.

### Google Sheets API

OAuth token refresh is handled inside `get_sheets_service()`. Transient API errors (5xx, rate limits) are **not** retried in code.

**Operational pattern:** re-run the same command. Sheet uploads are idempotent per `(content_sha256, chunk_index)`:

- If a chunk was already uploaded for that input hash, the pipeline **skips** creating a duplicate spreadsheet and logs `sheet_upload_idempotent_skip`.
- If the API failed **after** spreadsheet creation but **before** the registry insert, a duplicate sheet may exist in Drive without a registry row. In that case, delete the orphan spreadsheet or insert the row manually—this edge case is rare but possible without a two-phase commit across Drive and Postgres.

## Re-runs

| Scenario | Expected behavior |
|----------|-------------------|
| Same CSV bytes, second run | Products upsert (no duplicate keys); Sheets skipped when registry hit |
| CSV changed | New `content_sha256`; new Sheet uploads for each chunk index |
| `--dry-run` | No Postgres or Sheets mutations; deliverable CSVs are still written (useful for QA of chunk boundaries) |
| `--skip-sheets` | Postgres + CSV deliverables only; no OAuth |

## Logging

Logs are **JSON lines** on stdout with UTC timestamps, suitable for ingestion by Loki, Cloud Logging, or similar. Adjust verbosity with `--log-level`.

## Security

- Never commit `.env`, `credentials.json`, or `token.pickle`.
- Restrict the database user to DDL on the `products` and `sheet_deliverables` tables in production, or use a migration tool if you extend the schema.

## Limitations (current design)

- Chunk boundaries are **row-count based**, not byte-size based; very wide rows could still produce large Sheets payloads.
- There is no dead-letter queue for “valid rows but failed Sheet upload”; the run fails hard and relies on operator re-run.
