import asyncio

from sqlalchemy import text

from nutrinin.config import get_settings
from nutrinin.db.session import make_engine


async def main():
    engine = make_engine(get_settings())

    try:
        async with engine.connect() as conn:
            print("DATABASE:", await conn.scalar(text("SELECT current_database()")))

            print("\nFOREIGN KEY RELATIONSHIPS:")

            rows = await conn.execute(
                text("""
                SELECT
                    conrelid::regclass AS child_table,
                    conname AS constraint_name,
                    CASE confdeltype
                        WHEN 'c' THEN 'CASCADE'
                        WHEN 'r' THEN 'RESTRICT'
                        WHEN 'a' THEN 'NO ACTION'
                        WHEN 'n' THEN 'SET NULL'
                        WHEN 'd' THEN 'SET DEFAULT'
                    END AS on_delete
                FROM pg_constraint
                WHERE contype = 'f'
                  AND confrelid = 'public.documents'::regclass
                ORDER BY 1, 2
            """)
            )

            for row in rows:
                print(row)

            print("\n40 DOCUMENTS SELECTED FOR RESET:")

            rows = await conn.execute(
                text("""
                SELECT id, title, doc_type
                FROM documents
                WHERE doc_type <> 'record'
                ORDER BY id DESC
                LIMIT 40
            """)
            )

            for row in rows:
                print(row)

            print("\nCHUNK STRATEGIES:")

            rows = await conn.execute(
                text("""
                SELECT
                    strategy,
                    COUNT(*) AS chunks,
                    COUNT(DISTINCT document_id) AS documents
                FROM chunks
                GROUP BY strategy
                ORDER BY strategy
            """)
            )

            for row in rows:
                print(row)

    finally:
        await engine.dispose()


asyncio.run(main())
