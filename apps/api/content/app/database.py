from collections.abc import AsyncGenerator

from anyio import CancelScope
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    session = async_session_factory()
    try:
        yield session
        await session.commit()
    except BaseException:
        # Streaming responses can be cancelled after their headers are sent.
        # Finish rollback/close even while the request's AnyIO cancel scope is
        # active so a failed asyncpg transaction cannot return to the pool.
        with CancelScope(shield=True):
            await session.rollback()
        raise
    finally:
        with CancelScope(shield=True):
            await session.close()
