import asyncio, os, sys, sqlite3, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(SUPABASE_URL="https://x.supabase.co", SUPABASE_KEY="k", BACKUP_TOKEN="t")
import cloudsave
store = {}
async def fake_rpc(name, body, timeout=60):
    if name == "kiddytv_backup_put":
        store["latest"] = body["payload"]; return len(body["payload"])
    return store.get("latest")
cloudsave._rpc = fake_rpc
async def main():
    p = os.path.join(tempfile.mkdtemp(), "a.db"); q = p + ".b"
    for f in (p, q):
        if os.path.exists(f): os.remove(f)
    assert await cloudsave.restore(q) is False
    c = sqlite3.connect(p); c.execute("create table t(x)"); c.execute("insert into t values (42)"); c.commit()
    assert await cloudsave.backup_now(p) is True
    assert await cloudsave.backup_now(p) is False   # o'zgarmagan
    assert await cloudsave.restore(q) is True
    assert sqlite3.connect(q).execute("select x from t").fetchone()[0] == 42
    # webhook routing
    import run
    seen = []
    class DP:
        async def feed_update(self, bot, u): seen.append(u.update_id)
    run.HOOK.update(dp=DP(), bot=None, path="/tg/abc", secret="s3")
    async def dummy(scope, receive, send): await run._plain(send, 404)
    app = run.combined_app(dummy, dummy)
    async def call(path, method="POST", headers=(), body=b"{}"):
        out = []
        msgs = [{"type": "http.request", "body": body}]
        async def receive(): return msgs.pop(0)
        async def send(m): out.append(m)
        await app({"type": "http", "path": path, "method": method, "headers": list(headers)}, receive, send)
        return out[0]["status"]
    assert await call("/healthz", "GET") == 200
    assert await call("/tg/abc") == 403
    assert await call("/tg/abc", headers=[(b"x-telegram-bot-api-secret-token", b"s3")], body=b'{"update_id": 7}') == 200
    await asyncio.sleep(0.05)
    assert seen == [7], seen
    assert await call("/bio", "GET") == 404
    print("cloud test ok")
asyncio.run(main())
