from contextlib import asynccontextmanager

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool

from app.core.exceptions import AppException
from config import settings

connect_args = {"ssl": "require" if settings.db_ssl else "prefer"}

if settings.db_connection_pool:
    engine = create_async_engine(
        settings.SQLALCHEMY_DATABASE_URI,
        pool_size=15,
        max_overflow=5,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
else:
    engine = create_async_engine(
        settings.SQLALCHEMY_DATABASE_URI, poolclass=NullPool, connect_args=connect_args
    )

AsyncSessionLocal = async_sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


@asynccontextmanager
async def get_db_session():
    async with AsyncSessionLocal() as async_session:
        try:
            yield async_session
        except (DBAPIError, IntegrityError) as exc:
            await async_session.rollback()
            raise AppException.BadRequestException(
                error_message=f"DatabaseError({exc.orig.args[0]})",
                error_code="SYS400",
                context=f"DatabaseError({exc})",
            )
