"""Local FastAPI service. One GPU workload at a time, with reconnectable arena jobs."""

import asyncio
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import benchmark, tournament
from . import game_manager as game
from .analytics import analytics
from .common import (
    CONFIG,
    DEFAULTS,
    ENGINES,
    LOGS,
    ROOT,
    append,
    int_range,
    model_info,
    models,
    now,
    read,
    rel_path,
    save,
    sha,
)
from .doctor import verify
from .engine_manager import TUNING, EngineManager
from .experiments import FILES, Run, folder, list_runs, recover
from .hardware import HOST, monitor, sample
from .weights import inspect_net

gate = threading.Lock()
active = None
pool = {}
last_used = 0
cancel_search = threading.Event()
search_active = False


def close_pool():
    for e in list(pool.values()):
        e.close()
    pool.clear()


def free():
    return not (active and not active.closed) and not search_active


def guard():
    if not free():
        raise ValueError("计算资源正忙，请先停止搜索或等待实验结束")


async def idle():
    while True:
        await asyncio.sleep(5)
        if free() and pool and time.monotonic() - last_used > 70:
            with gate:
                if free() and time.monotonic() - last_used > 70:
                    await asyncio.to_thread(close_pool)


@asynccontextmanager
async def lifespan(app):
    recover()
    monitor.start()
    cleaner = asyncio.create_task(idle())
    append(LOGS / "lab.log", now() + " 启动 Chessformer Lab")
    try:
        yield
    finally:
        cleaner.cancel()
        monitor.stop.set()
        cancel_search.set()
        if active and not active.closed:
            active.cancel(True)
            await asyncio.to_thread(active.thread.join, 8)
        await asyncio.to_thread(close_pool)
        append(LOGS / "lab.log", now() + " 服务关闭")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


def same_origin(req):
    origin = req.headers.get("origin")
    return not origin or origin == "http://" + req.headers.get("host", "")


@app.middleware("http")
async def local_only(req: Request, call_next):
    if req.method == "POST" and (
        not same_origin(req)
        or not req.headers.get("content-type", "").startswith("application/json")
    ):
        return JSONResponse({"detail": "仅接受本机同源 JSON"}, 403)
    if int(req.headers.get("content-length", "0")) > 4000000:
        return JSONResponse({"detail": "请求过大"}, 413)
    resp = await call_next(req)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws://127.0.0.1:* ws://localhost:*; frame-ancestors 'none'"
    )
    return resp


async def invalid(req, exc):
    return JSONResponse({"detail": str(exc)}, 400)


for cls in (ValueError, TypeError, KeyError, OSError, RuntimeError):
    app.add_exception_handler(cls, invalid)


@app.get("/api/status")
def status():
    runs = list_runs()
    gpu = monitor.history()
    return dict(
        host=HOST,
        metrics=gpu[-1] if gpu else sample(),
        models=list(models().values()),
        engines=ENGINES,
        defaults=DEFAULTS,
        runs=runs,
        active=active.snapshot() if active and not active.closed else None,
        books=[
            p.name
            for p in sorted((ROOT / "openings").iterdir())
            if p.suffix.lower() in (".epd", ".pgn")
        ],
        history=gpu[-65:],
        tuning=sorted(TUNING - {"Ponder"}),
        files=FILES,
        port_name="Chessformer Lab",
        root=str(ROOT),
        searching=search_active,
    )


@app.post("/api/board")
def board(data: dict):
    return game.view(data)


@app.post("/api/import")
def pgn(data: dict):
    return game.parse_pgn(data["text"])


@app.get("/api/analytics")
def charts(group: str = "", ref: str = "", offset: int = 0, bench: str = ""):
    if abs(offset) > 10000:
        raise ValueError("参考分超出范围")
    return analytics(group, ref, offset, bench)


@app.get("/api/logs")
def logs(name: str = "lab.log"):
    if name not in ("lab.log", "verification.log", "uci.log"):
        raise ValueError("unknown log")
    path = LOGS / name
    if not path.exists():
        return []
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - 60000))
        return f.read().decode("utf8", "replace").splitlines()[-180:]


@app.get("/api/files/{run_id}/{name}")
def result_file(run_id: str, name: str, download: bool = False):
    if name not in FILES + ["rows.json"]:
        raise ValueError("文件不存在")
    path = folder(run_id) / name
    if not path.is_file() or path.is_symlink():
        raise ValueError("文件不存在")
    return FileResponse(
        path,
        media_type="text/plain; charset=utf-8",
        filename=name if download else None,
    )


def launch(kind, cfg, old=None):
    global active
    with gate:
        guard()
        close_pool()
        task = Run(kind, cfg, old)
        active = task
        task.thread = threading.Thread(target=task.execute, daemon=True)
        task.thread.start()
        return task.snapshot()


@app.post("/api/run/{kind}")
def run(kind: str, data: dict):
    if kind == "resume":
        meta = read(folder(data["id"]) / "metadata.json")
        cfg = (tournament if meta["kind"] == "arena" else benchmark).config(
            meta["settings"]
        )
        return launch(meta["kind"], cfg, data["id"])
    if kind not in ("arena", "benchmark"):
        raise ValueError("未知实验")
    return launch(kind, (tournament if kind == "arena" else benchmark).config(data))


