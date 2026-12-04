"""Instagram postlari, obuna bonusi va story ulashish sinovi. python -m tests.test_social"""
import asyncio
import base64
import os
import sys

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
    await db.connect()
    bot = FakeBot()
    app = create_miniapp(db, bot, TOKEN)
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")
    H = {"X-Init-Data": init_data(501)}
    await c.get("/api/me", headers=H)
    await db.add_child(501, "Ali", "2019-05-05")

    h = (await c.get("/api/home", headers=H)).json()
    check(h["follow"] and h["follow"]["net"] == "instagram" and h["follow"]["bonus"] == 20, "bosh ekranda obuna bloki")
    check(h["insta"] == [], "post yo'q")

    await db.run("INSERT INTO insta_posts (url, code, kind, title, sort) VALUES (?,?,?,?,?)",
                 "https://www.instagram.com/reel/ABC123/", "ABC123", "reel", "Yangi", 0)
    h = (await c.get("/api/home", headers=H)).json()
    check(len(h["insta"]) == 1 and h["insta"][0]["code"] == "ABC123", "post bosh ekranda")
    await db.set_setting("show_insta", "0")
    check((await c.get("/api/home", headers=H)).json()["insta"] == [], "o'chirilsa ko'rinmaydi")
    await db.set_setting("show_insta", "1")

    r = await c.post("/api/social/claim", json={"net": "instagram"}, headers=H)
    check(r.status_code == 400, "ochmasdan bonus olinmaydi")
    await c.post("/api/social/open", json={"net": "instagram"}, headers=H)
    r = await c.post("/api/social/claim", json={"net": "instagram"}, headers=H)
    check(r.status_code == 400, "darhol bonus olinmaydi (kutish kerak)")
    import time as _t
    real = _t.time
    _t.time = lambda: real() + 20
    try:
        r = (await c.post("/api/social/claim", json={"net": "instagram"}, headers=H)).json()
        check(r["ok"] and r["stars_added"] == 20, "Instagram bonusi +20", r)
        r = (await c.post("/api/social/claim", json={"net": "instagram"}, headers=H)).json()
        check(r["again"] and r["stars_added"] == 0, "ikkinchi marta berilmaydi")
    finally:
        _t.time = real
    check((await db.child((await db.active_child(501))["id"]))["stars"] == 20, "yulduz qo'shildi")

    h = (await c.get("/api/home", headers=H)).json()
    check(h["follow"] is None, "kanal yo'q: obuna bloki yo'qoladi")
    await db.set_setting("tg_channel", "@kiddytoys")
    h = (await c.get("/api/home", headers=H)).json()
    check(h["follow"]["net"] == "telegram", "endi Telegram kanal taklif qilinadi")
    r = await c.post("/api/social/claim", json={"net": "telegram"}, headers=H)
    check(r.status_code == 400 and "obuna" in r.json()["error"], "obunasiz kanal bonusi berilmaydi")
    bot.members.add(501)
    r = (await c.post("/api/social/claim", json={"net": "telegram"}, headers=H)).json()
    check(r["stars_added"] == 15, "kanal obunasi tekshirildi: +15")

    s = (await c.get("/api/social", headers=H)).json()
    check(s["claimed"]["instagram"] and s["claimed"]["telegram"] and len(s["posts"]) == 1, "/api/social holati")

    jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0fakejpeg").decode()
    r = (await c.post("/api/story", json={"img": jpg}, headers=H)).json()
    check(r["ok"] and r["url"].startswith("https://t/api/story/"), "story rasmi saqlandi", r)
    path = r["url"].replace("https://t", "")
    f = await c.get(path)
    check(f.status_code == 200 and f.content.startswith(b"\xff\xd8"), "story havolasi ochiladi")
    check((await c.get(path.replace(".jpg", "x.jpg"))).status_code == 404, "noto'g'ri kalit -> 404")
    r = (await c.post("/api/share/done", json={}, headers=H)).json()
    check(r["stars_added"] == 3, "ulashish bonusi +3")
    r = (await c.post("/api/share/done", json={}, headers=H)).json()
    check(r["stars_added"] == 0, "bir kunda bir marta")
    check((await db.social_stats()) == {"instagram": 1, "telegram": 1, "share": 1}, "statistika")
    print("HAMMASI OK")
    await db.conn.close()

asyncio.run(main())
