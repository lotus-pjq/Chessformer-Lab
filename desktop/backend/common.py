import hashlib
import json
import os
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
EXP = ROOT / "results/experiments"
LOGS = ROOT / "logs"
for d in (EXP, LOGS, ROOT / "openings"):
    d.mkdir(exist_ok=True, parents=True)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


_io_lock = threading.RLock()


def read(path, default=None):
    with _io_lock:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return default
    return json.loads(text)


def replace_temp(name, path):
    # Open handles without FILE_SHARE_DELETE temporarily block replacement on Windows.
    for attempt in range(25):
        try:
            with _io_lock:
                os.replace(name, path)
            return
        except PermissionError:
            if attempt == 24:
                raise
            time.sleep(min(0.01 * (attempt + 1), 0.18))


def save(path, data):
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf8", delete=False
    ) as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    replace_temp(f.name, path)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


ENGINES = read(CONFIG / "engines.json")
DEFAULTS = read(CONFIG / "benchmark.json")


def models():
    return {m["id"]: m for m in read(CONFIG / "models.local.json", read(CONFIG / "models.json"))}


def model_info(key):
    if key == "sf":
        return {
            "id": "sf",
            "name": "Stockfish " + ENGINES["stockfish"]["version"],
            "architecture": "NNUE",
            "sha256": sha(exe(key)),
            "test": "ok",
        }
    m = models().get(key)
    if not m:
        raise ValueError("未知模型")
    return m


def exe(key):
    return (
        ROOT
        / ENGINES[
            "fastchess" if key == "fastchess" else "stockfish" if key == "sf" else "lc0"
        ]["exe"]
    )


def weight(m, verify=False):
    p = (ROOT / m["path"]).resolve()
    if not p.is_relative_to((ROOT / "weights").resolve()) or not p.is_file():
        raise ValueError("缺少模型文件 " + str(m["name"]))
    if p.stat().st_size != m["bytes"] or (verify and sha(p) != m["sha256"]):
        raise ValueError("权重与注册值不一致 " + m["name"])
    return p


def int_range(v, lo, hi):
    if isinstance(v, bool) or not str(v).isdigit() or not lo <= int(v) <= hi:
        raise ValueError(f"请输入 {lo} 到 {hi} 的整数")
    return int(v)


def budget(mode, n):
    limits = {
        "nodes": (1, 5000000),
        "movetime": (1, 300000),
        "depth": (1, 60),
        "clock": (100, 3600000),
    }
    if mode not in limits:
        raise ValueError("无效预算")
    return int_range(n, *limits[mode])


def rel_path(p, base=ROOT):
    return os.path.relpath(p, base).replace("\\", "/")


def append(path, txt):
    with path.open("a", encoding="utf8") as f:
        f.write(txt + "\n")
