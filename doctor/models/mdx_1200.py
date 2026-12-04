# Writes an MDX model of version 1300 to 1800 as version 1200, the one Reforged 2.0.4 reads with its HD materials.
import struct

from doctor.fix import mdx_struct
from doctor.models import mdx_800


VERSION = 1200
LIGHT_1200 = 44
LIGHT_TRACKS_1200 = mdx_800.LIGHT_TRACKS_800
CAMERA_TRACKS_1200 = ('KCTR', 'KCRL', 'KTTR')
CAMERA_FIXED = 120
DROP = (b'DILG',)
MAX_BONES = mdx_800.MAX_GROUPS
LAYER_DEFAULTS = struct.pack('<6f', 1.0, 1.0, 1.0, 1.0, 0.0, 0.0)


def _layers(m, info):
    d = m.data
    edits = []
    for mat in m.mats:
        if mat['shader'] or (d[mat['off'] + 12:mat['off'] + 16] != b'LAYS' and
                             d[mat['off'] + 92:mat['off'] + 96] == b'LAYS'):
            edits.append((mat['off'] + 12, mat['off'] + 92, b''))
            info['shader_names_dropped'] += 1
        for l in mat['layers']:
            if l['slots']:
                continue
            q, end = l['off'], l['end']
            first = min([t.start for t in l['tracks']], default=end)
            fixed = first - q
            extra = LAYER_DEFAULTS
            if fixed >= 52:
                extra = d[q + 28:q + 52]
            elif fixed >= 32:
                extra = d[q + 28:q + 32] + LAYER_DEFAULTS[4:]
            body = d[q + 4:q + 28] + extra + struct.pack('<IIiI', 0, 1, l['texture'], 0) + d[first:end]
            edits.append((q, end, struct.pack('<I', 4 + len(body)) + body))
            info['layers_rebuilt'] += 1
    return edits


def _lods(m, info):
    edits = []
    for g in m.geos:
        if not g.get('lod'):
            at = g['mats_end'] + 12
            edits.append((at, at, b'\0' * 84))
            info['lods_added'] += 1
    return edits


def _wide_skin(m, g):
    if not g.get('skin') or g['skin'][2] != 2:
        return False
    cnt, at, _w = g['skin']
    vals = struct.unpack_from('<%dH' % cnt, m.data, at)
    return any(vals[i] > 255 for i in range(cnt) if i % 8 < 4)


