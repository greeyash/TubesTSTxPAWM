"""Anti-corruption layer untuk Bolang (Jelajah Rute).

- Tempat di Katalog Mini Bolang diterjemahkan menjadi Destinasi versi Bebas dengan ID `bl_<id>`,
  lalu menjadi snapshot `external` yang dipahami core Bebas saat membuat rencana.
Istilah Bolang (opening_hours per hari, outdoor, default_visit_min) berhenti di sini.
"""
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from .geo import haversine_km, name_key

PREFIX = "bl_"
DUPLICATE_RADIUS_KM = 0.3
_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# kategori Bolang -> kategori yang dikenali core Bebas (planning/external.py)
CATEGORY = {
    "air-terjun": "curug", "danau": "danau", "gunung": "gunung", "kawah": "gunung", "hutan": "hutan",
    "panorama": "bukit", "taman": "taman", "taman-rekreasi": "taman", "kebun-binatang": "kebun",
    "gua": "goa", "pemandian-air-panas": "danau",
    "museum": "museum", "galeri": "galeri",
    "sejarah": "situs_sejarah", "budaya": "desa_adat", "religi": "situs",
}

# kategori core -> kategori tampilan Bebas (sama dengan CATEGORY_MAP di core planning/external.py)
BEBAS_CATEGORY = {"museum": "indoor", "galeri": "indoor", "situs_sejarah": "landmark",
                  "desa_adat": "landmark", "situs": "landmark", "kuliner_lokal": "kuliner"}


def to_destination_id(place_id: str) -> str:
    return f"{PREFIX}{place_id}"


def from_destination_id(destination_id: str) -> Optional[str]:
    if not destination_id.startswith(PREFIX):
        return None
    return destination_id[len(PREFIX):] or None


def hours_on(place: Dict[str, Any], day: date) -> Optional[str]:
    """Jam buka pada tanggal itu dalam bentuk HH:MM-HH:MM, atau None kalau tutup / tidak diketahui."""
    hours = place.get("opening_hours")
    if isinstance(hours, str):
        return hours
    if not isinstance(hours, dict):
        return None
    slot = hours.get(_DAYS[day.weekday()])
    if isinstance(slot, (list, tuple)) and len(slot) == 2 and all(slot):
        return f"{slot[0]}-{slot[1]}"
    return None


def has_schedule(place: Dict[str, Any]) -> bool:
    return isinstance(place.get("opening_hours"), (dict, str)) and bool(place.get("opening_hours"))


def core_category(place: Dict[str, Any]) -> str:
    raw = (place.get("category") or "").lower()
    if raw in CATEGORY:
        return CATEGORY[raw]
    return "taman" if place.get("outdoor", True) else "museum"


def to_destination(place: Dict[str, Any], day: date) -> Dict[str, Any]:
    hours = hours_on(place, day)
    return {
        "destination_id": to_destination_id(place["id"]),
        "name": place["name"],
        "category": place.get("category"),
        "bebas_category": BEBAS_CATEGORY.get(core_category(place), "outdoor"),  # supaya bisa disaring bersama tempat Bebas
        "lat": place["lat"],
        "lon": place["lon"],
        "outdoor": bool(place.get("outdoor", True)),
        "opening_hours": hours,
        "open_on_date": hours is not None or not has_schedule(place),
        "duration_minutes": place.get("default_visit_min"),
        "photo": place.get("photo"),
        "provider": "Bolang",
    }


def to_external(place: Dict[str, Any], day: date, captured_at: Optional[str] = None) -> Dict[str, Any]:
    """Snapshot untuk field `external` di item rencana core Bebas."""
    return {
        "destination_id": to_destination_id(place["id"]),
        "name": place["name"][:120],
        "lat": place["lat"],
        "lon": place["lon"],
        "opening_hours": hours_on(place, day),
        "category": core_category(place),
        "rain_friendly": not bool(place.get("outdoor", True)),
        "captured_at": captured_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


GENERIC = {"museum", "taman", "curug", "jalan", "situ", "gunung", "kawah", "hutan", "pasar", "masjid",
           "gedung", "kebun", "wisata", "alun"}


def is_duplicate(place: Dict[str, Any], bebas_places: Iterable[Dict[str, Any]]) -> Optional[int]:
    """Tempat Bolang yang sama dengan tempat di katalog Bebas.

    Sama kalau namanya sama (atau satu nama memuat nama lain yang minimal dua kata), atau jaraknya
    di bawah 300 m dan berbagi kata nama yang khas (bukan kata umum seperti "museum" atau "taman").
    """
    bebas_places = [b for b in bebas_places if b.get("lat") is not None]
    key = name_key(place["name"])
    words = {w for w in key.split() if len(w) >= 4 and w not in GENERIC}
    for b in bebas_places:
        short, long_ = sorted((key, name_key(b.get("name", ""))), key=len)
        if short and (short == long_ or (len(short.split()) >= 2 and short in long_)):
            return b.get("id")
    for b in bebas_places:
        bwords = {w for w in name_key(b.get("name", "")).split() if len(w) >= 4 and w not in GENERIC}
        close = haversine_km(place["lat"], place["lon"], b["lat"], b["lon"]) < DUPLICATE_RADIUS_KM
        if close and words & bwords:
            return b.get("id")
    return None


def places_from(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict):
        return payload.get("data") or payload.get("items") or []
    return payload if isinstance(payload, list) else []
