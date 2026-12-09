// Titik berangkat: lokasi saya sekarang (GPS), cari tempat/alamat, atau pilih titik populer.
import { Ionicons } from '@expo/vector-icons';
import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { notify } from '../lib/confirm';
import { searchAddress } from '../lib/geocode';
import { colors, space } from '../lib/theme';
import { Chip } from './ui';

export const POPULAR = [
  { label: 'Braga', lat: -6.9175, lon: 107.6091 },
  { label: 'Stasiun Bandung', lat: -6.9147, lon: 107.6020 },
  { label: 'ITB Ganesha', lat: -6.8915, lon: 107.6107 },
  { label: 'Lembang', lat: -6.8117, lon: 107.6178 },
];

export async function currentPosition({ ask }) {
  const perm = ask ? await Location.requestForegroundPermissionsAsync() : await Location.getForegroundPermissionsAsync();
  if (perm.status !== 'granted') return null;
  const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
  return { label: 'Lokasi saya', detail: 'dari GPS ponsel', lat: pos.coords.latitude, lon: pos.coords.longitude, gps: true };
}

export default function OriginPicker({ value, onChange, places = [] }) {
  const [q, setQ] = useState('');
  const [results, setResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [locating, setLocating] = useState(false);
  const timer = useRef(null);
  const touched = useRef(false); // pengguna sudah memilih sendiri: GPS otomatis tidak boleh menimpa

  // kalau izin lokasi sudah pernah diberikan, langsung pakai posisi sekarang
  useEffect(() => {
    let alive = true;
    currentPosition({ ask: false }).then((o) => alive && o && !touched.current && onChange(o)).catch(() => {});
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    clearTimeout(timer.current);
    const text = q.trim();
    if (text.length < 3) { setResults([]); setSearching(false); return undefined; }
    const ctrl = new AbortController();
    setSearching(true);
    timer.current = setTimeout(async () => {
      const lower = text.toLowerCase();
      const local = places
        .filter((p) => p.name.toLowerCase().includes(lower))
        .slice(0, 3)
        .map((p) => ({ label: p.name, detail: p.address, lat: p.lat, lon: p.lon }));
      try {
        const found = await searchAddress(text, { signal: ctrl.signal });
        setResults([...local, ...found.filter((f) => !local.some((l) => l.label === f.label))]);
      } catch (e) {
        if (e.name !== 'AbortError') setResults(local);
      } finally {
        setSearching(false);
      }
    }, 400);
    return () => { clearTimeout(timer.current); ctrl.abort(); };
  }, [q, places]);

  async function useMyLocation() {
    touched.current = true;
    setLocating(true);
    try {
      const o = await currentPosition({ ask: true });
      if (!o) notify('Izin lokasi ditolak', 'Aktifkan izin lokasi untuk Expo Go / Xplore Bandung di pengaturan ponsel, atau cari lokasi secara manual.');
      else onChange(o);
    } catch (e) {
      notify('Lokasi tidak ditemukan', 'Pastikan GPS menyala lalu coba lagi.');
    } finally {
      setLocating(false);
    }
  }

  function pick(o) {
    touched.current = true;
    onChange(o);
    setQ('');
    setResults([]);
  }

  return (
    <View style={{ gap: space(3) }}>
      <View style={s.current}>
        <Ionicons name={value.gps ? 'navigate' : 'location'} size={22} color={colors.blue} />
        <View style={{ flex: 1 }}>
          <Text style={s.currentLabel} numberOfLines={1}>{value.label}</Text>
          {value.detail ? <Text style={s.detail} numberOfLines={1}>{value.detail}</Text> : null}
        </View>
      </View>

      <Pressable onPress={useMyLocation} style={s.gpsBtn} disabled={locating}>
        {locating ? <ActivityIndicator size="small" color={colors.blue} /> : <Ionicons name="locate" size={20} color={colors.blue} />}
        <Text style={s.gpsText}>Pakai lokasi saya sekarang</Text>
      </Pressable>

      <View style={s.search}>
        <Ionicons name="search" size={18} color={colors.muted} />
        <TextInput
          style={s.input}
          placeholder="Cari tempat atau alamat…"
          placeholderTextColor={colors.muted}
          value={q}
          onChangeText={setQ}
          returnKeyType="search"
        />
        {searching ? <ActivityIndicator size="small" color={colors.muted} /> : null}
      </View>
      {results.length ? (
        <View style={s.results}>
          {results.map((r, i) => (
            <Pressable key={`${r.label}-${i}`} onPress={() => pick(r)} style={[s.result, i > 0 && s.resultBorder]}>
              <Ionicons name="location-outline" size={18} color={colors.muted} />
              <View style={{ flex: 1 }}>
                <Text style={s.resultLabel} numberOfLines={1}>{r.label}</Text>
                {r.detail ? <Text style={s.detail} numberOfLines={1}>{r.detail}</Text> : null}
              </View>
            </Pressable>
          ))}
        </View>
      ) : q.trim().length >= 3 && !searching ? (
        <Text style={s.detail}>Tidak ketemu. Coba kata lain.</Text>
      ) : null}

      <View style={s.wrap}>
        {POPULAR.map((o) => <Chip key={o.label} label={o.label} active={!value.gps && value.label === o.label} onPress={() => pick(o)} />)}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  current: { flexDirection: 'row', alignItems: 'center', gap: space(3), backgroundColor: colors.blueSoft, borderRadius: 16, padding: space(3) },
  currentLabel: { fontSize: 16, fontWeight: '700', color: colors.text },
  detail: { fontSize: 14, color: colors.muted },
  gpsBtn: { flexDirection: 'row', alignItems: 'center', gap: space(2), alignSelf: 'flex-start', paddingVertical: space(1) },
  gpsText: { fontSize: 15, fontWeight: '700', color: colors.blue },
  search: { flexDirection: 'row', alignItems: 'center', gap: space(2), borderWidth: 1.5, borderColor: colors.border, borderRadius: 14, paddingHorizontal: space(3) },
  input: { flex: 1, fontSize: 16, color: colors.text, paddingVertical: space(3) },
  results: { borderWidth: 1, borderColor: colors.border, borderRadius: 14, overflow: 'hidden' },
  result: { flexDirection: 'row', alignItems: 'center', gap: space(3), padding: space(3) },
  resultBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  resultLabel: { fontSize: 15, fontWeight: '600', color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap' },
});
