# Ingestion report

<!-- generated:start -->
_Generated 30 Nov 2026 21:35 from the database._

| What | Count |
|---|---|
| Documents in the database | 32 |
| Pages | 3088 |
| Tokens of text (characters ÷ 4) | 1,575,285 |
| Files the parser gave up on | 11 |
| Documents with an extracted record | 32 |
| Documents whose extraction failed | 0 |

| Queue | Count |
|---|---|
| Ingest jobs started | 21 |
| Items finished (done or skipped) | 117 |
| Items that needed more than one try | 8 |
| Items in the dead-letter list | 20 |
| Items still open (queued or running) | 0 |

Model calls for extraction: 67 · tokens in 102,282 · tokens out 9,221 · cost at list price Rs 5.11

Last job `df4fb72209094a41915cc5d8c06744b5`: 19 requested, 11 ok, 8 failed, 0 still open, 11.2 minutes.

Dead-letter list by stage: parse 20
<!-- generated:end -->

## What I learnt

- The queue is recoverable because Postgres records item state and the worker re-enqueues unfinished items after startup.
- Scan-only PDFs need OCR before they can be parsed; retries alone leave them in the dead-letter list.
- Queue age is a useful health signal: the oldest queued item grows when workers cannot keep up with incoming work.
