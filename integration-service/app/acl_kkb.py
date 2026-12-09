"""Anti-corruption layer untuk Kisah & Kalender Budaya.

Acara budaya diterjemahkan menjadi dua hal versi Bebas:
- NearbyEvent : acara di sekitar tempat (untuk layar detail tempat)
- CrowdSignal : acara besar (perkiraan pengunjung >= 500) yang membuat jalan dan tempat di sekitarnya
                lebih padat (untuk rencana perjalanan)
Kisah diterjemahkan menjadi NearbyStory. Istilah KKB (setting, recurrence, origin) berhenti di sini.
"""
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

from .geo import haversine_km

CROWD_MIN_ATTENDANCE = 500
CROWD_RADIUS_KM = 1.0

# perkiraan pengunjung -> dampak dan tambahan waktu tempuh menuju tempat di dekat acara
IMPACT = [
    (10000, "tinggi", 0.30),
    (2000, "sedang", 0.15),
    (CROWD_MIN_ATTENDANCE, "rendah", 0.05),
]


def impact_of(attendance: Optional[int]) -> Optional[Dict[str, Any]]:
    n = attendance or 0
    for minimum, level, extra in IMPACT:
        if n >= minimum:
            return {"level": level, "extra_travel_pct": int(extra * 100)}
    return None


