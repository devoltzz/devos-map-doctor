# Finds and fixes inflated record counters in the files only the World Editor reads.
import os
import re
import struct



DOES_NOT_FIT = 'does_not_fit'
SHORT_READ = 'short_read'
EMPTY = 'empty'
ODD_VERSION = 'odd_version'

FILES = ('war3map.w3r', 'war3map.w3c', 'war3map.w3s', 'war3mapUnits.doo', 'war3map.wtg', 'war3map.wct',
         'war3map.imp', 'war3map.mmp')
REPORTED_ONLY = ('war3map.doo', 'war3map.w3e', 'war3map.w3i')
NO_REWRITE = ('war3map.wtg', 'war3mapUnits.doo')


class End(Exception):
    pass


class FormatError(Exception):
    pass


_I32 = struct.Struct('<i').unpack_from
_U32 = struct.Struct('<I').unpack_from
_F32 = struct.Struct('<f').unpack_from


class Reader(object):
    __slots__ = ('b', 'o')

    def __init__(self, b, o=0):
        self.b, self.o = b, o

    def remaining(self):
        return len(self.b) - self.o

    def _require(self, n):
        if n < 0:
            raise End('negative length (%d)' % n)
        if self.remaining() < n:
            raise End('%d B missing' % (n - self.remaining()))

    def i32(self):
        o = self.o
        if len(self.b) - o < 4:
            self._require(4)
        v = _I32(self.b, o)[0]
        self.o = o + 4
        return v

    def u32(self):
        o = self.o
        if len(self.b) - o < 4:
            self._require(4)
        v = _U32(self.b, o)[0]
        self.o = o + 4
        return v

    def f32(self):
        o = self.o
        if len(self.b) - o < 4:
            self._require(4)
        v = _F32(self.b, o)[0]
        self.o = o + 4
        return v

    def f32s(self, n):
        o = self.o
        if len(self.b) - o >= 4 * n:
            v = list(struct.unpack_from('<%df' % n, self.b, o))
            self.o = o + 4 * n
            return v
        return [self.f32() for _ in range(n)]

    def bs(self, n):
        o = self.o
        if n < 0 or len(self.b) - o < n:
            self._require(n)
        v = self.b[o:o + n]
        self.o = o + n
        return v

    def s(self, cap=4096):
        e = self.b.find(b'\x00', self.o)
        if e < 0 or e - self.o > cap:
            raise End('string without NUL (or longer than %d B)' % cap)
        v = self.b[self.o:e]
        self.o = e + 1
        return v


def ascii_mark(v):
    b = struct.pack('<I', v & 0xFFFFFFFF)
    return b.decode('ascii') if all(32 <= c < 127 for c in b) else None


def _res(regs, declared, r, minimum, header, count_pos, **extra):
    d = {
        'regs': regs,
        'declared': declared,
        'remaining': r.remaining(),
        'end_pos': r.o,
        'minimum': minimum,
        'header': header,
        'count_pos': count_pos,
        'available': len(r.b) - header,
    }
    d.update(extra)
    return d


def min_w3r(v):
    n = 16 + 1
    n += 4 if v >= 1 else 0
    n += 4 if v >= 3 else 0
    n += 1 if v >= 4 else 0
    n += 4 if v >= 5 else 0
    n += 8 if v >= 7 else 0
    return n


def read_region(r, v):
    reg = {}
    if v >= 2:
        reg['rect'] = r.f32s(4)
    else:
        reg['rect'] = [float(r.i32()) for _ in range(4)]
    reg['fname'] = r.s()
    if v >= 1:
        reg['creation'] = r.i32()
    if v >= 3:
        reg['weather'] = r.bs(4)
    if v >= 4:
        reg['sound'] = r.s()
    if v >= 5:
        reg['color'] = r.bs(4)
    if v >= 7:
        r.i32()
        r.i32()
    return reg


def read_w3r(b):
    r = Reader(b, 8)
    v, n = struct.unpack_from('<II', b, 0)
    regs = []
    for _ in range(min(n, 1 << 20)):
        try:
            regs.append(read_region(r, v))
        except End:
            break
    return _res(regs, n, r, min_w3r(v), 8, 4, version_num=v)


RX_BLOCKER = re.compile(r'AddCameraBlocker(?<!\wAddCameraBlocker)\s*\(\s*(\w+)\s*\)')


def write_w3r(regions, v=None):
    if v is None:
        v = 7 if any(x.get('block_reason') for x in regions) else 5
    out = [struct.pack('<ii', v, len(regions))]
    for x in regions:
        out.append(struct.pack('<4f', *[float(c) for c in x['rect']]))
        fname = x.get('fname') or ''
        out.append((fname.encode('utf-8', 'replace') if isinstance(fname, str) else fname) + b'\x00')
        out.append(struct.pack('<i', int(x.get('creation', 0))))
        out.append(x.get('weather') or b'\x00' * 4)
        sound = x.get('sound') or b''
        out.append((sound.encode('utf-8', 'replace') if isinstance(sound, str) else sound) + b'\x00')
        out.append(x.get('color') or bytes((0xFF, 0x80, 0x80, 0xFF)))
        if v >= 7:
            out.append(struct.pack('<ii', *((1, 1) if x.get('block_reason') else (0, 0))))
    return b''.join(out)


def w3r_without_outside_sounds(b, b_w3s):
    d = read_w3r(b)
    if d.get('version_num') != 5 or d['remaining'] != 0:
        return b, []
    sounds = set()
    if b_w3s:
        try:
            from doctor.triggers import editor_render
            sounds = set(s['name'] for s in editor_render.read_w3s(b_w3s)[1])
        except Exception:
            sounds = set()
    removed = [r['sound'].decode('latin-1') for r in d['regs'] if r.get('sound') and r['sound'] not in sounds]
    if not removed:
        return b, []
    for r in d['regs']:
        if r.get('sound') and r['sound'] not in sounds:
            r['sound'] = b''
    return write_w3r(d['regs'], 5), removed


def min_w3c(v, new_ones=True, dof=None):
    if dof is None:
        return min(min_w3c(v, new_ones, True), min_w3c(v, new_ones, False))
    n = 10 * 4 + 1
    n += 12 if new_ones else 0
    n += (12 + 4) if (dof and v >= 3) else 0
    return n


def read_camera(r, v, new_ones, dof=True):
    k = 10 + (3 if new_ones else 0) + (3 if (dof and v >= 3) else 0)
    if r.remaining() >= 4 * k:
        f = r.f32s(k)
        cpath = {'tgt': f[0:2], 'z': f[2], 'rotation': f[3], 'angle': f[4], 'target_distance': f[5], 'roll': f[6],
                 'fov': f[7], 'far': f[8], 'near': f[9]}
        if new_ones:
            cpath['local'] = f[10:13]
        if dof and v >= 3:
            cpath['dof'] = f[k - 3:k]
    else:
        cpath = {'tgt': [r.f32() for _ in range(2)], 'z': r.f32(), 'rotation': r.f32(), 'angle': r.f32(),
                 'target_distance': r.f32(), 'roll': r.f32(), 'fov': r.f32(), 'far': r.f32(), 'near': r.f32()}
        if new_ones:
            cpath['local'] = [r.f32() for _ in range(3)]
        if dof and v >= 3:
            cpath['dof'] = [r.f32() for _ in range(3)]
    cpath['fname'] = r.s()
    if dof and v >= 3:
        cpath['kind'] = r.i32()
    return cpath


def read_w3c(b):
    v, n = struct.unpack_from('<II', b, 0)
    best = None
    for new_ones in (False, True):
        for dof in (False, True):
            if dof and v < 3:
                continue
            r = Reader(b, 8)
            regs = []
            for _ in range(min(n, 1 << 20)):
                try:
                    regs.append(read_camera(r, v, new_ones, dof))
                except End:
                    break
            cand = _res(regs, n, r, min_w3c(v, new_ones, dof), 8, 4, version_num=v, layout=(new_ones, dof))
            if r.remaining() == 0 and len(regs) == n:
                return cand
            if best is None or (0 <= cand['remaining'] < best['remaining']):
                best = cand
    return best


def write_w3c(cameras, version_num=0, new_ones=False, dof=False):
    out = [struct.pack('<ii', version_num, len(cameras))]
    for c in cameras:
        out.append(struct.pack('<10f', c['tgt'][0], c['tgt'][1], c.get('z', 0.0), c.get('rotation', 0.0),
                               c.get('angle', 0.0), c.get('target_distance', 0.0), c.get('roll', 0.0),
                               c.get('fov', 0.0), c.get('far', 0.0), c.get('near', 100.0)))
        if new_ones:
            out.append(struct.pack('<3f', *(c.get('local') or [0.0, 0.0, 0.0])))
        if dof and version_num >= 3:
            out.append(struct.pack('<3f', *(c.get('dof') or [0.0, 0.0, 0.0])))
        fname = c.get('fname') or b''
        out.append((fname.encode('utf-8', 'replace') if isinstance(fname, str) else fname) + b'\x00')
        if dof and version_num >= 3:
            out.append(struct.pack('<i', int(c.get('kind', 0))))
    return b''.join(out)


def _min_sound(v):
    n = 3 + 17 * 4
    n += (8 + 11) if v > 1 else 0
    n += 5 if v > 2 else 0
    return n


SOUND_CAP = 1 << 20


def read_sound(r, v):
    sound = {'fname': r.s(SOUND_CAP), 'file_path': r.s(SOUND_CAP), 'eax': r.s(SOUND_CAP), 'flags': r.i32()}
    for _c in range(3):
        r.i32()
    r.f32()
    r.f32()
    r.i32()
    r.i32()
    for _c in range(3):
        r.f32()
    for _c in range(2):
        r.f32()
    r.i32()
    for _c in range(3):
        r.f32()
    if v > 1:
        r.s(SOUND_CAP)
        r.s(SOUND_CAP)
        r.s(SOUND_CAP)
        r.i32()
        r.s(SOUND_CAP)
        r.i32()
        r.s(SOUND_CAP)
        r.bs(3)
        r.s(SOUND_CAP)
        r.s(SOUND_CAP)
        r.s(SOUND_CAP)
        r.s(SOUND_CAP)
    if v > 2:
        r.bs(1)
        r.i32()
    return sound


def read_w3s_records(b):
    r = Reader(b, 8)
    v, n = struct.unpack_from('<II', b, 0)
    sounds = []
    for _ in range(min(n, 1 << 20)):
        try:
            sounds.append(read_sound(r, v))
        except End:
            break
    return _res(sounds, n, r, _min_sound(v), 8, 4, version_num=v)


RX_SOUND_CREATE = re.compile(r'(?:\bset\s+)?\b(gg_snd_\w+)\s*=\s*CreateSound\s*\(')
RX_SOUND_MUSIC = re.compile(r'(?:\bset\s+)?\b(gg_snd_\w+)\s*=\s*("(?:[^"\\]|\\.)*")')
RX_SOUND_CALL = re.compile(r'\b(Set\w+|RegisterStackedSound)\s*\(\s*(gg_snd_\w+)\s*,')
SOUND_UNSET = 4294967296.0


