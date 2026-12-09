// Pemanggilan ke layanan integrasi (Kisah & Kalender Budaya + Bolang)
const json = (status, body) => ({ ok: status < 400, status, json: async () => body });

function loadApi(integrationUrl) {
  let api;
  jest.isolateModules(() => {
    if (integrationUrl === undefined) delete process.env.EXPO_PUBLIC_INTEGRATION_URL;
    else process.env.EXPO_PUBLIC_INTEGRATION_URL = integrationUrl;
    api = require('../src/services/ApiService');
  });
  return api;
}

beforeEach(() => {
  global.fetch = jest.fn();
});

afterAll(() => {
  delete process.env.EXPO_PUBLIC_INTEGRATION_URL;
});

test('tanpa alamat integrasi, fitur integrasi mati dan tidak memanggil jaringan', async () => {
  const Api = loadApi(undefined);
  expect(Api.integrationEnabled()).toBe(false);
  await expect(Api.getPlaceContext(1)).rejects.toMatchObject({ code: 'NO_INTEGRATION' });
  expect(fetch).not.toHaveBeenCalled();
});

test('konteks tempat diambil dari layanan integrasi', async () => {
  const Api = loadApi('https://integrasi.test/');
  fetch.mockResolvedValue(json(200, { weather: { status: 'ok' } }));
  await Api.getPlaceContext(7, '2027-02-20');
  expect(fetch.mock.calls[0][0]).toBe('https://integrasi.test/places/7/context?date=2027-02-20');
});

test('rencana dengan destinasi Bolang dikirim lewat layanan integrasi', async () => {
  const Api = loadApi('https://integrasi.test');
  fetch.mockResolvedValue(json(201, { id: 3 }));
  const plan = { date: '2027-02-20', origin: { lat: -6.9, lon: 107.6 }, items: [{ place_id: 1 }, { destination_id: 'bl_curug-dago' }] };
  await Api.createPlan('tok', plan);
  const [url, opts] = fetch.mock.calls[0];
  expect(url).toBe('https://integrasi.test/plans');
  expect(opts.headers.Authorization).toBe('Bearer tok');
  expect(JSON.parse(opts.body).items[1]).toEqual({ destination_id: 'bl_curug-dago' });
});

test('rencana tanpa destinasi Bolang tetap langsung ke Bebas', async () => {
  const Api = loadApi('https://integrasi.test');
  const { API_URL } = require('../src/lib/config');
  fetch.mockResolvedValue(json(201, { id: 4 }));
  await Api.createPlan('tok', { date: '2027-02-20', origin: { lat: 0, lon: 0 }, items: [{ place_id: 1 }] });
  expect(fetch.mock.calls[0][0]).toBe(`${API_URL}/plans`);
});

test('sinyal keramaian memakai rentang tanggal', async () => {
  const Api = loadApi('https://integrasi.test');
  fetch.mockResolvedValue(json(200, { status: 'ok', items: [] }));
  await Api.getCrowdSignals('2026-12-07', '2027-04-05');
  expect(fetch.mock.calls[0][0]).toBe('https://integrasi.test/crowd-signals?date=2026-12-07&until=2027-04-05');
});
