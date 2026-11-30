import asyncio

from sqlalchemy import select

from nutrinin.config import get_settings
from nutrinin.db.models import IngestItem
from nutrinin.db.session import make_engine, make_sessionmaker

JOB_ID = "df4fb72209094a41915cc5d8c06744b5"


async def main():
    engine = make_engine(get_settings())

    try:
        async with make_sessionmaker(engine)() as session:
            rows = await session.scalars(
                select(IngestItem).where(IngestItem.job_id == JOB_ID).order_by(IngestItem.id)
            )

            for item in rows:
                print(
                    {
                        "id": item.id,
                        "status": item.status,
                        "attempts": item.attempts,
                        "path": item.record.get("path"),
                        "error": item.error,
                        "updated_at": str(item.updated_at),
                    }
                )

    finally:
        await engine.dispose()


asyncio.run(main())
