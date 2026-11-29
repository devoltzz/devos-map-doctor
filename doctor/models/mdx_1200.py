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
            'shader_names_dropped': 0, 'lods_added': 0,
            'hd_materials': sum(1 for x in m.mats if any(l['slots'] and len(l['slots']) > 1 for l in x['layers']))}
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
