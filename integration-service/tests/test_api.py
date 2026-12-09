import httpx

from tests.conftest import AUTH, soon


def plan_out(req: httpx.Request) -> httpx.Response:
    import json
    body = json.loads(req.content)
    schedule = []
    for i, it in enumerate(body["items"], 1):
        ext = it.get("external")
        schedule.append({"item_id": i, "kind": "kunjungan", "place_id": it.get("place_id"),
                         "external_ref": ext["destination_id"] if ext else None,
                         "place_name": ext["name"] if ext else "Alun-alun Bandung & Masjid Raya",
                         "travel_minutes": 20.0})
    return httpx.Response(201, json={"id": 5, "date": body["date"], "origin": body["origin"], "schedule": schedule})


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert set(r.json()["upstreams"]) == {"bebas", "kisah_kalender_budaya", "bolang", "open_meteo"}


def test_konteks_tempat_lengkap(client, fake):
    r = client.get(f"/places/7/context?date={soon()}")
    assert r.status_code == 200
    d = r.json()
    assert d["weather"]["status"] == "ok" and d["weather"]["data"]["rain_risk"] is True
    assert d["weather"]["provider"] == "Open-Meteo"
    q = [c.url.params for c in fake.calls if c.url.host == "meteo.test"][0]
    assert q["start_date"] == soon() and q["timezone"] == "Asia/Jakarta"
    assert d["events"]["status"] == "ok" and len(d["events"]["items"]) == 2
    assert d["stories"]["items"][0]["title"] == "Gedung Sate"


def test_konteks_tetap_jalan_saat_kkb_mati(client, fake):
    fake.down.add("kkb.test")
    d = client.get(f"/places/7/context?date={soon()}").json()
    assert d["events"]["status"] == "unavailable" and d["stories"]["status"] == "unavailable"
    assert d["weather"]["status"] == "ok"


def test_cuaca_di_luar_16_hari_tidak_dipanggil(client, fake):
    d = client.get("/places/7/context?date=2027-02-20").json()
    assert d["weather"]["status"] == "unavailable" and "16 hari" in d["weather"]["message"]
    assert not [c for c in fake.calls if c.url.host == "meteo.test"]


def test_cache_dipakai_saat_layanan_asal_mati(client, fake, monkeypatch):
    from app import config
    client.get("/places/7/context?date=2027-02-20")
    monkeypatch.setattr(config, "CACHE_TTL_S", 0)  # cache dianggap kedaluwarsa
    fake.down.add("kkb.test")
    d = client.get("/places/7/context?date=2027-02-20").json()
    assert d["events"]["status"] == "ok"
    assert d["events"]["source"] == "cache" and d["events"]["stale"] is True


def test_retry_sekali_saat_error_500(client, fake):
    hits = {"n": 0}

    def flaky(req):
        hits["n"] += 1
        return httpx.Response(500) if hits["n"] == 1 else httpx.Response(200, json={"items": []})

    fake.on("kkb.test", "GET", "/api/stories/nearby", fn=flaky)
    d = client.get("/places/7/context").json()
    assert d["stories"]["status"] == "ok" and hits["n"] == 2


def test_tempat_tidak_ada(client):
    r = client.get("/places/404/context")
    assert r.status_code == 404 and r.json()["error"] == "NOT_FOUND"


def test_destinasi_bolang_tanpa_duplikat(client):
    d = client.get("/destinations?date=2027-02-22").json()
    ids = [i["destination_id"] for i in d["items"]]
    assert "bl_gedung-sate" not in ids and d["hidden_duplicates"] == 1
    assert ids[0] == "bl_curug-dago"  # yang buka hari itu di atas
    museum = next(i for i in d["items"] if i["destination_id"] == "bl_museum-kota")
    assert museum["open_on_date"] is False


def test_buat_rencana_dengan_destinasi_bolang(client, fake):
    fake.on("bebas.test", "POST", "/api/plans", fn=plan_out)
    body = {"date": "2027-02-20", "origin": {"lat": -6.9, "lon": 107.6},
            "items": [{"place_id": 9}, {"destination_id": "bl_curug-dago"}, {"destination_id": "bl_hilang"}]}
    r = client.post("/plans", json=body, headers=AUTH)
    assert r.status_code == 201, r.text
    sent = fake.bodies("bebas.test", "/api/plans")[0]
    assert sent["items"][0] == {"place_id": 9}
    ext = sent["items"][1]["external"]
    assert ext["destination_id"] == "bl_curug-dago" and ext["opening_hours"] == "08:00-16:00"
    assert sent["items"][1]["duration_minutes"] == 90
    assert r.json()["integration"]["skipped"][0]["destination_id"] == "bl_hilang"
    auth = [c.headers.get("authorization") for c in fake.calls if c.method == "POST"]
    assert auth == ["Bearer token-uji"]


def test_destinasi_tutup_dilewati(client, fake):
    fake.on("bebas.test", "POST", "/api/plans", fn=plan_out)
    body = {"date": "2027-02-22", "origin": {"lat": -6.9, "lon": 107.6},
            "items": [{"destination_id": "bl_museum-kota"}]}
    r = client.post("/plans", json=body, headers=AUTH)
    assert r.status_code == 422 and r.json()["error"] == "NO_PLACES"


def test_rencana_butuh_login(client):
    body = {"date": "2027-02-20", "origin": {"lat": -6.9, "lon": 107.6}, "items": [{"place_id": 9}]}
    assert client.post("/plans", json=body).status_code == 401


def test_error_dari_bebas_diteruskan(client, fake):
    fake.on("bebas.test", "POST", "/api/plans", 422, {"error": "VALIDATION_ERROR", "message": "tanggal sudah lewat"})
    body = {"date": "2020-01-01", "origin": {"lat": -6.9, "lon": 107.6}, "items": [{"place_id": 9}]}
    r = client.post("/plans", json=body, headers=AUTH)
    assert r.status_code == 422 and r.json()["message"] == "tanggal sudah lewat"


def test_konteks_rencana_dengan_peringatan_acara(client, fake):
    fake.on("bebas.test", "POST", "/api/plans", fn=plan_out)
    body = {"date": "2027-02-20", "origin": {"lat": -6.9, "lon": 107.6},
            "items": [{"place_id": 9}, {"destination_id": "bl_curug-dago"}]}
    plan = client.post("/plans", json=body, headers=AUTH).json()
    fake.on("bebas.test", "GET", "/api/plans/5", body=plan)
    d = client.get("/plans/5/context", headers=AUTH).json()
    assert d["weather"]["status"] == "unavailable"  # 20 Feb 2027 di luar jangkauan prakiraan
    alerts = d["crowd"]["alerts"]
    assert [a["item_id"] for a in alerts] == [1] and alerts[0]["impact"] == "tinggi"


def test_konteks_rencana_orang_lain(client, fake):
    fake.on("bebas.test", "GET", "/api/plans/6", 403, {"error": "FORBIDDEN", "message": "x"})
    r = client.get("/plans/6/context", headers=AUTH)
    assert r.status_code == 403


def test_sinyal_keramaian_rentang(client):
    d = client.get("/crowd-signals?date=2027-02-01&until=2027-03-01").json()
    assert [i["event_id"] for i in d["items"]] == ["evt_1"] and d["items"][0]["start_date"] == "2027-02-20"
    assert client.get("/crowd-signals?date=2027-02-01&until=2028-03-01").status_code == 422
