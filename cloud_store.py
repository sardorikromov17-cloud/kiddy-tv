"""Bulut (Render bepul) uchun bazani saqlash: SQLite fayl nusxasi Supabase Storage'da turadi.

Render bepul tarifida disk yo'q — har qayta ishga tushganda fayllar o'chadi. Shuning uchun:
- ishga tushganda oxirgi nusxa Supabase'dan yuklab olinadi (restore);
- ishlab turganda har 2 daqiqada, o'zgarish bo'lsa, nusxa Supabase'ga yuklanadi (snapshot);
- to'xtashda ham oxirgi marta yuklanadi.
Sozlamalar (.env): SUPABASE_URL, SUPABASE_SERVICE_KEY (yoki SUPABASE_KEY), SUPABASE_BUCKET (standart: kiddy-tv).
"""
import asyncio
import gzip
import logging
import os
import sqlite3
import tempfile

import httpx

from db import now

LATEST = "latest.db.gz"
_state = {"uploads_ok": True, "last_changes": None, "last_daily": None, "lock": None}


def _cfg():
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    bucket = os.getenv("SUPABASE_BUCKET", "kiddy-tv").strip() or "kiddy-tv"
    return url, key, bucket


def enabled() -> bool:
    url, key, _ = _cfg()
    return bool(url and key)


def _headers(key):
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def _lock():
    if _state["lock"] is None:
        _state["lock"] = asyncio.Lock()
    return _state["lock"]


async def restore(path: str) -> str:
    """Oxirgi nusxani path ga yozadi. Natija: 'ok' / 'missing' / 'error' / 'off'."""
    if not enabled():
        return "off"
    url, key, bucket = _cfg()
    for attempt in range(5):
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.get(f"{url}/storage/v1/object/{bucket}/{LATEST}", headers=_headers(key))
            if r.status_code in (400, 404) and ("not_found" in r.text.lower() or "not found" in r.text.lower()
                                               or r.status_code == 404):
                logging.info("Supabase'da baza nusxasi yo'q — yangi baza bilan boshlanadi")
                return "missing"
            r.raise_for_status()
            data = gzip.decompress(r.content)
            if not data.startswith(b"SQLite format 3"):
                raise ValueError("nusxa SQLite fayl emas")
            tmp = path + ".restore"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            logging.info("Baza Supabase'dan tiklandi (%s KB)", len(data) // 1024)
            return "ok"
        except Exception as e:
            logging.warning("Bazani Supabase'dan olib bo'lmadi (%s), urinish %s", e, attempt + 1)
            await asyncio.sleep(3 * (attempt + 1))
    # Tiklab bo'lmadi: bo'sh baza eski nusxani bosib ketmasin
    _state["uploads_ok"] = False
    logging.error("Baza tiklanmadi — Supabase'ga yuklash o'chirildi (eski nusxa saqlanib qoladi)")
    return "error"


def allow_uploads():
    _state["uploads_ok"] = True


async def dump(db) -> bytes:
    """Ishlab turgan bazaning izchil nusxasi (SQLite backup API)."""
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        target = sqlite3.connect(tmp, check_same_thread=False)
        try:
            await db.conn.backup(target)
        finally:
            target.close()
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


async def _upload(name: str, blob: bytes):
    url, key, bucket = _cfg()
    async with httpx.AsyncClient(timeout=120) as c:
        r = await c.post(f"{url}/storage/v1/object/{bucket}/{name}", content=blob,
                         headers={**_headers(key), "x-upsert": "true", "Content-Type": "application/gzip"})
    r.raise_for_status()


async def snapshot(db, force: bool = False) -> bool:
    if not enabled() or not _state["uploads_ok"] or db.conn is None:
        return False
    async with _lock():
        changes = db.conn.total_changes
        if not force and changes == _state["last_changes"]:
            return False
        try:
            blob = gzip.compress(await dump(db), 6)
            await _upload(LATEST, blob)
            day = now().strftime("%Y-%m-%d")
            if _state["last_daily"] != day:  # kunlik zaxira (eski kunlarga qaytish uchun)
                await _upload(f"daily/{day}.db.gz", blob)
                _state["last_daily"] = day
            _state["last_changes"] = changes
            logging.info("Baza nusxasi Supabase'ga yuklandi (%s KB)", len(blob) // 1024)
            return True
        except Exception as e:
            logging.warning("Baza nusxasi yuklanmadi: %s", e)
            return False


async def snapshot_loop(db, every: int = 120):
    if not enabled():
        logging.warning("SUPABASE_URL / SUPABASE_SERVICE_KEY yo'q — baza faqat shu serverda (qayta ishga tushsa o'chadi)")
        return
    while True:
        await asyncio.sleep(every)
        await snapshot(db)


async def keep_awake(url: str, start_hour: int = 7, end_hour: int = 23):
    """Render bepul xizmati 15 daqiqa so'rovsiz uxlaydi. Kunduzi o'zini o'zi uyg'oq tutadi,
    kechasi uxlaydi (Telegram xabari kelsa webhook orqali o'zi uyg'onadi)."""
    while True:
        await asyncio.sleep(600)
        h = now().hour
        if start_hour <= h < end_hour:
            try:
                async with httpx.AsyncClient(timeout=30) as c:
                    await c.get(url)
            except Exception as e:
                logging.info("Keep-alive so'rovi o'tmadi: %s", e)
