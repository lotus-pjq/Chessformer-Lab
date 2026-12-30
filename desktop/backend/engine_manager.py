"""Standard UCI transport; all scores exposed by this module use White POV."""

import queue
import re
import threading
import time

import chess

from .common import (
    ENGINES,
    LOGS,
    ROOT,
    append,
    budget,
    exe,
    int_range,
    model_info,
    now,
    rel_path,
    weight,
)
from .process import Child

# File and executable options are never accepted from the browser.
TUNING = {
    "Cpuct",
    "CpuctBase",
    "CpuctFactor",
    "FpuValue",
    "PolicyTemperature",
    "Temperature",
    "SmartPruningFactor",
    "MaxCollisionEvents",
    "MaxCollisionVisits",
    "MovesLeftMaxEffect",
    "MoveOverheadMs",
    "Skill Level",
    "Move Overhead",
    "UCI_Elo",
    "UCI_LimitStrength",
    "Contempt",
    "Ponder",
    "Slow Mover",
    "FpuValueAtRoot",
    "CpuctAtRoot",
    "CpuctFactorAtRoot",
    "SyzygyProbeDepth",
}


def parameters(key, cfg=None, custom=None, base=ROOT, verify=False):
    cfg = cfg or {}
    threads = int_range(cfg.get("threads", 1), 1, 16)
    if key == "sf":
        opts = {"Threads": threads, "Hash": int_range(cfg.get("hash", 32), 1, 1024)}
    else:
        m = model_info(key)
        batch = int_range(cfg.get("batch", 16), 1, 128)
        opts = {
            "WeightsFile": rel_path(weight(m, verify), base),
            "Backend": ENGINES["lc0"]["backend"],
            "BackendOptions": f"gpu=0,max_batch={max(256, batch * 2)}",
            "Threads": threads,
            "MinibatchSize": batch,
            "NNCacheSize": int_range(cfg.get("cache", 50000), 1000, 500000),
        }
    # An explicit research preset avoids spending 200 ms of a 100 ms limit on overhead.
    if cfg.get("preset") == "controlled" and cfg.get("mode") != "clock":
        if key != "sf":
            opts.update(MoveOverheadMs=0, SmartPruningFactor=0)
        else:
            opts["Move Overhead"] = 0
    if custom is not None and not isinstance(custom, dict):
        raise ValueError("UCI 参数须为 JSON 对象")
    for k, v in (custom or {}).items():
        if (
            k not in TUNING
            or k == "Ponder"
            or not re.fullmatch(r"(true|false|-?\d{1,8}(\.\d{1,8})?)", str(v).lower())
        ):
            raise ValueError(f"不允许的 UCI 参数 {k} 或值")
        opts[k] = str(v).lower()
    return opts


def info_line(line, board):
    if not line.startswith("info ") or line.startswith("info string"):
        return {}
    main, _, pv = line.partition(" pv ")
    out = {
        k: int(v)
        for k, v in re.findall(
            r"\b(depth|seldepth|nodes|nps|time|multipv|tbhits) (\d+)", main
        )
    }
    sign = 1 if board.turn else -1
    score = re.search(r"score (cp|mate) (-?\d+)", main)
    if score:
        out[score[1]] = sign * int(score[2])
    wdl = re.search(r"wdl (\d+) (\d+) (\d+)", main)
    if wdl:
        out["wdl"] = list(map(int, wdl.groups()))[::sign]
    if pv:
        b = board.copy(stack=False)
        moves = []
        san = []
        for u in pv.split()[:60]:
            try:
                mv = b.parse_uci(u)
            except ValueError:
                break
            if not mv:
                break
            san.append(b.san(mv))
            moves.append(u)
            b.push(mv)
        if moves:
            out.update(pv=moves, line=" ".join(san), best=moves[0])
    return out


