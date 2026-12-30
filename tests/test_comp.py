"""200 yulduz kompensatsiya tugmasi: python tests/test_comp.py"""
import asyncio, html, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(DB_PATH=os.path.join(tempfile.mkdtemp(), "c.db"), ADMIN_IDS="999", PANEL_SECRET="x")
import httpx
import db as dbm
from admin_panel.app import create_app


class Bot:
    sent = []
    async def send_message(self, cid, text, **k):
        self.sent.append((cid, text))


async def main():
    db = dbm.DB(os.environ["DB_PATH"]); await db.connect()
    app = create_app(db, Bot())
    def client(): return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", follow_redirects=True)
    c = client()
    await c.post("/setup", data={"username": "admin1", "full_name": "A", "password": "kiddy2026"})
    await db.ensure_parent(111, "Aziz"); ali = await db.add_child(111, "Ali <b>", "2020-03-15"); vali = await db.add_child(111, "Vali", "2021-03-15")
    await db.ensure_parent(222, "Dil"); mad = await db.add_child(222, "Madina", "2022-01-01")
    r = await c.get("/chat?p=111")
    assert "200 ⭐ berish" in r.text and "<select" in r.text
    t = re.search(r'name="token" value="([^"]+)"', r.text).group(1)
    r = await c.post("/chat/comp", data={"token": "bad", "p": 111, "child_id": ali})
    assert (await db.child(ali))["stars"] == 0
    r = await c.post("/chat/comp", data={"token": t, "p": 111, "child_id": mad})       # begona bola
    assert (await db.child(mad))["stars"] == 0 and not (await db.get_parent(111))["comp_at"]
    # ikki marta bir vaqtda bosilsa ham bitta beriladi
    await asyncio.gather(*[c.post("/chat/comp", data={"token": t, "p": 111, "child_id": k}) for k in (ali, vali, ali)])
    k = [(await db.child(i)) for i in (ali, vali)]
    assert sum(x["stars"] for x in k) == 200 and sum(x["total_stars"] or 0 for x in k) == 200
    assert len(Bot.sent) == 1 and "200" in Bot.sent[0][1] and "<b>\u2019" not in Bot.sent[0][1]
    r = await c.get("/chat?p=111")
    assert "kompensatsiya berilgan" in r.text and "200 ⭐ berish" not in r.text
    # kassir bera olmaydi
    await db.add_staff("kassa1", "kiddy2026", "kassir", "K")
    k2 = client(); await k2.post("/login", data={"username": "kassa1", "password": "kiddy2026"})
    r = await k2.get("/chat?p=222"); assert "Madina" in r.text and "200 ⭐ berish" not in r.text
    t2 = re.search(r'name="token" value="([^"]+)"', r.text).group(1)
    await k2.post("/chat/comp", data={"token": t2, "p": 222, "child_id": mad})
    assert (await db.child(mad))["stars"] == 0
    print("comp test ok"); await db.close()
asyncio.run(main())
