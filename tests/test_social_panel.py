"""Panel: ijtimoiy tarmoqlar sahifasi. python -m tests.test_social_panel"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = "/tmp/kiddy_socpanel_test.db"
os.environ["ADMIN_IDS"] = "999"
os.environ["PANEL_SECRET"] = "test-secret"
if os.path.exists("/tmp/kiddy_socpanel_test.db"):
    os.remove("/tmp/kiddy_socpanel_test.db")

import httpx  # noqa: E402

import db as dbm  # noqa: E402
from admin_panel.app import create_app  # noqa: E402
from tests.test_panel import H, FakeBot, check, token  # noqa: E402


async def main():
    db = dbm.DB(os.environ["DB_PATH"])
    await db.connect()
    bot = FakeBot()
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(db, bot)), base_url="http://t",
                          follow_redirects=True)
    await c.post("/setup", data={"username": "ikromov", "full_name": "Ikromov", "password": "kiddy2026"})
    await db.ensure_parent(111, "Aziz")
    ali = await db.add_child(111, "Ali", "2020-03-15")

    r = await c.get("/social")
    check(r.status_code == 200 and "Sahifalarimiz" in H(r) and "@kiddytoys_uz" in H(r), "sahifa ochildi", r.text[:300])
    t = token(r.text)
    r = await c.post("/social/account/add", data={"token": t, "net": "instagram",
                                                  "handle": "https://www.instagram.com/kiddytoys_kokand/?hl=ru", "bonus": "15"})
    check("Instagram sahifasi qo'shildi" in H(r), "2-Instagram havola orqali qo'shildi", H(r)[:400])
    check([a["handle"] for a in await db.social_accounts()] == ["kiddytoys_uz", "kiddytoys_kokand"], "ikkita sahifa")
    r = await c.post("/social/account/add", data={"token": t, "net": "instagram", "handle": "KiddyToys_Kokand"})
    check("allaqachon" in H(r), "takror sahifa rad etildi")
    r = await c.post("/social/account/add", data={"token": t, "net": "tiktok", "handle": "@kiddy.toys", "bonus": "10"})
    check("TikTok sahifasi qo'shildi" in H(r), "TikTok qo'shildi")
    acc2 = (await db.one("SELECT id FROM social_accounts WHERE handle='kiddytoys_kokand'"))["id"]
    await c.post(f"/social/account/{acc2}/bonus", data={"token": t, "bonus": "25"})
    check((await db.one("SELECT bonus FROM social_accounts WHERE id=?", acc2))["bonus"] == 25, "bonus o'zgardi")

    r = await c.post("/social/add", data={"token": t, "url": "https://www.instagram.com/kiddytoys_kokand/reel/DXy12_a/?igsh=1",
                                          "title": "Yangi", "account_id": str(acc2)})
    p = await db.one("SELECT * FROM insta_posts")
    check(p and p["code"] == "DXy12_a" and p["kind"] == "reel" and p["account_id"] == acc2, "post qo'shildi", H(r)[:300])
    r = await c.post("/social/add", data={"token": t, "url": "https://example.com/x"})
    check("havolasini kiriting" in H(r), "noto'g'ri havola rad etildi")

    r = await c.post("/social/word/add", data={"token": t, "word": "qorbobo", "stars": "12", "note": "Yangi yil"})
    check("«QORBOBO» qo'shildi" in H(r), "maxfiy so'z qo'shildi")
    r = await c.post("/social/word/add", data={"token": t, "word": "QorBobo"})
    check("allaqachon faol" in H(r), "takror so'z rad etildi")

    r = await c.post("/social/give/add", data={"token": t, "title": "Yangi yil", "prize": "LEGO",
                                               "ends": "2000-01-01T10:00", "need_follow": "1"})
    check("kelajakdagi" in H(r), "o'tgan sana rad etildi")
    r = await c.post("/social/give/add", data={"token": t, "title": "Yangi yil", "prize": "LEGO",
                                               "ends": "2099-01-01T10:00", "need_follow": "1"})
    check("Konkurs boshlandi" in H(r), "konkurs boshlandi")
    g = await db.giveaway_active()
    r = await c.post(f"/social/give/{g['id']}/draw", data={"token": t})
    check("qatnashchi yo'q" in H(r), "qatnashchisiz g'olib yo'q")
    await db.giveaway_join(g["id"], 111, ali)
    bot.sent.clear()
    r = await c.post(f"/social/give/{g['id']}/draw", data={"token": t})
    check("G'olib: Ali" in H(r) and bot.sent and "LEGO" in bot.sent[0][1], "g'olib aniqlandi va xabar ketdi", H(r)[:300])
    check("Kiddy TV'da bu hafta" in H(r), "haftalik Reels matni bor")

    cid = await db.run("INSERT INTO contest (parent_id, child_id, file_id, created_at) VALUES (111,?,?,?)",
                       ali, "F1", dbm.iso(dbm.now()))
    r = await c.get("/contest")
    check("Haftaning rasmi" in H(r) and "Instagram uchun yuklab olish" in H(r), "tanlovda tugmalar")
    bot.sent.clear()
    before = (await db.child(ali))["stars"]
    r = await c.post(f"/contest/{cid}/weekart", data={"token": token(r.text)})
    check((await db.child(ali))["stars"] == before + 30 and bot.sent and "Haftaning rasmi" in bot.sent[0][1],
          "haftaning rasmi: +30 va xabar", bot.sent)
    await c.post(f"/contest/{cid}/weekart", data={"token": t})
    check((await db.child(ali))["stars"] == before + 30, "ikkinchi marta bonus yo'q")
    # havolalar va bio
    r = await c.get("/social")
    t = token(r.text)
    check("Instagram bio sahifasi" in H(r) and "start=s_bio" in H(r), "bio havolasi ro'yxatda")
    r = await c.post("/social/link/add", data={"token": t, "code": "IG Kokand", "title": "Bio"})
    check("start=s_ig_kokand" in H(r), "havola yaratildi", H(r)[:300])
    c2 = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(db, bot)), base_url="http://t")
    r = await c2.get("/bio")
    check(r.status_code == 200 and "start=s_bio" in r.text and "instagram.com/kiddytoys_uz" in r.text, "bio sahifa ochiq", r.text[:300])
    check("Konkurs: LEGO" not in r.text, "yakunlangan konkurs bio'da yo'q")

    # story kodi kassada
    await db.run("INSERT INTO story_codes (code, parent_id, child_id, created_at) VALUES ('ST-1234',111,?,?)",
                 ali, dbm.iso(dbm.now()))
    r = await c.get("/gifts")
    check("Story qildi" in H(r), "sovg'alar sahifasida story formasi")
    bot.sent.clear()
    before = (await db.child(ali))["stars"]
    r = await c.post("/story/approve", data={"token": token(r.text), "code": "st-1234"})
    check("Tasdiqlandi: Ali" in H(r) and (await db.child(ali))["stars"] == before + 25 and bot.sent, "story tasdiqlandi")
    r = await c.post("/story/approve", data={"token": t, "code": "ST-1234"})
    check("allaqachon" in H(r), "takror tasdiq yo'q")

    # tug'ilgan kun posti
    await db.run("INSERT INTO bday_posts (child_id, year, parent_id, status, photo, created_at) VALUES (?,?,?,?,?,?)",
                 ali, 2027, 111, "photo", "PH1", dbm.iso(dbm.now()))
    r = await c.get("/social")
    check("Ali tabrigi" in H(r) and "Joylandi" in H(r), "tug'ilgan kun ro'yxatda")
    r = await c.get(f"/bday/{ali}/2027.png")
    check(r.status_code == 200 and r.content[:4] == b"\x89PNG", "tabrik rasmi yasaldi")
    bot.sent.clear()
    await c.post(f"/bday/{ali}/2027/done", data={"token": t})
    check((await db.one("SELECT status FROM bday_posts WHERE child_id=?", ali))["status"] == "done" and bot.sent,
          "joylandi, oilaga xabar")
    r = await c.get("/social/reyting.png")
    check(r.status_code == 200 and r.content[:4] == b"\x89PNG", "reyting muqovasi yasaldi")
    # ulashilgan rasmlar
    sid = await db.run("INSERT INTO stories (key, parent_id, data, created_at) VALUES ('k',111,?,?)",
                       b"\xff\xd8\xff\xe0x", dbm.iso(dbm.now()))
    r = await c.get("/social")
    check("Storyga ulashilgan rasmlar" in H(r) and f"/shared/{sid}.jpg" in H(r) and "Ali rasmi" in H(r), "ulashilgan rasm ro'yxatda")
    r = await c.get(f"/shared/{sid}.jpg")
    check(r.status_code == 200 and r.content.startswith(b"\xff\xd8"), "rasm ochiladi")
    check((await c2.get(f"/shared/{sid}.jpg")).status_code == 403, "kirmagan odamga ko'rinmaydi")

    # topshiriqlar sahifasi
    r = await c.get("/tasks")
    check(r.status_code == 200 and "Kitob o'qi" in H(r) and "Ingliz tili mini-darslari" in H(r), "topshiriqlar sahifasi")
    t = token(r.text)
    r = await c.post("/tasks/add", data={"token": t, "title": "Gullarga suv quy", "stars": "7", "age_min": "8", "age_max": "3"})
    row = await db.one("SELECT * FROM tasks WHERE title='Gullarga suv quy'")
    check(row and row["stars"] == 7 and (row["age_min"], row["age_max"]) == (3, 8), "topshiriq qo'shildi (yosh tartiblandi)")
    await c.post(f"/tasks/{row['id']}/toggle", data={"token": t})
    check((await db.one("SELECT active FROM tasks WHERE id=?", row["id"]))["active"] == 0, "o'chirildi")
    await c.post("/tasks/settings", data={"token": t, "tasks_bonus": "30", "eng_stars": "3"})
    check(await db.setting("tasks_bonus") == "30" and await db.setting("eng_stars") == "3", "sozlamalar saqlandi")
    print("HAMMASI OK")

asyncio.run(main())
os._exit(0)
