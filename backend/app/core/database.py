from contextlib import contextmanager
from typing import Generator
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_settings = get_settings()

runtime_engine = create_engine(
    _settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

RuntimeSessionLocal = sessionmaker(
    bind=runtime_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def set_rls_tenant(session: Session, tenant_id: UUID | str | None) -> None:
    """Bind tenant_id to the current transaction using SET LOCAL (fail-closed)."""
    if tenant_id is None:
        session.execute(text("SET LOCAL app.current_tenant_id = ''"))
    else:
        session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_id)})


def set_rls_bypass(session: Session, enabled: bool) -> None:
    """Explicitly enable/disable RLS bypass inside a single transaction for global auth/platform operations."""
    val = "on" if enabled else "off"
    session.execute(text("SELECT set_config('app.bypass_rls', :val, true)"), {"val": val})


@contextmanager
def tenant_session(tenant_id: UUID | str) -> Generator[Session, None, None]:
    """Transactional session scoped to a single tenant via RLS SET LOCAL."""
    session = RuntimeSessionLocal()
    try:
        with session.begin():
            set_rls_bypass(session, False)
            set_rls_tenant(session, tenant_id)
            yield session
    finally:
        session.close()


@contextmanager
def system_session(bypass_rls: bool = False) -> Generator[Session, None, None]:
    """Transactional session for global operations (auth, platform admin). Never leaks across pool."""
    session = RuntimeSessionLocal()
    try:
        with session.begin():
            set_rls_tenant(session, None)
            set_rls_bypass(session, bypass_rls)
            yield session
    finally:
        session.close()
