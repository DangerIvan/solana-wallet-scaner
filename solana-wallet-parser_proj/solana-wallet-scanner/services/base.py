from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_session_factory


class BaseService:
    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        factory = get_session_factory()
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
