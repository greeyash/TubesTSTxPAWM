import Constants from 'expo-constants';

// Alamat API diambil dari app.json (expo.extra.apiUrl). Untuk mencoba backend lokal,
// jalankan: EXPO_PUBLIC_API_URL=http://<ip-laptop>:8000/api npx expo start
export const API_URL =
  process.env.EXPO_PUBLIC_API_URL ||
  Constants.expoConfig?.extra?.apiUrl ||
  'https://bebas.stei.site/api';

export const REQUEST_TIMEOUT_MS = 10000;

// Layanan integrasi (Tugas 3): acara & kisah dari Kisah & Kalender Budaya, destinasi & cuaca dari Bolang.
// Kosong = fitur integrasi disembunyikan, aplikasi tetap jalan dengan data Bebas saja.
export const INTEGRATION_URL = (
  process.env.EXPO_PUBLIC_INTEGRATION_URL ||
  Constants.expoConfig?.extra?.integrationUrl ||
  ''
).replace(/\/$/, '');
