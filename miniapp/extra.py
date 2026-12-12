"""Mini App: davom ettirish, sevimlilar, qidiruv, seriya, daraja/nishonlar, sovg'alar, banner, savollar."""
import json
import logging
import time as _time
from datetime import timedelta as _td

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from db import age_of, is_sleep_time, now, parse_tiers

LEVELS = [(0, "Kichik tomoshabin"), (50, "Qiziquvchan"), (150, "Bilimdon"), (300, "Zukko"),
          (600, "Kiddy yulduzi"), (1200, "Kiddy qahramoni")]

# (id, nomi, izoh, rang, qiymatni olish, kerak)
BADGES = [
    ("first", "Birinchi qadam", "Birinchi kontentni ko'rding", "orange",
     lambda s: sum(s["kinds"].values()), 1),
    ("cartoon", "Multfilm muxlisi", "10 ta multfilm ko'r", "red", lambda s: s["kinds"].get("cartoon", 0), 10),
    ("audio", "Ertakchi", "10 ta ertak tingla", "blue", lambda s: s["kinds"].get("audio", 0), 10),
    ("music", "Qo'shiqchi", "10 ta qo'shiq tingla", "green", lambda s: s["kinds"].get("music", 0), 10),
    ("islamic", "Odobli bola", "10 ta tarbiyaviy multfilm ko'r", "green", lambda s: s["kinds"].get("islamic", 0), 10),
    ("games", "O'yinchi", "20 marta o'yna", "orange", lambda s: s["games"], 20),
    ("quiz", "Zukko", "10 ta savolga to'g'ri javob ber", "blue", lambda s: s["quiz_ok"], 10),
    ("streak7", "Haftalik qahramon", "7 kun ketma-ket kir", "red", lambda s: s["best_streak"], 7),
    ("streak30", "Oylik qahramon", "30 kun ketma-ket kir", "orange", lambda s: s["best_streak"], 30),
    ("artist", "Rassom", "Tanlovga rasm yubor", "blue", lambda s: s["contest"], 1),
    ("likes", "Didli tomoshabin", "10 ta kontentga «Yoqdi» bos", "red", lambda s: s["likes"], 10),
]


def level_of(total: int):
    total = total or 0
    idx = max(i for i, (need, _) in enumerate(LEVELS) if total >= need)
    cur_need, name = LEVELS[idx]
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    return {"n": idx + 1, "name": name, "total": total, "from": cur_need,
            "next": nxt[0] if nxt else None, "next_name": nxt[1] if nxt else None}


