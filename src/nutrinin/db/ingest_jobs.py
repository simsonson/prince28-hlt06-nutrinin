"""ingest_jobs and ingest_items: the state of every queued document lives in Postgres.

Redis only carries "please handle item 42". If Redis loses its memory, the truth is still
here, and the worker can queue the unfinished items again.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nutrinin.db.models import Document, IngestItem, IngestJob, ParseFailure
from nutrinin.ingest.store import document_id

OPEN = ("queued", "running")  # not finished yet


class IngestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def known_ids(self) -> set[str]:
        """Documents already in the database, plus files the parser has already given up on."""
        stmt = select(Document.external_id).where(Document.doc_type != "record")
        known = set(await self.session.scalars(stmt))
        failed = await self.session.scalars(select(ParseFailure.sha256))
        return known | {document_id(sha) for sha in failed}

    async def create(self, records: list[dict]) -> tuple[str, list[int]]:
        """One job, one item per manifest record. Returns the job id and the item ids."""
        job = IngestJob(id=uuid.uuid4().hex, requested=len(records))
        job.items = [IngestItem(record=record) for record in records]
        self.session.add(job)
        await self.session.commit()
        return job.id, [item.id for item in job.items]

    async def progress(self, job_id: str) -> dict | None:
        job = await self.session.get(IngestJob, job_id)
        if job is None:
            return None
        rows = await self.session.execute(
            select(IngestItem.status, func.count(), func.sum(IngestItem.pages))
            .where(IngestItem.job_id == job_id)
            .group_by(IngestItem.status)
        )
        counts = {"queued": 0, "running": 0, "done": 0, "skipped": 0, "failed": 0}
        pages = 0
        for status, count, page_sum in rows:
            counts[status] = count
            pages += int(page_sum or 0)
        last = await self.session.scalar(
            select(func.max(IngestItem.updated_at)).where(IngestItem.job_id == job_id)
        )
        finished = counts["queued"] + counts["running"] == 0
        end = last if finished and last else datetime.now(UTC)
        return {
            "job_id": job.id,
            "status": "finished" if finished else "working",
            "requested": job.requested,
            "counts": counts,
            "pages": pages,
            "seconds": round((end - job.created_at).total_seconds(), 1),
            "created_at": job.created_at.isoformat(),
            "dead_letter": await self.dead_letter(job_id=job_id, limit=20),
        }

    async def stats(self) -> dict:
        """Aggregate item counts across every job and report the oldest queued age."""
        rows = await self.session.execute(
            select(IngestItem.status, func.count()).group_by(IngestItem.status)
        )
        counts = {"queued": 0, "running": 0, "done": 0, "skipped": 0, "failed": 0}
        for status, count in rows:
            counts[status] = count
        oldest = await self.session.scalar(
            select(func.min(IngestItem.updated_at)).where(IngestItem.status == "queued")
        )
        age = (
            None
            if oldest is None
            else round(max(0.0, (datetime.now(UTC) - oldest).total_seconds()), 1)
        )
        return {"counts": counts, "oldest_queued_seconds": age}

    async def dead_letter(self, *, job_id: str | None = None, limit: int = 50) -> list[dict]:
        """Items that failed for good, newest first: the list a person has to look at."""
        stmt = select(IngestItem).where(IngestItem.status == "failed")
        if job_id:
            stmt = stmt.where(IngestItem.job_id == job_id)
        rows = await self.session.scalars(stmt.order_by(IngestItem.updated_at.desc()).limit(limit))
        return [
            {
                "item": row.id,
                "job_id": row.job_id,
                "url": row.record.get("url", ""),
                "path": row.record.get("path", ""),
                "attempts": row.attempts,
                "error": row.error,
            }
            for row in rows
        ]

    async def failed_records(self) -> list[dict]:
        """Manifest records of everything in the dead-letter list, each URL once."""
        stmt = select(IngestItem.record).where(IngestItem.status == "failed")
        rows = await self.session.scalars(stmt.order_by(IngestItem.updated_at.desc()))
        return list({record["url"]: record for record in rows}.values())

    async def open_item_ids(self) -> list[int]:
        """Items that should be in the queue. Used to queue them again after Redis lost them."""
        stmt = select(IngestItem.id).where(IngestItem.status.in_(OPEN)).order_by(IngestItem.id)
        return list(await self.session.scalars(stmt))

    async def requeue_stale_running(self) -> int:
        """Set any ``running`` items back to ``queued`` so the worker can pick them up.

        This is called during worker startup: items that were left ``running``
        because the worker died (or was killed) will be re-enqueued via the
        Queue.requeue() method, which clears the stale ARQ keys.
        """
        result = await self.session.execute(
            select(IngestItem.id).where(IngestItem.status == "running")
        )
        running_ids = list(result.scalars().all())
        if not running_ids:
            return 0
        # Set status back to queued so the API/worker can pick them up again.
        for item_id in running_ids:
            item = await self.session.get(IngestItem, item_id)
            if item is not None:
                item.status = "queued"
                item.attempts = 0  # reset attempt count so max_tries is not prematurely exhausted
        await self.session.commit()
        return len(running_ids)
