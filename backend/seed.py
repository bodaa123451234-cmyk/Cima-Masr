"""Idempotent: inserts the sample catalog only when no series exist. Run: cd /app/backend && python seed.py"""

import asyncio

from lib.db import ensure_indexes
from lib.seed_data import seed_if_empty


async def main():
    await ensure_indexes()
    print("seeded" if await seed_if_empty() else "already has data")


if __name__ == "__main__":
    asyncio.run(main())
