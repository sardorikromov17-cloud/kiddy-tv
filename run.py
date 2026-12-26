"""Bot va admin panelni birga ishga tushirish: python run.py
Panel: http://localhost:8080 (PANEL_PORT bilan o'zgartiriladi)."""
import asyncio
import hashlib
import logging
import os

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

import cloud_store
import config
from admin_panel.app import create_app
from miniapp.api import create_miniapp
from tunnel import run_tunnel
from db import DB
from handlers import admin, parent, support, user
from scheduler import run_scheduler


async def poll_forever(dp, bot):
    """Bot uzilib qolsa (internet, Telegram cheklovi) panelni to'xtatmay qayta ulanadi."""
    delay = 30
    while True:
        try:
            await dp.start_polling(bot, handle_signals=False)
            return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.warning("Bot ulana olmadi (%s). %s soniyadan keyin qayta urinadi.", str(e).splitlines()[0], delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 600)  # Telegram cheklovi bo'lsa so'rovlarni kamaytiramiz


def webhook_app(bot, dp, bot_tasks):
    """Render: Telegram xabarlari webhook orqali keladi (uxlab qolgan server ham uyg'onadi)."""
    from aiogram.types import Update
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse

    hook = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    key = hook_key(config.BOT_TOKEN)
    secret = hook_key("s" + config.BOT_TOKEN)

    @hook.post("/tg/{k}")
    async def tg(k: str, request: Request):
        if k != key or request.headers.get("x-telegram-bot-api-secret-token") != secret:
            return JSONResponse({"ok": False}, status_code=404)
        if not bot_tasks:  # bot hali ishga tushmagan (ko'chirish tugamagan)
            return JSONResponse({"ok": True})
        update = Update.model_validate(await request.json(), context={"bot": bot})
        asyncio.create_task(dp.feed_update(bot, update))
        return JSONResponse({"ok": True})

    return hook


def combined_app(panel, mini, hook=None):
    """Serverda bitta port: /api/* va /app -> Mini App, /tg/* -> Telegram webhook, qolgani -> admin panel."""
    async def app(scope, receive, send):
        path = scope.get("path", "") if scope["type"] in ("http", "websocket") else ""
        if scope["type"] == "lifespan":
            # ikkala ilovaning lifespan'i ham kerak emas (startup hodisalari yo'q)
            msg = await receive()
            await send({"type": "lifespan.startup.complete"})
            await receive()
            await send({"type": "lifespan.shutdown.complete"})
            return
        if path == "/healthz":
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/plain")]})
            await send({"type": "http.response.body", "body": b"ok"})
            return
        if hook is not None and path.startswith("/tg/"):
            await hook(scope, receive, send)
            return
        target = mini if (path.startswith("/api/") or path == "/app" or path == "/app/") else panel
        await target(scope, receive, send)
    return app


