// Kalender satu bulan (Senin di kiri). Tanggal di luar rentang min..max tidak bisa dipilih.
// `marked` = { 'YYYY-MM-DD': true } untuk titik merah (mis. ada acara budaya besar).
import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { monthCells } from '../lib/schedule';
import { colors, space } from '../lib/theme';

export const MONTH_NAMES = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
const WEEKDAYS = ['Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab', 'Min'];

const pad = (n) => String(n).padStart(2, '0');
export const isoOf = (y, m, d) => `${y}-${pad(m + 1)}-${pad(d)}`;

export default function MonthCalendar({ month, onMonthChange, value, onChange, min, max, marked = {} }) {
  const [y, m] = month; // m: 0-11
  const cells = monthCells(y, m);
  const minMonth = min.slice(0, 7);
  const maxMonth = max.slice(0, 7);
  const cur = `${y}-${pad(m + 1)}`;
  const canPrev = cur > minMonth;
  const canNext = cur < maxMonth;
  const shift = (n) => {
    const d = new Date(y, m + n, 1);
    onMonthChange([d.getFullYear(), d.getMonth()]);
  };

  return (
    <View>
      <View style={s.head}>
        <Pressable accessibilityLabel="Bulan sebelumnya" disabled={!canPrev} onPress={() => shift(-1)} style={[s.nav, !canPrev && { opacity: 0.3 }]}>
          <Ionicons name="chevron-back" size={20} color={colors.text} />
        </Pressable>
        <Text style={s.title}>{MONTH_NAMES[m]} {y}</Text>
        <Pressable accessibilityLabel="Bulan berikutnya" disabled={!canNext} onPress={() => shift(1)} style={[s.nav, !canNext && { opacity: 0.3 }]}>
          <Ionicons name="chevron-forward" size={20} color={colors.text} />
        </Pressable>
      </View>
      <View style={s.row}>
        {WEEKDAYS.map((w, i) => (
          <Text key={w} style={[s.weekday, i >= 5 && { color: colors.red }]}>{w}</Text>
        ))}
      </View>
      <View style={s.grid}>
        {cells.map((d, i) => {
          if (!d) return <View key={`e${i}`} style={s.cell} />;
          const iso = isoOf(y, m, d);
          const disabled = iso < min || iso > max;
          const on = iso === value;
          return (
            <Pressable key={iso} disabled={disabled} onPress={() => onChange(iso)} style={s.cell} accessibilityLabel={iso}>
              <View style={[s.day, on && s.dayOn]}>
                <Text style={[s.dayText, disabled && s.dayDisabled, i % 7 >= 5 && !on && !disabled && { color: colors.red }, on && { color: '#fff' }]}>{d}</Text>
              </View>
              <View style={[s.dot, marked[iso] && !disabled && { backgroundColor: colors.red }]} />
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: space(2) },
  nav: { width: 38, height: 38, borderRadius: 19, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  title: { fontSize: 17, fontWeight: '800', color: colors.text },
  row: { flexDirection: 'row' },
  weekday: { flex: 1, textAlign: 'center', fontSize: 13, fontWeight: '700', color: colors.muted, paddingVertical: space(1) },
  grid: { flexDirection: 'row', flexWrap: 'wrap' },
  cell: { width: `${100 / 7}%`, alignItems: 'center', paddingVertical: 3 },
  day: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center' },
  dayOn: { backgroundColor: colors.blue },
  dayText: { fontSize: 16, fontWeight: '600', color: colors.text },
  dayDisabled: { color: '#C3CCD6' },
  dot: { width: 6, height: 6, borderRadius: 3, marginTop: 2, backgroundColor: 'transparent' },
});
