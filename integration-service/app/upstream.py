"""Klien HTTP ke layanan lain: timeout, satu kali retry, dan cache dengan cadangan data lama.

Setiap pemanggilan GET menghasilkan `Fetched(data, source, fetched_at)`:
- source "live"  : baru diambil dari layanan asal
- source "cache" : masih dalam masa cache (5 menit) atau layanan asal sedang gagal dan data lama dipakai
Kalau layanan asal gagal dan tidak ada cache, dilempar `Unavailable`.
"""
import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import httpx

from . import config


class Unavailable(Exception):
    """Layanan asal tidak bisa dihubungi dan tidak ada data cadangan."""

    def __init__(self, service: str, reason: str):
        super().__init__(f"{service}: {reason}")
        self.service = service
        self.reason = reason


class UpstreamError(Exception):
    """Layanan asal menjawab dengan error 4xx (permintaan kita yang salah atau ditolak)."""

    def __init__(self, service: str, status: int, body: Any):
        super().__init__(f"{service} HTTP {status}")
        self.service = service
        self.status = status
        self.body = body


@dataclass
class Fetched:
    data: Any
    source: str  # live | cache
    fetched_at: str
    stale: bool = False


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


class Upstream:
    """Satu layanan asal (Bebas, Kisah & Kalender Budaya, atau Bolang)."""

    def __init__(self, name: str, base_url: str, client: httpx.AsyncClient):
        self.name = name
        self.base_url = base_url
        self.client = client
        self._cache: Dict[Tuple[str, Tuple], Tuple[float, Any]] = {}

    def _key(self, path: str, params: Optional[Dict[str, Any]]) -> Tuple[str, Tuple]:
        items = tuple(sorted((k, str(v)) for k, v in (params or {}).items() if v is not None))
        return path, items

    async def _send(self, method: str, path: str, **kw) -> httpx.Response:
        last: Exception = RuntimeError("tidak ada percobaan")
        for attempt in range(config.RETRIES + 1):
            try:
                res = await self.client.request(method, f"{self.base_url}{path}", timeout=config.TIMEOUT_S, **kw)
                if res.status_code >= 500:
                    last = RuntimeError(f"HTTP {res.status_code}")
                else:
                    return res
            except httpx.TimeoutException:
                last = RuntimeError("timeout")
            except httpx.HTTPError as e:
                last = RuntimeError(type(e).__name__)
            if attempt < config.RETRIES:
                await asyncio.sleep(0.3)
        raise Unavailable(self.name, str(last))

    async def get(self, path: str, params: Optional[Dict[str, Any]] = None, *, cache: bool = True,
                  headers: Optional[Dict[str, str]] = None) -> Fetched:
        key = self._key(path, params)
        now = time.time()
        hit = self._cache.get(key) if cache else None
        if hit and now - hit[0] < config.CACHE_TTL_S:
            return Fetched(hit[1], "cache", _iso(hit[0]))
        try:
            res = await self._send("GET", path, params={k: v for k, v in (params or {}).items() if v is not None},
                                   headers=headers)
        except Unavailable:
            if hit and now - hit[0] < config.STALE_MAX_S:
                return Fetched(hit[1], "cache", _iso(hit[0]), stale=True)
            raise
        if res.status_code >= 400:
            raise UpstreamError(self.name, res.status_code, _body(res))
        data = _body(res)
        if cache:
            self._cache[key] = (now, data)
        return Fetched(data, "live", _iso(now))

    async def post(self, path: str, json: Any, headers: Optional[Dict[str, str]] = None) -> Any:
        """POST tidak di-cache dan tidak diulang kalau sudah sampai (hindari rencana dobel)."""
        try:
            res = await self.client.post(f"{self.base_url}{path}", json=json, headers=headers,
                                         timeout=config.PLAN_TIMEOUT_S)
        except httpx.TimeoutException:
            raise Unavailable(self.name, f"tidak menjawab dalam {int(config.PLAN_TIMEOUT_S)} detik")
        except httpx.HTTPError as e:
            raise Unavailable(self.name, type(e).__name__)
        if res.status_code >= 500:
            raise Unavailable(self.name, f"HTTP {res.status_code}")
        if res.status_code >= 400:
            raise UpstreamError(self.name, res.status_code, _body(res))
        return _body(res)

    async def ping(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            res = await self.client.get(f"{self.base_url}{path}", params=params, timeout=config.TIMEOUT_S)
            ok = res.status_code < 400
            detail = None if ok else f"HTTP {res.status_code}"
        except httpx.HTTPError as e:
            ok, detail = False, type(e).__name__
        out = {"ok": ok, "latency_ms": round((time.perf_counter() - start) * 1000)}
        if detail:
            out["detail"] = detail
        return out


def _body(res: httpx.Response) -> Any:
    try:
        return res.json()
    except ValueError:
        return {"message": res.text[:300]}
