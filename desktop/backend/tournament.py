"""Fastchess is the sole arena referee. Its NDJSON stream drives both views."""

import json
import queue
import random
import shutil
import subprocess
import threading
import time

import chess
import chess.pgn

from .common import append, budget, exe, int_range, models, now, rel_path
from .elo import mean, stats
from .engine_manager import parameters
from .experiments import book_path
from .game_manager import position
from .hardware import HOST
from .process import Child


def config(data):
    mode = data.get("mode", "nodes")
    a, b = data.get("a", "t1"), data.get("b", "t512")
    if a not in [*models(), "sf"] or b not in [*models(), "sf"]:
        raise ValueError("模型不存在")
    n = budget(mode, data.get("budget", 100))
    c = dict(
        a=a,
        b=b,
        mode=mode,
        budget=n,
        paired=bool(data.get("paired", True)),
        watch=bool(data.get("watch", True)),
        book=data.get("book", "classic.epd"),
        seed=int_range(data.get("seed", 2026), 0, 2147483647),
        games=int_range(data.get("games", 2), 1, 100000),
        concurrency=int_range(data.get("concurrency", 1), 1, 12),
        threads=int_range(data.get("threads", 1), 1, 16),
        batch=int_range(data.get("batch", 16), 1, 128),
        margin=int_range(data.get("margin", 100), 0, 10000),
        increment=int_range(data.get("increment", 0), 0, 60000)
        if mode == "clock"
        else 0,
        options_a=data.get("options_a", {}),
        options_b=data.get("options_b", {}),
        maxmoves=int_range(data.get("maxmoves", 0), 0, 500),
        gpu_slots=int_range(data.get("gpu_slots", 2), 1, 8),
        hash=int_range(data.get("hash", 32), 1, 1024),
        cache=int_range(data.get("cache", 50000), 1000, 500000),
    )
    c["max_batch"] = 256
    c["preset"] = (
        "controlled"
        if data.get("preset", "controlled") == "controlled" and mode != "clock"
        else "native"
    )
    if c["concurrency"] * sum(x != "sf" for x in (a, b)) > c["gpu_slots"]:
        raise ValueError("并发所需 GPU 进程超过设定上限")
    if c["concurrency"] * 2 * c["threads"] > HOST["threads"]:
        raise ValueError("并行对局 × 双方 × 线程数 超过逻辑核心总数")
    if c["paired"] and c["games"] % 2:
        raise ValueError("配对开局需偶数局，可关闭换色")
    for side in ("a", "b"):
        parameters(c[side], c, c["options_" + side])
    book_path(c["book"])
    return c


def openings(cfg):
    fn = book_path(cfg["book"])
    boards = []
    with fn.open(encoding="utf-8-sig") as f:
        if fn.suffix.lower() == ".epd":
            for line in f:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                boards.append(position(" ".join(line.split()[:4]) + " 0 1"))
        else:
            while (g := chess.pgn.read_game(f)) is not None:
                if g.errors:
                    raise ValueError("开局 PGN 错误")
                boards.append(g.end().board())
    if not boards or any(
        not b.is_valid() or b.is_game_over() or b.chess960 for b in boards
    ):
        raise ValueError("开局库为空，包含终局或非法局面")
    vals = [b.epd() for b in boards]
    random.Random(cfg["seed"]).shuffle(vals)
    return vals


def cmdline(cfg, path, rounds, index):
    args = [str(exe("fastchess"))]
    for s in ("a", "b"):
        key = cfg[s]
        p = exe(key)
        args.extend(
            [
                "-engine",
                "name=" + s.upper() + "_" + key,
                "dir=" + rel_path(p.parent, path),
                "cmd=" + p.name,
            ]
        )
        opts = parameters(key, cfg, cfg["options_" + s], base=p.parent)
        args.extend("option." + k + "=" + str(v) for k, v in opts.items())
    n = cfg["budget"]
    limit = {
        "nodes": f"nodes={n}",
        "movetime": f"st={n / 1000:.3f}",
        "depth": f"plies={n}",
        "clock": f"tc={n / 1000:.3f}+{cfg['increment'] / 1000:.3f}",
    }[cfg["mode"]]
    args.extend(
        [
            "-each",
            limit,
            "timemargin=" + str(cfg["margin"]),
            "-rounds",
            str(rounds),
            "-games",
            "2" if cfg["paired"] else "1",
            "-srand",
            str(cfg["seed"]),
            "-concurrency",
            str(cfg["concurrency"]),
            "-startup-ms",
            "90000",
            "-ucinewgame-ms",
            "90000",
            "-ping-ms",
            "90000",
            "-openings",
            f"file=book-{index}.epd",
            "format=epd",
            "order=sequential",
            "-pgnout",
            f"file=raw-{index}.pgn",
            "notation=san",
            "nps=true",
            "nodes=true",
            "pv=true",
            "-events",
            "file=-",
            "info=" + str(cfg["watch"]).lower(),
            "interval=100",
            "-config",
            f"outname=fastchess-{index}.json",
            "-recover",
        ]
    )
    if not cfg["paired"]:
        args.append("-noswap")
    if cfg["maxmoves"]:
        args.extend(["-maxmoves", str(cfg["maxmoves"])])
    return args


