import asyncio

from sqlalchemy import text

from nutrinin.config import get_settings
from nutrinin.db.session import make_engine

JOB_ID = "df4fb72209094a41915cc5d8c06744b5"


async def main():
    engine = make_engine(get_settings())

    try:
        async with engine.connect() as conn:
            print("\n=== JOB STATUS PROOF ===")

            rows = await conn.execute(
                text("""
                SELECT
                    status,
                    COUNT(*) AS items,
                    MAX(attempts) AS most_tries
                FROM ingest_items
                WHERE job_id = :job_id
                GROUP BY status
                ORDER BY status
            """),
                {"job_id": JOB_ID},
            )

            for row in rows:
                print(row)

            print("\n=== UNFINISHED ITEMS ===")

            pending = await conn.scalar(
                text("""
                SELECT COUNT(*)
                FROM ingest_items
                WHERE job_id = :job_id
                  AND status IN ('queued', 'running')
            """),
                {"job_id": JOB_ID},
            )

            print("Queued/running:", pending)

            print("\n=== DOCUMENT DUPLICATE CHECK ===")

            result = await conn.execute(
                text("""
                SELECT
                    COUNT(*) AS documents,
                    COUNT(DISTINCT external_id) AS different
                FROM documents
                WHERE doc_type <> 'record'
            """)
            )

            print(result.one())

    finally:
        await engine.dispose()


asyncio.run(main())
