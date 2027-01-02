# Runs the hot name search, the numbered name candidates, the icon twins, the path-prefix literals, the lookup and cross-directory scan, the object-file scrambled-ID scan, the SLK model column and Buttonpos line kernels and the static analysis of runtime_names.file_names in Blood (native/blood_kernels) when its library is there; the same results as the Python without it.
import collections
import ctypes
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PACKAGE = os.path.join(ROOT, 'common', 'native', 'blood_kernels')
DLL = 'blood_kernels.so' if sys.platform.startswith('linux') else 'blood_kernels.dll'
_LOADED_DLL = [None]
_SYMBOLS = ('bk_ids_embaralhados', 'bk_names_initial')
_SIMBOLOS_OPCIONAIS = ('bk_runtime_static', 'bk_obj_le', 'bk_obj_escreve', 'bk_names_lookup',
                        'bk_names_varredura', 'bk_names_numerados', 'bk_names_icones', 'bk_prefixos_caminho',
                        'bk_slk_modelos', 'bk_buttonpos_completa')


def _paths():
    out = [os.environ.get('DOCTOR_BLOOD') or '', os.path.join(HERE, DLL),
           os.path.join(ROOT, 'common', 'cache', 'blood_kernels', DLL)]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('DOCTOR_BLOOD') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    for fname in _SYMBOLS:
                        f = getattr(dll, fname)
                        f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]
                        f.restype = ctypes.c_int64
                    for fname in _SIMBOLOS_OPCIONAIS:
                        try:
                            f = getattr(dll, fname)
                        except AttributeError:
                            continue
                        f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]
                        f.restype = ctypes.c_int64
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0] or None


def has_library():
    return _dll() is not None


def tem_runtime_static():
    dll = _dll()
    return bool(dll and hasattr(dll, 'bk_runtime_static'))


def _call(dll, fname, req):
    f = getattr(dll, fname)
    sz = max(256, len(req) + 64)
    while True:
        out = ctypes.create_string_buffer(sz)
        r = f(bytes(req), len(req), out, sz)
        if r >= 0:
            return out.raw[:r]
        if r == -1:
            sz *= 2
            continue
        if r < -1 and -r > sz:
            sz = -r
            continue
        return None


def scrambled_ids(file_set, script):
    dll = _dll()
    if not dll:
        return None
    req = bytearray(struct.pack('<I', len(file_set)))
    for level, d in file_set:
        req += struct.pack('<II', 1 if level else 0, len(d)) + d
    script = script or b''
    req += struct.pack('<I', len(script)) + script
    raw = _call(dll, 'bk_ids_embaralhados', req)
    if raw is None or len(raw) < 12:
        return None
    status, scrambled, sums = struct.unpack('<III', raw[:12])
    if status == 0:
        return (scrambled, sums)
    return None


def names_initial(pairs, keys, extras, prefixes, exts, cap):
    dll = _dll()
    if not dll:
        return None
    req = bytearray(struct.pack('<I', len(pairs)))
    for h1, h2 in pairs:
        req += struct.pack('<II', h1, h2)
    for listing in (keys, extras, prefixes, exts):
        req += struct.pack('<I', len(listing))
        for b in listing:
            req += struct.pack('<I', len(b)) + b
    req += struct.pack('<I', cap)
    raw = _call(dll, 'bk_names_initial', req)
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0:
        return None
    p, out = 8, []
    for _ in range(n):
        if p + 4 > len(raw):
            return None
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line > len(raw):
            return None
        out.append(raw[p:p + line])
        p += line
    return out


