# Writes an MDX model of version 900 or later as version 800, the one the game before Reforged reads.
import re
import struct

from doctor.fix import mdx_struct


LAYER_TRACKS_800 = ('KMTF', 'KMTA')
LIGHT_TRACKS_800 = ('KLAS', 'KLAE', 'KLAC', 'KLAI', 'KLBI', 'KLBC', 'KLAV')
LIGHT_800 = 44
DROP = (b'FAFX', b'BPOS', b'DILG')
MAX_GROUPS = 255


def _chunk(tag, body):
    return tag + struct.pack('<I', len(body)) + body


def _tracks_in(m, lo, hi, tags, first_only=()):
    out, seen = [], set()
    for t in sorted((t for t in m.tracks if lo <= t.start and t.end <= hi), key=lambda t: t.start):
        if t.tag in tags and not (t.tag in first_only and t.tag in seen):
            out.append(m.data[t.start:t.end])
            seen.add(t.tag)
    return b''.join(out)


def _materials(m, info):
    d = m.data
    out = []
    for mat in m.mats:
        layers = mat['layers']
        hd = mat['shader'].lower().startswith('shader_hd') or any(
            l['slots'] and struct.unpack_from('<I', d, l['off'] + 52)[0] != 0 for l in layers)
        if hd and len(layers) > 1:
            info['hd_layers_dropped'] += len(layers) - 1
            layers = layers[:1]
        elif hd:
            info['hd_materials'] += 1
        lays = []
        for l in layers:
            tex = l['slots'][0][0] if l['slots'] else l['texture']
            tracks = _tracks_in(m, l['off'], l['end'], LAYER_TRACKS_800, first_only=('KMTF',))
            body = struct.pack('<IIiiIf', l['filter'], l['shading'], tex, l['texanim'], l['coord'], l['alpha'])
            lays.append(struct.pack('<I', 4 + len(body) + len(tracks)) + body + tracks)
        body = (
            struct.pack('<iI', mat['priority'], mat['flags']) + b'LAYS' + struct.pack('<I', len(lays)) + b''.join(lays)
        )
        out.append(struct.pack('<I', 4 + len(body)) + body)
    return b''.join(out)


def _skin_keys(m, g):
    d = m.data
    nv = g['parts']['VRTX'][0]
    cnt, at, width = g['skin']
    if width not in (1, 2) or cnt != 8 * nv:
        raise ValueError('a SKIN of %d entries of %d bytes for %d vertices' % (cnt, width, nv))
    skin = list(struct.unpack_from('<%dH' % cnt, d, at)) if width == 2 else list(d[at:at + cnt])
    mats_n, mats_at = g['parts']['MATS']
    mats = list(struct.unpack_from('<%dI' % mats_n, d, mats_at))
    mtgc_n, mtgc_at = g['parts']['MTGC']
    sizes = list(struct.unpack_from('<%dI' % mtgc_n, d, mtgc_at))
    if any(s != 1 for s in sizes):
        raise ValueError('a SKIN geoset whose matrix groups are not one bone each')
    keys = []
    for v in range(nv):
        bones = skin[8 * v:8 * v + 4]
        weights = skin[8 * v + 4:8 * v + 8]
        keys.append(tuple(sorted(set(mats[b] for b, w in zip(bones, weights) if w and b < len(mats)))) or (mats[0],))
    return keys


def _groups_bytes(keys_of_vertices):
    groups, index, gndx = [], {}, bytearray()
    for key in keys_of_vertices:
        if key not in index:
            if len(groups) >= MAX_GROUPS:
                raise ValueError('more than %d vertex groups' % MAX_GROUPS)
            index[key] = len(groups)
            groups.append(key)
        gndx.append(index[key])
    flat = [b for k in groups for b in k]
    return (b'GNDX' + struct.pack('<I', len(gndx)) + bytes(gndx),
            b'MTGC' + struct.pack('<I', len(groups)) + struct.pack('<%dI' % len(groups), *[len(k) for k in groups]),
            b'MATS' + struct.pack('<I', len(flat)) + struct.pack('<%dI' % len(flat), *flat), len(groups))


