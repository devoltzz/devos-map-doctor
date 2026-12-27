# The shared game-tree index, layer resolution, analysis and game-path name hits in native code (native/game_tree, Rust) for game_paths, modos_graficos, fdf_lint and sombra_jogo; GAME_TREE_NATIVO=0 runs them in Python.
import collections
import ctypes
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.normpath(os.path.join(HERE, '..', 'native', 'game_tree'))
DLL = 'game_tree.so' if sys.platform.startswith('linux') else 'game_tree.dll'
VERSION = 1
MODES = ('sd', 'hd', 'de')
MAX_TREES = 4

_LOADED_DLL = [None]
_DLL_PATH = [None]
_TREES = collections.OrderedDict()
_PACK = struct.Struct('<I').pack
_U32 = struct.Struct('<I').unpack_from


def _paths():
    out = [os.environ.get('GAME_TREE_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.normpath(os.path.join(HERE, '..', 'cache', 'game_tree', DLL))]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('GAME_TREE_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.gt_versao.restype = ctypes.c_uint32
                    if dll.gt_versao() != VERSION:
                        continue
                    vp, cp, sz, u32, i32, i64 = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t,
                                                 ctypes.c_uint32, ctypes.c_int32, ctypes.c_int64)
                    f = dll.gt_tree_build
                    f.argtypes = [cp, sz, cp, sz, cp, sz, cp, sz, cp, sz, u32, u32]
                    f.restype = i64
                    g = dll.gt_tree_build_short
                    g.argtypes = [cp, sz, u32]
                    g.restype = i64
                    a = dll.gt_tree_attach
                    a.argtypes = [u32, cp, sz, cp, sz, cp, sz, cp, sz, u32]
                    a.restype = i32
                    dll.gt_tree_free.argtypes = [u32]
                    dll.gt_tree_free.restype = None
                    for fname in ('gt_view_has',):
                        g = getattr(dll, fname)
                        g.argtypes = [u32, cp, sz]
                        g.restype = i32
                    for fname in ('gt_view_keys', 'gt_view_glob'):
                        g = getattr(dll, fname)
                        g.argtypes = [u32, cp, sz, vp, sz]
                        g.restype = i64
                    dll.gt_call.argtypes = [u32, cp, sz, vp, sz]
                    dll.gt_call.restype = i64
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


def _to_bytes(s):
    return s.encode('utf-8', 'surrogateescape')


def _build_full(t):
    dll = _dll()
    if not dll:
        return None
    try:
        if not (hasattr(t, 'blob') and hasattr(t, 'arr') and hasattr(t, 'n_keys') and hasattr(t, 'n_shorts')):
            return None
        n_keys = int(t.n_keys)
        n_shorts = int(t.n_shorts)
        keys = t.blob(0)
        koffs = t.arr(1, 'I')
        shorts = t.blob(9)
        sstarts = t.arr(10, 'I')
        skeys = t.arr(11, 'I')
        if not isinstance(keys, (bytes, bytearray)) or not isinstance(shorts, (bytes, bytearray)):
            return None
        kofb = koffs.tobytes() if hasattr(koffs, 'tobytes') else bytes(koffs)
        ssb = sstarts.tobytes() if hasattr(sstarts, 'tobytes') else bytes(sstarts)
        skb = skeys.tobytes() if hasattr(skeys, 'tobytes') else bytes(skeys)
        h = dll.gt_tree_build(bytes(keys), len(keys), kofb, len(kofb), bytes(shorts), len(shorts),
                              ssb, len(ssb), skb, len(skb), n_keys, n_shorts)
        return int(h) if h and h > 0 else None
    except Exception:
        return None


def _build_short(t):
    dll = _dll()
    if not dll:
        return None
    try:
        if not (hasattr(t, 'blob') and hasattr(t, 'n_shorts')):
            return None
        n_shorts = int(t.n_shorts)
        shorts = t.blob(9)
        if not isinstance(shorts, (bytes, bytearray)):
            return None
        h = dll.gt_tree_build_short(bytes(shorts), len(shorts), n_shorts)
        return int(h) if h and h > 0 else None
    except Exception:
        return None


def _attach(t, handle):
    dll = _dll()
    if not dll or not handle:
        return False
    try:
        if not (hasattr(t, 'blob') and hasattr(t, 'arr') and hasattr(t, 'n_keys')):
            return False
        n_keys = int(t.n_keys)
        keys = t.blob(0)
        koffs = t.arr(1, 'I')
        sstarts = t.arr(10, 'I')
        skeys = t.arr(11, 'I')
        if not isinstance(keys, (bytes, bytearray)):
            return False
        kofb = koffs.tobytes() if hasattr(koffs, 'tobytes') else bytes(koffs)
        ssb = sstarts.tobytes() if hasattr(sstarts, 'tobytes') else bytes(sstarts)
        skb = skeys.tobytes() if hasattr(skeys, 'tobytes') else bytes(skeys)
        r = dll.gt_tree_attach(handle, bytes(keys), len(keys), kofb, len(kofb), ssb, len(ssb),
                               skb, len(skb), n_keys)
        return r == 0
    except Exception:
        return False


def tree_for_arq(file_, full=False):
    if file_ is None or _dll() is None:
        return None
    try:
        t = getattr(file_, 't', None)
        if t is None:
            view = getattr(file_, 'game_view', None)
            if view is not None:
                v = view()
                t = getattr(v, 't', None)
        if t is None or not (hasattr(t, 'blob') and hasattr(t, 'arr')):
            return None
        key = id(t)
        got = _TREES.get(key)
        if got is not None and got[0] is t:
            _TREES.move_to_end(key)
            h = got[1]
            if not h:
                return None
            if full and not got[2]:
                if not _attach(t, h):
                    return None
                got[2] = True
            return h
        h = _build_full(t) if full else _build_short(t)
        _TREES[key] = [t, h or 0, bool(h and full)]
        while len(_TREES) > MAX_TREES:
            _k, (_ot, oh) = _TREES.popitem(last=False)
            if oh[1]:
                try:
                    _LOADED_DLL[0].gt_tree_free(oh[1])
                except Exception:
                    pass
        return h
    except Exception:
        return None


def tree_for_casc(casc, full=False):
    return tree_for_arq(getattr(casc, 'file_set', None), full)


def _raw(fn, args, initial_size):
    sz = max(256, initial_size)
    while True:
        out = ctypes.create_string_buffer(sz)
        n = fn(*args, ctypes.cast(out, ctypes.c_void_p), sz)
        if n >= 0:
            return out.raw[:n]
        if n == -1:
            sz *= 2
            if sz > (1 << 28):
                return None
            continue
        return None


class _R(object):
    __slots__ = ('b', 'p')

    def __init__(self, b):
        self.b, self.p = b, 0

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def u32(self):
        v = _U32(self.b, self.p)[0]
        self.p += 4
        return v

    def blob(self):
        n = self.u32()
        v = self.b[self.p:self.p + n]
        if len(v) != n:
            raise ValueError('short response')
        self.p += n
        return v

    def text(self):
        return self.blob().decode('utf-8', 'surrogateescape')

    def dots(self):
        n = self.u32()
        if self.p + 4 * n > len(self.b):
            raise ValueError('short response')
        out = []
        for _ in range(n):
            out.append(self.text())
        return out


def view_has(handle, short):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        b = _to_bytes(short)
        r = dll.gt_view_has(handle, b, len(b))
        if r == 1:
            return True
        if r == 0:
            return False
        return None
    except Exception:
        return None


def view_keys(handle, short):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        b = _to_bytes(short)
        raw = _raw(dll.gt_view_keys, (handle, b, len(b)), 256)
        if raw is None:
            return None
        r = _R(raw)
        out = r.dots()
        if r.p != len(raw):
            return None
        return out
    except Exception:
        return None


def view_glob(handle, ext):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        b = _to_bytes(ext)
        raw = _raw(dll.gt_view_glob, (handle, b, len(b)), 1 << 16)
        if raw is None:
            return None
        r = _R(raw)
        out = r.dots()
        if r.p != len(raw):
            return None
        return out
    except Exception:
        return None


def _call(op, req, initial_size):
    dll = _dll()
    if not dll:
        return None
    try:
        raw = _raw(dll.gt_call, (op, req, len(req)), initial_size)
        return raw
    except Exception:
        return None


def _add_blob(parts, s):
    b = _to_bytes(s)
    parts.append(_PACK(len(b)))
    parts.append(b)


def resolve_many(handle, tileset, paths, windows):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        parts = [struct.pack('<IB', handle, 1 if windows else 0)]
        _add_blob(parts, tileset or '')
        parts.append(_PACK(len(paths)))
        for p in paths:
            _add_blob(parts, p)
        req = b''.join(parts)
        raw = _call(1, req, max(4096, len(req) * 3))
        if raw is None:
            return None
        r = _R(raw)
        n = r.u32()
        if n != len(paths):
            return None
        out = []
        for _ in range(n):
            st = r.u8()
            if st == 1:
                out.append(None)
                continue
            if st != 0:
                return None
            keys = []
            for _m in range(3):
                keys.append(r.text() if r.u8() else None)
            out.append(tuple(keys))
        if r.p != len(raw):
            return None
        return out
    except Exception:
        return None


def analyse(handle, tileset, in_map, base, cache, windows):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        parts = [struct.pack('<IB', handle, 1 if windows else 0)]
        _add_blob(parts, tileset or '')
        parts.append(_PACK(len(in_map)))
        for p in in_map:
            _add_blob(parts, p)
        base = list(base)
        parts.append(_PACK(len(base)))
        for p, srcs in base:
            _add_blob(parts, p)
            srcs = list(srcs)
            parts.append(_PACK(len(srcs)))
            for s in srcs:
                _add_blob(parts, s)
        cache = list(cache.items())
        parts.append(_PACK(len(cache)))
        for k, refs in cache:
            _add_blob(parts, k)
            refs = list(refs)
            parts.append(_PACK(len(refs)))
            for x in refs:
                _add_blob(parts, x)
        req = b''.join(parts)
        raw = _call(2, req, max(4096, len(req)))
        if raw is None:
            return None
        r = _R(raw)
        missing = []
        for _ in range(3):
            n = r.u32()
            d = {}
            for _ in range(n):
                path = r.text()
                ns = r.u32()
                d[path] = set(r.text() for _ in range(ns))
            missing.append(d)
        n = r.u32()
        where = {}
        for _ in range(n):
            key = r.text()
            nm = r.u32()
            d = {}
            for _ in range(nm):
                m = r.u8()
                if m >= len(MODES):
                    return None
                d[MODES[m]] = r.text()
            where[key] = d
        n = r.u32()
        nowhere = set(r.text() for _ in range(n))
        n = r.u32()
        examined = set(r.text() for _ in range(n))
        if r.p != len(raw):
            return None
        return missing, where, nowhere, examined
    except Exception:
        return None


def _hits(handle, kind, names, windows):
    dll = _dll()
    if not dll or not handle:
        return None
    try:
        names = list(names)
        parts = [struct.pack('<IBB', handle, 1 if windows else 0, kind), _PACK(len(names))]
        for n in names:
            _add_blob(parts, n)
        req = b''.join(parts)
        raw = _call(3, req, max(4096, len(req) + 4096))
        if raw is None:
            return None
        r = _R(raw)
        n = r.u32()
        out = []
        for _ in range(n):
            i = r.u32()
            if i >= len(names):
                return None
            if kind == 0:
                out.append(i)
            else:
                c = r.u8()
                if c == 1:
                    out.append((i, 'frames'))
                elif c == 2:
                    out.append((i, 'interface'))
                else:
                    return None
        if r.p != len(raw):
            return None
        return out
    except Exception:
        return None


def sombra_hits(handle, names, windows):
    return _hits(handle, 0, names, windows)


def core_hits(handle, names, windows):
    return _hits(handle, 1, names, windows)


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('game_tree_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None):
    output = output or os.path.normpath(os.path.join(HERE, '..', 'cache', 'game_tree'))
    os.makedirs(output, exist_ok=True)
    cargo = _cargo()
    target_dir = os.environ.get('GAME_TREE_CARGO_TARGET') or os.path.normpath(
        os.path.join(HERE, '..', 'cache', 'game_tree_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    fname = 'libgame_tree.so' if sys.platform.startswith('linux') else 'game_tree.dll'
    if os.name == 'nt' and not sys.platform.startswith('linux'):
        fname = 'game_tree.dll'
    r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')],
                       env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode:
        raise SystemExit('game_tree_native: cargo stopped\n%s%s' % (r.stdout, r.stderr))
    origin = os.path.join(target_dir, 'release', fname)
    dest = os.path.join(output, DLL)
    shutil.copyfile(origin, dest)
    return [dest]
