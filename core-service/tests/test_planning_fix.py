"""Temuan uji coba aplikasi: makan siang terlalu jauh dan waktu kosong yang tidak diberitahukan."""
import pytest

from app.common import haversine_km


def _place(client, name):
    return next(p for p in client.get("/api/places").json() if p["name"].startswith(name))


def test_makan_siang_dekat_rute_dan_waktu_kosong_diberitahukan(client, tourist):
    alun, braga = _place(client, "Alun-alun Bandung"), _place(client, "Braga Culinary Night")
    lembang = {"lat": -6.8117, "lon": 107.6178}
    body = {"title": "Jumat", "date": "2030-01-04", "start_time": "08:00", "origin": lembang,  # Jumat
            "items": [{"place_id": alun["id"]}, {"place_id": braga["id"]}],
            "options": {"insert_lunch": True}, "optimize": True}
    r = client.post("/api/plans", json=body, headers=tourist)
    assert r.status_code == 201, r.text
    plan = r.json()

    lunch = next(s for s in plan["schedule"] if s["kind"] == "makan_siang")
    tempat = _place(client, lunch["place_name"])
    titik = [(lembang["lat"], lembang["lon"]), (alun["lat"], alun["lon"]), (braga["lat"], braga["lon"])]
    assert min(haversine_km((tempat["lat"], tempat["lon"]), t) for t in titik) <= 5
    assert "Ciwidey" not in lunch["place_name"]

    # Braga baru buka 17:00, jadi ada waktu kosong panjang yang harus disebut
    assert any("waktu kosong" in w and "Braga" in w for w in plan["warnings"])

    item = next(p for p in client.get("/api/plans", headers=tourist).json() if p["id"] == plan["id"])
    assert item["visit_count"] == 2 and item["item_count"] == 3


def test_makan_siang_hindari_jam_ramai_dan_susun_ulang_jujur(client, tourist):
    geologi, kaa = _place(client, "Museum Geologi"), _place(client, "Museum Konferensi")
    body = {"title": "Sabtu", "date": "2030-01-05", "start_time": "08:00",  # Sabtu
            "origin": {"lat": -6.8936, "lon": 107.6045},
            "items": [{"place_id": geologi["id"]}, {"place_id": kaa["id"]}],
            "options": {"insert_lunch": True}, "optimize": True}
    r = client.post("/api/plans", json=body, headers=tourist)
    assert r.status_code == 201, r.text
    lunch = next(s for s in r.json()["schedule"] if s["kind"] == "makan_siang")
    assert "tiba di jam ramai" not in lunch["warnings"], lunch

    # susun ulang rencana yang sudah optimal: tidak boleh mengaku ada perubahan
    pid = r.json()["id"]
    first = client.post(f"/api/plans/{pid}/reorder", json={"strategy": "optimize"}, headers=tourist).json()
    again = client.post(f"/api/plans/{pid}/reorder", json={"strategy": "optimize"}, headers=tourist).json()
    assert again["changed"] is False, again["reasons"]
    assert not first["changed"] or first["reasons"]


def test_makan_di_jam_ramai_lebih_mahal_daripada_kunjungan_biasa(client):
    """Slot makan yang jatuh di jam ramai diberi penalti tambahan, supaya planner memilih tempat
    makan lain atau menggeser jamnya (dulu makan siang bisa jatuh di tempat yang sedang antre panjang)."""
    from app.db import connect
    from app.planning.service import PEN_MEAL_PEAK, Context, simulate

    burangrang = _place(client, "Sentra Kuliner Burangrang")
    plan = {"date": "2030-01-05", "start_time": "11:20",  # Sabtu, jam ramai 11:00-14:00
            "origin_lat": burangrang["lat"], "origin_lon": burangrang["lon"]}
    db = connect()
    try:
        ctx = Context(db, plan, use_network=False, fetch_weather=False)
        stop = {"place_id": burangrang["id"], "duration_minutes": 60, "locked_time": None}
        makan = simulate(ctx, [{**stop, "kind": "makan_siang"}])[0]
        kunjungan = simulate(ctx, [{**stop, "kind": "kunjungan"}])[0]
    finally:
        db.close()
    assert makan - kunjungan == pytest.approx(PEN_MEAL_PEAK)
