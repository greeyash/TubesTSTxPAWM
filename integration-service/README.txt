LAYANAN INTEGRASI BEBAS · XPLORE BANDUNG
Tugas 3 TST, Kelompok Bebas (K02, Tourism)

URL layanan   : https://tubeststxpawm-production.up.railway.app
Dokumentasi   : https://tubeststxpawm-production.up.railway.app/docs
Health check  : https://tubeststxpawm-production.up.railway.app/health
Hosting       : Railway (di luar STB), dibangun dari Dockerfile di folder ini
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
  curl "https://tubeststxpawm-production.up.railway.app/places/16/context?date=2026-12-12"
  curl "https://tubeststxpawm-production.up.railway.app/crowd-signals?date=2027-02-01&until=2027-03-01"
  curl -X POST "https://tubeststxpawm-production.up.railway.app/plans" -H "Authorization: Bearer <JWT>" -H "Content-Type: application/json" \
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

Deploy (di luar STB):
  Dipakai sekarang: Railway (railway.com), paket trial/free tanpa kartu kredit.
    New Project > Deploy from GitHub repo > pilih repo ini
    Settings > Root Directory: integration-service  (dibangun dari Dockerfile)
    Settings > Networking > Generate Domain, port 8100
    Domain publik: https://tubeststxpawm-production.up.railway.app
    Setiap push ke branch main otomatis dideploy ulang.
  Cadangan: jalankan Docker di atas di laptop, lalu
    "cloudflared tunnel --url http://localhost:8100" untuk URL publik
    https://<acak>.trycloudflare.com (laptop harus tetap menyala, URL berubah tiap dijalankan).

Variabel opsional: BEBAS_URL, KKB_URL, BOLANG_URL, OPEN_METEO_URL, UPSTREAM_TIMEOUT_S (5),
PLAN_TIMEOUT_S (45), UPSTREAM_RETRIES (1), CACHE_TTL_S (300), STALE_MAX_S (86400), CORS_ORIGINS (*).

Aplikasi mobile membaca alamat layanan ini dari app.json (expo.extra.integrationUrl)
atau EXPO_PUBLIC_INTEGRATION_URL. Kalau kosong, fitur integrasi disembunyikan.

------------------------------------------------------------
6. KESEPAKATAN INTEGRASI
------------------------------------------------------------
Kesepakatan dibuat secara lisan saat pertemuan kelas pada 7 Desember 2026, lalu
dicatat tertulis di sini. Kesepakatan yang sama dicatat juga di README repositori
kelompok tersebut.

a) Kisah & Kalender Budaya (K01 cici claypot)
   Kontak         : Rafi Putra Nugraha, Illona Nasywa Hannum
   Base URL       : https://ciciclaypot.stei.fun/api
   Endpoint       : GET /api/events?lat&lon&radius_km&from&to
                    GET /api/events?from&to&min_attendance=500
                    GET /api/stories/nearby?lat&lon&radius_km
   Akses          : publik, tanpa API key
   Data dipakai   : nama, tanggal, lokasi, perkiraan pengunjung acara; judul dan lokasi kisah
   Pemakaian      : detail tempat, titik acara besar di kalender, peringatan di jadwal
   Aturan panggil : tidak ada batas khusus yang disepakati. Bebas membatasi diri:
                    timeout 5 detik, retry 1x, cache 5 menit per permintaan yang sama
   Disepakati     : 7 Desember 2026, secara lisan di kelas

b) Bolang - Jelajah Rute (K01 bertiga sama titut)
   Kontak         : Muthia Ariesta Anggraeni, Benedicta Sherin Chyntia Putri
   Base URL       : https://bertigasamatitut.stei.fun/api
   Endpoint       : GET /api/places?limit=100
   Akses          : publik, tanpa API key
   Data dipakai   : id, nama, koordinat, kategori, jam buka destinasi Katalog Mini
   Pemakaian      : destinasi "bl_<id>" yang bisa dipilih bersama tempat Bebas di rencana
   Aturan panggil : tidak ada batas khusus yang disepakati. Bebas membatasi diri:
                    timeout 5 detik, retry 1x, cache 5 menit per permintaan yang sama
   Disepakati     : 7 Desember 2026, secara lisan di kelas

c) Arah sebaliknya: kelompok lain yang memakai API Bebas
   Base URL       : https://bebas.stei.site/api  (Open Host Service di /api/public/*)
   Auth           : header X-API-Key, satu key per kelompok, bisa dicabut admin Bebas
   Pemakai        : Kisah & Kalender Budaya (K01 cici claypot) dan Bolang (K01 bertiga
                    sama titut), lewat endpoint data non-pribadi yang terbuka tanpa
                    API key (dibatasi 60 request/menit per IP di gateway). API key
                    tetap tersedia kalau dibutuhkan.
   Disepakati     : 7 Desember 2026, secara lisan di kelas

------------------------------------------------------------
7. BUKTI PEMANGGILAN
------------------------------------------------------------
Screenshot disimpan di folder docs/bukti/ di repositori ini.

  01-health.png          GET /health : keempat layanan asal "ok": true
  02-place-context.png   GET /places/16/context : cuaca + acara + kisah dari KKB dan Open-Meteo
  03-destinations.png    GET /destinations : destinasi Bolang dalam format Bebas (bl_<id>)
  04-crowd-signals.png   GET /crowd-signals : acara besar dari KKB
  05-railway-logs.png    log Railway yang mencatat request ke layanan ini
  06-aplikasi-*.png      layar aplikasi yang menampilkan data dari KKB dan Bolang
  07-fallback-bebas-mati.png
                         saat Bebas tidak bisa dihubungi: layanan tetap jalan dan
                         menjawab {"error":"UPSTREAM_UNAVAILABLE", ...} dengan pesan jelas,
                         sementara /destinations dan /crowd-signals tetap 200

Potongan log Railway (Deploy Logs, 9 Desember 2026, WIB):
  19:33:19  "GET /places/16/context?date=2026-12-12 HTTP/1.1" 503 Service Unavailable
  19:33:41  "GET /destinations HTTP/1.1" 200 OK
  19:33:59  "GET /crowd-signals?date=2026-12-10&until=2027-01-31 HTTP/1.1" 200 OK

Hasil /health setelah Bebas tersambung lagi (19:36 WIB): keempat layanan asal
"ok": true (Bebas 1588 ms, Kisah & Kalender Budaya 996 ms, Bolang 946 ms,
Open-Meteo 106 ms).