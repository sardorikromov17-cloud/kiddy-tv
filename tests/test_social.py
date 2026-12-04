"""Ijtimoiy tarmoqlar: sahifalar, postlar, obuna bonusi, maxfiy so'z, konkurs, haftaning rasmi, story. python -m tests.test_social"""
import asyncio
import base64
import os
import sys
import time as _t

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = "/tmp/kiddy_social_test.db"
if os.path.exists("/tmp/kiddy_social_test.db"):
    os.remove("/tmp/kiddy_social_test.db")

import httpx  # noqa: E402

import db as dbm  # noqa: E402
from miniapp.api import create_miniapp  # noqa: E402
from tests.test_miniapp import TOKEN, check, init_data  # noqa: E402


class Member:
    def __init__(self, status):
        self.status = status


class FakeBot:
    def __init__(self):
        self.members = set()

    async def get_chat_member(self, chat, uid):
        return Member("member" if uid in self.members else "left")


async def main():
    db = dbm.DB(os.environ["DB_PATH"])
    # eski sozlama -> sahifalar ro'yxatiga ko'chishi
    await db.connect()
    check(len(await db.social_accounts()) == 1, "yangi bazada asosiy Instagram sahifa o'zi qo'shiladi")
    await db.run("DELETE FROM social_accounts")
    await db.set_setting("social_migrated", "")
    await db.set_setting("tg_channel", "@kiddytoys")
    await db.run("INSERT INTO social_claims (parent_id, net, child_id, stars) VALUES (9,'instagram',NULL,20)")
    await db.migrate_social()
    accs = await db.social_accounts()
    check([(a["net"], a["handle"]) for a in accs] == [("instagram", "kiddytoys_uz"), ("telegram", "@kiddytoys")],
          "eski sozlama sahifalarga ko'chdi", [dict(a) for a in accs])
    check(await db.social_claimed(9) and f"acc:{accs[0]['id']}" in await db.social_claimed(9), "eski bonus saqlandi")
    ig1, tgc = accs[0]["id"], accs[1]["id"]
    ig2 = await db.run("INSERT INTO social_accounts (net, handle, bonus, sort) VALUES ('instagram','kiddytoys_kokand',10,5)")

    bot = FakeBot()
    app = create_miniapp(db, bot, TOKEN)
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")
    H = {"X-Init-Data": init_data(501)}
    await c.get("/api/me", headers=H)
    await db.add_child(501, "Ali", "2019-05-05")
    kid = (await db.active_child(501))["id"]

    h = (await c.get("/api/home", headers=H)).json()
    check(h["follow"]["id"] == ig1 and h["follow"]["bonus"] == 20, "bosh ekranda birinchi sahifa taklif qilinadi")

    await db.run("INSERT INTO insta_posts (url, code, kind, title, sort, account_id) VALUES (?,?,?,?,?,?)",
                 "https://www.instagram.com/reel/ABC123/", "ABC123", "reel", "Yangi", 0, ig2)
    h = (await c.get("/api/home", headers=H)).json()
    check(h["insta"][0]["handle"] == "kiddytoys_kokand", "post sahifa nomi bilan")

    r = await c.post("/api/social/claim", json={"id": ig1}, headers=H)
    check(r.status_code == 400, "ochmasdan bonus olinmaydi")
    await c.post("/api/social/open", json={"id": ig1}, headers=H)
    check((await c.post("/api/social/claim", json={"id": ig1}, headers=H)).status_code == 400, "darhol olinmaydi")
    real = _t.time
    _t.time = lambda: real() + 20
    try:
        r = (await c.post("/api/social/claim", json={"id": ig1}, headers=H)).json()
        check(r["stars_added"] == 20, "1-sahifa bonusi +20", r)
        check((await c.post("/api/social/claim", json={"id": ig1}, headers=H)).json()["again"], "takror berilmaydi")
    finally:
        _t.time = real
    h = (await c.get("/api/home", headers=H)).json()
    check(h["follow"]["id"] == tgc, "endi keyingi sahifa taklif qilinadi")
    check((await c.post("/api/social/claim", json={"id": tgc}, headers=H)).status_code == 400, "kanalga obunasiz yo'q")
    bot.members.add(501)
    check((await c.post("/api/social/claim", json={"id": tgc}, headers=H)).json()["stars_added"] == 15, "kanal +15")

    # konkurs: 2-Instagram sahifaga obuna shart
    await db.run("INSERT INTO giveaways (title, prize, ends_at, need_follow) VALUES ('Yangi yil','LEGO','2099-01-01 10:00',1)")
    s = (await c.get("/api/social", headers=H)).json()
    check(s["give"] and not s["give"]["joined"], "konkurs ko'rinadi")
    r = await c.post("/api/giveaway/join", json={}, headers=H)
    check(r.status_code == 400 and "kiddytoys_kokand" in r.json()["error"], "obunasiz qatnasha olmaydi", r.text)
    await c.post("/api/social/open", json={"id": ig2}, headers=H)
    _t.time = lambda: real() + 20
    try:
        await c.post("/api/social/claim", json={"id": ig2}, headers=H)
    finally:
        _t.time = real
    r = (await c.post("/api/giveaway/join", json={}, headers=H)).json()
    check(r["ok"] and r["n"] == 1, "konkursga qo'shildi")
    s = (await c.get("/api/social", headers=H)).json()
    check(s["give"]["tickets"] == 1 and s["give"]["friends"] == [], "1 ta chipta")
    # do'st konkurs vaqtida keldi va bolasini qo'shdi -> +1 chipta
    await db.run("UPDATE giveaways SET created_at=?", dbm.iso(dbm.now() - __import__("datetime").timedelta(minutes=5)))
    await db.register_referral(601, "Dilnoza Karimova", db.ref_code(501))
    await db.add_child(601, "Madina", "2020-02-02")
    await db.settle_referral(601)
    s = (await c.get("/api/social", headers=H)).json()
    check(s["give"]["tickets"] == 2 and s["give"]["friends"][0] == {"name": "Dilnoza", "child": "Madina"},
          "do'st uchun +1 chipta", s["give"])
    await c.post("/api/giveaway/join", json={}, headers=H)
    check((await db.one("SELECT COUNT(*) c FROM giveaway_entries"))["c"] == 1, "bir oila bir marta")
    g = await db.giveaway_active()
    w = await db.giveaway_draw(g["id"])
    check(w["parent_id"] == 501, "g'olib aniqlandi")
    s = (await c.get("/api/social", headers=H)).json()
    check(s["give"]["winner"] == "Ali" and s["give"]["me_won"], "g'olib ilovada ko'rinadi", s["give"])

    # do'konda story kodi
    r = (await c.get("/api/storycode", headers=H)).json()
    check(r["code"].startswith("ST-") and r["bonus"] == 25, "story kodi berildi", r)
    check((await c.get("/api/storycode", headers=H)).json()["code"] == r["code"], "kod o'zgarmaydi")
    st, row = await db.story_approve(r["code"].replace("ST-", ""), "kassir1")
    check(st == "ok" and row["stars"] == 25, "kassir tasdiqladi (+25)")
    check((await db.story_approve(r["code"], "kassir1"))[0] == "used", "ikki marta tasdiqlanmaydi")
    r2 = (await c.get("/api/storycode", headers=H)).json()
    check(r2["code"] is None and r2["next"], "bir haftada bir marta", r2)

    # havola kuzatuvi
    await db.run("INSERT INTO track_links (code, title) VALUES ('ig_kokand','test')")
    await db.ensure_parent(901, "Yangi")
    await db.set_source(901, "ig_kokand")
    await db.set_source(901, "bio")
    await db.set_source(902, "yoq")
    st = {r["code"]: (r["came"], r["kids"]) for r in await db.track_stats()}
    check(st["ig_kokand"] == (1, 0) and st["bio"] == (0, 0), "manba bir marta yoziladi", st)
    await db.add_child(901, "Bek", "2019-01-01")
    check({r["code"]: r["kids"] for r in await db.track_stats()}["ig_kokand"] == 1, "bola qo'shgani sanaldi")

    # haftalik reyting
    top = await db.week_top()
    check(top[0]["name"] == "Ali" and top[0]["w"] > 0, "haftalik reytingda birinchi", [dict(t) for t in top])

    # maxfiy so'z
    await db.run("INSERT INTO secret_words (word, stars) VALUES ('QORBOBO', 10)")
    check((await c.get("/api/social", headers=H)).json()["words"], "maxfiy so'z maydoni yoqildi")
    check((await c.post("/api/word", json={"word": "qorbob"}, headers=H)).status_code == 400, "noto'g'ri so'z")
    before = (await db.child(kid))["stars"]
    r = (await c.post("/api/word", json={"word": " qor-bobo "}, headers=H)).json()
    check(r["stars_added"] == 10 and (await db.child(kid))["stars"] == before + 10, "so'z topildi +10", r)
    check((await c.post("/api/word", json={"word": "QORBOBO"}, headers=H)).json()["used"], "ikkinchi marta yo'q")
    for _ in range(8):
        await c.post("/api/word", json={"word": "xato"}, headers=H)
    check((await c.post("/api/word", json={"word": "xato"}, headers=H)).status_code == 429, "ko'p urinish cheklanadi")
    await db.run("INSERT INTO secret_words (word, stars, expires_at) VALUES ('ESKI', 5, '2000-01-01 00:00:00')")
    H2 = {"X-Init-Data": init_data(777)}
    await c.get("/api/me", headers=H2)
    await db.add_child(777, "Vali", "2018-01-01")
    check((await c.post("/api/word", json={"word": "ESKI"}, headers=H2)).status_code == 400, "muddati o'tgan so'z")

    # haftaning rasmi
    cid = await db.run("INSERT INTO contest (parent_id, child_id, file_id, created_at, week_art) VALUES (501,?,?,?,?)",
                       kid, "FILE1", dbm.iso(dbm.now()), dbm.iso(dbm.now()))
    h = (await c.get("/api/home", headers=H)).json()
    check(h["art"] and h["art"]["id"] == cid and h["art"]["name"] == "Ali", "haftaning rasmi bosh ekranda")

    # story
    jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0fakejpeg").decode()
    r = (await c.post("/api/story", json={"img": jpg}, headers=H)).json()
    path = r["url"].replace("https://t", "")
    check((await c.get(path)).status_code == 200, "story havolasi ochiladi")
    check((await c.get(path.replace(".jpg", "x.jpg"))).status_code == 404, "noto'g'ri kalit -> 404")
    check((await c.post("/api/share/done", json={}, headers=H)).json()["stars_added"] == 3, "ulashish +3")
    check((await c.post("/api/share/done", json={}, headers=H)).json()["stars_added"] == 0, "kuniga bir marta")
    print("HAMMASI OK")
    await db.conn.close()

asyncio.run(main())