async def bootstrap(db):
    """Bulutda birinchi ishga tushishda: admin hisob va kontentni yuklash."""
    import gzip, json
    u, pw = os.getenv("ADMIN_USER", "").strip(), os.getenv("ADMIN_PASS", "").strip()
    staff_seed = os.getenv("STAFF_SEED", "").strip()  # kompyuterdagi xodimlar (parol xeshlari bilan)
    if staff_seed and await db.staff_count() == 0:
        from db import iso, now
        for r in json.loads(staff_seed):
            await db.run("INSERT INTO staff (username, full_name, pw_hash, role, created_at) VALUES (?,?,?,?,?)",
                         r["username"], r.get("full_name", ""), r["pw_hash"], r.get("role", "kassir"), iso(now()))
        logging.info("Xodimlar ko'chirildi: %s ta", len(json.loads(staff_seed)))
    if u and pw and await db.staff_count() == 0:
        await db.add_staff(u, pw, "admin", "Admin")
        logging.info("Birinchi admin yaratildi: %s", u)
    seed = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_data", "content.json.gz")
    if os.path.exists(seed) and (await db.one("SELECT COUNT(*) c FROM content"))["c"] == 0:
        with gzip.open(seed, "rt", encoding="utf-8") as f:
            data = json.load(f)
        cols = ["kind", "title", "source_type", "source", "file_type", "age_min", "age_max", "minutes",
                "active", "created_at", "series", "episode"]
        for r in data["content"]:
            await db.run(f"INSERT INTO content ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                         *[r.get(c) for c in cols])
        for k, v in data.get("settings", {}).items():
            await db.set_setting(k, v)
        logging.info("Kontent yuklandi: %s ta", len(data["content"]))


def hook_key(token: str) -> str:
    return hashlib.sha256(("kiddy-tv-hook:" + token).encode()).hexdigest()[:40]


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler("kiddy_tv.log", encoding="utf-8")])
    cloud_port = os.getenv("PORT")  # Railway/Render kabi serverlar portni shu orqali beradi
    on_render = bool(os.getenv("RENDER"))  # Render o'zi qo'yadi
    if cloud_port and cloud_store.enabled():
        await cloud_store.restore(config.DB_PATH)  # Render: disk yo'q, baza Supabase'dan olinadi
    db = DB()
    await db.connect()
    try:
        n = await db.import_quiz_drafts(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_data",
                                                     "quiz_drafts.json"))
        if n:
            logging.info("Savollar qoralamasi yuklandi: %s ta (panelda tasdiqlash kerak)", n)
    except Exception as e:
        logging.warning("Savollar qoralamasi yuklanmadi: %s", e)
    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML)) if config.BOT_TOKEN else None
    dp = None
    if bot:
        dp = Dispatcher(storage=MemoryStorage(), db=db)
        dp.include_routers(admin.router, parent.router, user.router, support.router)

    use_webhook = bool(cloud_port and on_render and bot)
    dom = ""
    bot_tasks: list = []
    tasks: list = []

    async def start_bot():
        """Bot, rejalashtiruvchi va menyu tugmasi (bulutda ko'chirish tugagach)."""
        if not bot or bot_tasks:
            return
        try:
            await bot.set_my_commands([BotCommand(command="start", description="Bosh menyu"),
                                       BotCommand(command="app", description="Kiddy TV ilovasini ochish"),
                                       BotCommand(command="taklif", description="Do'stni taklif qilish — yulduz olish"),
                                       BotCommand(command="dokon", description="Kiddy Toys do'koni: manzil va ish vaqti"),
                                       BotCommand(command="yozish", description="Savol yoki taklif yozish")])
        except Exception as e:  # menyu muhim emas, bot ishlayversin
            logging.warning("Menyu buyruqlari o'rnatilmadi: %s", e)
        if use_webhook:
            url = f"https://{dom}/tg/{hook_key(config.BOT_TOKEN)}"
            for attempt in range(10):
                try:
                    await bot.set_webhook(url, secret_token=hook_key("s" + config.BOT_TOKEN),
                                          allowed_updates=dp.resolve_used_update_types())
                    logging.info("Webhook o'rnatildi")
                    break
                except Exception as e:
                    logging.warning("Webhook o'rnatilmadi (%s), qayta urinamiz", e)
                    await asyncio.sleep(10)
            bot_tasks.append(asyncio.create_task(asyncio.sleep(10 ** 9)))  # belgi: bot ishlayapti
        else:
            bot_tasks.append(asyncio.create_task(poll_forever(dp, bot)))
        bot_tasks.append(asyncio.create_task(run_scheduler(bot, db)))
        if cloud_port:
            bot_tasks.append(asyncio.create_task(run_tunnel(bot, db, 0)))  # WEBAPP_URL -> menyu tugmasi
            import content_jobs
            bot_tasks.append(asyncio.create_task(content_jobs.first_run(db, bot)))
        logging.info("Kiddy TV bot ishga tushdi")

    async def stop_bot():
        """Ko'chirishda: shu serverdagi botni to'xtatish (ikki bot bir-biriga xalaqit bermasin)."""
        if dp and not use_webhook:
            try:
                await dp.stop_polling()
            except Exception:
                pass
        for t in bot_tasks:
            t.cancel()
        bot_tasks.clear()
        logging.warning("Bot shu serverda to'xtatildi")

    if cloud_port:
        await bootstrap(db)
        await db.import_quiz_drafts(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_data",
                                                 "quiz_drafts.json"))
        dom = (os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("RENDER_EXTERNAL_HOSTNAME")
               or os.getenv("PUBLIC_DOMAIN", ""))
        if on_render and "railway" in os.getenv("WEBAPP_URL", ""):
            os.environ.pop("WEBAPP_URL")  # Railway'dan ko'chirilgan eski manzil kerak emas
        if dom and not os.getenv("WEBAPP_URL"):
            os.environ["WEBAPP_URL"] = f"https://{dom}/app"
        panel = create_app(db, bot)
        panel.state.on_handover = stop_bot
        panel.state.on_ready = start_bot
        app = combined_app(panel, create_miniapp(db, bot, config.BOT_TOKEN) if bot else panel,
                           webhook_app(bot, dp, bot_tasks) if use_webhook else None)
        server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=int(cloud_port), log_level="warning",
                                               proxy_headers=True, forwarded_allow_ips="*"))
        tasks = [asyncio.create_task(server.serve())]
        tasks.append(asyncio.create_task(cloud_store.snapshot_loop(db)))
        if on_render and dom:
            tasks.append(asyncio.create_task(cloud_store.keep_awake(f"https://{dom}/healthz")))
        logging.info("Server rejimi: port %s, Mini App: %s, webhook: %s", cloud_port,
                     os.getenv("WEBAPP_URL", "-"), use_webhook)
        if await db.setting("handover") == "1":
            logging.warning("Baza boshqa serverga ko'chirilgan — bu yerda bot ishga tushmaydi (panel ishlaydi)")
        elif on_render and await db.setting("migrated") != "1" and os.getenv("SKIP_MIGRATION") != "1":
            logging.warning("Render: bazani tiklash kutilmoqda (/migrate). Bot hozircha ishga tushmaydi.")
        else:
            await start_bot()
    else:
        host = os.getenv("PANEL_HOST", "127.0.0.1")
        port = int(os.getenv("PANEL_PORT", "8080"))
        server = uvicorn.Server(uvicorn.Config(create_app(db, bot), host=host, port=port, log_level="warning"))
        tasks = [asyncio.create_task(server.serve())]
        if bot:
            mport = int(os.getenv("MINIAPP_PORT", "8081"))
            mserver = uvicorn.Server(uvicorn.Config(create_miniapp(db, bot, config.BOT_TOKEN), host="127.0.0.1",
                                                    port=mport, log_level="warning"))
            tasks.append(asyncio.create_task(mserver.serve()))
            tasks.append(asyncio.create_task(run_tunnel(bot, db, mport)))
            await start_bot()
        else:
            logging.warning(".env da BOT_TOKEN yo'q — faqat panel ishlayapti")
        logging.info("Admin panel: http://%s:%s", "localhost" if host in ("127.0.0.1", "0.0.0.0") else host, port)
    try:
        await tasks[0]  # panel ishlab turguncha
    finally:
        for t in tasks + bot_tasks:
            t.cancel()
        if cloud_port:
            try:
                await asyncio.wait_for(cloud_store.snapshot(db), 20)  # to'xtashdan oldin oxirgi nusxa
            except Exception as e:
                logging.warning("Oxirgi nusxa saqlanmadi: %s", e)
        await db.close()
        if bot:
            await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
