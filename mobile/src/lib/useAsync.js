import { useCallback, useEffect, useRef, useState } from 'react';

// Menjalankan fungsi async dan menyediakan status loading/error/data + reload.
export function useAsync(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const alive = useRef(true);
  const latest = useRef(0);

  const run = useCallback(async () => {
    // hanya jawaban dari permintaan terakhir yang dipakai: kalau tanggal diganti cepat,
    // jawaban lama yang datang belakangan tidak boleh menimpa yang baru
    const id = ++latest.current;
    const current = () => alive.current && id === latest.current;
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await fn();
      if (current()) setState({ data, error: null, loading: false });
    } catch (error) {
      if (current()) setState((s) => ({ ...s, error, loading: false }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    alive.current = true;
    run();
    return () => {
      alive.current = false;
    };
  }, [run]);

  return { ...state, reload: run };
}