def _items(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict):
        for key in ("items", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return payload if isinstance(payload, list) else []


def _loc(raw: Dict[str, Any]) -> Optional[tuple]:
    loc = raw.get("location") or {}
    lat, lon = loc.get("lat", raw.get("lat")), loc.get("lon", raw.get("lon"))
    if lat is None or lon is None:
        return None
    return float(lat), float(lon)


def unique_events(payload: Any) -> List[Dict[str, Any]]:
    """Acara tahunan muncul sekali per tahun dengan id yang sama: satukan per (id, tanggal mulai)."""
    seen, out = set(), []
    for e in _items(payload):
        key = (e.get("id"), e.get("start_date"))
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return out


def _on(e: Dict[str, Any], day: date, until: Optional[date] = None) -> bool:
    """Acara berlangsung pada tanggal itu (atau bersinggungan dengan rentang day..until)."""
    try:
        start, end = date.fromisoformat(e["start_date"][:10]), date.fromisoformat(e["end_date"][:10])
    except (KeyError, TypeError, ValueError):
        return False
    return start <= (until or day) and end >= day


def to_nearby_event(e: Dict[str, Any], lat: float, lon: float) -> Optional[Dict[str, Any]]:
    loc = _loc(e)
    if not loc:
        return None
    return {
        "id": e.get("id"),
        "name": e.get("name"),
        "start_date": e.get("start_date"),
        "end_date": e.get("end_date"),
        "place_text": e.get("location_text"),
        "indoor": e.get("setting") == "indoor",
        "expected_visitors": e.get("expected_attendance"),
        "distance_km": round(haversine_km(lat, lon, *loc), 2),
        "crowd_impact": (impact_of(e.get("expected_attendance")) or {}).get("level", "kecil"),
    }


def nearby_events(payload: Any, lat: float, lon: float, limit: int = 5) -> List[Dict[str, Any]]:
    events = [to_nearby_event(e, lat, lon) for e in unique_events(payload)]
    events = [e for e in events if e]
    events.sort(key=lambda e: (e["start_date"] or "", e["distance_km"]))
    seen, out = set(), []
    for e in events:  # acara tahunan: cukup tampilkan kemunculan terdekat
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        out.append(e)
    return out[:limit]


# Data acara Kisah & Kalender Budaya hanya punya tanggal, tanpa jam. Perkiraan kasar dari nama dan
# deskripsinya, supaya acara malam tidak memberi peringatan untuk kunjungan pagi.
TIME_WORDS = [
    (("malam", "night"), ("17:00", "23:59"), "malam hari"),
    (("petang", "sore", "senja"), ("15:00", "23:59"), "sore hari"),
    (("pagi", "subuh"), ("05:00", "12:00"), "pagi hari"),
]


def time_window(e: Dict[str, Any]) -> Optional[Dict[str, str]]:
    text = f"{e.get('name') or ''} {e.get('description') or ''}".lower()
    for words, (start, end), label in TIME_WORDS:
        if any(w in text for w in words):
            return {"from": start, "until": end, "label": label}
    return None


def crowd_signals(payload: Any, day: date, until: Optional[date] = None) -> List[Dict[str, Any]]:
    """Acara besar yang berlangsung pada tanggal itu (atau dalam rentang day..until)."""
    out = []
    for e in unique_events(payload):
        impact = impact_of(e.get("expected_attendance"))
        loc = _loc(e)
        if not impact or not loc or not _on(e, day, until):
            continue
        out.append({
            "event_id": e.get("id"),
            "name": e.get("name"),
            "start_date": e.get("start_date"),
            "end_date": e.get("end_date"),
            "lat": loc[0], "lon": loc[1],
            "place_text": e.get("location_text"),
            "expected_visitors": e.get("expected_attendance"),
            "impact": impact["level"],
            "extra_travel_pct": impact["extra_travel_pct"],
            "time_window": time_window(e),
        })
    out.sort(key=lambda x: (x["start_date"] or "", -(x["expected_visitors"] or 0)))
    return out


def alerts_for_stops(signals: Iterable[Dict[str, Any]], stops: Iterable[Dict[str, Any]],
                     radius_km: float = CROWD_RADIUS_KM) -> List[Dict[str, Any]]:
    """Cocokkan acara besar dengan setiap kunjungan di rencana (jarak <= radius)."""
    signals = list(signals)
    alerts = []
    for stop in stops:
        if stop.get("lat") is None:
            continue
        at = stop.get("start_visit_at") or stop.get("arrive_at")
        near = []
        for sig in signals:
            win = sig.get("time_window")
            if win and at and not (win["from"] <= at <= win["until"]):
                continue  # acara berlangsung di jam lain
            d = haversine_km(stop["lat"], stop["lon"], sig["lat"], sig["lon"])
            if d <= radius_km:
                near.append((d, sig))
        if not near:
            continue
        d, sig = min(near, key=lambda x: (-x[1]["extra_travel_pct"], x[0]))
        travel = float(stop.get("travel_minutes") or 0)
        extra = round(travel * sig["extra_travel_pct"] / 100, 1)
        alerts.append({
            "item_id": stop.get("item_id"),
            "place_name": stop.get("place_name"),
            "event_id": sig["event_id"],
            "event_name": sig["name"],
            "expected_visitors": sig["expected_visitors"],
            "distance_km": round(d, 2),
            "impact": sig["impact"],
            "travel_minutes": travel,
            "travel_minutes_adjusted": round(travel + extra, 1),
            "message": (f"Ada {sig['name']} (~{_ribuan(sig['expected_visitors'])} pengunjung) {round(d * 1000)} m "
                        f"dari {stop.get('place_name')}. Jalan sekitar kemungkinan padat, tambah sekitar "
                        f"{sig['extra_travel_pct']}% waktu tempuh."
                        + ("" if sig.get("time_window") else " Jam acaranya belum diketahui.")),
        })
    return alerts


def _ribuan(n: Optional[int]) -> str:
    return f"{n or 0:,}".replace(",", ".")


def nearby_stories(payload: Any, lat: float, lon: float, limit: int = 3) -> List[Dict[str, Any]]:
    out = []
    for s in _items(payload):
        loc = _loc(s)
        # ringkasan dikirim utuh; aplikasi memotong tampilannya dan menyediakan "Baca selengkapnya"
        summary = (s.get("summary") or "").strip()
        out.append({
            "id": s.get("id"),
            "title": s.get("title"),
            "type": s.get("type"),
            "summary": summary,
            "author": s.get("author_display"),
            "distance_km": round(haversine_km(lat, lon, *loc), 2) if loc else None,
        })
    out.sort(key=lambda s: s["distance_km"] if s["distance_km"] is not None else 99)
    return out[:limit]