def icon_names(pairs, images):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_names_icones'):
        return None
    req = bytearray(struct.pack('<I', len(pairs)))
    for h1, h2 in pairs:
        req += struct.pack('<II', h1, h2)
    req += struct.pack('<I', len(images))
    for b in images:
        if not isinstance(b, (bytes, bytearray)):
            b = str(b).encode('utf-8', 'surrogateescape')
        req += struct.pack('<I', len(b)) + b
    raw = _call(dll, 'bk_names_icones', req)
    if raw is None or len(raw) < 12:
        return None
    status, n, total = struct.unpack('<III', raw[:12])
    if status != 0:
        return None
    p, out = 12, []
    for _ in range(n):
        if p + 4 > len(raw):
            return None
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line > len(raw):
            return None
        out.append(raw[p:p + line])
        p += line
    return (total, out) if p == len(raw) else None


def numbered_names(pairs, prefixes, exts):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_names_numerados'):
        return None
    req = bytearray(struct.pack('<I', len(pairs)))
    for h1, h2 in pairs:
        req += struct.pack('<II', h1, h2)
    for listing in (prefixes, exts):
        req += struct.pack('<I', len(listing))
        for b in listing:
            req += struct.pack('<I', len(b)) + b
    raw = _call(dll, 'bk_names_numerados', req)
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0:
        return None
    p, out = 8, []
    for _ in range(n):
        if p + 4 > len(raw):
            return None
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line > len(raw):
            return None
        out.append(raw[p:p + line])
        p += line
    return out if p == len(raw) else None


def path_prefixes_kernel(data_bytes):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_prefixos_caminho'):
        return None
    raw = _call(dll, 'bk_prefixos_caminho', bytes(data_bytes))
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0:
        return None
    p, out = 8, []
    for _ in range(n):
        if p + 4 > len(raw):
            return None
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line > len(raw):
            return None
        out.append(raw[p:p + line])
        p += line
    return out if p == len(raw) else None


def names_lookup(pairs, name_list):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_names_lookup'):
        return None
    req = bytearray(struct.pack('<I', len(pairs)))
    for h1, h2 in pairs:
        req += struct.pack('<II', h1, h2)
    req += struct.pack('<I', len(name_list))
    for b in name_list:
        req += struct.pack('<I', len(b)) + b
    raw = _call(dll, 'bk_names_lookup', req)
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0 or len(raw) != 8 + 4 * n:
        return None
    return list(struct.unpack('<%dI' % n, raw[8:])) if n else []


def names_scan(pairs, bases, folders, existing, cap):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_names_varredura'):
        return None
    req = bytearray(struct.pack('<I', len(pairs)))
    for h1, h2 in pairs:
        req += struct.pack('<II', h1, h2)
    for listing in (bases, folders, existing):
        req += struct.pack('<I', len(listing))
        for b in listing:
            req += struct.pack('<I', len(b)) + b
    req += struct.pack('<I', cap)
    raw = _call(dll, 'bk_names_varredura', req)
    if raw is None or len(raw) < 12:
        return None
    status, n, done = struct.unpack('<III', raw[:12])
    if status != 0 or len(raw) != 12 + 8 * n:
        return None
    hits = [struct.unpack_from('<II', raw, 12 + 8 * i) for i in range(n)]
    return hits, done


