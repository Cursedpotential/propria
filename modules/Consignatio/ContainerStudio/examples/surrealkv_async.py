"""Persistent in-process SurrealKV example for the pinned SDK 3.0 beta."""
import asyncio
from pathlib import Path
from surrealdb import AsyncSurreal, RecordID


async def main() -> None:
    location = Path('data/mydb').resolve()
    location.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # file:// is an alias for the same persistent engine.
    async with AsyncSurreal('surrealkv://' + location.as_posix()) as db:
        version = str(await db.version())
        print('Database engine:', version)
        await db.use('app', 'main')
        # No signin() for embedded mode in SDK 3.0.0b10.
        # A fixed record ID keeps repeated example runs idempotent.
        await db.upsert(RecordID('settings', 'ui'), {'theme':'dark', 'lang':'en'})
        print(await db.select(RecordID('settings', 'ui')))


if __name__ == '__main__':
    asyncio.run(main())
