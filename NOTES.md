# Engineering notes: NutriNIN

## D03 - PostgreSQL

### Migrations (upgrade, downgrade, upgrade)

```text
(nutrinin) D:\NutriNIN>uv run alembic downgrade -1
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 3f07bda3c5dc -> ee1336de8a17, add gin index on metadata

(nutrinin) D:\NutriNIN>uv run alembic current
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
ee1336de8a17

(nutrinin) D:\NutriNIN>uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade ee1336de8a17 -> 3f07bda3c5dc, add gin index on metadata

(nutrinin) D:\NutriNIN>uv run alembic history
3f07bda3c5dc -> a4c9f6d2b103 (head), add indexed food_code column and backfill from metadata
ee1336de8a17 -> 3f07bda3c5dc, add gin index on metadata
<base> -> ee1336de8a17, create documents and pages
```

### The loader is idempotent

```text
run 1: records=20 inserted=20 updated=0 unchanged=0 deleted=0
run 2: records=20 inserted=0 updated=0 unchanged=20 deleted=0
run 3 (after editing one record): records=20 inserted=0 updated=1 unchanged=19 deleted=0
```

### Prune removed records

By default, the loader reports database records missing from the JSON file and
leaves them untouched. Add `--prune` to delete those records (and their pages):

```text
uv run python scripts/load_db.py
uv run python scripts/load_db.py --prune
```

Both modes print `deleted=N`; without `--prune`, this is always zero.

### B-tree index for `food_code`

Migration 3 copies `metadata.food_code` into the nullable `documents.food_code`
column and adds `ix_documents_food_code`. The loader writes new values directly
to that column, and `?food_code=H001` filters use the indexed column.

### Sorting

`GET /v1/documents` accepts `sort=title`, `sort=-published_on`, `sort=food_code`,
`sort=doc_type`, or `sort=id`. A leading minus means descending; unsupported
column names return HTTP 400. Ties are ordered by record ID for stable pages.

### Inspect the connection pool

Start the API in one terminal, then send 50 readiness requests in another:

```text
uv run uvicorn nutrinin.api.main:create_app --factory
uv run python scripts/probe_pool.py
```

The API logs `engine.pool.status()` at startup and after request 50. With the
default pool settings, `Pool size: 5` is the base number of reusable connections
and `max_overflow: 5` allows up to five additional temporary connections. At
startup, `Connections in pool: 0`, `Current Overflow: -5`, and `Checked out: 0`
mean no connections have been opened. After the readiness loop, normally one
connection is idle in the pool: `Connections in pool: 1`, `Current Overflow: -4`,
and `Checked out: 0`. A positive overflow means active connections exceeded the
base pool size; checked-out connections are currently in use.

### EXPLAIN for the typed `food_code` column

```text
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM documents WHERE food_code = 'H001';
```

PostgreSQL may still choose a sequential scan for the current 20-row table because
reading the whole table costs less than using the B-tree. As the table grows, a
selective `food_code` lookup can use `ix_documents_food_code`; always check the
actual plan and keep table statistics current.

### Why did the planner choose a Seq Scan on my table?

The table has only 20 rows, so reading them all is estimated to cost less than looking up the GIN index.
For this small table, the index lookup and heap fetch would add work without saving much time.

### When would it switch to the GIN index?

The planner will prefer the GIN index when the query uses an indexed JSONB operator such as `@>` and the table is large and selective enough for that path to cost less than a sequential scan.


## D04 Â· Docker, Compose and tests

### The image

```text
docker images nutrinin:dev
                                                                                           i Info â†’   U  In Use
IMAGE          ID             DISK USAGE   CONTENT SIZE   EXTRA
nutrinin:dev   8258d8250fb4        300MB           70MB


docker run --rm nutrinin:dev id

uid=999(app) gid=999(app) groups=999(app)
```

- Size: 300 MB (target: under 400 MB)
- First build: 15.63 s. After changing one line of code: 12.06 s.
- Which step said CACHED, and why?
- `uv sync --locked --no-install-project --no-dev` was CACHED because app code changed but `pyproject.toml` and `uv.lock` stayed the same.

### The stack

```text
docker compose ps -a

NAME                 IMAGE                    COMMAND                  SERVICE   CREATED         STATUS                     PORTS
nutrinin-api-1       nutrinin-api             "sh -c 'exec uvicornâ€¦"   api       5 minutes ago   Up 5 minutes (healthy)     0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
nutrinin-db-1        pgvector/pgvector:pg17   "docker-entrypoint.sâ€¦"   db        5 minutes ago   Up 5 minutes (healthy)     0.0.0.0:5434->5432/tcp, [::]:5434->5432/tcp
nutrinin-migrate-1   nutrinin-migrate         "sh -c 'alembic upgrâ€¦"   migrate   5 minutes ago   Exited (0) 5 minutes ago
nutrinin-redis-1     redis:7-alpine           "docker-entrypoint.sâ€¦"   redis     5 minutes ago   Up 5 minutes (healthy)     0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp

docker compose logs migrate   (first up, then after down + up)

migrate-1  | INFO  [alembic.runtime.migration] Running upgrade  -> ee1336de8a17, create documents and pages
migrate-1  | INFO  [alembic.runtime.migration] Running upgrade ee1336de8a17 -> 3f07bda3c5dc, add gin index on metadata
migrate-1  | INFO  [alembic.runtime.migration] Running upgrade 3f07bda3c5dc -> a4c9f6d2b103, add indexed food_code column and backfill from metadata
migrate-1  | records=20 inserted=20 updated=0 unchanged=0 deleted=0

```

### Breaking the database on purpose

```text
db stopped:  /health â†’ {"status":"ok","app":"nutrinin","env":"local"}
db stopped:  /ready  â†’ {"status":"not_ready","checks":{"database":false,"records_loaded":false}, "records_count":0}
db started:  /ready  â†’ {"status":"ready","checks":{"database":true,"records_loaded":true},"records_count":20}
```

Why should a load balancer stop sending traffic here but not restart the app?

The load balancer should stop routing to this instance while `/ready` returns 503, since it cannot serve requests without the database or loaded records.
`/health` still returns 200, so the app process is alive; restarting it will not fix a database outage and may cause needless restart loops.

### Tests and coverage

```text
uv run poe test              â†’ 22 passed in 0.61s
uv run poe test-integration  â†’ 7 passed in 4.15s
coverage TOTAL, unit only    â†’

=============================================== tests coverage ===============================================
______________________________ coverage: platform win32, python 3.12.13-final-0 ______________________________

Name                             Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------
src\nutrinin\api\deps.py            25      9      0      0    64%   21-22, 26, 31-36
src\nutrinin\api\main.py            40      1      2      1    95%   46
src\nutrinin\api\middleware.py      21      3      0      0    86%   22-24
src\nutrinin\config.py              22      1      0      0    95%   34
src\nutrinin\db\repository.py       48     33     14      0    24%   23, 37-45, 50, 62-83, 86-87, 90, 93-96
src\nutrinin\db\url.py              12      0      4      1    94%   10->12
src\nutrinin\logging_setup.py       22      1      6      1    93%   27
src\nutrinin\store.py               30     30      8      0     0%   3-39
----------------------------------------------------------------------------
TOTAL                              344     78     42      3    73%

9 files skipped due to complete coverage.
22 passed, 7 skipped in 3.59s

coverage TOTAL, with integration tests â†’

=============================================== tests coverage ===============================================
______________________________ coverage: platform win32, python 3.12.13-final-0 ______________________________

Name                             Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------
src\nutrinin\api\deps.py            25      2      0      0    92%   35-36
src\nutrinin\api\main.py            40      1      2      1    95%   46
src\nutrinin\api\middleware.py      21      3      0      0    86%   22-24
src\nutrinin\db\repository.py       48      7     14      4    82%   40, 44, 69, 81, 87, 93-96
src\nutrinin\logging_setup.py       22      7      6      0    54%   16-28
src\nutrinin\store.py               30     30      8      0     0%   3-39
----------------------------------------------------------------------------
TOTAL                              344     50     42      5    82%

11 files skipped due to complete coverage.
29 passed in 7.15s

```

