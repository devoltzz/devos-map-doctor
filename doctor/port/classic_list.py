# What the classic game needs to show a map in its map list (the HM3W header in front of the archive, the length of the path), and the port output written that way.
import os
import struct

from doctor.mpq import mpqlib


B = chr(92)
HM3W = b'HM3W'
HEADER_READ = 0x7C
NAME_MAX = HEADER_READ - 8 - 1 - 8
PATH_LIMITS = (((1, 24, 0), 0x36), ((1, 28, 0), 0xDE))
def _key(tgt):
    from doctor.data import wc3_versions
    return wc3_versions._key(tgt)


def path_limit(tgt):
    out = PATH_LIMITS[0][1]
    try:
        k = tuple(_key(tgt))
    except Exception:
        return out
    for begin, lim in PATH_LIMITS:
        if k >= begin:
            out = lim
    return out


def long_name(file_name, tgt):
    lim = path_limit(tgt)
    n = len('Maps' + B + os.path.basename(file_name))
    if n < lim:
        return None
    return ('the file name is too long for the %s map list: "Maps\\" plus the folder and the file name must stay under '
            '%d characters, and here it is already %d in the Maps folder itself. Rename the file shorter or the game '
            'will not list it' % (tgt, lim, n))


def _hm3w_ok(d):
    return len(d) >= 8 and d[:4] == HM3W and struct.unpack_from('<I', d, 4)[0] == 0


def problems(file_path):
    out = []
    sz = os.path.getsize(file_path)
    with open(file_path, 'rb') as f:
        d = f.read(min(sz, 1 << 20))
    h, skipped = mpqlib.find_header(d, file_path, sz)
    if h is None:
        h, skipped = mpqlib.file_header(file_path)
    if not _hm3w_ok(d):
        out.append(
            (
                'hm3w',
                'the file does not start with the 512 byte map header (HM3W) the classic game reads to list '
                'the map%s' % (' (the archive starts at byte 0)' if d[:4] == b'MPQ\x1a' else ''),
            )
        )
    if h is None:
        out.append(('header_text', 'no MPQ header the game opens'))
        return out
    error_list = []
    if h.offset < 0x200 or h.offset % 0x200:
        error_list.append('at 0x%X' % h.offset)
    if h.header_size != 0x20:
        error_list.append('header size 0x%08X' % h.header_size)
    if h.version != 0:
        error_list.append('format %d' % h.version)
    if h.archive_size != sz - h.offset:
        error_list.append('archive size 0x%X of 0x%X' % (h.archive_size, sz - h.offset))
    if error_list:
        out.append(
            ('header_text', 'the MPQ header is not the plain one after the map header (%s)' % ', '.join(error_list))
        )
    if any(o < h.offset for o, _w in skipped):
        out.append(('fake_list', 'a fake MPQ header before the real one'))
    return out


def _hm3w_name(header):
    i = header.find(b'\0', 8)
    return header[8:i] if i > 8 else b''


def human_players(w3i_bytes):
    from doctor.data import w3i
    try:
        m = w3i.parse(w3i_bytes)
    except Exception:
        try:
            m = w3i.parse_tolerant(w3i_bytes)
        except Exception:
            return None
    return sum(1 for p in m.get('players') or [] if p.get('type') == 1)


def _adjust_hm3w(file_path):
    from doctor.mpq import mpqread
    a = mpqread.Archive(file_path)
    try:
        hum = human_players(a.read('war3map.w3i'))
    except Exception:
        hum = None
    del a
    out = {'name_cut': False, 'n_players': None}
    with open(file_path, 'r+b') as f:
        header = f.read(0x200)
        fname = _hm3w_name(header)
        flags, n_players = struct.unpack_from('<iI', header, 8 + len(fname) + 1)
        short_record = fname
        if len(fname) > NAME_MAX:
            short_record = fname[:NAME_MAX]
            while short_record and (short_record[-1] & 0xC0) == 0x80:
                short_record = short_record[:-1]
            if short_record and short_record[-1] >= 0xC0:
                short_record = short_record[:-1]
            out['name_cut'] = True
        if hum is not None and hum != n_players:
            out['n_players'] = (n_players, hum)
            n_players = hum
        if out['name_cut'] or out['n_players']:
            new = HM3W + b'\0' * 4 + short_record + b'\0' + struct.pack('<iI', flags, n_players)
            f.seek(0)
            f.write(new + b'\0' * (0x200 - len(new)))
    return out


def prepare(file_path, tgt=None, log=print):
    before = problems(file_path)
    details = {'before': [c for c, _t in before], 'done': None, 'after_diag': []}
    if not before:
        return details
    import contextlib
    import io
    from doctor.mpq import mpqdoctor
    from doctor.mpq import mpqread
    from doctor.fix import unprotect
    a = mpqread.Archive(file_path)
    name_list = [] if mpqdoctor.virtual_tables(a) else unprotect.map_names(a)
    del a
    tmp = file_path + '.list.w3x'
    fx = {}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out = mpqdoctor.fix(file_path, tmp, name_list=name_list, clean_alias=True, prefix_hm3w=True, hide_junk=True,
                                hide_copies=True, report=fx)
        tally = fx.get('content') or {}
        if out is None or not os.path.isfile(tmp):
            raise RuntimeError('the archive fix wrote nothing')
        if tally.get('different'):
            raise RuntimeError('the archive fix changed %d file(s)' % len(tally['different']))
        adjustment = _adjust_hm3w(tmp) if fx.get('hm3w') in ('prefixed', 'written') else {}
        after_diag = problems(tmp)
        if after_diag:
            raise RuntimeError('still: %s' % '; '.join(t for _c, t in after_diag))
        os.replace(tmp, file_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    details['done'] = {'hm3w': fx.get('hm3w'), 'fields': [(c, a_, d_) for c, a_, d_ in fx.get('fields') or []],
                       'junk': fx.get('junk_blocks', 0), 'alias': fx.get('deleted_aliases', 0),
                       'fake_list': fx.get('fake_zeroed', 0), 'name_cut': adjustment.get('name_cut', False),
                       'n_players': adjustment.get('n_players')}
    log('classic list: %s' % details['done'])
    return details


def line_list(details, tgt):
    f = (details or {}).get('done')
    if not f:
        return []
    L = []
    if f.get('hm3w') in ('prefixed', 'written'):
        L.append('- the 512 byte map header the classic game reads to list a map (HM3W: name, flags, players) written '
                 'in front of the archive: the map had none, and %s leaves such a map out of its map lists (single '
                 'player and LAN)' % tgt)
    if f.get('name_cut'):
        L.append('- the map name in that header cut to %d bytes (the game reads only the first 124 bytes of it)'
                 % NAME_MAX)
    fields = [c for c in f.get('fields') or [] if c[0] != 'dwArchiveSize']
    if fields:
        L.append('- the archive header written as the classic game writes it: %s' % ', '.join(
            '%s 0x%X -> 0x%X' % c for c in fields))
    n = (f.get('junk') or 0) + (f.get('alias') or 0)
    if n:
        L.append('- %d fake file entr%s of a protector taken out of the archive tables (the game never read them)'
                 % (n, 'y' if n == 1 else 'ies'))
    if f.get('fake_list'):
        L.append('- %d fake archive header(s) of a protector before the real one turned off (the game skipped them)'
                 % f['fake_list'])
    return L