def _jass_args(body_text, begin):
    args, cur, max_depth, i = [], [], 0, begin + 1
    while i < len(body_text):
        c = body_text[i]
        if c == '"':
            j = i + 1
            while j < len(body_text) and body_text[j] != '"':
                j += 2 if body_text[j] == '\\' else 1
            cur.append(body_text[i:j + 1])
            i = j + 1
            continue
        if c == '(':
            max_depth += 1
        elif c == ')':
            if max_depth == 0:
                args.append(''.join(cur).strip())
                return args, i + 1
            max_depth -= 1
        elif c == ',' and max_depth == 0:
            args.append(''.join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    return None, len(body_text)


def _jass_string(t):
    t = t.strip()
    if len(t) < 2 or t[0] != '"' or t[-1] != '"':
        raise ValueError(t)
    out, i, s = [], 0, t[1:-1]
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', 't': '\t', 'r': '\r'}.get(s[i + 1], s[i + 1]))
            i += 2
            continue
        out.append(s[i])
        i += 1
    try:
        return ''.join(out).encode('latin-1')
    except UnicodeEncodeError:
        return ''.join(out).encode('utf-8', 'surrogateescape')


def _empty_sound(fname, file_path, music=False):
    d = SOUND_UNSET
    return {'name': fname, 'path': file_path, 'eax': b'DefaultEAXON', 'flags': 8 if music else 0, 'fade_in': 10,
            'fade_out': 10, 'volume': -1, 'pitch': d, 'pitch_variance': d, 'priority': 8, 'channel': -1,
            'min_distance': d, 'max_distance': d, 'cutoff': d, 'cone_inside': d, 'cone_outside': d,
            'cone_outside_volume': -1, 'cone_x': d, 'cone_y': d, 'cone_z': d, 'name2': fname, 'label': b'',
            'path2': file_path, 'text_key': -1, 'text': b'', 'speaker_key': -1, 'speaker': b'', 'facial_flag': 0,
            'facial_unit': b'', 'facial_label': b'', 'facial_group': b'', 'facial_path': b'', 'v3_flag': 0}


def sounds_of_script(body_text):
    if not body_text:
        return []
    body_text = flat_literals(body_text)
    bodies = _bodies_by_name(body_text)
    body = bodies.get('InitSounds') or ''
    sounds, order, where = {}, [], {}
    for m in RX_SOUND_CREATE.finditer(body):
        args, _stop = _jass_args(body, body.index('(', m.end() - 1))
        if not args or len(args) != 7 or m.group(1) in sounds:
            continue
        try:
            s = _empty_sound(m.group(1).encode('latin-1'), _jass_string(args[0]))
            s['flags'] = sum(b for b, a in ((1, args[1]), (2, args[2]), (4, args[3])) if a.strip() == 'true')
            s['fade_in'], s['fade_out'] = int(_num(args[4])), int(_num(args[5]))
            s['eax'] = _jass_string(args[6])
        except ValueError:
            continue
        sounds[m.group(1)] = s
        order.append(m.group(1))
        where[m.group(1)] = m.start()
    for m in RX_SOUND_MUSIC.finditer(body):
        if m.group(1) not in sounds:
            try:
                sounds[m.group(1)] = _empty_sound(m.group(1).encode('latin-1'), _jass_string(m.group(2)), music=True)
            except ValueError:
                continue
            order.append(m.group(1))
            where[m.group(1)] = m.start()
    order.sort(key=where.get)
    for m in RX_SOUND_CALL.finditer(body):
        s = sounds.get(m.group(2))
        if s is None:
            continue
        args, _stop = _jass_args(body, body.index('(', m.start()))
        if not args:
            continue
        args = args[1:]
        try:
            _sound_field(s, m.group(1), args)
        except (ValueError, IndexError):
            continue
    return [sounds[n] for n in order]


def _sound_field(s, function, args):
    if function == 'SetSoundParamsFromLabel':
        s['label'] = _jass_string(args[0])
    elif function == 'SetSoundFacialAnimationLabel':
        s['facial_label'] = _jass_string(args[0])
    elif function == 'SetSoundFacialAnimationGroupLabel':
        s['facial_group'] = _jass_string(args[0])
    elif function == 'SetSoundFacialAnimationSetFilepath':
        s['facial_path'] = _jass_string(args[0])
    elif function in ('SetDialogueSpeakerNameKey', 'SetDialogueTextKey'):
        m = re.match(r'TRIGSTR_(\d+)$', _jass_string(args[0]).decode('latin-1'))
        if m:
            s['speaker_key' if 'Speaker' in function else 'text_key'] = int(m.group(1))
    elif function == 'SetSoundChannel':
        s['channel'] = int(_num(args[0]))
    elif function == 'SetSoundVolume':
        s['volume'] = int(_num(args[0]))
    elif function == 'SetSoundPitch':
        s['pitch'] = _num(args[0])
    elif function == 'SetSoundDistances':
        s['min_distance'], s['max_distance'] = _num(args[0]), _num(args[1])
    elif function == 'SetSoundDistanceCutoff':
        s['cutoff'] = _num(args[0])
    elif function == 'SetSoundConeAngles':
        s['cone_inside'], s['cone_outside'], s['cone_outside_volume'] = _num(args[0]), _num(args[1]), int(
            _num(args[2]))
    elif function == 'SetSoundConeOrientation':
        s['cone_x'], s['cone_y'], s['cone_z'] = _num(args[0]), _num(args[1]), _num(args[2])


def write_w3s_file(sounds, version_num=3):
    from doctor.triggers import editor_render
    return editor_render.write_w3s(version_num, sounds)


def read_imp(b):
    r = Reader(b, 8)
    v, n = struct.unpack_from('<II', b, 0)
    item_entries = []
    for _ in range(min(n, 1 << 20)):
        try:
            item_entries.append({'kind': r.bs(1)[0], 'file_path': r.s()})
        except End:
            break
    return _res(item_entries, n, r, 2, 8, 4, version_num=v)


def read_mmp(b):
    r = Reader(b, 8)
    v, n = struct.unpack_from('<II', b, 0)
    icons = []
    for _ in range(min(n, 1 << 20)):
        try:
            icons.append({'kind': r.i32(), 'x': r.i32(), 'y': r.i32(), 'color': r.bs(4)})
        except End:
            break
    return _res(icons, n, r, 16, 8, 4, version_num=v)


def read_wct(b):
    if len(b) < 4:
        raise FormatError('too short')
    r = Reader(b, 0)
    ver = r.u32()
    if ver == 0:
        declared = r.i32()
        header, count_pos = 8, 4
    elif ver == 1:
        r.s()
        sz = r.i32()
        if sz:
            r.bs(sz)
        declared = r.i32()
        header, count_pos = r.o, r.o - 4
    elif ver & 0x80000000:
        if ver not in (0x80000001, 0x80000004):
            raise FormatError('unknown subversion 0x%08X' % ver)
        if r.u32() != 1:
            raise FormatError('subversion without version 1')
        r.s()
        sz = r.i32()
        if sz:
            r.bs(sz)
        header, count_pos = r.o, None
        trigger_list = []
        while r.remaining() > 0 and len(trigger_list) < 1 << 20:
            t = r.i32()
            if t:
                r.bs(t)
            trigger_list.append(t)
        return _res(trigger_list, len(trigger_list), r, 4, header, count_pos, version_num=1, subversion=ver)
    else:
        raise FormatError('unknown version %d' % ver)
    trigger_list = []
    for _ in range(min(declared, 1 << 20)):
        try:
            t = r.i32()
            if t:
                r.bs(t)
        except End:
            break
        trigger_list.append(t)
    return _res(trigger_list, declared, r, 4, header, count_pos, version_num=ver)


def read_wtg(b):
    if b[:4] != b'WTG!':
        raise FormatError('missing WTG!')
    r = Reader(b, 4)
    ver = r.u32()
    if ver & 0x80000000:
        if ver not in (0x80000001, 0x80000004):
            raise FormatError('unknown new format 0x%08X' % ver)
        ver = r.u32()
        for _c in range(4):
            r.u32()
        minimum = 17
    elif ver in (3, 4, 6, 7):
        minimum = 9
    else:
        raise FormatError('unknown version %d' % ver)
    n = r.u32()
    return _res([], n, r, minimum, r.o, r.o - 4, version_num=ver, no_records=True)


UNITS_LAYOUTS = ((7, 9), (8, 9), (8, 11), (12, 9), (12, 11), (13, 9), (13, 11))


def units_layout_flags(ver, sub):
    if (ver, sub) not in UNITS_LAYOUTS:
        raise FormatError('unknown version %d/%d' % (ver, sub))
    return sub >= 11, ver >= 12


def _units_minimum(ver, sub, skin):
    if (ver, sub) == (7, 9):
        return 91
    if (ver, sub) not in UNITS_LAYOUTS or (ver, sub) == (8, 11):
        return 115 if skin else 111
    modern, cluster = units_layout_flags(ver, sub)
    return 91 + (4 if skin else 0) + (16 if modern else 0) + (16 if cluster else 0)


def read_units_record(b, p, ver, sub, skin=False):
    modern, cluster = units_layout_flags(ver, sub)
    if (ver, sub) == (7, 9):
        skin = False
    o = p + 36 + (4 if skin else 0) + (4 if cluster else 0)
    if o + 7 > len(b):
        raise End('ended in the record header (byte %d)' % p)
    d = {'p': p, 'ident': b[p:p + 4], 'skin': skin, 'modern': modern, 'flags': b[o],
         'owner': struct.unpack_from('<h', b, o + 1)[0]}
    d['variation'] = struct.unpack_from('<i', b, p + 4)[0]
    d['xyz'] = struct.unpack_from('<3f', b, p + 8)
    d['angle'] = struct.unpack_from('<f', b, p + 20)[0]
    d['skin_id'] = b[p + 36:p + 40] if skin else None
    d['id_positions'] = [(p, 'kind')] + ([(p + 36, 'skin')] if skin else [])
    d['cluster'] = struct.unpack_from('<i', b, o - 4)[0] if cluster else None
    d['uprooted'] = struct.unpack_from('<i', b, o + 3)[0]
    o += 7
    if o + 8 > len(b):
        raise End('ended before the hp (byte %d)' % p)
    d['hp'], d['mana'] = struct.unpack_from('<2i', b, o)
    o += 8
    d['itp'] = -1
    if modern:
        d['itp'] = struct.unpack_from('<i', b, o)[0] if o + 4 <= len(b) else -1
        o += 4
    if o + 4 > len(b):
        raise End('ended before the item sets (byte %d)' % p)
    d['item_sets'] = struct.unpack_from('<i', b, o)[0]
    if not 0 <= d['item_sets'] <= 32:
        raise End('item sets %d' % d['item_sets'])
    o += 4
    item_entries, d['set_items'] = 0, []
    for _k in range(d['item_sets']):
        if o + 4 > len(b):
            raise End('ended in an item set (byte %d)' % p)
        k = struct.unpack_from('<i', b, o)[0]
        if not 0 <= k <= 64:
            raise End('set with %d items' % k)
        if o + 4 + 8 * k > len(b):
            raise End('ended in an item set (byte %d)' % p)
        d['set_items'].append([(b[o + 4 + 8 * j:o + 8 + 8 * j], struct.unpack_from('<i', b, o + 8 + 8 * j)[0])
                               for j in range(k)])
        d['id_positions'].extend((o + 4 + 8 * j, 'dropped item') for j in range(k))
        item_entries += k
        o += 4 + 8 * k
    d['item_entries'] = item_entries
    if o + 12 > len(b):
        raise End('ended before the gold (byte %d)' % p)
    d['gold'] = struct.unpack_from('<i', b, o)[0]
    d['acq'] = struct.unpack_from('<f', b, o + 4)[0]
    d['level'] = struct.unpack_from('<i', b, o + 8)[0]
    o += 12
    d['hero_attributes'] = None
    if modern:
        d['hero_attributes'] = struct.unpack_from('<3i', b, o) if o + 12 <= len(b) else None
        o += 12
    if o + 4 > len(b):
        raise End('ended before the inventory (byte %d)' % p)
    d['inv'] = struct.unpack_from('<i', b, o)[0]
    if not 0 <= d['inv'] <= 64:
        raise End('inventory with %d items' % d['inv'])
    if o + 4 + 8 * d['inv'] > len(b):
        raise End('ended before the abilities (byte %d)' % p)
    d['inventory'] = [(struct.unpack_from('<i', b, o + 4 + 8 * j)[0], b[o + 8 + 8 * j:o + 12 + 8 * j])
                      for j in range(d['inv'])]
    d['id_positions'].extend((o + 8 + 8 * j, 'inventory') for j in range(d['inv']))
    o += 4 + 8 * d['inv']
    if o + 4 > len(b):
        raise End('ended before the abilities (byte %d)' % p)
    d['habs'] = struct.unpack_from('<i', b, o)[0]
    if not 0 <= d['habs'] <= 64:
        raise End('unit with %d abilities' % d['habs'])
    if o + 4 + 12 * d['habs'] > len(b):
        raise End('ended before is_random (byte %d)' % p)
    d['abilities'] = [(b[o + 4 + 12 * j:o + 8 + 12 * j],) + struct.unpack_from('<2i', b, o + 8 + 12 * j)
                      for j in range(d['habs'])]
    d['id_positions'].extend((o + 4 + 12 * j, 'ability') for j in range(d['habs']))
    o += 4 + 12 * d['habs']
    if o + 4 > len(b):
        raise End('ended before is_random (byte %d)' % p)
    d['rnd'] = struct.unpack_from('<i', b, o)[0]
    o += 4
    d['block_entry'] = None
    if d['rnd'] == 0:
        if o + 4 > len(b):
            raise End('ended in the random table (byte %d)' % p)
        d['block_entry'] = (int.from_bytes(b[o:o + 3], 'little'), b[o + 3])
        o += 4
    elif d['rnd'] == 1:
        if o + 8 > len(b):
            raise End('ended in the random table (byte %d)' % p)
        d['block_entry'] = struct.unpack_from('<2i', b, o)
        o += 8
    elif d['rnd'] == 2:
        if o + 4 > len(b):
            raise End('ended in the random table (byte %d)' % p)
        k = struct.unpack_from('<i', b, o)[0]
        if not 0 <= k <= 256:
            raise End('random table of %d' % k)
        if o + 4 + 8 * k > len(b):
            raise End('ended in the random table (byte %d)' % p)
        d['block_entry'] = [(b[o + 4 + 8 * j:o + 8 + 8 * j], struct.unpack_from('<i', b, o + 8 + 8 * j)[0])
                            for j in range(k)]
        d['id_positions'].extend((o + 4 + 8 * j, 'random_creep') for j in range(k))
        o += 4 + 8 * k
    elif d['rnd'] != -1:
        raise End('is_random %d' % d['rnd'])
    if o + 12 > len(b):
        raise End('ended before the end of the record (byte %d)' % p)
    d['color'], d['waygate'], d['creation'] = struct.unpack_from('<3i', b, o)
    o += 12
    d['roll_angle'] = d['pitch'] = None
    d['lights'] = 0
    if cluster:
        if o + 12 > len(b):
            raise End('ended before the end of the record (byte %d)' % p)
        d['roll_angle'], d['pitch'], d['lights'] = struct.unpack_from('<ffi', b, o)
        if not 0 <= d['lights'] <= 64:
            raise End('record with %d lights' % d['lights'])
        o += 12 + 36 * d['lights']
        if o > len(b):
            raise End('ended before the end of the record (byte %d)' % p)
    d['sz'] = o - p
    return d


def read_units_doo(b):
    if b[:4] != b'W3do':
        raise FormatError('missing W3do')
    ver, sub = struct.unpack_from('<ii', b, 4)
    n = struct.unpack_from('<I', b, 12)[0]
    if (ver, sub) == (7, 9):
        skins = (False,)
    elif (ver, sub) == (8, 11):
        skins = (False, True)
    else:
        skins = (True, False)
    best = None
    for skin in skins:
        regs, o, err = [], 16, None
        for _i in range(n):
            try:
                d = read_units_record(b, o, ver, sub, skin)
            except (End, struct.error) as e:
                err = e
                break
            regs.append(d)
            o += d['sz']
        on_close = err is None and o == len(b)
        if on_close:
            return _res(
                regs,
                n,
                Reader(b, o),
                _units_minimum(ver, sub, skin),
                16,
                12,
                version_num=(ver, sub),
                on_close=True,
                layout='%d/%d%s' % (ver, sub, '+skin' if skin else ''),
                skin=skin,
            )
        if best is None or len(regs) > len(best[0]):
            best = (regs, o, skin)
    if (ver, sub) == (8, 9) and _units_from_doctor_12(b):
        raise FormatError('the 8/9 the doctor 1.2 wrote (item counts of -1)')
    regs, o, skin = best
    return _res(regs, n, Reader(b, o), _units_minimum(ver, sub, skin), 16, 12, version_num=(ver, sub), on_close=False,
                layout='%d/%d%s' % (ver, sub, '+skin' if skin else ''), skin=skin)


def units_layout(b, w3i_version=None, game_132=None):
    file_ = None
    if b and len(b) >= 16 and b[:4] == b'W3do':
        file_ = struct.unpack_from('<ii', b, 4)
    if file_ in ((8, 9), (12, 9), (12, 11), (13, 9), (13, 11)):
        try:
            d = read_units_doo(b)
        except (FormatError, End, struct.error):
            d = None
        if d is not None and d.get('on_close'):
            return file_[0], file_[1], bool(d.get('skin'))
        if file_ != (8, 9):
            return file_[0], file_[1], True
    if _is_132(game_132, w3i_version):
        if file_ == (8, 11):
            try:
                return 8, 11, bool(read_units_doo(b).get('skin'))
            except (FormatError, End, struct.error):
                pass
        return 8, 11, True
    if file_ == (7, 9):
        return 7, 9, False
    if file_ == (8, 11):
        try:
            return 8, 11, bool(read_units_doo(b).get('skin'))
        except (FormatError, End, struct.error):
            return 8, 11, _is_132(game_132, w3i_version)
    if w3i_version and w3i_version <= 25:
        return 7, 9, False
    return 8, 11, _is_132(game_132, w3i_version)


def _is_132(game_132, w3i_version):
    if game_132 is not None:
        return bool(game_132)
    return bool(w3i_version and w3i_version >= 31)


def player_count(w3i_version=None):
    return 24 if (w3i_version or 0) >= 31 else 12


_READERS = {'war3map.w3r': read_w3r, 'war3map.w3c': read_w3c, 'war3map.w3s': read_w3s_records, 'war3map.imp': read_imp,
            'war3map.mmp': read_mmp, 'war3map.wct': read_wct, 'war3map.wtg': read_wtg,
            'war3mapUnits.doo': read_units_doo}


def _units_from_doctor_12(b):
    if len(b) < 16 + 59 or b[:4] != b'W3do' or struct.unpack_from('<ii', b, 4) != (8, 9):
        return False
    return -1 in (struct.unpack_from('<i', b, 16 + 51)[0], struct.unpack_from('<i', b, 16 + 55)[0])


def analyze(fname, b):
    if b is None:
        return None
    if not b or (len(b) < 8 and fname != 'war3map.wct'):
        return {'file_name': fname, 'declared': None, 'read_count': 0, 'mark': None, 'reason': EMPTY, 'minimum': None,
                'remaining': 0, 'available': 0, 'byte_size': len(b), 'game': fname in REPORTED_ONLY}
    try:
        if fname in _READERS:
            x = _READERS[fname](b)
        elif fname == 'war3map.doo':
            x = _res([], struct.unpack_from('<I', b, 12)[0], Reader(b, 16), 42, 16, 12, no_records=True)
        else:
            return None
    except FormatError as e:
        if fname == 'war3mapUnits.doo' and _units_from_doctor_12(b):
            return {'file_name': fname, 'declared': struct.unpack_from('<I', b, 12)[0], 'read_count': 0, 'mark': None,
                    'reason': ODD_VERSION, 'minimum': None, 'remaining': None, 'available': None,
                    'byte_size': len(b), 'detail': str(e), 'game': False}
        return None
    except (End, struct.error) as e:
        return {'file_name': fname, 'declared': None, 'read_count': 0, 'mark': None, 'reason': EMPTY, 'minimum': None,
                'remaining': None, 'available': None, 'byte_size': len(b), 'detail': str(e),
                'game': fname in REPORTED_ONLY}
    finding = {'file_name': fname, 'declared': x['declared'], 'read_count': len(x['regs']),
               'mark': ascii_mark(x['declared']), 'minimum': x['minimum'], 'remaining': x['remaining'],
               'available': x['available'], 'byte_size': len(b), 'reason': None, 'game': fname in REPORTED_ONLY}
    if not x.get('no_records') and len(x['regs']) == x['declared'] and x['remaining'] == 0:
        return None
    if x['minimum'] and x['declared'] * x['minimum'] > x['available']:
        finding['reason'] = DOES_NOT_FIT
    elif not x.get('no_records') and len(x['regs']) < x['declared']:
        finding['reason'] = SHORT_READ
    else:
        return None
    return finding


def analyze_map(a, editor_only=True):
    name_list = list(FILES) + ([] if editor_only else list(REPORTED_ONLY))
    out = []
    for fname in name_list:
        try:
            b = a.read(fname)
        except Exception:
            b = None
        x = analyze(fname, b)
        if x:
            out.append(x)
    return out


def _rewrite(b, x, new_n):
    if x.get('count_pos') is None:
        return None
    return b[:x['count_pos']] + struct.pack('<i', new_n) + b[x['header']:x['end_pos']]


def fixable(fname, b, script=None, context=None):
    x = analyze(fname, b)
    if not x:
        return b, {'file_name': fname, 'declared': None, 'read_count': None, 'new': None, 'from_script': False,
                   'reason': 'good', 'report': '%s: was already fine' % fname}
    if x.get('game'):
        return None, {'file_name': fname, 'reason': 'game', 'report': '%s: the GAME reads it' % fname}
    if x['reason'] == EMPTY:
        done = _from_script(fname, script, x, context=context)
        if done:
            return done
        new = _empty(
            fname, b, {'version_num': None, 'count_pos': None, 'w3s_version': (context or {}).get('w3s_version')}
        )
        return (new, {'file_name': fname, 'declared': None, 'read_count': 0, 'new': 0, 'from_script': False,
                      'reason': EMPTY, 'report': '%s: empty (does not even have the header)' % fname}) if new else \
            (None, {'file_name': fname, 'reason': EMPTY, 'report': '%s: empty, no rewrite' % fname})
    try:
        d = _READERS[fname](b)
    except (End, FormatError, struct.error) as e:
        done = _from_script(fname, script, x, x.get('declared'), context)
        if done:
            done[1]['reason'] = x['reason']
            return done
        return None, {'file_name': fname, 'reason': 'err', 'report': '%s: %s' % (fname, e)}
    read_count, declared = len(d['regs']), d['declared']
    if not read_count:
        done = _from_script(fname, script, x, declared, context)
        if done:
            return done
    if read_count:
        return _rewrite(b, d, read_count), {
            'file_name': fname,
            'declared': declared,
            'read_count': read_count,
            'new': read_count,
            'from_script': False,
            'reason': x['reason'],
            'report': ('%s: count %s -> %d (the records that read cleanly)' % (fname, declared, read_count)),
        }
    if fname in NO_REWRITE:
        return None, {'file_name': fname, 'reason': 'no_rewrite',
                      'report': ('%s: the records cannot be read one by one (the parameter count comes from '
                                 'triggerdata.txt) and the script creates nothing' % fname)}
    new = _empty(fname, b, d)
    if new is None:
        return None, {'file_name': fname, 'reason': 'no_rewrite', 'report': '%s: no rewrite' % fname}
    return new, {'file_name': fname, 'declared': declared, 'read_count': 0, 'new': 0, 'from_script': False,
                 'reason': x['reason'],
                 'report': '%s: empty (declared %s and no record can be read)' % (fname, declared)}


MODEL_IN_OBJECT_FILES = (('war3map.w3u', 'umdl', False), ('war3mapSkin.w3u', 'umdl', False),
                         ('war3map.w3u', 'upor', False), ('war3mapSkin.w3u', 'upor', False),
                         ('war3map.w3u', 'umd1', False), ('war3mapSkin.w3u', 'umd1', False),
                         ('war3map.w3u', 'umd2', False), ('war3mapSkin.w3u', 'umd2', False),
                         ('war3map.w3t', 'ifil', False), ('war3mapSkin.w3t', 'ifil', False),
                         ('war3map.w3b', 'bfil', False), ('war3mapSkin.w3b', 'bfil', False),
                         ('war3map.w3d', 'dfil', True), ('war3mapSkin.w3d', 'dfil', True))
MODEL_ONLY_LATER = ('upor', 'umd1', 'umd2')
MODEL_KEYS_TXT = ('file', 'portrait')
MODEL_IN_SLK = ('Units\\UnitUI.slk', 'Units\\ItemData.slk', 'Units\\DestructableData.slk', 'Doodads\\Doodads.slk')
MODEL_IN_TXT = ('war3mapSkin.txt', 'Units\\UnitSkin.txt', 'Units\\ItemSkin.txt', 'Units\\DestructableSkin.txt',
                'Doodads\\DoodadSkins.txt', 'Units\\CampaignUnitFunc.txt', 'Units\\HumanUnitFunc.txt',
                'Units\\OrcUnitFunc.txt', 'Units\\UndeadUnitFunc.txt', 'Units\\NightElfUnitFunc.txt',
                'Units\\NeutralUnitFunc.txt', 'Units\\ItemFunc.txt')
MODEL_ON_FIRST_OPEN = ('war3map.w3u', 'war3map.w3t', 'war3map.w3b', 'war3map.w3d')


def _map_models(a, first_open_only=False, file_set=None):
    from doctor.data import objbin
    from doctor.data import slk
    out = {}

    def place(ident, val):
        if ident and val:
            out.setdefault(ident, set()).add(val)

    def read_data(fname):
        if file_set and fname in file_set:
            return file_set[fname]
        try:
            return a.read(fname)
        except Exception:
            return None

    read_count = {}
    for file_name, field_id, with_levels in MODEL_IN_OBJECT_FILES:
        if first_open_only and (file_name not in MODEL_ON_FIRST_OPEN or field_id in MODEL_ONLY_LATER):
            continue
        if file_name not in read_count:
            b = read_data(file_name)
            try:
                read_count[file_name] = objbin.read_data(b, with_levels)[1] if b else None
            except Exception:
                read_count[file_name] = None
        tables = read_count[file_name]
        if not tables:
            continue
        for objs in tables:
            for former_id, new, mods in objs:
                for mid, _vt, _lvl, _dptr, val in mods:
                    if mid.strip('\x00') == field_id and isinstance(val, bytes) and val:
                        place(new if new.strip('\x00') else former_id, val.decode('latin-1'))
    if first_open_only:
        return out
    for file_name in MODEL_IN_SLK:
        b = read_data(file_name)
        if b:
            try:
                for ident, fields in slk.parse_slk_bytes(b)[1].items():
                    place(ident, fields.get('file'))
            except Exception:
                pass
    for file_name in MODEL_IN_TXT:
        b = read_data(file_name)
        if b:
            try:
                for ident, fields in slk.parse_ini_bytes(b).items():
                    for hash_key, val in fields.items():
                        if hash_key.split(':', 1)[0] in MODEL_KEYS_TXT:
                            place(ident, val)
            except Exception:
                pass
    return out


def _in_map(a, fname):
    if not fname:
        return False
    root, ext = os.path.splitext(fname)
    for c in (fname, root + ('.mdx' if ext.lower() == '.mdl' else '.mdl')):
        try:
            if a.find(c):
                return True
        except Exception:
            pass
    return False


def risky_units(a, units, file_set=None):
    from doctor.fix import doodads
    models = _map_models(a, first_open_only=True, file_set=file_set)
    placed = set()
    try:
        b = a.read('war3map.doo')
        if b:
            for r in doodads.read_data(b)['regs']:
                ident = r.get('id') or r.get('ident')
                if ident:
                    placed.add(ident.decode('latin-1'))
    except Exception:
        placed = set()
    try:
        valid_ids = set(i.decode('latin-1') for i in doodads.game_ids() | doodads.map_ids(a))
    except Exception:
        valid_ids = set()
    if valid_ids:
        placed &= valid_ids
    from_doodads = set(m.lower() for i in placed for m in models.get(i, ()))
    staying, removed = [], {}
    for u in units:
        ident = u['id'].decode('latin-1') if isinstance(u['id'], bytes) else u['id']
        if any(_in_map(a, m) and m.lower() not in from_doodads for m in models.get(ident, ())):
            removed[ident] = removed.get(ident, 0) + 1
            continue
        staying.append(u)
    return staying, removed


def _waygate_regions(script, a=None):
    script_count = script_regions(script)
    b = None
    if a is not None:
        try:
            b = a.read('war3map.w3r')
        except Exception:
            b = None
    if b:
        try:
            d = read_w3r(b)
        except (End, FormatError, struct.error):
            d = None
        if d and d['remaining'] == 0 and len(d['regs']) == d['declared'] and len(d['regs']) >= len(script_count):
            return dict(('gg_rct_' + re.sub(r'[^A-Za-z0-9_]', '_', r['fname'].decode('latin-1')), r.get('creation'))
                        for r in d['regs'])
    return dict((r['var'], r['creation']) for r in script_count if r.get('var'))


_DOES_NOT_FIT = (struct.error, OverflowError, ValueError)


def _fits(write, u, *layout):
    try:
        write((u,), *layout)
        return True
    except _DOES_NOT_FIT:
        return False


def _from_script(fname, script, x, declared=None, context=None):
    for file_, extract, write, singular, plural, where in FROM_SCRIPT:
        if file_ != fname or not script:
            continue
        context = context or {}
        item_entries = extract(script)
        if not item_entries:
            return None
        if fname == 'war3mapUnits.doo':
            version_num, subversion, skin = units_layout(context.get('current'), context.get('w3i'),
                                                      context.get('game_132'))
            reforged = context.get('editor_reforged', True)
            if not reforged and (version_num, subversion) == (7, 9) and (context.get('w3i') or 25) >= 25:
                version_num, subversion, skin = 8, 11, False
            item_entries = script_units(script, player_count(context.get('w3i')), reforged=reforged,
                                        regions=_waygate_regions(script, context.get('mpq')))
            if not item_entries:
                return None
            removed = {}
            if context.get('mpq') is not None and context.get('safe_units', True) and reforged:
                item_entries, removed = risky_units(context['mpq'], item_entries, file_set=context.get('file_set'))
            if subversion == 9 and any(
                u.get('hero_attributes') or u.get('item_table') is not None for u in item_entries
            ):
                version_num, subversion = (8 if version_num == 7 else version_num), 11
            outside = 0
            try:
                data_bytes = write(item_entries, version_num, subversion, skin)
            except _DOES_NOT_FIT:
                good = [u for u in item_entries if _fits(write, u, version_num, subversion, skin)]
                outside = len(item_entries) - len(good)
                if not good:
                    return None
                item_entries = good
                try:
                    data_bytes = write(item_entries, version_num, subversion, skin)
                except _DOES_NOT_FIT:
                    return None
            try:
                reread = read_units_doo(data_bytes)
            except (End, FormatError, struct.error):
                reread = None
            if (version_num, subversion) in UNITS_LAYOUTS and (not reread or not reread['on_close'] or
                                                           len(reread['regs']) != len(item_entries)):
                return None
            report = ('%s: %d %s from `%s` in the script (layout %d/%d%s, %d players)'
                      % (fname, len(item_entries), plural, where, version_num, subversion, '+skin' if skin else '',
                         player_count(context.get('w3i'))))
            if removed:
                report += ('; %d NOT restored because they are risky (the model is a map file that no '
                           'placed doodad uses: the 3.0 editor crashes when it reads a map file after releasing the '
                           'file on the 2nd opening): %s'
                           % (sum(removed.values()),
                              ', '.join('%s x%d' % (k, v) for k, v in sorted(removed.items())[:6]) +
                              ('...' if len(removed) > 6 else '')))
            placed_files = sum(1 for u in item_entries if u.get('item'))
            if placed_files:
                report += '; %d of them are items from `CreateAllItems()`' % placed_files
            if outside:
                report += '; %d NOT restored: a value of the script does not fit the record field' % outside
            info = {
                'file_name': fname,
                'declared': declared,
                'read_count': 0,
                'new': len(item_entries),
                'from_script': True,
                'reason': x.get('reason'),
                'where': where,
                'singular': singular,
                'plural': plural,
                'removed_risky': removed or None,
                'placed_items': placed_files,
                'with_abilities': sum(1 for u in item_entries if u.get('abilities')),
                'layout': '%d/%d%s' % (version_num, subversion, '+skin' if skin else ''),
                'report': report,
            }
            if outside:
                info['not_fitting'] = outside
            return data_bytes, info
        try:
            if fname == 'war3map.w3c':
                data_bytes = write(item_entries, **_camera_layout(context))
            elif fname == 'war3map.w3s' and context.get('w3s_version'):
                data_bytes = write(item_entries, context['w3s_version'])
            else:
                data_bytes = write(item_entries)
        except _DOES_NOT_FIT:
            return None
        return data_bytes, {'file_name': fname, 'declared': declared, 'read_count': 0, 'new': len(item_entries),
                            'from_script': True, 'reason': x.get('reason'),
                            'where': where, 'singular': singular, 'plural': plural,
                            'report': ('%s: %d %s from `%s` in the script' % (fname, len(item_entries), plural, where))}
    return None


EDITOR_W3C_V3 = 7000


def _camera_layout(context):
    current = context.get('current')
    if current:
        try:
            d = read_w3c(current)
            if d and d.get('regs') and d.get('layout'):
                return {
                    'version_num': d.get('version_num') or 0,
                    'new_ones': bool(d['layout'][0]),
                    'dof': bool(d['layout'][1]),
                }
        except Exception:
            pass
    editor = context.get('editor_w3i')
    if editor is not None and editor >= EDITOR_W3C_V3:
        return {'version_num': 3, 'new_ones': True, 'dof': True}
    return {'version_num': 0, 'new_ones': _camera_with_local(context), 'dof': False}


def _camera_with_local(context):
    current = context.get('current')
    if current:
        try:
            d = read_w3c(current)
            if d and d.get('regs') and d.get('layout'):
                return bool(d['layout'][0])
        except Exception:
            pass
    editor = context.get('editor_w3i')
    return True if editor is None else editor >= 6071


def fix_from_script(fname, script, reason='was_missing', context=None):
    return _from_script(fname, script, {'reason': reason}, context=context)


NEAR = 1.0
OLD_NEUTRALS = {12: 24, 13: 25, 14: 26, 15: 27}


def _units_offsets(r, cluster, skin):
    owner = 36 + (4 if skin else 0) + (4 if cluster else 0) + 1
    creation = r['sz'] - 4 - ((12 + 36 * r['lights']) if cluster else 0)
    return owner, creation


def update_units_doo(b, script, context=None):
    context = context or {}
    try:
        d = read_units_doo(b)
    except (End, FormatError, struct.error):
        return None
    if not d['on_close'] or not script:
        return None
    version_num, subversion = d['version_num']
    skin = d['skin']
    try:
        _modern, cluster = units_layout_flags(version_num, subversion)
    except FormatError:
        return None
    regs = d['regs']
    reforged = context.get('editor_reforged', True)
    objs = script_units(script, player_count(context.get('w3i')), reforged=reforged,
                        regions=_waygate_regions(script, context.get('mpq')))
    if not objs:
        return None
    for o in objs:
        if o.get('creation') is not None and not (0 <= o['creation'] <= 0x7FFFFFFF):
            o['creation'] = None
    free_slots = {}
    for i, r in enumerate(regs):
        free_slots.setdefault((r['ident'], int(r['xyz'][0] // NEAR), int(r['xyz'][1] // NEAR)), []).append(i)
    in_use = set()
    pairs = []
    for o in objs:
        ident = _id4(o['id'])
        best = None
        try:
            cx, cy = int(float(o['x']) // NEAR), int(float(o['y']) // NEAR)
        except (TypeError, ValueError):
            pairs.append((o, None))
            continue
        candidates = sorted(i for dx_ in (-1, 0, 1) for dy_ in (-1, 0, 1)
                            for i in free_slots.get((ident, cx + dx_, cy + dy_), ()))
        for i in candidates:
            if i in in_use:
                continue
            r = regs[i]
            dx, dy = abs(r['xyz'][0] - float(o['x'])), abs(r['xyz'][1] - float(o['y']))
            if dx > NEAR or dy > NEAR:
                continue
            if ident == b'sloc' and r['owner'] != o.get('owner'):
                continue
            hash_key =(o.get('creation') is not None and r['creation'] != o['creation'], dx + dy)
            if best is None or hash_key < best[0]:
                best = (hash_key, i)
        if best is not None:
            in_use.add(best[1])
        pairs.append((o, None if best is None else best[1]))
    new_ones = [o for o, i in pairs if i is None]
    if not any(_id4(o['id']) != b'sloc' for o in new_ones):
        return None
    removed = {}
    if context.get('mpq') is not None and context.get('safe_units', True) and reforged:
        staying, removed = risky_units(context['mpq'], new_ones, file_set=context.get('file_set'))
        staying = set(id(o) for o in staying)
        pairs = [(o, i) for o, i in pairs if i is not None or id(o) in staying]
    previous = reforged and player_count(context.get('w3i')) == 12 and not any(r['owner'] > 15 for r in regs)
    taken = set(o['creation'] for o, _i in pairs if o.get('creation') is not None)
    next_steps = max([0] + [o['creation'] for o, _i in pairs if o.get('creation') is not None] +
                     [regs[i]['creation'] for _o, i in pairs if i is not None]) + 1
    pieces, kept, rebuilt_count = [], 0, 0
    for o, i in pairs:
        u = dict(o)
        reg = None
        if i is not None:
            r = regs[i]
            reg = bytearray(b[r['p']:r['p'] + r['sz']])
            off_owner, off_creation = _units_offsets(r, cluster, skin)
            if previous and r['owner'] in OLD_NEUTRALS:
                struct.pack_into('<h', reg, off_owner, OLD_NEUTRALS[r['owner']])
            creation = o['creation'] if o.get('creation') is not None else r['creation']
            if o.get('creation') is None and creation in taken:
                creation, next_steps = next_steps, next_steps + 1
            struct.pack_into('<i', reg, off_creation, creation)
            taken.add(creation)
            u['creation'] = creation
        elif u.get('creation') is None:
            u['creation'], next_steps = next_steps, next_steps + 1
        try:
            written = write_units_doo([u], version_num, subversion, skin)[16:]
        except _DOES_NOT_FIT:
            written = None
        if reg is not None:
            equal = written is None
            if not equal:
                old = read_units_record(bytes(reg), 0, version_num, subversion, skin)
                new = read_units_record(written, 0, version_num, subversion, skin)
                equal = True
                for field_id in SCRIPT_FIELDS:
                    if field_id == 'angle':
                        delta = abs(old['angle'] - new['angle']) % 6.283185307179586
                        equal = min(delta, 6.283185307179586 - delta) < 2e-5
                    else:
                        equal = _field(old, field_id, o) == _field(new, field_id, o)
                    if not equal:
                        break
            if equal:
                pieces.append(bytes(reg))
                kept += 1
                continue
            rebuilt_count += 1
        if written is not None:
            pieces.append(written)
    data_bytes = b[:12] + struct.pack('<I', len(pieces)) + b''.join(pieces)
    try:
        reread = read_units_doo(data_bytes)
    except (End, FormatError, struct.error):
        return None
    if not reread['on_close'] or len(reread['regs']) != len(pieces) or \
            len(set(r['creation'] for r in reread['regs'])) != len(pieces):
        return None
    added_count = len(pieces) - kept - rebuilt_count
    outside = len(regs) - kept - rebuilt_count
    report = (
        'war3mapUnits.doo: %d units of the script `CreateAllUnits()` in place of the %d of the file, which fell '
        'behind (%d kept byte for byte, %d rebuilt from the script, %d added, %d the script does not create '
        'were removed; layout %d/%d%s)'
        % (
            len(pieces),
            len(regs),
            kept,
            rebuilt_count,
            added_count,
            outside,
            version_num,
            subversion,
            '+skin' if skin else '',
        )
    )
    if removed:
        report += '; %d NOT added because they are risky' % sum(removed.values())
    return data_bytes, {'file_name': 'war3mapUnits.doo', 'declared': None, 'read_count': len(regs), 'new': len(pieces),
                        'from_script': True, 'reason': 'outdated', 'where': 'CreateAllUnits()', 'singular': 'unit',
                        'plural': 'units', 'in_file': len(regs), 'kept': kept, 'rebuilt_count': rebuilt_count,
                        'added_count': added_count, 'outside_script': outside, 'removed_risky': removed or None,
                        'placed_items': sum(1 for o, _i in pairs if o.get('item')),
                        'with_abilities': sum(1 for o, _i in pairs if o.get('abilities')),
                        'layout': '%d/%d%s' % (version_num, subversion, '+skin' if skin else ''), 'report': report}


def count_in_file(fname, a):
    try:
        b = a.read(fname)
    except Exception:
        b = None
    if b is None:
        return None
    if not b:
        return 0
    try:
        if fname == 'war3mapUnits.doo':
            if b[:4] != b'W3do':
                return None
            try:
                d = read_units_doo(b)
                if d.get('on_close'):
                    return len(d['regs'])
            except (End, FormatError, struct.error):
                pass
            return struct.unpack_from('<I', b, 12)[0]
        reader = _READERS.get(fname)
        return len(reader(b)['regs']) if reader else None
    except (End, FormatError, struct.error):
        return None


def _empty(fname, b, d):
    v = d.get('version_num')
    if v is not None and not 0 <= v < 1 << 31:
        v = None
    if fname == 'war3map.w3r':
        return struct.pack('<ii', v if v else 5, 0)
    if fname == 'war3map.w3c':
        return struct.pack('<ii', v if v else 0, 0)
    if fname == 'war3map.w3s':
        return struct.pack('<ii', v if v else (d.get('w3s_version') or 3), 0)
    if fname == 'war3map.imp':
        return struct.pack('<ii', 1, 0)
    if fname == 'war3map.mmp':
        return struct.pack('<ii', 0, 0)
    if fname == 'war3map.wct':
        if d.get('count_pos') is None:
            return b
        return b[:d['count_pos']] + struct.pack('<i', 0)
    return None


def _num(t):
    s = (t or '').strip().replace(' ', '')
    if s.startswith('+'):
        s = s[1:]
    return float(s)


RX_LITERAL_HEX = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"|//[^\n]*|\'[^\'\n]*\'|\$(?<![\w.$]\$)([0-9A-Fa-f]+)\b|'
                            r'0(?<![\w.$]0)[xX]([0-9A-Fa-f]+)\b')
_ID_LETTERS = frozenset(b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')
_last = [None, None]


def flat_literals(body_text):
    if '$' not in body_text and '0x' not in body_text and '0X' not in body_text:
        return body_text
    if _last[0] is body_text or (_last[0] is not None and len(_last[0]) == len(body_text) and _last[0] == body_text):
        return _last[1]

    def swap(m):
        hex_text = m.group(1) or m.group(2)
        if hex_text is None:
            return m.group(0)
        v = int(hex_text, 16)
        b = (v & 0xFFFFFFFF).to_bytes(4, 'big')
        if v > 0xFFFFFF and all(c in _ID_LETTERS for c in b):
            return "'%s'" % b.decode('ascii')
        return str(v)

    _last[:] = [body_text, RX_LITERAL_HEX.sub(swap, body_text)]
    return _last[1]


def _var_name(fname, prefix=''):
    if prefix and fname.startswith(prefix):
        fname = fname[len(prefix):]
    return fname.replace('_', ' ')


RX_RECT = re.compile(r'gg_rct_([A-Za-z0-9_]+)\s*=\s*Rect\(([^)]*)\)')
RX_RECT_JASS = re.compile(r'set\s+gg_rct_([A-Za-z0-9_]+)\s*=\s*Rect\(([^)]*)\)')
RX_WEATHER = re.compile(r'AddWeatherEffect\(\s*gg_rct_([A-Za-z0-9_]+)\s*,\s*'
                        r'(?:FourCC\(\s*[\'"](.{1,4})[\'"]\s*\)|\'(.{1,4})\')')
RX_SOUND_POS = re.compile(r'SetSoundPosition\(\s*(gg_snd_[A-Za-z0-9_]+)\s*,\s*'
                          r'([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)')
RX_STACKED_SOUND = re.compile(r'RegisterStackedSound\(\s*(gg_snd_[A-Za-z0-9_]+)\s*,\s*\w+\s*,\s*'
                              r'([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)')


RX_SIMPLE_CALL = re.compile(r'(?m)^[ \t]*call[ \t]+(\w+)[ \t]*\([ \t]*\)[ \t]*(?://.*)?\r?$')
RX_INITBLIZZARD = re.compile(r'\bInitBlizzard[ \t]*\(')
CREATION = (('regions', ('Rect(',)), ('cameras', ('CreateCameraSetup(',)),
            ('units', ('CreateUnit(', 'BlzCreateUnitWithSkin(')), ('item_entries', ('CreateItem(',)),
            ('destructables', ('CreateDestructable', 'BlzCreateDestructable', 'CreateDeadDestructable')))


def _bodies_by_name(body_text):
    marks = _function_marks(body_text)
    out = {}
    for k, (begin, fname) in enumerate(marks):
        end_pos = marks[k + 1][0] if k + 1 < len(marks) else len(body_text)
        out.setdefault(fname, body_text[begin:end_pos])
    return out


def creation_skeleton(body_text):
    if not body_text:
        return {}
    bodies = _bodies_by_name(body_text)
    main = bodies.get('main')
    if not main or not RX_INITBLIZZARD.search(main):
        return {}
    before = main[:RX_INITBLIZZARD.search(main).start()]
    out = {}
    for root in RX_SIMPLE_CALL.findall(before):
        if root not in bodies:
            continue
        closure, work_queue = [], [root]
        while work_queue:
            n = work_queue.pop(0)
            if n in closure or n not in bodies:
                continue
            closure.append(n)
            work_queue += RX_SIMPLE_CALL.findall(bodies[n])
        segment = ''.join(bodies[n] for n in closure)
        for role, marks in CREATION:
            if any(m in segment for m in marks):
                out.setdefault(role, []).extend(n for n in closure if n not in out.get(role, []))
    return out


def _bodies_of_role(body_text, role):
    name_list = creation_skeleton(body_text).get(role)
    if not name_list:
        return ''
    bodies = _bodies_by_name(body_text)
    return ''.join(bodies[n] for n in name_list if n in bodies)


RX_ANY_RECT = re.compile(r'set\s+(\w+)\s*=\s*Rect\(([^)]*)\)')
RX_ANY_WEATHER = re.compile(r'AddWeatherEffect\(\s*(\w+)\s*,\s*(?:FourCC\(\s*[\'"](.{1,4})[\'"]\s*\)|\'(.{1,4})\')')


def script_regions(body_text):
    if not body_text:
        return []
    body_text = flat_literals(body_text)
    hits, order = {}, []
    for rx in (RX_RECT_JASS, RX_RECT):
        for m in rx.finditer(body_text):
            fname = m.group(1)
            if fname in hits:
                continue
            nums = []
            for p in m.group(2).split(','):
                try:
                    nums.append(_num(p))
                except ValueError:
                    nums = []
                    break
            if len(nums) != 4:
                continue
            hits[fname] = {'rect': nums, 'fname': _var_name(fname), 'creation': len(order),
                           'weather': b'\x00' * 4, 'sound': b'', 'color': bytes((0xFF, 0x80, 0x80, 0xFF)),
                           'var': 'gg_rct_' + fname}
            order.append(fname)
    rx_weather = RX_WEATHER
    if not order:
        body_text = _bodies_of_role(body_text, 'regions')
        rx_weather = RX_ANY_WEATHER
        for m in RX_ANY_RECT.finditer(body_text):
            fname = m.group(1)
            if fname in hits:
                continue
            nums = []
            for p in m.group(2).split(','):
                try:
                    nums.append(_num(p))
                except ValueError:
                    nums = []
                    break
            if len(nums) != 4:
                continue
            hits[fname] = {'rect': nums, 'fname': 'Region %03d' % (len(order) + 1), 'creation': len(order),
                           'weather': b'\x00' * 4, 'sound': b'', 'color': bytes((0xFF, 0x80, 0x80, 0xFF)), 'var': fname}
            order.append(fname)
    if not order:
        return []
    for m in rx_weather.finditer(body_text):
        if m.group(1) in hits:
            hits[m.group(1)]['weather'] = (m.group(2) or m.group(3) or '').encode('latin-1')[:4].ljust(4, b'\x00')
    for m in RX_SOUND_POS.finditer(body_text):
        try:
            x, y = _num(m.group(2)), _num(m.group(3))
        except ValueError:
            continue
        for reg in hits.values():
            r = reg['rect']
            if abs((r[0] + r[2]) / 2.0 - x) < 0.5 and abs((r[1] + r[3]) / 2.0 - y) < 0.5:
                reg['sound'] = m.group(1).encode('latin-1')
                break
    for m in RX_STACKED_SOUND.finditer(body_text):
        try:
            width, height = _num(m.group(2)), _num(m.group(3))
        except ValueError:
            continue
        for reg in hits.values():
            r = reg['rect']
            if abs((r[2] - r[0]) - width) < 0.5 and abs((r[3] - r[1]) - height) < 0.5:
                reg['sound'] = m.group(1).encode('latin-1')
                break
    for m in RX_BLOCKER.finditer(body_text):
        for reg in hits.values():
            if reg.get('var') == m.group(1):
                reg['block_reason'] = True
    return [hits[n] for n in order]


CAMERA_FIELDS = {'CAMERA_FIELD_ZOFFSET': 'z', 'CAMERA_FIELD_ROTATION': 'rotation',
                 'CAMERA_FIELD_ANGLE_OF_ATTACK': 'angle', 'CAMERA_FIELD_TARGET_DISTANCE': 'target_distance',
                 'CAMERA_FIELD_ROLL': 'roll', 'CAMERA_FIELD_FIELD_OF_VIEW': 'fov',
                 'CAMERA_FIELD_FARZ': 'far', 'CAMERA_FIELD_NEARZ': 'near',
                 'CAMERA_FIELD_LOCAL_PITCH': 'local0', 'CAMERA_FIELD_LOCAL_YAW': 'local1',
                 'CAMERA_FIELD_LOCAL_ROLL': 'local2',
                 'CAMERA_FIELD_DEPTH_OF_FIELD_DISTANCE': 'dof0', 'CAMERA_FIELD_DEPTH_OF_FIELD_SCALE': 'dof1',
                 'CAMERA_FIELD_ZABSOLUTE': 'dof2'}
RX_CAM = re.compile(r'(gg_cam_[A-Za-z0-9_]+)\s*=\s*CreateCameraSetup\(')
RX_CAM_FIELD = re.compile(r'CameraSetupSetField\(\s*(gg_cam_[A-Za-z0-9_]+)\s*,\s*(CAMERA_FIELD_[A-Z_]+)\s*,([^,]+),')
RX_CAM_POS = re.compile(r'CameraSetupSetDestPosition\(\s*(gg_cam_[A-Za-z0-9_]+)\s*,([^,]+),([^,]+),')
RX_CAM_TYPE = re.compile(r'BlzCameraSetupSetCameraType\(\s*(\w+)\s*,([^)]*)\)')


RX_ANY_CAM = re.compile(r'set\s+(\w+)\s*=\s*CreateCameraSetup\(')
RX_ANY_CAM_FIELD = re.compile(r'CameraSetupSetField\(\s*(\w+)\s*,\s*(CAMERA_FIELD_[A-Z_]+)\s*,([^,]+),')
RX_ANY_CAM_POS = re.compile(r'CameraSetupSetDestPosition\(\s*(\w+)\s*,([^,]+),([^,]+),')


def cameras_from_script(body_text):
    if not body_text:
        return []
    body_text = flat_literals(body_text)
    hits, order = {}, []
    for m in RX_CAM.finditer(body_text):
        fname = m.group(1)
        if fname in hits:
            continue
        hits[fname] = {'fname': _var_name(fname, 'gg_cam_'), 'tgt': [0.0, 0.0], 'z': 0.0, 'rotation': 0.0,
                       'angle': 0.0, 'target_distance': 0.0, 'roll': 0.0, 'fov': 0.0, 'far': 0.0, 'near': 100.0}
        order.append(fname)
    rx_field, rx_pos = RX_CAM_FIELD, RX_CAM_POS
    if not order:
        body_text = _bodies_of_role(body_text, 'cameras')
        rx_field, rx_pos = RX_ANY_CAM_FIELD, RX_ANY_CAM_POS
        for m in RX_ANY_CAM.finditer(body_text):
            fname = m.group(1)
            if fname in hits:
                continue
            hits[fname] = {'fname': 'Camera %03d' % (len(order) + 1), 'tgt': [0.0, 0.0], 'z': 0.0,
                           'rotation': 0.0, 'angle': 0.0, 'target_distance': 0.0, 'roll': 0.0, 'fov': 0.0, 'far': 0.0,
                           'near': 100.0}
            order.append(fname)
    for m in rx_field.finditer(body_text):
        c, field_id = hits.get(m.group(1)), CAMERA_FIELDS.get(m.group(2))
        if not c or not field_id:
            continue
        try:
            v = _num(m.group(3))
        except ValueError:
            continue
        if field_id.startswith('local'):
            c.setdefault('local', [0.0, 0.0, 0.0])[int(field_id[-1])] = v
        elif field_id.startswith('dof'):
            c.setdefault('dof', [0.0, 0.0, 0.0])[int(field_id[-1])] = v
        else:
            c[field_id] = v
    for m in RX_CAM_TYPE.finditer(body_text):
        c = hits.get(m.group(1))
        if c:
            try:
                c['kind'] = int(_num(m.group(2)))
            except ValueError:
                pass
    for m in rx_pos.finditer(body_text):
        c = hits.get(m.group(1))
        if not c:
            continue
        try:
            c['tgt'] = [_num(m.group(2)), _num(m.group(3))]
        except ValueError:
            pass
    return [hits[n] for n in order]


UNIT_FUNCTIONS = ('CreateAllUnits', 'CreateNeutralPassiveBuildings', 'CreatePlayerBuildings',
                  'CreateNeutralHostile', 'CreateNeutralPassive', 'CreatePlayerUnits')


def neutral_owners(how_many=None, reforged=True):
    p = 24 if reforged else (how_many or 12)
    return {'PLAYER_NEUTRAL_AGGRESSIVE': p, 'PLAYER_NEUTRAL_PASSIVE': p + 3,
            'PLAYER_NEUTRAL': p + 3}


RX_PLAYER_VAR = re.compile(r'(?:local\s+)?([A-Za-z_]\w*)\s*=\s*Player\(\s*(\w+|\d+)\s*\)')
RX_START = re.compile(r'DefineStartLocation\(\s*(\d+)\s*,\s*([-+0-9.eE\s]+?)\s*,\s*([-+0-9.eE\s]+?)\s*\)')
RANDOM_CREEP_ID = b'uDNR'


_ID = r'(?:\'(.{4})\'|FourCC\(\s*[\'"](.{4})[\'"]\s*\)|(\d{6,10}))'
RX_CREATE_UNIT = re.compile(r'(?:\b([A-Za-z_]\w*)\s*=\s*)?(?<![\w.:])(?:BlzCreateUnitWithSkin|CreateUnit)\(\s*'
                            r'([^,()]+?|Player\([^)]*\))\s*,\s*(?:' + _ID + r'|([A-Za-z_]\w*))\s*,\s*([^,()]+?)\s*,'
                            r'\s*([^,()]+?)\s*,\s*([^,()]+?)(?:\s*,\s*(?:' + _ID + r'|[A-Za-z_]\w*))?\s*\)')
RX_GOLDMINE = re.compile(
    r'(?:\b([A-Za-z_]\w*)\s*=\s*)?(?<![\w.:])CreateBlightedGoldmine\(\s*([^,()]+?|Player\([^)]*\))\s*,'
    r'\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)\s*\)'
)
RX_CREATE_ITEM = re.compile(
    r'(?:\b([A-Za-z_]\w*)\s*=\s*)?(?<![\w.:])(?:BlzCreateItemWithSkin|CreateItem)\(\s*(?:'
    + _ID
    + r'|([A-Za-z_]\w*))\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)(?:\s*,\s*(?:'
    + _ID
    + r'|[A-Za-z_]\w*))?\s*\)'
)
RX_START_PLAYER = re.compile(r'SetPlayerStartLocation\(\s*Player\(\s*(\d+)\s*\)\s*,\s*(\d+)\s*\)')
RX_CREATE_CALL = re.compile(r'(?<![\w.:])(Create\w+)[ \t]*\([ \t]*\)')
RX_GG = re.compile(r'gg_(?:unit|item)_\w{4}_(\d+)$')


def _creation_of(digits):
    n = int(digits)
    return n if 0 <= n <= 0x7FFFFFFF else None
RX_DROP_ITEM = re.compile(r'RandomDistAddItem\(\s*((?:ChooseRandomItemEx|FourCC)\([^()]*\)|[^,()]+?)\s*,'
                          r'\s*(-?\d+)\s*\)')
RX_ITEM_CLASS = re.compile(r'ChooseRandomItemEx\(\s*(ITEM_TYPE_\w+)\s*,\s*(-?\d+)\s*\)$')
ITEM_CLASS_LETTER = {'ITEM_TYPE_PERMANENT': 'i', 'ITEM_TYPE_CHARGED': 'j', 'ITEM_TYPE_POWERUP': 'k',
                     'ITEM_TYPE_ARTIFACT': 'l', 'ITEM_TYPE_PURCHASABLE': 'm', 'ITEM_TYPE_CAMPAIGN': 'n',
                     'ITEM_TYPE_MISCELLANEOUS': 'o', 'ITEM_TYPE_ANY': 'Y'}
RANDOM_BUILDING_ID = b'bDNR'


def _script_id(m, k):
    if m.group(k) or m.group(k + 1):
        return (m.group(k) or m.group(k + 1)).encode('latin-1')
    if m.group(k + 2) and 0 < int(m.group(k + 2)) < 1 << 32:
        return int(m.group(k + 2)).to_bytes(4, 'big')
    return None


def _random_source(body, pos, var):
    last = None
    for s in re.finditer(r'\b%s\s*=\s*([^\n]*)' % re.escape(var), body[:pos]):
        last = s
    if last is None:
        return None
    t = last.group(1)
    m = re.match(r'ChooseRandomCreep\(\s*(-?\d+)\s*\)', t)
    if m:
        return ('level', int(m.group(1)))
    m = re.match(r'gg_rg_(\d+)\[\s*(\d+)\s*\]', t)
    if m:
        return ('cluster', int(m.group(1)), int(m.group(2)))
    if t.startswith('RandomDistChoose'):
        table = []
        begin = body.rfind('RandomDistReset', 0, last.start())
        for r in re.finditer(r'RandomDistAddItem\(\s*' + _ID + r'\s*,\s*(\d+)\s*\)', body[max(begin, 0):last.start()]):
            table.append((_script_id(r, 1), int(r.group(4))))
        return ('table', table) if begin >= 0 and table else None
    return None


def _drop_item_sets(body):
    out = []
    for block_entry in re.split(r'RandomDistReset\s*\(\s*\)', body)[1:]:
        end_pos = block_entry.find('RandomDistChoose')
        item_entries = []
        for m in RX_DROP_ITEM.finditer(block_entry[:end_pos] if end_pos >= 0 else block_entry):
            arg, chance = m.group(1).strip(), int(m.group(2))
            r = RX_ITEM_CLASS.match(arg)
            if r:
                level = int(r.group(2))
                if r.group(1) not in ITEM_CLASS_LETTER or not -1 <= level <= 15:
                    return None
                letter = '/' if level < 0 else chr(48 + level)
                item_entries.append((('Y%sI%s' % (ITEM_CLASS_LETTER[r.group(1)], letter)).encode('latin-1'), chance))
                continue
            if arg == '-1':
                item_entries.append((b'\x00' * 4, chance))
                continue
            r = re.match(_ID + r'$', arg)
            ident = _script_id(r, 1) if r else None
            if ident is None:
                return None
            item_entries.append((ident, chance))
        if item_entries:
            out.append(item_entries)
    return out


_VAR = r'(\w+)'
RXU_GOLD = re.compile(r'SetResourceAmount\(\s*' + _VAR + r'\s*,\s*(\d+)\s*\)')
RXU_RANGE = re.compile(r'SetUnitAcquireRange\(\s*' + _VAR + r'\s*,\s*([-+0-9.eE]+)\s*\)')
RXU_LIFE = re.compile(r'SetUnitState\(\s*' + _VAR + r'\s*,\s*UNIT_STATE_LIFE\s*,\s*([0-9.]+)\s*\*')
RXU_MANA = re.compile(r'SetUnitState\(\s*' + _VAR + r'\s*,\s*UNIT_STATE_MANA\s*,\s*([0-9.]+)\s*\)')
RXU_LEVEL = re.compile(r'SetHeroLevel\(\s*' + _VAR + r'\s*,\s*(\d+)')
RXU_ATTRIBUTE = re.compile(r'SetHero(Str|Agi|Int)\(\s*' + _VAR + r'\s*,\s*(\d+)')
RXU_ABILITY = re.compile(r'SelectHeroSkill\(\s*' + _VAR + r'\s*,\s*' + _ID)
RXU_INVENTORY = re.compile(r'UnitAddItemToSlotById\(\s*' + _VAR + r'\s*,\s*' + _ID + r'\s*,\s*(\d+)')
RXU_STARTUP = re.compile(r'IssueImmediateOrder\(\s*' + _VAR + r'\s*,\s*"unroot"\s*\)')
RXU_ACTION = re.compile(r'TriggerAddAction\(\s*\w+\s*,\s*(?:function\s+)?(\w+)\s*\)')
RXU_EVENT = re.compile(r'TriggerRegisterUnitEvent\(\s*\w+\s*,\s*' + _VAR + r'\s*,')
RXU_WAYGATE = re.compile(r'WaygateSetDestination\(\s*' + _VAR + r'\s*,\s*GetRectCenterX\(\s*(\w+)\s*\)')
RXU_TABLE = re.compile(r'ItemTable(\d+)_DropItems$')


def _of_variable(rx, segment, var, g=1):
    return [m for m in rx.finditer(segment) if not var or m.group(g) == var]


def _first(rx, segment, var, g=1):
    return next((m for m in rx.finditer(segment) if not var or m.group(g) == var), None)


def _real_or_none(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _unit_fields(segment, var, bodies, regions):
    u = {}
    m = _first(RXU_GOLD, segment, var)
    if m:
        u['gold'] = int(m.group(2))
    m = _first(RXU_RANGE, segment, var)
    if m and _real_or_none(m.group(2)) is not None:
        acquire_range = _num(m.group(2))
        if acquire_range == 200.0:
            u['campaign_info'] = True
        else:
            u['acquisition'] = acquire_range
    m = _first(RXU_LIFE, segment, var)
    if m and _real_or_none(m.group(2)) is not None:
        u['life_pct'] = int(round(float(m.group(2)) * 100))
    m = _first(RXU_MANA, segment, var)
    if m and _real_or_none(m.group(2)) is not None:
        u['mana'] = int(round(float(m.group(2))))
    m = _first(RXU_LEVEL, segment, var)
    if m:
        u['level'] = int(m.group(2))
    hero_attributes = [0, 0, 0]
    for m in _of_variable(RXU_ATTRIBUTE, segment, var, 2):
        hero_attributes[('Str', 'Agi', 'Int').index(m.group(1))] = int(m.group(3))
    if any(hero_attributes):
        u['hero_attributes'] = tuple(hero_attributes)
    abilities = []
    for m in _of_variable(RXU_ABILITY, segment, var):
        h = _script_id(m, 2)
        for k, (hid, _autocast, n) in enumerate(abilities):
            if hid == h:
                abilities[k] = (hid, 0, n + 1)
                break
        else:
            abilities.append((h, 0, 1))
    if abilities:
        u['abilities'] = abilities
    inventory = [(int(m.group(5)), _script_id(m, 2)) for m in _of_variable(RXU_INVENTORY, segment, var)]
    if inventory:
        u['inventory'] = inventory
    if _first(RXU_STARTUP, segment, var):
        u['uprooted'] = True
    m = RXU_ACTION.search(segment)
    if m and _first(RXU_EVENT, segment, var):
        t = RXU_TABLE.match(m.group(1))
        if t:
            u['item_table'] = int(t.group(1))
        elif m.group(1) in bodies:
            item_sets = _drop_item_sets(bodies[m.group(1)])
            if item_sets:
                u['item_sets'] = item_sets
    m = _first(RXU_WAYGATE, segment, var)
    if m and regions and regions.get(m.group(2)) is not None:
        u['waygate'] = regions[m.group(2)]
    return u


RX_ANY_FUNCTION = re.compile(r'function\s+([A-Za-z_]\w*)\b\s*[\(t]')


_LAST_MARKS = [None, ()]


def _function_marks(body_text, chosen=None):
    if _LAST_MARKS[0] is not body_text:
        out = []
        for m in RX_ANY_FUNCTION.finditer(body_text):
            j = m.start() - 1
            while j >= 0 and body_text[j] in ' \t':
                j -= 1
            if j >= 0 and body_text[j] not in ';\r\n':
                continue
            out.append((m.start(), m.group(1)))
        _LAST_MARKS[:] = [body_text, out]
    defined = _LAST_MARKS[1]
    return list(defined) if chosen is None else [x for x in defined if x[1] in chosen]


def _bodies_of(body_text):
    targets = _function_marks(body_text, UNIT_FUNCTIONS)
    if targets:
        bodies = _bodies_by_name(body_text)
        closure, work_queue = [], [n for _p, n in targets]
        while work_queue:
            n = work_queue.pop(0)
            if n in closure or n not in bodies:
                continue
            closure.append(n)
            work_queue += RX_SIMPLE_CALL.findall(bodies[n])
            work_queue += [c for c in RX_CREATE_CALL.findall(bodies[n]) if c in bodies]
        targets = _function_marks(body_text, set(closure))
    else:
        name_list = creation_skeleton(body_text).get('units')
        targets = _function_marks(body_text, set(name_list)) if name_list else []
    if not targets:
        return
    all_entries = [p for p, _n in _function_marks(body_text)]
    for begin, fname in targets:
        following = [p for p in all_entries if p > begin]
        yield fname, body_text[begin:following[0] if following else len(body_text)]


RX_PLAYER_ASSIGN = re.compile(r'=\s*Player\(\s*(\w+|\d+)\s*\)')
RX_TRAILING_VAR = re.compile(r'[A-Za-z_]\w*\s*$')


def player_assignments(body_text):
    out = []
    for m in RX_PLAYER_ASSIGN.finditer(body_text):
        p = m.start()
        v = RX_TRAILING_VAR.search(body_text, max(0, p - 512), p)
        if v:
            out.append((v.group(0).rstrip(), m.group(1)))
    return out


def _script_owner(body_text, neutral_players):
    map_path = {}
    for var, val in player_assignments(body_text):
        v = neutral_players.get(val.strip(), None)
        if v is None:
            try:
                v = int(val)
            except ValueError:
                v = None
        if v is not None:
            map_path.setdefault(var, set()).add(v)
    return dict((k, sorted(v)[0]) for k, v in map_path.items() if len(v) == 1)


def _owner(who, owners, neutral_players):
    if who.startswith('Player('):
        arg = who[7:].rstrip(')').strip()
        v = neutral_players.get(arg)
        if v is None:
            try:
                v = int(arg)
            except ValueError:
                v = None
        return v
    return owners.get(who)


def script_units(body_text, how_many=12, reforged=True, regions=None):
    if not body_text:
        return []
    body_text = flat_literals(body_text)
    neutral_players = neutral_owners(how_many, reforged)
    out = []
    start_player = dict((int(i), int(p)) for p, i in RX_START_PLAYER.findall(body_text))
    for m in RX_START.finditer(body_text):
        try:
            owner, x, y = int(m.group(1)), _num(m.group(2)), _num(m.group(3))
        except ValueError:
            continue
        out.append(
            {'id': b'sloc', 'x': x, 'y': y, 'rotation': 1.5 * 3.14159265358979, 'owner': start_player.get(owner, owner)}
        )
    bodies = _bodies_by_name(body_text)
    overall = _script_owner(body_text, neutral_players)
    goldmines = []
    for fname, body in _bodies_of(body_text):
        owners = dict(overall)
        owners.update(_script_owner(body, neutral_players))
        assignments = [(a.start(), a.group(1), a.group(2).strip()) for a in RX_PLAYER_VAR.finditer(body)]
        matches = sorted([(m.start(), False, m) for m in RX_CREATE_UNIT.finditer(body)] +
                         [(m.start(), True, m) for m in RX_GOLDMINE.finditer(body)], key=lambda a: a[0])
        for k, (_pos, goldmine, m) in enumerate(matches):
            if goldmine:
                ident, skin_id, xyz = b'ugol', None, (m.group(3), m.group(4), m.group(5))
            else:
                ident, skin_id, xyz = _script_id(m, 3), _script_id(m, 10), (m.group(7), m.group(8), m.group(9))
            who = m.group(2).strip()
            owner = _owner(who, owners, neutral_players)
            if owner is None and not who.startswith('Player('):
                before = [val for pos, var, val in assignments if var == who and pos < m.start()]
                if before:
                    owner = _owner('Player(%s)' % before[-1], owners, neutral_players)
            try:
                x, y, rot = _num(xyz[0]), _num(xyz[1]), _num(xyz[2])
            except ValueError:
                continue
            u = {'id': ident, 'x': x, 'y': y, 'rotation': rot * 3.14159265358979 / 180.0, 'owner': owner}
            if ident is None:
                origin = _random_source(body, m.start(), m.group(6)) if m.group(6) else None
                if origin is None:
                    continue
                u['id'] = RANDOM_BUILDING_ID if ('Buildings' in fname and origin[0] != 'level') else RANDOM_CREEP_ID
                if origin[0] == 'level':
                    u['random_creep'] = origin[1]
                elif origin[0] == 'cluster':
                    u['random_group'] = origin[1:]
                else:
                    u['random_table'] = origin[1]
            elif skin_id:
                u['skin_id'] = skin_id
            if owner is None:
                continue
            end_pos = matches[k + 1][0] if k + 1 < len(matches) else len(body)
            u.update(_unit_fields(body[m.end():end_pos], m.group(1), bodies, regions))
            g = RX_GG.match(m.group(1) or '')
            if g and _creation_of(g.group(1)) is not None:
                u['creation'] = _creation_of(g.group(1))
            (goldmines if goldmine else out).append(u)
    out += goldmines
    item_entries = (
        bodies.get('CreateAllItems') if 'CreateAllItems' in bodies else _bodies_of_role(body_text, 'item_entries')
    )
    for m in RX_CREATE_ITEM.finditer(item_entries or ''):
        ident = _script_id(m, 2)
        if ident is None:
            continue
        try:
            x, y = _num(m.group(6)), _num(m.group(7))
        except ValueError:
            continue
        it = {'id': ident, 'x': x, 'y': y, 'rotation': 1.5 * 3.14159265358979,
              'owner': neutral_players['PLAYER_NEUTRAL_PASSIVE'], 'item': True}
        skin_id = _script_id(m, 8)
        if skin_id:
            it['skin_id'] = skin_id
        g = RX_GG.match(m.group(1) or '')
        if g and _creation_of(g.group(1)) is not None:
            it['creation'] = _creation_of(g.group(1))
        out.append(it)
    in_use = set(u['creation'] for u in out if 'creation' in u)
    free = max(list(in_use) + [999 + len(out)]) + 1
    for i, u in enumerate(out):
        if 'creation' not in u and 1000 + i in in_use:
            u['creation'] = free
            free += 1
    return out


def _id4(x):
    return (x if isinstance(x, bytes) else str(x).encode('latin-1'))[:4].ljust(4, b'\x00')


def write_units_doo(units, version_num=7, subversion=9, skin=False):
    if (version_num, subversion) in UNITS_LAYOUTS:
        modern, cluster = units_layout_flags(version_num, subversion)
    else:
        modern, cluster = (version_num, subversion) != (7, 9), False
    short_record = (version_num, subversion) == (7, 9)
    out = [b'W3do' + struct.pack('<iiI', version_num, subversion, len(units))]
    for i, u in enumerate(units):
        ident = _id4(u['id'])
        start_location = ident == b'sloc'
        fixed_fields = start_location or bool(u.get('item'))
        out.append(ident)
        out.append(struct.pack('<i', 0))
        out.append(struct.pack('<3f', float(u['x']), float(u['y']), float(u.get('z', 0.0))))
        out.append(struct.pack('<f', float(u.get('rotation', 0.0))))
        out.append(struct.pack('<3f', 1.0, 1.0, 1.0))
        if skin:
            out.append(_id4(u['skin_id']) if u.get('skin_id') else ident)
        if cluster:
            out.append(struct.pack('<i', -1))
        out.append(bytes((2,)))
        out.append(struct.pack('<h', int(u.get('owner', 0))))
        out.append(struct.pack('<i', 1 if u.get('uprooted') else 0))
        if start_location:
            out.append(struct.pack('<ii', 0, 0))
        else:
            out.append(struct.pack('<ii', int(u.get('life_pct', -1)), int(u.get('mana', -1))))
        if modern:
            out.append(struct.pack('<i', int(u.get('item_table', -1))))
        item_sets = u.get('item_sets') or []
        out.append(struct.pack('<i', len(item_sets)))
        for c in item_sets:
            out.append(struct.pack('<i', len(c)) + b''.join(_id4(iid) +
                                                           struct.pack('<i', int(chance)) for iid, chance in c))
        out.append(struct.pack('<i', 0 if fixed_fields else int(u.get('gold', 12500))))
        if fixed_fields:
            acq = 0.0
        elif u.get('acquisition') is not None:
            acq = float(u['acquisition'])
        else:
            acq = -2.0 if u.get('campaign_info') else -1.0
        out.append(struct.pack('<f', acq))
        out.append(struct.pack('<i', 0 if fixed_fields else int(u.get('level', 1))))
        if modern:
            out.append(struct.pack('<3i', *[int(a) for a in (u.get('hero_attributes') or (0, 0, 0))]))
        inventory = u.get('inventory') or []
        out.append(struct.pack('<i', len(inventory)) + b''.join(
            struct.pack('<i', int(inv_slot)) + _id4(iid) for inv_slot, iid in inventory))
        abilities = u.get('abilities') or []
        out.append(struct.pack('<i', len(abilities)) + b''.join(
            _id4(hid) + struct.pack('<ii', int(auto), int(n)) for hid, auto, n in abilities))
        level = u.get('random_creep')
        if level is not None:
            out.append(struct.pack('<i', 0) + (int(level) & 0xFFFFFF).to_bytes(3, 'little') + b'\x00')
        elif u.get('random_group') is not None:
            out.append(struct.pack('<3i', 1, *[int(a) for a in u['random_group']]))
        elif u.get('random_table') is not None:
            table = u['random_table']
            out.append(struct.pack('<ii', 2, len(table)) + b''.join(
                _id4(uid) + struct.pack('<i', int(chance)) for uid, chance in table))
        elif short_record:
            out.append(struct.pack('<i', -1))
        else:
            out.append(struct.pack('<ii', 0, 1))
        out.append(struct.pack('<3i', int(u.get('color', -1)), int(u.get('waygate', -1)),
                               int(u.get('creation', 1000 + i))))
        if cluster:
            out.append(struct.pack('<ffi', 0.0, 0.0, 0))
    return b''.join(out)


FROM_SCRIPT = (('war3map.w3r', script_regions, write_w3r, 'region', 'regions', 'CreateRegions()'),
               ('war3map.w3c', cameras_from_script, write_w3c, 'camera', 'cameras', 'CreateCameras()'),
               ('war3mapUnits.doo', script_units, write_units_doo, 'unit', 'units',
                'CreateAllUnits()'),
               ('war3map.w3s', sounds_of_script, write_w3s_file, 'sound', 'sounds', 'InitSounds()'))


SCRIPT_FIELDS = ('ident', 'owner', 'skin_id', 'hp', 'mana', 'itp', 'set_items', 'level', 'hero_attributes', 'inventory',
                 'abilities', 'acq', 'uprooted', 'waygate', 'cluster', 'roll_angle', 'pitch', 'lights', 'angle',
                 'random_block')
def _field(r, field_id, o):
    start_location = r['ident'] == b'sloc'
    if field_id == 'z':
        return r['xyz'][2]
    if field_id == 'abilities':
        return [h for h in r['abilities'] if h[2] > 0]
    if field_id == 'set_items':
        return [c for c in r['set_items'] if any(i != b'\x00' * 4 for i, _chance in c)]
    if field_id == 'creation':
        return r['creation'] if 'creation' in o else None
    if field_id in ('hp', 'mana', 'acq', 'level'):
        return None if start_location else r[field_id]
    if field_id == 'start_location':
        return (r['hp'], r['mana'], r['acq'], r['level']) if start_location else None
    if field_id == 'waygate':
        return r['waygate'] if o.get('waygate') is not None else None
    if field_id == 'waygate_without_line':
        return None if o.get('waygate') is not None else r['waygate']
    if field_id == 'random_block':
        return (r['rnd'], r['block_entry']) if r['ident'] in (RANDOM_CREEP_ID, RANDOM_BUILDING_ID) else None
    if field_id in ('rnd', 'color', 'flags', 'variation', 'gold'):
        return None if r['ident'] in (RANDOM_CREEP_ID, RANDOM_BUILDING_ID) and field_id == 'rnd' else r[field_id]
    return r.get(field_id)

