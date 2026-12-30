"""Local score Elo and fractional Bradley-Terry with simultaneous bounded-score intervals."""

from collections import defaultdict
from math import inf, isfinite, log, log10

import numpy as np


def elo(s):
    if s <= 0:
        return -inf
    if s >= 1:
        return inf
    return 400 * log10(s / (1 - s))


def num(x):
    if x == 0:
        return 0
    return round(x, 2) if isfinite(x) else ("+∞" if x > 0 else "−∞")


def ci(scores, alpha=0.05):
    """Invert two Chernoff-KL tails for independent [0,1] opening clusters.
    Unequal cluster weights use weighted Hoeffding. Repeated FENs share a cluster.
    """
    groups = defaultdict(list)
    for key, s in scores:
        groups[key].append(s)
    n = len(scores)
    if not n:
        return None, None
    mean = sum(s for _, s in scores) / n
    sizes = [len(v) for v in groups.values()]
    if len(set(sizes)) > 1:
        eps = (log(2 / alpha) * sum(x * x for x in sizes) / (2 * n * n)) ** 0.5
        return elo(max(0, mean - eps)), elo(min(1, mean + eps))

    def lower(p):
        if p == 0:
            return 0.0
        a, b = 0.0, p
        for _ in range(60):
            q = (a + b) * 0.5
            if q <= 0 or q >= 1:
                break
            kl = p * log(p / q) + ((1 - p) * log((1 - p) / (1 - q)) if p < 1 else 0)
            if kl * len(groups) > log(2 / alpha):
                a = q
            else:
                b = q
        return (a + b) / 2

    return elo(lower(mean)), elo(1 - lower(1 - mean))


def mean(xs):
    valid = [x for x in xs if x is not None]
    return round(sum(valid) / len(valid), 3) if valid else None


def stats(rows):
    n = len(rows)
    w = sum(x["score"] == 1 for x in rows)
    l = sum(x["score"] == 0 for x in rows)
    d = n - w - l
    s = (w + 0.5 * d) / n if n else None
    lo, hi = ci([(r["opening"], r["score"]) for r in rows])

    def rate(side):
        return mean([int(r["score"] == 1) for r in rows if r["white"] == side])

    def flag(*vals):
        return sum(x["termination"] in vals for x in rows)

    def weighted(name, count):
        den = sum(r[count] for r in rows)
        return round(sum(r[name] for r in rows) / den, 2) if den else None

    return dict(
        n=n,
        w=w,
        d=d,
        l=l,
        score=s,
        win=w / n if n else None,
        white=rate("A"),
        black=rate("B"),
        elo=num(elo(s)) if n else None,
        lo=num(lo) if n else None,
        hi=num(hi) if n else None,
        clusters=len(set(x["opening"] for x in rows)),
        moves=mean([r["plies"] / 2 for r in rows]),
        time=weighted("sum_ms", "times"),
        nps=weighted("sum_nps", "nps_samples"),
        timeouts=flag("time_forfeit"),
        illegal=flag("illegal_move"),
        crashes=flag("disconnect", "stall"),
    )


def rank(rows, ref, offset=0):
    """Each row: a,b,score,opening. Unconnected groups are not assigned a rating."""
    nodes = {ref}
    for _ in range(len({r["a"] for r in rows} | {r["b"] for r in rows})):
        for r in rows:
            if {r["a"], r["b"]} & nodes:
                nodes.update((r["a"], r["b"]))
    ids = [ref] + sorted(nodes - {ref})
    n = len(ids)
    if n < 2:
        return []
    edges = defaultdict(list)
    totals = defaultdict(list)
    for r in rows:
        a, b, s = r["a"], r["b"], r["score"]
        if a not in nodes or a == b:
            continue
        i, j = ids.index(a), ids.index(b)
        edges[min(i, j), max(i, j)].append((r["opening"], s if i < j else 1 - s))
        totals[a].append(s)
        totals[b].append(1 - s)
    # Half a pseudo-win for each side per observed edge ensures a finite estimate.
    theta = np.zeros(n)
    for _ in range(80):
        grad = np.zeros(n)
        h = np.zeros((n, n))
        for (i, j), samples in edges.items():
            p = 1 / (1 + np.exp(np.clip(theta[j] - theta[i], -50, 50)))
            weight = len(samples) + 1
            delta = sum(s for _, s in samples) + 0.5 - weight * p
            grad[i] += delta
            grad[j] -= delta
            curv = weight * p * (1 - p)
            h[i, i] += curv
            h[j, j] += curv
            h[i, j] -= curv
            h[j, i] -= curv
        step = np.linalg.solve(h[1:, 1:], grad[1:])
        theta[1:] += np.clip(step, -3, 3)
        if max(abs(step)) < 1e-9:
            break
    # D[i,j] upper-bounds strength_i - strength_j. Union bound over edges.
    bounds = np.full((n, n), inf)
    np.fill_diagonal(bounds, 0.0)
    for (i, j), samples in edges.items():
        lo, hi = ci(samples, 0.05 / len(edges))
        bounds[i, j] = hi
        bounds[j, i] = -lo
    for k in range(n):
        bounds = np.minimum(bounds, bounds[:, k, None] + bounds[None, k, :])
    inconsistent = bool(np.any(np.diag(bounds) < -1e-6))
    out = []
    for i, key in enumerate(ids):
        s = totals[key]
        z = float(theta[i]) * 400 / log(10)
        out.append(
            dict(
                id=key,
                elo=round(z, 2),
                shifted=round(z + offset, 2),
                lo=None if inconsistent else num(float(-bounds[0, i])),
                hi=None if inconsistent else num(float(bounds[i, 0])),
                n=len(s),
                w=s.count(1),
                l=s.count(0),
                d=s.count(0.5),
                score=mean(s),
            )
        )
    return sorted(out, key=lambda r: -r["elo"])
