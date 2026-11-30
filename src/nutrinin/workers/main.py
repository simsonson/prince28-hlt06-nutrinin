"""The worker process: uv run arq nutrinin.workers.main.WorkerSettings

It runs the same code as the API, with the same settings and the same
database. The only difference is where its work comes from: Redis
instead of HTTP.
"""

import asyncio
import logging

from arq.worker import Worker

from nutrinin.config import Settings, get_settings
from nutrinin.db.ingest_jobs import IngestRepository
from nutrinin.db.llm_calls import make_recorder
from nutrinin.db.session import make_engine, make_sessionmaker
from nutrinin.ingest.fetch import make_client
from nutrinin.llm.doc_meta import DocMeta
from nutrinin.llm.gateway import build_gateway
from nutrinin.llm.prompts import latest, read_prompt
from nutrinin.logging_setup import setup_logging
from nutrinin.workers.ingest import Pace, ingest_document
from nutrinin.workers.queue import Queue, redis_settings

logger = logging.getLogger("nutrinin.worker")


async def startup(ctx: dict) -> None:
    settings: Settings = ctx["settings"]

    if not ctx.get("embedded"):
        # Inside the API, logging is already set up.
        setup_logging(settings.log_level)
        logging.getLogger("arq").handlers.clear()

    logging.getLogger("httpx").setLevel(logging.WARNING)

    engine = make_engine(settings)
    ctx["engine"] = engine
    ctx["sessionmaker"] = make_sessionmaker(engine)

    ctx["gateway"] = build_gateway(
        settings,
        make_recorder(ctx["sessionmaker"]),
    )

    ctx["http"] = make_client(2)
    ctx["pace"] = Pace(settings.ingest_rpm)
    ctx["extract"] = None

    if ctx["gateway"].providers:
        try:
            version = latest(settings.prompts_dir, "extract")
        except FileNotFoundError:
            logger.warning("no prompts/extract_v*.md: documents are parsed, not extracted")
        else:
            prompt = read_prompt(settings.prompts_dir, version)

            ctx["extract"] = {
                "schema": DocMeta,
                "prompt": prompt,
                "version": version,
                "chars": 6000,
            }

    # Recover unfinished ingestion jobs.
    async with ctx["sessionmaker"]() as session:
        repo = IngestRepository(session)

        # First restore interrupted items in PostgreSQL.
        requeued = await repo.requeue_stale_running()

        # Then read the complete list of unfinished items.
        pending_ids = await repo.open_item_ids()

    # Finally ensure unfinished work is available in Redis.
    enqueued = await Queue(ctx["redis"]).put(pending_ids)

    if requeued:
        logger.info(
            "requeued %s stale running item(s)",
            requeued,
        )

    logger.info(
        "worker ready, %s unfinished item(s) newly enqueued",
        enqueued,
    )


async def shutdown(ctx: dict) -> None:
    await ctx["http"].aclose()
    await ctx["engine"].dispose()


def worker_options(
    settings: Settings,
    *,
    embedded: bool = False,
) -> dict:
    return {
        "functions": [ingest_document],
        "on_startup": startup,
        "on_shutdown": shutdown,
        "redis_settings": redis_settings(settings.redis_url),
        "ctx": {
            "settings": settings,
            "embedded": embedded,
        },
        "max_jobs": settings.ingest_concurrency,
        "job_timeout": settings.ingest_job_timeout,
        "max_tries": settings.ingest_max_tries,
        "keep_result": 0,
        "poll_delay": 1.0,
    }


async def run_embedded(settings: Settings) -> None:
    """Run a worker inside the API process."""

    worker = Worker(
        **worker_options(settings, embedded=True),
        handle_signals=False,
    )

    try:
        await worker.async_run()

    except asyncio.CancelledError:
        raise

    except Exception:
        logger.exception("the embedded worker stopped: is REDIS_URL right?")

    finally:
        await worker.close()


# What the `arq` command reads.
# Built from .env like everything else.
WorkerSettings = worker_options(get_settings())
