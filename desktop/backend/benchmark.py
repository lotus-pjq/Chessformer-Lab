import json
import time

from .common import DEFAULTS, append, budget, int_range
from .elo import mean
from .engine_manager import EngineManager
from .game_manager import START, position
from .hardware import monitor


def config(data):
    c = {**DEFAULTS, **data}
    keys = list(dict.fromkeys(c["models"]))
    fen = position(c.get("fen") or START)
    if fen.is_game_over():
        raise ValueError("请选择未结束的局面")
    cfg = dict(
        models=keys,
        fen=fen.fen(),
        threads=int_range(c["threads"], 1, 16),
        batch=int_range(c["batch"], 1, 128),
        repeats=int_range(c["repeats"], 1, 100),
        seed=int_range(c["seed"], 0, 2147483647),
        concurrency=1,
        warmup_nodes=128,
        book=None,
        max_batch=256,
        preset="controlled"
        if c.get("preset", "controlled") == "controlled"
        else "native",
    )
    for mode in ("nodes", "movetime"):
        cfg[mode] = list(dict.fromkeys(budget(mode, v) for v in c[mode]))
    if not (0 < len(cfg["movetime"]) + len(cfg["nodes"]) <= 100):
        raise ValueError("请输入预算列表")
    return cfg


def benchmark(job):
    c = job.cfg
    done = {(r["model"], r["mode"], r["budget"], r["trial"]) for r in job.bench}
    b = position(c["fen"])
    monitor.fast = True
    for key in c["models"]:
        if job.stop.is_set():
            break
        job.info = key + " · 加载与预热"
        with EngineManager(key, c, log=job.log) as engine:
            warm = engine.search(b, "nodes", c["warmup_nodes"], stop=job.abort)
            job.m.setdefault("verified", {})[key] = warm["actual"]
            for mode in ("nodes", "movetime"):
                for n in c[mode]:
                    for trial in range(1, c["repeats"] + 1):
                        if job.stop.is_set():
                            return
                        if (key, mode, n, trial) in done:
                            continue
                        job.info = f"{key} · {mode} {n} · {trial}/{c['repeats']}"
                        start = time.time()
                        r = engine.search(b, mode, n, stop=job.abort)
                        end = time.time()
                        samples = [
                            s for s in monitor.history() if start <= s["t"] <= end
                        ]
                        # A very short search can fall entirely between polls.
                        vr = [s["vram"] for s in samples if s.get("vram") is not None]
                        pv = r["pvs"][0] if r["pvs"] else {}
                        row = dict(
                            model=key,
                            mode=mode,
                            budget=n,
                            trial=trial,
                            load_ms=engine.load_ms,
                            elapsed_ms=r["elapsed_ms"],
                            best=r["best"],
                            avg_vram=mean(vr),
                            peak_vram=max(vr, default=None),
                            samples=len(samples),
                            gpu=mean([s.get("gpu") for s in samples]),
                            cpu=mean([s["cpu"] for s in samples]),
                            **{
                                k: pv.get(k)
                                for k in [
                                    "time",
                                    "nodes",
                                    "depth",
                                    "nps",
                                    "cp",
                                    "mate",
                                    "line",
                                ]
                            },
                        )
                        job.bench.append(row)
                        append(
                            job.dir / "samples.ndjson",
                            json.dumps(
                                dict(
                                    index=len(job.bench),
                                    start=start,
                                    end=end,
                                    samples=samples,
                                )
                            ),
                        )
                        job.flush()
