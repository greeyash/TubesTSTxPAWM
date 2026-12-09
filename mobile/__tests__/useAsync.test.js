import { act, renderHook, waitFor } from '@testing-library/react-native';
import { useAsync } from '../src/lib/useAsync';

test('jawaban lama yang datang belakangan tidak menimpa jawaban baru', async () => {
  const pending = {};
  const load = (day) => new Promise((resolve) => { pending[day] = resolve; });
  const { result, rerender } = await renderHook(({ day }) => useAsync(() => load(day), [day]), { initialProps: { day: 'sabtu' } });

  await rerender({ day: 'minggu' });
  await act(async () => { pending.minggu('data minggu'); });
  await act(async () => { pending.sabtu('data sabtu'); }); // jawaban lama datang terakhir

  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.data).toBe('data minggu');
});