def finish(job, start, ev, history, idx):
    c = job.cfg
    w = start["white"][0]
    b = start["black"][0]
    raw = ev["result"]
    score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[raw]
    times = [x["time_ms"] for x in history if x.get("time_ms") is not None]
    ns = [x["nps"] for x in history if x.get("nps") is not None]
    opening = position(start["start_fen"]).epd()
    row = dict(
        game=len(job.rows) + 1,
        part=idx,
        fastchess_id=ev["game"],
        a=c["a"],
        b=c["b"],
        white=w,
        black=b,
        result=raw,
        score=score if w == "A" else 1 - score,
        opening=opening,
        plies=ev["plies"],
        termination=ev["termination"],
        reason=ev["reason"],
        sum_ms=sum(times),
        times=len(times),
        sum_nps=sum(ns),
        nps_samples=len(ns),
        avg_ms=mean(times),
        avg_nps=mean(ns),
    )
    for side in ("a", "b"):
        own = [m for m in history if m["engine"][0].lower() == side]
        row[side + "_nps"] = mean([m.get("nps") for m in own])
        row[side + "_ms"] = mean([m.get("time_ms") for m in own])
    if row["termination"] not in ("normal", "adjudication"):
        job.m["errors"].append(
            f"{now()} #{row['game']} {row['termination']} {row['reason']}"
        )
    job.rows.append(row)
    job.m.update(progress=len(job.rows), result=stats(job.rows))
    if len(job.rows) % 10 == 0:
        job.flush()


def run_block(job, book, idx):
    path, c = job.dir, job.cfg
    (path / f"book-{idx}.epd").write_text("\n".join(book) + "\n", encoding="ascii")
    args = cmdline(c, path, len(book), idx)
    job.m["commands"].append(args)
    append(job.log, now() + " " + subprocess.list2cmdline(args))
    job.flush()
    pending = {}
    before = len(job.rows)
    child = Child(args, path, subprocess.DEVNULL)
    job.child = child
    q = queue.Queue()

    def pump():
        try:
            for line in child.p.stdout:
                q.put(line.rstrip())
        finally:
            q.put(None)

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    last = time.monotonic()
    timeout = 180 + (
        (c["budget"] + c["increment"]) / 1000
        if c["mode"] in ("clock", "movetime")
        else 0
    )
    try:
        with job.log.open("a", encoding="utf8", buffering=1) as log:
            while True:
                try:
                    line = q.get(timeout=0.4)
                except queue.Empty:
                    if time.monotonic() - last > timeout:
                        raise TimeoutError("Fastchess 长时间无响应")
                    continue
                if line is None:
                    break
                last = time.monotonic()
                log.write(line + "\n")
                if not line.startswith('{"event":'):
                    continue
                ev = json.loads(line)
                kind = ev["event"]
                gid = ev.get("game")
                if kind == "game_started":
                    pending[gid] = (ev, [])
                    if c["watch"]:
                        with job.lock:
                            job.live[gid] = dict(
                                game=gid,
                                whiteName=ev["white"],
                                blackName=ev["black"],
                                fen=ev["start_fen"],
                                last="",
                                ply=0,
                            )
                elif kind in ("thinking", "move"):
                    if kind == "move":
                        pending[gid][1].append(ev)
                    if c["watch"]:
                        with job.lock:
                            live = job.live[gid]
                            if ev.get("fen"):
                                live.update(
                                    fen=ev["fen"],
                                    last=ev.get("move", ""),
                                    ply=ev["ply"],
                                )
                            live[ev["side"]] = ev
                            live["active"] = ev["side"]
                elif kind == "game_finished":
                    start, moves = pending.pop(gid)
                    with job.lock:
                        finish(job, start, ev, moves, idx)
                        job.live.pop(gid, None)
                elif kind == "game_aborted":
                    job.m["errors"].append(now() + " " + str(ev))
            code = child.p.wait(timeout=10)
    finally:
        child.close()
        job.child = None
        t.join(2)
        raw = path / f"raw-{idx}.pgn"
        if raw.exists():
            with raw.open("rb") as f, (path / "match.pgn").open("ab") as dst:
                shutil.copyfileobj(f, dst)
                dst.write(b"\n\n")
        job.flush()
    if job.abort.is_set():
        raise InterruptedError("Fastchess 已强制停止")
    count = len(job.rows) - before
    if code or count != len(book) * (2 if c["paired"] else 1):
        raise RuntimeError(
            f"Fastchess 退出码 {code}，本批完成 {count}，详见 engine.log"
        )
    if not raw.exists() or raw.read_bytes().count(b'[Result "') != count:
        raise RuntimeError("PGN 数量与已结束事件不一致，保留原始记录")
    if c["paired"]:
        rows = job.rows[before:]
        for fen in set(r["opening"] for r in rows):
            if (
                sum(1 if r["white"] == "A" else -1 for r in rows if r["opening"] == fen)
                != 0
            ):
                raise RuntimeError("配对换色不完整，拒绝标为完成")


def tournament(job):
    cfg = job.cfg
    book = openings(cfg)
    width = 2 if cfg["paired"] else 1
    # Reuse warm engines across a block. Graceful stop is a complete-block boundary.
    size = cfg["concurrency"] * (1 if cfg["watch"] else 4)
    while len(job.rows) < cfg["games"] and not job.stop.is_set():
        offset = len(job.rows) // width
        rounds = min(size, (cfg["games"] - len(job.rows)) // width)
        block = [book[i % len(book)] for i in range(offset, offset + rounds)]
        job.info = (
            f"Fastchess · 第 {len(job.rows) + 1}–{len(job.rows) + rounds * width} 局"
        )
        job.safe = False
        run_block(job, block, len(job.m["commands"]) + 1)
        job.safe = True