def _split_skin_geoset(m, g, keys):
    d = m.data
    ptyp_n, ptyp_at = g['parts']['PTYP']
    if any(t != 4 for t in struct.unpack_from('<%dI' % ptyp_n, d, ptyp_at)):
        raise ValueError('a geoset of more than %d vertex groups with faces that are not triangles' % MAX_GROUPS)
    nidx, idx_at = g['parts']['PVTX']
    faces = struct.unpack_from('<%dH' % nidx, d, idx_at)
    nv = g['parts']['VRTX'][0]
    if nidx % 3 or (faces and max(faces) >= nv):
        raise ValueError('a geoset of more than %d vertex groups whose faces do not index its vertices' % MAX_GROUPS)
    parts, cur, cur_keys = [], [], set()
    for t in range(0, nidx, 3):
        ks = set(keys[faces[t + j]] for j in range(3))
        if cur and len(cur_keys | ks) > MAX_GROUPS:
            parts.append(cur)
            cur, cur_keys = [], set()
        cur.append(t)
        cur_keys |= ks
    if cur:
        parts.append(cur)
    vrtx_at = g['parts']['VRTX'][1]
    nrms_n, nrms_at = g['parts']['NRMS']
    if nrms_n != nv:
        raise ValueError('a geoset whose normals do not match its vertices')
    nsets, uv_at = g['uvas']
    uv_sets, r = [], uv_at
    for _s in range(nsets):
        n_uv = struct.unpack_from('<I', d, r + 4)[0]
        if n_uv != nv:
            raise ValueError('a geoset whose UV set does not match its vertices')
        uv_sets.append(r + 8)
        r += 8 + 8 * n_uv
    q = g['mats_end']
    head = d[q:q + 12]
    nex, ext_at = g['seq_extents']
    bounds = d[ext_at - 32:ext_at + 28 * nex]
    out = []
    for tris in parts:
        local, order, idx = {}, [], []
        for t in tris:
            for j in range(3):
                v = faces[t + j]
                if v not in local:
                    local[v] = len(order)
                    order.append(v)
                idx.append(local[v])
        gn, mt, ma, _n = _groups_bytes([keys[v] for v in order])
        n = len(order)
        body = (b'VRTX' + struct.pack('<I', n) + b''.join(d[vrtx_at + 12 * v:vrtx_at + 12 * v + 12] for v in order) +
                b'NRMS' + struct.pack('<I', n) + b''.join(d[nrms_at + 12 * v:nrms_at + 12 * v + 12] for v in order) +
                b'PTYP' + struct.pack('<II', 1, 4) + b'PCNT' + struct.pack('<II', 1, len(idx)) +
                b'PVTX' + struct.pack('<I', len(idx)) + struct.pack('<%dH' % len(idx), *idx) + gn + mt + ma +
                head + bounds + b'UVAS' + struct.pack('<I', nsets) +
                b''.join(b'UVBS' + struct.pack('<I', n) + b''.join(d[a + 8 * v:a + 8 * v + 8] for v in order)
                         for a in uv_sets))
        out.append(struct.pack('<I', 4 + len(body)) + body)
    return out


def _lod(m, g):
    return struct.unpack_from('<I', m.data, g['lod_at'])[0] if g.get('lod') else 0