def runtime_static(stream, natives, max_depth=6, max_templates=200):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_runtime_static'):
        return None
    req = bytearray(struct.pack('<I', len(stream)))
    req += stream
    req += struct.pack('<II', max_depth, max_templates)
    req += struct.pack('<I', len(natives))
    for fname, pairs in natives:
        nb = fname if isinstance(fname, bytes) else fname.encode('ascii')
        req += struct.pack('<I', len(nb)) + nb
        req += struct.pack('<I', len(pairs))
        for idx, kind in pairs:
            req += struct.pack('<II', idx, kind)
    raw = _call(dll, 'bk_runtime_static', req)
    nraw = len(raw) if raw is not None else 0
    if raw is None or nraw < 8:
        return None
    try:
        u = struct.Struct('<I').unpack_from
        pos = 0
        if u(raw, 0)[0] != 0:
            return None
        unresolved = u(raw, 4)[0]
        pos = 8

        def blob_list(pos, raw=raw, nraw=nraw, u=u):
            if pos + 4 > nraw:
                raise IndexError
            k = u(raw, pos)[0]
            pos += 4
            out = []
            for _ in range(k):
                if pos + 4 > nraw:
                    raise IndexError
                txt_ln = u(raw, pos)[0]
                pos += 4
                if pos + txt_ln > nraw:
                    raise IndexError
                out.append(raw[pos:pos + txt_ln])
                pos += txt_ln
            return out, pos

        lits, pos = blob_list(pos)
        if pos + 4 > nraw:
            raise IndexError
        nl = u(raw, pos)[0]
        pos += 4
        literals = []
        for _ in range(nl):
            if pos + 4 > nraw:
                raise IndexError
            txt_ln = u(raw, pos)[0]
            pos += 4
            if pos + txt_ln > nraw:
                raise IndexError
            name = raw[pos:pos + txt_ln]
            pos += txt_ln
            if pos + 8 > nraw:
                raise IndexError
            native = u(raw, pos)[0]
            kind = u(raw, pos + 4)[0]
            pos += 8
            if pos + 4 > nraw:
                raise IndexError
            txt_ln = u(raw, pos)[0]
            pos += 4
            if pos + txt_ln > nraw:
                raise IndexError
            fname_src = raw[pos:pos + txt_ln]
            pos += txt_ln
            if pos + 4 > nraw:
                raise IndexError
            line_src = u(raw, pos)[0]
            pos += 4
            literals.append((name, native, kind, fname_src, line_src))
        if pos + 4 > nraw:
            raise IndexError
        n_ground = u(raw, pos)[0]
        pos += 4
        ground = []
        for _ in range(n_ground):
            if pos + 4 > nraw:
                raise IndexError
            txt_ln = u(raw, pos)[0]
            pos += 4
            if pos + txt_ln > nraw:
                raise IndexError
            src = raw[pos:pos + txt_ln]
            pos += txt_ln
            if pos + 8 > nraw:
                raise IndexError
            native = u(raw, pos)[0]
            kind = u(raw, pos + 4)[0]
            pos += 8
            if pos + 4 > nraw:
                raise IndexError
            txt_ln = u(raw, pos)[0]
            pos += 4
            if pos + txt_ln > nraw:
                raise IndexError
            fname_src = raw[pos:pos + txt_ln]
            pos += txt_ln
            if pos + 8 > nraw:
                raise IndexError
            line_src = u(raw, pos)[0]
            how = u(raw, pos + 4)[0]
            pos += 8
            ground.append((src, native, kind, fname_src, line_src, how))
        if pos != nraw:
            return None
    except (IndexError, struct.error):
        return None
    return {'unresolved': unresolved, 'lits': lits, 'literals': literals, 'ground': ground}


class CacheBytes(object):
    def __init__(self, max_bytes=24 << 20, max_items=48):
        self._record_items = collections.OrderedDict()
        self._bytes = 0
        self._max_bytes = max_bytes
        self._max_items = max_items

    def cache_get(self, hash_key):
        v = self._record_items.get(hash_key)
        if v is not None:
            self._record_items.move_to_end(hash_key)
        return v

    def saved(self, hash_key, field_value):
        if hash_key in self._record_items:
            return
        sz = len(hash_key[0]) + 64
        if sz > self._max_bytes:
            return
        self._record_items[hash_key] = field_value
        self._bytes += sz
        while len(self._record_items) > self._max_items or (
            self._bytes > self._max_bytes and len(self._record_items) > 0
        ):
            k, _v = self._record_items.popitem(last=False)
            self._bytes -= len(k[0]) + 64

    def clean(self):
        self._record_items.clear()
        self._bytes = 0

    def byte_size(self):
        return len(self._record_items), self._bytes


_OBJ_CACHE = [None]


