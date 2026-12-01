# Ingestion report

<!-- generated:start -->
_Generated 01 Dec 2026 08:58 from the database._

| What | Count |
|---|---|
| Documents in the database | 43 |
| Pages | 3139 |
| Tokens of text (characters ÷ 4) | 1,584,852 |
| Files the parser gave up on | 0 |
| Documents with an extracted record | 43 |
| Documents whose extraction failed | 0 |

| Queue | Count |
|---|---|
| Ingest jobs started | 25 |
| Items finished (done or skipped) | 177 |
| Items that needed more than one try | 8 |
| Items in the dead-letter list | 20 |
| Items still open (queued or running) | 0 |

Model calls for extraction: 81 · tokens in 128,059 · tokens out 11,398 · cost at list price Rs 6.36

Last job `7d5e11a53ffc463a92f7e90cb9e699fe`: 15 requested, 15 ok, 0 failed, 0 still open, 0.2 minutes.

Dead-letter list by stage: parse 20
<!-- generated:end -->

## What I learnt

- The queue is recoverable because Postgres records item state and the worker re-enqueues unfinished items after startup.
- Scan-only PDFs need OCR before they can be parsed; retries alone leave them in the dead-letter list.
- Queue age is a useful health signal: the oldest queued item grows when workers cannot keep up with incoming work.
