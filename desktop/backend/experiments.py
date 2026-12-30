"""Immutable experiment signatures, file persistence, status and recovery."""

import csv
import re
import tempfile
import threading
import traceback
import uuid
from datetime import datetime

from .common import (
    ENGINES,
    EXP,
    LOGS,
    ROOT,
    append,
    digest,
    model_info,
    now,
    read,
    replace_temp,
    save,
    sha,
    weight,
)
from .elo import stats
from .engine_manager import parameters
from .hardware import HOST, monitor

FILES = [
    "match.pgn",
    "results.csv",
    "elo.csv",
    "benchmark.csv",
    "metadata.json",
    "engine.log",
]


def folder(run_id):
    if not re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{6}", run_id):
        raise ValueError("记录编号有误")
    path = EXP / run_id
    if path.is_symlink() or not path.is_dir():
        raise ValueError("记录不存在")
    return path


def table(path, rows, columns):
    keys = list(dict.fromkeys(columns + [k for r in rows for k in r]))
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8-sig", newline="", delete=False
    ) as out:
        wr = csv.DictWriter(out, fieldnames=keys)
        wr.writeheader()
        wr.writerows(rows)
    replace_temp(out.name, path)


def book_path(name):
    path = (ROOT / "openings" / name).resolve()
    if (
        path.parent != (ROOT / "openings").resolve()
        or path.suffix.lower() not in (".epd", ".pgn")
        or not path.is_file()
    ):
        raise ValueError("开局库不可用")
    return path


def manifest(cfg, kind):
    keys = [cfg["a"], cfg["b"]] if kind == "arena" else cfg["models"]
    if not keys or len(keys) > 24:
        raise ValueError("请选择模型")
    selected = {}
    for key in keys:
        m = model_info(key)
        if key != "sf":
            weight(m, True)
            if m["test"] != "ok":
                raise ValueError("请先运行模型测试 " + m["name"])
        selected[key] = {
            k: m.get(k, "unknown")
            for k in [
                "name",
                "sha256",
                "architecture",
                "path",
                "parameters",
                "revision",
                "source",
            ]
        }
    engines = {
        k: {
            "version": e["version"],
            "sha256": sha(ROOT / e["exe"]),
            "release": e["url"],
        }
        for k, e in ENGINES.items()
    }
    common = dict(
        hardware=HOST,
        engines=engines,
        backend=ENGINES["lc0"]["backend"],
        settings=cfg,
        models=selected,
        format=2,
    )
    if kind == "arena":
        common["book_sha256"] = sha(book_path(cfg["book"]))
        common["uci"] = {
            side: parameters(cfg[side], cfg, cfg["options_" + side])
            for side in ("a", "b")
        }
    else:
        common["uci"] = {k: parameters(k, cfg) for k in keys}
    return common


def condition(meta):
    cfg = meta["settings"]
    ignore = ("games", "watch", "a", "b", "models")
    signature = {k: v for k, v in cfg.items() if k not in ignore}
    host = {k: v for k, v in meta["hardware"].items() if k != "python"}
    return digest(
        [
            host,
            meta["engines"],
            meta["backend"],
            meta.get("book_sha256"),
            signature,
            meta.get("format"),
        ]
    )[:16]


def list_runs():
    result = []
    for path in sorted(EXP.glob("*/metadata.json"), reverse=True):
        m = read(path)
        if not m:
            continue
        result.append(
            {
                k: m.get(k)
                for k in (
                    "id",
                    "kind",
                    "settings",
                    "status",
                    "started",
                    "ended",
                    "progress",
                    "total",
                    "condition",
                    "result",
                    "errors",
                    "resumable",
                    "models",
                    "hardware",
                    "backend",
                )
            }
        )
    return result


def recover():
    for item in list_runs():
        if item["status"] in ("running", "stopping"):
            path = folder(item["id"]) / "metadata.json"
            m = read(path)
            m.update(status="interrupted", ended=now())
            m["errors"].append(
                now() + " 服务中断，保留最后一次写入的结果，须复核原始事件"
            )
            m["resumable"] = False
            save(path, m)


