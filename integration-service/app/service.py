"""Orkestrasi: menggabungkan Bebas dengan Kisah & Kalender Budaya (KKB), Bolang, dan Open-Meteo.

Setiap bagian data dari layanan lain dibungkus `section`, sehingga kalau satu layanan mati hanya bagian itu
yang berstatus "unavailable". Fitur utama Bebas (tempat, rencana) tetap berjalan.
"""
import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from . import acl_bolang as bolang_acl
from . import acl_kkb as kkb_acl
from . import acl_weather as weather_acl
from .upstream import Fetched, Unavailable, Upstream, UpstreamError

EVENTS_RADIUS_KM = 5
EVENTS_DAYS_AHEAD = 90
STORIES_RADIUS_KM = 2


class WeatherOutOfRange(Exception):
    reason = "OUT_OF_RANGE"
    message = "Prakiraan cuaca hanya tersedia sampai 16 hari ke depan."


class IntegrationError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def section(fetched: Optional[Fetched], provider: str, **payload) -> Dict[str, Any]:
    return {
        "status": "ok",
        "provider": provider,
        "source": fetched.source if fetched else "live",
        "stale": bool(fetched and fetched.stale),
        "fetched_at": fetched.fetched_at if fetched else None,
        **payload,
    }


def unavailable(provider: str, err: Exception) -> Dict[str, Any]:
    reason = getattr(err, "reason", None) or str(err)
    message = "Data sedang tidak tersedia."
    if isinstance(err, WeatherOutOfRange):
        return {"status": "unavailable", "provider": provider, "message": err.message, "reason": err.reason}
    if isinstance(err, UpstreamError) and isinstance(err.body, dict) and err.body.get("message"):
        message = err.body["message"]  # mis. prakiraan cuaca hanya untuk 15 hari ke depan
        reason = err.body.get("error") or reason
    return {"status": "unavailable", "provider": provider, "message": message, "reason": reason}


async def guarded(provider: str, fn: Callable[[], Awaitable[Dict[str, Any]]]) -> Dict[str, Any]:
    try:
        return await fn()
    except (Unavailable, UpstreamError, WeatherOutOfRange) as e:
        return unavailable(provider, e)


