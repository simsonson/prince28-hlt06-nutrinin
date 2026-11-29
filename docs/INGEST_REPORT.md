# Ingestion report

<!-- generated:start -->
_Generated 29 Nov 2026 22:03 from the database._

| What | Count |
|---|---|
| Documents in the database | 0 |
| Pages | 0 |
| Tokens of text (characters ÷ 4) | 0 |
| Files the parser gave up on | 7 |
| Documents with an extracted record | 0 |
| Documents whose extraction failed | 0 |

| Queue | Count |
|---|---|
| Ingest jobs started | 10 |
| Items finished (done or skipped) | 78 |
| Items that needed more than one try | 44 |
| Items in the dead-letter list | 37 |
| Items still open (queued or running) | 0 |

Model calls for extraction: 38 · tokens in 51,627 · tokens out 5,002 · cost at list price Rs 2.66

Last job `9e15397a94084f20bbc2d74ad957844a`: 5 requested, 5 ok, 0 failed, 0 still open, 43.2 minutes.

Dead-letter list by stage: gave up 28, parse 7, gave up after 3 tries 2
<!-- generated:end -->

## What I learnt

- The queue is recoverable because Postgres records item state and the worker re-enqueues unfinished items after startup.
- Scan-only PDFs need OCR before they can be parsed; retries alone leave them in the dead-letter list.
- Queue age is a useful health signal: the oldest queued item grows when workers cannot keep up with incoming work.
