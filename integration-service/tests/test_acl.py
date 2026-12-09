from datetime import date

from app import acl_bolang as bl
from app import acl_kkb as kkb
from tests.conftest import BEBAS_PLACES, BOLANG_PLACES, EVENTS, STORIES

SAT = date(2027, 2, 20)  # Sabtu
MON = date(2027, 2, 22)


def test_acara_tahunan_dobel_disatukan():
    assert len(kkb.unique_events(EVENTS)) == 2


def test_sinyal_keramaian_hanya_acara_besar_pada_tanggalnya():
    sig = kkb.crowd_signals(EVENTS, SAT)
    assert [s["event_id"] for s in sig] == ["evt_1"]
    assert sig[0]["impact"] == "tinggi" and sig[0]["extra_travel_pct"] == 30
    assert kkb.crowd_signals(EVENTS, MON) == []


def test_dampak_bertingkat():
    assert kkb.impact_of(499) is None
    assert kkb.impact_of(500)["level"] == "rendah"
    assert kkb.impact_of(5000)["level"] == "sedang"
    assert kkb.impact_of(20000)["level"] == "tinggi"


def test_peringatan_untuk_kunjungan_dekat_acara():
    stops = [
        {"item_id": 1, "place_name": "Alun-alun", "lat": -6.9218, "lon": 107.6070, "travel_minutes": 20},
        {"item_id": 2, "place_name": "Curug Dago", "lat": -6.8659, "lon": 107.6187, "travel_minutes": 30},
    ]
    alerts = kkb.alerts_for_stops(kkb.crowd_signals(EVENTS, SAT), stops)
    assert [a["item_id"] for a in alerts] == [1]
    assert alerts[0]["travel_minutes_adjusted"] == 26.0
    assert "20.000 pengunjung" in alerts[0]["message"]


def test_kisah_sekitar_diberi_jarak():
    s = kkb.nearby_stories(STORIES, -6.9025, 107.6188)
    assert s[0]["distance_km"] == 0 and s[0]["title"] == "Gedung Sate"


def test_jam_buka_bolang_per_hari():
    museum = BOLANG_PLACES[1]
    assert bl.hours_on(museum, SAT) == "09:00-15:00"
    assert bl.hours_on(museum, MON) is None
    assert bl.to_destination(museum, MON)["open_on_date"] is False
    assert bl.to_destination(museum, MON)["bebas_category"] == "indoor"
    assert bl.to_destination(BOLANG_PLACES[0], MON)["bebas_category"] == "outdoor"


def test_snapshot_external_untuk_core_bebas():
    snap = bl.to_external(BOLANG_PLACES[0], SAT, "2026-12-07T00:00:00+00:00")
    assert snap["destination_id"] == "bl_curug-dago"
    assert snap["opening_hours"] == "08:00-16:00"
    assert snap["category"] == "curug" and snap["rain_friendly"] is False
    assert bl.to_external(BOLANG_PLACES[1], SAT)["rain_friendly"] is True


def test_tempat_yang_sudah_ada_di_bebas_terdeteksi():
    assert bl.is_duplicate(BOLANG_PLACES[2], BEBAS_PLACES) == 7
    assert bl.is_duplicate(BOLANG_PLACES[0], BEBAS_PLACES) is None
    # "Museum Kota" dekat Alun-alun tapi tidak berbagi kata khas -> bukan duplikat
    assert bl.is_duplicate(BOLANG_PLACES[1], BEBAS_PLACES) is None


def test_cuaca_open_meteo():
    from app import acl_weather as w
    d = w.to_weather({"daily": {"precipitation_probability_max": [70], "precipitation_sum": [3.2],
                                "temperature_2m_min": [19.5], "temperature_2m_max": [28.1]}}, SAT)
    assert d["rain_risk"] is True and d["rain_mm"] == 3.2 and d["date"] == "2027-02-20"
    assert w.to_weather({"daily": {"precipitation_probability_max": [40]}}, SAT)["rain_risk"] is False
    assert w.to_weather({}, SAT)["rain_probability"] is None


def test_jangkauan_prakiraan_16_hari():
    from app import acl_weather as w
    today = date(2026, 12, 7)
    assert w.in_range(date(2026, 12, 22), today) and not w.in_range(date(2026, 12, 23), today)
    assert not w.in_range(date(2026, 12, 6), today)


def test_acara_tahunan_cukup_sekali_di_daftar_sekitar():
    payload = {"items": [
        {"id": "evt_9", "name": "Pentas", "start_date": "2026-01-01", "end_date": "2026-12-31", "location": {"lat": 0, "lon": 0}},
        {"id": "evt_9", "name": "Pentas", "start_date": "2027-01-01", "end_date": "2027-12-31", "location": {"lat": 0, "lon": 0}},
    ]}
    out = kkb.nearby_events(payload, 0, 0)
    assert len(out) == 1 and out[0]["start_date"] == "2026-01-01"


def test_ringkasan_kisah_tidak_dipotong():
    from app.acl_kkb import nearby_stories
    panjang = "kata " * 120
    out = nearby_stories({"items": [{"id": "s", "title": "t", "summary": panjang,
                                     "location": {"lat": -6.92, "lon": 107.6}}]}, -6.92, 107.6)
    assert out[0]["summary"] == panjang.strip()


def test_acara_malam_tidak_memperingatkan_kunjungan_pagi():
    malam = {"items": [{"id": "evt_m", "name": "Braga Malam Budaya", "start_date": "2027-02-20",
                        "end_date": "2027-02-20", "location": {"lat": -6.917, "lon": 107.609},
                        "expected_attendance": 8000}]}
    sig = kkb.crowd_signals(malam, SAT)
    assert sig[0]["time_window"]["label"] == "malam hari"
    pagi = {"item_id": 1, "place_name": "Museum KAA", "lat": -6.921, "lon": 107.6097,
            "travel_minutes": 10, "start_visit_at": "10:00"}
    malam_stop = {**pagi, "item_id": 2, "start_visit_at": "19:00"}
    alerts = kkb.alerts_for_stops(sig, [pagi, malam_stop])
    assert [a["item_id"] for a in alerts] == [2]
    assert "belum diketahui" not in alerts[0]["message"]


def test_jam_acara_tidak_diketahui_disebut():
    stops = [{"item_id": 1, "place_name": "Alun-alun", "lat": -6.9218, "lon": 107.6070, "travel_minutes": 20,
              "start_visit_at": "10:00"}]
    alerts = kkb.alerts_for_stops(kkb.crowd_signals(EVENTS, SAT), stops)
    assert alerts and alerts[0]["message"].endswith("Jam acaranya belum diketahui.")
