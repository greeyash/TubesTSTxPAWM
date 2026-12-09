"""Pengaturan layanan integrasi. Semua bisa diganti lewat environment variable."""
import os

BEBAS_URL = os.getenv("BEBAS_URL", "https://bebas.stei.site/api").rstrip("/")
KKB_URL = os.getenv("KKB_URL", "https://ciciclaypot.stei.fun/api").rstrip("/")
BOLANG_URL = os.getenv("BOLANG_URL", "https://bertigasamatitut.stei.fun/api").rstrip("/")
OPEN_METEO_URL = os.getenv("OPEN_METEO_URL", "https://api.open-meteo.com/v1").rstrip("/")

# aturan bersama ekosistem: timeout 5 detik, retry 1 kali, cache minimal 5 menit
TIMEOUT_S = float(os.getenv("UPSTREAM_TIMEOUT_S", "5"))
RETRIES = int(os.getenv("UPSTREAM_RETRIES", "1"))
# membuat rencana di Bebas (STB) bisa lama karena menghitung rute dan urutan terbaik
PLAN_TIMEOUT_S = float(os.getenv("PLAN_TIMEOUT_S", "45"))
CACHE_TTL_S = int(os.getenv("CACHE_TTL_S", "300"))
# data cache yang sudah kedaluwarsa masih boleh dipakai selama ini saat layanan asal mati
STALE_MAX_S = int(os.getenv("STALE_MAX_S", "86400"))

USER_AGENT = "Bebas-Integration/1.0 (K02 Tourism)"
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
