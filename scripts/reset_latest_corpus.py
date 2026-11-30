import asyncio

from sqlalchemy import delete, func, select

from nutrinin.config import get_settings
from nutrinin.db.models import Chunk, Document, Page
from nutrinin.db.session import make_engine, make_sessionmaker


async def main():
    engine = make_engine(get_settings())

    try:
        async with make_sessionmaker(engine)() as session:
            before = await session.scalar(
                select(func.count()).select_from(Document).where(Document.doc_type != "record")
            )

            ids = list(
                await session.scalars(
                    select(Document.id)
                    .where(Document.doc_type != "record")
                    .order_by(Document.id.desc())
                    .limit(40)
                )
            )

            if before != 44 or len(ids) != 40:
                raise RuntimeError(
                    f"Unexpected database state: "
                    f"{before} corpus documents, {len(ids)} selected. "
                    "Nothing deleted."
                )

            print("Database:", "app")
            print("PDF documents before:", before)
            print("Deleting document IDs:", ids)

            result = await session.execute(
                delete(Document).where(Document.id.in_(ids)).returning(Document.id)
            )

            deleted = list(result.scalars())

            await session.commit()

            pdfs = await session.scalar(
                select(func.count()).select_from(Document).where(Document.doc_type != "record")
            )

            records = await session.scalar(
                select(func.count()).select_from(Document).where(Document.doc_type == "record")
            )

            pages = await session.scalar(select(func.count()).select_from(Page))

            chunks = await session.scalar(select(func.count()).select_from(Chunk))

            print("\nRESET COMPLETE")
            print("Documents deleted:", len(deleted))
            print("PDF documents remaining:", pdfs)
            print("IFCT records preserved:", records)
            print("Pages remaining:", pages)
            print("Chunks remaining:", chunks)

    finally:
        await engine.dispose()


asyncio.run(main())