@app.post("/api/stop")
def stop(data: dict):
    if active and not active.closed and active.m["id"] == data.get("id"):
        active.cancel(bool(data.get("force")))
    return {"ok": True}


@app.post("/api/model/test")
def test_model(data: dict):
    with gate:
        guard()
        close_pool()
        key = data["id"]
        if key not in models():
            raise ValueError("未知模型")
        return verify([key])[key]


@app.get("/api/unregistered")
def unregistered():
    used = {m["path"] for m in models().values()}
    return [
        rel_path(p)
        for p in (ROOT / "weights").rglob("*.pb.gz")
        if p.is_file() and not p.is_symlink() and rel_path(p) not in used
    ]


@app.post("/api/model/add")
def add_model(data: dict):
    with gate:
        guard()
        path = data["path"]
        if path not in unregistered():
            raise ValueError("请先放入 weights 目录")
        p = (ROOT / path).resolve()
        if not p.is_relative_to((ROOT / "weights").resolve()):
            raise ValueError("非法路径")
        if any(ch in path for ch in ("\n", "\r", "=")):
            raise ValueError("权重路径含有不支持的符号")
        checks = sha(p)
        old = models()
        if any(m["sha256"] == checks for m in old.values()):
            raise ValueError("权重已存在")
        key = "local_" + checks[:10]
        props = dict(
            layers="unknown",
            hidden="unknown",
            heads="unknown",
            parameters="unknown",
            architecture="unknown",
            license="unknown",
            training="unknown",
        )
        props.update(inspect_net(p))
        old[key] = props | dict(
            name=str(data["name"]).strip()[:48] or p.name,
            id=key,
            path=path,
            source="local",
            bytes=p.stat().st_size,
            sha256=checks,
            backends=[],
            test="unknown",
        )
        save(CONFIG / "models.local.json", list(old.values()))
        close_pool()
        return verify([key])[key]


def analyse(data, callback, stop):
    global last_used, search_active
    b, _ = game.replay(data)
    key = data["model"]
    config = dict(
        batch=int_range(data.get("batch", 16), 1, 128),
        threads=int_range(data.get("threads", 1), 1, 16),
    )
    model_info(key)
    config["preset"] = "controlled"
    with gate:
        guard()
        search_active = True
    try:
        k = (key, config["batch"], config["threads"])
        e = pool.pop(k, None)
        if not e or e.closed or e.p.poll() is not None:
            if e:
                e.close()
            if len(pool) >= 2:
                pool.pop(next(iter(pool))).close()
            e = EngineManager(key, config, verify=True)
        pool[k] = e
        return e.search(
            b, data["mode"], data["budget"], data.get("pv", 1), callback, stop
        )
    finally:
        last_used = time.monotonic()
        search_active = False


@app.websocket("/ws/search")
async def search(ws: WebSocket):
    global cancel_search
    if not same_origin(ws):
        await ws.close(code=1008)
        return
    await ws.accept()
    stop = threading.Event()
    loop = asyncio.get_running_loop()
    q = asyncio.Queue()

    async def listen():
        try:
            await ws.receive_text()
        except Exception:
            pass
        stop.set()

    def emit(data):
        loop.call_soon_threadsafe(q.put_nowait, data)

    watch = None
    work = None
    try:
        data = await asyncio.wait_for(ws.receive_json(), 8)
        if not free():
            raise ValueError("正在运行其他搜索或实验")
        cancel_search = stop
        watch = asyncio.create_task(listen())
        work = asyncio.create_task(asyncio.to_thread(analyse, data, emit, stop))
        while not work.done():
            try:
                msg = await asyncio.wait_for(q.get(), 0.025)
            except asyncio.TimeoutError:
                continue
            await ws.send_json({"event": "info", **msg})
        out = await work
        await ws.send_json({"event": "bestmove", **out})
    except (WebSocketDisconnect, InterruptedError):
        pass
    except Exception as e:
        append(LOGS / "lab.log", now() + " " + str(e))
        try:
            await ws.send_json({"event": "error", "error": str(e)})
        except Exception:
            pass
    finally:
        stop.set()
        if watch:
            watch.cancel()
        if work and not work.done():
            try:
                await work
            except Exception:
                pass
        try:
            await ws.close()
        except Exception:
            pass


@app.websocket("/ws/status")
async def updates(ws: WebSocket):
    if not same_origin(ws):
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        while True:
            task = active.snapshot() if active and not active.closed else None
            h = monitor.history()
            await ws.send_json(
                dict(active=task, metrics=h[-1] if h else None, searching=search_active)
            )
            await asyncio.sleep(0.18 if task and task["settings"].get("watch") else 0.9)
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass


if (ROOT / "frontend/dist").exists():
    app.mount(
        "/", StaticFiles(directory=ROOT / "frontend/dist", html=True), name="local"
    )