def _split_wide_skin(m, g):
    d = m.data
    ptyp_n, ptyp_at = g['parts']['PTYP']
    if any(t != 4 for t in struct.unpack_from('<%dI' % ptyp_n, d, ptyp_at)):
        raise ValueError('a geoset of more than %d bones with faces that are not triangles' % MAX_BONES)
    mtgc_n, mtgc_at = g['parts']['MTGC']
    mats_n, mats_at = g['parts']['MATS']
    if (
        g['parts']['GNDX'][0]
        or mtgc_n != mats_n
        or any(s != 1 for s in struct.unpack_from('<%dI' % mtgc_n, d, mtgc_at))
    ):
        raise ValueError('a geoset of more than %d bones whose matrix groups are not one bone each' % MAX_BONES)
    mats = struct.unpack_from('<%dI' % mats_n, d, mats_at)
    nidx, idx_at = g['parts']['PVTX']
    faces = struct.unpack_from('<%dH' % nidx, d, idx_at)
    nv = g['parts']['VRTX'][0]
    if nidx % 3 or (faces and max(faces) >= nv) or g['parts']['NRMS'][0] != nv:
        raise ValueError('a geoset of more than %d bones whose faces or normals do not match its vertices'
                         % MAX_BONES)
    cnt, skin_at, _w = g['skin']
    if cnt != 8 * nv:
        raise ValueError('a SKIN of %d entries for %d vertices' % (cnt, nv))
    skin = struct.unpack_from('<%dH' % cnt, d, skin_at)
    bones = [frozenset(b for b, w in zip(skin[8 * v:8 * v + 4], skin[8 * v + 4:8 * v + 8]) if w) for v in range(nv)]
    if any(b >= mats_n for bs in bones for b in bs):
        raise ValueError('a SKIN bone index past MATS (%d)' % mats_n)
    parts, cur, cur_bones = [], [], set()
    for t in range(0, nidx, 3):
        bs = bones[faces[t]] | bones[faces[t + 1]] | bones[faces[t + 2]]
        if cur and len(cur_bones | bs) > MAX_BONES:
            parts.append(cur)
            cur, cur_bones = [], set()
        cur.append(t)
        cur_bones |= bs
    if cur:
        parts.append(cur)
    vrtx_at, nrms_at = g['parts']['VRTX'][1], g['parts']['NRMS'][1]
    nsets, uv_at = g['uvas']
    uv_sets, r = [], uv_at
    for _s in range(nsets):
        if struct.unpack_from('<I', d, r + 4)[0] != nv:
            raise ValueError('a geoset whose UV set does not match its vertices')
        uv_sets.append(r + 8)
        r += 8 + 8 * nv
    tang = g.get('tang')
    if tang and tang[0] != nv:
        raise ValueError('a geoset whose tangents do not match its vertices')
    q = g['mats_end']
    head = d[q:q + 12] + d[g['lod_at']:g['lod_at'] + 84]
    nex, ext_at = g['seq_extents']
    bounds = d[ext_at - 32:ext_at + 28 * nex]

    def rows(at, size, order):
        return b''.join(d[at + size * v:at + size * v + size] for v in order)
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
        used = sorted(set(b for v in order for b in bones[v])) or [0]
        new_of = dict((b, k) for k, b in enumerate(used))
        sk = []
        for v in order:
            e = skin[8 * v:8 * v + 8]
            sk += [new_of[b] if w else 0 for b, w in zip(e[:4], e[4:])] + list(e[4:])
        n = len(order)
        body = (b'VRTX' + struct.pack('<I', n) + rows(vrtx_at, 12, order) +
                b'NRMS' + struct.pack('<I', n) + rows(nrms_at, 12, order) +
                b'PTYP' + struct.pack('<II', 1, 4) + b'PCNT' + struct.pack('<II', 1, len(idx)) +
                b'PVTX' + struct.pack('<I', len(idx)) + struct.pack('<%dH' % len(idx), *idx) +
                b'GNDX' + struct.pack('<I', 0) +
                b'MTGC' + struct.pack('<I', len(used)) + struct.pack('<%dI' % len(used), *[1] * len(used)) +
                b'MATS' + struct.pack('<I', len(used)) + struct.pack('<%dI' % len(used), *[mats[b] for b in used]) +
                head + bounds +
                (b'TANG' + struct.pack('<I', n) + rows(tang[1], 16, order) if tang else b'') +
                b'SKIN' + struct.pack('<I', 8 * n) + struct.pack('<%dH' % (8 * n), *sk) +
                b'UVAS' + struct.pack('<I', nsets) +
                b''.join(b'UVBS' + struct.pack('<I', n) + rows(a, 8, order) for a in uv_sets))
        out.append(struct.pack('<I', 4 + len(body)) + body)
    return out


def split_wide_skins(data, info):
    m = mdx_struct.read(data)
    if not any(_wide_skin(m, g) for g in m.geos if 'tail_at' in g):
        return data
    if any('tail_at' not in g or not g.get('lod') for g in m.geos):
        raise ValueError('a geoset that does not parse')
    pieces, where = [], {}
    for i, g in enumerate(m.geos):
        if _wide_skin(m, g):
            new = _split_wide_skin(m, g)
            where[i] = list(range(len(pieces), len(pieces) + len(new)))
            pieces += new
            info['split_geosets'] += 1
            info['split_parts'] += len(new)
        else:
            where[i] = [len(pieces)]
            pieces.append(m.data[g['off']:g['end']])
    geoa_body, anim_first = mdx_800._geoset_anims(m, where)
    src = mdx_800._bone_refs(m, data, where, anim_first)
    out = [b'MDLX']
    for tag, size, off in m.chunks:
        body = src[off:off + size]
        if tag == b'GEOS':
            body = b''.join(pieces)
        elif tag == b'GEOA':
            body = geoa_body
        out.append(tag + struct.pack('<I', len(body)) + body)
    return b''.join(out)


def _skins(m, info):
    d = m.data
    edits = []
    for gi, g in enumerate(m.geos):
        if not g.get('skin'):
            continue
        cnt, at, width = g['skin']
        if width == 1:
            continue
        vals = struct.unpack_from('<%dH' % cnt, d, at)
        if vals and max(vals) > 255:
            raise ValueError('geoset %d: a SKIN value of %d (version 1200 holds one byte)' % (gi, max(vals)))
        edits.append((at, at + 2 * cnt, bytes(vals)))
        info['skin_narrowed'] += 1
    return edits


