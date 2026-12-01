# api/init_db.py
"""Create all database tables. Run once after setting DATABASE_URL in api/.env."""

import asyncio

from dotenv import load_dotenv

load_dotenv()

from app.core.database import engine  # noqa: E402
from app.models.user import Base  # noqa: E402

# Import every model so its table is registered on Base.metadata.
import app.models.resume  # noqa: E402,F401
import app.models.grilling  # noqa: E402,F401


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("Tables created:", ", ".join(sorted(Base.metadata.tables)))


if __name__ == "__main__":
    asyncio.run(main())
