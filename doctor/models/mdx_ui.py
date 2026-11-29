# Copies of the models shown in interface frames, turned to face the screen.
import math
import re
import struct

from doctor.fix import mdx_struct
from doctor.models import mdxcheck


CAMERA_SIZE = 120
TEXTURE_SIZE = 268


def _walk(data):
    chunks, err = mdxcheck.walk_path(data)
    if err:
        raise ValueError('the model chunks do not close: %s' % err)
    return chunks


def cameras(data):
    out = []
    for tag, size, off in _walk(data):
        if tag != b'CAMS':
            continue
        q, end = off, off + size
        while q + CAMERA_SIZE <= end:
            sz = struct.unpack_from('<I', data, q)[0] & 0xFFFFFF
            if sz < CAMERA_SIZE or q + sz > end:
                break
            name = data[q + 4:q + 84].split(b'\0', 1)[0].decode('latin-1')
            pos = struct.unpack_from('<3f', data, q + 84)
            fov, _far, _near = struct.unpack_from('<3f', data, q + 96)
            tgt = struct.unpack_from('<3f', data, q + 108)
            out.append((name, pos, tgt, fov))
            q += sz
    return out


def without_glow(data, transparent='devos\\transparente.tga',
                 team='ReplaceableTextures\\TeamColor\\TeamColor00.blp'):
    chunks = _walk(data)
    buf = bytearray(data)
    n = 0
    for tag, size, off in chunks:
        if tag != b'TEXS':
            continue
        for k in range(size // TEXTURE_SIZE):
            p = off + k * TEXTURE_SIZE
            rid = struct.unpack_from('<I', buf, p)[0]
            if rid not in (1, 2):
                continue
            path = (transparent if rid == 2 else team).encode('ascii')[:259].ljust(260, b'\0')
            struct.pack_into('<I', buf, p, 0)
            buf[p + 4:p + 264] = path
            n += 1
    new = bytes(buf)
    _walk(new)
    return new, n


NODE_AT_START = (b'BONE', b'HELP', b'EVTS', b'CLID')
NODE_AFTER_SIZE = (b'LITE', b'ATCH', b'PREM', b'PRE2', b'RIBB', b'CORN')
CLID_SIZE = {0: 24, 1: 24, 2: 16, 3: 28}


def _entries(data, chunks):
    out = []
    for tag, size, off in chunks:
        if tag not in NODE_AT_START and tag not in NODE_AFTER_SIZE:
            continue
        q, end = off, off + size
        while q < end:
            if tag in NODE_AFTER_SIZE:
                total = struct.unpack_from('<I', data, q)[0]
                if total < 4 + 96:
                    raise ValueError('a %s entry of %d bytes' % (tag.decode(), total))
                out.append((tag, q, q + 4, q + total))
                q += total
                continue
            nsz = struct.unpack_from('<I', data, q)[0]
            if nsz < 96:
                raise ValueError('a %s node of %d bytes' % (tag.decode(), nsz))
            e0 = q
            q += nsz
            if tag == b'BONE':
                q += 8
            elif tag == b'EVTS' and data[q:q + 4] == b'KEVT':
                q += 12 + 4 * struct.unpack_from('<I', data, q + 4)[0]
            elif tag == b'CLID':
                kind = struct.unpack_from('<I', data, q)[0]
                if kind not in CLID_SIZE:
                    raise ValueError('a collision shape of type %d' % kind)
                q += 4 + CLID_SIZE[kind]
            out.append((tag, e0, e0, q))
        if q != end:
            raise ValueError('the %s chunk does not close on its entries' % tag.decode())
    return out


def _nodes(data, chunks):
    return [(tag, no) for tag, _e0, no, _e1 in _entries(data, chunks)]


def to_helpers(data, which=None):
    chunks = _walk(data)
    ents = _entries(data, chunks)

    def turns(tag, no):
        if tag in (b'BONE', b'HELP'):
            return False
        return which is None or struct.unpack_from('<i', data, no + 84)[0] in which
    if not any(turns(tag, no) for tag, _e0, no, _e1 in ents):
        return data, 0
    helpers, stay = [], {}
    n = 0
    for tag, e0, no, e1 in ents:
        if tag == b'HELP':
            helpers.append((struct.unpack_from('<i', data, no + 84)[0], data[e0:e1]))
        elif turns(tag, no):
            node = bytearray(data[no:no + struct.unpack_from('<I', data, no)[0]])
            struct.pack_into('<I', node, 92, struct.unpack_from('<I', node, 92)[0] & 0xFF)
            helpers.append((struct.unpack_from('<i', node, 84)[0], bytes(node)))
            n += 1
        else:
            stay.setdefault(tag, []).append(data[e0:e1])
    helpers.sort(key=lambda h: h[0])
    help_chunk = b''.join(h[1] for h in helpers)
    help_chunk = b'HELP' + struct.pack('<I', len(help_chunk)) + help_chunk
    tags = [c[0] for c in chunks]
    after = None if b'HELP' in tags else b'BONE' if b'BONE' in tags else tags[-1]
    out = []
    for tag, size, off in chunks:
        if tag == b'HELP':
            out.append(help_chunk)
        elif tag in NODE_AT_START or tag in NODE_AFTER_SIZE:
            body = b''.join(stay.get(tag, []))
            if body:
                out.append(tag + struct.pack('<I', len(body)) + body)
        else:
            out.append(data[off - 8:off + size])
        if tag == after:
            out.append(help_chunk)
    new = data[:4] + b''.join(out)
    if len(_nodes(new, _walk(new))) != len(ents):
        raise ValueError('the copy with helpers does not have the same nodes')
    return new, n


PREVIEW_CHUNKS = (b'VERS', b'MODL', b'SEQS', b'GLBS', b'MTLS', b'TEXS', b'TXAN', b'GEOS', b'BONE', b'HELP', b'PIVT')
PREVIEW_DROPPED = (b'CAMS', b'GEOA')


def preview_chunks(data):
    copy, n = to_helpers(data)
    chunks = _walk(copy)
    for tag, _size, _off in chunks:
        if tag not in PREVIEW_CHUNKS and tag not in PREVIEW_DROPPED:
            raise ValueError('chunk %r is not one a preview copy carries' % tag.decode('latin-1'))
    return copy[:4] + b''.join(copy[off - 8:off + size] for tag, size, off in chunks if tag in PREVIEW_CHUNKS), n


def view_matrix(direction):
    dx, dy, dz = (float(v) for v in direction)
    n = (dx * dx + dy * dy + dz * dz) ** 0.5
    if n < 1e-9:
        raise ValueError('a camera with no direction')
    b = (dx / n, dy / n, dz / n)
    f = (-b[0], -b[1], -b[2])
    r = (f[1], -f[0], 0.0)
    nr = (r[0] * r[0] + r[1] * r[1]) ** 0.5
    if nr < 1e-6:
        raise ValueError('a camera looking straight down or up: the model already shows that way')
    r = (r[0] / nr, r[1] / nr, 0.0)
    u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    return (r, u, b)


def _quaternion(m):
    (m00, m01, m02), (m10, m11, m12), (m20, m21, m22) = m
    tr = m00 + m11 + m22
    if tr > 0:
        s = (tr + 1.0) ** 0.5 * 2
        return ((m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, 0.25 * s)
    if m00 > m11 and m00 > m22:
        s = (1.0 + m00 - m11 - m22) ** 0.5 * 2
        return (0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s)
    if m11 > m22:
        s = (1.0 + m11 - m00 - m22) ** 0.5 * 2
        return ((m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s)
    s = (1.0 + m22 - m00 - m11) ** 0.5 * 2
    return ((m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s)


def _extent(buf, p, m):
    mn = struct.unpack_from('<3f', buf, p + 4)
    mx = struct.unpack_from('<3f', buf, p + 16)
    if mn == mx:
        return
    corner_points = [(a, b, c) for a in (mn[0], mx[0]) for b in (mn[1], mx[1]) for c in (mn[2], mx[2])]
    rot = [tuple(sum(m[i][k] * c[k] for k in range(3)) for i in range(3)) for c in corner_points]
    struct.pack_into('<3f', buf, p + 4, *(min(c[i] for c in rot) for i in range(3)))
    struct.pack_into('<3f', buf, p + 16, *(max(c[i] for c in rot) for i in range(3)))


def facing_screen(data, direction=(1.0, 0.0, 0.0), name='DevoUIRoot', make_bone=False):
    chunks = _walk(data)
    tags = [c[0] for c in chunks]
    if make_bone and b'BONE' not in tags and b'PIVT' in tags:
        after_diag = (b'LITE', b'HELP', b'ATCH', b'PIVT', b'PREM', b'PRE2', b'RIBB', b'EVTS', b'CAMS', b'CLID', b'CORN')
        where = next(off - 8 for tag, _size, off in chunks if tag in after_diag)
        data = data[:where] + b'BONE' + struct.pack('<I', 0) + data[where:]
        chunks = _walk(data)
        tags = [c[0] for c in chunks]
    if b'BONE' not in tags or b'PIVT' not in tags:
        raise ValueError('a model with no bones or pivots')
    m = view_matrix(direction)
    q = _quaternion(m)
    nodes = _nodes(data, chunks)
    ids = sorted(struct.unpack_from('<i', data, o + 84)[0] for _t, o in nodes)
    if ids != list(range(len(nodes))):
        raise ValueError('object ids that are not 0..n-1')
    bone_nodes = [o for t, o in nodes if t == b'BONE']
    new_object_id = len(bone_nodes)
    if sorted(struct.unpack_from('<i', data, o + 84)[0] for o in bone_nodes) != list(range(new_object_id)):
        raise ValueError('bones that are not the first object ids')
    pivt = next(c for c in chunks if c[0] == b'PIVT')
    if pivt[1] != 12 * len(nodes):
        raise ValueError('%d pivots for %d nodes' % (pivt[1] // 12, len(nodes)))
    buf = bytearray(data)
    for _t, o in nodes:
        oid, parent_id = struct.unpack_from('<ii', buf, o + 84)
        if oid >= 0x7FFFFFFF or parent_id >= 0x7FFFFFFF:
            raise ValueError('node id %d / parent %d out of range' % (oid, parent_id))
        if oid >= new_object_id:
            struct.pack_into('<i', buf, o + 84, oid + 1)
        if parent_id == -1:
            struct.pack_into('<i', buf, o + 88, new_object_id)
        elif parent_id >= new_object_id:
            struct.pack_into('<i', buf, o + 88, parent_id + 1)
    for tag, size, off in chunks:
        if tag == b'MODL' and size >= 368:
            _extent(buf, off + 340, m)
        elif tag == b'SEQS':
            for k in range(size // 132):
                _extent(buf, off + k * 132 + 104, m)
    glbs = next((c for c in chunks if c[0] == b'GLBS'), None)
    n_glbs = glbs[1] // 4 if glbs else 0
    anim_track = b'KGRT' + struct.pack('<IIi', 1, 0, n_glbs) + struct.pack('<I4f', 0, *q)
    node_body = name.encode('ascii')[:79].ljust(80, b'\0') + struct.pack('<iiI', new_object_id, -1, 0x100) + anim_track
    bone_node = struct.pack('<I', 4 + len(node_body)) + node_body + struct.pack('<ii', -1, -1)
    out = []
    for tag, size, off in chunks:
        chunk_body = bytes(buf[off:off + size])
        if tag == b'BONE':
            chunk_body += bone_node
        elif tag == b'PIVT':
            chunk_body = chunk_body[:12 * new_object_id] + struct.pack('<3f', 0, 0, 0) + chunk_body[12 * new_object_id:]
        elif tag == b'BPOS':
            n = struct.unpack_from('<I', chunk_body, 0)[0]
            ident = struct.pack('<12f', 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)
            chunk_body = (
                struct.pack('<I', n + 1)
                + chunk_body[4 : 4 + 48 * new_object_id]
                + ident
                + chunk_body[4 + 48 * new_object_id :]
            )
        elif tag == b'GLBS':
            chunk_body += struct.pack('<I', 1000)
        out.append(tag + struct.pack('<I', len(chunk_body)) + chunk_body)
        if glbs is None and tag == (b'SEQS' if b'SEQS' in tags else b'MODL'):
            out.append(b'GLBS' + struct.pack('<II', 4, 1000))
    new = bytes(buf[:4]) + b''.join(out)
    _walk(new)
    if len(_nodes(new, _walk(new))) != len(nodes) + 1:
        raise ValueError('the turned copy does not have one node more')
    return new


def is_world_model(data, limit=2.0):
    try:
        chunks = _walk(data)
    except ValueError:
        return False
    for tag, size, off in chunks:
        if tag != b'GEOS':
            continue
        q, end = off, off + size
        while q + 12 <= end:
            sz = struct.unpack_from('<I', data, q)[0]
            if data[q + 4:q + 8] != b'VRTX' or sz < 12:
                return False
            nv = struct.unpack_from('<I', data, q + 8)[0]
            if q + 12 + 12 * nv > end:
                return False
            vs = struct.unpack_from('<%df' % (nv * 3), data, q + 12)
            if vs and max(abs(v) for v in vs) > limit:
                return True
            q += sz
    return False


def unshaded(data):
    m = mdx_struct.read(data)
    buf = bytearray(data)
    n = 0
    for mat in m.mats:
        for lay in mat['layers']:
            if not lay['shading'] & 0x1:
                struct.pack_into('<I', buf, lay['off'] + 8, lay['shading'] | 0x1)
                n += 1
    return bytes(buf), n


def stand_only(data, _portrait_last=True):
    for tag, size, off in _walk(data):
        if tag != b'SEQS' or size < 132:
            continue
        seqs = [data[off + i * 132:off + (i + 1) * 132] for i in range(size // 132)]
        name_list = [s[:80].split(b'\0', 1)[0].decode('latin-1').strip().lower() for s in seqs]
        pure = [i for i, n in enumerate(name_list) if re.match(r'^stand(\s*[-_]?\s*(\d+|one|two|three))?$', n)]
        pose = [i for i, n in enumerate(name_list) if n.startswith('stand') and not re.search(
            r'ready|channel|victory|hit|work|defend|swim|gold|lumber|fast|morph|alternate' +
            ('|portrait' if _portrait_last else ''), n)]
        rest = [i for i, n in enumerate(name_list) if n.startswith('stand')]
        if _portrait_last:
            rest = [i for i in rest if 'portrait' not in name_list[i]] or rest
        keep = seqs[(pure or pose or rest or [0])[0]]
        new = data[:off - 4] + struct.pack('<I', 132) + keep + data[off + size:]
        _walk(new)
        return new
    return data


def _without_chunks(data, tags):
    chunks = _walk(data)
    return data[:4] + b''.join(data[off - 8:off + size] for tag, size, off in chunks if tag not in tags)


def no_cameras(data):
    return _without_chunks(data, (b'CAMS',))


def quiet_emitters(data):
    m = mdx_struct.read(data)
    buf = bytearray(data)
    n = 0
    for node in m.nodes:
        first = node['end']
        if node['kind'] == b'PRE2' and first + 171 <= node.get('entry_end', 0):
            struct.pack_into('<3f', buf, first + 20, 0.0, 0.0, 0.0)
            struct.pack_into('<3f', buf, first + 95, 0.0, 0.0, 0.0)
            n += 1
        elif node['kind'] == b'RIBB' and first + 52 <= node.get('entry_end', 0):
            struct.pack_into('<I', buf, first + 32, 0)
            n += 1
        elif node['kind'] == b'PREM' and first + 4 <= node.get('entry_end', 0):
            struct.pack_into('<f', buf, first, 0.0)
            n += 1
    return bytes(buf), n


def _alpha_in_stand(m, data, i, geoa, s0, s1, whole=False):
    for t in m.tracks:
        if whole and t.tag == 'KGAO' and t.owner == 'GEOA %d' % i and t.gseq < 0:
            inside = [
                struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0]
                for k, f in enumerate(t.frames)
                if s0 <= f <= s1
            ]
            if inside:
                return max(inside)
            continue
        if whole and t.tag == 'KGAO' and t.owner == 'GEOA %d' % i and t.count:
            return max(struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0] for k in range(t.count))
        if t.tag == 'KGAO' and t.owner == 'GEOA %d' % i and t.gseq < 0:
            for k, f in enumerate(t.frames):
                if s0 <= f <= s1:
                    return struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0]
    return geoa['alpha']


def stand_geosets(data, free_bones=True, whole=False):
    m = mdx_struct.read(data)
    if not m.seqs or not m.geoa:
        return data, 0
    s0, s1 = m.seqs[0]['start'], m.seqs[0]['end']
    buf = bytearray(data)
    n = 0
    for i, g in enumerate(m.geoa):
        if _alpha_in_stand(m, data, i, g, s0, s1, whole) > 0.01 or not 0 <= g['geoset'] < len(m.geos):
            continue
        off = m.geos[g['geoset']]['off']
        if bytes(buf[off + 4:off + 8]) != b'VRTX':
            continue
        nv = struct.unpack_from('<I', buf, off + 8)[0]
        buf[off + 12:off + 12 + 12 * nv] = b'\0' * (12 * nv)
        n += 1
    if free_bones:
        for node in m.nodes:
            if node['kind'] == b'BONE' and node.get('geoset_anim', -1) != -1 and node['end'] + 8 <= len(buf):
                struct.pack_into('<i', buf, node['end'] + 4, -1)
    return _without_chunks(bytes(buf), (b'GEOA',)), n


def _layer_alpha_zero(data, lay, s0, s1):
    for t in lay['tracks']:
        if t.tag != 'KMTA' or not t.count:
            continue
        ks = range(t.count) if t.gseq >= 0 else [k for k, f in enumerate(t.frames) if s0 <= f <= s1]
        if ks:
            return all(struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0] <= 0.01 for k in ks)
    return lay['alpha'] <= 0.01


def stand_layers(data):
    m = mdx_struct.read(data)
    if len(m.seqs) != 1:
        return data, 0
    s0, s1 = m.seqs[0]['start'], m.seqs[0]['end']
    buf = bytearray(data)
    n = 0
    for g in m.geos:
        if 'VRTX' not in g['parts'] or not 0 <= g.get('material', -1) < len(m.mats):
            continue
        lays = m.mats[g['material']]['layers']
        if not lays or not all(_layer_alpha_zero(data, lay, s0, s1) for lay in lays):
            continue
        nv, off = g['parts']['VRTX']
        if any(buf[off:off + 12 * nv]):
            buf[off:off + 12 * nv] = b'\0' * (12 * nv)
            n += 1
    return (bytes(buf), n) if n else (data, 0)


NODE_FLAGS_KEPT = {b'BONE': 0x100 | 0x8 | 0x40, b'HELP': 0x8}
LAYER_FLAGS_KEPT = 0x1 | 0x10 | 0x20 | 0x40 | 0x80


def preview_flags(data, kept=None):
    m = mdx_struct.read(data)
    buf = bytearray(data)
    n = 0
    kept = NODE_FLAGS_KEPT if kept is None else kept

    def clear(pos, keep):
        v = struct.unpack_from('<I', buf, pos)[0]
        if v & ~keep:
            struct.pack_into('<I', buf, pos, v & keep)
            return 1
        return 0
    for node in m.nodes:
        if node['kind'] in kept:
            n += clear(node['off'] + 92, kept[node['kind']])
    for g in m.geos:
        if 'mats_end' in g:
            n += clear(g['mats_end'] + 8, 0)
    for mat in m.mats:
        n += clear(mat['off'] + 8, 0)
        for lay in mat['layers']:
            n += clear(lay['off'] + 8, LAYER_FLAGS_KEPT)
    return (bytes(buf), n) if n else (data, 0)


def retime_stand(data):
    m = mdx_struct.read(data)
    if len(m.seqs) != 1 or m.notes:
        return data
    s0, s1 = m.seqs[0]['start'], m.seqs[0]['end']
    edits = []
    events_of = dict((n['end'], n['id']) for n in m.nodes if n['kind'] == b'EVTS')
    with_track, loose_ones = set(), set()
    for t in m.tracks:
        if t.event:
            with_track.add(t.start)
        if t.gseq >= 0:
            if t.count == 0:
                if t.event:
                    loose_ones.add(events_of.get(t.start))
                else:
                    edits.append((t.start, t.end, b''))
            elif not t.event and any(t.frames[k] < t.frames[k - 1] for k in range(1, t.count)):
                order = sorted(range(t.count), key=lambda k: t.frames[k])
                edits.append(
                    (t.body, t.end, b''.join(data[t.body + k * t.stride : t.body + (k + 1) * t.stride] for k in order))
                )
            continue
        keep = [k for k, f in enumerate(t.frames) if s0 <= f <= s1]
        if any(t.frames[keep[i]] < t.frames[keep[i - 1]] for i in range(1, len(keep))):
            keep = sorted(keep, key=lambda k: t.frames[k])
        elif s0 == 0 and len(keep) == t.count and keep:
            continue
        if not keep:
            if t.event:
                loose_ones.add(events_of.get(t.start))
            else:
                edits.append((t.start, t.end, b''))
            continue
        head = data[t.start:t.start + 4] + struct.pack('<I', len(keep)) + (
            struct.pack('<i', t.gseq) if t.event else struct.pack('<Ii', t.interp, t.gseq))
        recs = b''.join(
            struct.pack('<i', t.frames[k] - s0) + data[t.body + k * t.stride + 4 : t.body + (k + 1) * t.stride]
            for k in keep
        )
        edits.append((t.start, t.end, head + recs))
    q = m.seqs[0]['off']
    edits.append((q + 80, q + 88, struct.pack('<II', 0, s1 - s0)))
    new = mdx_struct.edit(data, m, edits)
    loose_ones.update(oid for end_pos, oid in events_of.items() if end_pos not in with_track)
    loose_ones.discard(None)
    if loose_ones:
        new, _n = to_helpers(new, which=loose_ones)
    back = mdx_struct.read(new)
    if back.notes or len(back.seqs) != 1 or back.seqs[0]['start'] != 0:
        raise ValueError('the retimed model does not read back: %s' % (back.notes[:2],))
    if any(t.count == 0 for t in back.tracks) or sum(1 for n in back.nodes if n['kind'] == b'EVTS') != sum(
            1 for t in back.tracks if t.event):
        raise ValueError('the retimed model has an empty track or an event object without its track')
    return new


def _retime_stand_old(data):
    m = mdx_struct.read(data)
    if len(m.seqs) != 1 or m.notes:
        return data
    s0, s1 = m.seqs[0]['start'], m.seqs[0]['end']
    edits = []
    for t in m.tracks:
        if t.gseq >= 0:
            continue
        keep = [k for k, f in enumerate(t.frames) if s0 <= f <= s1]
        if s0 == 0 and len(keep) == t.count:
            continue
        if not keep:
            edits.append((t.start, t.end, b''))
            continue
        head = data[t.start:t.start + 4] + struct.pack('<I', len(keep)) + (
            struct.pack('<i', t.gseq) if t.event else struct.pack('<Ii', t.interp, t.gseq))
        recs = b''.join(
            struct.pack('<i', t.frames[k] - s0) + data[t.body + k * t.stride + 4 : t.body + (k + 1) * t.stride]
            for k in keep
        )
        edits.append((t.start, t.end, head + recs))
    q = m.seqs[0]['off']
    edits.append((q + 80, q + 88, struct.pack('<II', 0, s1 - s0)))
    return mdx_struct.edit(data, m, edits)


def empty(name='DevoEmpty'):
    modl = name.encode('ascii')[:79].ljust(80, b'\0') + b''.ljust(260, b'\0') + struct.pack('<7fI', *([0.0] * 7), 150)
    return b'MDLX' + b'VERS' + struct.pack('<II', 4, 800) + b'MODL' + struct.pack('<I', len(modl)) + modl


def screen_box(data):
    seqs = []
    modl = None
    for tag, size, off in _walk(data):
        if tag == b'MODL' and size >= 372:
            modl = struct.unpack_from('<6f', data, off + 344)
        elif tag == b'SEQS':
            for i in range(size // 132):
                p = off + i * 132
                fname = data[p:p + 80].split(b'\0', 1)[0].decode('latin-1').lower()
                seqs.append((not fname.startswith('stand'), struct.unpack_from('<6f', data, p + 108)))
    order = sorted(seqs, key=lambda x: x[0])
    for b in [b for o, b in order if not o][:1] + [modl] + [b for _o, b in order]:
        if b is not None and all(abs(v) < 1e7 for v in b) and b[3] > b[0] and b[4] > b[1]:
            return (b[0], b[1], b[3], b[4])
    return None


def _key_value(frames, values, f, interp, rotation):
    if f <= frames[0]:
        return values[0]
    if f >= frames[-1]:
        return values[-1]
    lo, hi = 0, len(frames) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if frames[mid] <= f:
            lo = mid
        else:
            hi = mid
    if interp == 0 or frames[hi] == frames[lo]:
        return values[lo]
    u = (f - frames[lo]) / float(frames[hi] - frames[lo])
    a, b = values[lo], values[hi]
    if rotation and sum(x * y for x, y in zip(a, b)) < 0:
        b = tuple(-y for y in b)
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def _pose_matrices(m, data, pivots, f, s0, g=None, window=None):
    local, parent = {}, {}
    for n in m.nodes:
        tr, rot, sc = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0)
        for t in n['tracks']:
            if t.tag not in ('KGTR', 'KGRT', 'KGSC') or not t.count:
                continue
            w = t.words
            ks = range(t.count)
            if window is not None and t.gseq < 0:
                ks = [k for k in ks if window[0] <= t.frames[k] <= window[1]]
                if not ks:
                    continue
            vals = [struct.unpack_from('<%df' % w, data, t.body + k * t.stride + 4) for k in ks]
            frames = [t.frames[k] for k in ks]
            if t.gseq >= 0:
                per = m.glbs[t.gseq] if t.gseq < len(m.glbs) else 0
                ft = ((f - s0) if g is None else g) % per if per > 0 else 0
            else:
                ft = f
            v = _key_value(frames, vals, ft, t.interp, t.tag == 'KGRT')
            if t.tag == 'KGTR':
                tr = v
            elif t.tag == 'KGRT':
                rot = v
            else:
                sc = v
        x, y, z, w = rot
        nq = (x * x + y * y + z * z + w * w) ** 0.5
        if nq < 1e-12 or nq != nq:
            x, y, z, w = 0.0, 0.0, 0.0, 1.0
        else:
            x, y, z, w = x / nq, y / nq, z / nq, w / nq
        r = (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
             2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
             2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))
        lin = tuple(r[i * 3 + j] * sc[j] for i in range(3) for j in range(3))
        p = pivots[n['id']] if 0 <= n['id'] < len(pivots) else (0.0, 0.0, 0.0)
        t3 = tuple(p[i] + tr[i] - sum(lin[i * 3 + j] * p[j] for j in range(3)) for i in range(3))
        local[n['id']] = (lin, t3)
        parent[n['id']] = n['parent']
    world = {}

    def solve(i, seen):
        if i in world:
            return world[i]
        lin, t3 = local[i]
        pa = parent[i]
        if pa in local and pa not in seen:
            pl, pt = solve(pa, seen | {i})
            lin, t3 = (tuple(sum(pl[a * 3 + k] * lin[k * 3 + b] for k in range(3)) for a in range(3) for b in range(3)),
                       tuple(sum(pl[a * 3 + k] * t3[k] for k in range(3)) + pt[a] for a in range(3)))
        world[i] = (lin, t3)
        return world[i]
    for i in local:
        solve(i, frozenset())
    return world


def _layer_shows(m, data, lay, hidden):
    if 0 <= lay['texture'] < len(m.texs) and m.texs[lay['texture']]['path'].lower() in hidden and not any(
            t.tag == 'KMTF' for t in lay['tracks']):
        return False
    segment_alphas = [struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0]
                      for t in lay['tracks'] if t.tag == 'KMTA' for k in range(t.count)]
    return (max(segment_alphas) if segment_alphas else lay['alpha']) > 0.01


def pose_box(data, samples=5, hidden=(), solid=False, sample_times=None, window=None):
    m = mdx_struct.read(data)
    pivots = []
    for tag, size, off in m.chunks:
        if tag == b'PIVT':
            pivots = [struct.unpack_from('<3f', data, off + 12 * i) for i in range(size // 12)]
    s0, s1 = (m.seqs[0]['start'], m.seqs[0]['end']) if m.seqs else (0, 0)
    frames = sorted(set(s0 + (s1 - s0) * i // max(1, samples) for i in range(max(1, samples))))
    if sample_times is not None:
        frames = list(sample_times)
    hidden = set(h.lower() for h in hidden)
    geos, opaque = [], []
    for g in m.geos:
        P = g['parts']
        if any(k not in P for k in ('VRTX', 'PVTX', 'GNDX', 'MTGC', 'MATS')):
            continue
        lays = m.mats[g['material']]['layers'] if 0 <= g.get('material', -1) < len(m.mats) else []
        shows = [lay for lay in lays if _layer_shows(m, data, lay, hidden)]
        if lays and not shows:
            continue
        nv = P['VRTX'][0]
        if not nv or P['PVTX'][0] < 3:
            continue
        vs = struct.unpack_from('<%df' % (3 * nv), data, P['VRTX'][1])
        if not any(vs):
            continue
        gndx = struct.unpack_from('<%dB' % P['GNDX'][0], data, P['GNDX'][1]) if P['GNDX'][0] == nv else (0,) * nv
        mtgc = struct.unpack_from('<%dI' % P['MTGC'][0], data, P['MTGC'][1])
        mats = struct.unpack_from('<%dI' % P['MATS'][0], data, P['MATS'][1])
        groups, q = [], 0
        for c in mtgc:
            groups.append(mats[q:q + c])
            q += c
        by_group = {}
        for i, gi in enumerate(gndx):
            by_group.setdefault(gi, []).append(i)
        geos.append((vs, groups, by_group))
        opaque.append(any(lay['filter'] in (0, 1, 2) for lay in shows))
    if not geos:
        return None
    all_items = geos
    if solid and any(opaque):
        geos = [g for g, o in zip(geos, opaque) if o]
    box = _pose_measure(m, data, pivots, frames, s0, geos, window)
    if len(geos) < len(all_items) and (box is None or not (box[3] > box[0] and box[4] > box[1])):
        box = _pose_measure(m, data, pivots, frames, s0, all_items, window)
    return box


def _pose_measure(m, data, pivots, frames, s0, geos, window=None):
    ident = ((1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))
    lo, hi = [float('inf')] * 3, [float('-inf')] * 3
    for f in frames:
        world = _pose_matrices(m, data, pivots, *((f[0], s0, f[1]) if isinstance(f, tuple) else (f, s0)), window=window)
        for vs, groups, by_group in geos:
            glo, ghi = [float('inf')] * 3, [float('-inf')] * 3
            for gi, idx in by_group.items():
                bones = [world[b] for b in (groups[gi] if gi < len(groups) else ()) if b in world] or [ident]
                k = 1.0 / len(bones)
                lin = [sum(b[0][j] for b in bones) * k for j in range(9)]
                t3 = [sum(b[1][j] for b in bones) * k for j in range(3)]
                xs = [vs[3 * i] for i in idx]
                ys = [vs[3 * i + 1] for i in idx]
                zs = [vs[3 * i + 2] for i in idx]
                for a in range(3):
                    la, lb, lc, lt = lin[a * 3], lin[a * 3 + 1], lin[a * 3 + 2], t3[a]
                    vals = [la * x + lb * y + lc * z + lt for x, y, z in zip(xs, ys, zs)]
                    glo[a] = min(glo[a], min(vals))
                    ghi[a] = max(ghi[a], max(vals))
            if max(ghi[a] - glo[a] for a in range(3)) < 1e-3:
                continue
            for a in range(3):
                lo[a], hi[a] = min(lo[a], glo[a]), max(hi[a], ghi[a])
    if lo[0] == float('inf') or any(v != v or abs(v) == float('inf') for v in lo + hi):
        return None
    return tuple(lo) + tuple(hi)


def _box_bad(b):
    return any(v != v or abs(v) > 1e7 for v in b) or not (b[4] > b[1] and b[5] > b[2])


def measured_extents(data, box):
    buf = bytearray(data)
    r = 0.5 * sum((box[3 + i] - box[i]) ** 2 for i in range(3)) ** 0.5
    new_value = struct.pack('<7f', r, *box)
    for tag, size, off in _walk(data):
        if tag == b'MODL' and size >= 368 and _box_bad(struct.unpack_from('<7f', buf, off + 340)):
            buf[off + 340:off + 368] = new_value
        elif tag == b'SEQS' and size >= 132 and _box_bad(struct.unpack_from('<7f', buf, off + 104)):
            buf[off + 104:off + 132] = new_value
    return bytes(buf)


def facing_preview_old(data, transparent='devos\\transparente.tga', aspect=0.6, margin=1.1, free_bones=True):
    copy = facing_screen(data)
    copy, n = without_glow(copy, transparent=transparent)
    copy, _n_light = unshaded(copy)
    b = screen_box(copy)
    copy = stand_only(copy, _portrait_last=False)
    copy, _n_geo = stand_geosets(copy, free_bones=free_bones)
    copy = _retime_stand_old(copy)
    copy = no_cameras(copy)
    copy, _n_part = quiet_emitters(copy)
    if b is None:
        raise ValueError('the turned copy has no extent')
    w, h = b[2] - b[0], b[3] - b[1]
    k = 1.0 / (max(h, w / aspect) * margin)
    return copy, n, k, (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0


FRAME_MIN, FRAME_MAX = 1.0, 20000.0


def facing_preview(data, transparent='devos\\transparente.tga', aspect=0.6, margin=1.1, free_bones=True):
    copy = facing_screen(data)
    copy, n = without_glow(copy, transparent=transparent)
    copy, _n_light = unshaded(copy)
    copy = stand_only(copy)
    copy, _n_geo = stand_geosets(copy, free_bones=free_bones)
    copy, _n_lay = stand_layers(copy)
    copy, _n_nodes = preview_chunks(copy)
    copy, _n_flags = preview_flags(copy)
    copy = retime_stand(copy)
    b = pose_box(copy, hidden=(transparent,), solid=True)
    if b is None or not (b[3] > b[0] and b[4] > b[1]):
        raise ValueError('the turned copy has no extent')
    copy = measured_extents(copy, b)
    w, h = b[3] - b[0], b[4] - b[1]
    lado = max(h, w / aspect)
    cx, cy = (b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0
    if not FRAME_MIN <= lado <= FRAME_MAX or abs(cx) > FRAME_MAX or abs(cy) > FRAME_MAX:
        raise ValueError(
            'framing out of range: the box is %.4g x %.4g model units, centred at (%.4g, %.4g)' % (w, h, cx, cy)
        )
    k = 1.0 / (lado * margin)
    return copy, n, k, cx, cy


EFFECT_KEEP = (b'PRE2', b'RIBB')
EFFECT_CHUNKS = PREVIEW_CHUNKS + EFFECT_KEEP
EFFECT_BOX = 0.16
EFFECT_REACH = 0.5
EFFECT_FLAT = 0.45
EFFECT_PIXEL = 0.0005
EFFECT_SAMPLES = 64
EFFECT_LOOPS = 4
EFFECT_RATE_MAX = 500.0
EFFECT_ALIVE_MAX = 1000.0
EFFECT_RIBBON_RATE_MAX = 100
EFFECT_RIBBON_ALIVE_MAX = 400.0
EFFECT_VIEWS = {'frente': (1.0, 0.0, 0.0), 'costas': (-1.0, 0.0, 0.0), 'lado': (0.0, 1.0, 0.0), 'cima': None}
EFFECT_FLAGS_KEPT = dict(NODE_FLAGS_KEPT)
EFFECT_FLAGS_KEPT.update({b'PRE2': 0x1000 | 0x8000 | 0x10000 | 0x20000 | 0x40000 | 0x80000 | 0x100000, b'RIBB': 0x4000})
PRE2_FIXED, RIBB_FIXED = 171, 52
PRE2_LENGTH_TRACKS = ('KP2S', 'KP2G', 'KP2N', 'KP2W')
RIBB_LENGTH_TRACKS = ('KRHA', 'KRHB')
EFFECT_TRACKS = {b'PRE2': ('KP2E', 'KP2L', 'KP2N', 'KP2S', 'KP2V', 'KP2W'), b'RIBB': ('KRAL', 'KRHA', 'KRHB', 'KRVS')}


def _track_floats(data, t):
    return [struct.unpack_from('<f', data, t.body + k * t.stride + 4)[0] for k in range(t.count)]


def _emitters(m, data):
    out = []
    for n in m.nodes:
        if n['kind'] not in EFFECT_KEEP:
            continue
        at, end = n['end'], n.get('entry_end', 0)
        fixed = PRE2_FIXED if n['kind'] == b'PRE2' else RIBB_FIXED
        own = sorted((t for t in m.tracks if at <= t.start < end), key=lambda t: t.start)
        if at + fixed > end or (own and own[0].start != at + fixed) or (not own and at + fixed != end) or (
                own and (own[-1].end != end or any(a.end != b.start for a, b in zip(own, own[1:])))):
            raise ValueError('%s "%s": its own part is not the version 800 one' % (n['kind'].decode(), n['name']))
        e = {'kind': n['kind'], 'id': n['id'], 'name': n['name'], 'flags': n['flags'], 'at': at, 'end': end,
             'tracks': dict((t.tag, t) for t in own)}
        if n['kind'] == b'PRE2':
            (e['speed'], e['variation'], e['latitude'], e['gravity'], e['lifespan'], e['rate'], e['length'],
             e['width']) = struct.unpack_from('<8f', data, at)
            e['filter'], e['rows'], e['cols'], e['head'] = struct.unpack_from('<4I', data, at + 32)
            e['tail'], e['time'] = struct.unpack_from('<2f', data, at + 48)
            e['scaling'] = struct.unpack_from('<3f', data, at + 95)
            e['alphas'] = tuple(data[at + 92:at + 95])
            e['texture'], e['squirt'], e['priority'], e['replaceable'] = struct.unpack_from('<IIiI', data, at + 155)
            e['xy'] = bool(n['flags'] & 0x100000)
            e['floats'] = struct.unpack_from('<8f', data, at) + struct.unpack_from('<11f', data, at + 48) + e['scaling']
        else:
            e['above'], e['below'], e['alpha'] = struct.unpack_from('<3f', data, at)
            e['lifespan'] = struct.unpack_from('<f', data, at + 24)[0]
            e['slot'], e['rate'], e['rows'], e['cols'], e['material'] = struct.unpack_from('<5I', data, at + 28)
            e['gravity'] = struct.unpack_from('<f', data, at + 48)[0]
            e['floats'] = struct.unpack_from('<7f', data, at) + (e['gravity'],)
        out.append(e)
    return out


def _e_values(data, e, field, tag):
    t = e['tracks'].get(tag)
    return [e[field]] + (_track_floats(data, t) if t is not None else [])


def _e_max(data, e, field, tag):
    return max(abs(v) for v in _e_values(data, e, field, tag))


def _emitter_reach(data, e):
    life = abs(e['lifespan'])
    if e['kind'] == b'RIBB':
        return (0.0, 0.0, 0.5 * abs(e['gravity']) * life * life, 0.0,
                max(_e_max(data, e, 'above', 'KRHA'), _e_max(data, e, 'below', 'KRHB')))
    s, var = _e_max(data, e, 'speed', 'KP2S'), _e_max(data, e, 'variation', 'KP2R')
    v = s * (1.0 + var)
    return (v * life, abs(e['tail']) * v if e['head'] else 0.0, 0.5 * _e_max(data, e, 'gravity', 'KP2G') * life * life,
            0.5 * (_e_max(data, e, 'length', 'KP2N') ** 2 + _e_max(data, e, 'width', 'KP2W') ** 2) ** 0.5,
            max(abs(x) for x in e['scaling']))


def _effect_times(m, samples=EFFECT_SAMPLES):
    s0, s1 = (m.seqs[0]['start'], m.seqs[0]['end']) if m.seqs else (0, 0)
    n = s1 - s0
    total = max([n] + [p for p in m.glbs if p > 0]) * EFFECT_LOOPS
    ts = sorted(set(total * i // max(1, samples) for i in range(max(1, samples))))
    return [(s0 + (t % n if n > 0 else 0), t) for t in ts] + [(s1, n)]


def _lin_scale(lin):
    return max((lin[j] ** 2 + lin[3 + j] ** 2 + lin[6 + j] ** 2) ** 0.5 for j in range(3))


def effect_extent(data, hidden=(), natural=False, reach=True, samples=EFFECT_SAMPLES):
    m = mdx_struct.read(data)
    pivots = []
    for tag, size, off in m.chunks:
        if tag == b'PIVT':
            pivots = [struct.unpack_from('<3f', data, off + 12 * i) for i in range(size // 12)]
    s0 = m.seqs[0]['start'] if m.seqs else 0
    sample_times = _effect_times(m, samples)
    lo, hi = [float('inf')] * 3, [float('-inf')] * 3
    b = pose_box(data, hidden=hidden, sample_times=sample_times[::4] + sample_times[-1:])
    if b is not None:
        lo, hi = list(b[:3]), list(b[3:])
    ems = []
    for e in _emitters(m, data):
        travel, tail, fall, area, size = _emitter_reach(data, e)
        if not reach:
            travel = tail = fall = 0.0
        if e['kind'] == b'PRE2':
            lat = min(_e_max(data, e, 'latitude', 'KP2L'), 180.0)
            sn = math.sin(math.radians(min(lat, 90.0)))
            cs = math.cos(math.radians(lat))
            speeds = _e_values(data, e, 'speed', 'KP2S')
            back = (
                _e_max(data, e, 'speed', 'KP2S') * max(0.0, _e_max(data, e, 'variation', 'KP2R') - 1.0)
                if reach
                else 0.0
            )
            fwd = max(travel, abs(e['tail']) * back if e['head'] else 0.0)
            bwd = max(tail, back * abs(e['lifespan']))
            r = area + max(fwd, bwd) * sn
            z0, z1 = min(0.0, -bwd, fwd * cs), max(0.0, fwd, -bwd * cs)
            if any(v < 0 for v in speeds):
                z0, z1 = (-z1, -z0) if not any(v > 0 for v in speeds) else (min(z0, -z1), max(z1, -z0))
            local = (-r, -r, z0, r, r, z1)
            quad = 2.0 ** 0.5 if e['xy'] else 1.0
            grow = (size * quad, size * quad, 0.0 if e['xy'] else size) if natural else (size * quad,) * 3
            gz = _e_values(data, e, 'gravity', 'KP2G')
        else:
            local = (
                (0.0, -_e_max(data, e, 'below', 'KRHB'), 0.0, 0.0, _e_max(data, e, 'above', 'KRHA'), 0.0)
                if natural
                else (0.0,) * 6
            )
            grow = (0.0,) * 3 if natural else (size,) * 3
            gz = [e['gravity']]
        down = fall if any(v > 0 for v in gz) else 0.0
        up = fall if any(v < 0 for v in gz) else 0.0
        ems.append((e['id'], local, grow, (down, up) if natural else (fall, fall)))
    if ems:
        for f, g in (_effect_times(m, 4 * samples) if any(n['tracks'] for n in m.nodes) else sample_times[:1]):
            world = _pose_matrices(m, data, pivots, f, s0, g)
            for oid, local, grow, (down, up) in ems:
                if oid not in world or not 0 <= oid < len(pivots):
                    raise ValueError('emitter %d has no node transform or pivot' % oid)
                lin, t3 = world[oid]
                pv = pivots[oid]
                pos = [sum(lin[a * 3 + j] * pv[j] for j in range(3)) + t3[a] for a in range(3)]
                sc = _lin_scale(lin)
                k = 1.0 if natural or sc >= 1.0 or sc < 1e-9 else 1.0 / sc
                for a in range(3):
                    vals = [
                        sum(lin[a * 3 + j] * k * c[j] for j in range(3))
                        for c in (
                            (x, y, z)
                            for x in (local[0], local[3])
                            for y in (local[1], local[4])
                            for z in (local[2], local[5])
                        )
                    ]
                    g_a = grow[a] * (sc if natural else max(1.0, sc))
                    lo[a] = min(lo[a], pos[a] + min(vals) - g_a - (down if a == 2 or not natural else 0.0))
                    hi[a] = max(hi[a], pos[a] + max(vals) + g_a + (up if a == 2 or not natural else 0.0))
    if lo[0] == float('inf') or any(v != v or abs(v) == float('inf') for v in lo + hi):
        return None
    return tuple(lo) + tuple(hi)


def effect_view(data, hidden=()):
    b = effect_extent(data, hidden=hidden, natural=True)
    if b is None:
        return None
    dx, dy, dz = (b[3 + i] - b[i] for i in range(3))
    return 'cima' if min(dx, dy) > 0 and dz <= EFFECT_FLAT * min(dx, dy) else 'frente'


def effect_sequence(data, name='Stand'):
    copy = stand_only(data)
    for tag, size, off in _walk(copy):
        if tag == b'SEQS' and size == 132:
            buf = bytearray(copy)
            buf[off:off + 80] = name.encode('ascii')[:79].ljust(80, b'\0')
            struct.pack_into('<I', buf, off + 92, 0)
            return bytes(buf)
    raise ValueError('a model with no sequence')


def effect_chunks(data):
    chunks = _walk(data)
    which = set(struct.unpack_from('<i', data, no + 84)[0] for tag, no in _nodes(data, chunks)
                if tag not in (b'BONE', b'HELP') + EFFECT_KEEP)
    copy, n = to_helpers(data, which=which) if which else (data, 0)
    chunks = [c for c in _walk(copy) if c[1] or c[0] not in NODE_AT_START + NODE_AFTER_SIZE or c[0] in EFFECT_CHUNKS]
    for tag, _size, _off in chunks:
        if tag not in EFFECT_CHUNKS and tag not in PREVIEW_DROPPED:
            raise ValueError('chunk %r is not one an effect copy carries' % tag.decode('latin-1'))
    return copy[:4] + b''.join(copy[off - 8:off + size] for tag, size, off in chunks if tag in EFFECT_CHUNKS), n


def _bad(v):
    return v != v or v in (float('inf'), float('-inf'))


def effect_emitters(data, transparent=None):
    m = mdx_struct.read(data)
    ems = _emitters(m, data)
    info = {'pre2': 0, 'ribb': 0, 'dropped': [], 'capped': 0}
    drop = set()
    buf = bytearray(data)
    edits = []
    for e in ems:
        why = None
        keys = []
        for t in e['tracks'].values():
            if t.kind == 'f':
                for k in range(t.count):
                    keys.extend(struct.unpack_from('<%df' % (t.stride // 4 - 1), data, t.body + k * t.stride + 4))
        if any(_bad(v) for v in e['floats']) or any(_bad(v) for v in keys):
            why = 'a number that is not finite'
        elif not e['lifespan'] > 0:
            why = 'lifespan %g' % e['lifespan']
        elif not e['rows'] or not e['cols']:
            why = 'no rows or columns'
        elif e['kind'] == b'PRE2':
            if not any(e['scaling']):
                why = 'every segment scaling 0'
            elif not any(
                v > 0 for v in (_track_floats(data, e['tracks']['KP2E']) if 'KP2E' in e['tracks'] else [e['rate']])
            ):
                why = 'the emission rate never leaves 0'
            elif e['replaceable']:
                why = 'replaceable id %d' % e['replaceable']
            elif e['texture'] >= len(m.texs):
                why = 'texture id %d (%d textures)' % (e['texture'], len(m.texs))
            elif not any(e['alphas']):
                why = 'the three segment alphas 0'
            elif 'KP2V' in e['tracks'] and not any(v > 0 for v in _track_floats(data, e['tracks']['KP2V'])):
                why = 'the visibility track is never on'
            elif transparent is not None and m.texs[e['texture']]['path'].lower() == transparent.lower():
                why = 'its texture is the transparent one'
        elif not e['rate']:
            why = 'emission rate 0'
        elif e['material'] >= len(m.mats):
            why = 'material id %d (%d materials)' % (e['material'], len(m.mats))
        elif not _e_max(data, e, 'above', 'KRHA') and not _e_max(data, e, 'below', 'KRHB'):
            why = 'both heights 0'
        elif not any(
            v > 0 for v in (_track_floats(data, e['tracks']['KRAL']) if 'KRAL' in e['tracks'] else [e['alpha']])
        ):
            why = 'alpha 0'
        elif 'KRVS' in e['tracks'] and not any(v > 0 for v in _track_floats(data, e['tracks']['KRVS'])):
            why = 'the visibility track is never on'
        if why:
            drop.add(e['id'])
            info['dropped'].append((e['name'], why))
            continue
        info['pre2' if e['kind'] == b'PRE2' else 'ribb'] += 1
        if e['kind'] == b'PRE2':
            rate_cap = min(EFFECT_RATE_MAX, EFFECT_ALIVE_MAX / e['lifespan'])
            cap = [(e['at'] + 20, e['rate'], 0.0, rate_cap), (e['at'] + 8, e['latitude'], None, None)]
            for tag in ('KP2E', 'KP2L'):
                t = e['tracks'].get(tag)
                if t is not None:
                    cap.extend(
                        (
                            t.body + k * t.stride + 4,
                            v,
                            0.0 if tag == 'KP2E' else None,
                            rate_cap if tag == 'KP2E' else None,
                        )
                        for k, v in enumerate(_track_floats(data, t))
                    )
            for pos, v, floor_version, high in cap:
                new_value = (
                    min(max(v, floor_version), high)
                    if floor_version is not None
                    else (180.0 if v > 0 else -180.0)
                    if abs(v) > 360.0
                    else v
                )
                if new_value != v:
                    struct.pack_into('<f', buf, pos, new_value)
                    info['capped'] += 1
        else:
            rate_cap = int(min(EFFECT_RIBBON_RATE_MAX, EFFECT_RIBBON_ALIVE_MAX / e['lifespan']))
            if e['rate'] > max(1, rate_cap):
                struct.pack_into('<I', buf, e['at'] + 32, max(1, rate_cap))
                info['capped'] += 1
        for t in e['tracks'].values():
            if t.tag not in EFFECT_TRACKS[e['kind']]:
                edits.append((t.start, t.end, b''))
                info['capped'] += 1
            elif t.kind == 'f' and t.interp > 1:
                recs = b''.join(
                    bytes(buf[t.body + k * t.stride : t.body + k * t.stride + 4 + 4 * t.words]) for k in range(t.count)
                )
                edits.append((t.start, t.end, bytes(buf[t.start:t.start + 8]) + struct.pack('<Ii', 1, t.gseq) + recs))
                info['capped'] += 1
    if not drop and not info['capped']:
        return data, info
    new = mdx_struct.edit(bytes(buf), m, edits) if edits else bytes(buf)
    if drop:
        new, _n = to_helpers(new, which=drop)
    back = mdx_struct.read(new)
    if back.notes:
        raise ValueError('the model with its emitters made safe does not read back: %s' % (back.notes[:2],))
    _emitters(back, new)
    return new, info


def effect_textures(data, transparent):
    m = mdx_struct.read(data)
    used_entries = set()
    for mat in m.mats:
        for lay in mat['layers']:
            used_entries.add(lay['texture'])
            for t in lay['tracks']:
                if t.tag == 'KMTF':
                    used_entries.update(
                        struct.unpack_from('<I', data, t.body + k * t.stride + 4)[0] for k in range(t.count)
                    )
    used_entries.update(e['texture'] for e in _emitters(m, data) if e['kind'] == b'PRE2')
    buf = bytearray(data)
    n = 0
    target_path = transparent.encode('ascii')[:259].ljust(260, b'\0')
    for tag, size, off in m.chunks:
        if tag != b'TEXS':
            continue
        for i in range(size // TEXTURE_SIZE):
            p = off + i * TEXTURE_SIZE
            if i not in used_entries and (
                struct.unpack_from('<I', buf, p)[0] or bytes(buf[p + 4 : p + 264]) != target_path
            ):
                struct.pack_into('<I', buf, p, 0)
                buf[p + 4:p + 264] = target_path
                n += 1
    return (bytes(buf), n) if n else (data, 0)


def effect_clamp(data, hidden=(), reach=EFFECT_REACH, aspect=None):
    body = effect_extent(data, hidden=hidden, reach=False)
    if body is None:
        return data, 0
    limit = reach * max(body[3 + i] - body[i] for i in range(3))
    if aspect is not None:
        limit = min(limit, reach * max(body[4] - body[1], (body[3] - body[0]) / aspect))
    m = mdx_struct.read(data)
    pivots = []
    for tag, size, off in m.chunks:
        if tag == b'PIVT':
            pivots = [struct.unpack_from('<3f', data, off + 12 * i) for i in range(size // 12)]
    s0 = m.seqs[0]['start'] if m.seqs else 0
    ems = _emitters(m, data)
    sc = {}
    for f, g in _effect_times(m):
        world = _pose_matrices(m, data, pivots, f, s0, g)
        for e in ems:
            if e['id'] in world:
                sc[e['id']] = max(sc.get(e['id'], 1.0), _lin_scale(world[e['id']][0]))
    buf = bytearray(data)
    n = 0
    for e in ems:
        travel, tail, fall, _area, _size = _emitter_reach(data, e)
        total = (travel + tail) * sc.get(e['id'], 1.0) + fall
        if not total > limit:
            continue
        c = limit / total
        pos = [e['at'] + (12 if e['kind'] == b'PRE2' else 48)] + ([e['at']] if e['kind'] == b'PRE2' else [])
        for tag in ('KP2S', 'KP2G'):
            t = e['tracks'].get(tag)
            if t is not None:
                pos.extend(t.body + k * t.stride + 4 + 4 * j for k in range(t.count) for j in range(t.stride // 4 - 1))
        for p in pos:
            struct.pack_into('<f', buf, p, struct.unpack_from('<f', buf, p)[0] * c)
        n += 1
    return (bytes(buf), n) if n else (data, 0)


def effect_scale(data, factor):
    m = mdx_struct.read(data)
    if m.notes:
        raise ValueError('the model does not read: %s' % (m.notes[:2],))
    buf = bytearray(data)

    def times(pos, n):
        if n:
            vals = struct.unpack_from('<%df' % n, buf, pos)
            struct.pack_into('<%df' % n, buf, pos, *(v * factor for v in vals))
    for tag, size, off in m.chunks:
        if tag not in EFFECT_CHUNKS:
            raise ValueError('chunk %r: an effect copy does not carry it' % tag.decode('latin-1'))
        if tag == b'MODL' and size >= 368:
            times(off + 340, 7)
        elif tag == b'SEQS':
            for i in range(size // 132):
                times(off + i * 132 + 88, 1)
                times(off + i * 132 + 104, 7)
        elif tag == b'PIVT':
            times(off, size // 4)
    for g in m.geos:
        if 'mats_end' not in g or 'seq_extents' not in g or 'VRTX' not in g['parts']:
            raise ValueError('a geoset that does not parse')
        times(g['parts']['VRTX'][1], 3 * g['parts']['VRTX'][0])
        times(g['mats_end'] + 12, 7)
        for i in range(g['seq_extents'][0]):
            times(g['seq_extents'][1] + 28 * i, 7)
    for n in m.nodes:
        for t in n['tracks']:
            if t.tag == 'KGTR':
                for k in range(t.count):
                    times(t.body + k * t.stride + 4, t.stride // 4 - 1)
    for e in _emitters(m, data):
        if e['kind'] == b'PRE2':
            times(e['at'], 1)
            times(e['at'] + 12, 1)
            times(e['at'] + 24, 2)
            times(e['at'] + 95, 3)
        else:
            times(e['at'], 2)
            times(e['at'] + 48, 1)
        for tag in PRE2_LENGTH_TRACKS + RIBB_LENGTH_TRACKS:
            t = e['tracks'].get(tag)
            if t is not None:
                for k in range(t.count):
                    times(t.body + k * t.stride + 4, t.stride // 4 - 1)
    return bytes(buf)


def _write_extents(data, box):
    buf = bytearray(data)
    new_value = struct.pack('<7f', 0.5 * sum((box[3 + i] - box[i]) ** 2 for i in range(3)) ** 0.5, *box)
    for tag, size, off in _walk(data):
        if tag == b'MODL' and size >= 368:
            buf[off + 340:off + 368] = new_value
        elif tag == b'SEQS' and size >= 132:
            buf[off + 104:off + 132] = new_value
    return bytes(buf)


def effect_preview(data, transparent='devos\\transparente.tga', view='auto', box=EFFECT_BOX, aspect=0.6, margin=1.1):
    if view != 'auto' and view not in EFFECT_VIEWS:
        raise ValueError('view %r: use auto, %s' % (view, ', '.join(sorted(EFFECT_VIEWS))))
    if not 0.01 <= box <= 1.0:
        raise ValueError('box height %r: screen units, 0.01 to 1' % (box,))
    info = {'sequence': ''}
    singular = stand_only(data)
    for tag, size, off in _walk(singular):
        if tag == b'SEQS' and size >= 132:
            info['sequence'] = singular[off:off + 80].split(b'\0', 1)[0].decode('latin-1')
    copy = effect_sequence(data)
    copy, _n_geo = stand_geosets(copy, whole=True)
    copy, _n_lay = stand_layers(copy)
    copy, _n_glow = without_glow(copy, transparent=transparent)
    copy, _n_light = unshaded(copy)
    copy, info['helpers'] = effect_chunks(copy)
    copy = retime_stand(copy)
    if len(mdx_struct.read(copy).seqs) != 1 or mdx_struct.read(copy).seqs[0]['start'] != 0:
        raise ValueError('the model could not be cut to one sequence from frame 0')
    copy, within = effect_emitters(copy, transparent=transparent)
    info.update(within)
    copy, info['textures_unused'] = effect_textures(copy, transparent)
    hidden = (transparent,)
    copy, info['clamped'] = effect_clamp(copy, hidden=hidden)
    info['view_auto'] = effect_view(copy, hidden=hidden)
    if info['view_auto'] is None:
        raise ValueError('the turned copy has no extent')
    info['view'] = info['view_auto'] if view == 'auto' else view
    if EFFECT_VIEWS[info['view']] is not None:
        copy = facing_screen(copy, EFFECT_VIEWS[info['view']], make_bone=True)
    copy, _n_flags = preview_flags(copy, kept=EFFECT_FLAGS_KEPT)
    for _goes_back in range(3):
        copy, more = effect_clamp(copy, hidden=hidden, aspect=aspect)
        info['clamped'] = max(info['clamped'], more)
        b = effect_extent(copy, hidden=hidden)
        if b is None or not (b[3] > b[0] and b[4] > b[1]):
            raise ValueError('the turned copy has no extent')
        w, h = b[3] - b[0], b[4] - b[1]
        lado = max(h, w / aspect)
        cx, cy = (b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0
        if not FRAME_MIN <= lado <= FRAME_MAX or abs(cx) > FRAME_MAX or abs(cy) > FRAME_MAX:
            raise ValueError(
                'framing out of range: the box is %.4g x %.4g model units, centred at (%.4g, %.4g)' % (w, h, cx, cy)
            )
        factor = box / (lado * margin)
        m0 = mdx_struct.read(copy)
        thin = [e for e in _emitters(m0, copy) if 2.0 * _emitter_reach(copy, e)[4] * factor < EFFECT_PIXEL]
        if not thin:
            break
        for e in thin:
            info['dropped'].append(
                (
                    e['name'],
                    'under a pixel in the box (%.2g screen units)' % (2.0 * _emitter_reach(copy, e)[4] * factor),
                )
            )
            info['pre2' if e['kind'] == b'PRE2' else 'ribb'] -= 1
        copy, _n = to_helpers(copy, which=set(e['id'] for e in thin))
        copy, _n_tex = effect_textures(copy, transparent)
    else:
        raise ValueError('the emitters under a pixel did not settle')
    copy = effect_scale(_write_extents(copy, b), factor)
    b2 = effect_extent(copy, hidden=hidden)
    if b2 is None or any(abs(b2[i] - b[i] * factor) > 1e-3 * box for i in range(6)):
        raise ValueError('the scaled copy does not measure what was written: %r for %r' % (
            b2 and tuple(round(v, 5) for v in b2), tuple(round(v * factor, 5) for v in b)))
    info.update(k=1.0 / box, cx=cx * factor, cy=cy * factor, factor=factor, box=b, box_height=box, aspect=aspect)
    return copy, info
