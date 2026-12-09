"""Bebas Core Service: perencana wisata satu hari di Bandung (tema Tourism, K02)."""
import logging
from contextlib import asynccontextmanager

import sqlite3
from typing import List, Optional

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .common import now_wib
from .config import VERSION, settings
from .crowd.router import router as crowd_router
from .db import connect, get_db, init_db
from .events import EVENT_TYPES, feed, list_events
from .identity.deps import require_roles
from .identity import service as identity
from .identity.router import router as identity_router
from .places.router import router as places_router
from .planning.router import router as planning_router
from .prediction.router import router as prediction_router
from .public.router import router as public_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bebas")

DESCRIPTION = """
Perencana wisata dan kuliner di Bandung yang memperhitungkan prediksi macet dan cuaca.
Dibuat oleh kelompok Bebas (K02, Tourism).

**Cara mencoba**: login lewat `POST /api/auth/login`, salin `access_token`, klik **Authorize**, lalu tempel tokennya.

**Untuk kelompok lain**: endpoint `/api/public/*` memakai header `X-API-Key`. Hubungi kami untuk minta kunci.

Semua waktu dalam WIB.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.check()
    init_db()
    conn = connect()
    try:
        if identity.ensure_admin(conn, settings.admin_email, settings.admin_password):
            log.info("akun admin %s dibuat dari .env", settings.admin_email)
    finally:
        conn.close()
    yield


# Dokumentasi diletakkan di bawah /api supaya ikut aturan tunnel yang hanya meneruskan /api/*.
app = FastAPI(title="Bebas Core Service", version=VERSION, description=DESCRIPTION, lifespan=lifespan,
              docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


ERROR_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
               405: "METHOD_NOT_ALLOWED", 409: "CONFLICT", 422: "VALIDATION_ERROR", 429: "RATE_LIMITED",
               500: "INTERNAL_ERROR", 503: "SERVICE_UNAVAILABLE"}


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException):
    return JSONResponse({"error": ERROR_CODES.get(exc.status_code, f"HTTP_{exc.status_code}"),
                         "message": str(exc.detail)},
                        status_code=exc.status_code, headers=getattr(exc, "headers", None))


@app.exception_handler(sqlite3.Error)
async def database_error(request: Request, exc: sqlite3.Error):
    # pesan SQLite (mis. "attempt to write a readonly database", "database or disk is full")
    # tidak berisi data pengguna dan langsung menunjukkan masalah di server
    log.exception("database gagal pada %s %s", request.method, request.url.path)
    return JSONResponse({"error": "DATABASE_ERROR", "message": f"Database server gagal: {exc}"}, status_code=500)


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    log.exception("error tak terduga pada %s %s", request.method, request.url.path)
    return JSONResponse({"error": "INTERNAL_ERROR", "message": f"Terjadi kesalahan di server ({type(exc).__name__})."},
                        status_code=500)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(x) for x in e["loc"] if x not in ("body", "query", "path")),
                "message": e["msg"]} for e in exc.errors()]
    message = "; ".join(f"{d['field'] or 'request'}: {d['message']}" for d in details[:3])
    return JSONResponse({"error": "VALIDATION_ERROR", "message": message, "details": details}, status_code=422)


@app.get("/docs", include_in_schema=False)
def docs_redirect():
    return RedirectResponse("/api/docs")


@app.get("/api", tags=["Health"], summary="Info service")
def api_root():
    return {
        "service": "bebas-core",
        "version": VERSION,
        "description": "Perencana wisata & kuliner Bandung berbasis prediksi kemacetan dan cuaca (K02, Tourism)",
        "docs": "/api/docs",
        "openapi": "/api/openapi.json",
        "health": "/api/health",
        "auth": "Bearer JWT (POST /api/auth/login) untuk pengguna; X-API-Key untuk /api/public/*",
    }


@app.get("/api/health", tags=["Health"], summary="Cek service hidup")
def health():
    db_ok, db_writable = True, True
    try:
        conn = connect()
        conn.execute("SELECT 1").fetchone()
        try:
            # baca saja tidak cukup: disk penuh atau kartu SD read-only baru ketahuan saat menulis
            conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('health_write', ?)", (now_wib().isoformat(),))
            conn.commit()
        except sqlite3.Error as e:
            db_writable = False
            log.error("database tidak bisa ditulis: %s", e)
        conn.close()
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok and db_writable else "degraded",
        "service": "bebas-core",
        "version": VERSION,
        "time": now_wib().isoformat(timespec="seconds"),
        "database": "ok" if db_ok else "error",
        "database_writable": db_ok and db_writable,
        "external_apis": settings.external_apis,
    }


@app.get("/api/feed", tags=["Events"], summary="Feed perubahan data")
def public_feed(since: int = Query(0, ge=0, description="seq terakhir yang sudah diproses"),
                limit: int = Query(50, ge=1, le=200), db: sqlite3.Connection = Depends(get_db)):
    return feed(db, since, limit)


@app.get("/api/events", tags=["Admin"], summary="Semua event")
def events(
    after: int = Query(0, ge=0),
    type: Optional[List[str]] = Query(None, description=f"filter: {', '.join(EVENT_TYPES)}"),
    limit: int = Query(100, ge=1, le=500),
    _: dict = Depends(require_roles("admin")),
    db: sqlite3.Connection = Depends(get_db),
):
    return list_events(db, after, type, limit)


for r in (identity_router, places_router, crowd_router, prediction_router, planning_router, public_router):
    app.include_router(r)
