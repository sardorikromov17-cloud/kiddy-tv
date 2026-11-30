"""Chat: ota-onalar botga yozsa — admin panelga tushadi; admin Telegram'da javob (reply) qilsa ham yetib boradi.
Bu router eng oxirida ulanadi: boshqa handlerlar ushlamagan xabarlargina shu yerga keladi."""
import logging
import re
from datetime import datetime, timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import Message

import config
from db import DB, age_of, now

router = Router()
TAG_RE = re.compile(r"#c(\d{3,})")
_notif_map: dict[int, int] = {}  # admin xabari id -> ota-ona tg id (qayta ishga tushganda #c teg yordam beradi)


def extract(m: Message):
    """-> (text, media, file_id, file_name)"""
    text = m.text or m.caption
    if m.photo:
        return text, "photo", m.photo[-1].file_id, None
    for kind in ("video", "voice", "audio", "document", "animation", "video_note", "sticker"):
        obj = getattr(m, kind, None)
        if obj:
            return text, kind, obj.file_id, getattr(obj, "file_name", None)
    return text, None, None, None


async def send_to_parent(bot: Bot, parent_id: int, text: str | None, media: str | None, file_id_or_input,
                         file_name: str | None = None):
    """Admin javobini ota-onaga yuboradi. -> yuborilgan Message"""
    head = "💬 <b>Kiddy Toys:</b>"
    cap = f"{head} {text}" if text else head
    if not media:
        return await bot.send_message(parent_id, cap)
    name = {"photo": "send_photo", "video": "send_video", "voice": "send_voice", "audio": "send_audio",
            "animation": "send_animation"}.get(media)
    if name:
        return await getattr(bot, name)(parent_id, file_id_or_input, caption=cap)
    return await bot.send_document(parent_id, file_id_or_input, caption=cap)


async def notify_admins(bot: Bot, db: DB, parent_id: int, m: Message | None, text: str | None, via: str):
    if await db.setting("chat_notify") != "1":
        return
    p = await db.get_parent(parent_id)
    kids = await db.all("SELECT name, birth_date FROM children WHERE parent_id=?", parent_id)
    who = (p["full_name"] if p and p["full_name"] else str(parent_id))
    kid_s = ", ".join(f"{k['name']} ({age_of(k['birth_date'], now().date())} yosh)" for k in kids)
    head = f"💬 <b>{who}</b>{' · ' + kid_s if kid_s else ''} {'(ilovadan)' if via == 'app' else ''}\n#c{parent_id}"
    for admin in config.ADMIN_IDS:
        if admin == parent_id:
            continue
        try:
            sent = await bot.send_message(admin, f"{head}\n\n{text or ''}\n\n<i>Javob berish uchun shu xabarga "
                                                 f"«Javob berish» (reply) qiling yoki admin paneldagi Chat bo'limidan.</i>")
            _notif_map[sent.message_id] = parent_id
            if m is not None and (m.photo or m.video or m.voice or m.audio or m.document or m.animation
                                  or m.video_note or m.sticker):
                cp = await bot.copy_message(admin, m.chat.id, m.message_id)
                _notif_map[cp.message_id] = parent_id
        except Exception as e:
            logging.info("Admin %s ga chat xabari yuborilmadi: %s", admin, e)


@router.message(F.from_user.id.in_(config.ADMIN_IDS), F.reply_to_message)
async def admin_reply(message: Message, db: DB, bot: Bot):
    """Admin bildirishnomaga reply qildi -> ota-onaga."""
    r = message.reply_to_message
    pid = _notif_map.get(r.message_id)
    if not pid:
        mt = TAG_RE.search((r.text or r.caption or ""))
        pid = int(mt.group(1)) if mt else None
    if not pid:
        return await fallback(message, db, bot)
    text, media, fid, fname = extract(message)
    try:
        sent = await send_to_parent(bot, pid, text, media, fid, fname)
    except Exception as e:
        return await message.answer(f"Yuborilmadi: {e}")
    _, _, fid2, _ = extract(sent)
    await db.chat_add(pid, "admin", text, media, fid2 or fid, fname, via="tg",
                      staff=message.from_user.full_name)
    await db.chat_mark(pid, "admin")
    await message.answer("✅ Javob yuborildi.")


@router.message(Command("yozish"))
async def write_cmd(message: Message, db: DB):
    await db.ensure_parent(message.from_user.id, message.from_user.full_name)
    await message.answer("✍️ Savol, taklif yoki fikringizni shu yerga yozing (rasm, video, ovozli xabar ham bo'ladi). "
                         "Kiddy Toys xodimlari javob beradi.")


@router.message(StateFilter(None))
async def fallback(message: Message, db: DB, bot: Bot):
    """Hech qaysi tugma/buyruqqa to'g'ri kelmagan xabar = ota-onaning murojaati."""
    if message.text and message.text.startswith("/"):
        return await message.answer("Bunday buyruq yo'q. Bosh menyu: /start")
    text, media, fid, fname = extract(message)
    if not text and not media:
        return
    pid = message.from_user.id
    await db.ensure_parent(pid, message.from_user.full_name)
    prev = await db.one("SELECT created_at FROM chat WHERE parent_id=? AND sender='parent' ORDER BY id DESC LIMIT 1",
                        pid)
    await db.chat_add(pid, "parent", text, media, fid, fname, via="bot")
    if not prev or datetime.fromisoformat(prev["created_at"]) < now() - timedelta(hours=6):
        auto = await db.setting("chat_auto")
        if auto:
            await message.answer("✉️ " + auto)
    await notify_admins(bot, db, pid, message, text or f"[{media}]", "bot")