def register(app, db, bot, auth, err, body, item_out, youtube_id):
    img_cache: dict[str, tuple[str, float]] = {}

    async def child_ctx(request):
        user, p = await auth(request)
        if not user:
            return None, None, None
        c = await db.active_child(p["tg_id"])
        return p, c, (age_of(c["birth_date"], now().date()) if c else None)

    def img_url(kind, row):
        return f"/api/img/{kind}/{row['id']}" if row["image"] else None

    # ---------- ijtimoiy tarmoqlar ----------
    opened: dict[tuple[int, int], float] = {}
    word_fails: dict[int, list[float]] = {}
    WAIT = 12  # sahifa ochilgandan keyin bonus so'rash uchun kamida shuncha soniya
    NET_URL = {"instagram": "https://instagram.com/{}", "tiktok": "https://www.tiktok.com/@{}",
               "youtube": "https://www.youtube.com/@{}", "facebook": "https://facebook.com/{}",
               "telegram": "https://t.me/{}"}

    def acc_out(a, claimed=None):
        h = a["handle"].lstrip("@")
        return {"id": a["id"], "net": a["net"], "handle": h, "title": a["title"] or "", "bonus": a["bonus"] or 0,
                "url": NET_URL.get(a["net"], "https://{}").format(h),
                "claimed": bool(claimed and f"acc:{a['id']}" in claimed)}

    async def posts_out():
        acc = {a["id"]: a["handle"] for a in await db.social_accounts(only_active=False)}
        return [{"id": r["id"], "url": r["url"], "code": r["code"], "kind": r["kind"], "title": r["title"] or "",
                 "img": img_url("insta", r), "handle": acc.get(r["account_id"], "")} for r in await db.insta_posts()]

    me_user = {"u": ""}

    async def ref_link(p):
        if not me_user["u"] and bot:
            try:
                me_user["u"] = (await bot.me()).username
            except Exception:
                pass
        return f"https://t.me/{me_user['u']}?start={db.ref_code(p['tg_id'])}" if me_user["u"] else ""

    async def extras(p):
        """Haftaning rasmi va konkurs — bosh ekran va ijtimoiy sahifa uchun."""
        wa = await db.week_art()
        art = {"id": wa["id"], "name": wa["name"] or "", "img": f"/api/img/art/{wa['id']}"} if wa else None
        g = await db.giveaway_last()
        give = None
        if g:
            ended = g["ends_at"] < now().strftime("%Y-%m-%d %H:%M")
            recent_win = g["winner_parent"] and g["ends_at"] >= (now() - _td(days=7)).strftime("%Y-%m-%d")
            if not g["winner_parent"] or recent_win:
                joined = await db.one("SELECT 1 FROM giveaway_entries WHERE giveaway_id=? AND parent_id=?",
                                      g["id"], p["tg_id"])
                n = (await db.one("SELECT COUNT(*) c FROM giveaway_entries WHERE giveaway_id=?", g["id"]))["c"]
                friends = await db.giveaway_friends(g["id"], p["tg_id"])
                give = {"id": g["id"], "title": g["title"], "prize": g["prize"], "ends": g["ends_at"][:16],
                        "ended": ended, "joined": bool(joined), "n": n, "need_follow": bool(g["need_follow"]),
                        "winner": g["winner_name"] if g["winner_parent"] else None,
                        "me_won": g["winner_parent"] == p["tg_id"],
                        "tickets": (1 + len(friends)) if joined else 0,
                        "friends": [{"name": (f["full_name"] or "").split(" ")[0][:20], "child": f["child"] or ""}
                                    for f in friends][:20],
                        "link": await ref_link(p)}
        return art, give

    async def social_home(p):
        st = await db.settings()
        claimed = await db.social_claimed(p["tg_id"])
        posts = (await posts_out())[:10] if st["show_insta"] == "1" else []
        follow = next((acc_out(a) for a in await db.social_accounts()
                       if f"acc:{a['id']}" not in claimed and (a["bonus"] or 0) > 0), None)
        art, give = await extras(p)
        return {"insta": posts, "insta_user": await db.main_insta(), "follow": follow, "art": art, "give": give}

    @app.get("/api/social")
    async def social(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        st = await db.settings()
        claimed = await db.social_claimed(p["tg_id"])
        today = now().date().isoformat()
        art, give = await extras(p)
        words = (await db.one("SELECT COUNT(*) c FROM secret_words WHERE active=1 AND (expires_at IS NULL OR expires_at>=?)",
                              now().strftime("%Y-%m-%d %H:%M:%S")))["c"]
        return {"ok": True, "posts": await posts_out(),
                "accounts": [acc_out(a, claimed) for a in await db.social_accounts()],
                "insta_user": await db.main_insta(), "share_bonus": int(st["share_bonus"] or 0),
                "shared_today": f"share:{today}" in claimed, "words": words > 0, "art": art, "give": give,
                "child": c["name"] if c else ""}

    async def get_acc(d):
        try:
            aid = int(d.get("id", 0) or 0)
        except (TypeError, ValueError):
            return None
        return await db.one("SELECT * FROM social_accounts WHERE id=? AND active=1", aid)

    @app.post("/api/social/open")
    async def social_open(request: Request):
        p, _, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        a = await get_acc(await body(request))
        if a:
            opened[(p["tg_id"], a["id"])] = _time.time()
        return {"ok": True}

    @app.post("/api/social/claim")
    async def social_claim(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        if not c:
            return err("Avval bolani qo'shing.")
        a = await get_acc(await body(request))
        if not a:
            return err("Sahifa topilmadi.")
        if a["net"] == "telegram":
            ch = a["handle"].strip()
            if not bot:
                return err("Hozircha yoqilmagan.")
            try:
                m = await bot.get_chat_member(ch if ch.startswith("@") or ch.lstrip("-").isdigit() else "@" + ch,
                                              p["tg_id"])
                ok = m.status in ("member", "administrator", "creator", "restricted")
            except Exception as e:
                logging.warning("Kanal obunasi tekshirilmadi: %s", e)
                return err("Obunani tekshirib bo'lmadi. Birozdan keyin urinib ko'ring.")
            if not ok:
                return err("Siz hali kanalga obuna bo'lmagansiz. Avval obuna bo'ling.")
        else:
            t = opened.get((p["tg_id"], a["id"]))
            if not t:
                return err("Avval «Obuna bo'lish» tugmasini bosib, sahifamizni oching.")
            if _time.time() - t < WAIT:
                return err("Sahifada «Follow / Obuna bo'lish» tugmasini bosing, keyin qayting.")
        got = await db.social_claim(p["tg_id"], c["id"], f"acc:{a['id']}", a["bonus"] or 0)
        child = await db.child(c["id"])
        return {"ok": True, "stars_added": got, "again": got == 0, "stars": child["stars"], "name": c["name"]}

    @app.post("/api/word")
    async def secret_word(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        if not c:
            return err("Avval bolani qo'shing.")
        t = _time.time()
        fails = [x for x in word_fails.get(p["tg_id"], []) if t - x < 3600]
        word_fails[p["tg_id"]] = fails
        if len(fails) >= 8:
            return err("Juda ko'p urinish. Bir soatdan keyin qayta yozing.", 429)
        d = await body(request)
        res, got = await db.try_word(p["tg_id"], c["id"], str(d.get("word", ""))[:40])
        if res == "wrong":
            fails.append(t)
            return err("Bunday so'z yo'q. Reelsni oxirigacha ko'rib, qayta urinib ko'r!")
        child = await db.child(c["id"])
        return {"ok": True, "stars_added": got, "used": res == "used", "stars": child["stars"], "name": c["name"]}

    # ---------- oilaviy topshiriqlar ----------
    @app.get("/api/tasks")
    async def tasks(request: Request):
        p, c, age = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        wk, rows, done = await db.tasks_for(c["id"], age)
        items = [{"id": t["id"], "title": t["title"], "stars": t["stars"],
                  "status": done[t["id"]]["status"] if t["id"] in done else ""} for t in rows]
        return {"ok": True, "items": items, "done": sum(1 for i in items if i["status"] == "ok"),
                "bonus": int(await db.setting("tasks_bonus") or 0), "name": c["name"]}

    @app.post("/api/tasks/done")
    async def task_done(request: Request):
        p, c, age = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        d = await body(request)
        try:
            tid = int(d.get("id", 0) or 0)
        except (TypeError, ValueError):
            tid = 0
        _, rows, _ = await db.tasks_for(c["id"], age)
        t = next((x for x in rows if x["id"] == tid), None)
        if not t:
            return err("Topshiriq topilmadi")
        did = await db.task_mark(p["tg_id"], c["id"], tid)
        if not did:
            return err("Bu topshiriq allaqachon yuborilgan.")
        sent = False
        if bot:
            from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
            kb_ = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Tasdiqlash — barakalla!", callback_data=f"task:ok:{did}")],
                [InlineKeyboardButton(text="Hali emas", callback_data=f"task:no:{did}")]])
            try:
                import html as _hh
                await bot.send_message(p["tg_id"], f"✅ <b>{_hh.escape(c['name'])}</b> topshiriqni bajardim deyapti:\n\n"
                                                   f"<b>«{_hh.escape(t['title'])}»</b>\n\nTasdiqlasangiz, "
                                                   f"{_hh.escape(c['name'])}ga +{t['stars']} yulduz tushadi.",
                                       reply_markup=kb_)
                sent = True
            except Exception as e:
                logging.warning("Topshiriq xabari yuborilmadi: %s", e)
        return {"ok": True, "sent": sent}

    # ---------- ingliz tili ----------
    @app.get("/api/eng")
    async def eng(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        import eng_words
        day, done = await db.eng_state(c["id"])
        td = await db.eng_topics_done(c["id"])
        topics = [{"key": k, "title": t, "icon": i, "parts": eng_words.topic_parts(k), "done": len(td.get(k, ()))}
                  for k, t, i, _ in eng_words.TOPICS]
        return {"ok": True, "day": day, "done": done, "days": eng_words.DAYS, "words": eng_words.lesson(day),
                "pool": [w[3] for w in eng_words.WORDS], "stars": int(await db.setting("eng_stars") or 0),
                "topic_stars": int(await db.setting("eng_topic_stars") or 0), "topics": topics,
                "total_words": len(eng_words.WORDS)}

    @app.get("/api/eng/topic")
    async def eng_topic(request: Request, key: str = "", part: int = 1):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        import eng_words
        t = eng_words.topic(key)
        if not t:
            return err("Topilmadi", 404)
        done = (await db.eng_topics_done(c["id"])).get(key, set())
        words = eng_words.topic_lesson(key, part)
        return {"ok": True, "key": key, "title": t[1], "icon": t[2], "parts": eng_words.topic_parts(key),
                "done_parts": sorted(done), "part": part, "words": words or [],
                "pool": [w[3] for w in eng_words.WORDS], "stars": int(await db.setting("eng_topic_stars") or 0)}

    @app.post("/api/eng/topic/done")
    async def eng_topic_done(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        import eng_words
        d = await body(request)
        key = str(d.get("key", ""))
        try:
            part, correct = int(d.get("part", 0) or 0), int(d.get("correct", 0) or 0)
        except (TypeError, ValueError):
            return err("Xato")
        if not eng_words.topic_lesson(key, part):
            return err("Topilmadi", 404)
        stars = await db.eng_topic_finish(c["id"], key, part, correct)
        return {"ok": True, "stars_added": stars, "stars": (await db.child(c["id"]))["stars"]}

    @app.post("/api/eng/done")
    async def eng_done(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        d = await body(request)
        try:
            correct = int(d.get("correct", 0) or 0)
        except (TypeError, ValueError):
            correct = 0
        day, stars = await db.eng_finish(c["id"], correct)
        return {"ok": True, "day": day, "stars_added": stars, "stars": (await db.child(c["id"]))["stars"]}

    # ---------- o'z qahramoning ----------
    AVATAR = {
        "hero": [("bear", "🐻", 0), ("rabbit", "🐰", 0), ("cat", "🐱", 0), ("panda", "🐼", 50), ("lion", "🦁", 100),
                 ("dino", "🦖", 150), ("robot", "🤖", 200), ("unicorn", "🦄", 300)],
        "hat": [("none", "", 0), ("cap", "🧢", 20), ("bow", "🎀", 40), ("tophat", "🎩", 60), ("grad", "🎓", 90),
                ("crown", "👑", 150)],
        "glasses": [("none", "", 0), ("specs", "👓", 15), ("cool", "🕶️", 40), ("goggles", "🥽", 100)],
        "bg": [("sky", "", 0), ("night", "", 50), ("beach", "", 80), ("newyear", "", 120), ("space", "", 200)],
    }
    AV_DEFAULT = {"hero": "bear", "hat": "none", "glasses": "none", "bg": "sky"}

    def av_of(c):
        try:
            a = json.loads(c["avatar"] or "{}")
        except Exception:
            a = {}
        return {k: a.get(k, v) for k, v in AV_DEFAULT.items()}

    @app.get("/api/avatar")
    async def avatar_get(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        c = await db.child(c["id"])
        total = c["total_stars"] or 0
        return {"ok": True, "avatar": av_of(c), "total": total, "name": c["name"],
                "catalog": {k: [{"id": i, "pic": e, "need": n, "open": total >= n} for i, e, n in v]
                            for k, v in AVATAR.items()}}

    @app.post("/api/avatar")
    async def avatar_set(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        c = await db.child(c["id"])
        d = await body(request)
        cur = av_of(c)
        total = c["total_stars"] or 0
        for k in AV_DEFAULT:
            if k in d:
                item = next((x for x in AVATAR[k] if x[0] == d[k]), None)
                if not item:
                    return err("Noma'lum narsa")
                if total < item[2]:
                    return err(f"Bu {item[2]} yulduzda ochiladi. Hozir sizda {total}.")
                cur[k] = d[k]
        await db.run("UPDATE children SET avatar=? WHERE id=?", json.dumps(cur), c["id"])
        return {"ok": True, "avatar": cur}

    # ---------- uyqu ertagi ----------
    SLEEP_SERIES = ["Lulla — uxlash oldidan", "Bir bor ekan", "Mitti mo'jiza", "Shirintoy ertaklari"]

    @app.get("/api/sleep")
    async def sleep_list(request: Request):
        p, c, age = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        if p["sleep_on"] and is_sleep_time(now().time(), p["sleep_from"], p["sleep_to"]) \
                and not (p["sleep_stories"] if "sleep_stories" in p.keys() else 1):
            return err(f"Hozir uxlash vaqti ({p['sleep_from']}–{p['sleep_to']}). Yaxshi tush ko'ring!", 403)
        a = await db.age_filter(age)
        rows = await db.all(
            "SELECT * FROM content WHERE active=1 AND kind='audio' AND source_type='youtube' "
            "AND id NOT IN (SELECT content_id FROM blocked WHERE parent_id=?)"
            + ("" if a is None else " AND ? BETWEEN age_min AND age_max"), *([p["tg_id"]] + ([] if a is None else [a])))
        import random as _r
        groups = {sname: [] for sname in SLEEP_SERIES}
        rest = []
        for r in rows:
            (groups[r["series"]] if r["series"] in groups else rest).append(r)
        out = []
        for sname in SLEEP_SERIES:
            g = groups[sname]
            _r.shuffle(g)
            out += g
        _r.shuffle(rest)
        out += rest
        items = [{"id": r["id"], "title": r["title"], "yt": youtube_id(r["source"]), "series": r["series"]}
                 for r in out[:40] if youtube_id(r["source"])]
        return {"ok": True, "items": items, "name": c["name"]}

    @app.get("/api/storycode")
    async def storycode(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        if not c:
            return err("Avval bolani qo'shing.")
        code, nxt = await db.story_code(p["tg_id"], c["id"])
        return {"ok": True, "code": code, "next": nxt.strftime("%d.%m") if nxt else None,
                "bonus": int(await db.setting("story_bonus") or 0), "days": int(await db.setting("story_days") or 7),
                "insta": await db.main_insta(), "name": c["name"]}

    @app.post("/api/giveaway/join")
    async def giveaway_join(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        if not c:
            return err("Avval bolani qo'shing.")
        g = await db.giveaway_active()
        if not g or g["ends_at"] < now().strftime("%Y-%m-%d %H:%M"):
            return err("Konkurs yakunlangan.")
        if g["need_follow"]:
            accs = [a for a in await db.social_accounts() if a["net"] == "instagram"] or await db.social_accounts()
            claimed = await db.social_claimed(p["tg_id"])
            miss = [a for a in accs if f"acc:{a['id']}" not in claimed]
            if miss:
                return err("Avval sahifalarimizga obuna bo'ling: " + ", ".join("@" + a["handle"].lstrip("@") for a in miss))
        await db.giveaway_join(g["id"], p["tg_id"], c["id"])
        n = (await db.one("SELECT COUNT(*) c FROM giveaway_entries WHERE giveaway_id=?", g["id"]))["c"]
        return {"ok": True, "n": n}

    @app.post("/api/story")
    async def story_upload(request: Request):
        """Bolaning rasmi (bezatilgan) — Telegram/Instagram storyga ulashish uchun ochiq havola."""
        p, _, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        d = await body(request)
        raw = str(d.get("img", ""))
        if not raw.startswith("data:image/jpeg;base64,"):
            return err("Rasm topilmadi")
        import base64
        try:
            data = base64.b64decode(raw.split(",", 1)[1])
        except Exception:
            return err("Rasm buzilgan")
        if len(data) > 3 * 1024 * 1024:
            return err("Rasm juda katta")
        sid, key = await db.save_story(p["tg_id"], data)
        host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
        return {"ok": True, "url": f"https://{host}/api/story/{sid}/{key}.jpg"}

    @app.get("/api/story/{sid}/{key}.jpg")
    async def story_file(sid: int, key: str):
        r = await db.one("SELECT data, key FROM stories WHERE id=?", sid)
        if not r or r["key"] != key:
            return Response(status_code=404)
        return Response(r["data"], media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})

    @app.post("/api/share/done")
    async def share_done(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        got = await db.social_claim(p["tg_id"], c["id"], f"share:{now().date().isoformat()}",
                                    int(await db.setting("share_bonus") or 0))
        return {"ok": True, "stars_added": got, "stars": (await db.child(c["id"]))["stars"]}

    # ---------- bosh ekran qatorlari ----------
    @app.get("/api/home")
    async def home(request: Request):
        p, c, age = await child_ctx(request)
        if not p:
            return err("auth", 401)
        banners = [{"id": b["id"], "title": b["title"], "text": b["text"] or "", "link": b["link"] or "",
                    "img": img_url("banner", b)} for b in await db.banners()]
        if not c:
            return {"ok": True, "banners": banners, "recent": [], "cont": [], "streak": 0, "bonus": 0,
                    **await social_home(p)}
        streak, bonus = await db.touch_day(c["id"])
        recent = []
        if await db.setting("show_recent") == "1":
            for r in await db.recent(c["id"], age, p["tg_id"]):
                o = item_out(r)
                o["pos"] = r["pos"] or 0
                recent.append(o)
        cont = [item_out(r) for r in await db.continue_series(c["id"], age, p["tg_id"])] \
            if await db.setting("show_continue") == "1" else []
        child = await db.child(c["id"])
        return {"ok": True, "banners": banners, **await social_home(p), "recent": recent, "cont": cont, "streak": streak, "bonus": bonus,
                "chat_unread": await db.chat_unread_parent(p["tg_id"]),
                "stars": child["stars"], "level": level_of(child["total_stars"]), "avatar": av_of(child),
                "av_pics": {k: {i: e for i, e, _ in v} for k, v in AVATAR.items()}}

    @app.get("/api/favorites")
    async def favorites(request: Request):
        p, c, age = await child_ctx(request)
        if not p:
            return err("auth", 401)
        rows = await db.favorites(c["id"], age, p["tg_id"]) if c else []
        return {"ok": True, "items": [item_out(r) for r in rows]}

    @app.get("/api/search")
    async def search(request: Request, q: str = ""):
        p, c, age = await child_ctx(request)
        if not p:
            return err("auth", 401)
        rows = await db.search(q[:60], age, p["tg_id"]) if c else []
        return {"ok": True, "items": [item_out(r) for r in rows]}

    @app.post("/api/pos")
    async def save_pos(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        d = await body(request)
        try:
            await db.save_pos(int(d.get("view_id", 0)), c["id"], float(d.get("pos", 0)))
        except (TypeError, ValueError):
            return err("Xato so'rov")
        return {"ok": True}

    # ---------- daraja va nishonlar ----------
    @app.get("/api/profile")
    async def profile(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        st = await db.child_stats(c["id"])
        child = await db.child(c["id"])
        badges = []
        for bid, title, desc, color, fn, need in BADGES:
            cur = int(fn(st))
            badges.append({"id": bid, "title": title, "desc": desc, "color": color, "cur": min(cur, need),
                           "need": need, "done": cur >= need})
        return {"ok": True, "level": level_of(child["total_stars"]), "streak": await db.streak(c["id"]),
                "best_streak": st["best_streak"], "badges": badges,
                "streak_tiers": [{"days": a, "stars": b} for a, b in
                                 sorted(dict(parse_tiers(await db.setting("streak_bonus"))).items())]}

    # ---------- sovg'alar ----------
    @app.get("/api/gifts")
    async def gifts(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        items = [{"id": g["id"], "title": g["title"], "note": g["note"] or "", "stars": g["stars"],
                  "stock": g["stock"], "img": img_url("gift", g)} for g in await db.gifts_list()]
        orders = [{"code": o["code"], "title": o["title"], "issued": bool(o["issued_at"]),
                   "until": o["expires_at"][:10]} for o in await db.gift_orders(parent_id=p["tg_id"], limit=20)]
        return {"ok": True, "items": items, "orders": orders}

    @app.post("/api/gift/redeem")
    async def gift_redeem(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        d = await body(request)
        code, why = await db.redeem_gift(p["tg_id"], c["id"], int(d.get("id", 0) or 0))
        if not code:
            return err(why)
        g = await db.one("SELECT title FROM gifts WHERE id=?", int(d.get("id", 0) or 0))
        if bot:
            try:
                await bot.send_message(p["tg_id"], f"🎁 {c['name']} yulduzlarini sovg'aga almashtirdi: <b>{g['title']}</b>\n"
                                                   f"Kod: <code>{code}</code>\nKiddy Toys do'konida kassirga ko'rsating.")
            except Exception:
                pass
        return {"ok": True, "code": code, "title": g["title"], "stars": (await db.child(c["id"]))["stars"]}

    @app.get("/api/img/{kind}/{rid}")
    async def img(kind: str, rid: int):
        if kind == "art":
            r = await db.one("SELECT file_id AS image FROM contest WHERE id=? AND week_art IS NOT NULL", rid)
        else:
            table = {"gift": "gifts", "banner": "banners", "insta": "insta_posts"}.get(kind)
            if not table:
                return Response(status_code=404)
            r = await db.one(f"SELECT image FROM {table} WHERE id=?", rid)
        if not r or not r["image"]:
            return Response(status_code=404)
        src = r["image"]
        if src.startswith("http"):
            return RedirectResponse(src)
        if not bot:
            return Response(status_code=404)
        try:
            path, exp = img_cache.get(src, ("", 0))
            if exp < _time.time():
                f = await bot.get_file(src)
                path = f.file_path
                img_cache[src] = (path, _time.time() + 3000)
            data = await bot.download_file(path)
            return Response(data.read(), media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})
        except Exception as e:
            logging.warning("Rasm berilmadi: %s", e)
            return Response(status_code=502)

    # ---------- do'st taklifi ----------
    @app.get("/api/invite")
    async def invite(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        username = ""
        if bot:
            try:
                username = (await bot.me()).username
            except Exception:
                pass
        link = f"https://t.me/{username}?start={db.ref_code(p['tg_id'])}" if username else ""
        st = await db.ref_stats(p["tg_id"])
        return {"ok": True, "link": link, **st, "bonus": int(await db.setting("ref_bonus")),
                "new_bonus": int(await db.setting("ref_new_bonus"))}

    # ---------- chat: ota-ona <-> do'kon ----------
    def chat_msg(m):
        return {"id": m["id"], "sender": m["sender"], "text": m["text"] or "", "media": m["media"],
                "file_name": m["file_name"] or "", "time": m["created_at"][11:16], "date": m["created_at"][:10]}

    @app.get("/api/chat")
    async def chat_get(request: Request, after: int = 0):
        p, _, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        msgs = await db.chat_thread(p["tg_id"], after=after)
        await db.chat_mark(p["tg_id"], "parent")
        return {"ok": True, "msgs": [chat_msg(m) for m in msgs]}

    @app.post("/api/chat")
    async def chat_post(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        d = await body(request)
        text = str(d.get("text", "")).strip()[:2000]
        img = str(d.get("image", ""))
        media = fid = None
        if img:
            import base64 as _b64
            if not img.startswith("data:image/") or len(img) > 7_000_000:
                return err("Rasm juda katta (5 MB gacha).")
            if not bot:
                return err("Bot ulanmagan")
            from aiogram.types import BufferedInputFile
            import config as _cfg
            import os as _os
            storage = int(_os.getenv("STORAGE_CHAT_ID") or next(iter(_cfg.ADMIN_IDS), 0) or p["tg_id"])
            try:
                raw = _b64.b64decode(img.split(",", 1)[1])
                sm = await bot.send_photo(storage, BufferedInputFile(raw, filename="rasm.jpg"),
                                          caption=f"💬 Chat rasmi: {p['full_name'] or p['tg_id']} #c{p['tg_id']}")
                media, fid = "photo", sm.photo[-1].file_id
            except Exception as e:
                return err(f"Rasm yuborilmadi: {e}")
        if not text and not media:
            return err("Xabar bo'sh")
        prev = await db.one("SELECT 1 FROM chat WHERE parent_id=? AND sender='parent' AND created_at>?",
                            p["tg_id"], (now() - __import__("datetime").timedelta(seconds=2)).strftime("%Y-%m-%d %H:%M:%S"))
        if prev and not media:
            return err("Biroz kuting...")
        mid = await db.chat_add(p["tg_id"], "parent", text or None, media, fid, None, via="app")
        if bot:
            from handlers.support import notify_admins
            try:
                await notify_admins(bot, db, p["tg_id"], None, (text or "") + (" [rasm]" if media else ""), "app")
            except Exception as e:
                logging.info("Chat bildirishnomasi: %s", e)
        m = await db.one("SELECT * FROM chat WHERE id=?", mid)
        return {"ok": True, "msg": chat_msg(m)}

    @app.get("/api/chat/file/{mid}")
    async def chat_file(request: Request, mid: int):
        p, _, _ = await child_ctx(request)
        if not p or not bot:
            return Response(status_code=401)
        m = await db.one("SELECT * FROM chat WHERE id=? AND parent_id=?", mid, p["tg_id"])
        if not m or not m["file_id"]:
            return Response(status_code=404)
        from admin_panel.chat import stream_file
        return await stream_file(bot, m)

    # ---------- do'kon: QR tashrif va ma'lumot ----------
    @app.post("/api/checkin")
    async def checkin(request: Request):
        p, c, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        d = await body(request)
        raw = str(d.get("code", ""))[:300]
        m = __import__("re").search(r"qr_([A-Za-z0-9]+)", raw)
        stars, text = await db.checkin(p["tg_id"], c["id"] if c else None, m.group(0) if m else raw)
        return {"ok": True, "stars_added": stars, "text": text,
                "stars": (await db.child(c["id"]))["stars"] if c else 0}

    @app.get("/api/store")
    async def store(request: Request):
        p, _, _ = await child_ctx(request)
        if not p:
            return err("auth", 401)
        return {"ok": True, **await db.store_info(), "checkin_stars": int(await db.setting("checkin_stars")),
                "checkin_days": int(await db.setting("checkin_days"))}

    # ---------- savollar ----------
    @app.get("/api/quiz")
    async def quiz(request: Request, id: int = 0):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        it = await db.get_content(id)
        if not it:
            return err("Topilmadi", 404)
        rows = await db.quiz_for(it)
        done = {r["quiz_id"]: r["ok"] for r in await db.all(
            "SELECT quiz_id, ok FROM quiz_done WHERE child_id=?", c["id"])}
        return {"ok": True, "items": [{"id": q["id"], "q": q["q"], "opts": [x for x in (
            ("a", q["a"]), ("b", q["b"]), ("c", q["c"])) if x[1]], "done": q["id"] in done} for q in rows],
            "stars": int(await db.setting("quiz_stars"))}

    @app.post("/api/quiz/answer")
    async def quiz_answer(request: Request):
        p, c, _ = await child_ctx(request)
        if not p or not c:
            return err("auth", 401)
        d = await body(request)
        r = await db.answer_quiz(c["id"], int(d.get("id", 0) or 0), str(d.get("choice", ""))[:1])
        if r is None:
            return err("Topilmadi", 404)
        return {"ok": True, **r, "total": (await db.child(c["id"]))["stars"]}
