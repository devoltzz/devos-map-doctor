# The StarWE/MemHack platform seal after the MPQ: turns the platform plugin off, so its map check cannot run, and decodes the platform models only the plugin could read.
import hashlib
import struct

from doctor.models import mhec
from doctor.mpq import mpqread
from doctor.mpq import mpqreplace


FILES = ('StarLua.lua', 'StarScreenFX.lua', 'Luamain.lua', 'ScreenFXNative.dll', 'StarIVFResources.lua',
         'StarLuaVideoResources.lua', 'StarScreenFXConfig.lua')
NGIS_BYTES = 260
PROLOGUES = (0x53, 0x55, 0x56, 0x57, 0x8b)
RET = 0xC3
REMEMBER_KEY = True


def _nothing(*_a, **_k):
    pass


def mpq_leftover(a):
    try:
        h = a.h
        end_pos = max(h.offset + h.hash_pos + a.hash_n * 16, h.offset + h.block_pos + a.block_n * 16)
        total = len(a.d)
        if not 0 <= end_pos < total:
            return None
        return total - end_pos
    except Exception:
        return None


def blizzard_signature(tail):
    return len(tail) == NGIS_BYTES and (tail[:4] == b'NGIS' or tail[-4:] == b'NGIS')


def find_plugin(a, minimum=2 << 20, maximum=8 << 20):
    for bi, (off, cs, fs, fl) in enumerate(a.blocks):
        if not (fl & 0x80000000) or bi in (0xFFFFFFFE, 0xFFFFFFFF) or not (minimum <= fs <= maximum):
            continue
        try:
            d = bytes(a._read_uncached('', bi))
        except Exception:
            continue
        if not d or d[:2] != b'MZ' or b'MemHackLoader.dll' not in d or b'main_init' not in d:
            continue
        try:
            rva, export_offset, former_id = exports_of(d, 'main_init')
        except ValueError:
            continue
        return {'bi': bi, 'byte_size': len(d), 'sha256': hashlib.sha256(d).hexdigest(), 'dll': d,
                'export_rva': rva, 'export_off': export_offset, 'export_byte': former_id}
    return None


def _sections(d):
    if len(d) < 0x40 or d[:2] != b'MZ':
        raise ValueError('not a PE')
    e = struct.unpack_from('<I', d, 0x3c)[0]
    if d[e:e + 4] != b'PE\x00\x00':
        raise ValueError('PE without a signature')
    nsec = struct.unpack_from('<H', d, e + 6)[0]
    opt = struct.unpack_from('<H', d, e + 20)[0]
    only_problems = e + 24 + opt
    out = []
    for i in range(nsec):
        s = d[only_problems + i * 40:only_problems + (i + 1) * 40]
        if len(s) < 40:
            break
        nn = s[:8].rstrip(b'\x00').decode('latin-1')
        vs, current_val, rs, ro = struct.unpack_from('<IIII', s, 8)
        out.append((nn, current_val, vs, ro, rs))
    return e, opt, out


def _rva_to_offset(sections, rva):
    for _n, current_val, vs, ro, rs in sections:
        if current_val <= rva < current_val + max(vs, rs):
            return ro + (rva - current_val)
    return None


def exports_of(d, fname):
    e, _opt, sections = _sections(d)
    dirs = e + 24 + 96
    if len(d) < dirs + 8:
        raise ValueError('PE without directories')
    export_va, export_size = struct.unpack_from('<II', d, dirs)
    if not export_va:
        raise ValueError('PE without an export table')
    base = _rva_to_offset(sections, export_va)
    if base is None:
        raise ValueError('export table outside the sections')
    n_funcs = struct.unpack_from('<I', d, base + 20)[0]
    n_names = struct.unpack_from('<I', d, base + 24)[0]
    func_rva = struct.unpack_from('<I', d, base + 28)[0]
    names_rva = struct.unpack_from('<I', d, base + 32)[0]
    ord_rva = struct.unpack_from('<I', d, base + 36)[0]
    of_names = _rva_to_offset(sections, names_rva)
    of_ord = _rva_to_offset(sections, ord_rva)
    of_func = _rva_to_offset(sections, func_rva)
    if None in (of_names, of_ord, of_func):
        raise ValueError('export table cut short')
    for i in range(min(n_names, 4096)):
        rva_name = struct.unpack_from('<I', d, of_names + i * 4)[0]
        of_name = _rva_to_offset(sections, rva_name)
        if of_name is None:
            continue
        end_pos = d.find(b'\x00', of_name, of_name + 256)
        if end_pos < 0:
            continue
        if d[of_name:end_pos].decode('latin-1') != fname:
            continue
        ordinal = struct.unpack_from('<H', d, of_ord + i * 2)[0]
        if ordinal >= n_funcs:
            break
        rva = struct.unpack_from('<I', d, of_func + ordinal * 4)[0]
        off = _rva_to_offset(sections, rva)
        if off is None or off >= len(d):
            break
        return rva, off, d[off]
    raise ValueError('the export "%s" does not exist' % fname)


