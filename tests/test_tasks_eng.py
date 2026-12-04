"""Oilaviy topshiriqlar va ingliz tili. python -m tests.test_tasks_eng"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = "/tmp/kiddy_tasks_test.db"
if os.path.exists("/tmp/kiddy_tasks_test.db"):
    os.remove("/tmp/kiddy_tasks_test.db")

import httpx  # noqa: E402

import db as dbm  # noqa: E402
from miniapp.api import create_miniapp  # noqa: E402
from tests.test_miniapp import TOKEN, check, init_data  # noqa: E402


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, uid, text, **k):
        self.sent.append((uid, text, k.get("reply_markup")))

    async def me(self):
        class M:
            username = "kiddytvbot"
        return M()


async def main():
    db = dbm.DB(os.environ["DB_PATH"])
    await db.connect()
    check(len(await db.all("SELECT * FROM tasks WHERE active=1")) == 4, "4 ta tayyor topshiriq faol")
    bot = FakeBot()
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_miniapp(db, bot, TOKEN)), base_url="http://t")
    H = {"X-Init-Data": init_data(501)}
    await c.get("/api/me", headers=H)
    await db.add_child(501, "Ali", "2019-05-05")
    kid = (await db.active_child(501))["id"]

    r = (await c.get("/api/tasks", headers=H)).json()
    check(len(r["items"]) == 4 and r["done"] == 0, "ilovada 4 ta topshiriq", r)
    t1 = r["items"][0]
    r = (await c.post("/api/tasks/done", json={"id": t1["id"]}, headers=H)).json()
    check(r["ok"] and r["sent"] and "Tasdiqlash" in str(bot.sent[-1][2]), "ota-onaga tasdiqlash tugmasi ketdi")
    check((await c.post("/api/tasks/done", json={"id": t1["id"]}, headers=H)).status_code == 400, "ikki marta yuborilmaydi")
    did = int(bot.sent[-1][2].inline_keyboard[0][0].callback_data.split(":")[2])
    check((await db.task_decide(did, 999, True))[0] == "old", "boshqa odam tasdiqlay olmaydi")
    st, row, bonus = await db.task_decide(did, 501, True)
    check(st == "ok" and (await db.child(kid))["stars"] == t1["stars"], "tasdiqlandi, yulduz tushdi")
    check((await db.task_decide(did, 501, True))[0] == "old", "qayta tasdiq yo'q")
    # rad etilsa qayta yuborsa bo'ladi
    t2 = (await c.get("/api/tasks", headers=H)).json()["items"][1]
    await c.post("/api/tasks/done", json={"id": t2["id"]}, headers=H)
    d2 = int(bot.sent[-1][2].inline_keyboard[0][0].callback_data.split(":")[2])
    await db.task_decide(d2, 501, False)
    check((await c.post("/api/tasks/done", json={"id": t2["id"]}, headers=H)).json()["ok"], "rad etilgandan keyin qayta yuboriladi")
    # hammasini bajarsa bonus
    items = (await c.get("/api/tasks", headers=H)).json()["items"]
    for it in items:
        if it["status"] == "":
            await c.post("/api/tasks/done", json={"id": it["id"]}, headers=H)
    bonus_total = 0
    for d in await db.all("SELECT id FROM task_done WHERE status='pending'"):
        bonus_total += (await db.task_decide(d["id"], 501, True))[2]
    check(bonus_total == 20, "haftalik hamma topshiriq bonusi +20", bonus_total)
    r = (await c.get("/api/tasks", headers=H)).json()
    check(r["done"] == 4, "4 / 4")

    # ingliz tili
    r = (await c.get("/api/eng", headers=H)).json()
    check(r["day"] == 1 and not r["done"] and len(r["words"]) == 5 and r["words"][0]["en"] == "apple", "1-dars", r)
    before = (await db.child(kid))["stars"]
    r = (await c.post("/api/eng/done", json={"correct": 4}, headers=H)).json()
    check(r["stars_added"] == 8 and (await db.child(kid))["stars"] == before + 8, "4 to'g'ri = +8")
    r = (await c.post("/api/eng/done", json={"correct": 5}, headers=H)).json()
    check(r["stars_added"] == 0, "kuniga bir dars uchun yulduz")
    r = (await c.get("/api/eng", headers=H)).json()
    check(r["day"] == 1 and r["done"], "bugun o'tilgan")
    await db.run("UPDATE eng_done SET date='2000-01-01'")
    r = (await c.get("/api/eng", headers=H)).json()
    check(r["day"] == 2 and not r["done"] and r["words"][0]["en"] == "pear", "ertasi kuni 2-dars")
    r = (await c.post("/api/eng/done", json={"correct": 99}, headers=H)).json()
    check(r["stars_added"] == 10, "eng ko'pi 5 ta to'g'ri hisoblanadi")
    r = (await c.get("/api/eng", headers=H)).json()
    check(len(r["topics"]) >= 20 and r["total_words"] >= 300, "20+ mavzu, 300+ so'z", (len(r["topics"]), r["total_words"]))
    nums = next(t for t in r["topics"] if t["key"] == "numbers")
    check(nums["parts"] == 4 and nums["done"] == 0, "sonlar: 4 qism")
    r = (await c.get("/api/eng/topic?key=numbers&part=3", headers=H)).json()
    check(r["words"][0]["en"] == "eleven" and r["words"][0]["pic"] == "11", "3-qism: eleven")
    check((await c.get("/api/eng/topic?key=yoq", headers=H)).status_code == 404, "noma'lum mavzu 404")
    before = (await db.child(kid))["stars"]
    r = (await c.post("/api/eng/topic/done", json={"key": "numbers", "part": 3, "correct": 5}, headers=H)).json()
    check(r["stars_added"] == 5 and (await db.child(kid))["stars"] == before + 5, "mavzu qismi +5")
    r = (await c.post("/api/eng/topic/done", json={"key": "numbers", "part": 3, "correct": 5}, headers=H)).json()
    check(r["stars_added"] == 0, "qism uchun yulduz bir marta")
    check((await c.post("/api/eng/topic/done", json={"key": "numbers", "part": 9, "correct": 5}, headers=H)).status_code == 404, "yo'q qism 404")
    r = (await c.get("/api/eng", headers=H)).json()
    check(next(t for t in r["topics"] if t["key"] == "numbers")["done"] == 1, "progress 1/4")
    print("HAMMASI OK")

asyncio.run(main())
os._exit(0)
