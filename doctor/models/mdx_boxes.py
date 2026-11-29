# Fixes the box and index defects of a model (empty extents, matrix ids that are no node).
import math
import struct

from doctor.models import mdxnodes as mn



def bounds(vs):
    mn_ = [1e30, 1e30, 1e30]
    mx_ = [-1e30, -1e30, -1e30]
    for i in range(0, len(vs), 3):
        for k in range(3):
            mn_[k] = min(mn_[k], vs[i + k])
            mx_[k] = max(mx_[k], vs[i + k])
    return mn_, mx_


def extents_from(mn_, mx_):
    r = math.sqrt(max((mx_[i] - mn_[i]) ** 2 for i in range(3))) / 2.0
    return (r, mn_[0], mn_[1], mn_[2], mx_[0], mx_[1], mx_[2])


def fix(data):
    chunks = mn.parse_chunks(data)
    info = {"mats": 0, "geo_ext": 0, "modl_ext": False, "seqs": 0}
    geos = next((c[1] for c in chunks if c[0] == b"GEOS"), None)
    if geos is None:
        return data, {"skip": "no GEOS"}

    pivt = next((c[1] for c in chunks if c[0] == b"PIVT"), None)
    nnos = (len(pivt) // 12) if pivt else 0

    gsets = mn.split_geosets(geos)
    all_min = [1e30, 1e30, 1e30]
    all_max = [-1e30, -1e30, -1e30]
    for g in gsets:
        parts, after = mn.geoset_parts(g)
        nv = parts[b"VRTX"][1]
        vs = struct.unpack_from("<%df" % (nv * 3), g, parts[b"VRTX"][2])
        mn_, mx_ = bounds(vs)
        for k in range(3):
            all_min[k] = min(all_min[k], mn_[k])
            all_max[k] = max(all_max[k], mx_[k])

        nmtgc = parts[b"MTGC"][1]
        off_mats = parts[b"MATS"][2]
        for i in range(nmtgc):
            m = struct.unpack_from("<I", g, off_mats + i * 4)[0]
            if nnos and m >= nnos:
                struct.pack_into("<I", g, off_mats + i * 4, 0)
                info["mats"] += 1

        ext = struct.unpack_from("<7f", g, after + 12)
        if all(abs(v) < 1e-6 for v in ext):
            struct.pack_into("<7f", g, after + 12, *extents_from(mn_, mx_))
            info["geo_ext"] += 1

    new_geos = b"".join(struct.pack("<I", len(g) + 4) + bytes(g) for g in gsets)
    for c in chunks:
        if c[0] == b"GEOS":
            c[1] = bytearray(new_geos)

    modl = next((c[1] for c in chunks if c[0] == b"MODL"), None)
    if modl is not None and len(modl) >= 372:
        ext = struct.unpack_from("<7f", modl, 340)
        if all(abs(v) < 1e-6 for v in ext):
            struct.pack_into("<7f", modl, 340, *extents_from(all_min, all_max))
            info["modl_ext"] = True
        ext_modl = struct.unpack_from("<7f", modl, 340)
    else:
        ext_modl = extents_from(all_min, all_max)

    seqs = next((c[1] for c in chunks if c[0] == b"SEQS"), None)
    if seqs is not None:
        n = len(seqs) // 132
        for i in range(n):
            o = i * 132 + 104
            if o + 28 > len(seqs):
                break
            ext = struct.unpack_from("<7f", seqs, o)
            if ext[0] <= 0 or math.isnan(ext[0]) or math.isinf(ext[0]) \
                    or any(math.isnan(v) or math.isinf(v) for v in ext[1:7]):
                struct.pack_into("<7f", seqs, o, *ext_modl)
                info["seqs"] += 1

    out = b"MDLX" + b"".join(c[0] + struct.pack("<I", len(c[1])) + bytes(c[1]) for c in chunks)
    return out, info