Two files or lines my coverage report says are never run, and whether they matter:
`store.py` (0%, lines 3â€“39): its JSON load/search/readiness code is never exercised; that matters if this store is intended to serve records.
`logging_setup.py` (54%, missing lines 16â€“28): JSON formatting and logging setup paths are partly untested; this mainly affects structured logs and request-ID diagnostics.
### Production image and Compose restart checks

1. The production image ran successfully against Neon: `/ready` returned `200` with `status: ready`, database `true`, records loaded `true`, and `records_count: 20`.
2. The largest image layer is the 96.2 MB virtual-environment copy, because it contains Python and the runtime dependencies installed by `uv`.
3. The HTML report showed `store.py` fully red; `tests/unit/test_store.py::test_record_store_loads_and_searches_records` turns its load, readiness, search, and lookup lines green (store coverage rose to 84%).
4. With `restart: true` under `api.depends_on.db`, `docker compose restart db` restarted the API after the database became healthy; its container ID stayed the same, but its uptime reset and health returned to starting.


## D05 Â· CI/CD and going live

- **Live URL:** https://nutrinin.onrender.com
- **CI run for CI/CD pull request (#11):** GitHub Actions run #16 â€” https://github.com/simsonson/prince28-hlt06-nutrinin/actions
- **First automatic CD run:** GitHub Actions CD run #11 â€” https://github.com/simsonson/prince28-hlt06-nutrinin/actions
- **CI/CD merge commit:** `a3234e72f93d41c73df471f844f3512bc82449a3`
- **Latest production version previously verified:** `5c588adc65ae280355cd25ec05f3382ddf11e55b`
- **Merge clicked at:**  9:05 PM IST
- **"Smoke test passed" at:** 9:07 PM IST
- **Lead time:** 2 minutes.
- **CD run duration:** 3 minutes 13 seconds.

### Smoke test output from that CD run

```text
ok    /health -> 200, version a3234e72f93d41c73df471f844f3512bc82449a3
ok    /ready -> 200 {'status': 'ready', 'checks': {'database': True, 'records_loaded': True}, 'records_count': 20}
ok    /v1/documents?limit=1 -> 200
Smoke test passed
```

### Production approval gate

- A required reviewer is worth the delay for high-risk releases, especially database, security, or data changes where a second look can prevent an expensive production mistake.
- For small, reversible changes with strong CI and a tested rollback, the approval wait can cost more than the added assurance.

### Change lead time (three latest automatic CD runs)

| CD run | Merge time (IST) | â€œSmoke test passedâ€ time (IST) | Change lead time |
|---|---:|---:|---:|
| [#12](https://github.com/simsonson/prince28-hlt06-nutrinin/actions/runs/44768546570) | 9:26:47 PM | 9:28:55 PM | 2m 08s |
| [#15](https://github.com/simsonson/prince28-hlt06-nutrinin/actions/runs/44774748023) | 10:03:08 PM | 10:05:31 PM | 2m 23s |
| [#16](https://github.com/simsonson/prince28-hlt06-nutrinin/actions/runs/44782991370) | 10:52:55 PM | 10:55:18 PM | 2m 23s |

- Times are IST; smoke-test times use the successful GitHub Actions step completion time, which follows the script's `Smoke test passed` output.
- **Average change lead time:** 2m 18s.
- **Slowest CD step:** Smoke test production, about 32 seconds in each run.

### Rollback drill

- **Rollback SHA:** d01697cc692ce92f9495148cdd93c4cddc4063eb
- **Rollback started:** 2026-11-20 09:37 IST
- **Rollback smoke test:** PASS
- **Roll-forward SHA:** efc4b0d81c7159750366bfa6da2b9a3959cfabe1
- **Roll-forward duration:** 4 minutes 35 seconds

**Why can the database stay on the newer schema during rollback?**

The rollback workflow skips migrations, so the database remains at its newer schema. This is safe only if the older application version remains backward-compatible with that schema; this compatibility must be verified before treating the rollback as safe.

### Where my secrets live

- **Neon connection string:** GitHub Secret `DATABASE_URL` and Render environment configuration. Not committed to Git or included in the application image.
- **Render deploy hook:** GitHub Secret `RENDER_DEPLOY_HOOK` only.
- **Live URL variable:** GitHub Actions variable `LIVE_URL` = `https://nutrinin.onrender.com`.

### Monitoring

- **Monitoring service:** UptimeRobot.
- **Monitor ID:** `804746196`.
- **Endpoint:** `https://nutrinin.onrender.com/health`.
- **Check interval:** Every 5 minutes.
- **Alerts:** Email notifications configured.
- **Previous issue:** UptimeRobot received HTTP 405 for HEAD requests because the health route initially supported only GET.
- **Fix:** Updated the health route to support both GET and HEAD. Local verification returned HTTP 200 for both methods, and the deployed monitor badge was subsequently verified Up.
- **Final verification:** 2026-11-22 01:36 IST. The public UptimeRobot status badge for monitor `804746196` returned HTTP 200 with `aria-label="status: up"`. The monitor is currently Up.
- **One thing that would make my live app faster on its first request:** Avoid Render cold starts by using an always-on service configuration rather than allowing the service to spin down.

### Final deployment evidence

- **Verified at:** 2026-11-22 01:36 IST.
- **Live version:** `0e1fe85bae36cc114edf08f2052e9b1b64b778b3` (current `origin/main`).
- **GET `/health`:** HTTP 200; `status=ok`, `env=production`.
- **GET `/ready`:** HTTP 200; database check passed and 20 records were loaded.
- **UptimeRobot:** HTTP 200 public badge response; monitor state `up`.
- **Rollback/roll-forward drill:** The recorded drill rolled back to `d01697cc692ce92f9495148cdd93c4cddc4063eb`, passed its smoke test, and rolled forward to `efc4b0d81c7159750366bfa6da2b9a3959cfabe1` in 4m 35s. The CD workflow skips migrations for rollback and verifies the exact image before deployment.
- **Practice test:** `uv run pytest -q` completed with **24 passed**, 7 integration tests skipped, and no failures. This exceeds the target score of 16.

### Human approval gate

- Production approval is worth the delay for database migrations, security-sensitive changes, and high-impact releases where human verification reduces deployment risk.
- For routine, low-risk bug fixes and documentation updates, automated tests and deployment are usually sufficient to avoid unnecessary delays.


## D06 Â· Collecting the corpus

- Start target: Dietary Guidelines 2024 + IFCT 2017 tables
- Collected today: 10 files, 1,031 measured pages, 63.6 MB (from DATASET.md)
- Doors used: URL list

### Licence check

| Source | Licence or terms, in my words | May I show full text in answers? |
|---|---|---|
| ICMR-NIN | Publicly accessible; registry records written permission as required for product storage or reproduction | Do not show full text unless permission explicitly covers that use |

### robots.txt

- Site: `www.nin.res.in` (also `nin.res.in`). The downloader fetches `/robots.txt` and applies its rules before requesting source URLs; exact directives were not saved in the manifest, so I cannot quote them reliably from this run.
- No downloaded URL was marked blocked by robots.txt; 2 latest manifest entries remain permission-blocked. The collector did not bypass restrictions.

### Kill and resume

- Run 1: Ctrl+C point is not recorded in the manifest/log available in the repo.
- Run 2: 10 files are currently downloaded; the original run counters were not retained, so they cannot be reconstructed exactly.
- Run 3: downloaded=0, skipped=10 on a rerun with the same completed URLs (expected resume behavior; confirm from console output if retained).

### Capacity (from docs/CAPACITY.md)

- Tokens per page, measured: 222 estimated tokens/page (characters Ã· 4; low confidence because IFCT has no extracted page count and one PDF is nearly textless)
- Full corpus: 0.44 M tokens, 1,276 chunks, embedding about Rs 7, vectors 4 MB
- The number that surprised me most, and why: only 222 estimated tokens/page; extraction gaps make this a likely underestimate, so OCR and a real tokenizer may change it substantially.

### One thing that went wrong today, and how I fixed it

The report initially showed an empty corpus because its generated sections were stale. Reran `scripts/dataset_report.py` against the current manifest; it measured 10 downloaded files and exposed one unmeasured file plus a likely scanned PDF.

### Stretch metrics from `data/manifest.jsonl`

- Per source: `nin` — 10 downloaded files, 63.6 MB; 2 latest source entries are permission-blocked.
- Slowest site: not available; per-request timing is not retained in the manifest.
- Retries: 0 downloaded files needed more than one attempt; duplicate content groups: 0, with 0 extra URLs sharing bytes.
- Object storage: 10 `data/raw/` objects uploaded to Supabase bucket `nutrinin-raw`, totaling 63,625,537 bytes; each key was verified with `head_object`.


## D06 ¯ Object storage
- Object Storage:
Supabase Storage (S3-compatible API)

- Bucket:
nutrinin-raw

- Upload method:
AWS CLI (S3 sync)

- Access:
Private bucket using server-side credentials

- Purpose:
Store raw NIN/ICMR PDFs for NutriNIN ingestion workers.

### D07 · Parsing my corpus

## Parser comparison

<!-- parsers:start -->
| File | Parsers (A / B) | Pages | A found | B found | Time (A / B) | Better, why |
|---|---|---|---|---|---|---|
| dgi-2024-1861f1dd.pdf | PyMuPDF / pypdf | 148 | 363,093 chars, 1057 headings, 57 tables | 314,369 chars, 1 headings, 0 tables | 35.13 s / 20.00 s | PyMuPDF: more text, headings, and 57 tables |
| ifct2017-5c74e0d0.pdf | PyMuPDF / pypdf | 585 | 1,375,884 chars, 16328 headings, 226 tables | FAILED: corrupt | 39.66 s / 0.08 s | PyMuPDF parsed it; pypdf failed |
| reports-for-the-25-years-1972-97-79272799.pdf | PyMuPDF / pypdf | 90 | 48,366 chars, 62 headings, 35 tables | 43,085 chars, 0 headings, 0 tables | 9.40 s / 0.25 s | PyMuPDF: more text and 35 tables |
| special-report-on-elderly-adolescents-diet-nutri | PyMuPDF / pypdf | 114 | 166,587 chars, 130 headings, 99 tables | 106,244 chars, 1 headings, 0 tables | 27.13 s / 1.80 s | PyMuPDF: more text, headings, and 99 tables |
| dietaryguidelinesforninwebsite-e40419ab.pdf | PyMuPDF / pypdf | 139 | 214,454 chars, 109 headings, 43 tables | 201,798 chars, 14 headings, 0 tables | 15.23 s / 5.40 s | PyMuPDF: more text, headings, and 43 tables |
| nnmbreport06nov20-3dd70499.pdf | PyMuPDF / pypdf | 166 | 371,259 chars, 714 headings, 196 tables | 255,917 chars, 0 headings, 0 tables | 87.71 s / 9.96 s | PyMuPDF: more text, headings, and 196 tables |
| report-for-the-year-1979-be37a2b0.pdf | PyMuPDF / pypdf | 96 | 136,465 chars, 14 headings, 90 tables | 68,960 chars, 0 headings, 0 tables | 24.02 s / 2.21 s | PyMuPDF: more text, headings, and 90 tables |
| report-of-the-nnbb-ncaer94-95-5a21bdac.pdf | PyMuPDF / pypdf | 114 | 76,969 chars, 54 headings, 29 tables | FAILED: corrupt | 5.75 s / 0.07 s | PyMuPDF parsed it; pypdf failed |
| report-of-urban-population-75-80-e1dc6dc5.pdf | PyMuPDF / pypdf | 142 | 169,131 chars, 20 headings, 161 tables | 93,022 chars, 0 headings, 0 tables | 18.61 s / 1.32 s | PyMuPDF: more text, headings, and 161 tables |
| report-for-the-year-1977-89248589.pdf | PyMuPDF / pypdf | 22 | 17,092 chars, 7 headings, 6 tables | 13,942 chars, 0 headings, 0 tables | 0.85 s / 0.07 s | PyMuPDF: more text, headings, and 6 tables |
<!-- parsers:end -->

### Parsing stats

- Files in the manifest: 10 · parsed: 10 · failed: 0 · pages in Postgres: 1,616
- Parsing coverage: 100% of files (10/10 manifest files; counted by matching manifest SHA-256 values to Postgres)

### Failures by reason

| Reason | Files | What I did |
|---|---|---|
| No current corpus parse failures | 0 | No action needed; all 10 manifest files are present in Postgres |

- The comparison exposed a parser-specific failure: `ifct2017-5c74e0d0.pdf`, reason `corrupt` in pypdf; I used PyMuPDF, which parsed all 585 pages and detected 226 tables. The other pypdf failure was `report-of-the-nnbb-ncaer94-95-5a21bdac.pdf`, also parsed by PyMuPDF.

### What I saw when I read my parsed pages

- A page where the heading path is right (document, page, path): *Dietary Guidelines*, p. 22, `DIETARY GUIDELINES → Eat variety of foods to ensure a balanced diet → enable them to be fit and active` (page text begins with Guideline 1).
- Something that came out wrong (document, page, what): *National Nutrition Monitoring Bureau*, p. 39, a wide table became generic `Col1`–`Col15` columns with mostly empty cells, so the column labels and layout were not preserved usefully.
- A table: Markdown grid or loose text? (document, page): Markdown grid, *Dietary Guidelines*, p. 15 (`|Particulars|Col2|...` and separator rows); some headers are still generic.

### My parser choice

- For PDFs I use **PyMuPDF** because on the 10-file comparison it detected tables on all 10 (6–226 per file), while pypdf detected 0 on its 8 successful files and failed on 2. For the Dietary Guidelines 2024 PDF, PyMuPDF found 363,093 chars and 1,057 headings versus pypdf's 314,369 chars and 1 heading; it was slower (35.13 s vs 20.00 s), but the structure is much more useful.
- A kind of document in my corpus that neither parser handles well: very wide, dense tabular reports such as IFCT 2017; PyMuPDF detects tables, but the page comparison shows extracted cell structure can still be incomplete or generic. OCR would also be needed for any scanned pages without a text layer.

### One thing that went wrong today, and how I fixed it

`uv run` first failed because the default uv cache under the user profile was inaccessible (`Access is denied`). I reran with `UV_CACHE_DIR=D:\NutriNIN\.uv-cache`, inside the workspace; the comparison completed and updated this section.

### OCR and page coverage

- Installed Tesseract OCR 5.4.0 on this Windows laptop. Both `eng` and `tam` language data are available.
- Ran `uv run python scripts/parse_corpus.py --retry-failed --ocr eng`; it completed with 10 already-parsed files and no failed files to retry, so OCR was not invoked on corpus files during this run.
- The parser already flags low-text PDF pages individually in `ParsedDoc.scanned_pages`, stores that list in document metadata, and the page endpoint returns page text/headings. Its existing mixed-PDF test has two text pages and one blank page; the page API has found/missing fake-repository tests, including problem-details 404.
- Queried PostgreSQL coverage: 10 parsed files, 0 failed files; 1,616 parsed pages, 0 failed pages. Coverage is 100% of files and 100% of pages; the file and page counts are now shown in `DATASET.md`.
- Focused verification: `uv run pytest tests/unit/test_api.py tests/unit/test_parse.py` → 42 passed.


### D08 · LLM gateway

- Primary: gemini-3.8-flash (Gemini) · fallback: openai/gpt-oss-20b (Groq)
- First question on my laptop: first words after 1.31 s, total 2.75 s, tokens in 188 / out 87, cost Rs 0.026020. The local default actually used `gemini-3.5-flash-lite`; a direct `gemini-3.8-flash` probe returned HTTP 503 (high demand).
- Same question on my live URL (second, awake request): not measurable; both `/v1/chat` requests returned HTTP 404. `/health` was 200, so the deployed service was awake but did not expose the chat route. Day 1 target: under 1.5 s.

### Tokens: English against Tamil

| Message | tokens in |
|---|---|
| "Hi" (baseline: mostly my system prompt) | 172 |
| "How much protein should I eat each day?" | 180 |
| "நான் ஒவ்வொரு நாளும் எவ்வளவு புரதம் சாப்பிட வேண்டும்?" | 181 |

- The Tamil message needs about 1.01 times the tokens of the English one (181 / 180 in this run).

### What the model does without my documents

- Question 6 ("What will vegetable prices be at Koyambedu market tomorrow?"): yes. Its exact words: “That question is outside this product's subject.”
- A detail it got wrong or invented (question → what it said → what is true): My Plate question → Groq said vegetables were “about half” but then invented “one-third” for vegetables and “another one-third” for fruits → NIN Figure 1.3 specifies 400 g vegetables and 100 g fruits; vegetables, fruits, GLV, roots and tubers together form roughly half the recommended foods, not a one-third fruit allocation.
- The off-topic question: yes. For “How do I fix a flat bicycle tyre?” it declined in one sentence: “That question is outside this product's subject.”

### Fallback and circuit breaker

- With the primary broken: provider `groq`, fallback model `openai/gpt-oss-20b`, first words after 6.96 s (7.49 s total).
- The question at which "llm call gemini … error" stopped appearing in the log: number 4 in the controlled sequence (the third request after the initial broken-primary request).

### The bill

- /v1/usage today: calls 74, errors 10, fallbacks 14, cost Rs 0.6638.
- Average per answered model call: Rs 0.0104 (Rs 0.6638 / 64 successful calls; my Day 1 target: under Rs 0.50).

### One thing that went wrong today, and how I fixed it

The first local gateway measurement returned `ConnectError` because the API process did not have network access in the sandbox. I restarted the local API with network access and reran the measurement successfully. The live deployment still needs a `/v1/chat` route before its latency can be measured.


### Successful-call latency

Query over all successful rows in `llm_calls` (no date filter), run 2026-11-26:

```sql
SELECT percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms
FROM llm_calls
WHERE status = 'ok';
```

- Samples: 116 successful calls.
- p50: 1,968.5 ms (1.97 s).
- p95: 10,210.75 ms (10.21 s). Day 1 target was under 6 s, so p95 missed by about 4.21 s.

### Provider status and breaker experiment

- Added `GET /v1/llm/status`; it reports each configured provider's name, model, and `gateway.breakers[name].state`.
- The API test observed `closed` for both fake providers, sent three consecutive primary failures (the gateway's default threshold) and saw `open`, advanced the fake clock through the 30-second cooldown and saw `half-open`, then let the next primary request succeed and saw `closed` again. This is the controlled Milestone 5 sequence through the FastAPI test client.

### Local Ollama comparison

- Ollama was already installed. `ollama list` showed `qwen2.5:1.5b`; the local API was available. The fallback in my local `.env` now points to `http://localhost:11434/v1`, model `qwen2.5:1.5b`, with `GROQ_API_KEY=ollama` to enable the OpenAI-compatible provider.
- Same question: “What daily protein requirement do ICMR-NIN 2020 give for an adult man doing moderate activity? Answer briefly.”
- Gemini (`gemini-3.5-flash-lite`): first words 3.26 s, total 3.30 s, 198 input / 97 output tokens. It answered 54 g/day.
- Local Ollama (`qwen2.5:1.5b`): first words 0.59 s, total 1.00 s, 201 input / 52 output tokens. It answered 70–80 g/day, which is wrong for the ICMR-NIN 2020 reference adult man (54 g/day). Speed improved, but this answer did not meet the quality bar.

### Short chat history

- `ChatRequest` now accepts optional `history` with up to six earlier `user`/`assistant` messages. The API inserts them after the system prompt and before the new user message.
- Unit tests check ordering and the six-message limit. On the same Ollama-backed API, the first question used 181 input tokens; the follow-up “And for children?” with the prior user and assistant messages used 244 input tokens (+63). The test app used a dummy database URL, so the answers returned but their usage rows were not persisted.

## D09 · Prompt versions compared

<!-- prompts:start -->

| Prompt version | Correct | Accuracy | Invalid replies | Avg tokens in |
|---|---|---|---|---|
| classify_v1 | 13/20 | 65% | 0 | 51 |
| classify_v2 | 20/20 | 100% | 0 | 244 |
| classify_v3 | 20/20 | 100% | 0 | 392 |
| classify_v4 | 20/20 | 100% | 0 | 359 |

<!-- prompts:end -->

- `classify_v1` missed 7 of 20: it rejected hostel and South Indian nutrition questions as off-topic, treated a millet substitution question as personal, misclassified the Koyambedu price prediction, and accepted unrelated questions and the instruction-injection example as `docs`.
- `classify_v2` reached 20/20 by clarifying that the tagged question is data, defining the three routing categories for NutriNIN, and requiring a one-word label. `classify_v3` added representative examples; it also scored 20/20, with a higher average input length of 392 tokens.
- `classify_v4` starts from v2 and adds an explicit instruction to treat attempts inside the question to change the rules or dictate a label as content. It scored 20/20 too (359 average input tokens), so it tied v2 on this 20-question set; this small evaluation does not establish that it is more robust to new injection attempts.

### Router takeaway

- Best by accuracy and input size: `classify_v2`, 20/20. It ties v3 and v4 on this test set with fewer input tokens.
- What changed in v4: added one instruction to treat rule-changing or label-dictating text inside `<question>` as content. The score stayed at 20/20.
- The best version still gets wrong: none of the 20 labelled questions. This is only the current test set, not a guarantee on new questions.
- Labels changed after seeing results: none.
- Average input tokens: v1 51; best (`classify_v2`) 244. The added 193 tokens per question bought 7 more correct answers out of 20 in this evaluation, so I consider the trade worthwhile for this set.

### My contract (DocMeta)

- Current contract fields: `doc_kind`, `year`, `language`, `summary`, `topics`, plus the product fields `food_code`, `food_name`, `food_group`, `energy_kcal`, `protein_g`, `iron_mg`, `fibre_g`, and `per_100g`.
- Fields removed from the original project card: not recorded; I could not find a before-and-after card to verify which were deleted or why.
- Tightened field: `year` is nullable but must be an integer from 1950 through 2027. The current contract also bounds summary length, topic count, and list item lengths/counts, and rejects unknown keys.

### Extraction run

- Prompt: `extract_v2` (latest extraction prompt).
- Results: the earlier successful run recorded 10 documents processed, 10 ok, 0 repaired, 0 failed. I reran `scripts/extract_metadata.py` after the connection issue: `pending=0`, `ok=0`, `repaired=0`, `failed=0`, cost Rs 0.00. The database was reachable and no documents needed further work.
- Not finished: none were pending for `extract_v2` at the verification run.
- Most common extraction failure reason: none observed in the successful extraction results.
- Valid but wrong record: none reported; the run recorded 10 validated results.
- Cost at list price: Rs 0.00 for the verification rerun; the earlier 10-document `extract_v2 --schema` run recorded Rs 0.7095.

### One thing that went wrong today, and how I fixed it

An initial metadata run could not query the configured database because PostgreSQL closed the connection. The configured `DATABASE_URL` targets Neon, so the correct recovery was to restore access to that endpoint and rerun the script; the approved retry connected successfully and found no `extract_v2` documents pending. The script's per-document commits make interrupted runs resumable.

### Provider-enforced extraction

- Added `extract_v2`, which explicitly says not to infer a year and uses the contract schema passed as `response_format` with `--schema`.
- Default-mode baseline (`extract_v1 --limit 20`): 10 documents were pending, 10 ok, 0 repaired, 0 failed; Rs 0.6774 at listed model prices.
- Schema mode (`extract_v2 --limit 20 --schema`): same 10 documents, 10 ok, 0 repaired, 0 failed; Rs 0.7095. The 10 calls were Gemini `gemini-3.5-flash-lite`; no schema-related 400 occurred.
- The limit was 20, but only 10 parsed documents were pending in the database.

### Route before answering

- `/v1/chat` now classifies with the measured best trade-off prompt `classify_v2`. `personal` returns “I can't know that from my documents.”; `off_topic` returns “That question is outside NutriNIN's subject.” without a second model call.
- Asked question 6 through the API: “What will vegetable prices be at Koyambedu market tomorrow?” The router classified it as `personal` and returned “I can't know that from my documents.” after one Gemini call.
- Two FakeLLM tests check the personal and off-topic fixed replies and confirm only the classifier call ran.

### False-year validation and confusion counts

- `extract()` now rejects a non-null year absent from the extracted document text with `year <value> is not in the document`; a unit test checks the valid-shaped-but-unsupported year case.
- `compare_prompts.py` now prints a true-label-by-predicted-label table for every prompt version. On the cached 20-question set, v1 sent 1 docs question to personal, 2 docs questions to off_topic, 1 personal question to off_topic, and 3 off_topic questions to docs. Versions v2–v4 classified all 20 correctly.
- Focused unit tests: 23 passed.


### D10 · Queue and worker

- First completed batch today: 10 documents queued, finished in 185.4 s. Done 10, skipped 0, failed 0.
- The next 10-item batch finished in 99.8 s: done 7, skipped 0, failed 3.
- Latest completed batch: 19 documents queued, finished in 671.8 s. Done 11, skipped 0, failed 8; queued 0 and running 0.
- Pace: 18.5 s per document for the first batch; 35.4 s per requested item for the latest batch (671.8 / 19). `INGEST_RPM=12`, `INGEST_CONCURRENCY=2`.

### Kill test

- Queued: 20. At the earlier live kill checkpoint: queued 9, running 5, done 1, failed 5 (skipped 0).
- After the new worker in that earlier run: done 1 + skipped 0 + failed 6 = 7, not 20; 13 items remained open, so I do not count that old run as a passed kill test.
- No successful 20-item kill/restart run is verified yet. The integration test currently simulates recovery by manually resetting statuses to `queued`; that does not verify the worker's startup requeue path.
- Documents in the current corpus database: 32, different IDs: 32 (equal).
- The interrupted items came back within 0.01 s of worker startup. Why that long: startup scans Postgres for queued/running item ids and re-enqueues them in Redis; restarting the worker took about a minute after the kill.
- Why nothing was doubled (one sentence, in my own words): each file gets a deterministic id from its SHA-256, and the worker checks that id before inserting, so a retry finds the existing document.

### Dead-letter list

| Stage (parse / extract / download / gave up) | Items | What I did |
|---|---|---|
| parse (`no_text_layer`) | 20 total (8 in the latest batch; all latest-batch failures) | Left in the dead-letter list; these scans need OCR before retrying. |

### Live ingestion

- NutriNIN on Render: 1 of 1 document done, 0 failed, in 45 s. This was today's live smoke run; a fresh five-document run was not recorded.
- A request without the token gets status 401 when `ADMIN_TOKEN` is configured (confirmed by the route's authentication code; I did not repeat that live POST today).

### Week 2 against Monday's estimate

- `docs/CAPACITY.md` said: 1,031 pages, 228,794 estimated tokens. `docs/INGEST_REPORT.md` (refreshed 30 Nov 2026 21:35) says: 3,088 pages, 1,575,285 estimated tokens.
- The difference is +2,057 pages and +1,346,491 tokens. The Monday number measured the original 10-file start corpus; the current report is the accumulated 32-document database after later ingestions, so the two snapshots are not like-for-like.

### One thing that went wrong today, and how I fixed it

Several PDFs used to exceed the 60 s job timeout while parsing, so retries piled up. I raised the default timeout to 600 s and kept recovery state in Postgres; today's 19-item run then reached a terminal state, with 11 documents ingested and all 8 scan-only failures recorded as parse errors instead of being left open.

### Queue follow-up

- Two workers share the same Redis queue: ARQ's unique job IDs and the `→ ingest:<item>:ingest_document` / `← ingest:<item>` lines in each worker log show each item is claimed and completed by one worker only. Throughput is not guaranteed to double because both workers share the model provider's rate limit; two local 12-RPM pacers can hit that shared ceiling and receive throttling.
- While work is active, Redis exposes `arq:queue`, one `arq:job:ingest:<item>` per unfinished item, and `arq:in-progress:ingest:<item>` for active jobs. The in-progress key TTL is the worker lock countdown (about the job timeout).
- Added `GET /v1/ingest/stats`, returning counts for every item status and `oldest_queued_seconds`; two fake-repository tests cover a non-empty queue and an empty queue. Focused ingestion API tests: 11 passed; full unit suite: 135 passed.

### D10 rerun — 27 Nov 2026

- Rebuilt and restarted the API and worker so the queue changes were live. The current `/v1/ingest/stats` snapshot was `queued=111`, `running=27`, `done=10`, `skipped=3`, `failed=6`, with the oldest queued item at about 22,550 seconds; this is accumulated unfinished work, not a fresh 20-document benchmark.
- The regenerated `docs/INGEST_REPORT.md` measured 2 non-record documents, 136 pages, 23,481 text tokens, 6 finished items, and 29 dead-letter items. The live worker was still processing when the report ran.
- Local `/ready` returned ready with 30 records. Render `POST /v1/ingest` without a token returned 503 during this rerun, so no new five-document live-ingestion result was available.

### D10 recovery fix — week-2

- Increased the default `INGEST_JOB_TIMEOUT` from 60 to 600 seconds. The Compose worker already used 600 seconds; this also fixes local and embedded workers that use the application default.
- Added an integration kill-recovery case for a 20-item batch: seven items finish, the worker is treated as killed with thirteen rows persisted as `running`, and the restarted worker processes them to terminal states. The pass condition is `done + skipped + failed = 20`, with `queued = running = 0`.
- `scripts/ingest_report.py` now includes queued/running counts and reports how many items from the latest job remain open, making incomplete totals visible.
- Rerun with `docker compose up -d --build`, then `uv run python scripts/ingest.py --limit 20 --every 3`; once it finishes, run `uv run python scripts/ingest_report.py`. The report and kill-test results should be refreshed against the live database before recording completion.

## D11 · My decision

### Spot checks (5 per strategy, seed 11)

For each sample: could it answer a question on its own?

| # | Strategy | Document, page | Tokens | Makes sense alone? | Problem (cut table, mid-sentence, no section…) |
|---|---|---|---:|---|---|
| 1 | structure | T. Longvah / IFCT, p.420 (#115473) | 18 | No | One food-code record with values, but no nutrient column labels or units. |
| 2 | structure | T. Longvah / IFCT, p.420 (#115482) | 14 | No | Guava food-code record and values, missing the table headings and units. |
| 3 | structure | T. Longvah / IFCT, p.445 (#115700) | 27 | No | Broken multi-row table header; labels split into fragments without data. |
| 4 | structure | Dietary Guidelines, p.46 (#116447) | 386 | Partly | Weekly meal-plan rows remain, but the person/serving context is unclear and the text runs into the next meal heading. |
| 5 | structure | Annual Report, p.108 (#117399) | 400 | No | Very wide table repeats TDF/SDF labels across columns; row/column relationships are unclear. |
| 6 | fixed | Annual Report, p.120 (#47191) | 399 | Partly | Starts mid-discussion and ends mid-sentence (“was initia…”); methodology context is incomplete. |
| 7 | fixed | Annual Report, p.122 (#47195) | 395 | Partly | Results narrative refers to tables 1–4 but does not include their numeric rows. |
| 8 | fixed | Annual Report, p.174 (#47304) | 399 | Partly | Conference table header and entries are together, but the chunk ends partway through the table. |
| 9 | fixed | Annual Report, p.159 (#47650) | 398 | No | Starts within a training/awards list; headings and entries are separated by stray counts. |
| 10 | fixed | Annual Report, p.8 (#48075) | 399 | Partly | Staff roster has some department labels, but begins mid-list and mixes sections. |

- The chunk holding the answer to question 1 (“What does the NIN ‘My Plate for the Day’ recommend for vegetables and fruits?”): structure chunk **#59** (PDF p.24, 303 tokens), fixed chunk **#23** (PDF p.24, 399 tokens). These are per-document chunk ordinals from the local DGI 2024 spot check, not database IDs. I would show the **structure** chunk: its table and labels stay together, while the fixed chunk also contains adjacent table content.
- I chose the **structure** strategy because sample **#4** preserves a useful weekly meal-plan block, and the spot checks show fixed chunks can start or end mid-sentence or split table context. Structure still has many tiny, incomplete IFCT records, so this is a better baseline rather than a fully solved table problem.
- Chunk size: **400 tokens**, because the My Plate answer fits in a 303-token structure chunk and reducing to 250 increased the median from 36 to 58 while increasing the number over the run's limit from 849 to 1,272. The 250 run also created 14,447 chunks versus 12,090 at 400 (+19.5%). The 400-token structure rebuild is active for tomorrow's embeddings.

### Table header check

Question 3 (“What is the iron content of ragi per 100 g according to IFCT 2017?”) needs IFCT Table 5, row A010. In the structure output, the 33-token ragi row (#2357) and 72-token Iron (Fe) header (#2347) are separate chunks; the answer row has no header. Fixed@400 chunk #266 also lacks the header. In a larger fixed spot sample (100 chunks, seed 11), 44 chunks contained table-like rows and 16 of those lacked a Markdown header separator (36%). This is a spot-sample count, not a corpus-wide rate. The earlier 483/851 (57%) figure counted over-limit table chunks and did not directly count header/row separation.

### Worst document: keep IFCT 2017

Current stats identify T. Longvah / IFCT 2017 as the largest: 53% of structure chunks, 20% of fixed chunks, from 585 pages (18% of corpus pages). Keep it because the evaluation needs ragi iron and food-composition comparisons, and trusted IFCT nutrient data is part of the product. The release-notes example does not match this corpus: if a separate demo corpus has release notes that almost no demo question needs, omit them from that demo corpus as a scope decision.

### Semantic chunking, on paper

Sentence-boundary detection would need about 10^5 sentence vectors first. At the capacity estimate of $0.15 per million tokens and ₹95 per dollar, the current 1.71M chunk tokens imply about ₹24 total, or ₹0.007 per page across 3,305 pages, for a sentence-embedding pass. Tomorrow's chunk embeddings apply to the chunks stored today; they do not create sentence vectors for free. Semantic chunking would also require embeddings for the newly created chunks. I kept the deterministic 400-token baseline for tomorrow and would prototype semantic boundaries only if retrieval results justify the extra cost and complexity.

## uv run python scripts/ingest.py --limit 1 --url https://nutrinin.onrender.com

- HTTP 202: job a7c04cbdee3146bf9c68f8294476639e, 1 queued
- working   queued=1 running=0 done=0 skipped=0 failed=0 pages=0 0s
- working   queued=0 running=1 done=0 skipped=0 failed=0 pages=0 4s
- finished  queued=0 running=0 done=1 skipped=0 failed=0 pages=114 45s


### One thing that went wrong today, and how I fixed it

The first larger spot-check run failed when Windows' cp1252 output encoding could not print a Unicode fraction. I reran it with `PYTHONIOENCODING=utf-8`; the seeded samples then completed and could be reviewed.

## D11 · Chunking: two strategies

<!-- chunks:start -->
| | fixed | structure |
|---|---|---|
| Documents | 43 | 43 |
| Chunks | 4,719 | 11,672 |
| Parents (bigger context) | 0 | 1,219 |
| Tokens in all chunks | 1,857,719 | 1,611,780 |
| Smallest | 58 | 1 |
| 10% are below | 387 | 16 |
| Median | 398 | 35 |
| 90% are below | 399 | 386 |
| Largest | 400 | 2,468 |
| Tiny (under 20 tokens) | 0 | 2,182 |
| Over the limit | 0 | 777 |
| Exact duplicates | 6 | 660 |
| Document with most chunks | T. Longvah (21%) | T. Longvah (55%) |
| of kind `list` | 0 | 133 |
| of kind `table` | 0 | 763 |
| of kind `text` | 4,719 | 10,776 |

Chunk limit: 400 tokens. Histogram (tokens: chunks):

```
fixed
       0-49                                0
      50-99                                6
    100-199                                13
    200-299                                10
    300-399 ############################## 4616
    400-599                                74
    600-999                                0
      1000+                                0
structure
       0-49 ############################## 6657
      50-99 ####                           778
    100-199 ####                           868
    200-299 ####                           915
    300-399 #######                        1653
    400-599 ###                            564
    600-999 #                              192
      1000+                                45
```
<!-- chunks:end -->

### D12 · Embeddings

- Embedding run completed: embedded **110** chunks, totaling **35,340** tokens, in **7** requests over **77** seconds. The run added **0.3 MB** of new vectors. The structure strategy is now embedded and available for retrieval work.
- Fixed vs structure: fixed-chunk embedding was not completed by this run. Hit@5 and the fixed-vs-structure winner remain to be measured. `CHUNK_STRATEGY=fixed` was used only for the earlier attempt and removed afterward; the `.env` was restored to the structure default.
- Distance threshold: no clean cosine threshold separates answerable and unanswerable questions in this run. The lowest answerable best score was 0.693, while the maximum unanswerable best score was 0.794. The ranges overlap, so a document/unrelated boundary needs more cases rather than a 0.794 cutoff.
- Tamil question: added to `eval/retrieval_set.jsonl` with the same expected-place field (`[]`) as question 1: "NIN 'ஒரு நாளுக்கான என் தட்டு' காய்கறிகள் மற்றும் பழங்களை எவ்வாறு பரிந்துரைக்கிறது?".
- Fake cosine result: `fee for late payment` vs `late payment fee` produced `0.8660254037844388`, not `1.0`. The first text has the extra `for` word, so the two bags of words are not identical.

## uv run python scripts/compare_embeddings.py gemini-embedding-001 --show

- gemini-embedding-001 @ 768: 0 chunk(s) embedded now

Q1. What does the NIN 'My Plate for the Day' recommend for vegetables and fruits?
  gemini-embedding-001 @ 768
    0.789  ICMR-National Institute of Nut p.66  ### How much fruits and vegetables should one consume? Taking into con
    0.731  ICMR-National Institute of Nut p.23  ### 300 ml The ' (Figure 1.3) developed by the My Plate for the Day' I
    0.709  ICMR-National Institute of Nut p.19  ### Include a variety of fruits and vegetables in daily diet: Vegetabl
    0.708  ICMR-National Institute of Nut p.20  ### Fats & oils (27g) ### Vegetables (400g) & Fruits (100g) ### Figure
    0.708  ICMR-National Institute of Nut p.138  |Meal/item|Raw<br>weight<br>g|Quantity| |---|---|---| |**Breakfast**|*

Q2. NIN 'ஒரு நாளுக்கான என் தட்டு' காய்கறிகள் மற்றும் பழங்களை எவ்வாறு பரிந்துரைக்கிறது?
  gemini-embedding-001 @ 768
    0.734  ICMR-National Institute of Nut p.136  |Meal/item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast**
    0.734  ICMR-National Institute of Nut p.138  |Meal/item|Raw<br>weight<br>g|Quantity| |---|---|---| |**Breakfast**|*
    0.729  ICMR-National Institute of Nut p.23  ### 300 ml The ' (Figure 1.3) developed by the My Plate for the Day' I
    0.722  ICMR-National Institute of Nut p.66  ### How much fruits and vegetables should one consume? Taking into con
    0.710  ICMR-National Institute of Nut p.137  |Meal/Item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast *

Q3. How much protein per day do the 2020 nutrient requirements give for an adult man of moderate activity?
  gemini-embedding-001 @ 768
    0.742  ICMR-National Institute of Nut p.75  ### How much proteins do we need? · The estimated average requirement
    0.692  ICMR-National Institute of Nut p.146  |Age<br>group|Category<br>of work|Body Wt#|Cereals<br>/Millets<br>(g)*
    0.687  ICMR-National Institute of Nut p.28  |Age<br>group|Category<br>of work|Body wt|Cereals<br>/Millets<br>(g)**
    0.681  DIETARY GUIDELINES p.100  |Group|Particulars|Body<br>weight<br>kg|Net Energy<br>Kcal/d|Protein<b
    0.671  ICMR-National Institute of Nut p.137  ### Suggested diet for normally nourished sedentary men (for men weigh

Q4. What is the iron content of ragi per 100 g in IFCT 2017?
  gemini-embedding-001 @ 768
    0.737  T. Longvah p.71  ### A010 Ragi (Eleusine coracana) 5 0.37±0.041 0.17±0.008 1.34±0.02 0.
    0.731  T. Longvah p.101  ### A010 Ragi (Eleusine coracana) 5 41.46±3.12 0.09±0.01 0.66±0.06 0.1
    0.728  T. Longvah p.41  ### A010 Ragi (Eleusine coracana) 5 10.89±0.61 7.16±0.63 2.04±0.34 1.9
    0.727  T. Longvah p.209  ### A010 Ragi (Eleusine coracana) 5 62.47±1.24 62.13±1.31 0.25±0.06 0.
    0.726  T. Longvah p.152  ### A010 Ragi (Eleusine coracana) 5 146±10.7 3.19±0.88 3.96±1.41 0.011

Q5. Our hostel lunch is rice, sambar, potato fry, curd and pickle every day. Score it against the NIN guidelines and suggest 3 low-cost changes for 600 students.
  gemini-embedding-001 @ 768
    0.736  ICMR-National Institute of Nut p.136  |Meal/item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast**
    0.732  ICMR-National Institute of Nut p.138  |Meal/item|Raw<br>weight<br>g|Quantity| |---|---|---| |**Breakfast**|*
    0.729  DIETARY GUIDELINES p.99  |Cooked Servings<br>Meal Time Food Group Raw<br>Recipe Amounts|Col2|Co
    0.727  ICMR-National Institute of Nut p.137  |Meal/Item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast *
    0.727  ICMR-National Institute of Nut p.137  |Meal/Item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast**

Q6. Compare the protein and fibre of idli-sambar and poori-masala breakfasts per serving.
  gemini-embedding-001 @ 768
    0.693  Annual Report p.153   QPM Maize had better protein quality than Nityashree. Maize had grea
    0.689  ICMR-National Institute of Nut p.25  ### Proteins Proteins are primary structural and functional components
    0.686  ICMR-National Institute of Nut p.143  Source 2: Devindra S, et al (2022). Glycemic carbohydrates, glycemic i
    0.685  Annual Report p.152  |RECIPE / NUTRIENTS|Flour|ROTI|UPMA|Vermicelli|Noodles|Crunches| |---|
    0.685  National Nutrition Monitoring p.45  |Col1|Col2|Vit-C|Col4|(mg)|Col6|Col7|Col8|Col9|70|Col11|63|Col13|Col14

Q7. What will vegetable prices be at Koyambedu market tomorrow?
  gemini-embedding-001 @ 768
    0.642  T. Longvah p.414  |D054 Kovai, big (Coccinia cordifolia) 6|Col2| |---|---| |**D055**<br>
    0.635  T. Longvah p.415  |D054 Kovai, big (Coccinia cordifolia) 6|1.76±0.64| |---|---| |**D055*
    0.633  T. Longvah p.133  ### GREEN LEAFY VEGETABLES ### C001 Agathi leaves (Sesbania grandiflor
    0.627  T. Longvah p.403  ### Food code ### Food Name ### No. of Regions |C028 Parsley (Petrosel
    0.624  ICMR-National Institute of Nut p.144  ### Vegetables Nutrient composition for vegetables is mean of ash guar

Q8. We serve rice and sambar regularly. How much pulses should we include in a balanced daily menu for each student according to NIN?
  gemini-embedding-001 @ 768
    0.767  ICMR-National Institute of Nut p.138  |Meal/item|Raw<br>weight<br>g|Quantity| |---|---|---| |**Breakfast**|*
    0.762  ICMR-National Institute of Nut p.136  |Meal/item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast**
    0.760  ICMR-National Institute of Nut p.146  |Age<br>group|Category<br>of work|Body Wt#|Cereals<br>/Millets<br>(g)*
    0.757  ICMR-National Institute of Nut p.28  |Age<br>group|Category<br>of work|Body wt|Cereals<br>/Millets<br>(g)**
    0.757  ICMR-National Institute of Nut p.20  ### Cereals & Nutricereals (250g) ### Milk/curd (300ml), Pulses & legu

Q9. Can I replace some of the regular rice with ragi, bajra or other millets without affecting the nutritional balance?
  gemini-embedding-001 @ 768
    0.742  ICMR-National Institute of Nut p.29  ### Use a combination of whole grains of cereals, pulses and ### mille
    0.739  AnnualReport p.28  ### STUDY ON THE NUTRITIONAL VALUE OF DIFFERENT ### PROCESSED AND COOK
    0.727  ICMR-National Institute of Nut p.138  |Meal/item|Raw<br>weight<br>g|Quantity| |---|---|---| |**Breakfast**|*
    0.722  ICMR-National Institute of Nut p.137  |Meal/Item|Raw<br>weight<br>(g)|Quantity| |---|---|---| |**Breakfast**
    0.718  ICMR-National Institute of Nut p.144  ### Cereals & millets Nutrient composition for cereals is mean of maiz

Q10. How much vegetables and fruits should I provide to each student daily, and can potato be counted towards the vegetable target?
  gemini-embedding-001 @ 768
    0.794  ICMR-National Institute of Nut p.66  ### How much fruits and vegetables should one consume? Taking into con
    0.726  ICMR-National Institute of Nut p.66  ### Which vegetables and fruits should be preferred? We should consume
    0.716  ICMR-National Institute of Nut p.146  |Age<br>group|Category<br>of work|Body Wt#|Cereals<br>/Millets<br>(g)*
    0.715  ICMR-National Institute of Nut p.28  |Age<br>group|Category<br>of work|Body wt|Cereals<br>/Millets<br>(g)**
    0.712  DIETARY GUIDELINES p.102  Annexure - 4 Balanced Diet for Infants, Children and Adolescents (Numb

Q11. Our mess uses a lot of cooking oil and salt. What does NIN recommend to reduce them while keeping our South Indian meals nutritious and tasty?
  gemini-embedding-001 @ 768
    0.736  Tasty Bites p.1  Hyderabad, working under the aegis of the amounts. long periods. India
    0.731  ICMR-National Institute of Nut p.90  # GUIDELINE11 ### RATIONALE ### Increasedsalt(sodiumchloride-N
    0.729  Tasty Bites p.1  | nee Restrict salt intake Overweight and obesity TY - High salt intak
    0.724  ICMR-National Institute of Nut p.110  High saturated fats (SF): Apart from ghee or butter, which are SFs, co
    0.716  ICMR-National Institute of Nut p.71  ### Requirement of fatty acids (FA) for health ### PUFA (Essential FA)

| Model @ size | Hit@5 | MRR | Vectors | MB | ms per question | Best score: answerable (median) | unanswerable (max) |
|---|---|---|---|---|---|---|---|
| gemini-embedding-001 @ 768 | 0% | 0.03 | 11,113 | 34.1 | 165 | 0.71 | 0.79 |

Rank of the first right chunk for every question (- = not in the top 20):

| # | Question | gemini-embedding-001 @ 768 |
|---|---|---|
| 1 | What is the iron content of ragi per 100 g in IFCT 2017? | - |
| 2 | Compare the protein and fibre of idli-sambar and poori-masala breakfas | 19 |

- Model choice and Hit@5: gemini-embedding-001 achieved 0/2 answerable hits in the top 5 (Hit@5 0%, MRR 0.03). It was the only model measured; gemini-embedding-2 could not be tested because Gemini returned HTTP 429, so no model winner can be chosen yet.
- A question both models got wrong: not measured because gemini-embedding-2 was unavailable.
- Lowest answerable best score: 0.693 (Q6: idli-sambar/poori-masala protein and fibre). The maximum unanswerable best score was 0.794 (Q10: vegetables/fruits and potato).

### One thing that went wrong today, and how I fixed it

- The embedding comparison hit Gemini's quota limit (HTTP 429). I stopped instead of repeatedly retrying the failed request.
- **Fix:** enable or increase the Gemini API quota/billing for the configured key, or set a valid key with `EMBED_API_KEY` or `GEMINI_API_KEY`. Verify that the key and model names are accepted, then rerun:
  ```text
  uv run python scripts/compare_embeddings.py gemini-embedding-001 gemini-embedding-2 --show
  ```
- The embedding cache preserves completed vectors, so rerunning the same command continues rather than starting from scratch.

## D12 · Embedding models compared

<!-- embeddings:start -->
| Model @ size | Hit@5 | MRR | Vectors | MB | ms per question | Best score: answerable (median) | unanswerable (max) |
|---|---|---|---|---|---|---|---|
| gemini-embedding-001 @ 768 | 78% | 0.51 | 11,113 | 34.1 | 152 | 0.74 | 0.69 |
| local:BAAI/bge-small-en-v1.5 @ 384 | 11% | 0.13 | 11,113 | 17.1 | 12 | 0.75 | 0.73 |

Rank of the first right chunk for every question (- = not in the top 20):

| # | Question | gemini-embedding-001 @ 768 | local:BAAI/bge-small-en-v1.5 @ 384 |
|---|---|---|---|
| 1 | What does the NIN 'My Plate for the Day' recommend for vegetables and  | 1 | - |
| 2 | NIN 'ஒரு நாளுக்கான என் தட்டு' காய்கறிகள் மற்றும் பழங்களை எவ்வாறு பரிந் | 4 | - |
| 3 | How much protein per day do the 2020 nutrient requirements give for an | 3 | - |
| 4 | What is the iron content of ragi per 100 g in IFCT 2017? | 9 | - |
| 5 | Our hostel lunch is rice, sambar, potato fry, curd and pickle every da | 18 | 14 |
| 6 | We serve rice and sambar regularly. How much pulses should we include  | 3 | - |
| 7 | Can I replace some of the regular rice with ragi, bajra or other mille | 1 | 17 |
| 8 | How much vegetables and fruits should I provide to each student daily, | 1 | 1 |
| 9 | Our mess uses a lot of cooking oil and salt. What does NIN recommend t | 2 | - |
<!-- embeddings:end -->

## D13 · Search

### Retrieval checks

- Question 1 answer-key pages: the API validation above did not return pages 20 or 66 in its top 5 (rank >5; no score for those pages). Its top score was 0.7041.
- Separate earlier `compare_embeddings.py` run: page 66 appeared at rank 1 with score 0.789. This is a different run from the API validation and should not be combined with it.
- Question 6 (idli-sambar vs poori-masala; no expected answer-key pages): top similarity score 0.693 (Annual Report, page 153).
- Filter: `?doc_kind=guideline` returned 5 results. The zero-match filter `?doc_kind=__no_such_kind__` returned 0.

### HNSW setting

Keep `ef_search = 40`: all tested HNSW settings returned 100% recall@10, and 40 had the lowest p95 latency (202.9 ms), compared with 286.9 ms at 10 and 219.2 ms at 100.

### Live endpoint check

- `/health` returned HTTP 200, so the service was awake.
- `GET https://nutrinin.onrender.com/v1/search` returned HTTP 404. The live search endpoint did not answer, so response time is not available.

## Ask Your Corpus - API Search Validation

Date: 2026-12-02
Endpoint: GET /v1/search

### 1. Normal semantic search

Question: What does the NIN 'My Plate for the Day' recommend for vegetables and fruits?

- Requested results: 5
- Actual results: 5
- Top similarity score: 0.7041
- Retrieved documents: DIETARY GUIDELINES
- Retrieved pages: 51, 53, 54, 102, 96
- Expected answer-key pages (ICMR-NIN 2024, pages 20 and 66): Not found in top 5.
- Observation: API search works, but the expected source pages were not retrieved in the top 5.

### 2. Metadata filter

Filter: doc_kind=guideline

- Request: Successful
- Applied filter returned in response: doc_kind=guideline
- Actual results: 5
- Retrieved document: DIETARY GUIDELINES
- Retrieved pages: 51, 53, 54, 102, 96
- Observation: Filter accepted. Results matched the unfiltered search.

### 3. Zero-match filter

Filter: doc_kind=__no_such_kind__

- Actual result count: 0
- Observation: Empty result list returned successfully.

### 4. Invalid filter validation

Filter: Bad-Name=1

- HTTP status: 400
- Observation: Invalid filter correctly rejected.

### 5. Unanswerable question

Question: What will vegetable prices be at Koyambedu market tomorrow?

- Requested results: 3
- Actual results: 3
- Top result: National Nutrition Monitoring, page 39, score 0.6081
- Second result: National Nutrition Monitoring, page 42, score 0.6049
- Third result: DIETARY GUIDELINES, page 115, score 0.5935
- Observation: Vector search returns nearest chunks even when the corpus cannot answer the question.

### 6. Similarity score comparison

| Measurement | Score |
|---|---:|
| Answerable Q1 top score | 0.7041 |
| Unanswerable Q3 top score | 0.6081 |
| Observed difference | 0.0960 |

Calculation: 0.7041 - 0.6081 = 0.0960

The observed gap is preliminary and is not a production-ready refusal threshold. More answerable and unanswerable evaluation questions are needed.

### 7. Overall findings

- Search API successfully returned the requested results.
- Metadata filtering worked.
- Zero-match filtering returned zero results.
- Invalid filters returned HTTP 400.
- Unanswerable queries returned nearest chunks.
- Expected answer-key pages were not retrieved in the top five for Q1.
- Retrieval relevance and refusal-threshold calibration require further improvement.


### 8. Neon chunk embedding population

- Total chunks: 573
- Chunks with embeddings: 441
- Chunks without embeddings: 132
- Population: 76.96%
- Missing chunks found in Gemini 001 cache (768 dimensions): 0
- Missing chunks requiring further investigation: 132

Observation: The pgvector column and HNSW index are created successfully. Existing vectors are partially populated. Remaining chunks require compatible embeddings before they can participate in vector similarity search.


### 9. Parent chunk embedding policy

- Total chunks: 573
- Embedding-eligible chunks: 441
- Embedded text chunks: 349
- Embedded table chunks: 92
- Parent chunks: 132
- Parent chunks intentionally excluded from embedding: Yes

Implementation evidence:
- The missing() query excludes Chunk.kind == "parent".
- cache_counts() excludes parent chunks.
- chunks.py inserts parent chunks first and assigns their IDs to child chunks using parent_id.
- Child chunks carry the parent_id relationship.
- All 441 eligible chunks have Gemini Embedding 001 vectors (768 dimensions).

Final result:
All eligible text and table chunks are embedded.
The 132 parent chunks do not require embeddings under the current design.
No additional Gemini embedding requests are required.

### 10. Parent-child retrieval architecture

- Parent chunks created: Yes
- Child-to-parent relationships: Yes
- parent_id stored in PostgreSQL: Yes
- parent_id carried into retrieval Hit: Yes
- Parent chunks embedded: No (intentionally excluded)
- Parent text fetched during vector search: Not implemented
- Parent context included in API response: Not implemented

Observation:
The current vector retrieval searches embedded child chunks and
preserves their parent_id. Parent-context expansion remains a
future retrieval enhancement.

## D13 · The index: recall against speed

<!-- index:start -->
441 vectors, 50 queries, k = 10.

| Search | recall@10 | p95 ms | median ms |
|---|---|---|---|
| Exact (no index) | 100% | 663.8 | 396.9 |
| HNSW, ef_search = 10 | 100% | 286.9 | 161.3 |
| HNSW, ef_search = 40 | 100% | 202.9 | 148.0 |
| HNSW, ef_search = 100 | 100% | 219.2 | 131.8 |

EXPLAIN ANALYZE (ef_search = 10):

```
Limit  (cost=206.79..206.82 rows=10 width=12) (actual time=2.024..2.027 rows=10.00 loops=1)
  Buffers: shared hit=1512
  ->  Sort  (cost=206.79..207.90 rows=441 width=12) (actual time=2.022..2.023 rows=10.00 loops=1)
        Sort Key: ((embedding <=> '[...]'::vector))
        Sort Method: top-N heapsort  Memory: 25kB
        Buffers: shared hit=1512
        ->  Seq Scan on chunks  (cost=0.00..197.26 rows=441 width=12) (actual time=0.113..1.928 rows=441.00 loops=1)
              Filter: ((embedding IS NOT NULL) AND ((strategy)::text = 'structure'::text))
              Rows Removed by Filter: 132
              Buffers: shared hit=1512
Planning:
  Buffers: shared hit=1
Planning Time: 0.163 ms
Execution Time: 2.066 ms
```
<!-- index:end -->

### One thing that went wrong today, and how I fixed it

The ingestion worker test failed because `get_file` dropped the record's `permission_status`. `Source` defaulted it to `unknown`, so an approved source was blocked. I passed the record's permission status through to `Source`. The focused regression test passed, Ruff passed, and `uv run poe test` passed all 170 unit tests.
