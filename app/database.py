"""Conexión a la base de datos (MySQL o SQLite) y sesión por petición."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.config import settings

engine = None
SessionLocal = None


def configure(url: str):
    """Crea el motor para la URL dada. Las pruebas lo vuelven a llamar con otra URL."""
    global engine, SessionLocal
    if engine is not None:
        engine.dispose()
    kwargs = {}
    if url.startswith('sqlite'):
        kwargs['connect_args'] = {'check_same_thread': False}
        if ':memory:' in url or url in ('sqlite://', 'sqlite:///'):
            kwargs['poolclass'] = StaticPool
    else:
        kwargs['pool_pre_ping'] = True
        kwargs['pool_recycle'] = 280
    engine = create_engine(url, **kwargs)
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def _foreign_keys_on(dbapi_connection, _record):  # SQLite no las aplica si no se pide
            cursor = dbapi_connection.cursor()
            cursor.execute('PRAGMA foreign_keys=ON')
            cursor.close()
    # autoflush apagado: las reglas CHECK de varias columnas exigen que los cambios
    # relacionados se escriban juntos, así que el vaciado se hace de forma explícita.
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine


def init_db() -> None:
    models.create_all_with_views(engine)


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


configure(settings.database_url)