def detect_ntfs(a):
    n = mpq_leftover(a)
    if not n or n > (1 << 20):
        return None
    tail = bytes(a.d[len(a.d) - n:])
    if blizzard_signature(tail):
        return None
    file_set = [fname for fname in FILES if a.find(fname)]
    plugin = find_plugin(a)
    if plugin and plugin.get('dll') and REMEMBER_KEY:
        try:
            mhec.store_key(mhec.plugin_key(plugin['dll']))
        except Exception:
            pass
    if not plugin or plugin.get('export_byte') == RET:
        return None
    info = {'seal': n, 'sha256': hashlib.sha256(tail).hexdigest(), 'file_set': file_set}
    if plugin:
        plugin.pop('dll', None)
        info['plugin'] = plugin
    return info


def unbind(file_path, output, info, log=_nothing, models=True):
    p = (info or {}).get('plugin') or {}
    bi = p.get('bi')
    if bi is None:
        raise ValueError('the map does not have the MemHackLoader plugin')
    a = mpqread.Archive(file_path)
    dll = bytes(a._read_uncached('', bi))
    if not dll:
        raise ValueError('block %d of the plugin does not read' % bi)
    rva, off, former_id = exports_of(dll, 'main_init')
    if former_id not in PROLOGUES:
        raise ValueError('the plugin main_init does not start with a known prologue (0x%02X)' % former_id)
    new = bytearray(dll)
    new[off] = RET
    log('turning the plugin off: main_init at RVA 0x%X (byte 0x%02X -> 0x%02X)' % (rva, former_id, RET))
    replacements = [(bi, bytes(new), a.unnamed_key(bi) if a.blocks[bi][3] & mpqread.FLAG_ENCRYPT else None)]
    mod = {'total': 0, 'decoded_count': 0, 'failures': [], 'hash_key': None}
    if models:
        hash_key = mhec.plugin_key(dll)
        mod['hash_key'] = hash_key['sha256'] if hash_key else None
        if hash_key is None:
            log('the plugin carries no model key: the MHEC models stay as they are')
        log('decoding the MHEC models')
        ms, failures = mhec.decode_mhec_blocks(a, hash_key, log)
        replacements += [t for t in ms if t[0] != bi]
        mod.update(total=len(ms) + len(failures), decoded_count=len(ms), failures=failures)
    del a
    replaced = mpqreplace.swap_many(file_path, replacements, output)
    bad_ones = [f['bi'] for f in replaced if not f.get('ok')]
    if bad_ones:
        raise RuntimeError('swapping blocks %s failed' % bad_ones[:10])
    r = replaced[0]
    b = mpqread.Archive(output)
    read_value = bytes(b._read_uncached('', r['bi']))
    if not read_value or read_value[off] != RET:
        raise RuntimeError('block %d of the output does not have main_init turned off' % r['bi'])
    return {'bi': r['bi'], 'block_list': [f['bi'] for f in replaced],
            'sha256_antes': hashlib.sha256(dll).hexdigest(),
            'sha256_depois': hashlib.sha256(read_value).hexdigest(), 'export_rva': rva, 'export_off': off,
            'byte_before': former_id, 'byte_after': RET, 'in_place': bool(r.get('in_place')), 'models': mod}


def report(info, done=None):
    info = info or {}
    line_list = []
    seal = info.get('seal') or 0
    if seal:
        line_list.append('%s after the archive end (not a Blizzard signature): the platform signature footer.'
                         % ('%d B' % seal))
    if info.get('plugin'):
        p = info['plugin']
        line_list.append('MemHackLoader.dll (block %d, %d B): the StarWE/MemHack runtime; its main_init is the entry.'
                         % (p.get('bi'), p.get('byte_size') or 0))
    if info.get('file_set'):
        line_list.append('Platform files: %s.' % ', '.join(info['file_set']))
    if done:
        line_list.append('main_init of the plugin turned into ret (RVA 0x%X, byte 0x%02X -> 0x%02X); the plugin never '
                         'starts, so the platform check and its failure path cannot run.'
                         % (done['export_rva'], done['byte_before'], done['byte_after']))
        m = done.get('models') or {}
        if m.get('total'):
            line_list.append('%d of %d platform-encoded models (MHEC) decoded to plain MDX, since only the plugin read '
                             'them.' % (m['decoded_count'], m['total']))
            if m.get('failures'):
                line_list.append('%d models could not be decoded and stay MHEC (they will not show in game).'
                                 % len(m['failures']))
    return line_list