def register_object_cache(fn):
    _OBJ_CACHE[0] = fn


def objects_to_objbin(data, has_levels):
    fn = _OBJ_CACHE[0]
    if fn is None:
        return None
    try:
        return fn(data, has_levels)
    except Exception:
        return None


def obj_le(data, with_levels, with_end):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_obj_le') or len(data) > 0xFFFFFFFF:
        return None
    flags = (1 if with_levels else 0) | (2 if with_end else 0)
    req = struct.pack('<II', flags, len(data)) + data
    return _call(dll, 'bk_obj_le', req)


def slk_models(x_id, x_file, line_list):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_slk_modelos'):
        return None
    if not isinstance(x_id, int) or not isinstance(x_file, int) or x_id < 0 or x_file < 0:
        return None
    try:
        line_list = list(line_list)
        if any(not isinstance(line, str) or '\n' in line for line in line_list):
            return None
        data = '\n'.join(line_list).encode('utf-8', 'surrogateescape')
    except Exception:
        return None
    if len(data) > 0xFFFFFFFF:
        return None
    req = struct.pack('<III', x_id, x_file, len(data)) + data
    raw = _call(dll, 'bk_slk_modelos', req)
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0:
        return None
    p, out = 8, {}
    for _ in range(n):
        if p + 4 > len(raw):
            return None
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line + 4 > len(raw):
            return None
        k = raw[p:p + line].decode('utf-8', 'surrogateescape')
        p += line
        line = struct.unpack('<I', raw[p:p + 4])[0]
        p += 4
        if p + line > len(raw):
            return None
        out[k] = raw[p:p + line].decode('utf-8', 'surrogateescape')
        p += line
    return out if p == len(raw) else None


def buttonpos_complete(line_list):
    dll = _dll()
    if not dll or not hasattr(dll, 'bk_buttonpos_completa'):
        return None
    try:
        line_list = list(line_list)
        if any(not isinstance(line, str) or '\n' in line for line in line_list):
            return None
        data = '\n'.join(line_list).encode('utf-8', 'surrogateescape')
    except Exception:
        return None
    if len(data) > 0xFFFFFFFF:
        return None
    req = struct.pack('<I', len(data)) + data
    raw = _call(dll, 'bk_buttonpos_completa', req)
    if raw is None or len(raw) < 8:
        return None
    status, n = struct.unpack('<II', raw[:8])
    if status != 0:
        return None
    p, out = 8, []
    for _ in range(n):
        if p + 8 > len(raw):
            return None
        idx, line = struct.unpack('<II', raw[p:p + 8])
        p += 8
        if p + line > len(raw):
            return None
        out.append((idx, raw[p:p + line].decode('utf-8', 'surrogateescape')))
        p += line
    return out if p == len(raw) else None


def blood_mod():
    b = os.environ.get('BLOOD_BIN') or shutil.which('blood')
    if b:
        return b
    for p in (os.path.join(os.path.expanduser('~'), '.blood', 'bin', 'blood'),
              os.path.join(os.path.expanduser('~'), '.blood', 'bin', 'blood.exe')):
        if os.path.isfile(p):
            return p
    raise SystemExit('blood_native: no blood compiler (https://github.com/anomalyco/blood)')


def compiles(output=None, linux=False):
    folder = output or os.path.join(ROOT, 'common', 'cache', 'blood_kernels')
    os.makedirs(folder, exist_ok=True)
    targets = [(None, DLL)]
    if linux and os.name == 'nt':
        targets.append(('linux-x64', 'blood_kernels.so'))
    for tgt, fname in targets:
        cmd = [blood_mod(), 'build', '--emit', 'cdylib', '-o', os.path.join(folder, fname)]
        if tgt:
            cmd[2:2] = ['--target', tgt]
        r = subprocess.run(cmd, cwd=PACKAGE, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('blood_native: blood stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        print('blood_native:', os.path.join(folder, fname))
    return folder
