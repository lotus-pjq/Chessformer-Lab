"""Only combine observations collected under the same experimental conditions."""

from collections import defaultdict

from .common import digest
from .elo import mean, rank
from .experiments import folder, list_runs, read


def analytics(group="", reference="", offset=0, benchmark=""):
    conditions = {}
    by_group = defaultdict(list)
    benchs = []
    for r in list_runs():
        if not r["progress"] or r["status"] == "running":
            continue
        c = r["settings"]
        if r["kind"] == "benchmark":
            benchs.append(r)
            continue
        if c["a"] == c["b"]:
            continue
        key = r["condition"]
        conditions.setdefault(
            key,
            dict(
                id=key,
                mode=c["mode"],
                budget=c["budget"],
                settings=c,
                hardware=r["hardware"],
                backend=r["backend"],
                ids=[],
                n=0,
                failed=0,
                participants=[],
                models={},
            ),
        )
        item = conditions[key]
        if any(
            k in item["models"] and v["sha256"] != item["models"][k]["sha256"]
            for k, v in r["models"].items()
        ):
            raise ValueError("同编号模型哈希不一致，无法合并")
        item["models"].update(r["models"])
        item["participants"] = list(item["models"])
        item["ids"].append(r["id"])
        item["n"] += r["progress"]
        if r["status"] != "completed" or r["errors"]:
            item["failed"] += 1
        by_group[key] += read(folder(r["id"]) / "rows.json")["games"]
    groups = list(conditions.values())
    b = next((x for x in benchs if x["id"] == benchmark), benchs[0] if benchs else None)
    rows = read(folder(b["id"]) / "rows.json")["bench"] if b else []
    data = dict(
        conditions=groups,
        benchmarks=[x["id"] for x in benchs],
        benchmark=b and b["id"],
        bench=rows,
        group=None,
        ref=None,
        ranking=[],
        heat=[],
        curves=[],
        unconnected=[],
    )
    if not groups:
        return data
    entry = conditions.get(group, groups[0])
    group = entry["id"]
    ref = (
        reference
        if reference in entry["participants"]
        else ("t1" if "t1" in entry["participants"] else entry["participants"][0])
    )
    games = by_group[group]
    table = rank(games, ref, offset)
    for item in table:
        key = item["id"]
        nps = []
        ms = []
        for g in games:
            if key not in (g["a"], g["b"]):
                continue
            side = "a" if g["a"] == key else "b"
            nps.append(g[side + "_nps"])
            ms.append(g[side + "_ms"])
        params = entry["models"][key]["parameters"]
        matches = []
        if (
            b
            and b["hardware"] == entry["hardware"]
            and b["backend"] == entry["backend"]
            and entry["models"][key]["sha256"] == b["models"].get(key, {}).get("sha256")
            and all(
                b["settings"].get(k) == entry["settings"].get(k)
                for k in ("threads", "batch", "preset", "max_batch")
            )
            and not any(entry["settings"][k] for k in ("options_a", "options_b"))
        ):
            matches = [
                x["peak_vram"]
                for x in rows
                if x["model"] == key
                and x["mode"] == entry["mode"]
                and x["budget"] == entry["budget"]
                and x["peak_vram"] is not None
            ]
        item.update(
            parameters=params,
            nps=mean(nps),
            ms=mean(ms),
            peak=max(matches, default=None),
        )
    ids = [x["id"] for x in table]
    heat = []
    for i, a in enumerate(ids):
        for j, d in enumerate(ids):
            s = [
                int(
                    (g["a"] == a and g["score"] == 1)
                    or (g["b"] == a and g["score"] == 0)
                )
                for g in games
                if {g["a"], g["b"]} == {a, d}
            ]
            if s:
                heat.append([i, j, round(sum(s) * 100 / len(s), 2), len(s)])

    def family(x):
        return digest(
            [
                x["hardware"],
                {
                    k: v
                    for k, v in x["settings"].items()
                    if k not in ("mode", "budget", "games", "watch", "a", "b")
                },
                {k: v["sha256"] for k, v in x["models"].items()},
                x["context"],
            ]
        )

    for x in groups:
        meta = read(folder(x["ids"][0]) / "metadata.json")
        x["context"] = digest(
            [meta["engines"], meta["backend"], meta["book_sha256"], meta["format"]]
        )
    points = []
    for x in groups:
        if x["mode"] in ("nodes", "movetime") and family(x) == family(entry):
            for p in rank(by_group[x["id"]], ref):
                points.append(
                    dict(id=p["id"], elo=p["elo"], mode=x["mode"], budget=x["budget"])
                )
    return data | dict(
        group=group,
        ref=ref,
        ranking=table,
        heat=heat,
        curves=points,
        unconnected=[i for i in entry["participants"] if i not in ids],
    )
