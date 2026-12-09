import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { InlineLoading } from '../../src/components/IntegrationCards';
import MonthCalendar from '../../src/components/MonthCalendar';
import OriginPicker, { POPULAR } from '../../src/components/OriginPicker';
import PlaceCard from '../../src/components/PlaceCard';
import { Button, Card, Chip, ErrorState, Loading, Sky, TopBar } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';
import { confirm, notify } from '../../src/lib/confirm';
import { todayISO } from '../../src/lib/format';
import { bebasClosedOn, dayName, destinationClosed, fullDate } from '../../src/lib/schedule';
import { colors, shadow, space } from '../../src/lib/theme';
import { useAsync } from '../../src/lib/useAsync';
import { validatePlan } from '../../src/lib/validation';
import * as Api from '../../src/services/ApiService';

// acara dengan pengunjung sebanyak ini atau lebih ditandai merah
const BIG_EVENT = 5000;
const TIMES = ['06:00', '07:00', '08:00', '09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00'];
const STYLES = [
  { key: 'lunch', label: 'Makan siang', icon: 'restaurant-outline' },
  { key: 'snack', label: 'Jajan sore', icon: 'ice-cream-outline' },
  { key: 'halal', label: 'Halal saja', icon: 'checkmark-circle-outline' },
];
const FILTERS = [
  { key: null, label: 'Semua' },
  { key: 'outdoor', label: 'Alam' },
  { key: 'landmark', label: 'Landmark' },
  { key: 'indoor', label: 'Indoor' },
  { key: 'kuliner', label: 'Kuliner' },
];
const MAX_DAYS_AHEAD = 180;

function firstWeekend() {
  for (let i = 0; i < 7; i++) {
    const iso = todayISO(i);
    if (['Sabtu', 'Minggu'].includes(dayName(iso))) return iso;
  }
  return todayISO(0);
}

// destinasi Bolang dalam bentuk yang dipahami PlaceCard
function destAsPlace(d) {
  const [open, close] = (d.opening_hours || '').split('-');
  return {
    id: d.destination_id, name: d.name, category: d.bebas_category || 'outdoor', photo: d.photo,
    address: 'Destinasi Bolang', open_time: open || null, close_time: close || null,
  };
}

function monthRange([y, m]) {
  const pad = (n) => String(n).padStart(2, '0');
  const last = new Date(y, m + 1, 0).getDate();
  return [`${y}-${pad(m + 1)}-01`, `${y}-${pad(m + 1)}-${pad(last)}`];
}