def _lights(m, info):
    d = m.data
    edits = []
    for n in (x for x in m.nodes if x['kind'] == b'LITE'):
        first, end = n['end'], n['entry_end']
        tracks_all = [t for t in m.tracks if first <= t.start and t.end <= end]
        fixed = min([t.start for t in tracks_all], default=end) - first
        kept = mdx_800._tracks_in(m, first, end, LIGHT_TRACKS_1200)
        if fixed == LIGHT_1200 and len(kept) == sum(t.end - t.start for t in tracks_all):
            continue
        if fixed < LIGHT_1200:
            raise ValueError('%s: a light of %d fixed bytes' % (n['owner'], fixed))
        body = d[n['off']:n['end']] + d[first:first + LIGHT_1200] + kept
        edits.append((n['off'] - 4, end, struct.pack('<I', 4 + len(body)) + body))
        info['lights'] += 1
    return edits


def _cameras(m, info):
    d = m.data
    edits = []
    for c in m.cams:
        tracks = mdx_800._tracks_in(m, c['off'] + CAMERA_FIXED, c['end'], CAMERA_TRACKS_1200)
        if not c['hi'] and len(tracks) == c['end'] - c['off'] - CAMERA_FIXED:
            continue
        body = d[c['off'] + 4:c['off'] + CAMERA_FIXED] + tracks
        edits.append((c['off'], c['end'], struct.pack('<I', 4 + len(body)) + body))
        info['cameras'] += 1
        dropped = sorted(set(t.tag for t in m.tracks if c['off'] + CAMERA_FIXED <= t.start and t.end <= c['end'] and
                             t.tag not in CAMERA_TRACKS_1200))
        info['camera_tracks_dropped'] += [x for x in dropped if x not in info['camera_tracks_dropped']]
    return edits


def _counts(m):
    return (len(m.texs), len(m.mats), sum(len(x['layers']) for x in m.mats),
            sum(len(l['slots']) or 1 for x in m.mats for l in x['layers']), len(m.geos), len(m.nodes), len(m.cams),
            m.pivots, len(m.geoa), len(m.seqs))


def convert(data):
    m = mdx_struct.read(data)
    if m.version is None or m.version <= VERSION:
        return data, {'from': m.version, 'changed': False}
    unknown = []
    if m.notes:
        fixed = mdx_800.drop_unknown_light_tracks(data, m)
        if fixed is None:
            raise ValueError('the model does not read cleanly: %s' % m.notes[0])
        data, unknown = fixed
        m = mdx_struct.read(data)
    if any('tail_at' not in g for g in m.geos):
        raise ValueError('a geoset that does not parse')
    info = {'from': m.version, 'changed': True, 'skin_narrowed': 0, 'lights': 0, 'cameras': 0,
            'camera_tracks_dropped': [], 'dropped': [], 'unknown_light_tracks': unknown, 'layers_rebuilt': 0,
            'shader_names_dropped': 0, 'lods_added': 0, 'split_geosets': 0, 'split_parts': 0,
            'hd_materials': sum(1 for x in m.mats if any(l['slots'] and len(l['slots']) > 1 for l in x['layers']))}
    split = split_wide_skins(data, info)
    if split is not data:
        data = split
        m = mdx_struct.read(data)
    edits = _layers(m, info) + _lods(m, info) + _skins(m, info) + _lights(m, info) + _cameras(m, info)
    for tag, size, off in m.chunks:
        if tag == b'VERS':
            edits.append((off, off + 4, struct.pack('<I', VERSION)))
        elif tag in DROP:
            edits.append((off - 8, off + size, b''))
            info['dropped'].append(tag.decode())
    new = mdx_struct.edit(data, m, edits)
    back = mdx_struct.read(new)
    if back.version != VERSION or back.notes or _counts(back) != _counts(m) or \
            any('tail_at' not in g or not g['lod'] for g in back.geos) or \
            any(g['skin'] and g['skin'][2] != 1 for g in back.geos) or \
            any(not l['slots'] or mat['shader'] for mat in back.mats for l in mat['layers']):
        raise ValueError('the version 1200 model does not read back the same (%s)' % (
            back.notes[:1] or 'version %s, counts %s / %s' % (back.version, _counts(back), _counts(m))))
    return new, info
