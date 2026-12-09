"""Database lama di STB dibuat sebelum plan_items punya ext_ref/ext_snapshot."""

from app import db
from app.config import settings

OLD_PLAN_ITEMS = """
CREATE TABLE plan_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
  place_id INTEGER NOT NULL REFERENCES places(id),
  position INTEGER NOT NULL,
  duration_minutes INTEGER NOT NULL,
  kind TEXT NOT NULL DEFAULT 'kunjungan' CHECK (kind IN ('kunjungan','makan_siang','jajan_sore')),
  locked_time TEXT
);
"""


def test_plan_items_lama_dimigrasi_tanpa_hilang_data(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "lama.db"))
    db.init_db()
    # turunkan plan_items ke bentuk lama, isi satu rencana dengan satu kunjungan
    conn = db.connect()
    place_id = conn.execute("SELECT id FROM places LIMIT 1").fetchone()[0]
    conn.executescript("DROP TABLE plan_items;" + OLD_PLAN_ITEMS)
    conn.execute("INSERT INTO users (id, email, name, password_hash, role, created_at) "
                 "VALUES (99, 'lama@local.test', 'A', 'x', 'wisatawan', '2026-01-01')")
    conn.execute("INSERT INTO plans (id, user_id, title, date, start_time, origin_lat, origin_lon, created_at, updated_at) "
                 "VALUES (1, 99, 't', '2026-12-12', '08:00', -6.9, 107.6, 'x', 'x')")
    conn.execute("INSERT INTO plan_items (id, plan_id, place_id, position, duration_minutes) VALUES (7, 1, ?, 0, 45)", (place_id,))
    conn.commit()
    conn.close()

    db.init_db()
    conn = db.connect()
    cols = {r[1] for r in conn.execute("PRAGMA table_info(plan_items)")}
    assert {"ext_ref", "ext_snapshot"} <= cols
    assert tuple(conn.execute("SELECT place_id, duration_minutes FROM plan_items WHERE id = 7").fetchone()) == (place_id, 45)
    conn.execute("INSERT INTO plan_items (plan_id, ext_ref, ext_snapshot, position, duration_minutes) "
                 "VALUES (1, 'bl_curug-dago', '{}', 1, 90)")
    conn.commit()
    conn.close()
    db.init_db()  # dijalankan lagi tidak mengubah apa-apa
    conn = db.connect()
    assert conn.execute("SELECT COUNT(*) FROM plan_items").fetchone()[0] == 2
    conn.close()


def test_error_database_dikirim_jelas_dan_health_cek_tulis(client):
    import sqlite3 as _sqlite
    from fastapi.testclient import TestClient
    from app.main import app

    assert client.get("/api/health").json()["database_writable"] is True

    @app.get("/api/_uji_db_gagal", include_in_schema=False)
    def _gagal():
        raise _sqlite.OperationalError("attempt to write a readonly database")

    try:
        r = TestClient(app, raise_server_exceptions=False).get("/api/_uji_db_gagal")
        assert r.status_code == 500
        assert r.json() == {"error": "DATABASE_ERROR",
                            "message": "Database server gagal: attempt to write a readonly database"}
    finally:
        app.router.routes = [rt for rt in app.router.routes if getattr(rt, "path", "") != "/api/_uji_db_gagal"]
