// Cari alamat/tempat di sekitar Bandung lewat Photon (geocoder OpenStreetMap, tanpa API key).
const PHOTON = 'https://photon.komoot.io/api/';
const BANDUNG = { lat: -6.917, lon: 107.619 };
const BBOX = '107.35,-7.15,107.95,-6.70'; // Bandung Raya

// Toko, bengkel, dan kantor jarang dipakai sebagai titik berangkat; yang dicari biasanya
// jalan, kawasan, stasiun, hotel, kampus, atau tempat wisata.
const NOISE = new Set(['shop', 'craft', 'office', 'man_made', 'power', 'emergency']);
const useful = (f) => !NOISE.has(f.properties?.osm_key);

export function toOrigin(feature) {
  const p = feature.properties || {};
  const [lon, lat] = feature.geometry.coordinates;
  const area = [p.street, p.district || p.locality, p.city].filter(Boolean);
  return { label: p.name || area[0] || 'Lokasi', detail: area.join(', '), lat, lon };
}

export async function searchAddress(q, { signal } = {}) {
  const url = `${PHOTON}?q=${encodeURIComponent(q)}&lat=${BANDUNG.lat}&lon=${BANDUNG.lon}&bbox=${BBOX}&limit=10`;
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`Pencarian lokasi gagal (${res.status})`);
  const data = await res.json();
  return (data.features || []).filter(useful).slice(0, 5).map(toOrigin);
}
