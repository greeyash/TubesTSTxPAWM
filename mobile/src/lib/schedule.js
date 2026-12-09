// Aturan buka/tutup per tanggal, dipakai sebelum menyusun jadwal.
const DAY_NAMES = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];

function jsDay(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).getDay(); // 0 = Minggu
}

export const dayName = (iso) => DAY_NAMES[jsDay(iso)];

// Tempat Bebas: closed_days memakai 0 = Senin ... 6 = Minggu
export function bebasClosedOn(place, iso) {
  const py = (jsDay(iso) + 6) % 7;
  return (place?.closed_days || []).includes(py);
}

// Destinasi Bolang: open_on_date sudah dihitung layanan integrasi untuk tanggal yang diminta
export const destinationClosed = (dest) => dest?.open_on_date === false;

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
// "Sabtu, 20 Feb 2027"
export const fullDate = (iso) => `${dayName(iso)}, ${shortDate(iso).split(', ')[1]}`;

export function shortDate(iso) {
  if (!iso) return '';
  const [y, m, d] = iso.split('-').map(Number);
  return `${DAY_NAMES[jsDay(iso)].slice(0, 3)}, ${d} ${MONTHS[m - 1]}${y !== new Date().getFullYear() ? ` ${y}` : ''}`;
}

// Susunan sel untuk bulan (y, m): null = sel kosong sebelum tanggal 1
export function monthCells(y, m) {
  const first = new Date(y, m, 1).getDay(); // 0 = Minggu
  const lead = (first + 6) % 7; // geser supaya Senin di kolom pertama
  const days = new Date(y, m + 1, 0).getDate();
  const cells = Array(lead).fill(null);
  for (let d = 1; d <= days; d++) cells.push(d);
  while (cells.length % 7) cells.push(null);
  return cells;
}

// Rentang tanggal acara: "20 Feb 2027", "6–7 Feb 2027", atau "Sepanjang tahun"
export function dateRange(start, end) {
  if (!end || end === start) return shortDate(start);
  const days = (new Date(`${end}T00:00:00`) - new Date(`${start}T00:00:00`)) / 86400000;
  if (days >= 300) return 'Sepanjang tahun';
  const strip = (iso) => shortDate(iso).split(', ')[1]; // tanpa nama hari
  const [a, b] = [strip(start), strip(end)];
  const [ad, ...arest] = a.split(' ');
  const [bd, ...brest] = b.split(' ');
  return arest.join(' ') === brest.join(' ') ? `${ad}–${bd} ${brest.join(' ')}` : `${a} – ${b}`;
}

const toMin = (hhmm) => { const [h, m] = hhmm.split(':').map(Number); return h * 60 + m; };

export const isAllDay = (p) => p?.open_time === '00:00' && ['23:59', '24:00', '00:00'].includes(p?.close_time);

// Kapan tempat buka lagi: "pukul 09:00", "besok 09:00", "Rabu 09:00". closed_days: 0 = Senin.
export function nextOpening(place, now = new Date()) {
  if (!place?.open_time) return null;
  const today = (now.getDay() + 6) % 7;
  const closed = place.closed_days || [];
  if (!closed.includes(today) && now.getHours() * 60 + now.getMinutes() < toMin(place.open_time)) {
    return `pukul ${place.open_time}`;
  }
  for (let k = 1; k <= 7; k++) {
    const d = (today + k) % 7;
    if (!closed.includes(d)) return `${k === 1 ? 'besok' : DAY_NAMES[(d + 1) % 7]} ${place.open_time}`;
  }
  return null;
}

// Teks status untuk saat ini: "Buka 24 jam", "Buka · 08:00–16:00", "Tutup · buka besok 09:00"
export function openStatusText(place, now = new Date()) {
  if (!place?.open_time) return place?.is_open_now ? 'Buka' : 'Tutup';
  if (place.is_open_now) return isAllDay(place) ? 'Buka 24 jam' : `Buka · ${place.open_time}–${place.close_time}`;
  const next = nextOpening(place, now);
  return next ? `Tutup · buka ${next}` : 'Tutup';
}
