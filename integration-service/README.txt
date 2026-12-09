LAYANAN INTEGRASI BEBAS · XPLORE BANDUNG
Tugas 3 TST, Kelompok Bebas (K02, Tourism)

URL layanan   : https://tubeststxpawm-production.up.railway.app (Railway, di luar STB)
Dokumentasi   : https://tubeststxpawm-production.up.railway.app/docs
Health check  : https://tubeststxpawm-production.up.railway.app/health
Repositori    : https://github.com/greeyash/TubesTSTxPAWM (folder integration-service)

------------------------------------------------------------
1. APA YANG DIINTEGRASIKAN
------------------------------------------------------------
Layanan ini berjalan di luar STB. Ia memanggil tiga microservice dan satu API cuaca:

  Bebas (milik kami)          https://bebas.stei.site/api
  Kisah & Kalender Budaya     https://ciciclaypot.stei.fun/api
  Bolang (Jelajah Rute)       https://bertigasamatitut.stei.fun/api
  Open-Meteo (publik)         https://api.open-meteo.com/v1

Endpoint kelompok lain yang dipakai (semuanya publik, tanpa API key):

  Kisah & Kalender Budaya
    GET /api/events?lat&lon&radius_km&from&to     acara budaya di sekitar tempat
    GET /api/events?from&to&min_attendance=500    acara besar sebagai sinyal keramaian
    GET /api/stories/nearby?lat&lon&radius_km     kisah di sekitar tempat

  Bolang
    GET /api/places?limit=100                     Katalog Mini (55 destinasi)

Cuaca diambil langsung dari Open-Meteo (sumber yang sama dengan endpoint cuaca
Bolang), supaya tidak bergantung pada satu perantara lagi:
    GET /v1/forecast?latitude&longitude&daily=...  prakiraan harian, maks 16 hari ke depan

Hasilnya dipakai aplikasi Xplore Bandung di tiga layar:
  - Detail tempat : cuaca (Open-Meteo), acara budaya dan kisah sekitar (KKB)
  - Buat rencana  : kalender bulanan dengan titik merah pada tanggal acara besar (KKB),
                    destinasi tersembunyi Bolang bisa dipilih bersama tempat Bebas;
                    destinasi yang tutup pada tanggal itu ditandai dan tidak bisa dipilih
  - Jadwal        : peringatan kalau kunjungan berjarak <= 1 km dari acara besar,
                    dengan perkiraan tambahan waktu tempuh, plus cuaca hari itu

------------------------------------------------------------
2. ENDPOINT LAYANAN INI
------------------------------------------------------------
  GET  /health                       status layanan ini dan keempat layanan asal
  GET  /places/{id}/context?date=    cuaca + acara + kisah di sekitar tempat Bebas
  GET  /destinations?date=           destinasi Bolang dalam format Bebas (bl_<id>),
                                     yang sudah ada di katalog Bebas disembunyikan
  GET  /crowd-signals?date=&until=   acara besar (>= 500 pengunjung) pada tanggal/rentang
  POST /plans                        buat rencana Bebas; item boleh berisi
                                     {"destination_id": "bl_curug-dago"}   [JWT Bebas]
  GET  /plans/{id}/context           cuaca + peringatan acara besar per kunjungan [JWT Bebas]

Endpoint rencana memakai token login Bebas: header "Authorization: Bearer <JWT>".
Token diteruskan apa adanya ke Bebas; layanan ini tidak menyimpan akun.

Contoh:
  curl "<URL>/places/16/context?date=2026-12-12"
  curl "<URL>/crowd-signals?date=2027-02-01&until=2027-03-01"
  curl -X POST "<URL>/plans" -H "Authorization: Bearer <JWT>" -H "Content-Type: application/json" \
    -d '{"date":"2027-02-20","origin":{"lat":-6.9175,"lon":107.6091},
         "items":[{"place_id":17},{"destination_id":"bl_curug-dago"}]}'

Format error sama dengan Bebas: {"error": "KODE", "message": "..."}.

------------------------------------------------------------
3. ANTI-CORRUPTION LAYER
------------------------------------------------------------
app/acl_kkb.py
  - Acara tahunan yang muncul dobel (id sama per tahun) disatukan.
  - Perkiraan pengunjung -> dampak keramaian:
      >= 10.000 tinggi (+30% waktu tempuh), >= 2.000 sedang (+15%), >= 500 rendah (+5%)
  - Acara besar <= 1 km dari kunjungan -> peringatan di jadwal.
app/acl_bolang.py
  - Tempat Bolang -> destinasi "bl_<id>" -> snapshot "external" yang dipahami core Bebas
    (jam buka hari itu, kategori, rain_friendly = bukan outdoor).
  - Destinasi yang tutup pada tanggal rencana dilewati dan dilaporkan di "integration.skipped".
  - Tempat yang sama di dua katalog dideteksi dari nama atau jarak < 300 m + kata nama khas.
app/acl_weather.py
  - Respons harian Open-Meteo -> {rain_probability, rain_mm, temp_min, temp_max, rain_risk}.
  - Peluang hujan >= 70% -> rain_risk (sama dengan aturan RAIN_RISK Bolang).
  - Tanggal di luar 16 hari ke depan tidak dikirim ke Open-Meteo; bagian cuaca
    langsung "unavailable" dengan pesan yang jelas.

------------------------------------------------------------
4. KALAU LAYANAN LAIN MATI
------------------------------------------------------------
  - Timeout 5 detik, retry 1 kali untuk error jaringan atau 5xx.
  - POST /plans tidak diulang (supaya rencana tidak dobel) dan diberi waktu 45 detik,
    karena core Bebas menghitung urutan terbaik sebelum menjawab.
  - Respons GET di-cache 5 menit. Kalau layanan asal mati, data cache terakhir
    (maks 24 jam) tetap dipakai dengan "source": "cache", "stale": true.
  - Tanpa cache, bagian itu berstatus "unavailable" dengan pesan; bagian lain
    dan fitur utama Bebas tetap jalan. Aplikasi menampilkan keterangan, tidak crash.

------------------------------------------------------------
5. MENJALANKAN
------------------------------------------------------------
Lokal:
  cd integration-service
  python -m venv .venv && . .venv/bin/activate
  pip install -r requirements-dev.txt
  pytest                                  # 29 tes, tanpa internet
  uvicorn app.main:app --port 8100

Docker:
  docker build -t bebas-integration integration-service
  docker run -d --restart unless-stopped -p 8100:8100 bebas-integration

Deploy (di luar STB). Yang dipakai sekarang: Railway.
  a) Railway > New Project > Deploy from GitHub repo ini. Di Settings isi Root Directory
     "/integration-service" (Dockerfile terpakai otomatis), di Variables isi PORT=8100,
     lalu Settings > Networking > Generate Domain dengan port 8100.
     Hasil: https://tubeststxpawm-production.up.railway.app
  b) Cadangan saat demo, laptop: jalankan Docker di atas, lalu "cloudflared tunnel --url http://localhost:8100"
     untuk URL publik https://<acak>.trycloudflare.com (laptop harus tetap menyala).

Variabel opsional: BEBAS_URL, KKB_URL, BOLANG_URL, OPEN_METEO_URL, UPSTREAM_TIMEOUT_S (5),
PLAN_TIMEOUT_S (45), UPSTREAM_RETRIES (1), CACHE_TTL_S (300), STALE_MAX_S (86400), CORS_ORIGINS (*).

Aplikasi mobile membaca alamat layanan ini dari app.json (expo.extra.integrationUrl)
atau EXPO_PUBLIC_INTEGRATION_URL. Kalau kosong, fitur integrasi disembunyikan.