def _geosets(m, info):
    d = m.data
    out, where = [], {}
    drop_lod = any(_lod(m, g) for g in m.geos if 'tail_at' in g) and any(
        not _lod(m, g) for g in m.geos if 'tail_at' in g)
    for i, g in enumerate(m.geos):
        if 'tail_at' not in g or 'mats_end' not in g:
            raise ValueError('a geoset that does not parse')
        if drop_lod and _lod(m, g):
            where[i] = []
            info['lod_geosets_dropped'] += 1
            continue
        vrtx_at = g['parts']['VRTX'][1] - 8
        gndx_at = g['parts']['GNDX'][1] - 8
        parts = d[vrtx_at:gndx_at]
        if g['skin'] and g['parts']['GNDX'][0] == 0:
            keys = _skin_keys(m, g)
            if len(set(keys)) > MAX_GROUPS:
                pieces = _split_skin_geoset(m, g, keys)
                where[i] = list(range(len(out), len(out) + len(pieces)))
                out += pieces
                info['skin_geosets'] += 1
                info['split_geosets'] += 1
                info['split_parts'] += len(pieces)
                info['skin_groups'] += len(set(keys))
                continue
            gn, mt, ma, n = _groups_bytes(keys)
            parts += gn + mt + ma
            info['skin_geosets'] += 1
            info['skin_groups'] += n
        else:
            parts += d[gndx_at:g['mats_end']]
        q = g['mats_end']
        head = d[q:q + 12]
        nex, ext_at = g['seq_extents']
        bounds_at = ext_at - 32
        body = parts + head + d[bounds_at:ext_at + 28 * nex] + d[g['tail_at']:g['end']]
        where[i] = [len(out)]
        out.append(struct.pack('<I', 4 + len(body)) + body)
    return b''.join(out), where


def _geoset_anims(m, where):
    d = m.data
    out, first = [], {}
    for k, a in enumerate(m.geoa):
        news = where.get(a['geoset'], [a['geoset']])
        first[k] = len(out) if news else -1
        for gi in news:
            e = bytearray(d[a['off']:a['end']])
            struct.pack_into('<i', e, 24, gi)
            out.append(bytes(e))
    return b''.join(out), first


def _bone_refs(m, data, where, anim_first):
    buf = bytearray(data)
    for n in (x for x in m.nodes if x['kind'] == b'BONE'):
        p = n['end']
        if p + 8 > len(buf):
            continue
        gs, ga = struct.unpack_from('<ii', buf, p)
        if gs in where:
            gs = where[gs][0] if where[gs] else -1
        if ga in anim_first:
            ga = anim_first[ga]
        struct.pack_into('<ii', buf, p, gs, ga)
    return bytes(buf)


def _lights(m, size, off):
    d = m.data
    out = []
    for n in (x for x in m.nodes if x['kind'] == b'LITE'):
        node = d[n['off']:n['end']]
        first = n['end']
        fixed = d[first:first + LIGHT_800]
        tracks = _tracks_in(m, first, n['entry_end'], LIGHT_TRACKS_800)
        body = node + fixed + tracks
        out.append(struct.pack('<I', 4 + len(body)) + body)
    return b''.join(out)


def _cameras(m):
    d = bytearray()
    for c in m.cams:
        e = bytearray(m.data[c['off']:c['end']])
        struct.pack_into('<I', e, 0, (c['end'] - c['off']))
        d += e
    return bytes(d)


def _popcorns_as_helpers(m):
    out = []
    for n in (x for x in m.nodes if x['kind'] == b'CORN'):
        node = bytearray(m.data[n['off']:n['end']])
        struct.pack_into('<I', node, 92, n['flags'] & 0xFF)
        out.append(bytes(node))
    return b''.join(out)


RX_LIGHT_TAG = re.compile(b'KL[A-Z0-9]{2}')


