"""Admin panel: ota-onalar bilan chat (bot va ilovadan kelgan xabarlar, matn va media javob)."""
import html
import logging
import mimetypes

from aiogram.types import BufferedInputFile
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response

from db import age_of, now

COMP_STARS = 200  # server ko'chirilganda yo'qolgan yulduzlar uchun, har oilaga bir marta
MAX_UPLOAD = 45 * 1024 * 1024  # Telegram bot 50 MB gacha yuboradi


def media_kind(content_type: str, filename: str) -> str:
    ct = (content_type or "").lower()
    if ct.startswith("image/") and not ct.endswith("gif"):
        return "photo"
    if ct.startswith("video/"):
        return "video"
    if ct in ("audio/ogg", "audio/opus") or filename.lower().endswith(".ogg"):
        return "voice"
    if ct.startswith("audio/"):
        return "audio"
    return "document"


def msg_out(m) -> dict:
    return {"id": m["id"], "sender": m["sender"], "text": m["text"] or "", "media": m["media"],
            "file_name": m["file_name"] or "", "via": m["via"], "staff": m["staff"] or "",
            "time": m["created_at"][:16].replace("T", " ")}


def register(app, db, bot, page, guard, flash, go, current):

    @app.get("/chat", response_class=HTMLResponse)
    async def chat_page(request: Request, p: int = 0, q: str = ""):
        if r := await guard(request, "chat"):
            return r
        convs = await db.chat_list(q.strip()[:40])
        thread, parent, kids = [], None, []
        if p:
            await db.chat_mark(p, "admin")
            thread = [msg_out(m) for m in await db.chat_thread(p)]
            parent = await db.get_parent(p)
            kids = [{"id": k["id"], "name": k["name"], "age": age_of(k["birth_date"], now().date()), "stars": k["stars"]}
                    for k in await db.all("SELECT * FROM children WHERE parent_id=?", p)]
        return await page(request, "chat.html", "chat", convs=convs, thread=thread, p=p, q=q, parent=parent,
                          kids=kids, bot_ok=bot is not None, comp=COMP_STARS)

    @app.get("/chat/poll")
    async def chat_poll(request: Request, p: int, after: int = 0):
        if await guard(request, "chat"):
            return JSONResponse({"ok": False}, status_code=403)
        msgs = [msg_out(m) for m in await db.chat_thread(p, after=after)]
        if msgs:
            await db.chat_mark(p, "admin")
        return {"ok": True, "msgs": msgs, "unread": await db.chat_unread_admin()}

    @app.post("/chat/send")
    async def chat_send(request: Request, token: str = Form(""), p: int = Form(...), text: str = Form(""),
                        file: UploadFile | None = File(None)):
        if r := await guard(request, "chat", token):
            return r
        text = text.strip()[:3500]
        has_file = file is not None and bool(file.filename)
        if not text and not has_file:
            flash(request, "Xabar yoki fayl kiriting.", "err")
            return go(f"/chat?p={p}")
        if bot is None:
            flash(request, "Bot ulanmagan — xabar yuborib bo'lmaydi.", "err")
            return go(f"/chat?p={p}")
        user = await current(request)
        staff = (user["full_name"] or user["username"]) if user else "admin"
        from handlers.support import extract, send_to_parent
        media = fid = fname = None
        try:
            if has_file:
                data = await file.read()
                if len(data) > MAX_UPLOAD:
                    flash(request, "Fayl 45 MB dan katta bo'lmasin.", "err")
                    return go(f"/chat?p={p}")
                fname = (file.filename or "fayl")[:120]
                media = media_kind(file.content_type, fname)
                sent = await send_to_parent(bot, p, text or None, media, BufferedInputFile(data, filename=fname), fname)
                _, media2, fid, _ = extract(sent)
                media = media2 or media
            else:
                await send_to_parent(bot, p, text, None, None)
        except Exception as e:
            logging.warning("Chat xabari yuborilmadi %s: %s", p, e)
            msg = str(e)
            if "blocked" in msg.lower() or "chat not found" in msg.lower():
                msg = "Foydalanuvchi botni to'xtatgan yoki o'chirib yuborgan."
            flash(request, f"Yuborilmadi: {msg}", "err")
            return go(f"/chat?p={p}")
        await db.chat_add(p, "admin", text or None, media, fid, fname, via="panel", staff=staff)
        await db.chat_mark(p, "admin")
        return go(f"/chat?p={p}#end")

    @app.post("/chat/comp")
    async def chat_comp(request: Request, token: str = Form(""), p: int = Form(...), child_id: int = Form(...)):
        if r := await guard(request, "families", token):
            return r
        c = await db.child(child_id)
        if not c or c["parent_id"] != p:
            flash(request, "Bola topilmadi.", "err")
            return go(f"/chat?p={p}")
        if not await db.give_compensation(p, child_id, COMP_STARS):
            flash(request, "Bu oilaga kompensatsiya avval berilgan.", "err")
            return go(f"/chat?p={p}")
        text = f"🎁 {c['name']} hisobiga {COMP_STARS} ⭐️ qo'shildi! Biz bilan qolganingiz uchun rahmat 💛"
        sent = False
        if bot is not None:
            try:
                from handlers.support import send_to_parent
                await send_to_parent(bot, p, html.escape(text, quote=False), None, None)
                await db.chat_add(p, "admin", text, None, None, None, via="panel", staff="Kiddy TV")
                sent = True
            except Exception as e:
                logging.warning("Kompensatsiya xabari yuborilmadi %s: %s", p, e)
        flash(request, f"{c['name']} hisobiga {COMP_STARS} yulduz qo'shildi"
                       + (", ota-onaga xabar bordi." if sent else ". Ota-onaga xabar yuborib bo'lmadi."))
        return go(f"/chat?p={p}#end")

    @app.get("/chat/file/{mid}")
    async def chat_file(request: Request, mid: int):
        if await guard(request, "chat"):
            return Response(status_code=403)
        m = await db.one("SELECT * FROM chat WHERE id=?", mid)
        if not m or not m["file_id"] or not bot:
            return Response(status_code=404)
        return await stream_file(bot, m)


async def stream_file(bot, m):
    try:
        f = await bot.get_file(m["file_id"])
        data = await bot.download_file(f.file_path)
    except Exception as e:
        logging.info("Chat fayli olinmadi: %s", e)
        return Response("Fayl juda katta yoki topilmadi (Telegram 20 MB dan kattasini bermaydi).", status_code=404)
    name = m["file_name"] or f.file_path.rsplit("/", 1)[-1]
    ct = mimetypes.guess_type(name)[0] or {"photo": "image/jpeg", "video": "video/mp4", "voice": "audio/ogg",
                                          "sticker": "image/webp", "video_note": "video/mp4"}.get(m["media"],
                                                                                                  "application/octet-stream")
    disp = "attachment" if m["media"] == "document" else "inline"
    safe = name.encode("ascii", "ignore").decode() or "fayl"
    return Response(data.read(), media_type=ct,
                    headers={"Cache-Control": "private, max-age=86400",
                             "Content-Disposition": f'{disp}; filename="{safe}"'})
