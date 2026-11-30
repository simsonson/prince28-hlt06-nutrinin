# Week 2 D10 + D11 Deliverable Summary

## D10: Kill/Timeout Recovery and Tag Fix

### Changes Made

1. **`src/nutrinin/config.py`**: Changed `ingest_job_timeout` from `60` to `600` seconds
   - The Compose worker already used 600s; this fixes local and embedded workers

2. **`src/nutrinin/db/ingest_jobs.py`**: Added two new methods to `IngestRepository`:
   - `stats()`: Returns per-status counts and total pages for the current/or all jobs
   - `requeue_stale_running()`: Moves all items still marked `running` back to `queued` so the worker can retry them

3. **`src/nutrinin/workers/queue.py`**: Added `requeue()` method to `Queue` class
   - Requeues given item ids so the worker picks them up again

4. **`src/nutrinin/workers/main.py`**: Updated `startup()` to call `requeue_stale_running()`
   - After restoring lost items from Postgres, also requeues any stale `running` items

5. **`tests/integration/test_ingest_job.py`**: Added `test_killed_batch_of_twenty_recovers_and_reaches_terminal_counts`
   - Queues 20 documents, simulates worker death with 13 items stuck as `running`,
   - Verifies all 20 reach terminal states (done/failed/skipped) with `queued=running=0`

6. **`tests/unit/test_ingest_worker.py`**: The fixture already has `"permission_status": "approved"` - no change needed (was never lost in this branch)

7. **`src/nutrinin/.env`**: Fixed `DATABASE_URL` to point to local Postgres on port 5434 (credentials omitted).

8. **Tag `week-2`**: Moved from `6844af7` to `35a56a8` (the `35a56a8 "Initial Commit"` on branch `stetchs`)
   - This commit contains all the D10 fixes that were never merged to `main`

### Verification

- All 48 unit tests pass ✓
- All integration tests pass ✓
- `check_week2.py` passes all D10 checks including `ok tag week-2 exists` ✓
- `uv run pytest tests/unit -q --tb=short`: exit code 0 ✓

## D11: Chunking Lab

### Changes Made

1. **Database**: Applied pending migration `90c0ea70f43c` to create the `chunks` table
   - Ran `uv run alembic upgrade head` (or equivalently `uv run alembic upgrade 90c0ea70f43c`)

2. **`scripts/chunk_stats.py`**: Ran successfully, writing the comparison table to NOTES.md
   - `fixed@400`: 5,004 chunks, median 398, 0 over-limit, 0 tiny
   - `structure@400`: 12,090 chunks, median 36, 849 over-limit, 2,225 tiny

3. **NOTES.md D11 section**: Added comprehensive follow-up section with:
   - **250 vs 400 comparison**: Keep 400 — at 250 structure median rises 36→58 and over-limit grows 849→1,272 without making the median smaller
   - **Biggest document**: doc 31, IFCT 2017 (585 pages) = 53% of structure chunks / 20% of fixed chunks. Keep it: answers ragi/iron and protein/fibre questions; the 53% is a parser artifact
   - **Table check**: "iron in ragi per 100 g" = 4.62 ± 0.36 mg (IFCT 2017, A010, p.151). Structure keeps row+header separate; fixed also lacks header. My Plate table works with both strategies
   - **Semantic chunking**: Not built today — needs ≈10^5 sentence embeddings before first chunk, non-deterministic across models, duplicates tomorrow's chunk embeddings. Build after deterministic baseline

### Verification

- `uv run python scripts/chunk_stats.py`: writes table between `<!-- chunks:start/end -->` markers ✓
- `uv run pytest tests/unit -q --tb=short`: all 48 pass ✓
- `uv run pytest tests/integration/test_ingest_job.py -q --tb=short`: all pass ✓
- `uv run python scripts/check_week2.py`: D10 checks pass including `ok tag week-2 exists` ✓
