"""Tes memakai layanan tiruan (httpx.MockTransport), jadi tidak butuh internet."""
import json
from typing import Any, Callable, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app, build_integration

BOLANG_PLACES = [
    {"id": "curug-dago", "name": "Curug Dago", "lat": -6.8659, "lon": 107.6187, "category": "air-terjun",
     "opening_hours": {d: ["08:00", "16:00"] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]},
     "default_visit_min": 90, "outdoor": True},
    {"id": "museum-kota", "name": "Museum Kota Bandung", "lat": -6.9175, "lon": 107.6100, "category": "museum",
     "opening_hours": {"tue": ["09:00", "15:00"], "sat": ["09:00", "15:00"]},  # tutup selain Selasa/Sabtu
     "default_visit_min": 60, "outdoor": False},
    {"id": "gedung-sate", "name": "Gedung Sate", "lat": -6.9025, "lon": 107.6188, "category": "sejarah",
     "opening_hours": {d: ["09:00", "16:00"] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]},
     "default_visit_min": 60, "outdoor": True},
]
BEBAS_PLACES = [
    {"id": 7, "name": "Gedung Sate", "lat": -6.9025, "lon": 107.6188},
    {"id": 9, "name": "Alun-alun Bandung & Masjid Raya", "lat": -6.9218, "lon": 107.6070},
]
EVENTS = {"items": [
    {"id": "evt_1", "name": "Kirab Cap Go Meh", "start_date": "2027-02-20", "end_date": "2027-02-20",
     "location": {"lat": -6.923, "lon": 107.601}, "location_text": "Jl. Cibadak", "setting": "outdoor",
     "expected_attendance": 20000},
    {"id": "evt_1", "name": "Kirab Cap Go Meh", "start_date": "2027-02-20", "end_date": "2027-02-20",
     "location": {"lat": -6.923, "lon": 107.601}, "location_text": "Jl. Cibadak", "setting": "outdoor",
     "expected_attendance": 20000},
    {"id": "evt_2", "name": "Pentas Kecil", "start_date": "2027-02-20", "end_date": "2027-02-20",
     "location": {"lat": -6.9220, "lon": 107.6072}, "setting": "indoor", "expected_attendance": 100},
]}
STORIES = {"items": [{"id": "sty_1", "title": "Gedung Sate", "type": "sejarah", "summary": "Dibangun 1920.",
                      "location": {"lat": -6.9025, "lon": 107.6188}, "author_display": "Tim KKB"}]}


class Fake:
    """Router tiruan: atur jawaban per (host, path), catat semua permintaan."""

    def __init__(self):
        self.routes: Dict[tuple, Callable[[httpx.Request], httpx.Response]] = {}
        self.calls: List[httpx.Request] = []
        self.down: set = set()

    def on(self, host: str, method: str, path: str, status: int = 200, body: Any = None,
           fn: Callable[[httpx.Request], httpx.Response] = None):
        self.routes[(host, method, path)] = fn or (lambda req: httpx.Response(status, json=body))

    def handler(self, req: httpx.Request) -> httpx.Response:
        self.calls.append(req)
        if req.url.host in self.down:
            raise httpx.ConnectError("mati", request=req)
        fn = self.routes.get((req.url.host, req.method, req.url.path))
        return fn(req) if fn else httpx.Response(404, json={"error": "NOT_FOUND", "message": "tidak ada"})

    def bodies(self, host: str, path: str) -> List[Any]:
        return [json.loads(r.content) for r in self.calls if r.url.host == host and r.url.path == path and r.content]


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(config, "RETRIES", 1)
    f = Fake()
    f.on("bebas.test", "GET", "/api/places", body=BEBAS_PLACES)
    for p in BEBAS_PLACES:
        f.on("bebas.test", "GET", f"/api/places/{p['id']}", body=p)
    f.on("bolang.test", "GET", "/api/places", body={"data": BOLANG_PLACES, "total": len(BOLANG_PLACES)})
    f.on("meteo.test", "GET", "/v1/forecast", body={"daily": {
        "time": ["2026-12-08"], "precipitation_probability_max": [80], "precipitation_sum": [6.1],
        "temperature_2m_min": [19.0], "temperature_2m_max": [27.0], "weather_code": [61]}})
    f.on("kkb.test", "GET", "/api/events", body=EVENTS)
    f.on("kkb.test", "GET", "/api/stories/nearby", body=STORIES)
    return f


@pytest.fixture
def client(fake, monkeypatch):
    monkeypatch.setattr(config, "BEBAS_URL", "http://bebas.test/api")
    monkeypatch.setattr(config, "KKB_URL", "http://kkb.test/api")
    monkeypatch.setattr(config, "BOLANG_URL", "http://bolang.test/api")
    monkeypatch.setattr(config, "OPEN_METEO_URL", "http://meteo.test/v1")
    http = httpx.AsyncClient(transport=httpx.MockTransport(fake.handler))
    app.state.integration = build_integration(http)
    with TestClient(app) as c:
        yield c
    del app.state.integration


AUTH = {"Authorization": "Bearer token-uji"}


def soon(days: int = 2) -> str:
    """Tanggal dalam jangkauan prakiraan cuaca (16 hari)."""
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone(timedelta(hours=7))).date() + timedelta(days=days)).isoformat()
