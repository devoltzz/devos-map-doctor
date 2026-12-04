# The strict reader of a version 800 or 1200 MDX: what a model must be for the game to load it.
import struct


RULES = ('file_not_closed', 'chunk_off_list', 'event_without_kevt', 'bone_geoset', 'layer_texture', 'geoset_index',
         'node_tree', 'anim_track', 'texture', 'sequence', 'geometry', 'flag_off_list')
RULES_EFFECT = ('emitter_index', 'emitter_number', 'emitter_reach',
                'effect_off_box', 'effect_empty')
RULES_LEFT_OUT = ('texture_off_map',)
RULE_TEXT = dict(zip(RULES + RULES_EFFECT + RULES_LEFT_OUT, (
    'the file does not close where its sizes say',
    'a chunk outside the list a preview copy may have',
    'an event object with no keys (the game crashes on it)',
    'a bone points to a geoset or geoset animation that does not exist',
    'a layer points to a texture, texture animation or UV set that does not exist',
    'a geoset index or count is out of range',
    'the node tree is broken (object ids, parents or pivots)',
    'an animation track is malformed',
    'a texture path is empty or missing',
    'a sequence interval is wrong',
    'a vertex, normal, UV, pivot or box is not a finite number',
    'a flag the game\'s own interface models do not have',
    'an emitter points to a texture or material that does not exist',
    'an emitter field is out of range',
    'an emitter reaches too far for a screen copy',
    'the effect copy does not fit its box',
    'an emitter or ribbon can never be seen',
    'a map texture the map does not have',
)))


def rule_text(rule):
    return RULE_TEXT.get(rule, rule)
PREVIEW_NODE_FLAGS = {'BONE': 0x100 | 0x8 | 0x40, 'HELP': 0x8}
PREVIEW_LAYER_FLAGS = 0x1 | 0x10 | 0x20 | 0x40 | 0x80
FILTER_MAX = 6
PREVIEW_CHUNK_LIST = ('VERS', 'MODL', 'SEQS', 'GLBS', 'MTLS', 'TEXS', 'TXAN', 'GEOS', 'BONE', 'HELP', 'PIVT')
PREVIEW_REQUIRED = ('VERS', 'MODL', 'SEQS', 'MTLS', 'TEXS', 'GEOS', 'BONE', 'PIVT')
PREVIEW_SIGNATURE = frozenset(
    ['chunk:' + c for c in PREVIEW_CHUNK_LIST] + ['no:BONE', 'no:HELP'] +
    ['trilha:no:' + t for t in ('KGTR', 'KGRT', 'KGSC')] + ['trilha:layer:' + t for t in ('KMTF', 'KMTA')] +
    ['trilha:txan:' + t for t in ('KTAT', 'KTAR', 'KTAS')] + ['interp:%d' % i for i in range(4)] +
    ['trilha_global', 'trilha_da_sequencia'] +
    ['no_flag:BONE:0x100', 'no_flag:BONE:0x8', 'no_flag:BONE:0x40', 'no_flag:HELP:0x8', 'geoset_flags:0'] +
    ['camada_flag:%#x' % b for b in (0x1, 0x10, 0x20, 0x40, 0x80)] + ['filtro:%d' % i for i in range(FILTER_MAX + 1)])
EFFECT_COPY_CHUNKS = PREVIEW_CHUNK_LIST + ('PRE2', 'RIBB')
EFFECT_REQUIRED = ('VERS', 'MODL', 'SEQS', 'PIVT')
EFFECT_NODE_FLAGS = dict(
    PREVIEW_NODE_FLAGS, PRE2=0x1000 | 0x8000 | 0x10000 | 0x20000 | 0x40000 | 0x80000 | 0x100000, RIBB=0x4000
)
EFFECT_TRACK_TAGS = {'pre2': ('KP2E', 'KP2L', 'KP2N', 'KP2S', 'KP2V', 'KP2W'), 'ribb': ('KRAL', 'KRHA', 'KRHB', 'KRVS')}
PRE2_FILTERS = (0, 1, 2, 4)
EFFECT_RATE_CAP, EFFECT_ALIVE_CAP = 500.0, 1000.0
EFFECT_RIBBON_RATE_CAP, EFFECT_RIBBON_ALIVE_CAP = 100, 400.0
EFFECT_LIFE_CAP = 120.0
EFFECT_REACH_CAP = 1.0
EFFECT_FLIGHT = 0.5
EFFECT_PIXEL_MIN = 0.0005
EFFECT_FILE_ALIVE_CAP = 3000.0
EFFECT_SIGNATURE = PREVIEW_SIGNATURE | frozenset(
    ['chunk:PRE2', 'chunk:RIBB', 'no:PRE2', 'no:RIBB', 'no_flag:RIBB:0x4000']
    + ['no_flag:PRE2:%#x' % b for b in (0x1000, 0x8000, 0x10000, 0x20000, 0x40000, 0x80000, 0x100000)]
    + ['trilha:%s:%s' % (k, t) for k, ts in EFFECT_TRACK_TAGS.items() for t in ts]
    + ['pre2_filtro:%d' % i for i in PRE2_FILTERS]
    + ['pre2_cauda:%d' % i for i in range(3)]
    + ['pre2_jato:0', 'pre2_jato:1']
)
TRACK_WORDS = {
    'no': {'KGTR': 3, 'KGRT': 4, 'KGSC': 3},
    'layer': {'KMTF': 1, 'KMTA': 1},
    'txan': {'KTAT': 3, 'KTAR': 4, 'KTAS': 3},
    'pre2': {'KP2S': 1, 'KP2R': 1, 'KP2L': 1, 'KP2G': 1, 'KP2E': 1, 'KP2N': 1, 'KP2W': 1, 'KP2V': 1},
    'ribb': {'KRHA': 1, 'KRHB': 1, 'KRAL': 1, 'KRCO': 3, 'KRTX': 1, 'KRVS': 1},
    'prem': {'KPEE': 1, 'KPEG': 1, 'KPLN': 1, 'KPLT': 1, 'KPEL': 1, 'KPES': 1, 'KPEV': 1},
}
VERSIONS = (800, 1200)
TRACKS_1200 = {
    'layer': dict(TRACK_WORDS['layer'], KMTE=1, KFC3=3, KFCA=1, KFTC=1),
    'light_1200': {'KLAS': 1, 'KLAE': 1, 'KLAC': 3, 'KLAI': 1, 'KLBI': 1, 'KLBC': 3, 'KLAV': 1},
    'camera': {'KCTR': 3, 'KCRL': 1, 'KTTR': 3},
    'slot': {'KMTF': 1},
}
VERSIONS_READ = VERSIONS + (1800,)
TRACKS_1800 = dict(TRACKS_1200, light_1200=dict(TRACKS_1200['light_1200'], KLSI=1),
                   camera=dict(TRACKS_1200['camera'], IDUF=1, ELAF=1, PTSF=1))
LIGHT_1800 = 72
KNOWN_1800 = ('DILG',)
SLOTS_1200 = 6
LIGHT_1200, CAMERA_1200, FAFX_1200, BPOS_1200 = 44, 120, 340, 48
INTEGER_TRACKS = ('KMTF', 'KRTX')
EMITTER_FIXED = {'PRE2': 171, 'RIBB': 52, 'PREM': 284}
NODE_ONLY = ('BONE', 'HELP', 'EVTS', 'CLID')
NODE_WITH_SIZE = ('LITE', 'ATCH', 'PREM', 'PRE2', 'RIBB')
CLID_SIZE = {0: 24, 1: 24, 2: 16, 3: 28}
KNOWN_CHUNKS = PREVIEW_CHUNK_LIST + ('GEOA', 'EVTS', 'CLID', 'CAMS') + NODE_WITH_SIZE
MAX_FINDINGS = 60