def drop_unknown_light_tracks(data, m=None):
    m = m or mdx_struct.read(data)
    bad = set(n for n in m.notes if n.endswith(': the light tracks do not close'))
    if not bad or len(bad) != len(m.notes):
        return None
    d = m.data
    cuts, tags = [], []
    for n in (x for x in m.nodes if x['kind'] == b'LITE'):
        if '%s: the light tracks do not close' % n['owner'] not in bad:
            continue
        first, end = n['end'], n['entry_end']
        found = None
        for fixed in (44, 48, 72):
            p, spans = first + fixed, []
            while p + 16 <= end:
                tag = d[p:p + 4]
                count, interp = struct.unpack_from('<II', d, p + 4)
                info = mdx_struct.TRACKS.get(tag.decode('latin-1')) if tag[:2] == b'KL' else None
                if interp > 3 or (info is None and not RX_LIGHT_TAG.fullmatch(tag)):
                    break
                words = info[0] if info else 1
                q = p + 16 + count * 4 * (1 + words * (3 if interp > 1 else 1))
                if q > end:
                    break
                if info is None:
                    spans.append((p, q, tag.decode('latin-1')))
                p = q
            if p == end and spans:
                found = spans
                break
        if not found:
            return None
        cuts += [(a, b, b'') for a, b, _t in found]
        tags += [t for _a, _b, t in found]
    new = mdx_struct.edit(d, m, cuts)
    if mdx_struct.read(new).notes:
        return None
    return new, tags


def convert(data):
    m = mdx_struct.read(data)
    if m.version is None or m.version <= 800:
        return data, {'from': m.version, 'changed': False}
    unknown = []
    if m.notes:
        fixed = drop_unknown_light_tracks(data, m)
        if fixed is None:
            raise ValueError('the model does not read cleanly: %s' % m.notes[0])
        data, unknown = fixed
        m = mdx_struct.read(data)
    info = {'from': m.version, 'changed': True, 'hd_layers_dropped': 0, 'hd_materials': 0, 'skin_geosets': 0,
            'skin_groups': 0, 'dropped': [], 'popcorns': 0, 'unknown_light_tracks': unknown,
            'lod_geosets_dropped': 0, 'split_geosets': 0, 'split_parts': 0}
    geos_body, where = _geosets(m, info)
    renumbered = any(v != [k] for k, v in where.items())
    geoa_body, anim_first = _geoset_anims(m, where) if renumbered else (None, {})
    src = _bone_refs(m, data, where, anim_first) if renumbered else data
    out = [b'MDLX']
    helpers_extra = _popcorns_as_helpers(m)
    info['popcorns'] = sum(1 for x in m.nodes if x['kind'] == b'CORN')
    had_help = any(t == b'HELP' for t, _s, _o in m.chunks)
    for tag, size, off in m.chunks:
        body = src[off:off + size]
        if tag == b'VERS':
            body = struct.pack('<I', 800)
        elif tag == b'MTLS':
            body = _materials(m, info)
        elif tag == b'GEOS':
            body = geos_body
        elif tag == b'GEOA' and geoa_body is not None:
            body = geoa_body
        elif tag == b'LITE':
            body = _lights(m, size, off)
        elif tag == b'CAMS':
            body = _cameras(m)
        elif tag == b'HELP' and helpers_extra:
            body = body + helpers_extra
        elif tag == b'CORN':
            if not had_help:
                out.append(_chunk(b'HELP', helpers_extra))
            continue
        elif tag in DROP:
            info['dropped'].append(tag.decode())
            continue
        out.append(_chunk(tag, body))
    new = b''.join(out)
    back = mdx_struct.read(new)
    n_geos = sum(len(v) for v in where.values())
    n_geoa = sum(len(where.get(a['geoset'], [a['geoset']])) for a in m.geoa)
    if back.version != 800 or back.notes or len(back.texs) != len(m.texs) or len(back.mats) != len(m.mats) or \
            len(back.geos) != n_geos or len(back.nodes) != len(m.nodes) or len(back.geoa) != n_geoa or \
            any('tail_at' not in g for g in back.geos) or back.pivots != m.pivots:
        raise ValueError('the version 800 model does not read back the same (%s)' % (back.notes[:1] or
                         'version %s, %d/%d geosets, %d/%d nodes' % (back.version, len(back.geos), n_geos,
                                                                    len(back.nodes), len(m.nodes))))
    return new, info
