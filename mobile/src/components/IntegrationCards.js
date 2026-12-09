// Kartu untuk data dari kelompok lain lewat layanan integrasi.
// Setiap bagian bisa berstatus "unavailable"; kartu lalu menampilkan keterangan, bukan error.
import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { dateRange, shortDate } from '../lib/schedule';
import { colors, space } from '../lib/theme';
import { Card } from './ui';

const IMPACT = {
  tinggi: { label: 'Dampak tinggi', fg: colors.red, bg: colors.redSoft },
  sedang: { label: 'Dampak sedang', fg: colors.amber, bg: colors.amberSoft },
  rendah: { label: 'Dampak rendah', fg: colors.blue, bg: colors.blueSoft },
  kecil: { label: 'Acara kecil', fg: colors.muted, bg: colors.bg },
};

export function SourceNote({ section }) {
  if (!section) return null;
  return <Text style={s.source}>Sumber: {section.provider}{section.stale ? ' · data lama, layanannya sedang gangguan' : ''}</Text>;
}

function Unavailable({ section }) {
  return (
    <View style={s.unavail}>
      <Ionicons name="cloud-offline-outline" size={16} color={colors.muted} />
      <Text style={s.unavailText}>{section.message || 'Data sedang tidak tersedia.'}</Text>
    </View>
  );
}

function Header({ icon, title }) {
  return (
    <View style={s.header}>
      <Ionicons name={icon} size={18} color={colors.blue} />
      <Text style={s.title}>{title}</Text>
    </View>
  );
}

export function WeatherCard({ section, compact }) {
  if (!section) return null;
  if (section.status !== 'ok') {
    return compact ? null : (
      <Card style={s.card}><Header icon="partly-sunny-outline" title="Cuaca" /><Unavailable section={section} /><SourceNote section={section} /></Card>
    );
  }
  const w = section.data;
  const temp = w.temp_min != null ? `${Math.round(w.temp_min)}–${Math.round(w.temp_max)}°C` : null;
  return (
    <Card style={[s.card, w.rain_risk && { backgroundColor: colors.amberSoft }]}>
      <Header icon={w.rain_risk ? 'rainy-outline' : 'partly-sunny-outline'} title={w.date ? `Cuaca ${shortDate(w.date)}` : 'Cuaca'} />
      <View style={s.weatherRow}>
        <Text style={s.big}>Hujan {w.rain_probability ?? '-'}%</Text>
        {temp ? <Text style={s.temp}>{temp}</Text> : null}
      </View>
      {w.rain_risk ? <Text style={s.warn}>Kemungkinan hujan. Bawa payung.</Text> : null}
      <SourceNote section={section} />
    </Card>
  );
}

export function EventsCard({ section }) {
  if (!section) return null;
  return (
    <Card style={s.card}>
      <Header icon="calendar-outline" title="Acara budaya di sekitar" />
      {section.status !== 'ok' ? (
        <Unavailable section={section} />
      ) : section.items.length === 0 ? (
        <Text style={s.body}>Belum ada acara di dekat sini dalam 3 bulan ke depan.</Text>
      ) : (
        section.items.slice(0, 3).map((e) => {
          const imp = IMPACT[e.crowd_impact] || IMPACT.kecil;
          return (
            <View key={`${e.id}-${e.start_date}`} style={s.row}>
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={s.itemTitle} numberOfLines={2}>{e.name}</Text>
                <Text style={s.meta}>{dateRange(e.start_date, e.end_date)} · {e.distance_km} km</Text>
              </View>
              {e.crowd_impact !== 'kecil' ? (
                <View style={[s.badge, { backgroundColor: imp.bg }]}>
                  <Text style={[s.badgeText, { color: imp.fg }]}>{imp.label.replace('Dampak ', 'Ramai ')}</Text>
                </View>
              ) : null}
            </View>
          );
        })
      )}
      <SourceNote section={section} />
    </Card>
  );
}

function StoryItem({ story, first }) {
  const [open, setOpen] = useState(false);
  const long = (story.summary || '').length > 120;
  return (
    <View style={[s.story, !first && s.storyBorder]}>
      <Text style={s.itemTitle}>{story.title}</Text>
      <Text style={s.body} numberOfLines={long && !open ? 3 : undefined}>{story.summary}</Text>
      {long ? (
        <Pressable onPress={() => setOpen((v) => !v)} hitSlop={8}>
          <Text style={s.more}>{open ? 'Tutup' : 'Baca selengkapnya'}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export function StoriesCard({ section }) {
  if (!section) return null;
  if (section.status === 'ok' && section.items.length === 0) return null;
  return (
    <Card style={s.card}>
      <Header icon="book-outline" title="Kisah di sekitar" />
      {section.status !== 'ok' ? (
        <Unavailable section={section} />
      ) : (
        section.items.slice(0, 3).map((st, i) => <StoryItem key={st.id} story={st} first={i === 0} />)
      )}
      <SourceNote section={section} />
    </Card>
  );
}

export function CrowdAlerts({ section }) {
  if (!section || section.status !== 'ok' || !section.alerts?.length) return null;
  return (
    <View style={[s.alert, { flexDirection: 'column', gap: space(2) }]}>
      {section.alerts.map((a) => (
        <View key={`${a.item_id}-${a.event_id}`} style={{ flexDirection: 'row', gap: space(2) }}>
          <Ionicons name="people-outline" size={18} color={colors.red} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.alertText}>{a.message}</Text>
            <Text style={s.muted}>
              Perjalanan ke sana bisa {Math.round(a.travel_minutes)} → {Math.round(a.travel_minutes_adjusted)} menit
            </Text>
          </View>
        </View>
      ))}
      <SourceNote section={section} />
    </View>
  );
}

export function InlineLoading({ text }) {
  return (
    <View style={s.loading}>
      <ActivityIndicator size="small" color={colors.blue} />
      <Text style={s.muted}>{text}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: space(2.5) },
  header: { flexDirection: 'row', alignItems: 'center', gap: space(2) },
  title: { fontSize: 18, fontWeight: '700', color: colors.text },
  weatherRow: { flexDirection: 'row', alignItems: 'baseline', gap: space(3) },
  big: { fontSize: 24, fontWeight: '800', color: colors.text },
  temp: { fontSize: 18, fontWeight: '600', color: colors.muted },
  muted: { fontSize: 14, color: colors.muted, lineHeight: 20 },
  meta: { fontSize: 14, color: colors.muted },
  body: { fontSize: 15, color: colors.text, lineHeight: 22 },
  warn: { fontSize: 15, color: colors.amber, fontWeight: '700' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space(3), paddingVertical: space(1.5) },
  itemTitle: { fontSize: 16, fontWeight: '700', color: colors.text },
  story: { gap: space(1.5), paddingVertical: space(3) },
  storyBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  more: { fontSize: 15, fontWeight: '700', color: colors.blue },
  badge: { borderRadius: 999, paddingHorizontal: space(3), paddingVertical: space(1) },
  badgeText: { fontSize: 13, fontWeight: '700' },
  source: { fontSize: 12, color: colors.muted, marginTop: space(1) },
  unavail: { flexDirection: 'row', alignItems: 'center', gap: space(2) },
  unavailText: { flex: 1, fontSize: 15, color: colors.muted },
  alert: { flexDirection: 'row', gap: space(2), backgroundColor: colors.redSoft, borderRadius: 16, padding: space(3) },
  alertText: { fontSize: 15, color: colors.text, lineHeight: 21 },
  loading: { flexDirection: 'row', alignItems: 'center', gap: space(2), padding: space(2) },
});
