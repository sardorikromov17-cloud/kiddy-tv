"""Kontentni kanallardan avtomatik yangilash (serverda, fonda)."""
import asyncio
import logging

import config
from db import now

_running = {"on": False}


def all_lists(new_only=False):
    import seed_content as sc
    return sc.NEW_2 if new_only else sc.NEW_2 + sc.CHANNELS + sc.ISLAMIC


async def refresh(db, bot=None, lists=None, scale=1, reason="qo'lda"):
    """Fonda ishlaydi; bir vaqtda faqat bitta."""
    if _running["on"]:
        return False
    _running["on"] = True
    lines = []
    try:
        import seed_content as sc
        await db.set_setting("seed_last", f"{now():%Y-%m-%d %H:%M} — yangilanmoqda ({reason})...")
        total = await sc.run_seed(db, lists or all_lists(), log=lambda m: (lines.append(m), logging.info(m)),
                                  scale=scale)
        detail = "; ".join(l.replace("[OK] ", "") for l in lines if l.startswith("[OK]") and ": 0 ta" not in l)
        await db.set_setting("seed_last", f"{now():%Y-%m-%d %H:%M} — {total} ta yangi video ({reason})"
                                          + (f": {detail}" if detail else ""))
        if bot and total:
            for a in config.ADMIN_IDS:
                try:
                    await bot.send_message(a, f"🎬 Kiddy TV: kanallardan {total} ta yangi video qo'shildi ({reason}).")
                except Exception:
                    pass
        return total
    except Exception as e:
        logging.exception("Kontent yangilanmadi")
        await db.set_setting("seed_last", f"{now():%Y-%m-%d %H:%M} — xato: {e}")
    finally:
        _running["on"] = False


async def first_run(db, bot, version="2"):
    """Yangi kanallar to'plami serverda bir marta yuklanadi (deploydan keyin)."""
    if await db.setting("content_seed") == version:
        return
    await asyncio.sleep(20)
    await db.set_setting("content_seed", version)
    await refresh(db, bot, scale=2, reason="yangi kanallar to'plami")


def is_running():
    return _running["on"]
