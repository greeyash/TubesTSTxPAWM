"""Layanan integrasi Bebas · Xplore Bandung (Tugas 3).

Berjalan di luar STB. Menggabungkan microservice Bebas dengan:
- Kisah & Kalender Budaya: acara budaya sebagai sinyal keramaian, acara dan kisah di sekitar tempat
- Bolang (Jelajah Rute): destinasi Katalog Mini sebagai tempat tambahan di rencana
Ditambah prakiraan cuaca langsung dari Open-Meteo.
"""
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from . import config
from .service import Integration, IntegrationError
from .upstream import Unavailable, Upstream, UpstreamError

WIB = timezone(timedelta(hours=7))


def build_integration(client: httpx.AsyncClient) -> Integration:
    return Integration(
        Upstream("Bebas", config.BEBAS_URL, client),
        Upstream("Kisah & Kalender Budaya", config.KKB_URL, client),
        Upstream("Bolang", config.BOLANG_URL, client),
        Upstream("Open-Meteo", config.OPEN_METEO_URL, client),
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not hasattr(app.state, "integration"):
        client = httpx.AsyncClient(headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"})
        app.state.integration = build_integration(client)
        try:
            yield
        finally:
            await client.aclose()
    else:  # dipasang dari luar (tes)
        yield


app = FastAPI(
    title="Bebas Integration · Xplore Bandung",
    version="1.0.0",
    description="Menggabungkan Bebas dengan Kisah & Kalender Budaya dan Bolang (Jelajah Rute). "
                "Kalau satu layanan mati, bagian datanya berstatus `unavailable` dan sisanya tetap jalan.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def svc(request: Request) -> Integration:
    return request.app.state.integration


def today_wib() -> date:
    return datetime.now(WIB).date()


def err(status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    body: Dict[str, Any] = {"error": code, "message": message}
    if details is not None:
        body["details"] = details
    return JSONResponse(status_code=status, content=body)


@app.exception_handler(IntegrationError)
async def _integration_error(_: Request, e: IntegrationError):
    return err(e.status, e.code, e.message, e.details)


@app.exception_handler(Unavailable)
async def _unavailable(_: Request, e: Unavailable):
    return err(503, "UPSTREAM_UNAVAILABLE", f"{e.service} sedang tidak bisa dihubungi.", {"reason": e.reason})


@app.exception_handler(UpstreamError)
async def _upstream(_: Request, e: UpstreamError):
    return err(502, "UPSTREAM_ERROR", f"{e.service} menjawab HTTP {e.status}.")


@app.exception_handler(RequestValidationError)
async def _validation(_: Request, e: RequestValidationError):
    details = [{"field": ".".join(str(x) for x in d["loc"][1:]), "message": d["msg"]} for d in e.errors()]
    return err(422, "VALIDATION_ERROR", "Data yang dikirim tidak valid.", details)


def _auth(authorization: Optional[str]) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise IntegrationError(401, "UNAUTHORIZED", "Butuh header Authorization: Bearer <token Bebas>.")
    return authorization


# ---------- model ----------
class PlanItemIn(BaseModel):
    place_id: Optional[int] = Field(default=None, description="tempat dari katalog Bebas")
    destination_id: Optional[str] = Field(default=None, pattern=r"^bl_[A-Za-z0-9_-]{1,40}$",
                                          description="destinasi Bolang, dari GET /destinations")
    duration_minutes: Optional[int] = Field(default=None, ge=10, le=720)
    locked_time: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")

    @model_validator(mode="after")
    def _one(self):
        if (self.place_id is None) == (self.destination_id is None):
            raise ValueError("isi salah satu: place_id atau destination_id")
        return self


class Origin(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class PlanIn(BaseModel):
    title: str = Field(default="Rencana satu hari", max_length=100)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", examples=["2027-02-20"])
    start_time: str = Field(default="08:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    origin: Origin
    items: List[PlanItemIn] = Field(min_length=1, max_length=10)
    options: Dict[str, Any] = Field(default_factory=dict)
    optimize: bool = False


def _day(raw: Optional[str]) -> date:
    if not raw:
        return today_wib()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise IntegrationError(422, "VALIDATION_ERROR", "Tanggal harus berbentuk YYYY-MM-DD.")


# ---------- endpoint ----------
@app.get("/", include_in_schema=False)
async def root():
    return {"service": "Bebas Integration · Xplore Bandung", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["Umum"], summary="Status layanan dan ketiga layanan asal")
async def health(request: Request):
    return await svc(request).health()


@app.get("/places/{place_id}/context", tags=["Tempat"],
         summary="Cuaca, acara budaya, dan kisah di sekitar tempat Bebas")
async def place_context(request: Request, place_id: int,
                        date_: Optional[str] = Query(None, alias="date", description="YYYY-MM-DD, default hari ini")):
    return await svc(request).place_context(place_id, _day(date_))


@app.get("/destinations", tags=["Destinasi"], summary="Destinasi Bolang yang bisa ditambahkan ke rencana")
async def destinations(request: Request,
                       date_: Optional[str] = Query(None, alias="date", description="untuk jam buka hari itu"),
                       category: Optional[str] = None, q: Optional[str] = None, outdoor: Optional[bool] = None,
                       include_duplicates: bool = Query(False, description="tampilkan juga yang sudah ada di Bebas")):
    return await svc(request).destinations(_day(date_), category, q, outdoor, include_duplicates)


@app.get("/crowd-signals", tags=["Keramaian"], summary="Acara besar (>= 500 pengunjung) pada tanggal atau rentang tanggal")
async def crowd_signals(request: Request, date_: Optional[str] = Query(None, alias="date"),
                        until: Optional[str] = Query(None, description="akhir rentang, maks 180 hari")):
    day = _day(date_)
    end = _day(until) if until else None
    if end and not (day <= end <= day + timedelta(days=180)):
        raise IntegrationError(422, "VALIDATION_ERROR", "until harus setelah date dan paling jauh 180 hari.")
    return await svc(request).crowd_signals(day, end)


@app.post("/plans", tags=["Rencana"], status_code=201,
          summary="Buat rencana Bebas yang boleh berisi destinasi Bolang")
async def create_plan(request: Request, body: PlanIn, authorization: Optional[str] = Header(None)):
    return await svc(request).create_plan(body.model_dump(exclude_none=True), _auth(authorization))


@app.get("/plans/{plan_id}/context", tags=["Rencana"],
         summary="Cuaca hari itu dan peringatan acara besar di dekat setiap kunjungan")
async def plan_context(request: Request, plan_id: int, authorization: Optional[str] = Header(None)):
    return await svc(request).plan_context(plan_id, _auth(authorization))
