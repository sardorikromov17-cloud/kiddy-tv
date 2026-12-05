"""Admin panel: sovg'alar katalogi, kassada sovg'a kodi, banner, video savollari, yangi qism xabari."""
import asyncio
import html as _h
import logging
import os
import re
import tempfile

from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

import config
from db import now

URL_RE = re.compile(r"^https://\S+$")


def register(app, db, bot, page, guard, flash, go):
    pub_tpl = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates"))

    async def save_image(file: UploadFile | None, url: str) -> str | None:
        """Rasm: yuklangan fayl Telegram'ga saqlanadi (file_id) yoki https havola."""
        if file is not None and file.filename:
            if not (file.content_type or "").startswith("image/"):
                raise ValueError("Rasm fayl yuklang (jpg, png).")
            if bot is None:
                raise ValueError("Rasm yuklash uchun bot kerak. Rasm havolasini kiriting.")
            storage = int(os.getenv("STORAGE_CHAT_ID") or next(iter(config.ADMIN_IDS), 0))
            data = await file.read()
            if len(data) > 8 * 1024 * 1024:
                raise ValueError("Rasm 8 MB dan kichik bo'lsin.")
            with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
                tmp.write(data)
            try:
                m = await bot.send_photo(storage, FSInputFile(tmp.name), caption="Kiddy TV rasm")
                return m.photo[-1].file_id
            except Exception as e:
                raise ValueError(f"Rasmni saqlab bo'lmadi: {e}")
            finally:
                os.unlink(tmp.name)
        url = (url or "").strip()
        if url:
            if not URL_RE.match(url):
                raise ValueError("Rasm havolasi https:// bilan boshlansin.")
            return url
        return None

    # ---------- sovg'alar ----------
    @app.get("/gifts", response_class=HTMLResponse)
    async def gifts_page(request: Request, check: str = ""):
        if r := await guard(request, "gifts"):
            return r
        found = None
        if check:
            found = await db.one("SELECT o.*, g.title, ch.name child_name FROM gift_orders o JOIN gifts g ON "
                                 "g.id=o.gift_id LEFT JOIN children ch ON ch.id=o.child_id WHERE o.code=?",
                                 check.strip().upper())
        return await page(request, "gifts.html", "gifts", gifts=await db.gifts_list(only_active=False),
                          orders=await db.gift_orders(limit=60), check=check, found=found,
                          now_s=now().strftime("%Y-%m-%d %H:%M:%S"))

    @app.post("/gifts/add")
    async def gift_add(request: Request, token: str = Form(""), title: str = Form(...), stars: int = Form(...),
                       note: str = Form(""), stock: str = Form(""), image_url: str = Form(""),
                       image: UploadFile | None = File(None)):
        if r := await guard(request, "settings", token):
            return r
        title = title.strip()[:60]
        if not title or not (1 <= stars <= 100000):
            flash(request, "Nomi va yulduz narxini kiriting.", "err")
            return go("/gifts")
        try:
            img = await save_image(image, image_url)
        except ValueError as e:
            flash(request, str(e), "err")
            return go("/gifts")
        st = int(stock) if stock.strip().isdigit() else None
        await db.add_gift(title, stars, note.strip()[:120], img, st)
        flash(request, f"Sovg'a qo'shildi: {title} — {stars} yulduz. Ilovada darhol ko'rinadi.")
        return go("/gifts")

    @app.post("/gifts/{gid}/edit")
    async def gift_edit(request: Request, gid: int, token: str = Form(""), stars: int = Form(...),
                        stock: str = Form(""), active: int = Form(0)):
        if r := await guard(request, "settings", token):
            return r
        st = int(stock) if stock.strip().isdigit() else None
        await db.run("UPDATE gifts SET stars=?, stock=?, active=? WHERE id=?", max(1, stars), st,
                     1 if active else 0, gid)
        flash(request, "Saqlandi.")
        return go("/gifts")

    @app.post("/gifts/issue")
    async def gift_issue(request: Request, token: str = Form(""), code: str = Form(...)):
        if r := await guard(request, "gifts", token):
            return r
        sid = request.session.get("staff_id")
        who = await db.one("SELECT username, full_name FROM staff WHERE id=?", sid) if sid else None
        state, o = await db.issue_gift(code, (who["full_name"] or who["username"]) if who else "kassa")
        msg = {"ok": f"Berildi: {o['title'] if o else ''} ({code.upper()}).",
               "used": "Bu sovg'a allaqachon berilgan.", "expired": "Kod muddati o'tgan.",
               "none": "Bunday kod yo'q."}[state]
        flash(request, msg, "ok" if state == "ok" else "err")
        if state == "ok" and bot and o:
            try:
                await bot.send_message(o["parent_id"], f"🎁 «{o['title']}» sovg'asi topshirildi. Rahmat!")
            except Exception:
                pass
        return go("/gifts")

    # ---------- ijtimoiy tarmoqlar: sahifalar, postlar, maxfiy so'z, konkurs ----------
    IG_RE = re.compile(r"instagram\.com/(?:[A-Za-z0-9_.]+/)?(p|reel|reels|tv)/([A-Za-z0-9_-]+)")
    NETS = {"instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube", "facebook": "Facebook",
            "telegram": "Telegram kanal"}

    async def notify(uid, text):
        if not bot:
            return False
        try:
            await bot.send_message(uid, text)
            return True
        except Exception as e:
            logging.warning("Xabar yuborilmadi %s: %s", uid, e)
            return False

    async def weekly_text():
        """Haftalik «Kiddy TV'da bu hafta» Reels uchun tayyor matn."""
        since = (now() - __import__("datetime").timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        new_n = (await db.one("SELECT COUNT(*) c FROM content WHERE created_at>=?", since))["c"]
        top = await db.all("SELECT c.title, COUNT(*) n FROM views v JOIN content c ON c.id=v.content_id "
                           "WHERE v.created_at>=? GROUP BY c.id ORDER BY n DESC LIMIT 3", since)
        q = (await db.one("SELECT COUNT(*) c FROM quiz_done WHERE ok=1 AND created_at>=?", since))["c"]
        art = (await db.one("SELECT COUNT(*) c FROM contest WHERE created_at>=?", since))["c"]
        fam = (await db.one("SELECT COUNT(*) c FROM parents WHERE created_at>=?", since))["c"]
        st = await db.settings()
        lines = ["🎬 Kiddy TV'da bu hafta!", ""]
        if new_n:
            lines.append(f"✨ {new_n} ta yangi multfilm va video qo'shildi")
        if top:
            lines.append("🏆 Eng ko'p ko'rilganlar: " + ", ".join(f"«{t['title'][:40]}»" for t in top))
        if q:
            lines.append(f"🧠 Bolalar {q} ta savolga to'g'ri javob berdi")
        if art:
            lines.append(f"🎨 Tanlovga {art} ta rasm keldi. Mavzu: «{st['contest_title']}»")
        if fam:
            lines.append(f"👨‍👩‍👧 {fam} ta yangi oila qo'shildi")
        lines += ["", "🔑 Maxfiy so'z: [shu Reelsda aytiladigan so'z]", "",
                  "Bepul, reklamasiz — Telegram'da @kiddytvbot", "Yulduzlarni Kiddy Toys do'konida sovg'aga almashtiring!"]
        return "\n".join(lines)

    bot_user = {"u": ""}

    async def bot_username():
        if not bot_user["u"] and bot:
            try:
                bot_user["u"] = (await bot.me()).username
            except Exception:
                pass
        return bot_user["u"] or "kiddytvbot"

    @app.get("/social", response_class=HTMLResponse)
    async def social_page(request: Request):
        if r := await guard(request, "social"):
            return r
        accs = await db.social_accounts(only_active=False)
        gives = [dict(g) | {"tickets": await db.giveaway_total_tickets(g["id"])} for g in await db.giveaways()]
        bdays = await db.all("SELECT b.*, c.name, c.birth_date FROM bday_posts b JOIN children c ON c.id=b.child_id "
                             "WHERE b.status IN ('photo','done') ORDER BY b.created_at DESC LIMIT 20")
        top = [t for t in await db.week_top() if t["w"] > 0]
        shared = await db.all("SELECT s.id, s.created_at, p.full_name, (SELECT name FROM children c WHERE "
                              "c.parent_id=s.parent_id ORDER BY c.id LIMIT 1) child FROM stories s "
                              "LEFT JOIN parents p ON p.tg_id=s.parent_id ORDER BY s.id DESC LIMIT 40")
        return await page(request, "social.html", "social", rows=await db.insta_posts(only_active=False),
                          accs=accs, acc_names={a["id"]: a["handle"] for a in accs}, nets=NETS,
                          acc_stats=await db.account_stats(), st=await db.settings(), stats=await db.social_stats(),
                          words=await db.secret_words(), gives=gives, weekly=await weekly_text(),
                          today=now().strftime("%Y-%m-%d"), links=await db.track_stats(), bot_user=await bot_username(),
                          bdays=bdays, top=top, shared=shared, base=str(request.base_url).rstrip("/").replace("http://", "https://"))

    # --- kuzatiladigan havolalar ---
    @app.post("/social/link/add")
    async def link_add(request: Request, token: str = Form(""), code: str = Form(...), title: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        c = re.sub(r"[^a-z0-9_]", "", code.strip().lower().replace("-", "_").replace(" ", "_"))[:40]
        if len(c) < 2:
            flash(request, "Havola nomi kamida 2 ta lotin harf yoki raqam bo'lsin (masalan: ig_kokand).", "err")
            return go("/social")
        if await db.one("SELECT 1 FROM track_links WHERE code=?", c):
            flash(request, "Bu nom band.", "err")
            return go("/social")
        await db.run("INSERT INTO track_links (code, title, created_at) VALUES (?,?,?)", c, title.strip()[:80] or None,
                     now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, f"Havola tayyor: t.me/{await bot_username()}?start=s_{c}")
        return go("/social")

    @app.post("/social/link/{lid}/delete")
    async def link_delete(request: Request, lid: int, token: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        await db.run("DELETE FROM track_links WHERE id=? AND code!='bio'", lid)
        return go("/social")

    # --- bolalar storyga ulashgan rasmlar ---
    @app.get("/shared/{sid}.jpg")
    async def shared_img(request: Request, sid: int):
        if await guard(request, "social"):
            return Response(status_code=403)
        r = await db.one("SELECT data FROM stories WHERE id=?", sid)
        if not r:
            return Response(status_code=404)
        return Response(r["data"], media_type="image/jpeg",
                        headers={"Content-Disposition": f'inline; filename="kiddy-tv-rasm-{sid}.jpg"'})

    # --- tug'ilgan kun posti ---
    @app.get("/bday/{cid}/{year}.png")
    async def bday_png(request: Request, cid: int, year: int):
        if await guard(request, "social"):
            return Response(status_code=403)
        b = await db.one("SELECT b.*, c.name, c.birth_date FROM bday_posts b JOIN children c ON c.id=b.child_id "
                         "WHERE b.child_id=? AND b.year=?", cid, year)
        if not b:
            return Response(status_code=404)
        photo = None
        if b["photo"] and bot:
            try:
                f = await bot.get_file(b["photo"])
                photo = (await bot.download_file(f.file_path)).read()
            except Exception as e:
                logging.warning("Tug'ilgan kun rasmi olinmadi: %s", e)
        import imagegen
        from datetime import date as _d
        bd = _d.fromisoformat(b["birth_date"])
        age = year - bd.year
        data = imagegen.bday_image(photo, b["name"], age, await db.main_insta())
        return Response(data, media_type="image/png",
                        headers={"Content-Disposition": f'inline; filename="tugilgan-kun-{cid}.png"'})

    @app.post("/bday/{cid}/{year}/done")
    async def bday_done(request: Request, cid: int, year: int, token: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        b = await db.one("SELECT * FROM bday_posts WHERE child_id=? AND year=?", cid, year)
        if b and b["status"] == "photo":
            await db.run("UPDATE bday_posts SET status='done' WHERE child_id=? AND year=?", cid, year)
            ig = await db.main_insta()
            c = await db.child(cid)
            await notify(b["parent_id"], f"🎉 {c['name'] if c else 'Farzandingiz'}ning tabrigi Instagram sahifamizda chiqdi"
                                         + (f": instagram.com/{ig}" if ig else "") + "\nDo'stlaringizga ulashing!")
        return go("/social")

    # --- haftalik reyting muqovasi ---
    @app.get("/social/reyting.png")
    async def week_png(request: Request):
        if await guard(request, "social"):
            return Response(status_code=403)
        import imagegen
        from datetime import timedelta as _td
        top = [(t["name"], t["w"]) for t in await db.week_top() if t["w"] > 0]
        oy = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
        a, b = now() - _td(days=6), now()
        period = f"{a.day}–{b.day} {oy[b.month - 1]}" if a.month == b.month else f"{a.day} {oy[a.month - 1]} – {b.day} {oy[b.month - 1]}"
        data = imagegen.week_image(top, period, await bot_username())
        return Response(data, media_type="image/png", headers={"Content-Disposition": 'inline; filename="haftalik-reyting.png"'})

    # --- do'konda story: kassir tasdiqlaydi ---
    @app.post("/story/approve")
    async def story_approve(request: Request, token: str = Form(""), code: str = Form("")):
        if r := await guard(request, "gifts", token):
            return r
        sid = request.session.get("staff_id")
        staff = await db.one("SELECT username FROM staff WHERE id=?", sid) if sid else None
        st, row = await db.story_approve(code, staff["username"] if staff else "panel")
        if st == "none":
            flash(request, "Bunday story kodi yo'q.", "err")
        elif st == "used":
            flash(request, f"Bu kod allaqachon tasdiqlangan ({row['approved_at'][:16]}).", "err")
        else:
            flash(request, f"Tasdiqlandi: {row['name']}ga +{row['stars']} yulduz.")
            await notify(row["parent_id"], f"📸 Do'konda story qilganingiz uchun rahmat! {row['name']}ga +{row['stars']} yulduz.")
        return go("/gifts")

    # --- Instagram bio uchun ochiq sahifa ---
    @app.get("/bio", response_class=HTMLResponse)
    async def bio(request: Request):
        info = await db.store_info()
        g = await db.giveaway_active()
        if g and g["ends_at"] < now().strftime("%Y-%m-%d %H:%M"):
            g = None
        accs = [a for a in await db.social_accounts()]
        return pub_tpl.TemplateResponse(request, "bio.html", {"info": info, "give": g, "accs": accs,
                                                               "bot_user": await bot_username(), "nets": NETS})

    @app.post("/social/settings")
    async def social_settings(request: Request):
        form = await request.form()
        if r := await guard(request, "social", form.get("token", "")):
            return r
        await db.set_setting("show_insta", "1" if form.get("show_insta") else "0")
        await db.set_setting("bday_ask", "1" if form.get("bday_ask") else "0")
        for key, hi in (("share_bonus", 50), ("week_art_bonus", 500), ("story_bonus", 200), ("story_days", 60)):
            v = str(form.get(key, "")).strip()
            if v.isdigit():
                await db.set_setting(key, str(min(int(v), hi)))
        flash(request, "Saqlandi.")
        return go("/social")

    @app.post("/social/account/add")
    async def account_add(request: Request, token: str = Form(""), net: str = Form("instagram"),
                          handle: str = Form(...), title: str = Form(""), bonus: str = Form("20")):
        if r := await guard(request, "social", token):
            return r
        if net not in NETS:
            return go("/social")
        h = handle.strip()
        h = re.sub(r"^(https?://)?(www\.|m\.)?(instagram\.com|tiktok\.com|youtube\.com|facebook\.com|t\.me)/", "", h)
        h = h.split("?")[0].strip("/ ").lstrip("@")
        pat = r"-?\d{5,20}|[A-Za-z0-9_]{4,32}" if net == "telegram" else r"[A-Za-z0-9_.\-]{1,40}"
        if not re.fullmatch(pat, h):
            flash(request, "Sahifa nomi noto'g'ri. Masalan: kiddytoys_uz", "err")
            return go("/social")
        if net == "telegram" and not h.lstrip("-").isdigit():
            h = "@" + h
        if await db.one("SELECT 1 FROM social_accounts WHERE net=? AND lower(handle)=lower(?)", net, h):
            flash(request, "Bu sahifa allaqachon qo'shilgan.", "err")
            return go("/social")
        b = min(int(bonus), 200) if bonus.strip().isdigit() else 20
        top = await db.one("SELECT MAX(sort) s FROM social_accounts")
        await db.run("INSERT INTO social_accounts (net, handle, title, bonus, sort, created_at) VALUES (?,?,?,?,?,?)",
                     net, h, title.strip()[:60] or None, b, (top["s"] or 0) + 1, now().strftime("%Y-%m-%d %H:%M:%S"))
        note = ""
        if net == "telegram" and bot:
            try:
                me = await bot.me()
                m = await bot.get_chat_member(h, me.id)
                if m.status not in ("administrator", "creator"):
                    note = " Diqqat: botni kanalga admin qiling, aks holda obuna tekshirilmaydi."
            except Exception:
                note = " Diqqat: kanal topilmadi yoki bot kanalda yo'q. Botni kanalga admin qilib qo'shing."
        flash(request, f"{NETS[net]} sahifasi qo'shildi." + note, "err" if note else "ok")
        return go("/social")

    @app.post("/social/account/{aid}/{action}")
    async def account_action(request: Request, aid: int, action: str, token: str = Form(""), bonus: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        if action == "toggle":
            await db.run("UPDATE social_accounts SET active=1-active WHERE id=?", aid)
        elif action == "delete":
            await db.run("DELETE FROM social_accounts WHERE id=?", aid)
            await db.run("UPDATE insta_posts SET account_id=NULL WHERE account_id=?", aid)
        elif action == "top":
            top = await db.one("SELECT MIN(sort) s FROM social_accounts")
            await db.run("UPDATE social_accounts SET sort=? WHERE id=?", (top["s"] or 0) - 1, aid)
        elif action == "bonus" and bonus.strip().isdigit():
            await db.run("UPDATE social_accounts SET bonus=? WHERE id=?", min(int(bonus), 200), aid)
            flash(request, "Bonus yangilandi.")
        return go("/social")

    @app.post("/social/add")
    async def social_add(request: Request, token: str = Form(""), url: str = Form(...), title: str = Form(""),
                         account_id: str = Form(""), image_url: str = Form(""), image: UploadFile | None = File(None)):
        if r := await guard(request, "social", token):
            return r
        m = IG_RE.search(url.strip())
        if not m:
            flash(request, "Instagram post yoki reels havolasini kiriting (instagram.com/p/... yoki /reel/...).", "err")
            return go("/social")
        kind = "p" if m.group(1) == "p" else "reel"
        code = m.group(2)
        if await db.one("SELECT 1 FROM insta_posts WHERE code=?", code):
            flash(request, "Bu post allaqachon qo'shilgan.", "err")
            return go("/social")
        try:
            img = await save_image(image, image_url)
        except ValueError as e:
            flash(request, str(e), "err")
            return go("/social")
        top = await db.one("SELECT MIN(sort) s FROM insta_posts")
        await db.run("INSERT INTO insta_posts (url, code, kind, title, image, sort, account_id, created_at) "
                     "VALUES (?,?,?,?,?,?,?,?)",
                     f"https://www.instagram.com/{'p' if kind == 'p' else 'reel'}/{code}/", code, kind,
                     title.strip()[:80] or None, img, ((top["s"] or 0) - 1) if top else 0,
                     int(account_id) if account_id.isdigit() else None, now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, "Post qo'shildi. Ilovada «Instagram'imizdan» qatorida birinchi bo'lib chiqadi.")
        return go("/social")

    @app.post("/social/post/{pid}/{action}")
    async def social_action(request: Request, pid: int, action: str, token: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        if action == "toggle":
            await db.run("UPDATE insta_posts SET active=1-active WHERE id=?", pid)
        elif action == "delete":
            await db.run("DELETE FROM insta_posts WHERE id=?", pid)
            flash(request, "Post o'chirildi.")
        elif action == "top":
            top = await db.one("SELECT MIN(sort) s FROM insta_posts")
            await db.run("UPDATE insta_posts SET sort=? WHERE id=?", (top["s"] or 0) - 1, pid)
        return go("/social")

    # --- maxfiy so'z ---
    @app.post("/social/word/add")
    async def word_add(request: Request, token: str = Form(""), word: str = Form(...), stars: str = Form("10"),
                       note: str = Form(""), until: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        w = word.strip().upper()[:30]
        if len(db.norm_word(w)) < 3:
            flash(request, "So'z kamida 3 harf bo'lsin.", "err")
            return go("/social")
        if any(db.norm_word(x["word"]) == db.norm_word(w) and x["active"] for x in await db.secret_words()):
            flash(request, "Bu so'z allaqachon faol.", "err")
            return go("/social")
        exp = until + " 23:59:59" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", until.strip()) else None
        n = min(int(stars), 100) if stars.strip().isdigit() else 10
        await db.run("INSERT INTO secret_words (word, stars, note, expires_at, created_at) VALUES (?,?,?,?,?)",
                     w, n, note.strip()[:120] or None, exp, now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, f"«{w}» qo'shildi. Reelsda shu so'zni ayting — topgan bolaga +{n} yulduz.")
        return go("/social")

    @app.post("/social/word/{wid}/{action}")
    async def word_action(request: Request, wid: int, action: str, token: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        if action == "toggle":
            await db.run("UPDATE secret_words SET active=1-active WHERE id=?", wid)
        elif action == "delete":
            await db.run("DELETE FROM secret_words WHERE id=?", wid)
        return go("/social")

    # --- konkurs ---
    @app.post("/social/give/add")
    async def give_add(request: Request, token: str = Form(""), title: str = Form(...), prize: str = Form(...),
                       ends: str = Form(...), need_follow: str = Form(""), announce: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        e = ends.strip().replace("T", " ")[:16]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", e) or e <= now().strftime("%Y-%m-%d %H:%M"):
            flash(request, "Tugash vaqtini kelajakdagi sana qilib tanlang.", "err")
            return go("/social")
        if await db.giveaway_active():
            flash(request, "Avval hozirgi konkursni yakunlang.", "err")
            return go("/social")
        await db.run("INSERT INTO giveaways (title, prize, ends_at, need_follow, created_at) VALUES (?,?,?,?,?)",
                     title.strip()[:80], prize.strip()[:80], e, 1 if need_follow else 0,
                     now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, "Konkurs boshlandi. Ilovada bosh ekranda ko'rinadi. E'lon uchun «Xabar yuborish» bo'limidan foydalaning.")
        return go("/social")

    @app.post("/social/give/{gid}/{action}")
    async def give_action(request: Request, gid: int, action: str, token: str = Form("")):
        if r := await guard(request, "social", token):
            return r
        g = await db.one("SELECT * FROM giveaways WHERE id=?", gid)
        if not g:
            return go("/social")
        if action == "draw":
            if g["winner_parent"]:
                flash(request, "G'olib allaqachon aniqlangan.", "err")
                return go("/social")
            w = await db.giveaway_draw(gid)
            if not w:
                flash(request, "Hali qatnashchi yo'q.", "err")
                return go("/social")
            c = await db.child(w["child_id"]) if w["child_id"] else None
            p = await db.get_parent(w["parent_id"])
            name = c["name"] if c else "Farzandingiz"
            info = await db.store_info()
            sent = await notify(w["parent_id"], f"🎉 <b>Tabriklaymiz!</b> «{_h.escape(g['title'])}» konkursida {name} g'olib bo'ldi!\n\n"
                                                f"🎁 Sovg'a: <b>{_h.escape(g['prize'])}</b>\n"
                                                f"Kiddy Toys do'konidan olib keting" +
                                                (f": {_h.escape(info['address'])}" if info["address"] else "") + ".")
            flash(request, f"G'olib: {name} ({(p['full_name'] if p and 'full_name' in p.keys() else '') or w['parent_id']})."
                           + (" Botga xabar yuborildi." if sent else " Bot xabari yuborilmadi."))
        elif action == "close":
            await db.run("UPDATE giveaways SET active=0 WHERE id=?", gid)
        return go("/social")

    # --- haftaning rasmi ---
    @app.post("/contest/{eid}/weekart")
    async def contest_weekart(request: Request, eid: int, token: str = Form("")):
        if r := await guard(request, "contest", token):
            return r
        e = await db.one("SELECT * FROM contest WHERE id=?", eid)
        if not e:
            return go("/contest")
        first = not e["week_art"]
        await db.run("UPDATE contest SET week_art=? WHERE id=?", now().strftime("%Y-%m-%d %H:%M:%S"), eid)
        if first:
            bonus = int(await db.setting("week_art_bonus") or 0)
            c = await db.child(e["child_id"]) if e["child_id"] else None
            if c and bonus:
                await db.add_stars(c["id"], bonus)
            ig = await db.main_insta()
            await notify(e["parent_id"], f"🌟 <b>{c['name'] if c else 'Farzandingiz'}ning rasmi «Haftaning rasmi» bo'ldi!</b>\n\n"
                                         + (f"+{bonus} yulduz sovg'a qilindi. " if c and bonus else "")
                                         + "Rasm Kiddy TV ilovasida ko'rinadi"
                                         + (f" va tez orada Instagram sahifamizda chiqadi: instagram.com/{ig}" if ig else "")
                                         + "\nDo'stlaringizga ulashing!")
        flash(request, "«Haftaning rasmi» belgilandi. Ilova bosh ekranida chiqadi. Instagram uchun rasmni yuklab oling.")
        return go("/contest")

    # ---------- oilaviy topshiriqlar va ingliz tili ----------
    @app.get("/tasks", response_class=HTMLResponse)
    async def tasks_page(request: Request):
        if r := await guard(request, "tasks"):
            return r
        wk = db.week_key()
        eng = await db.one("SELECT COUNT(*) n, COUNT(DISTINCT child_id) k FROM eng_done WHERE date>=?",
                           (now() - __import__("datetime").timedelta(days=7)).date().isoformat())
        return await page(request, "tasks.html", "tasks", rows=await db.task_stats(), st=await db.settings(), week=wk,
                          eng=eng)

    @app.post("/tasks/add")
    async def tasks_add(request: Request, token: str = Form(""), title: str = Form(...), stars: str = Form("10"),
                        age_min: str = Form("2"), age_max: str = Form("14")):
        if r := await guard(request, "tasks", token):
            return r
        t = title.strip()[:80]
        if len(t) < 3:
            flash(request, "Topshiriq matnini yozing.", "err")
            return go("/tasks")
        num = lambda v, d, lo, hi: max(lo, min(int(v), hi)) if v.strip().isdigit() else d
        a, b = num(age_min, 2, 0, 14), num(age_max, 14, 0, 14)
        top = await db.one("SELECT MAX(sort) s FROM tasks")
        await db.run("INSERT INTO tasks (title, stars, age_min, age_max, sort, created_at) VALUES (?,?,?,?,?,?)",
                     t, num(stars, 10, 1, 100), min(a, b), max(a, b), (top["s"] or 0) + 1,
                     now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, "Topshiriq qo'shildi. Bolalar ilovada shu haftadan ko'radi.")
        return go("/tasks")

    @app.post("/tasks/settings")
    async def tasks_settings(request: Request):
        form = await request.form()
        if r := await guard(request, "tasks", form.get("token", "")):
            return r
        for key, hi in (("tasks_bonus", 200), ("eng_stars", 20), ("eng_topic_stars", 20)):
            v = str(form.get(key, "")).strip()
            if v.isdigit():
                await db.set_setting(key, str(min(int(v), hi)))
        flash(request, "Saqlandi.")
        return go("/tasks")

    @app.post("/tasks/{tid}/{action}")
    async def tasks_action(request: Request, tid: int, action: str, token: str = Form("")):
        if r := await guard(request, "tasks", token):
            return r
        if action == "toggle":
            await db.run("UPDATE tasks SET active=1-active WHERE id=?", tid)
        elif action == "delete":
            await db.run("DELETE FROM tasks WHERE id=?", tid)
        return go("/tasks")

    # ---------- bannerlar ----------
    @app.get("/banners", response_class=HTMLResponse)
    async def banners_page(request: Request):
        if r := await guard(request, "banners"):
            return r
        return await page(request, "banners.html", "banners", rows=await db.banners(only_active=False))

    @app.post("/banners/add")
    async def banner_add(request: Request, token: str = Form(""), title: str = Form(...), text: str = Form(""),
                         link: str = Form(""), image_url: str = Form(""), image: UploadFile | None = File(None)):
        if r := await guard(request, "banners", token):
            return r
        link = link.strip()
        if link and not URL_RE.match(link):
            flash(request, "Havola https:// bilan boshlansin.", "err")
            return go("/banners")
        try:
            img = await save_image(image, image_url)
        except ValueError as e:
            flash(request, str(e), "err")
            return go("/banners")
        await db.run("INSERT INTO banners (title, text, image, link, created_at) VALUES (?,?,?,?,?)",
                     title.strip()[:60], text.strip()[:140], img, link or None, now().strftime("%Y-%m-%d %H:%M:%S"))
        flash(request, "Banner qo'shildi. Ilova bosh ekranida ko'rinadi.")
        return go("/banners")

    @app.post("/banners/{bid}/toggle")
    async def banner_toggle(request: Request, bid: int, token: str = Form("")):
        if r := await guard(request, "banners", token):
            return r
        await db.run("UPDATE banners SET active=1-active WHERE id=?", bid)
        return go("/banners")

    @app.post("/banners/{bid}/delete")
    async def banner_delete(request: Request, bid: int, token: str = Form("")):
        if r := await guard(request, "banners", token):
            return r
        await db.run("DELETE FROM banners WHERE id=?", bid)
        flash(request, "Banner o'chirildi.")
        return go("/banners")

    # ---------- video savollari ----------
    @app.post("/content/{cid}/quiz")
    async def quiz_add(request: Request, cid: int, token: str = Form(""), q: str = Form(...), a: str = Form(...),
                       b: str = Form(...), c: str = Form(""), correct: str = Form("a"), whole: int = Form(0)):
        if r := await guard(request, "content", token):
            return r
        it = await db.get_content(cid)
        if not it or correct not in ("a", "b", "c") or (correct == "c" and not c.strip()):
            flash(request, "Savol va to'g'ri javobni tekshiring.", "err")
            return go(f"/content/{cid}#quiz")
        series = it["series"] if whole and it["series"] else None
        await db.run("INSERT INTO quiz (content_id, series, q, a, b, c, correct) VALUES (?,?,?,?,?,?,?)",
                     None if series else cid, series, q.strip()[:160], a.strip()[:60], b.strip()[:60],
                     c.strip()[:60] or None, correct)
        flash(request, "Savol qo'shildi.")
        return go(f"/content/{cid}#quiz")

    @app.get("/quiz", response_class=HTMLResponse)
    async def quiz_page(request: Request, status: str = "draft", series: str = ""):
        if r := await guard(request, "quiz"):
            return r
        approved = 0 if status == "draft" else 1
        sql = ("SELECT q.*, COALESCE(c.series, q.series) AS ser, c.title AS ctitle FROM quiz q "
               "LEFT JOIN content c ON c.id=q.content_id WHERE q.approved=?")
        a = [approved]
        if series:
            sql += " AND COALESCE(c.series, q.series)=?"
            a.append(series)
        rows = await db.all(sql + " ORDER BY ser, c.episode, q.id LIMIT 400", *a)
        groups = await db.all("SELECT COALESCE(c.series, q.series) AS ser, COUNT(*) n FROM quiz q "
                              "LEFT JOIN content c ON c.id=q.content_id WHERE q.approved=? GROUP BY ser ORDER BY n DESC",
                              approved)
        counts = {r["approved"]: r["n"] for r in await db.all("SELECT approved, COUNT(*) n FROM quiz GROUP BY approved")}
        return await page(request, "quiz.html", "quiz", rows=rows, groups=groups, status=status, series=series,
                          drafts=counts.get(0, 0), live=counts.get(1, 0))

    @app.post("/quiz/approve")
    async def quiz_approve(request: Request):
        form = await request.form()
        if r := await guard(request, "quiz", form.get("token", "")):
            return r
        ids = [int(x) for x in form.getlist("id") if str(x).isdigit()]
        ser = str(form.get("series", ""))
        if form.get("all_series") and ser:
            cur = await db.conn.execute(
                "UPDATE quiz SET approved=1 WHERE approved=0 AND (series=? OR content_id IN "
                "(SELECT id FROM content WHERE series=?))", (ser, ser))
            await db.conn.commit()
            n = cur.rowcount
        else:
            for i in ids:
                await db.run("UPDATE quiz SET approved=1 WHERE id=?", i)
            n = len(ids)
        flash(request, f"{n} ta savol tasdiqlandi — endi ilovada chiqadi.")
        ref = request.headers.get("referer") or ""
        if "/content/" in ref:
            return go(ref[ref.index("/content/"):])
        return go(f"/quiz?status=draft&series={ser}" if ser and not form.get("all_series") else "/quiz?status=draft")

    @app.post("/quiz/{qid}/delete")
    async def quiz_delete(request: Request, qid: int, token: str = Form(""), back: int = Form(0)):
        if r := await guard(request, "content", token):
            return r
        await db.run("DELETE FROM quiz WHERE id=?", qid)
        ref = request.headers.get("referer") or ""
        if "/quiz" in ref and not back:
            return go(ref[ref.index("/quiz"):])
        return go(f"/content/{back}#quiz" if back else "/quiz")

    # ---------- do'kon: ma'lumot va QR ----------
    async def qr_link():
        code = await db.store_qr()
        user = "kiddytvbot"
        if bot:
            try:
                user = (await bot.me()).username
            except Exception:
                pass
        return f"https://t.me/{user}?start=qr_{code}"

    def qr_svg(text: str) -> str:
        import io
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=20, border=2)
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue().decode().split("?>", 1)[-1]

    @app.get("/store", response_class=HTMLResponse)
    async def store_page(request: Request):
        if r := await guard(request, "store"):
            return r
        link = await qr_link()
        return await page(request, "store.html", "store", st=await db.settings(), link=link, svg=qr_svg(link),
                          stats=await db.checkin_stats())

    @app.get("/store/print", response_class=HTMLResponse)
    async def store_print(request: Request):
        if r := await guard(request, "store"):
            return r
        link = await qr_link()
        st = await db.settings()
        return HTMLResponse(f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Kiddy TV QR</title>
<style>body{{font-family:system-ui,sans-serif;text-align:center;color:#1F2A6B;margin:30px}}h1{{font-size:44px;margin:0}}
p{{font-size:24px}}svg{{width:420px;height:420px}}.big{{font-size:30px;font-weight:800;color:#E0312B}}
@media print{{button{{display:none}}}}</style></head><body>
<img src="/logo.png" width="110" alt=""><h1>Kiddy TV</h1>
<p class="big">Skanerlang — har hafta +{st['checkin_stars']} yulduz!</p>{qr_svg(link)}
<p>Telefon kamerasini QR kodga qarating yoki Kiddy TV ilovasida «Do'kon QR» tugmasini bosing.</p>
<p><b>{_h.escape(st['store_name'])}</b></p><button onclick="print()" style="font-size:20px;padding:12px 28px">Chop etish</button>
</body></html>""")

    @app.post("/store")
    async def store_save(request: Request):
        form = await request.form()
        if r := await guard(request, "store", form.get("token", "")):
            return r
        for k, lim in (("store_name", 60), ("store_address", 160), ("store_hours", 80), ("store_phone", 40)):
            await db.set_setting(k, str(form.get(k, "")).strip()[:lim])
        m = str(form.get("store_map", "")).strip()
        if m and not URL_RE.match(m):
            flash(request, "Xarita havolasi https:// bilan boshlansin.", "err")
            return go("/store")
        await db.set_setting("store_map", m)
        ad = str(form.get("store_ad_text", "")).strip()[:700]
        if ad:
            await db.set_setting("store_ad_text", ad)
        await db.set_setting("store_ad_on", "1" if form.get("store_ad_on") else "0")
        ph = form.get("store_photo")
        if ph is not None and getattr(ph, "filename", ""):
            try:
                await db.set_setting("store_photo", await save_image(ph, ""))
            except ValueError as e:
                flash(request, str(e), "err")
                return go("/store")
        for key, (lo, hi) in {"checkin_stars": (0, 200), "checkin_days": (1, 60), "remind_days": (1, 30)}.items():
            v = str(form.get(key, "")).strip()
            if v.isdigit() and lo <= int(v) <= hi:
                await db.set_setting(key, int(v))
        flash(request, "Saqlandi.")
        return go("/store")

    @app.post("/store/regenerate")
    async def store_regen(request: Request, token: str = Form("")):
        if r := await guard(request, "store", token):
            return r
        await db.store_qr(regenerate=True)
        flash(request, "Yangi QR yaratildi. Eskisi endi ishlamaydi — yangisini chop etib, almashtiring.")
        return go("/store")

    # ---------- tanlov ko'rgazmasi ----------
    @app.post("/contest/{eid}/exhibit")
    async def contest_exhibit(request: Request, eid: int, token: str = Form("")):
        if r := await guard(request, "contest", token):
            return r
        e = await db.one("SELECT * FROM contest WHERE id=?", eid)
        if not e:
            return go("/contest")
        await db.run("UPDATE contest SET exhibit=1 WHERE id=?", eid)
        c = await db.child(e["child_id"]) if e["child_id"] else None
        info = await db.store_info()
        where = f"\n📍 {info['address']}" if info["address"] else ""
        if bot and not e["exhibit"]:
            try:
                await bot.send_message(e["parent_id"], f"🖼 <b>{c['name'] if c else 'Farzandingiz'}ning rasmi Kiddy Toys "
                                                       f"do'konida ko'rgazmaga qo'yildi!</b>\n\nKelib, birga ko'ring — "
                                                       f"rasmingiz devorimizda!{where}")
            except Exception:
                pass
        flash(request, "Ko'rgazmaga qo'shildi, oilaga xabar yuborildi.")
        return go("/contest")

    @app.get("/contest/gallery", response_class=HTMLResponse)
    async def contest_gallery(request: Request):
        if r := await guard(request, "contest"):
            return r
        from db import age_of
        st = await db.settings()
        cards = "".join(
            f"<figure><img src='/tg-file/{_h.escape(e['file_id'])}' alt=''><figcaption><b>{_h.escape(e['child_name'] or 'Bola')}</b>"
            f"{', ' + str(age_of(e['birth_date'], now().date())) + ' yosh' if e['birth_date'] else ''}"
            f"{' · 🏆 G‘olib' if e['winner'] else ''}</figcaption></figure>" for e in await db.exhibit_entries())
        return HTMLResponse(f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Ko'rgazma</title>
<style>body{{font-family:system-ui,sans-serif;color:#1F2A6B;margin:24px}}h1{{text-align:center;font-size:40px;margin:0}}
.sub{{text-align:center;font-size:20px;margin:6px 0 24px}}.g{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}}
figure{{margin:0;border:6px solid #F28C1E;border-radius:22px;padding:10px;break-inside:avoid}}
img{{width:100%;aspect-ratio:1;object-fit:contain;border-radius:12px;background:#fff}}
figcaption{{text-align:center;font-size:20px;margin-top:8px}}@media print{{button{{display:none}}}}</style></head><body>
<h1>Kiddy TV ijod ko'rgazmasi</h1><p class="sub">Mavzu: «{_h.escape(st['contest_title'])}»</p>
<div class="g">{cards or "<p>Hali ko'rgazmaga rasm qo'yilmagan.</p>"}</div>
<p style="text-align:center"><button onclick="print()" style="font-size:20px;padding:12px 28px">Chop etish</button></p></body></html>""")

    # ---------- yangi qism xabari ----------
    async def notify_new_episodes(series: str, added: int):
        if not bot or await db.setting("notify_new") != "1":
            return
        url = await db.setting("webapp_url")
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
            text="Ko'rish", web_app=WebAppInfo(url=url))]]) if url.startswith("https://") else None
        sent = 0
        by_parent: dict[int, list[str]] = {}
        for r in await db.watchers_of_series(series):
            by_parent.setdefault(r["parent_id"], []).append(r["name"])
        for pid, names in by_parent.items():
            who = ", ".join(sorted(set(names))[:3])
            try:
                await bot.send_message(pid, f"🎬 «{series}» serialiga {added} ta yangi qism qo'shildi!\n"
                                            f"{who} uchun Kiddy TV'da tayyor.", reply_markup=kb)
                sent += 1
            except Exception as e:
                logging.info("Yangi qism xabari yuborilmadi %s: %s", pid, e)
            await asyncio.sleep(0.05)
        logging.info("Yangi qism xabari: %s — %s ta oila", series, sent)

    return notify_new_episodes