export default function RencanaBaruScreen() {
  const router = useRouter();
  const { token } = useAuth();
  const { placeId } = useLocalSearchParams();
  const withIntegration = Api.integrationEnabled();
  const minDate = todayISO(0);
  const maxDate = todayISO(MAX_DAYS_AHEAD);

  const start = firstWeekend();
  const [form, setForm] = useState({ title: '', date: start, startTime: '08:00', origin: POPULAR[0], lunch: true, snack: false, halal: false });
  // hari ini: jam yang sudah lewat tidak ditawarkan
  const now = new Date();
  const nowHHMM = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  const times = form.date === minDate ? TIMES.filter((t) => t > nowHHMM) : TIMES;
  useEffect(() => {
    if (times.length && !times.includes(form.startTime)) setForm((f) => ({ ...f, startTime: times[0] }));
  }, [form.date, times.length]);
  const [month, setMonth] = useState([Number(start.slice(0, 4)), Number(start.slice(5, 7)) - 1]);
  const [selected, setSelected] = useState(placeId ? [Number(placeId)] : []);
  const [selectedDest, setSelectedDest] = useState([]);
  const [filter, setFilter] = useState(null);
  const [placeQuery, setPlaceQuery] = useState('');
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));

  const places = useAsync(() => Api.getPlaces(), []);
  const destinations = useAsync(
    () => (withIntegration ? Api.getDestinations(form.date) : Promise.resolve(null)),
    [withIntegration, form.date],
  );
  // acara budaya besar di bulan yang sedang dilihat (Kisah & Kalender Budaya)
  const signals = useAsync(() => {
    if (!withIntegration) return Promise.resolve(null);
    const [from, to] = monthRange(month);
    return Api.getCrowdSignals(from < minDate ? minDate : from, to > maxDate ? maxDate : to);
  }, [withIntegration, month[0], month[1]]);

  const bigEvents = signals.data?.status === 'ok' ? signals.data.items : [];
  const marked = {};
  for (const e of bigEvents) {
    for (let d = new Date(`${e.start_date}T00:00:00`); d <= new Date(`${e.end_date}T00:00:00`); d.setDate(d.getDate() + 1)) {
      const pad = (n) => String(n).padStart(2, '0');
      marked[`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`] = true;
    }
  }
  const eventsToday = bigEvents.filter((e) => e.start_date <= form.date && e.end_date >= form.date);

  const placeList = places.data || [];
  const destList = destinations.data?.items || [];
  const placeById = Object.fromEntries(placeList.map((p) => [p.id, p]));
  const destById = Object.fromEntries(destList.map((d) => [d.destination_id, d]));
  const total = selected.length + selectedDest.length;

  function warnClosed(name) {
    notify('Tutup pada tanggal ini', `${name} tutup pada ${fullDate(form.date)}. Pilih tanggal lain kalau ingin ke sana.`);
  }

  function togglePlace(p) {
    if (selected.includes(p.id)) return setSelected((s) => s.filter((x) => x !== p.id));
    if (bebasClosedOn(p, form.date)) return warnClosed(p.name);
    setSelected((s) => [...s, p.id]);
  }

  function toggleDest(d) {
    if (selectedDest.includes(d.destination_id)) return setSelectedDest((s) => s.filter((x) => x !== d.destination_id));
    if (destinationClosed(d)) return warnClosed(d.name);
    setSelectedDest((s) => [...s, d.destination_id]);
  }

  async function submit() {
    let placeIds = selected;
    let destIds = selectedDest;
    const e = validatePlan({ date: form.date, startTime: form.startTime, placeIds: [...placeIds, ...destIds] });
    if (!times.length) e.startTime = 'Sudah terlalu sore untuk berangkat hari ini. Pilih tanggal lain.';
    setErrors(e);
    if (Object.keys(e).length) {
      notify('Belum bisa disusun', Object.values(e).join('\n'));
      return;
    }

    // tempat yang sudah dipilih lalu tanggalnya diganti ke hari tutup
    const closedPlaces = placeIds.filter((id) => bebasClosedOn(placeById[id], form.date));
    const closedDests = destIds.filter((id) => destinationClosed(destById[id]));
    if (closedPlaces.length || closedDests.length) {
      const names = [...closedPlaces.map((id) => placeById[id]?.name), ...closedDests.map((id) => destById[id]?.name)];
      const rest = total - names.length;
      if (!rest) {
        notify('Semua tempat tutup', `${names.join(', ')} tutup pada ${fullDate(form.date)}. Ganti tanggal atau pilih tempat lain.`);
        return;
      }
      const go = await confirm('Ada tempat yang tutup', `${names.join(', ')} tutup pada ${fullDate(form.date)}.\n\nLanjut tanpa tempat itu?`);
      if (!go) return;
      placeIds = placeIds.filter((id) => !closedPlaces.includes(id));
      destIds = destIds.filter((id) => !closedDests.includes(id));
      setSelected(placeIds);
      setSelectedDest(destIds);
    }

    setBusy(true);
    try {
      const plan = await Api.createPlan(token, {
        title: form.title.trim() || 'Jalan-jalan di Bandung',
        date: form.date,
        start_time: form.startTime,
        origin: { lat: form.origin.lat, lon: form.origin.lon },
        items: [...placeIds.map((id) => ({ place_id: id })), ...destIds.map((id) => ({ destination_id: id }))],
        options: { insert_lunch: form.lunch, insert_snack: form.snack, halal_only: form.halal },
        optimize: true,
      });
      const skipped = plan.integration?.skipped || [];
      if (skipped.length) notify('Sebagian destinasi dilewati', skipped.map((x) => `${x.name || x.destination_id}: ${x.reason}`).join('\n'));
      router.replace(`/rencana/${plan.id}`);
    } catch (err) {
      const msg = err.status >= 500
        ? `Server Bebas sedang bermasalah, bukan karena pilihanmu.\n\n${err.message}`
        : err.message;
      notify('Jadwal gagal dibuat', msg);
    } finally {
      setBusy(false);
    }
  }

  // tempat Bebas dan destinasi Bolang dalam satu daftar; yang tutup pada tanggal itu di bawah
  const rows = [
    ...placeList.map((p) => ({
      key: `p${p.id}`, place: p, category: p.category, closed: bebasClosedOn(p, form.date),
      on: selected.includes(p.id), toggle: () => togglePlace(p),
    })),
    ...destList.map((d) => ({
      key: d.destination_id, place: destAsPlace(d), category: d.bebas_category || 'outdoor', closed: destinationClosed(d),
      on: selectedDest.includes(d.destination_id), toggle: () => toggleDest(d),
    })),
  ]
    .filter((r) => !filter || r.category === filter)
    .filter((r) => !placeQuery.trim() || r.place.name.toLowerCase().includes(placeQuery.trim().toLowerCase()))
    .sort((a, b) => Number(a.closed) - Number(b.closed));

  return (
    <Sky>
      <TopBar title="Buat Rencana" />
      <ScrollView contentContainerStyle={{ paddingHorizontal: space(5), paddingBottom: space(10) }} keyboardShouldPersistTaps="handled">
        <Card style={s.titleCard}>
          <Ionicons name="map-outline" size={20} color={colors.blue} />
          <TextInput style={s.titleInput} placeholder="Nama rencana (boleh kosong)" placeholderTextColor={colors.muted} value={form.title} onChangeText={set('title')} />
        </Card>

        <Card style={{ marginTop: space(4) }}>
          <Text style={s.cardTitle}>Tanggal</Text>
          <View style={{ marginTop: space(3) }}>
            <MonthCalendar month={month} onMonthChange={setMonth} value={form.date} onChange={set('date')} min={minDate} max={maxDate} marked={marked} />
          </View>
          {Object.keys(marked).length ? (
            <View style={s.legendRow}>
              <View style={s.legendDot} />
              <Text style={s.legend}>Tanggal bertitik merah ada acara budaya besar</Text>
            </View>
          ) : null}
          <Text style={s.dateLabel}>{fullDate(form.date)}</Text>
          {eventsToday.length ? (
            <View style={[s.eventNote, !eventsToday.some((e) => e.expected_visitors >= BIG_EVENT) && s.eventNoteCalm]}>
              <Ionicons name="people" size={18} color={eventsToday.some((e) => e.expected_visitors >= BIG_EVENT) ? colors.red : colors.amber} />
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.eventNoteTitle}>Ada {eventsToday.length} acara budaya hari itu</Text>
                {eventsToday.map((ev) => (
                  <Text key={ev.event_id} style={s.eventNoteText} numberOfLines={1}>
                    • {ev.name} (~{ev.expected_visitors.toLocaleString('id-ID')} orang)
                  </Text>
                ))}
                <Text style={s.eventNoteHint}>Kalau tempat pilihanmu dekat lokasinya, peringatannya muncul di jadwal.</Text>
              </View>
            </View>
          ) : null}
          {errors.date ? <Text style={s.error}>{errors.date}</Text> : null}

          <Text style={[s.cardTitle, { marginTop: space(5) }]}>Jam berangkat</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: space(2), marginHorizontal: -space(4) }} contentContainerStyle={{ paddingHorizontal: space(4) }}>
            {times.map((t) => <Chip key={t} label={t} active={form.startTime === t} onPress={() => set('startTime')(t)} />)}
          </ScrollView>
          {!times.length ? <Text style={s.unavail}>Sudah terlalu sore untuk berangkat hari ini. Pilih tanggal lain.</Text> : null}
        </Card>

        <Card style={{ marginTop: space(4) }}>
          <Text style={s.cardTitle}>Berangkat dari</Text>
          <View style={{ marginTop: space(3) }}>
            <OriginPicker value={form.origin} onChange={set('origin')} places={placeList} />
          </View>
        </Card>

        <Card style={{ marginTop: space(4) }}>
          <Text style={s.cardTitle}>Gaya perjalanan</Text>
          <View style={s.styles}>
            {STYLES.map((st) => {
              const on = form[st.key];
              return (
                <Pressable key={st.key} onPress={() => set(st.key)(!on)} style={[s.styleTile, on && s.styleTileOn]}>
                  <View style={[s.styleIcon, on && { backgroundColor: colors.yellow }]}>
                    <Ionicons name={st.icon} size={22} color={colors.text} />
                  </View>
                  <Text style={s.styleText}>{st.label}</Text>
                </Pressable>
              );
            })}
          </View>
        </Card>

        <View style={s.pickHead}>
          <Text style={s.cardTitle}>Mau ke mana saja?</Text>
          <Text style={s.count}>{total} dipilih</Text>
        </View>
        {errors.places ? <Text style={s.error}>{errors.places}</Text> : null}
        <View style={s.search}>
          <Ionicons name="search" size={18} color={colors.muted} />
          <TextInput
            style={s.searchInput}
            placeholder="Cari nama tempat…"
            placeholderTextColor={colors.muted}
            value={placeQuery}
            onChangeText={setPlaceQuery}
          />
          {placeQuery ? (
            <Pressable onPress={() => setPlaceQuery('')} hitSlop={8} accessibilityLabel="Hapus pencarian">
              <Ionicons name="close-circle" size={18} color={colors.muted} />
            </Pressable>
          ) : null}
        </View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -space(5), marginBottom: space(2) }} contentContainerStyle={{ paddingHorizontal: space(5) }}>
          {FILTERS.map((f) => <Chip key={f.label} label={f.label} active={filter === f.key} onPress={() => setFilter(f.key)} />)}
        </ScrollView>
        {places.loading && !places.data ? (
          <View style={{ height: 160 }}><Loading text="Memuat tempat…" /></View>
        ) : places.error && !places.data ? (
          <View style={{ height: 240 }}><ErrorState error={places.error} onRetry={places.reload} /></View>
        ) : (
          rows.map((r) => (
            <PlaceCard
              key={r.key}
              place={r.place}
              selected={r.on}
              planDate
              closedLabel={r.closed ? `Tutup hari ${dayName(form.date)}` : null}
              onPress={r.toggle}
            />
          ))
        )}
        {!places.loading && !rows.length ? <Text style={s.unavail}>Tidak ada tempat yang cocok.</Text> : null}
        {withIntegration && destinations.loading && !destinations.data ? <InlineLoading text="Memuat destinasi Bolang…" /> : null}
        {withIntegration && destinations.error && !destinations.data ? (
          <Text style={s.unavail}>Destinasi dari Bolang sedang tidak bisa dimuat.</Text>
        ) : null}
      </ScrollView>
      <View style={[s.footer, shadow]}>
        <Button title={total ? `Susun jadwal (${total} tempat)` : 'Susun jadwal'} icon="sparkles-outline" onPress={submit} loading={busy} />
      </View>
    </Sky>
  );
}

