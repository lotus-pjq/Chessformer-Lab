"""Install pinned upstream releases without changing PATH or system packages."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.weights import inspect_net


def checksum(path):
    if path.is_file():
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url, dest, digest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if checksum(dest) == digest:
        print("OK", dest.name, flush=True)
        return
    temp = dest.with_suffix(dest.suffix + ".part")
    print("GET", url, flush=True)
    flags = [
        "curl.exe",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "-fLsS",
        "--retry",
        "3",
        "--connect-timeout",
        "30",
        "--speed-limit",
        "500",
        "--speed-time",
        "60",
    ]
    if temp.exists():
        subprocess.run([*flags, "-C", "-", url, "-o", str(temp)])
    if checksum(temp) != digest:
        subprocess.run([*flags, url, "-o", str(temp)], check=True)
    if checksum(temp) != digest:
        raise ValueError("SHA256 mismatch " + str(temp))
    temp.replace(dest)


def engine(key):
    info = engines[key]
    exe = ROOT / info["exe"]
    marker = exe.with_suffix(".manifest.json")
    if marker.exists():
        m = json.loads(marker.read_text())
        if m["sha256"] == info["sha256"] and all(
            checksum(exe.parent / k) == v for k, v in m["files"].items()
        ):
            print("OK", key, flush=True)
            return
    archive = cache / (key + ".zip")
    fetch(info["url"], archive, info["sha256"])
    exe.parent.mkdir(parents=True, exist_ok=True)
    installed = {}
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            name = Path(entry.filename).name
            low = name.lower()
            if entry.is_dir() or not name or len(Path(entry.filename).parts) > 2:
                continue
            if low.endswith(".exe"):
                if not low.startswith(key) or "training" in low:
                    continue
                name = exe.name
            elif not (
                low.endswith((".dll", ".txt", ".md", ".nnue", "-license"))
                or low.startswith(("license", "copying", "authors"))
            ):
                continue
            dest = exe.parent / name
            print("Installing", name, flush=True)
            with z.open(entry) as src, dest.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            installed[name] = checksum(dest)
    if exe.name not in installed:
        raise FileNotFoundError(exe)
    marker.write_text(
        json.dumps({"sha256": info["sha256"], "files": installed}, indent=2)
    )


def model(m):
    p = ROOT / m["path"]
    if "revision" in m:
        fetch(f"{m['source']}/resolve/{m['revision']}/{p.name}", p, m["sha256"])
        if p.stat().st_size != m["bytes"]:
            raise ValueError(p)
        props = inspect_net(p)
        if not props["architecture"].startswith("Lc0 Transformer"):
            raise ValueError(m["name"])
        for k in ("hidden", "layers", "heads"):
            if m[k] != "unknown" and m[k] != props[k]:
                raise ValueError((m["name"], k, props[k]))
        m.update(props)
        print(m["name"], props, flush=True)


if __name__ == "__main__":
    cache = Path(os.environ.get("CF_CACHE", ROOT / ".cache"))
    for d in (
        "weights/chessformer",
        "weights/resnet",
        "logs",
        "results/experiments",
        "openings",
    ):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    engines = json.loads((ROOT / "config/engines.json").read_text(encoding="utf8"))
    reg = ROOT / "config/models.local.json"
    source = reg if reg.exists() else ROOT / "config/models.json"
    models = json.loads(source.read_text(encoding="utf8"))
    targets = sys.argv[1:] or list(engines) + [m["id"] for m in models]
    for key in engines:
        if key in targets:
            engine(key)
    for m in models:
        if m["id"] in targets:
            model(m)
            reg.write_text(
                json.dumps(models, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
