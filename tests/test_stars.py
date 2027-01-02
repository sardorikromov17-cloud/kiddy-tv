"""Oilalar bo'limidan yulduz berish: python tests/test_stars.py"""
import asyncio, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(DB_PATH=os.path.join(tempfile.mkdtemp(), "s.db"), ADMIN_IDS="999", PANEL_SECRET="x")
import httpx
import db as dbm
from admin_panel.app import create_app


class Bot:
    sent = []
    async def send_message(self, cid, text, **k):
        if cid == 222: raise RuntimeError("blocked")
        self.sent.append((cid, text))


async def main():
    db = dbm.DB(os.environ["DB_PATH"]); await db.connect()
    app = create_app(db, Bot())
    def client(): return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", follow_redirects=True)
    tok = lambda r: re.search(r'name="token" value="([^"]+)"', r.text).group(1)
    c = client()
    await c.post("/setup", data={"username": "admin1", "full_name": "A", "password": "kiddy2026"})
    await db.ensure_parent(111, "Aziz"); ali = await db.add_child(111, "Ali", "2020-03-15")
    await db.ensure_parent(222, "Dil"); mad = await db.add_child(222, "Madina", "2022-01-01")
    r = await c.get("/families?q=Aziz"); assert "⭐ Berish" in r.text; t = tok(r)
    u = f"/families/{ali}/stars"
    r = await c.post(u, data={"token": t, "stars": "50", "reason": "rasm <b>uchun", "q": "Aziz"})
    assert "50 yulduz" in r.text and "xabar bordi" in r.text and "q=Aziz" in str(r.url)
    await c.post(u, data={"token": t, "stars": "20"})
    k = await db.child(ali); assert k["stars"] == 70 and k["total_stars"] == 70
    assert "rasm &lt;b&gt;uchun" in Bot.sent[0][1] and len(Bot.sent) == 2
    for bad in ("0", "-5", "1001", "abc", ""):
        await c.post(u, data={"token": t, "stars": bad})
    await c.post(u, data={"token": "bad", "stars": "10"})
    assert (await db.child(ali))["stars"] == 70
    r = await c.post(f"/families/{mad}/stars", data={"token": t, "stars": "30"})
    assert (await db.child(mad))["stars"] == 30 and "yuborib bo" in r.text
    await db.add_staff("kassa1", "kiddy2026", "kassir", "K")
    k2 = client(); r = await k2.post("/login", data={"username": "kassa1", "password": "kiddy2026"})
    t2 = tok(await k2.get("/chat?p=111"))
    await k2.post(u, data={"token": t2, "stars": "100"})
    assert (await db.child(ali))["stars"] == 70
    print("stars test ok"); await db.close()
asyncio.run(main())