const s = StyleSheet.create({
  titleCard: { flexDirection: 'row', alignItems: 'center', gap: space(3), paddingVertical: space(3) },
  titleInput: { flex: 1, fontSize: 16, color: colors.text, paddingVertical: space(1) },
  cardTitle: { fontSize: 17, fontWeight: '700', color: colors.text },
  dateLabel: { fontSize: 16, color: colors.text, fontWeight: '700', marginTop: space(3) },
  eventNote: { flexDirection: 'row', gap: space(2), backgroundColor: colors.redSoft, borderRadius: 14, padding: space(3), marginTop: space(2) },
  eventNoteCalm: { backgroundColor: colors.amberSoft },
  eventNoteTitle: { fontSize: 15, fontWeight: '700', color: colors.text },
  eventNoteText: { fontSize: 14, color: colors.text, lineHeight: 20 },
  eventNoteHint: { fontSize: 13, color: colors.muted, marginTop: 2 },
  legendRow: { flexDirection: 'row', alignItems: 'center', gap: space(2), marginTop: space(2) },
  legendDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.red },
  legend: { fontSize: 14, color: colors.muted },
  wrap: { flexDirection: 'row', flexWrap: 'wrap' },
  styles: { flexDirection: 'row', gap: space(3), marginTop: space(3) },
  styleTile: { flex: 1, alignItems: 'center', gap: space(2), padding: space(3), borderRadius: 18, borderWidth: 1.5, borderColor: colors.border },
  styleTileOn: { borderColor: colors.yellow, backgroundColor: '#FFFCF2' },
  styleIcon: { width: 46, height: 46, borderRadius: 16, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  styleText: { fontSize: 13, fontWeight: '600', color: colors.text, textAlign: 'center' },
  pickHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: space(6), marginBottom: space(2) },
  search: { flexDirection: 'row', alignItems: 'center', gap: space(2), backgroundColor: colors.card, borderRadius: 16, paddingHorizontal: space(3), marginBottom: space(3), ...shadow },
  searchInput: { flex: 1, fontSize: 16, color: colors.text, paddingVertical: space(3) },
  count: { fontSize: 14, color: colors.blue, fontWeight: '700' },
  error: { color: colors.red, fontSize: 14, marginTop: space(2) },
  unavail: { fontSize: 15, color: colors.muted, paddingVertical: space(2) },
  footer: { padding: space(4), paddingBottom: space(6), backgroundColor: colors.card, borderTopLeftRadius: 24, borderTopRightRadius: 24 },
});
