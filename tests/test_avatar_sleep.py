"""Qahramon va uyqu ertagi. python -m tests.test_avatar_sleep"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = "/tmp/kiddy_avsleep_test.db"
if os.path.exists("/tmp/kiddy_avsleep_test.db"):
    os.remove("/tmp/kiddy_avsleep_test.db")

import httpx  # noqa: E402

import db as dbm  # noqa: E402
from miniapp.api import create_miniapp  # noqa: E402
from tests.test_miniapp import TOKEN, check, init_data  # noqa: E402


async def main():
    db = dbm.DB(os.environ["DB_PATH"])
    await db.connect()
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_miniapp(db, None, TOKEN)), base_url="http://t")
    H = {"X-Init-Data": init_data(501)}
    await c.get("/api/me", headers=H)
    await db.add_child(501, "Ali", "2019-05-05")
    kid = (await db.active_child(501))["id"]

    r = (await c.get("/api/avatar", headers=H)).json()
    check(r["avatar"] == {"hero": "bear", "hat": "none", "glasses": "none", "bg": "sky"} and r["total"] == 0, "boshlang'ich qahramon")
    lion = next(x for x in r["catalog"]["hero"] if x["id"] == "lion")
    check(lion["need"] == 100 and not lion["open"], "sher 100 yulduzda")
    rr = await c.post("/api/avatar", json={"hero": "lion"}, headers=H)
    check(rr.status_code == 400 and "100" in rr.json()["error"], "yulduz yetmasa ochilmaydi")
    check((await c.post("/api/avatar", json={"hero": "dragon"}, headers=H)).status_code == 400, "noma'lum narsa rad")
    await db.add_stars(kid, 120)
    await db.run("UPDATE children SET stars=10 WHERE id=?", kid)  # sovg'aga sarflagan bo'lsa ham
    r = (await c.post("/api/avatar", json={"hero": "lion", "hat": "cap", "bg": "night"}, headers=H)).json()
    check(r["ok"] and r["avatar"]["hero"] == "lion", "jami 120 yulduz: sher ochildi (sarflangan yulduz hisobga olinmaydi)")
    check((await db.child(kid))["stars"] == 10, "yulduz sarflanmadi")
    h = (await c.get("/api/home", headers=H)).json()
    check(h["avatar"]["hero"] == "lion" and h["av_pics"]["hero"]["lion"] == "🦁", "bosh ekranda qahramon")

    for i, (sr, t) in enumerate([("Aqlvoy ertaklari", "A"), ("Lulla — uxlash oldidan", "L1"), ("Lulla — uxlash oldidan", "L2")]):
        await db.run("INSERT INTO content (kind, title, source_type, source, age_min, age_max, minutes, active, series, created_at) "
                     "VALUES ('audio',?,'youtube',?,0,14,10,1,?,?)", t, f"https://youtu.be/abcdefghij{i}", sr, dbm.iso(dbm.now()))
    r = (await c.get("/api/sleep", headers=H)).json()
    check(len(r["items"]) == 3 and r["items"][0]["series"].startswith("Lulla") and r["items"][2]["title"] == "A", "uyqu ertaklari: Lulla birinchi", r)
    # uxlash vaqti: ruxsat bo'lsa ochiladi, o'chirilsa yo'q
    await db.set_parent(501, sleep_on=1, sleep_from="00:00", sleep_to="23:59")
    check((await c.get("/api/sleep", headers=H)).status_code == 200, "uxlash vaqtida ham uyqu ertagi (sukut bo'yicha)")
    await db.set_parent(501, sleep_stories=0)
    check((await c.get("/api/sleep", headers=H)).status_code == 403, "ota-ona o'chirsa — yopiq")
    print("HAMMASI OK")

asyncio.run(main())
os._exit(0)
