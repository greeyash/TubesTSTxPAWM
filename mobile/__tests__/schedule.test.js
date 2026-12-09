import { bebasClosedOn, dayName, dateRange, destinationClosed, fullDate, monthCells, shortDate, nextOpening, openStatusText } from '../src/lib/schedule';

describe('jadwal buka/tutup', () => {
  test('closed_days Bebas memakai 0 = Senin', () => {
    const museum = { closed_days: [0] }; // tutup Senin
    expect(dayName('2026-12-07')).toBe('Senin');
    expect(bebasClosedOn(museum, '2026-12-07')).toBe(true);
    expect(bebasClosedOn(museum, '2026-12-08')).toBe(false);
    expect(bebasClosedOn({ closed_days: [6] }, '2026-12-13')).toBe(true); // Minggu
    expect(bebasClosedOn({}, '2026-12-07')).toBe(false);
  });

  test('destinasi Bolang tutup hanya kalau open_on_date false', () => {
    expect(destinationClosed({ open_on_date: false })).toBe(true);
    expect(destinationClosed({ open_on_date: true })).toBe(false);
    expect(destinationClosed({})).toBe(false);
  });

  test('tanggal pendek', () => {
    expect(shortDate('2027-02-20')).toBe('Sab, 20 Feb 2027');
    expect(fullDate('2027-02-20')).toBe('Sabtu, 20 Feb 2027');
    expect(dateRange('2027-02-06', '2027-02-07')).toBe('6–7 Feb 2027');
    expect(dateRange('2027-01-30', '2027-02-02')).toBe('30 Jan 2027 – 2 Feb 2027');
    expect(dateRange('2026-01-01', '2026-12-31')).toBe('Sepanjang tahun');
  });
});

describe('kalender bulanan', () => {
  test('Desember 2026 mulai Selasa, Senin di kolom pertama', () => {
    const cells = monthCells(2026, 11);
    expect(cells.slice(0, 2)).toEqual([null, 1]);
    expect(cells.length % 7).toBe(0);
    expect(cells.filter(Boolean)).toHaveLength(31);
  });
});

describe('status buka saat ini', () => {
  const museum = { open_time: '08:00', close_time: '16:00', closed_days: [0], is_open_now: false };
  const senin = (h, m = 0) => new Date(2030, 0, 7, h, m); // 7 Jan 2030 = Senin

  it('24 jam', () => {
    expect(openStatusText({ open_time: '00:00', close_time: '23:59', is_open_now: true })).toBe('Buka 24 jam');
  });
  it('buka nanti hari ini', () => {
    expect(openStatusText({ ...museum, closed_days: [] }, senin(6))).toBe('Tutup · buka pukul 08:00');
  });
  it('sudah lewat jam tutup: buka besok', () => {
    expect(openStatusText({ ...museum, closed_days: [] }, senin(17))).toBe('Tutup · buka besok 08:00');
  });
  it('melewati hari libur (Senin tutup, cek Minggu malam)', () => {
    const minggu = new Date(2030, 0, 6, 20);
    expect(nextOpening(museum, minggu)).toBe('Selasa 08:00');
  });
});
