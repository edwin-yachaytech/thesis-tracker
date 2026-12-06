"""Aplicación FastAPI: API REST bajo /api y, si existe, la interfaz web compilada en /."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import database
from app.config import settings
from app.routers import auth, dashboard, invitations, milestones, projects

STATIC_DIR = Path(__file__).parent / 'static'

DESCRIPTION = """
API del **sistema de seguimiento de titulación**. El estudiante crea su proyecto e **invita a su tutor por
correo**; el tutor acepta o rechaza. El mismo tutor acompaña Titulación 1 y Titulación 2.

No hay rol global: los permisos dependen de la relación del usuario con cada proyecto.
Para probar los endpoints protegidos usa el botón **Authorize** con el `access_token` de `/api/auth/login`.
"""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_create_schema:
        database.init_db()
    yield


app = FastAPI(title='Seguimiento de titulación', version='1.0.0', description=DESCRIPTION, lifespan=lifespan,
              docs_url='/api/docs', redoc_url=None, openapi_url='/api/openapi.json')

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=['*'], allow_headers=['*'])

for module in (auth, projects, invitations, milestones, dashboard):
    app.include_router(module.router, prefix='/api')


@app.get('/api/health', tags=['Estado'], summary='Comprueba que la API y la base de datos responden')
def health():
    with database.engine.connect() as conn:
        conn.execute(text('SELECT 1'))
    return {'status': 'ok', 'database': database.engine.dialect.name}


if (STATIC_DIR / 'index.html').exists():
    app.mount('/', StaticFiles(directory=STATIC_DIR, html=True), name='web')
