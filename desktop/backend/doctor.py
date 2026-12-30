import argparse
import socket
import subprocess
import sys
import traceback

import chess

from .common import (
    CONFIG,
    ENGINES,
    LOGS,
    ROOT,
    exe,
    models,
    now,
    read,
    save,
    sha,
    weight,
)
from .engine_manager import EngineManager
from .hardware import HOST, sample


def probe(key, log):
    m = models().get(key)
    if m:
        weight(m, True)
    with EngineManager(key, log=log) as e:
        b = chess.Board()
        for move in ["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4"]:
            b.push_san(move)
        out = e.search(b, "nodes", 100, pv=2, fresh=False)
        if out["best"] not in (mv.uci() for mv in b.legal_moves) or not out["pvs"]:
            raise ValueError("UCI search verification failed")
        if key != "sf" and out["actual"]["gpu"] != HOST.get("gpu"):
            raise ValueError("GPU mismatch")
        return dict(
            test="ok",
            verified_at=now(),
            backends=[out["actual"]["backend"]],
            evidence=out["actual"],
            legal_move=out["best"],
            fen=b.fen(),
            load_ms=out["load_ms"],
            search_ms=out["elapsed_ms"],
            nodes=out["pvs"][0].get("nodes"),
            supported=sorted(e.cap),
            wdl=out["pvs"][0].get("wdl"),
        )


def check_files(key):
    p = exe(key)
    manifest = read(p.with_suffix(".manifest.json"))
    tag = "stockfish" if key == "sf" else key
    if not manifest or manifest["sha256"] != ENGINES[tag]["sha256"]:
        raise ValueError("missing manifest " + tag)
    for name, checksum in manifest["files"].items():
        if sha(p.parent / name) != checksum:
            raise ValueError("corrupt " + name)


def verify(ids, update=True):
    reg = models()
    status = {}
    log = LOGS / "verification.log"
    for key in ids:
        try:
            status[key] = probe(key, log)
            print(
                key,
                "OK",
                status[key]["evidence"],
                status[key]["legal_move"],
                status[key]["nodes"],
                flush=True,
            )
        except Exception as err:
            traceback.print_exc()
            status[key] = dict(
                test="failed", error=str(err), verified_at=now(), backends=[]
            )
        if key in reg and update:
            reg[key] = {
                k: v
                for k, v in reg[key].items()
                if k
                not in {
                    "error",
                    "evidence",
                    "verified_at",
                    "legal_move",
                    "fen",
                    "supported",
                    "wdl",
                    "load_ms",
                    "search_ms",
                    "nodes",
                }
            } | status[key]
            save(CONFIG / "models.local.json", list(reg.values()))
    return status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--require-free", action="store_true")
    parser.add_argument("--startup", action="store_true")
    args = parser.parse_args()
    print("Chessformer Lab", ROOT, HOST, sample(), flush=True)
    with socket.socket() as s:
        s.settimeout(0.4)
        free = s.connect_ex(("127.0.0.1", args.port)) != 0
    print("127.0.0.1", args.port, "free" if free else "occupied", flush=True)
    if not free and args.require_free:
        print("Port in use. Set -Port or use existing service.")
        return 2
    checks = {}
    for k in ["lc0"] if args.only else ["lc0", "sf", "fastchess"]:
        try:
            check_files(k)
            if k == "fastchess":
                v = subprocess.check_output(
                    [str(exe(k)), "--version"],
                    cwd=ROOT,
                    timeout=10,
                    stderr=subprocess.STDOUT,
                ).decode(errors="replace")
                print(v[:200])
                if "1.8.3" not in v:
                    raise ValueError(v)
            checks[k] = "ok"
        except Exception as e:
            print(k, e)
            checks[k] = str(e)
    if args.startup and not (ROOT / "frontend/dist/index.html").exists():
        print("Missing web assets. Run setup.ps1")
        return 1
    ids = args.only or [*models(), "sf"]
    tests = verify(ids)
    report = dict(
        date=now(),
        host=HOST,
        hardware=sample(),
        port_free=free,
        engines=checks,
        models=tests,
    )
    save(LOGS / ("pilot.json" if args.only else "doctor.json"), report)
    bad = [k for k, s in tests.items() if s["test"] != "ok"]
    if bad or any(v != "ok" for v in checks.values()):
        print("Failures:", bad, "see logs/verification.log")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