class Run:
    def __init__(self, kind, cfg, old=None):
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.abort = threading.Event()
        self.live = {}
        self.child = None
        self.kind = kind
        self.cfg = cfg
        self.rows = []
        self.bench = []
        self.info = "准备中"
        base = manifest(cfg, kind)
        self.closed = False
        if old:
            self.dir = folder(old)
            self.m = read(self.dir / "metadata.json")
            if not self.m.get("resumable") or self.m["signature"] != digest(base):
                raise ValueError("环境、模型、引擎、开局或参数变化，无法续跑")
            for fn, h in self.m["checksums"].items():
                if sha(self.dir / fn) != h:
                    raise ValueError("已有结果校验失败 " + fn)
            data = read(self.dir / "rows.json")
            self.rows = data["games"]
            self.bench = data["bench"]
            self.m["attempts"].append(now())
        else:
            uid = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
            self.dir = EXP / uid
            self.dir.mkdir()
            total = (
                cfg["games"]
                if kind == "arena"
                else len(cfg["models"])
                * (len(cfg["nodes"]) + len(cfg["movetime"]))
                * cfg["repeats"]
            )
            self.m = base | dict(
                id=uid,
                kind=kind,
                started=now(),
                attempts=[now()],
                signature=digest(base),
                errors=[],
                total=total,
                condition=condition(base),
                commands=[],
                description="Local only. Time in ms. NPS is search NPS.",
                interval="95% KL-Chernoff over independent FEN clusters, weighted Hoeffding for unequal sizes",
            )
            for name in FILES:
                (self.dir / name).touch()
        self.m.update(status="running", ended=None, resumable=False)
        self.log = self.dir / "engine.log"
        self.safe = True
        self.flush()

    def flush(self):
        with self.lock:
            score = stats(self.rows) if self.kind == "arena" else {}
            self.m.update(progress=len(self.rows) + len(self.bench), result=score)
            save(self.dir / "rows.json", dict(games=self.rows, bench=self.bench))
            table(
                self.dir / "results.csv",
                self.rows,
                [
                    "game",
                    "a",
                    "b",
                    "white",
                    "black",
                    "score",
                    "result",
                    "termination",
                    "reason",
                    "opening",
                    "plies",
                ],
            )
            table(
                self.dir / "elo.csv",
                [score] if self.rows else [],
                ["n", "w", "d", "l", "score", "elo", "lo", "hi"],
            )
            table(
                self.dir / "benchmark.csv",
                self.bench,
                [
                    "model",
                    "mode",
                    "budget",
                    "trial",
                    "nps",
                    "elapsed_ms",
                    "load_ms",
                    "avg_vram",
                    "peak_vram",
                    "gpu",
                    "cpu",
                ],
            )
            save(self.dir / "metadata.json", self.m)

    def execute(self):
        from .benchmark import benchmark
        from .tournament import tournament

        try:
            (tournament if self.kind == "arena" else benchmark)(self)
            if self.m["progress"] == self.m["total"]:
                status = "completed"
            elif self.stop.is_set():
                status = "stopped"
            else:
                raise RuntimeError("实验提前中止，请检查日志")
        except Exception as e:
            status = (
                "stopped"
                if isinstance(e, InterruptedError) and self.stop.is_set()
                else "failed"
            )
            self.m["errors"].append(now() + " " + str(e))
            append(self.log, traceback.format_exc())
        finally:
            monitor.fast = False
            if self.child:
                self.child.close()
            with self.lock:
                self.live = {}
                self.m.update(
                    ended=now(),
                    status=status,
                    resumable=bool(
                        status == "stopped" and self.safe and not self.abort.is_set()
                    ),
                )
                try:
                    self.flush()
                    self.m["checksums"] = {
                        f: sha(self.dir / f)
                        for f in FILES + ["rows.json"]
                        if f != "metadata.json"
                    }
                    save(self.dir / "metadata.json", self.m)
                except Exception:
                    status = "failed"
                    append(self.log, traceback.format_exc())
                    self.m.update(status=status, resumable=False)
                    self.m["errors"].append(now() + " 写入失败，检查磁盘和文件占用")
                    save(self.dir / "metadata.json", self.m)
                finally:
                    self.closed = True
                append(
                    LOGS / "lab.log",
                    f"{now()} {self.m['id']} {status} {self.m['progress']}/{self.m['total']}",
                )

    def cancel(self, force=False):
        if self.closed:
            return
        self.stop.set()
        self.m["status"] = "stopping"
        if force:
            self.abort.set()
            self.m["errors"].append(now() + " 用户强制中断，未结束对局不作胜负判定")
            if self.child:
                self.child.close()

    def snapshot(self):
        with self.lock:
            return {
                k: self.m[k]
                for k in (
                    "id",
                    "kind",
                    "status",
                    "total",
                    "progress",
                    "result",
                    "settings",
                    "errors",
                )
            } | dict(live={k: r.copy() for k, r in self.live.items()}, info=self.info)
