"""Bepul serverda disk doimiy emas: SQLite bazasini Supabase'da saqlab boramiz.

Ishga tushishda: Supabase'dagi oxirgi nusxa faylga yoziladi (restore).
Ishlab turganda: har 20 soniyada baza o'zgargan bo'lsa nusxasi yuboriladi (backup_loop).
Sozlama: SUPABASE_URL, SUPABASE_KEY (anon), BACKUP_TOKEN. Bo'lmasa — hech narsa qilmaydi.
"""
import asyncio
import base64
import gzip
import hashlib
import logging
import os
import sqlite3
import tempfile
from datetime import datetime

import httpx

URL = os.getenv("SUPABASE_URL", "").rstrip("/")
KEY = os.getenv("SUPABASE_KEY", "")
TOKEN = os.getenv("BACKUP_TOKEN", "")
INTERVAL = int(os.getenv("BACKUP_INTERVAL", "20"))

_last_hash = None


def enabled() -> bool:
    return bool(URL and KEY and TOKEN)


async def _rpc(name: str, body: dict, timeout=60):
    async with httpx.AsyncClient(timeout=timeout) as c:
        r = await c.post(f"{URL}/rest/v1/rpc/{name}", json=body,
                         headers={"apikey": KEY, "Authorization": f"Bearer {KEY}"})
        r.raise_for_status()
        return r.json()


async def restore(path: str) -> bool:
    """Supabase'dagi oxirgi nusxani `path` ga yozadi. Nusxa yo'q bo'lsa False."""
    global _last_hash
    if not enabled():
        return False
    for attempt in range(5):
        try:
            data = await _rpc("kiddytv_backup_get", {"token": TOKEN})
            break
        except Exception as e:
            logging.warning("Baza nusxasini olib bo'lmadi (%s), qayta urinish...", e)
            await asyncio.sleep(3 * (attempt + 1))
    else:
        # Nusxani ololmasak bo'sh baza bilan ishga tushmaymiz: aks holda eski ma'lumot ustiga yoziladi
        raise RuntimeError("Supabase'dan baza nusxasini olib bo'lmadi")
    if not data:
        logging.info("Supabase'da baza nusxasi hali yo'q — yangi baza")
        return False
    raw = gzip.decompress(base64.b64decode(data))
    tmp = path + ".restore"
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, path)
    _last_hash = hashlib.sha256(raw).hexdigest()
    logging.info("Baza Supabase'dan tiklandi: %s KB", len(raw) // 1024)
    return True


def _snapshot(path: str) -> bytes:
    """Ochiq bazaning izchil nusxasi (sqlite backup API)."""
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        src = sqlite3.connect(path)
        dst = sqlite3.connect(tmp)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        os.unlink(tmp)


async def backup_now(path: str, force=False) -> bool:
    global _last_hash
    if not enabled() or not os.path.exists(path):
        return False
    raw = await asyncio.to_thread(_snapshot, path)
    h = hashlib.sha256(raw).hexdigest()
    if h == _last_hash and not force:
        return False
    payload = base64.b64encode(gzip.compress(raw, 6)).decode()
    await _rpc("kiddytv_backup_put", {"token": TOKEN, "payload": payload,
                                      "day": datetime.utcnow().strftime("%Y-%m-%d")})
    _last_hash = h
    return True


async def backup_loop(path: str):
    while True:
        await asyncio.sleep(INTERVAL)
        try:
            await backup_now(path)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.warning("Baza nusxasi saqlanmadi: %s", e)