class EngineManager:
    def __init__(self, key, cfg=None, custom=None, log=None, verify=False):
        self.key = key
        self.opts = parameters(key, cfg, custom, verify=verify)
        self.cap = {}
        self.q = queue.Queue()
        self.log = log or LOGS / "uci.log"
        self.child = None
        self.closed = False
        self.boot = []
        self.id = None
        start = time.perf_counter()
        cmd = [str(exe(key))]
        if key != "sf":
            cmd.append("--backend=" + self.opts["Backend"])
        self.child = Child(cmd, ROOT)
        self.p = self.child.p
        self.reader = threading.Thread(target=self._pump, daemon=True)
        self.reader.start()
        try:
            self.send("uci")
            self.until("uciok", 30)
            if "UCI_ShowWDL" in self.cap:
                self.opts["UCI_ShowWDL"] = "true"
            for name, val in self.opts.items():
                self.option(name, val)
            self.send("ucinewgame")
            self.ready()
            self.load_ms = round((time.perf_counter() - start) * 1000, 2)
        except BaseException:
            self.close()
            raise

    def _pump(self):
        try:
            with self.log.open("a", encoding="utf8", buffering=1) as log:
                for raw in self.p.stdout:
                    line = raw.strip()
                    log.write(f"{now()} [{self.key}] << {line}\n")
                    self.q.put(line)
        finally:
            self.q.put(None)

    def send(self, s):
        if self.p.poll() is not None:
            raise RuntimeError("引擎已退出")
        if "\n" in s or "\r" in s:
            raise ValueError("Invalid UCI")
        append(self.log, f"{now()} [{self.key}] >> {s}")
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def next(self, deadline, interval=180):
        try:
            line = self.q.get(
                timeout=max(0.001, min(interval, deadline - time.monotonic()))
            )
        except queue.Empty:
            raise TimeoutError("UCI 等待超时")
        if line is None:
            self.p.wait(timeout=3)
            raise RuntimeError(
                f"{self.key} 引擎退出 {self.p.returncode} " + " | ".join(self.boot[-5:])
            )
        if time.monotonic() > deadline:
            raise TimeoutError("搜索超时")
        if not line.startswith(("info ", "option ")) and len(self.boot) < 150:
            self.boot.append(line)
        if line.startswith("id name "):
            self.id = line[8:]
        if line.startswith("option name "):
            self.cap[line[12:].split(" type ")[0]] = line
        return line

    def until(self, match, timeout):
        deadline = time.monotonic() + timeout
        while self.next(deadline) != match:
            pass

    def option(self, k, v):
        if k not in self.cap:
            raise ValueError(f"{self.key} 不支持 {k}")
        desc = self.cap[k]
        if " type combo " in desc and str(v) not in [
            x.strip() for x in desc.split(" var ")[1:]
        ]:
            raise ValueError(f"{k} 不支持 {v}")
        limits = re.search(r" min (-?[\d.]+) max (-?[\d.]+)", desc)
        if limits and not float(limits[1]) <= float(v) <= float(limits[2]):
            raise ValueError(f"{k} 越界")
        self.send(f"setoption name {k} value {v}")

    def ready(self):
        self.send("isready")
        self.until("readyok", 80)

    def evidence(self):
        if self.key == "sf":
            return {"engine": self.id, "backend": "CPU / NNUE"}
        s = "\n".join(self.boot)
        path = self.opts["WeightsFile"].split("/")[-1]
        if (
            "default " + self.opts["Backend"] + " var "
            not in self.cap.get("Backend", "")
            or not all(x in s for x in [path, "GPU:", "CUDA Runtime version:"])
            or "Switching to [cuda]" in s
            or "error" in s.lower()
        ):
            raise RuntimeError("未能确认模型、GPU 或后端，请查看 UCI 日志")
        return dict(
            engine=self.id,
            backend=self.opts["Backend"],
            weights=path,
            gpu=re.search(r"GPU: (.+)", s)[1],
            runtime=re.search(r"CUDA Runtime version: (.+)", s)[1],
        )

    def search(
        self,
        board,
        mode,
        amount,
        pv=1,
        callback=None,
        stop=None,
        fresh=True,
        timeout=None,
    ):
        if mode not in ("depth", "movetime", "nodes"):
            raise ValueError("搜索模式不支持")
        n = budget(mode, amount)
        if board.is_game_over():
            raise ValueError("对局已经结束")
        pv = int_range(pv, 1, 12)
        if "MultiPV" in self.cap:
            self.option("MultiPV", pv)
        elif pv > 1:
            raise ValueError("该引擎没有 MultiPV")
        if fresh:
            self.send("ucinewgame")
        self.ready()
        moves = " ".join(m.uci() for m in board.move_stack)
        self.send(
            "position fen "
            + board.root().fen(en_passant="fen")
            + (" moves " + moves if moves else "")
        )
        start = time.monotonic()
        self.send(f"go {mode} {n}")
        deadline = start + (timeout or (n / 1000 + 20 if mode == "movetime" else 180))
        lines = {}
        trace = []
        stopped = False
        last_emit = 0

        def result():
            return dict(
                model=self.key,
                pvs=[lines[i] for i in sorted(lines) if i <= pv],
                trace=trace.copy(),
                elapsed_ms=round((time.monotonic() - start) * 1000, 2),
                load_ms=self.load_ms,
                pov="white",
                mode=mode,
                budget=n,
            )

        try:
            while True:
                if stop and stop.is_set() and not stopped:
                    self.send("stop")
                    stopped = True
                    deadline = time.monotonic() + 4
                try:
                    line = self.next(deadline, 0.15)
                except TimeoutError:
                    if time.monotonic() >= deadline:
                        raise
                    continue
                if line.startswith("bestmove "):
                    if stopped:
                        raise InterruptedError("已停止搜索")
                    best = line.split()[1]
                    if chess.Move.from_uci(best) not in board.legal_moves:
                        raise RuntimeError("非法落子 " + best)
                    return result() | dict(best=best, actual=self.evidence())
                info = info_line(line, board)
                if info:
                    i = info.get("multipv", 1)
                    cur = lines.setdefault(i, {})
                    if "cp" in info or "mate" in info:
                        cur.pop("cp", None)
                        cur.pop("mate", None)
                    cur.update(info)
                    if i == 1 and "best" in info:
                        trace.append(
                            {
                                k: cur[k]
                                for k in (
                                    "time",
                                    "nodes",
                                    "depth",
                                    "cp",
                                    "mate",
                                    "best",
                                )
                                if k in cur
                            }
                        )
                        if len(trace) > 500:
                            trace[1:251] = trace[1:251:2]
                    if callback and time.monotonic() - last_emit > 0.075:
                        callback(result())
                        last_emit = time.monotonic()
        except (TimeoutError, RuntimeError, BrokenPipeError):
            self.close()
            raise

    def close(self):
        if not self.closed and self.child:
            self.closed = True
            try:
                if self.p.poll() is None:
                    self.send("quit")
                self.p.wait(timeout=2)
            except Exception:
                pass
            self.child.close()
            self.reader.join(1)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