class Integration:
    def __init__(self, bebas: Upstream, kkb: Upstream, bolang: Upstream, meteo: Upstream):
        self.bebas = bebas
        self.kkb = kkb
        self.bolang = bolang
        self.meteo = meteo

    # ---------- Bebas ----------
    async def bebas_places(self) -> List[Dict[str, Any]]:
        return (await self.bebas.get("/places")).data

    async def bebas_place(self, place_id: int) -> Dict[str, Any]:
        try:
            return (await self.bebas.get(f"/places/{place_id}")).data
        except UpstreamError as e:
            if e.status == 404:
                raise IntegrationError(404, "NOT_FOUND", "Tempat tidak ditemukan di Bebas.")
            raise

    # ---------- Bolang ----------
    async def bolang_places(self) -> Fetched:
        return await self.bolang.get("/places", {"limit": 100})

    async def weather(self, lat: float, lon: float, day: date) -> Dict[str, Any]:
        today = datetime.now(timezone(timedelta(hours=7))).date()
        if not weather_acl.in_range(day, today):
            raise WeatherOutOfRange()
        f = await self.meteo.get("/forecast", weather_acl.params(lat, lon, day))
        return section(f, "Open-Meteo", data=weather_acl.to_weather(f.data, day))

    async def destinations(self, day: date, category: Optional[str] = None, q: Optional[str] = None,
                           outdoor: Optional[bool] = None, include_duplicates: bool = False) -> Dict[str, Any]:
        f = await self.bolang_places()
        try:
            ours = await self.bebas_places()
        except (Unavailable, UpstreamError):
            ours = []  # tanpa katalog Bebas, penyaringan duplikat dilewati
        items, hidden = [], 0
        for p in bolang_acl.places_from(f.data):
            if category and (p.get("category") or "").lower() != category.lower():
                continue
            if outdoor is not None and bool(p.get("outdoor", True)) != outdoor:
                continue
            if q and q.lower() not in p.get("name", "").lower():
                continue
            dup = bolang_acl.is_duplicate(p, ours)
            if dup is not None and not include_duplicates:
                hidden += 1
                continue
            d = bolang_acl.to_destination(p, day)
            d["same_as_place_id"] = dup
            items.append(d)
        items.sort(key=lambda d: (not d["open_on_date"], d["name"]))
        return section(f, "Bolang", date=day.isoformat(), items=items, hidden_duplicates=hidden)

    async def _bolang_place_map(self) -> Dict[str, Any]:
        f = await self.bolang_places()
        return {"fetched": f, "by_id": {p["id"]: p for p in bolang_acl.places_from(f.data)}}

    # ---------- KKB ----------
    async def nearby_events(self, lat: float, lon: float, day: date) -> Dict[str, Any]:
        f = await self.kkb.get("/events", {"lat": round(lat, 4), "lon": round(lon, 4), "radius_km": EVENTS_RADIUS_KM,
                                           "from": day.isoformat(),
                                           "to": (day + timedelta(days=EVENTS_DAYS_AHEAD)).isoformat()})
        return section(f, "Kisah & Kalender Budaya", radius_km=EVENTS_RADIUS_KM,
                       items=kkb_acl.nearby_events(f.data, lat, lon))

    async def nearby_stories(self, lat: float, lon: float) -> Dict[str, Any]:
        f = await self.kkb.get("/stories/nearby", {"lat": round(lat, 4), "lon": round(lon, 4),
                                                   "radius_km": STORIES_RADIUS_KM, "limit": 5})
        return section(f, "Kisah & Kalender Budaya", radius_km=STORIES_RADIUS_KM,
                       items=kkb_acl.nearby_stories(f.data, lat, lon))

    async def crowd_signals(self, day: date, until: Optional[date] = None) -> Dict[str, Any]:
        end = until or day
        f = await self.kkb.get("/events", {"from": day.isoformat(), "to": end.isoformat(),
                                           "min_attendance": kkb_acl.CROWD_MIN_ATTENDANCE})
        return section(f, "Kisah & Kalender Budaya", date=day.isoformat(), until=end.isoformat(),
                       min_visitors=kkb_acl.CROWD_MIN_ATTENDANCE, items=kkb_acl.crowd_signals(f.data, day, until))

    # ---------- gabungan ----------
    async def place_context(self, place_id: int, day: date) -> Dict[str, Any]:
        place = await self.bebas_place(place_id)
        lat, lon = place["lat"], place["lon"]
        weather, events, stories = await asyncio.gather(
            guarded("Open-Meteo", lambda: self.weather(lat, lon, day)),
            guarded("Kisah & Kalender Budaya", lambda: self.nearby_events(lat, lon, day)),
            guarded("Kisah & Kalender Budaya", lambda: self.nearby_stories(lat, lon)),
        )
        return {
            "place": {"id": place["id"], "name": place["name"], "lat": lat, "lon": lon},
            "date": day.isoformat(),
            "weather": weather,
            "events": events,
            "stories": stories,
        }

    async def resolve_items(self, items: List[Dict[str, Any]], day: date) -> Dict[str, Any]:
        """Ganti item `destination_id: bl_...` dengan snapshot `external` yang dipahami core Bebas."""
        if not any(it.get("destination_id") for it in items):
            return {"items": items, "skipped": []}
        try:
            bolang = await self._bolang_place_map()
        except (Unavailable, UpstreamError) as e:
            raise IntegrationError(503, "UPSTREAM_UNAVAILABLE",
                                   "Destinasi Bolang sedang tidak bisa diambil. Coba lagi atau pakai tempat Bebas saja.",
                                   {"reason": str(e)})
        out, skipped = [], []
        for it in items:
            dest = it.get("destination_id")
            if not dest:
                out.append({k: v for k, v in it.items() if k != "destination_id"})
                continue
            pid = bolang_acl.from_destination_id(dest)
            place = bolang["by_id"].get(pid) if pid else None
            if not place:
                skipped.append({"destination_id": dest, "reason": "tidak ditemukan di Bolang"})
                continue
            if bolang_acl.has_schedule(place) and not bolang_acl.hours_on(place, day):
                skipped.append({"destination_id": dest, "name": place["name"], "reason": "tutup pada tanggal itu"})
                continue
            item = {
                "external": bolang_acl.to_external(place, day, bolang["fetched"].fetched_at),
                "duration_minutes": it.get("duration_minutes") or place.get("default_visit_min"),
            }
            if it.get("locked_time"):
                item["locked_time"] = it["locked_time"]
            out.append(item)
        if not out:
            raise IntegrationError(422, "NO_PLACES", "Semua destinasi tidak bisa dijadwalkan.", {"skipped": skipped})
        return {"items": out, "skipped": skipped}

    async def create_plan(self, body: Dict[str, Any], auth: str) -> Dict[str, Any]:
        day = date.fromisoformat(body["date"])
        resolved = await self.resolve_items(body["items"], day)
        payload = {**body, "items": resolved["items"]}
        try:
            plan = await self.bebas.post("/plans", payload, headers={"Authorization": auth})
        except UpstreamError as e:
            body_ = e.body if isinstance(e.body, dict) else {}
            raise IntegrationError(e.status, body_.get("error", f"HTTP_{e.status}"),
                                   body_.get("message") or body_.get("detail") or "Bebas menolak rencana ini.",
                                   body_.get("details"))
        plan["integration"] = {"skipped": resolved["skipped"]}
        return plan

    async def plan_context(self, plan_id: int, auth: str) -> Dict[str, Any]:
        try:
            plan = (await self.bebas.get(f"/plans/{plan_id}", cache=False, headers={"Authorization": auth})).data
        except UpstreamError as e:
            msg = {401: "Sesi habis, silakan masuk lagi.", 403: "Bukan rencanamu.", 404: "Rencana tidak ditemukan."}
            raise IntegrationError(e.status, f"HTTP_{e.status}", msg.get(e.status, "Bebas menolak permintaan."))
        day = date.fromisoformat(plan["date"])
        origin = plan.get("origin") or {}
        stops = await self._stops_with_coords(plan.get("schedule", []))
        ref = next((s for s in stops if s.get("lat") is not None), None)
        lat, lon = (ref["lat"], ref["lon"]) if ref else (origin.get("lat"), origin.get("lon"))

        async def crowd():
            signals = await self.crowd_signals(day)
            signals["alerts"] = kkb_acl.alerts_for_stops(signals["items"], stops)
            return signals

        async def weather():
            if lat is None:
                raise Unavailable("Open-Meteo", "rencana tanpa koordinat")
            return await self.weather(lat, lon, day)

        weather_res, crowd_res = await asyncio.gather(guarded("Open-Meteo", weather),
                                                      guarded("Kisah & Kalender Budaya", crowd))
        return {"plan_id": plan["id"], "date": plan["date"], "weather": weather_res, "crowd": crowd_res}

    async def _stops_with_coords(self, schedule: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        visits = list(schedule)
        need_bebas = any(s.get("place_id") for s in visits)
        need_bolang = any((s.get("external_ref") or "").startswith(bolang_acl.PREFIX) for s in visits)
        ours: Dict[int, Any] = {}
        theirs: Dict[str, Any] = {}
        if need_bebas:
            try:
                ours = {p["id"]: p for p in await self.bebas_places()}
            except (Unavailable, UpstreamError):
                pass
        if need_bolang:
            try:
                theirs = (await self._bolang_place_map())["by_id"]
            except (Unavailable, UpstreamError):
                pass
        out = []
        for s in visits:
            src = None
            if s.get("place_id"):
                src = ours.get(s["place_id"])
            elif s.get("external_ref"):
                src = theirs.get(bolang_acl.from_destination_id(s["external_ref"]) or "")
            out.append({**s, "lat": src.get("lat") if src else None, "lon": src.get("lon") if src else None})
        return out

    async def health(self) -> Dict[str, Any]:
        bebas, kkb, bolang, meteo = await asyncio.gather(
            self.bebas.ping("/health"), self.kkb.ping("/regions"), self.bolang.ping("/health"),
            self.meteo.ping("/forecast", {"latitude": -6.9, "longitude": 107.6, "daily": "weather_code",
                                          "forecast_days": 1}))
        return {"status": "ok", "upstreams": {"bebas": bebas, "kisah_kalender_budaya": kkb, "bolang": bolang,
                                              "open_meteo": meteo}}
