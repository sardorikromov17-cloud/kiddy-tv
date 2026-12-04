"""Har daqiqada tekshiradi: haftalik hisobot (yakshanba 19:00) va tug'ilgan kun tabrigi (09:00)."""
import asyncio
import logging

from aiogram import Bot

import config
from db import DB, age_of, now


async def weekly_reports(bot: Bot, db: DB):
    n = now()
    if n.weekday() != config.REPORT_WEEKDAY or n.hour < config.REPORT_HOUR:
        return
    week = n.strftime("%G-W%V")
    for p in await db.all("SELECT * FROM parents WHERE report_on=1"):
        if await db.one("SELECT 1 FROM report_sent WHERE parent_id=? AND week=?", p["tg_id"], week):
            continue
        parts = []
        for c in await db.children(p["tg_id"]):
            s = await db.week_stats(c["id"], n)
            h, m = divmod(s["minutes"], 60)
            t = f"{h} soat {m} daqiqa" if h else f"{m} daqiqa"
            line = (f"<b>{c['name']}</b>: {t} ko'rdi, {s['count']} ta kontent, {s['games']} ta o'yin, "
                    f"+{s['stars']} yulduz (jami {c['stars']}).")
            if s["top"]:
                line += f"\nEng ko'p ko'rgani: {s['top']}"
            parts.append(line)
        await db.run("INSERT OR IGNORE INTO report_sent VALUES (?,?)", p["tg_id"], week)
        if not parts:
            continue
        try:
            await bot.send_message(p["tg_id"], "<b>Haftalik hisobot · Kiddy TV</b>\n\n" + "\n\n".join(parts) +
                                   "\n\nO'chirish: Ota-ona nazorati → Haftalik hisobot.")
        except Exception as e:
            logging.warning("Hisobot yuborilmadi %s: %s", p["tg_id"], e)
        await asyncio.sleep(0.05)


async def birthdays(bot: Bot, db: DB):
    n = now()
    if n.hour < config.BIRTHDAY_HOUR:
        return
    md = n.strftime("%m-%d")
    for c in await db.all("SELECT * FROM children WHERE substr(birth_date,6,5)=?", md):
        if await db.one("SELECT 1 FROM birthday_sent WHERE child_id=? AND year=?", c["id"], n.year):
            continue
        await db.run("INSERT OR IGNORE INTO birthday_sent VALUES (?,?)", c["id"], n.year)
        pct = int(await db.setting("birthday_percent"))
        days = await db.setting("coupon_days")
        code = await db.make_coupon(c["parent_id"], c["id"], pct, 0, "birthday")
        age = age_of(c["birth_date"], n.date())
        try:
            await bot.send_message(
                c["parent_id"],
                f"<b>Tug'ilgan kuning muborak, {c['name']}!</b>\n\nBugun {age} yoshga to'lding! "
                f"Kiddy Toys'dan senga sovg'a kuponi:\n\n<code>{code}</code> — {pct}% chegirma, "
                f"{days} kun amal qiladi. Do'konda kassirga ko'rsating.")
        except Exception as e:
            logging.warning("Tabrik yuborilmadi %s: %s", c["parent_id"], e)


async def bday_ask(bot: Bot, db: DB):
    """Ertaga tug'ilgan kun: ota-onadan Instagram'da tabriklash uchun ruxsat so'raymiz (bir marta). 11:00 dan."""
    n = now()
    if n.hour < 11 or await db.setting("bday_ask") != "1" or not await db.main_insta():
        return
    from datetime import timedelta
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    tm = n + timedelta(days=1)
    for c in await db.all("SELECT * FROM children WHERE substr(birth_date,6,5)=?", tm.strftime("%m-%d")):
        if await db.one("SELECT 1 FROM bday_posts WHERE child_id=? AND year=?", c["id"], tm.year):
            continue
        await db.run("INSERT OR IGNORE INTO bday_posts (child_id, year, parent_id, created_at) VALUES (?,?,?,?)",
                     c["id"], tm.year, c["parent_id"], n.strftime("%Y-%m-%d %H:%M:%S"))
        age = age_of(c["birth_date"], tm.date())
        kb_ = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Ha, roziman", callback_data=f"bday:yes:{c['id']}"),
            InlineKeyboardButton(text="Yo'q, rahmat", callback_data=f"bday:no:{c['id']}")]])
        try:
            await bot.send_message(
                c["parent_id"],
                f"🎂 Ertaga {c['name']}ning tug'ilgan kuni ({age} yosh)!\n\nUni Instagram sahifamizda tabriklasak "
                "maylimi? Rozi bo'lsangiz, rasmini yuborasiz. Postda faqat ismi va yoshi yoziladi, "
                "familiya va manzil yozilmaydi.", reply_markup=kb_)
        except Exception as e:
            logging.warning("Tug'ilgan kun so'rovi yuborilmadi %s: %s", c["parent_id"], e)
        await asyncio.sleep(0.05)


async def reminders(bot: Bot, db: DB):
    """Kupon / sovg'a kodi muddati tugashidan oldin ota-onaga eslatma (bir marta). 10:00 dan keyin."""
    n = now()
    if n.hour < 10:
        return
    cps, gos = await db.due_reminders(n)
    info = await db.store_info()
    where = f"\n📍 {info['address']}" if info["address"] else ""
    for c in cps:
        await db.run("UPDATE coupons SET reminded=1 WHERE code=?", c["code"])
        try:
            await bot.send_message(c["parent_id"], f"⏰ <b>Kupon muddati tugayapti!</b>\n\n"
                                                   f"{c['child_name'] or 'Farzandingiz'} uchun <code>{c['code']}</code> — "
                                                   f"{c['percent']}% chegirma, {c['expires_at'][:10]} gacha amal qiladi. "
                                                   f"Kiddy Toys do'koniga keling!{where}")
        except Exception as e:
            logging.info("Eslatma yuborilmadi %s: %s", c["parent_id"], e)
        await asyncio.sleep(0.05)
    for o in gos:
        await db.run("UPDATE gift_orders SET reminded=1 WHERE code=?", o["code"])
        try:
            await bot.send_message(o["parent_id"], f"🎁 <b>Sovg'a sizni kutyapti!</b>\n\n"
                                                   f"{o['child_name'] or 'Farzandingiz'} yulduzlarga olgan «{o['title']}» "
                                                   f"sovg'asi do'konda. Kod: <code>{o['code']}</code>, "
                                                   f"{o['expires_at'][:10]} gacha olib keting.{where}")
        except Exception as e:
            logging.info("Eslatma yuborilmadi %s: %s", o["parent_id"], e)
        await asyncio.sleep(0.05)


async def weekly_content(bot: Bot, db: DB):
    """Har dushanba 05:00 dan keyin kanallardagi yangi qismlarni bir marta qo'shadi."""
    n = now()
    if n.weekday() != 0 or n.hour < 5:
        return
    key = f"{n:%Y-%m-%d}"
    if await db.setting("seed_week") == key:
        return
    await db.set_setting("seed_week", key)
    import content_jobs
    asyncio.create_task(content_jobs.refresh(db, bot, reason="haftalik yangilanish"))


async def run_scheduler(bot: Bot, db: DB):
    while True:
        try:
            await weekly_reports(bot, db)
            await birthdays(bot, db)
            await bday_ask(bot, db)
            await reminders(bot, db)
            await weekly_content(bot, db)
        except Exception:
            logging.exception("Scheduler xatosi")
        await asyncio.sleep(60)
