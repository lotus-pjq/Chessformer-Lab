"""Read only the fields needed from lczero-common/proto/net.proto.
The parser keeps large tensors as memoryviews; it never executes model code.
"""

import gzip
import struct


def varint(buf, i):
    n = 0
    for shift in range(0, 70, 7):
        b = buf[i]
        i += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, i
    raise ValueError("Bad protobuf varint")


def fields(buf):
    i = 0
    while i < len(buf):
        key, i = varint(buf, i)
        wire = key & 7
        if wire == 0:
            v, i = varint(buf, i)
        else:
            if wire == 2:
                size, i = varint(buf, i)
            else:
                size = {1: 8, 5: 4}[wire]
            v = buf[i : i + size]
            i += size
            if i > len(buf):
                raise ValueError("Truncated protobuf")
        yield key >> 3, v


def size(layer):
    props = dict(fields(layer))
    if props.get(4, 1) not in (1, 2, 3):
        raise ValueError("Unexpected tensor encoding")
    data = props.get(3, b"")
    if len(data) % 2:
        raise ValueError("Invalid 16-bit tensor")
    return len(data) // 2


def subcount(data, sub):
    return sum(subcount(v, sub[k]) if k in sub else size(v) for k, v in fields(data))


def inspect_net(path):
    with gzip.open(path, "rb") as f:
        root = dict(fields(memoryview(f.read(800_000_000))))
    if struct.unpack("<I", root[1])[0] != 0x1C0:
        raise ValueError("Unexpected magic")
    fmt = dict(fields(dict(fields(root[4]))[2]))
    items = list(fields(root[10]))
    w = dict(items)
    report = {
        "license": bytes(root.get(2, b"")).decode(errors="replace").strip() or "unknown"
    }
    if 27 not in w:
        return report | dict(architecture="Lc0 ResNet" if 2 in w else "unknown")
    layers = [v for k, v in items if k == 27]
    smolgen = all(9 in dict(fields(dict(fields(v))[1])) for v in layers)
    report.update(
        architecture="Lc0 Transformer"
        + (" · Smolgen / GAB" if smolgen else "")
        + (" · Attention Policy" if fmt.get(4) == 3 or 19 in w else ""),
        layers=len(layers),
        heads=w.get(28, "unknown"),
        hidden=size(w[26]),
        network_format=fmt.get(3, "unknown"),
    )
    # Standard Weights layout. Skip scalar headcounts and reject unsupported extensions.
    if not (set(w) & {1, 2}) and all(1 <= k <= 45 for k in w):
        shapes = {
            27: {1: {9: {}}, 4: {}},
            21: {1: {9: {}}, 4: {}},
            41: {},
            3: {},
            6: {},
            11: {},
            12: {},
        }
        if 44 in w and any(k not in (1, 2, 3) for k, v in fields(w[44])):
            return report
        # BT4-6147500 predates PolicyHeadMap. Field 7 stores an additional direct
        # PolicyHead, identifiable by its five projection fields. Reject a true map.
        if 45 in w:
            for k, v in fields(w[45]):
                if k not in range(1, 8) or (
                    k == 7 and set(dict(fields(v))) != {3, 4, 5, 6, 7}
                ):
                    return report
        shapes[44] = {1: {11: {}}, 2: {11: {}}, 3: {11: {}}}
        shapes[45] = {i: {8: shapes[27], 10: {}, 11: {}} for i in range(3, 8)}
        report["parameters"] = sum(
            subcount(v, shapes[k]) if k in shapes else size(v)
            for k, v in items
            if k not in (24, 28)
        )
    return report
