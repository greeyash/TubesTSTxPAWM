"""Saran jam ramai mengikuti jam sekarang, dan perkiraan keramaian akhir pekan lebih tinggi."""
from datetime import datetime

from app.common import WIB
from app.crowd.service import estimate_level, queue_status
from app.places.service import peak_hint

KEDAI = {
    "open_time": "10:00", "close_time": "22:00", "closed_days": [],
    "peak_hours": {"weekday": [["11:30", "13:30"], ["18:00", "20:00"]], "weekend": [["11:00", "14:00"]]},
}


def at(day: int, hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(2030, 1, day, h, m, tzinfo=WIB)  # 7 Jan 2030 = Senin, 5 Jan 2030 = Sabtu


def test_saran_sebelum_jam_ramai():
    assert peak_hint(KEDAI, at(7, "09:00")) == "ramai pukul 11.30-13.30 dan 18.00-20.00, disarankan datang 10.30"


def test_saran_saat_jam_ramai():
    assert peak_hint(KEDAI, at(7, "12:00")) == "sedang jam ramai sampai 13.30, ramai lagi pukul 18.00-20.00"


def test_jam_ramai_yang_sudah_lewat_tidak_disebut():
    hint = peak_hint(KEDAI, at(7, "17:40"))
    assert hint == "ramai pukul 18.00-20.00, datang sekarang sebelum ramai"
    assert "11.30" not in hint


def test_tidak_ada_saran_setelah_jam_ramai_terakhir():
    assert peak_hint(KEDAI, at(7, "20:30")) is None


def test_akhir_pekan_lebih_ramai():
    assert queue_status(estimate_level(KEDAI, at(7, "16:00"))) == "sepi"
    assert queue_status(estimate_level(KEDAI, at(5, "16:00"))) == "sedang"
    assert estimate_level(KEDAI, at(5, "12:00")) == 5
    assert estimate_level(KEDAI, at(5, "23:00")) == 1  # tutup
