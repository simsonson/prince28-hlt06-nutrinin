import asyncio

from sqlalchemy import func, inspect, select, text

from nutrinin.config import get_settings
from nutrinin.db.models import Document, IngestItem, ParseFailure
from nutrinin.db.session import make_engine, make_sessionmaker


async def main():
    engine = make_engine(get_settings())

    try:
        async with engine.connect() as conn:
            database = await conn.scalar(text("SELECT current_database()"))
            print("\nDATABASE:", database)

            tables = await conn.run_sync(lambda c: inspect(c).get_table_names())

            print("\nTABLE INVENTORY:")

            for table in tables:
                if any(
                    word in table.lower()
                    for word in ("document", "page", "chunk", "parse", "ingest")
                ):
                    count = await conn.scalar(text(f'SELECT COUNT(*) FROM "{table}"'))
                    print(f"{table}: {count}")

        async with make_sessionmaker(engine)() as session:
            print("\nDOCUMENTS BY TYPE:")

            rows = await session.execute(
                select(Document.doc_type, func.count()).group_by(Document.doc_type)
            )

            for doc_type, count in rows:
                print(f"{doc_type}: {count}")

            corpus = await session.scalars(select(Document).where(Document.doc_type != "record"))
            corpus = list(corpus)

            print("\nPARSED CORPUS DOCUMENTS:", len(corpus))

            for doc in corpus[:15]:
                print(doc.external_id, doc.title, doc.metadata_.get("pages", 0))

            failures = await session.scalar(select(func.count()).select_from(ParseFailure))
            print("\nPARSE FAILURES:", failures)

            statuses = await session.execute(
                select(IngestItem.status, func.count()).group_by(IngestItem.status)
            )

            print("\nINGEST ITEM STATUSES:")
            for status, count in statuses:
                print(status, count)

    finally:
        await engine.dispose()


asyncio.run(main())