class _Stop(Exception):
    def __init__(self, rule_id, body_text):
        Exception.__init__(self, body_text)
        self.rule_id, self.body_text = rule_id, body_text


def _bad(v):
    return v != v or v in (float('inf'), float('-inf'))


def _absurd(v):
    return v != v or abs(v) > 1e7


class _Reader(object):
    def __init__(self, data, prior, effect=False, bbox=None):
        self.d = bytes(data)
        self.prior = prior
        self.effect = bool(prior and effect)
        self.bbox = (
            None
            if bbox is None
            else (tuple(bbox) + (0.6,))[:2]
            if isinstance(bbox, (tuple, list))
            else (float(bbox), 0.6)
        )
        self.matches = []
        self.m = {
            'version_num': None,
            'chunks': [],
            'seqs': [],
            'glbs': [],
            'texs': [],
            'mats': [],
            'txan': 0,
            'geos': [],
            'geoa': None,
            'nodes': [],
            'pivots': None,
            'modl': None,
            'tracks': [],
            'events_of': 0,
            'emitters': [],
            'pivots_xyz': (),
        }

    def finds(self, rule_id, body_text):
        if len(self.matches) < MAX_FINDINGS:
            self.matches.append((rule_id, body_text))

    def u32(self, p, end_pos, where):
        if p + 4 > end_pos:
            raise _Stop('file_not_closed', '%s: 4 bytes at %d pass the end (%d)' % (where, p, end_pos))
        return struct.unpack_from('<I', self.d, p)[0]

    def i32(self, p, end_pos, where):
        if p + 4 > end_pos:
            raise _Stop('file_not_closed', '%s: 4 bytes at %d pass the end (%d)' % (where, p, end_pos))
        return struct.unpack_from('<i', self.d, p)[0]

    def floats(self, p, n, end_pos, where):
        if p + 4 * n > end_pos:
            raise _Stop('file_not_closed', '%s: %d floats at %d pass the end (%d)' % (where, n, p, end_pos))
        return struct.unpack_from('<%df' % n, self.d, p)

    def fname(self, p, n):
        b = self.d[p:p + n]
        i = b.find(b'\0')
        return (b if i < 0 else b[:i]).decode('latin-1')

    def tracks(self, p, end_pos, owner, kind, stop_at_other_tag=False):
        d = self.d
        table = TRACKS_1200[kind] if self.m['version_num'] == 1200 and kind in TRACKS_1200 else \
            TRACKS_1800[kind] if self.m['version_num'] == 1800 and kind in TRACKS_1800 else TRACK_WORDS[kind]
        while p < end_pos:
            if stop_at_other_tag and d[p:p + 4].decode('latin-1') not in table:
                return p
            if p + 16 > end_pos:
                raise _Stop('file_not_closed', '%s: %d loose byte(s) where a track would start' % (owner, end_pos - p))
            tag = d[p:p + 4].decode('latin-1')
            if tag not in table:
                if stop_at_other_tag:
                    return p
                raise _Stop(
                    'file_not_closed', '%s: %r where a track of %s was due' % (owner, tag, '/'.join(sorted(table)))
                )
            n, interp, gseq = struct.unpack_from('<IIi', d, p + 4)
            if interp > 3:
                raise _Stop('anim_track', '%s %s: interpolation %d' % (owner, tag, interp))
            script_words = table[tag]
            step_size = 4 * (1 + script_words * (3 if interp > 1 else 1))
            if n > 0x1000000 or p + 16 + n * step_size > end_pos:
                raise _Stop('file_not_closed', '%s %s: %d keys of %d bytes pass the end' % (owner, tag, n, step_size))
            frames = [struct.unpack_from('<i', d, p + 16 + i * step_size)[0] for i in range(n)]
            value_list = real_blocks = None
            if tag in INTEGER_TRACKS:
                value_list = [struct.unpack_from('<I', d, p + 20 + i * step_size)[0] for i in range(n)]
            else:
                by = step_size // 4 - 1
                for i in range(n):
                    if any(_bad(v) for v in struct.unpack_from('<%df' % by, d, p + 20 + i * step_size)):
                        self.finds('anim_track', '%s %s: key %d is not a finite number' % (owner, tag, i))
                        break
                if script_words == 1 and kind in ('pre2', 'ribb', 'prem'):
                    real_blocks = [struct.unpack_from('<f', d, p + 20 + i * step_size)[0] for i in range(n)]
            self.m['tracks'].append({'owner': owner, 'kind': kind, 'tag': tag, 'n': n, 'interp': interp, 'gseq': gseq,
                                     'frames': frames, 'value_list': value_list, 'real_blocks': real_blocks})
            p += 16 + n * step_size
        return p

    def no(self, p, end_pos, kind):
        sz = self.u32(p, end_pos, kind)
        if sz < 96 or p + sz > end_pos:
            raise _Stop(
                'file_not_closed', '%s: a node of %d bytes at %d (the chunk ends at %d)' % (kind, sz, p, end_pos)
            )
        oid, parent, flags = struct.unpack_from('<iiI', self.d, p + 84)
        n = {'kind': kind, 'fname': self.fname(p + 4, 80), 'id': oid, 'parent': parent, 'flags': flags}
        self.m['nodes'].append(n)
        self.tracks(p + 96, p + sz, '%s "%s"' % (kind, n['fname']), 'no')
        return p + sz, n

    def nodes(self, tag, off, end_pos):
        d = self.d
        p = off
        while p < end_pos:
            if tag in NODE_WITH_SIZE or tag == 'CORN':
                total = self.u32(p, end_pos, tag)
                if total < 100 or p + total > end_pos:
                    raise _Stop('file_not_closed', '%s: an entry of %d bytes at %d' % (tag, total, p))
                sz = self.u32(p + 4, p + total, tag)
                if sz < 96 or p + 4 + sz > p + total:
                    raise _Stop('file_not_closed', '%s: a node of %d bytes in an entry of %d' % (tag, sz, total))
                if tag in EMITTER_FIXED:
                    self.emitter(tag, p + 4, p + total)
                    p += total
                    continue
                if tag == 'LITE' and self.m['version_num'] in (1200, 1800):
                    light_1200 = LIGHT_1800 if self.m['version_num'] == 1800 else LIGHT_1200
                    q, n = self.no(p + 4, p + total, tag)
                    if q + light_1200 > p + total:
                        raise _Stop('file_not_closed', 'LITE "%s": %d byte(s) after the node, the light has %d' % (
                            n['fname'], p + total - q, light_1200))
                    self.tracks(q + light_1200, p + total, 'LITE "%s"' % n['fname'], 'light_1200')
                    p += total
                    continue
                oid, parent, flags = struct.unpack_from('<iiI', d, p + 4 + 84)
                self.m['nodes'].append(
                    {'kind': tag, 'fname': self.fname(p + 8, 80), 'id': oid, 'parent': parent, 'flags': flags}
                )
                p += total
                continue
            p, n = self.no(p, end_pos, tag)
            if tag == 'BONE':
                n['geoset'], n['geoset_anim'] = self.i32(p, end_pos, 'BONE'), self.i32(p + 4, end_pos, 'BONE')
                p += 8
            elif tag == 'EVTS':
                self.m['events_of'] += 1
                if d[p:p + 4] != b'KEVT' or p + 12 > end_pos:
                    self.finds(
                        'event_without_kevt',
                        'event object "%s" (id %d): no KEVT after the node' % (n['fname'], n['id']),
                    )
                    continue
                cnt, gseq = struct.unpack_from('<Ii', d, p + 4)
                if p + 12 + 4 * cnt > end_pos:
                    raise _Stop('file_not_closed', 'EVTS "%s": %d keys pass the end' % (n['fname'], cnt))
                if cnt == 0:
                    self.finds(
                        'event_without_kevt', 'event object "%s" (id %d): a KEVT with zero keys' % (n['fname'], n['id'])
                    )
                frames = list(struct.unpack_from('<%di' % cnt, d, p + 12))
                self.m['tracks'].append({'owner': 'EVTS "%s"' % n['fname'], 'kind': 'event', 'tag': 'KEVT', 'n': cnt,
                                         'interp': 0, 'gseq': gseq, 'frames': frames, 'value_list': None})
                p += 12 + 4 * cnt
            elif tag == 'CLID':
                forma = self.u32(p, end_pos, 'CLID')
                if forma not in CLID_SIZE or p + 4 + CLID_SIZE[forma] > end_pos:
                    raise _Stop('file_not_closed', 'CLID "%s": a shape of type %d' % (n['fname'], forma))
                p += 4 + CLID_SIZE[forma]

    def emitter(self, tag, p, end_pos):
        d = self.d
        q, n = self.no(p, end_pos, tag)
        fixed_fields = EMITTER_FIXED[tag]
        if q + fixed_fields > end_pos:
            raise _Stop(
                'file_not_closed',
                '%s "%s": %d byte(s) after the node, its fixed part has %d'
                % (tag, n['fname'], end_pos - q, fixed_fields),
            )
        e = {'kind': tag, 'no': n}
        if tag == 'PRE2':
            (e['speed'], e['variation'], e['latitude'], e['gravity'], e['life_pct'], e['rate'], e['length'],
             e['map_width']) = struct.unpack_from('<8f', d, q)
            e['filtro'], e['line_list'], e['slk_columns'], e['tail'] = struct.unpack_from('<4I', d, q + 32)
            e['tail_length'], e['time_limit'] = struct.unpack_from('<2f', d, q + 48)
            e['segment_scales'] = struct.unpack_from('<3f', d, q + 95)
            e['segment_alphas'] = tuple(d[q + 92:q + 95])
            e['texture'], e['squirt'], _plain_name, e['replaceable_id'] = struct.unpack_from('<IIiI', d, q + 155)
            e['real_blocks'] = (
                struct.unpack_from('<8f', d, q) + struct.unpack_from('<11f', d, q + 48) + e['segment_scales']
            )
        elif tag == 'RIBB':
            e['above_cap'], e['below_cap'], e['alfa'] = struct.unpack_from('<3f', d, q)
            e['life_pct'] = struct.unpack_from('<f', d, q + 24)[0]
            _slice, e['rate'], e['line_list'], e['slk_columns'], e['material'] = struct.unpack_from('<5I', d, q + 28)
            e['gravity'] = struct.unpack_from('<f', d, q + 48)[0]
            e['real_blocks'] = struct.unpack_from('<7f', d, q) + (e['gravity'],)
        else:
            e['file_path'] = self.fname(q + 16, 260)
            e['real_blocks'] = struct.unpack_from('<4f', d, q) + struct.unpack_from('<2f', d, q + 276)
        n0 = len(self.m['tracks'])
        self.tracks(q + fixed_fields, end_pos, '%s "%s"' % (tag, n['fname']), tag.lower())
        e['tracks'] = dict((t['tag'], t) for t in self.m['tracks'][n0:])
        self.m['emitters'].append(e)

    def materials(self, off, end_pos):
        d = self.d
        p = off
        while p < end_pos:
            inc = self.u32(p, end_pos, 'MTLS')
            if inc < 20 or p + inc > end_pos:
                raise _Stop('file_not_closed', 'MTLS: a material of %d bytes at %d' % (inc, p))
            mf = p + inc
            if d[p + 12:p + 16] != b'LAYS':
                raise _Stop(
                    'file_not_closed',
                    'MTLS: material %d has %r where LAYS was due' % (len(self.m['mats']), d[p + 12 : p + 16]),
                )
            nlay = self.u32(p + 16, mf, 'LAYS')
            q = p + 20
            layers = []
            for k in range(nlay):
                linc = self.u32(q, mf, 'layer')
                if linc < 28 or q + linc > mf:
                    raise _Stop(
                        'file_not_closed', 'MTLS: layer %d of material %d has %d bytes' % (k, len(self.m['mats']), linc)
                    )
                filtro, shadow, tex, txan, coord = struct.unpack_from('<IIiiI', d, q + 4)
                alfa = struct.unpack_from('<f', d, q + 24)[0]
                owner = 'material %d layer %d' % (len(self.m['mats']), k)
                n0 = len(self.m['tracks'])
                slots = None
                if self.m['version_num'] in (1200, 1800):
                    if linc < 60:
                        raise _Stop('file_not_closed', '%s: %d bytes (a 1200 layer has at least 60)' % (owner, linc))
                    if any(_bad(v) for v in struct.unpack_from('<6f', d, q + 28)):
                        self.finds('geometry', '%s: an emissive or fresnel value that is not a finite number' % owner)
                    nslot = struct.unpack_from('<I', d, q + 56)[0]
                    if nslot > SLOTS_1200:
                        raise _Stop('file_not_closed', '%s: %d texture slots (%d exist)' % (owner, nslot, SLOTS_1200))
                    r, slots = q + 60, []
                    for j in range(nslot):
                        if r + 8 > q + linc:
                            raise _Stop('file_not_closed', '%s: texture slot %d passes the layer' % (owner, j))
                        slots.append(struct.unpack_from('<iI', d, r))
                        r = self.tracks(r + 8, q + linc, '%s slot %d' % (owner, j), 'slot', stop_at_other_tag=True)
                    self.tracks(r, q + linc, owner, 'layer')
                else:
                    self.tracks(q + 28, q + linc, owner, 'layer')
                layers.append({'filtro': filtro, 'shadow': shadow, 'texture': tex, 'txan': txan, 'alfa': alfa,
                               'coord': coord, 'tracks': self.m['tracks'][n0:], 'slots': slots})
                q += linc
            if q != mf:
                raise _Stop(
                    'file_not_closed',
                    'MTLS: material %d: %d byte(s) after its %d layer(s)' % (len(self.m['mats']), mf - q, nlay),
                )
            self.m['mats'].append({'layers': layers, 'flags': struct.unpack_from('<I', d, p + 8)[0]})
            p = mf

    def geosets(self, off, end_pos):
        d = self.d
        p = off
        pieces = (
            ('VRTX', 12),
            ('NRMS', 12),
            ('PTYP', 4),
            ('PCNT', 4),
            ('PVTX', 2),
            ('GNDX', 1),
            ('MTGC', 4),
            ('MATS', 4),
        )
        while p < end_pos:
            gi = len(self.m['geos'])
            inc = self.u32(p, end_pos, 'GEOS')
            if inc < 12 or p + inc > end_pos:
                raise _Stop('file_not_closed', 'GEOS: geoset %d of %d bytes at %d' % (gi, inc, p))
            gf = p + inc
            q = p + 4
            g = {}
            for tag, width in pieces:
                if q + 8 > gf or d[q:q + 4] != tag.encode():
                    raise _Stop('file_not_closed', 'GEOS: geoset %d: %r where %s was due' % (gi, d[q:q + 4], tag))
                n = struct.unpack_from('<I', d, q + 4)[0]
                if n > 0x4000000 or q + 8 + n * width > gf:
                    raise _Stop(
                        'file_not_closed', 'GEOS: geoset %d: %s of %d elements passes the geoset' % (gi, tag, n)
                    )
                g[tag] = (n, q + 8)
                q += 8 + n * width
            if q + 12 + 28 + 4 > gf:
                raise _Stop('file_not_closed', 'GEOS: geoset %d ends before its material and box' % gi)
            g['material'], g['cluster'], g['flags'] = struct.unpack_from('<III', d, q)
            if self.m['version_num'] in (1200, 1800):
                if q + 12 + 84 + 28 + 4 > gf:
                    raise _Stop('file_not_closed', 'GEOS: geoset %d ends before its level of detail and box' % gi)
                g['lod'] = struct.unpack_from('<I', d, q + 12)[0]
                q += 84
            g['bbox'] = struct.unpack_from('<7f', d, q + 12)
            nex = struct.unpack_from('<I', d, q + 40)[0]
            q += 44
            if nex > 0x100000 or q + 28 * nex > gf:
                raise _Stop('file_not_closed', 'GEOS: geoset %d: %d sequence boxes pass the geoset' % (gi, nex))
            g['seq_bboxes'] = nex
            q += 28 * nex
            g['TANG'] = g['SKIN'] = None
            while self.m['version_num'] in (1200, 1800) and d[q:q + 4] in (b'TANG', b'SKIN'):
                tag = d[q:q + 4].decode()
                if g[tag] is not None:
                    raise _Stop('file_not_closed', 'GEOS: geoset %d: %s twice' % (gi, tag))
                n = struct.unpack_from('<I', d, q + 4)[0] if q + 8 <= gf else 0
                width = 16 if tag == 'TANG' else 2 if self.m['version_num'] == 1800 else 1
                if q + 8 > gf or n > 0x4000000 or q + 8 + n * width > gf:
                    raise _Stop(
                        'file_not_closed', 'GEOS: geoset %d: %s of %d elements passes the geoset' % (gi, tag, n)
                    )
                g[tag] = (n, q + 8)
                q += 8 + n * width
            if q + 8 > gf or d[q:q + 4] != b'UVAS':
                raise _Stop('file_not_closed', 'GEOS: geoset %d: %r where UVAS was due' % (gi, d[q:q + 4]))
            nuv = struct.unpack_from('<I', d, q + 4)[0]
            q += 8
            g['uvs'] = []
            for _i in range(nuv):
                if q + 8 > gf or d[q:q + 4] != b'UVBS':
                    raise _Stop('file_not_closed', 'GEOS: geoset %d: %r where UVBS was due' % (gi, d[q:q + 4]))
                n = struct.unpack_from('<I', d, q + 4)[0]
                if n > 0x4000000 or q + 8 + 8 * n > gf:
                    raise _Stop('file_not_closed', 'GEOS: geoset %d: UVBS of %d passes the geoset' % (gi, n))
                g['uvs'].append((n, q + 8))
                q += 8 + 8 * n
            if q != gf:
                raise _Stop('file_not_closed', 'GEOS: geoset %d: %d byte(s) after its UV sets' % (gi, gf - q))
            self.m['geos'].append(g)
            p = gf

    def read_data(self):
        d = self.d
        m = self.m
        if d[:4] != b'MDLX':
            raise _Stop('file_not_closed', 'not an MDX (no MDLX)')
        p = 4
        seen_tags = {}
        while p < len(d):
            if p + 8 > len(d):
                raise _Stop('file_not_closed', '%d loose byte(s) at the end of the file' % (len(d) - p))
            tag = d[p:p + 4].decode('latin-1')
            sz = struct.unpack_from('<I', d, p + 4)[0]
            off, end_pos = p + 8, p + 8 + sz
            if end_pos > len(d):
                raise _Stop(
                    'file_not_closed',
                    'chunk %r of %d bytes at %d passes the end of the file (%d)' % (tag, sz, p, len(d)),
                )
            m['chunks'].append(tag)
            if tag in seen_tags:
                self.finds('chunk_off_list', 'chunk %s twice' % tag)
            seen_tags[tag] = True
            if self.prior and tag not in (EFFECT_COPY_CHUNKS if self.effect else PREVIEW_CHUNK_LIST):
                self.finds(
                    'chunk_off_list',
                    'chunk %r is not one %s copy carries' % (tag, 'an effect' if self.effect else 'a preview'),
                )
            if tag == 'VERS':
                if sz != 4:
                    raise _Stop('file_not_closed', 'VERS of %d bytes' % sz)
                m['version_num'] = struct.unpack_from('<I', d, off)[0]
                if m['version_num'] not in VERSIONS_READ:
                    raise _Stop('file_not_closed', 'version %d (this reader is the version 800, 1200 and 1800 one)'
                                % m['version_num'])
            elif m['version_num'] is None:
                raise _Stop('file_not_closed', 'chunk %r before VERS' % tag)
            elif tag == 'MODL':
                if sz != 372:
                    raise _Stop('file_not_closed', 'MODL of %d bytes (372)' % sz)
                m['modl'] = struct.unpack_from('<7f', d, off + 340)
            elif tag == 'SEQS':
                if sz % 132:
                    raise _Stop('file_not_closed', 'SEQS of %d bytes (not a multiple of 132)' % sz)
                for i in range(sz // 132):
                    q = off + 132 * i
                    begin, fi = struct.unpack_from('<II', d, q + 80)
                    m['seqs'].append({'fname': self.fname(q, 80), 'first_pos': begin, 'end_pos': fi,
                                      'bbox': struct.unpack_from('<7f', d, q + 104)})
            elif tag == 'GLBS':
                if sz % 4:
                    raise _Stop('file_not_closed', 'GLBS of %d bytes' % sz)
                m['glbs'] = list(struct.unpack_from('<%dI' % (sz // 4), d, off))
            elif tag == 'TEXS':
                if sz % 268:
                    raise _Stop('file_not_closed', 'TEXS of %d bytes (not a multiple of 268)' % sz)
                for i in range(sz // 268):
                    q = off + 268 * i
                    m['texs'].append((struct.unpack_from('<I', d, q)[0], self.fname(q + 4, 260)))
            elif tag == 'MTLS':
                self.materials(off, end_pos)
            elif tag == 'TXAN':
                q = off
                while q < end_pos:
                    inc = self.u32(q, end_pos, 'TXAN')
                    if inc < 4 or q + inc > end_pos:
                        raise _Stop('file_not_closed', 'TXAN: an entry of %d bytes' % inc)
                    self.tracks(q + 4, q + inc, 'TXAN %d' % m['txan'], 'txan')
                    m['txan'] += 1
                    q += inc
            elif tag == 'GEOS':
                self.geosets(off, end_pos)
            elif tag == 'GEOA':
                m['geoa'] = []
                q = off
                while q < end_pos:
                    inc = self.u32(q, end_pos, 'GEOA')
                    if inc < 28 or q + inc > end_pos:
                        raise _Stop('file_not_closed', 'GEOA: an entry of %d bytes' % inc)
                    m['geoa'].append(struct.unpack_from('<i', d, q + 24)[0])
                    q += inc
            elif tag in NODE_ONLY or tag in NODE_WITH_SIZE:
                self.nodes(tag, off, end_pos)
            elif tag == 'PIVT':
                if sz % 12:
                    raise _Stop('file_not_closed', 'PIVT of %d bytes' % sz)
                m['pivots'] = sz // 12
                m['pivots_xyz'] = struct.unpack_from('<%df' % (sz // 4), d, off)
                if any(_bad(v) for v in m['pivots_xyz']):
                    self.finds('geometry', 'a pivot that is not a finite number')
            elif tag == 'CAMS' and m['version_num'] == 1200:
                q = off
                while q < end_pos:
                    inc = self.u32(q, end_pos, 'CAMS')
                    if inc < CAMERA_1200 or q + inc > end_pos:
                        raise _Stop('file_not_closed', 'CAMS: a camera of %d bytes (the size of a 1200 camera has no '
                                                       'header byte)' % inc)
                    self.tracks(q + CAMERA_1200, q + inc, 'CAMS "%s"' % self.fname(q + 4, 80), 'camera')
                    q += inc
            elif tag == 'CAMS' and m['version_num'] == 1800:
                q = off
                while q < end_pos:
                    inc = self.u32(q, end_pos, 'CAMS') & 0xFFFFFF
                    if inc < CAMERA_1200 or q + inc > end_pos:
                        raise _Stop('file_not_closed', 'CAMS: a camera of %d bytes' % inc)
                    self.tracks(q + CAMERA_1200, q + inc, 'CAMS "%s"' % self.fname(q + 4, 80), 'camera')
                    q += inc
            elif tag == 'CAMS':
                q = off
                while q < end_pos:
                    inc = self.u32(q, end_pos, 'CAMS') & 0xFFFFFF
                    if inc < 120 or q + inc > end_pos:
                        raise _Stop('file_not_closed', 'CAMS: a camera of %d bytes' % inc)
                    q += inc
            elif tag == 'CORN' and m['version_num'] in (1200, 1800):
                self.nodes(tag, off, end_pos)
            elif tag == 'FAFX' and m['version_num'] in (1200, 1800):
                if sz % FAFX_1200:
                    raise _Stop('file_not_closed', 'FAFX of %d bytes (not a multiple of %d)' % (sz, FAFX_1200))
            elif tag in KNOWN_1800 and m['version_num'] == 1800:
                pass
            elif tag == 'BPOS' and m['version_num'] in (1200, 1800):
                n = self.u32(off, end_pos, 'BPOS')
                if 4 + BPOS_1200 * n != sz:
                    raise _Stop('file_not_closed', 'BPOS: %d bind poses in %d bytes' % (n, sz))
            elif tag not in KNOWN_CHUNKS:
                self.finds('file_not_closed', 'chunk %r is not a version %d chunk' % (tag, m['version_num']))
            p = end_pos
        if m['version_num'] is None:
            raise _Stop('file_not_closed', 'no VERS chunk')
        if self.prior:
            asks = PREVIEW_REQUIRED
            if self.effect:
                asks = EFFECT_REQUIRED + (('MTLS', 'TEXS', 'BONE') if 'GEOS' in seen_tags else ()) + (
                    ('TEXS',) if 'PRE2' in seen_tags else ()) + (('MTLS', 'TEXS') if 'RIBB' in seen_tags else ())
            for c in asks:
                if c not in seen_tags:
                    self.finds('chunk_off_list', 'chunk %s is missing' % c)

    def indices(self, texture_exists):
        d, m, prior = self.d, self.m, self.prior
        invalid = _absurd if prior else _bad
        ntex, nmat, ngeo, ntxan = len(m['texs']), len(m['mats']), len(m['geos']), m['txan']
        ngeoa = len(m['geoa'] or [])
        for q in m['seqs']:
            if q['end_pos'] < q['first_pos']:
                self.finds(
                    'sequence',
                    'sequence "%s": the interval %d..%d is inverted' % (q['fname'], q['first_pos'], q['end_pos']),
                )
            if any(invalid(v) for v in q['bbox']):
                self.finds('geometry', 'sequence "%s": a box that is not a finite number' % q['fname'])
        if prior:
            if len(m['seqs']) != 1:
                self.finds('sequence', '%d sequences (a preview copy has exactly one)' % len(m['seqs']))
            elif m['seqs'][0]['first_pos'] != 0 or m['seqs'][0]['end_pos'] <= 0:
                self.finds('sequence', 'the sequence runs %d..%d (it has to start at 0 and last)' % (
                    m['seqs'][0]['first_pos'], m['seqs'][0]['end_pos']))
            else:
                cx = m['seqs'][0]['bbox']
                if not any(invalid(v) for v in cx) and not (cx[4] > cx[1] and cx[5] > cx[2]):
                    self.finds(
                        'geometry',
                        'the box of the sequence has no width or height on the screen plane: %s..%s'
                        % (tuple(round(v, 3) for v in cx[1:4]), tuple(round(v, 3) for v in cx[4:7])),
                    )
        if m['modl'] is not None and any(invalid(v) for v in m['modl']):
            self.finds('geometry', 'the model box is not a finite number')
        for i, (rid, cpath) in enumerate(m['texs']):
            if rid:
                if prior:
                    self.finds('texture', 'texture %d: replaceable id %d left (a frame does not resolve it)' % (i, rid))
            elif not cpath:
                self.finds('texture', 'texture %d: an empty path' % i)
            elif texture_exists is not None:
                present = texture_exists(cpath)
                if present == 'outside_map':
                    self.finds(
                        'texture_off_map',
                        'texture %d: %s is a path of the map and the map does not have it' % (i, cpath),
                    )
                elif present is False:
                    self.finds('texture', 'texture %d: %s is neither in the map nor in the game' % (i, cpath))
        for i, mat in enumerate(m['mats']):
            if not mat['layers']:
                self.finds('layer_texture', 'material %d has no layer' % i)
            for k, c in enumerate(mat['layers']):
                if c.get('slots') is not None:
                    for j, (st, sl) in enumerate(c['slots']):
                        if not 0 <= st < ntex:
                            self.finds('layer_texture', 'material %d layer %d slot %d: textureId %d (%d textures)' % (
                                i, k, j, st, ntex))
                        if sl >= SLOTS_1200:
                            self.finds('layer_texture', 'material %d layer %d: texture slot %d (0..%d exist)' % (
                                i, k, sl, SLOTS_1200 - 1))
                    if not c['slots']:
                        self.finds('layer_texture', 'material %d layer %d: no texture slot' % (i, k))
                elif not 0 <= c['texture'] < ntex:
                    self.finds(
                        'layer_texture', 'material %d layer %d: textureId %d (%d textures)' % (i, k, c['texture'], ntex)
                    )
                if c['txan'] != -1 and not 0 <= c['txan'] < ntxan:
                    self.finds(
                        'layer_texture',
                        'material %d layer %d: tvertexAnimId %d (%d animations)' % (i, k, c['txan'], ntxan),
                    )
                if c['filtro'] > FILTER_MAX:
                    self.finds(
                        'layer_texture',
                        'material %d layer %d: filterMode %d (0..%d exist)' % (i, k, c['filtro'], FILTER_MAX),
                    )
                fewer = [len(g['uvs']) for g in m['geos'] if g['material'] == i and c['coord'] >= len(g['uvs'])]
                if fewer:
                    self.finds(
                        'layer_texture',
                        'material %d layer %d: coordId %d and a geoset that uses it has %d UV set(s)'
                        % (i, k, c['coord'], min(fewer)),
                    )
                if prior and c['shadow'] & ~PREVIEW_LAYER_FLAGS:
                    self.finds(
                        'flag_off_list',
                        'material %d layer %d: shading flag %#x (no interface model of the game has it)'
                        % (i, k, c['shadow'] & ~PREVIEW_LAYER_FLAGS),
                    )
            if prior and mat['flags']:
                self.finds(
                    'flag_off_list',
                    'material %d: flags %#x (no interface model of the game has a material flag)' % (i, mat['flags']),
                )
                for t in c['tracks']:
                    if t['tag'] == 'KMTF' and any(v >= ntex for v in t['value_list']):
                        self.finds(
                            'layer_texture',
                            'material %d layer %d: a KMTF key names texture %d (%d textures)'
                            % (i, k, max(t['value_list']), ntex),
                        )
        seq_end = m['seqs'][0]['end_pos'] if prior and len(m['seqs']) == 1 else None
        for t in m['tracks']:
            rot = '%s %s' % (t['owner'], t['tag'])
            if t['gseq'] != -1 and not 0 <= t['gseq'] < len(m['glbs']):
                self.finds('anim_track', '%s: global sequence %d (%d exist)' % (rot, t['gseq'], len(m['glbs'])))
                continue
            if t['n'] == 0 and t['kind'] != 'event':
                self.finds('anim_track', '%s: a track with zero keys' % rot)
            qs = t['frames']
            if prior and any(qs[i] < qs[i - 1] for i in range(1, len(qs))):
                self.finds('anim_track', '%s: frames that go back' % rot)
            if prior and qs and t['gseq'] == -1 and seq_end is not None and (min(qs) < 0 or max(qs) > seq_end):
                self.finds(
                    'anim_track', '%s: keys %d..%d outside the sequence 0..%d' % (rot, min(qs), max(qs), seq_end)
                )
        nodes = m['nodes']
        ids = {}
        for n in nodes:
            ids.setdefault(n['id'], []).append(n)
        if nodes:
            rep = sorted(i for i, lst in ids.items() if len(lst) > 1)
            if rep:
                self.finds('node_tree', 'object id %d on %d nodes' % (rep[0], len(ids[rep[0]])))
            if sorted(ids) != list(range(len(ids))) or len(ids) != len(nodes):
                self.finds('node_tree', 'the object ids are not exactly 0..%d (%d nodes, ids %d..%d)' % (
                    len(nodes) - 1, len(nodes), min(ids), max(ids)))
        if (m['pivots'] or 0) != len(nodes):
            self.finds('node_tree', '%d pivot(s) for %d node(s)' % (m['pivots'] or 0, len(nodes)))
        parent = {}
        for n in nodes:
            if n['parent'] != -1 and (n['parent'] not in ids or n['parent'] == n['id']):
                self.finds(
                    'node_tree',
                    '%s "%s" (id %d): parent %d %s'
                    % (
                        n['kind'],
                        n['fname'],
                        n['id'],
                        n['parent'],
                        'is itself' if n['parent'] == n['id'] else 'does not exist',
                    ),
                )
            parent[n['id']] = n['parent']
        for i in parent:
            seen, x = set(), i
            while x != -1 and x in parent and x not in seen:
                seen.add(x)
                x = parent[x]
            if x != -1 and x in seen:
                self.finds('node_tree', 'a cycle of parents through node %d' % i)
                break
        bone_nodes = set(n['id'] for n in nodes if n['kind'] == 'BONE')
        no_flags = EFFECT_NODE_FLAGS if self.effect else PREVIEW_NODE_FLAGS
        for n in nodes:
            if prior and n['kind'] in no_flags and n['flags'] & ~no_flags[n['kind']]:
                self.finds(
                    'flag_off_list',
                    '%s "%s" (id %d): node flag %#x (no %s model of the game has it on a %s)'
                    % (
                        n['kind'],
                        n['fname'],
                        n['id'],
                        n['flags'] & ~no_flags[n['kind']],
                        'effect' if n['kind'] in ('PRE2', 'RIBB') else 'interface',
                        n['kind'],
                    ),
                )
            if n['kind'] != 'BONE':
                continue
            if n['geoset'] != -1 and not 0 <= n['geoset'] < ngeo:
                self.finds(
                    'bone_geoset',
                    'bone "%s" (id %d): geosetId %d (%d geosets)' % (n['fname'], n['id'], n['geoset'], ngeo),
                )
            if n['geoset_anim'] != -1 and not 0 <= n['geoset_anim'] < ngeoa:
                self.finds('bone_geoset', 'bone "%s" (id %d): geosetAnimId %d (%d geoset animations)' % (
                    n['fname'], n['id'], n['geoset_anim'], ngeoa))
        for i, gid in enumerate(m['geoa'] or []):
            if not 0 <= gid < ngeo:
                self.finds('geoset_index', 'geoset animation %d: geosetId %d (%d geosets)' % (i, gid, ngeo))
        visible_count = 0
        for gi, g in enumerate(m['geos']):
            nv = g['VRTX'][0]
            vs = struct.unpack_from('<%df' % (3 * nv), d, g['VRTX'][1])
            if any(invalid(v) for v in vs):
                self.finds('geometry', 'geoset %d: a vertex that is not a finite number' % gi)
            if any(_bad(v) for v in struct.unpack_from('<%df' % (3 * g['NRMS'][0]), d, g['NRMS'][1])):
                self.finds('geometry', 'geoset %d: a normal that is not a finite number' % gi)
            if any(invalid(v) for v in g['bbox']):
                self.finds('geometry', 'geoset %d: a box that is not a finite number' % gi)
            if g['NRMS'][0] not in (0, nv):
                self.finds('geoset_index', 'geoset %d: %d normals for %d vertices' % (gi, g['NRMS'][0], nv))
            types = struct.unpack_from('<%dI' % g['PTYP'][0], d, g['PTYP'][1])
            if any(t != 4 for t in types):
                self.finds(
                    'geoset_index', 'geoset %d: a face type that is not triangles (%s)' % (gi, sorted(set(types))[:3])
                )
            npv = g['PVTX'][0]
            if sum(struct.unpack_from('<%dI' % g['PCNT'][0], d, g['PCNT'][1])) != npv or g['PCNT'][0] != g['PTYP'][0]:
                self.finds(
                    'geoset_index', 'geoset %d: the face counts (PCNT) do not add up to its %d indices' % (gi, npv)
                )
            if npv % 3:
                self.finds('geoset_index', 'geoset %d: %d face indices (not a multiple of 3)' % (gi, npv))
            faces = struct.unpack_from('<%dH' % npv, d, g['PVTX'][1])
            if faces and max(faces) >= nv:
                self.finds('geoset_index', 'geoset %d: a face names vertex %d (%d vertices)' % (gi, max(faces), nv))
            if g.get('SKIN') is not None:
                ns, only_problems = g['SKIN']
                if ns != 8 * nv:
                    self.finds('geoset_index', 'geoset %d: a SKIN of %d for %d vertices (8 each)' % (gi, ns, nv))
                else:
                    skin_id = (
                        struct.unpack_from('<%dH' % ns, d, only_problems)
                        if m['version_num'] == 1800
                        else d[only_problems : only_problems + ns]
                    )
                    nmats = g['MATS'][0]
                    high = max([skin_id[i] for i in range(ns) if i % 8 < 4 and skin_id[i + 4]] or [0])
                    if high >= max(nmats, 1):
                        self.finds('geoset_index', 'geoset %d: a SKIN bone index %d (MATS has %d)' % (gi, high, nmats))
            if g.get('TANG') is not None and g['TANG'][0] != nv:
                self.finds('geoset_index', 'geoset %d: %d tangents for %d vertices' % (gi, g['TANG'][0], nv))
            if g['GNDX'][0] != nv and not (g.get('SKIN') is not None and g['GNDX'][0] == 0):
                self.finds('geoset_index', 'geoset %d: %d vertex groups for %d vertices' % (gi, g['GNDX'][0], nv))
            clusters = struct.unpack_from('<%dB' % g['GNDX'][0], d, g['GNDX'][1])
            mtgc = struct.unpack_from('<%dI' % g['MTGC'][0], d, g['MTGC'][1])
            mats = struct.unpack_from('<%dI' % g['MATS'][0], d, g['MATS'][1])
            if clusters and max(clusters) >= len(mtgc):
                self.finds('geoset_index', 'geoset %d: vertex group %d (%d groups)' % (gi, max(clusters), len(mtgc)))
            if sum(mtgc) != len(mats):
                self.finds(
                    'geoset_index',
                    'geoset %d: the groups (MTGC) add up to %d and MATS has %d' % (gi, sum(mtgc), len(mats)),
                )
            if 0 in mtgc:
                self.finds(
                    'geoset_index', 'geoset %d: group %d has no matrix (an MTGC entry of 0)' % (gi, mtgc.index(0))
                )
            if prior and g['flags']:
                self.finds(
                    'flag_off_list',
                    'geoset %d: selection flags %d (no interface model of the game has one)' % (gi, g['flags']),
                )
            outside = sorted(set(x for x in mats if x not in bone_nodes))
            if outside:
                self.finds(
                    'geoset_index',
                    'geoset %d: matrix id %d is %s'
                    % (
                        gi,
                        outside[0],
                        'a %s, not a bone' % ids[outside[0]][0]['kind'] if outside[0] in ids else 'no node',
                    ),
                )
            if not 0 <= g['material'] < nmat:
                self.finds('geoset_index', 'geoset %d: materialId %d (%d materials)' % (gi, g['material'], nmat))
            if not g['uvs']:
                self.finds('geoset_index', 'geoset %d: no UV set' % gi)
            for n, o in g['uvs']:
                if n != nv:
                    self.finds('geoset_index', 'geoset %d: a UV set of %d for %d vertices' % (gi, n, nv))
                elif any(_bad(v) for v in struct.unpack_from('<%df' % (2 * n), d, o)):
                    self.finds('geometry', 'geoset %d: a UV that is not a finite number' % gi)
            g['visible'] = bool(npv >= 3 and any(v != 0.0 for v in vs))
            visible_count += g['visible']
        if prior and not visible_count and not self.effect:
            self.finds('geometry', 'no geoset with faces and vertices away from the origin (%d geoset(s))' % ngeo)
        if self.effect:
            self.emitters(ntex, nmat)
            if not visible_count and not self.drawables:
                self.finds(
                    'effect_empty',
                    'nothing in the copy can draw: no geoset with faces and vertices away from the origin '
                    '(%d geoset(s)), no emitter or ribbon that can be seen (%d)' % (ngeo, len(m['emitters'])),
                )

    def emitters(self, ntex, nmat):
        d, m, effect = self.d, self.m, self.effect

        def keys(e, tag):
            t = e['tracks'].get(tag)
            return list(t['real_blocks'] or ()) if t is not None else []
        live_ones = 0.0
        self.drawables = 0
        cx_h, cx_w = (self.bbox[0], self.bbox[0] * self.bbox[1]) if self.bbox else (None, None)

        def outside(rot, what, field_value, cap):
            if cx_h is not None and field_value > cap * 1.001:
                self.finds(
                    'effect_off_box',
                    '%s: %s %.4g, the box of %.4g x %.4g allows %.4g' % (rot, what, field_value, cx_w, cx_h, cap),
                )

        def never(value_list):
            return not any(v > 0 for v in value_list)
        for e in m['emitters']:
            rot = '%s "%s" (id %d)' % (e['kind'], e['no']['fname'], e['no']['id'])
            if any(_bad(v) for v in e['real_blocks']):
                self.finds('emitter_number', '%s: a field that is not a finite number' % rot)
                continue
            if e['kind'] == 'PREM':
                if not e['file_path']:
                    self.finds('emitter_index', '%s: an empty path' % rot)
                continue
            if not e['line_list'] or not e['slk_columns']:
                self.finds('emitter_index', '%s: %d row(s) and %d column(s)' % (rot, e['line_list'], e['slk_columns']))
            if effect:
                for tag, t in sorted(e['tracks'].items()):
                    if tag not in EFFECT_TRACK_TAGS[e['kind'].lower()]:
                        self.finds('emitter_number', '%s: a %s track (no model of the game has one)' % (rot, tag))
                    elif t['interp'] > 1:
                        self.finds(
                            'emitter_number',
                            '%s: the %s track has tangents (interpolation %d): the copy writes them linear'
                            % (rot, tag, t['interp']),
                        )
                if not 0 < e['life_pct'] <= EFFECT_LIFE_CAP:
                    self.finds(
                        'emitter_number',
                        '%s: lifespan %g (above 0, at most %g)' % (rot, e['life_pct'], EFFECT_LIFE_CAP),
                    )
                    continue
            if e['kind'] == 'RIBB':
                if not 0 <= e['material'] < nmat:
                    self.finds('emitter_index', '%s: materialId %d (%d materials)' % (rot, e['material'], nmat))
                if effect:
                    if (
                        not 0 < e['rate'] <= EFFECT_RIBBON_RATE_CAP
                        or e['rate'] * e['life_pct'] > EFFECT_RIBBON_ALIVE_CAP + 1e-3
                    ):
                        self.finds(
                            'emitter_number',
                            '%s: emission rate %d with lifespan %g (1..%d, at most %g segments alive)'
                            % (rot, e['rate'], e['life_pct'], EFFECT_RIBBON_RATE_CAP, EFFECT_RIBBON_ALIVE_CAP),
                        )
                    acquire_range = (
                        max(abs(v) for v in [e['above_cap'], e['below_cap']] + keys(e, 'KRHA') + keys(e, 'KRHB'))
                        + 0.5 * abs(e['gravity']) * e['life_pct'] ** 2
                    )
                    if acquire_range > EFFECT_REACH_CAP:
                        self.finds(
                            'emitter_reach',
                            '%s reaches %.4g screen units from its node (at most %g): the copy is not in screen units'
                            % (rot, acquire_range, EFFECT_REACH_CAP),
                        )
                    high = max(abs(v) for v in [e['above_cap'], e['below_cap']] + keys(e, 'KRHA') + keys(e, 'KRHB'))
                    outside(rot, 'a ribbon (2 x its height) of', 2.0 * high, min(cx_h, cx_w) if cx_h else 0.0)
                    outside(
                        rot,
                        'a fall of',
                        0.5 * abs(e['gravity']) * e['life_pct'] ** 2,
                        EFFECT_FLIGHT * cx_h if cx_h else 0.0,
                    )
                    kept_why = (
                        'a ribbon of %.2g (under a pixel)' % (2.0 * high)
                        if 2.0 * high < EFFECT_PIXEL_MIN
                        else 'alpha 0'
                        if never(keys(e, 'KRAL') if 'KRAL' in e['tracks'] else [e['alfa']])
                        else 'a visibility track never on'
                        if 'KRVS' in e['tracks'] and never(keys(e, 'KRVS'))
                        else ''
                    )
                    if kept_why:
                        self.finds('effect_empty', '%s can never be seen: %s' % (rot, kept_why))
                    else:
                        self.drawables += 1
                continue
            if e['replaceable_id']:
                if effect:
                    self.finds(
                        'emitter_index',
                        '%s: replaceable id %d left (a frame does not resolve it)' % (rot, e['replaceable_id']),
                    )
            elif not 0 <= e['texture'] < ntex:
                self.finds('emitter_index', '%s: textureId %d (%d textures)' % (rot, e['texture'], ntex))
            if e['tail'] > 2:
                self.finds('emitter_index', '%s: head/tail mode %d (0..2 exist)' % (rot, e['tail']))
            if e['filtro'] not in PRE2_FILTERS:
                self.finds(
                    'emitter_index',
                    '%s: filter mode %d (the game\'s models have %s)' % (rot, e['filtro'], PRE2_FILTERS),
                )
            if not effect:
                continue
            rates = [e['rate']] + keys(e, 'KP2E')
            if (
                min(rates) < 0
                or max(rates) > EFFECT_RATE_CAP * 1.0001
                or max(rates) * e['life_pct'] > EFFECT_ALIVE_CAP * 1.0001
            ):
                self.finds(
                    'emitter_number',
                    '%s: emission rate %g..%g with lifespan %g (0..%g, at most %g particles alive)'
                    % (rot, min(rates), max(rates), e['life_pct'], EFFECT_RATE_CAP, EFFECT_ALIVE_CAP),
                )
            live_ones += max(rates) * e['life_pct']
            if not any(e['segment_scales']):
                self.finds('emitter_number', '%s: every segment scaling is 0' % rot)
            if max(abs(v) for v in [e['latitude']] + keys(e, 'KP2L')) > 360.0:
                self.finds('emitter_number', '%s: a latitude past 360 degrees' % rot)
            v = max(abs(x) for x in [e['speed']] + keys(e, 'KP2S')) * (1.0 + abs(e['variation']))
            acquire_range = (
                0.5
                * (
                    max(abs(x) for x in [e['length']] + keys(e, 'KP2N')) ** 2
                    + max(abs(x) for x in [e['map_width']] + keys(e, 'KP2W')) ** 2
                )
                ** 0.5
                + v * e['life_pct']
                + (abs(e['tail_length']) * v if e['tail'] else 0.0)
                + 0.5 * abs(e['gravity']) * e['life_pct'] ** 2
                + max(abs(x) for x in e['segment_scales']) * 2.0**0.5
            )
            if acquire_range > EFFECT_REACH_CAP:
                self.finds(
                    'emitter_reach',
                    '%s reaches %.4g screen units from its node (at most %g): the copy is not in screen units'
                    % (rot, acquire_range, EFFECT_REACH_CAP),
                )
            quad = 2.0 * max(abs(x) for x in e['segment_scales']) * (2.0 ** 0.5 if e['no']['flags'] & 0x100000 else 1.0)
            outside(rot, 'a particle quad of', quad, min(cx_h, cx_w) if cx_h else 0.0)
            outside(
                rot,
                'a flight (speed x lifespan + tail + fall) of',
                v * e['life_pct']
                + (abs(e['tail_length']) * v if e['tail'] else 0.0)
                + 0.5 * abs(e['gravity']) * e['life_pct'] ** 2,
                EFFECT_FLIGHT * cx_h if cx_h else 0.0,
            )
            kept_why = (
                'the three segment alphas 0'
                if not any(e['segment_alphas'])
                else 'a particle quad of %.2g (under a pixel)' % (2.0 * max(abs(x) for x in e['segment_scales']))
                if 2.0 * max(abs(x) for x in e['segment_scales']) < EFFECT_PIXEL_MIN
                else 'the emission rate never leaves 0'
                if never(keys(e, 'KP2E') if 'KP2E' in e['tracks'] else [e['rate']])
                else 'a visibility track never on'
                if 'KP2V' in e['tracks'] and never(keys(e, 'KP2V'))
                else ''
            )
            if kept_why:
                self.finds('effect_empty', '%s can never be seen: %s' % (rot, kept_why))
            else:
                self.drawables += 1
        if effect and live_ones > EFFECT_FILE_ALIVE_CAP:
            self.finds(
                'emitter_number',
                'the emitters of the file keep %.0f particles alive (at most %g)' % (live_ones, EFFECT_FILE_ALIVE_CAP),
            )
        if effect and cx_h is not None and len(m['seqs']) == 1 and not any(_absurd(v) for v in m['seqs'][0]['bbox']):
            cq = m['seqs'][0]['bbox']
            outside('the extent written in the sequence', 'a width of', cq[4] - cq[1], cx_w)
            outside('the extent written in the sequence', 'a height of', cq[5] - cq[2], cx_h)
        if effect:
            farthest = max([abs(v) for v in m['pivots_xyz']] or [0.0])
            if farthest > EFFECT_REACH_CAP:
                self.finds(
                    'emitter_reach',
                    'a pivot %.4g screen units from the origin (at most %g): the copy is not in screen units'
                    % (farthest, EFFECT_REACH_CAP),
                )
            for gi, g in enumerate(m['geos']):
                vs = struct.unpack_from('<%df' % (3 * g['VRTX'][0]), d, g['VRTX'][1])
                if vs and max(abs(v) for v in vs) > EFFECT_REACH_CAP:
                    self.finds(
                        'emitter_reach',
                        'geoset %d: a vertex %.4g screen units from the origin (at most %g): the copy is not in screen units'
                        % (gi, max(abs(v) for v in vs), EFFECT_REACH_CAP),
                    )
                    break


def read_data(data, prior=False, texture_exists=None, kind='unit', bbox=None):
    if kind not in ('unit', 'effect'):
        raise ValueError('kind %r: unit or effect' % (kind,))
    r = _Reader(data, prior, effect=kind == 'effect', bbox=bbox)
    try:
        r.read_data()
        r.indices(texture_exists)
    except _Stop as e:
        r.matches.append((e.rule_id, e.body_text))
    except (struct.error, IndexError, ValueError, UnicodeError) as e:
        r.matches.append(('file_not_closed', '%s: %s' % (type(e).__name__, e)))
    r.m['matches'] = r.matches
    return r.m


def verify(data, prior=False, texture_exists=None, kind='unit', bbox=None):
    return read_data(data, prior=prior, texture_exists=texture_exists, kind=kind, bbox=bbox)['matches']


def signature(data):
    m = read_data(data)
    if any(r == 'file_not_closed' for r, _t in m['matches']):
        raise ValueError('the strict read does not close: %s' % (m['matches'][0][1],))
    s = set('chunk:' + c for c in m['chunks'])
    s.update('no:' + n['kind'] for n in m['nodes'])
    for n in m['nodes']:
        s.update('no_flag:%s:%#x' % (n['kind'], 1 << b) for b in range(32) if n['flags'] >> b & 1)
    s.update('geoset_flags:%d' % g['flags'] for g in m['geos'])
    for mat in m['mats']:
        s.update('material_flag:%#x' % (1 << b) for b in range(32) if mat['flags'] >> b & 1)
        for c in mat['layers']:
            s.add('filtro:%d' % c['filtro'])
            s.update('camada_flag:%#x' % (1 << b) for b in range(32) if c['shadow'] >> b & 1)
    for t in m['tracks']:
        s.add('trilha:%s:%s' % (t['kind'], t['tag']))
        s.add('interp:%d' % t['interp'])
        s.add('trilha_global' if t['gseq'] != -1 else 'trilha_da_sequencia')
    for e in m['emitters']:
        if e['kind'] == 'PRE2':
            s.update(('pre2_filtro:%d' % e['filtro'], 'pre2_cauda:%d' % e['tail'], 'pre2_jato:%d' % e['squirt']))
    return s
