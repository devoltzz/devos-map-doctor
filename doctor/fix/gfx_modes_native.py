# Runs the path, object, SLK, profile-text and three-mode scan kernels of modos_graficos in native code (native/modos_graficos, Rust) when its library is there; the same results as the Python without it.
import ctypes
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile


HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.normpath(os.path.join(HERE, '..', 'native', 'gfx_modes'))
DLL = 'modos_graficos.so' if sys.platform.startswith('linux') else 'modos_graficos.dll'
VERSION = 1
MODES = ('sd', 'hd', 'de')

OP_NORM = 1
OP_FORMS = 2
OP_MODEL_PATHS = 3
OP_OBJECTS = 4
OP_SLK_ROWS = 5
OP_ANALYSE = 6
OP_OBJECT_REFS = 7
OP_INI_FILES = 8

_LOADED_DLL = [None]
_DLL_PATH = [None]


def _paths():
    out = [os.environ.get('GFX_MODES_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.normpath(os.path.join(HERE, '..', 'cache', 'gfx_modes', DLL))]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('GFX_MODES_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.mg_versao.restype = ctypes.c_uint32
                    if dll.mg_versao() != VERSION:
                        continue
                    dll.mg_call.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                                            ctypes.c_size_t]
                    dll.mg_call.restype = ctypes.c_int64
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                _DLL_PATH[0] = p
                break
    return _LOADED_DLL[0] or None


def available():
    return _dll() is not None


def file_path():
    _dll()
    return _DLL_PATH[0]


def _call(op, req):
    dll = _dll()
    if not dll:
        return None
    sz = max(256, len(req) + 128)
    while True:
        out = ctypes.create_string_buffer(sz)
        n = dll.mg_call(op, req, len(req), ctypes.cast(out, ctypes.c_void_p), sz)
        if n >= 0:
            return out.raw[:n]
        if n == -1:
            sz *= 2
            if sz > (1 << 30):
                return None
            continue
        return None


def _pk(b):
    return struct.pack('<I', len(b)) + b


class _R(object):
    __slots__ = ('b', 'p')

    def __init__(self, b):
        self.b, self.p = b, 0

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def u32(self):
        v = struct.unpack_from('<I', self.b, self.p)[0]
        self.p += 4
        return v

    def bytes(self):
        n = self.u32()
        v = self.b[self.p:self.p + n]
        if len(v) != n:
            raise ValueError('short response')
        self.p += n
        return v


def _ascii(s):
    return isinstance(s, str) and s.isascii()


def norm(path):
    if not _ascii(path):
        return None
    raw = _call(OP_NORM, _pk(path.encode('ascii')))
    if raw is None or len(raw) < 4:
        return None
    try:
        return _R(raw).bytes().decode('ascii')
    except (ValueError, struct.error, UnicodeDecodeError):
        return None


def forms(path, windows=None):
    if not _ascii(path):
        return None
    if windows is None:
        windows = os.name == 'nt'
    raw = _call(OP_FORMS, bytes([1 if windows else 0]) + _pk(path.encode('ascii')))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        return [r.bytes().decode('ascii') for _ in range(n)]
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def model_paths_many(items, windows=None):
    if windows is None:
        windows = os.name == 'nt'
    req = bytearray()
    req.append(1 if windows else 0)
    req += struct.pack('<I', len(items))
    for field, value, nvar in items:
        if not isinstance(field, str) or not isinstance(value, str):
            return None
        if nvar is not None:
            if not isinstance(nvar, int) or isinstance(nvar, bool) or nvar < -(1 << 63) or nvar >= (1 << 63):
                return None
        req += _pk(field.encode('utf-8', 'surrogateescape'))
        req += _pk(value.encode('utf-8', 'surrogateescape'))
        if nvar is None:
            req.append(0)
        else:
            req.append(1)
            req += struct.pack('<q', nvar)
    raw = _call(OP_MODEL_PATHS, bytes(req))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        out = []
        for _ in range(n):
            st = r.u8()
            if st == 1:
                out.append(None)
            elif st == 0:
                m = r.u32()
                out.append([r.bytes().decode('ascii') for _ in range(m)])
            else:
                return None
        return out if len(out) == len(items) else None
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def model_paths(field, value, nvar=None, windows=None):
    r = model_paths_many([(field, value, nvar)], windows)
    return None if r is None or r[0] is None else r[0]


def objects(data, levels):
    if not isinstance(data, (bytes, bytearray)):
        return None
    raw = _call(OP_OBJECTS, bytes([1 if levels else 0]) + _pk(bytes(data)))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        out = []
        for _ in range(n):
            table = r.u32()
            parent = r.bytes().decode('utf-8')
            new = r.bytes().decode('utf-8')
            nv = r.u32()
            vals = []
            for _ in range(nv):
                field = r.bytes().decode('utf-8')
                value = r.bytes().decode('utf-8')
                vals.append((field, value))
            out.append((table, parent, new, vals))
        return out
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def slk_rows(data, key_col, cols):
    if not isinstance(data, (bytes, bytearray)) or not _ascii(key_col):
        return None
    if not all(_ascii(c) for c in cols):
        return None
    req = bytearray(_pk(key_col.encode('ascii')))
    req += struct.pack('<I', len(cols))
    for c in cols:
        req += _pk(c.encode('ascii'))
    req += _pk(bytes(data))
    raw = _call(OP_SLK_ROWS, bytes(req))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        out = {}
        for _ in range(n):
            rid = r.bytes().decode('utf-8', 'surrogateescape')
            nc = r.u32()
            row = {}
            for _ in range(nc):
                c = r.bytes().decode('utf-8', 'surrogateescape')
                if r.u8():
                    row[c] = r.bytes().decode('utf-8', 'surrogateescape')
                else:
                    row[c] = None
            out[rid] = row
        return out
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def object_refs(files, windows=None):
    if windows is None:
        windows = os.name == 'nt'
    try:
        req = bytearray([1 if windows else 0])
        req += struct.pack('<I', len(files))
        for levels, data in files:
            if not isinstance(data, (bytes, bytearray)):
                return None
            req.append(1 if levels else 0)
            req += _pk(bytes(data))
    except (TypeError, ValueError):
        return None
    raw = _call(OP_OBJECT_REFS, bytes(req))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        out = []
        for _ in range(n):
            oid = r.bytes().decode('utf-8')
            parent = r.bytes().decode('utf-8')
            flags = r.u8()
            kind = r.u8()
            events = None
            if kind == 0:
                nv = None
            elif kind == 1:
                nv = struct.unpack_from('<q', r.b, r.p)[0]
                r.p += 8
            elif kind == 2:
                nv = None
                ne = r.u32()
                events = [r.bytes().decode('utf-8') for _ in range(ne)]
            else:
                return None
            np = r.u32()
            pieces = []
            for _ in range(np):
                pk = r.u8()
                if pk == 0:
                    m = r.u32()
                    pieces.append((0, [r.bytes().decode('utf-8', 'surrogateescape') for _ in range(m)], None))
                elif pk == 1:
                    f = r.bytes().decode('utf-8')
                    v = r.bytes().decode('utf-8')
                    pieces.append((1, f, v))
                else:
                    return None
            out.append((oid, parent, flags, nv, events, pieces))
        return out
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def ini_files(text):
    if not isinstance(text, str) or not text.isascii():
        return None
    raw = _call(OP_INI_FILES, _pk(text.encode('ascii')))
    if raw is None:
        return None
    try:
        r = _R(raw)
        n = r.u32()
        out = {}
        for _ in range(n):
            sec = r.bytes().decode('ascii')
            mode = r.bytes().decode('ascii')
            val = r.bytes().decode('ascii')
            out.setdefault(sec, {}).setdefault(mode, val)
        return out
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def analyse(in_map, base, cache, resolve, windows=None):
    if not isinstance(cache, dict) or not isinstance(resolve, dict):
        return None
    if windows is None:
        windows = os.name == 'nt'
    try:
        req = bytearray([1 if windows else 0])
        if not all(isinstance(x, str) for x in in_map):
            return None
        req += struct.pack('<I', len(in_map))
        for x in in_map:
            req += _pk(x.encode('utf-8', 'surrogateescape'))
        req += struct.pack('<I', len(base))
        for path, srcs in base:
            if not isinstance(path, str):
                return None
            req += _pk(path.encode('utf-8', 'surrogateescape'))
            srcs = list(srcs)
            if not all(isinstance(s, str) for s in srcs):
                return None
            req += struct.pack('<I', len(srcs))
            for s in srcs:
                req += _pk(s.encode('utf-8', 'surrogateescape'))
        req += struct.pack('<I', len(cache))
        for k, refs in cache.items():
            if not isinstance(k, str):
                return None
            req += _pk(k.encode('utf-8', 'surrogateescape'))
            refs = list(refs)
            if not all(isinstance(r, str) for r in refs):
                return None
            req += struct.pack('<I', len(refs))
            for r in refs:
                req += _pk(r.encode('utf-8', 'surrogateescape'))
        req += struct.pack('<I', len(resolve))
        for path, keys in resolve.items():
            if not isinstance(path, str) or len(keys) != 3:
                return None
            req += _pk(path.encode('utf-8', 'surrogateescape'))
            for k in keys:
                if k is None:
                    req.append(0)
                else:
                    req.append(1)
                    req += _pk(k.encode('utf-8', 'surrogateescape'))
    except (TypeError, ValueError, UnicodeError):
        return None
    raw = _call(OP_ANALYSE, bytes(req))
    if raw is None:
        return None
    try:
        r = _R(raw)
        missing = []
        for _ in range(3):
            n = r.u32()
            d = {}
            for _ in range(n):
                path = r.bytes().decode('utf-8', 'surrogateescape')
                ns = r.u32()
                d[path] = set(r.bytes().decode('utf-8', 'surrogateescape') for _ in range(ns))
            missing.append(d)
        n = r.u32()
        where = {}
        for _ in range(n):
            key = r.bytes().decode('utf-8', 'surrogateescape')
            nm = r.u32()
            d = {}
            for _ in range(nm):
                m = r.u8()
                if m >= len(MODES):
                    return None
                d[MODES[m]] = r.bytes().decode('utf-8', 'surrogateescape')
            where[key] = d
        n = r.u32()
        nowhere = set(r.bytes().decode('utf-8', 'surrogateescape') for _ in range(n))
        n = r.u32()
        examined = set(r.bytes().decode('utf-8', 'surrogateescape') for _ in range(n))
        return missing, where, nowhere, examined
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('gfx_modes_native: cargo not found (Rust: https://rustup.rs)')


def _linux_linker(folder):
    os.makedirs(folder, exist_ok=True)
    cmd = os.path.join(folder, 'zig_linux_cc.cmd')
    with open(cmd, 'w', encoding='ascii', newline='\r\n') as f:
        f.write('@echo off\n"%s" -m ziglang cc -target x86_64-linux-gnu.2.17 %%*\n' % sys.executable)
    return cmd


def compiles(output, linux=False):
    os.makedirs(output, exist_ok=True)
    target_dir = os.environ.get('GFX_MODES_CARGO_TARGET') or os.path.normpath(
        os.path.join(HERE, '..', 'cache', 'modos_graficos_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'modos_graficos.dll' if os.name == 'nt' else 'libmodos_graficos.so', DLL)]
    if linux and os.name == 'nt':
        targets.append(('x86_64-unknown-linux-gnu', 'libmodos_graficos.so', 'modos_graficos.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = _linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('gfx_modes_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(output, dest))
        done.append(os.path.join(output, dest))
    return done


def _ref_norm(path):
    import re
    p = (path or '').strip().strip('"').replace('/', '\\')
    p = re.sub(r'\\+', lambda _m: '\\', p)
    return p.lstrip('\\').lower()


def _ref_splitext(p, windows):
    sep = '\\' if windows else '/'
    height = '/' if windows else None
    si = p.rfind(sep)
    if height:
        si = max(si, p.rfind(height))
    di = p.rfind('.')
    if di > si:
        fi = si + 1
        while fi < di:
            if p[fi] != '.':
                return p[:di], p[di:]
            fi += 1
    return p, ''


def _ref_forms(path, windows):
    p = _ref_norm(path)
    stem, ext = _ref_splitext(p, windows)
    if ext in ('.dds', '.blp', '.tga', '.tif', '.png'):
        return [stem + e for e in ('.dds', '.blp', '.tga', '.tif', '.png')]
    if ext in ('.mdx', '.mdl'):
        return [stem + '.mdx', stem + '.mdl']
    if ext in ('.flac', '.ogg', '.wav', '.mp3'):
        return [stem + e for e in ('.flac', '.ogg', '.wav', '.mp3')]
    return [p]


FALLBACK_FIELDS = frozenset(('umdl', 'ua1m', 'ua2m', 'uspa', 'utaa', 'umd1', 'umd2', 'ifil', 'bfil', 'dfil', 'acat',
                             'atat', 'asat', 'aeat', 'aaea', 'amat', 'ftat', 'fsat', 'feat', 'fmat'))
ART_EXT = ('.dds', '.blp', '.tga', '.tif', '.png', '.mdx', '.mdl', '.flac', '.ogg', '.wav', '.mp3', '.pkb')


def _ref_model_paths(field, value, nvar, windows):
    out = []
    for part in value.split(','):
        p = _ref_norm(part)
        if not p or p in ('.mdl', '.mdx', '_', 'none'):
            continue
        ext = _ref_splitext(p, windows)[1]
        if ext not in ART_EXT:
            if field not in FALLBACK_FIELDS or ext:
                continue
            p += '.mdx'
            ext = '.mdx'
        if field in ('dfil', 'bfil') and ext in ('.mdx', '.mdl'):
            stem = _ref_splitext(p, windows)[0]
            out.append(stem + '.mdx')
            out += [stem + str(i) + '.mdx' for i in range(max(1, nvar or 1))]
        else:
            out.append(p)
    return out


def verify(map_path=None):
    rnd = random.Random(1138)
    fail = []
    if not available():
        print('GFX_MODES_NATIVE: no library loaded (%s)' % '; '.join(_paths()))
        return False
    chars = list('abcXYZ012._-"/\\ \t\n\x1c') + ['é', 'İ']
    paths = [''.join(rnd.choice(chars) for _ in range(rnd.randint(0, 20))) for _ in range(4000)]
    paths += ['', 'units/x/y.MDL', 'A.B\\C', 'a\\b.c', '" X//Y.TIF "', 'a.mdx', 'a.mdl', '.hidden', 'a.b/c.d']
    for p in paths:
        if p.isascii():
            if norm(p) != _ref_norm(p):
                fail.append('norm %r: %r != %r' % (p, norm(p), _ref_norm(p)))
            for win in (False, True):
                if forms(p, win) != _ref_forms(p, win):
                    fail.append('forms(%r, %s): %r != %r' % (p, win, forms(p, win), _ref_forms(p, win)))
        elif norm(p) is not None or forms(p) is not None:
            fail.append('non-ASCII handled: %r' % p)
    fields = list(FALLBACK_FIELDS) + ['unam', 'dvar', 'bvar', 'upor']
    vals = ['Unit\\A.mdl, .mdl, none, X.TIF', 'a.mdx', 'RuneArt.mdl', 'a,b,c.dds', 'x.pkb', 'foo.bar', '',
            'war3mapImported\\X.mdl', 'a.b\\c', ' X / Y / Z . BLP ']
    nvars = [None, 0, 1, 2, 5, -1]
    items = [(rnd.choice(fields), rnd.choice(vals), rnd.choice(nvars)) for _ in range(3000)]
    for win in (False, True):
        got = model_paths_many(items, win)
        want = [_ref_model_paths(f, v, n, win) for f, v, n in items]
        if got != want:
            for i, (a, b) in enumerate(zip(got or [], want)):
                if a != b:
                    fail.append('model_paths[%d] %r: %r != %r' % (i, items[i], a, b))
                    break
            if got is None:
                fail.append('model_paths_many returned None')
    from doctor.data import slk_cols
    from doctor.data import skin_split
    import re

    def ref_slk(data, key_col, cols):
        line_list, _crlf = slk_cols.lines_of(data)
        names, grid = {}, {}
        for _i, x, y, k in slk_cols.slk_cells(line_list):
            if k is None or x is None or y is None:
                continue
            v = k.strip('"')
            if y == 1:
                names[x] = v
            else:
                grid.setdefault(y, {})[x] = v
        inv = dict((v, k) for k, v in names.items())
        if key_col not in inv:
            return {}
        out = {}
        for row in grid.values():
            rid = row.get(inv[key_col])
            if rid:
                out[rid] = dict((c, row.get(inv[c])) for c in cols if c in inv)
        return out
    for _ in range(250):
        ncol = rnd.randint(2, 5)
        cols = ['col%d' % i for i in range(ncol)]
        lines = ['ID;PWXL;N;E',
                 'C;' + ';'.join('X%d' % (i + 1) for i in range(ncol + 1)) + ';'
                 + ';'.join('K"%s"' % h for h in ['key'] + cols)]
        for y in range(2, rnd.randint(3, 8)):
            cells = ['K"ID%d"' % rnd.randint(0, 5)]
            for _c in cols:
                kind = rnd.choice(['num', 'text', 'quote', 'semi', 'empty', 'none'])
                if kind == 'num':
                    cells.append('K"%d"' % rnd.randint(0, 99))
                elif kind == 'text':
                    cells.append('K"a;b,c\\d.mdx"')
                elif kind == 'quote':
                    cells.append('K"  "x""  "')
                elif kind == 'semi':
                    cells.append('K"a;b"')
                elif kind == 'empty':
                    cells.append('K""')
                else:
                    cells.append('')
            lines.append(('C;X1;' if rnd.random() < 0.5 else 'C;') + ';'.join(cells) + ';Y%d' % y)
        data = ('\r\n'.join(lines) + rnd.choice(['', '\r\n', '\r\r\n'])).encode('ascii')
        kc = rnd.choice(['key', 'col0', 'nope'])
        cs = tuple(rnd.sample(cols, rnd.randint(0, len(cols))))
        got = slk_rows(data, kc, cs)
        want = ref_slk(data, kc, cs)
        if got != want:
            fail.append('slk_rows: %r != %r' % (got, want))
            break
    rx_file = re.compile(r'(?i)file(?::(sd|hd|de))?\s*=\s*(.*)$')

    def ref_ini(text):
        out, sec = {}, None
        for line in text.splitlines():
            t = line.strip()
            if t.startswith('[') and ']' in t:
                sec = t[1:t.index(']')]
                continue
            m = rx_file.match(t)
            if sec and m:
                out.setdefault(sec, {}).setdefault((m.group(1) or '').lower(), m.group(2).strip().strip('"'))
        return out
    chars = '[]file:sdhd=e "\t\r\n\x0b\x0c\x1c\x1d\x1e\x1fabcXYZ019_\\'
    for _ in range(800):
        text = ''.join(rnd.choice(chars) for _ in range(rnd.randint(0, 150)))
        got = ini_files(text)
        want = ref_ini(text)
        if got != want:
            fail.append('ini_files: %r != %r' % (got, want))
            break
    def ref_objects(d, levels):
        _v, objs, _end = skin_split._parse(d, levels)
        out = []
        for table, ids, sets in objs:
            vals = []
            for _flag, mods in sets:
                for field, start, end in mods:
                    p = start + (16 if levels else 8)
                    kind = struct.unpack_from('<I', d, start + 4)[0]
                    if kind == 3:
                        vals.append((field, d[p:end - 4].split(b'\0', 1)[0].decode('utf-8', 'replace')))
            out.append((table, ids[:4].decode('latin-1'), ids[4:8].decode('latin-1'), vals))
        return out

    def make_obj_files():
        files = []
        for _ in range(rnd.randint(1, 3)):
            levels = rnd.choice((False, True))
            ver = rnd.choice((2, 3))
            parts = [struct.pack('<I', ver)]
            for table in (0, 1):
                count = rnd.randint(0, 4)
                parts.append(struct.pack('<I', count))
                for _k in range(count):
                    ids = rnd.choice((b'ratc', b'u00P', b'hfoo')) + rnd.choice((b'\0\0\0\0', b'h001'))
                    parts.append(ids)
                    n_sets = rnd.randint(0, 2) if ver >= 3 else 1
                    if ver >= 3:
                        parts.append(struct.pack('<I', n_sets))
                    for _s in range(n_sets):
                        mods = []
                        for _m in range(rnd.randint(0, 5)):
                            field = rnd.choice((b'unam', b'umdl', b'dfil', b'ifil', b'dvar', b'bvar'))
                            kind = rnd.choice((0, 1, 2, 3, 3, 3))
                            hdr = field + struct.pack('<I', kind) + (b'\0' * 8 if levels else b'')
                            if kind == 3:
                                text = rnd.choice((b'Units\\A.mdx', b'Hello', b'RuneArt.mdl', b'a,b,C.BLP', b'',
                                                   '★PET.mdx'.encode()))
                                mods.append(hdr + text + b'\0' + b'\0' * 4)
                            else:
                                mods.append(hdr + struct.pack('<I', 7) + b'\0' * 4)
                        if ver >= 3:
                            parts.append(struct.pack('<II', rnd.choice((0, 1, 2)), len(mods)) + b''.join(mods))
                        else:
                            parts.append(struct.pack('<I', len(mods)) + b''.join(mods))
            files.append((levels, b''.join(parts)))
        return files

    n_obj = n_objrefs = 0
    for _ in range(120):
        files = make_obj_files()
        for levels, d in files:
            try:
                want = ref_objects(d, levels)
            except Exception:
                continue
            got = objects(d, levels)
            if got != want:
                fail.append('objects: %r != %r' % (got, want))
                break
            n_obj += 1
        if fail:
            break
        got = object_refs(files, os.name == 'nt')
        if got is None:
            fail.append('object_refs returned None on valid files')
            break
        cur = {}
        nv = {}
        order = []
        for levels, d in files:
            for table, parent, new, vals in ref_objects(d, levels):
                oid = new if table == 1 and new.strip('\0') else parent
                if oid not in cur:
                    cur[oid] = [parent, {}]
                    order.append(oid)
                for field, value in vals:
                    cur[oid][1][field] = value
                    if field in ('dvar', 'bvar'):
                        try:
                            nv[oid] = int(value)
                        except ValueError:
                            pass
        want_adds = []
        for oid in order:
            parent, fields = cur[oid]
            for field, value in fields.items():
                for p in _ref_model_paths(field, value, nv.get(oid), os.name == 'nt'):
                    if len(p) < 260 and ':' not in p and _ref_splitext(p, os.name == 'nt')[1] in (
                            '.dds', '.blp', '.tga', '.tif', '.png', '.mdx', '.mdl', '.flac', '.ogg', '.wav', '.mp3',
                            '.pkb') and (oid, p) not in want_adds:
                        want_adds.append((oid, p))
        got_adds = []
        for oid, parent, flags, nv0, events, pieces in got:
            n = nv0
            if events is not None:
                n = None
                for v in events:
                    try:
                        n = int(v)
                    except ValueError:
                        pass
            for kind, x, y in pieces:
                if kind == 0:
                    for p in x:
                        got_adds.append((oid, p))
                else:
                    for p in _ref_model_paths(x, y, n, os.name == 'nt'):
                        p = _ref_norm(p)
                        if len(p) < 260 and ':' not in p and _ref_splitext(p, os.name == 'nt')[1] in (
                                '.dds', '.blp', '.tga', '.tif', '.png', '.mdx', '.mdl', '.flac', '.ogg', '.wav',
                                '.mp3', '.pkb'):
                            got_adds.append((oid, p))
        got_adds = list(dict.fromkeys(got_adds))
        if got_adds != want_adds:
            fail.append('object_refs paths: %r != %r' % (got_adds[:4], want_adds[:4]))
            break
        n_objrefs += 1
    if fail:
        print('FAIL (%d):' % len(fail))
        for x in fail[:8]:
            print('  ' + x)
        return False
    print(
        'synthetic: norm/forms %d paths, model_paths %d items, SLK rows, ini files, object files %d, object_refs %d: equal'
        % (len(paths), len(items), n_obj, n_objrefs)
    )
    if map_path:
        return _check_maps(map_path)
    return True


def _check_maps(map_list):
    py = sys.executable
    script = (
        "import json, os, sys, time\n"
        "sys.path.insert(0, %r)\n"
        "import casc_wc3, modos_graficos\n"
        "p = sys.argv[1]\n"
        "c = casc_wc3.CascWC3()\n"
        "t = time.perf_counter()\n"
        "out = modos_graficos.scan(p, casc=c)\n"
        "print(json.dumps({'t': time.perf_counter() - t, 'out': out}, sort_keys=True, default=str))\n" % HERE
    )
    cache = tempfile.mkdtemp(prefix='modes_check_')
    ok = True
    try:
        for p in map_list:
            vals = {}
            times = {}
            for tag, envv in (('py', '0'), ('nat', file_path())):
                env = dict(os.environ, GFX_MODES_NATIVE=envv, DOCTOR_CACHE=cache, PYTHONUTF8='1',
                           PYTHONIOENCODING='utf-8')
                for _i in range(2):
                    r = subprocess.run([py, '-c', script, p], env=env, capture_output=True, text=True,
                                       encoding='utf-8', errors='replace')
                    if r.returncode:
                        print('%s: %s failed:\n%s' % (p, tag, r.stderr[-1000:]))
                        return False
                obj = json.loads(r.stdout)
                vals[tag] = obj['out']
                times[tag] = obj['t']
            same = vals['py'] == vals['nat']
            print('%s: scan equal=%s; Python %.3fs, native %.3fs (%.2fx)' % (
                p, same, times['py'], times['nat'], times['py'] / times['nat'] if times['nat'] else 0))
            if not same:
                ok = False
                for k in sorted(set(vals['py']) | set(vals['nat'])):
                    if vals['py'].get(k) != vals['nat'].get(k):
                        a, b = vals['py'].get(k), vals['nat'].get(k)
                        print('  %s: py %r native %r' % (k, str(a)[:300], str(b)[:300]))
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    return ok
