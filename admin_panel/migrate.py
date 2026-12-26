"""Serverdan serverga ko'chirish (Railway -> Render): bazani yuklab olish va tiklash."""
import logging
import os

from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, Response

import cloud_store
from db import now

MAX_DB_MB = 200


def register(app, db, page, guard, flash, go):
    async def allowed(request: Request, token: str | None = None):
        """Admin bo'lsa yoki baza bo'sh (hali hech kim yo'q) bo'lsa ruxsat."""
        if await db.staff_count() == 0:
            return None
        return await guard(request, "settings", token)

    @app.get("/migrate", response_class=HTMLResponse)
    async def migrate_page(request: Request):
        if r := await allowed(request):
            return r
        return await page(request, "migrate.html", "settings",
                          handover=await db.setting("handover") == "1",
                          migrated=await db.setting("migrated") == "1",
                          cloud=cloud_store.enabled(),
                          on_render=bool(os.getenv("RENDER")),
                          empty=await db.staff_count() == 0)

    @app.post("/migrate/export")
    async def migrate_export(request: Request, token: str = Form(""), stop_bot: int = Form(0)):
        if await db.staff_count() == 0:
            return go("/setup")
        if r := await guard(request, "settings", token):
            return r
        if stop_bot:
            await db.set_setting("handover", "1")
            hook = getattr(app.state, "on_handover", None)
            if hook:
                await hook()
            logging.warning("Ko'chirish: bu serverda bot to'xtatildi, baza yuklab olindi")
        data = await cloud_store.dump(db)
        name = f"kiddy_tv_{now():%Y-%m-%d_%H-%M}.db"
        return Response(data, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/migrate/import")
    async def migrate_import(request: Request, token: str = Form(""), file: UploadFile = File(None)):
        if r := await allowed(request, token if await db.staff_count() else None):
            return r
        data = await file.read() if file else b""
        if not data.startswith(b"SQLite format 3") or len(data) > MAX_DB_MB * 1024 * 1024:
            flash(request, "Bu Kiddy TV baza fayli emas (.db fayl tanlang).", "err")
            return go("/migrate")
        tmp = db.path + ".upload"
        with open(tmp, "wb") as f:
            f.write(data)
        await db.close()
        os.replace(tmp, db.path)
        await db.connect()
        await db.set_setting("handover", "0")
        await db.set_setting("migrated", "1")
        cloud_store.allow_uploads()
        saved = await cloud_store.snapshot(db, force=True)
        request.session.clear()
        hook = getattr(app.state, "on_ready", None)
        if hook:
            await hook()
        flash(request, "Baza tiklandi! Endi eski login va parolingiz bilan kiring."
              + (" Nusxa Supabase'ga saqlandi." if saved else ""))
        return go("/login")

    @app.post("/migrate/fresh")
    async def migrate_fresh(request: Request, token: str = Form("")):
        if r := await guard(request, "settings", token):
            return r
        await db.set_setting("handover", "0")
        await db.set_setting("migrated", "1")
        cloud_store.allow_uploads()
        await cloud_store.snapshot(db, force=True)
        hook = getattr(app.state, "on_ready", None)
        if hook:
            await hook()
        flash(request, "Bot shu serverda ishga tushirildi.")
        return go("/migrate")
