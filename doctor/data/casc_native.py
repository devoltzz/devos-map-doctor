# Runs the TVFS parser, tree builder, compact cache entry and index parser of the CASC storage in native code (native/casc_tvfs, Rust) when its library is there; the same tree and cache bytes as the Python without it.
import ctypes
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.normpath(os.path.join(HERE, '..', 'native', 'casc_tvfs'))
DLL = 'casc_tvfs.so' if sys.platform.startswith('linux') else 'casc_tvfs.dll'
VERSION = 2
_LOADED_DLL = [None]
_NATIVE_SOUND = [None]


def _paths():
    out = [os.environ.get('CASC_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.normpath(os.path.join(HERE, '..', 'cache', 'casc_tvfs', DLL))]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        if os.environ.get('CASC_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        _LOADED_DLL[0] = False
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.casc_tvfs_versao.restype = ctypes.c_uint32
                    if dll.casc_tvfs_versao() != VERSION:
                        continue
                    vp, sz = ctypes.c_void_p, ctypes.c_size_t
                    dll.casc_tvfs_libera.argtypes = [vp, sz]
                    dll.casc_tvfs_libera.restype = None
                    for fname, n_args in (('casc_tvfs_analisa', 6), ('casc_tvfs_refs', 4)):
                        f = getattr(dll, fname)
                        f.argtypes = [ctypes.c_char_p, sz] * (n_args // 2) + [ctypes.POINTER(vp), ctypes.POINTER(sz)]
                        f.restype = ctypes.c_int
                    f = dll.casc_tvfs_monta
                    f.argtypes = [ctypes.c_char_p, sz] * 4 + [ctypes.POINTER(vp), ctypes.POINTER(sz)]
                    f.restype = ctypes.c_int
                    f = getattr(dll, 'casc_tvfs_indices', None)
                    if f is not None:
                        f.argtypes = [ctypes.c_char_p, sz, ctypes.POINTER(vp), ctypes.POINTER(sz)]
                        f.restype = ctypes.c_int
                    f = getattr(dll, 'casc_tvfs_compact', None)
                    if f is not None:
                        f.argtypes = [ctypes.c_char_p, sz] * 5 + [ctypes.POINTER(vp), ctypes.POINTER(sz)]
                        f.restype = ctypes.c_int
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0]


def _pack_list(item_entries):
    pieces = [struct.pack('<I', len(item_entries))]
    for b in item_entries:
        pieces.append(struct.pack('<I', len(b)))
        pieces.append(b)
    return b''.join(pieces)


def _pack_vfs(vfs):
    return _pack_list([bytes(v) for v in sorted(set(bytes(x) for x in vfs))])


def _call(f, args):
    p, n = ctypes.c_void_p(), ctypes.c_size_t()
    rc = f(*args, ctypes.byref(p), ctypes.byref(n))
    raw = None
    try:
        if rc in (0, 2) and n.value:
            raw = ctypes.string_at(p.value, n.value) if p.value else None
    finally:
        if p.value and _LOADED_DLL[0] is not None:
            _LOADED_DLL[0].casc_tvfs_libera(p, n)
    return rc, raw


class Native(object):
    def __init__(self, dll):
        self.dll = dll

    def refs(self, blob, vfs):
        byte_total = _pack_vfs(vfs)
        rc, raw = _call(self.dll.casc_tvfs_refs, (blob, len(blob), byte_total, len(byte_total)))
        if rc != 0 or raw is None or len(raw) < 4:
            return None
        n = struct.unpack_from('<I', raw, 0)[0]
        p, out = 4, []
        for _ in range(n):
            if p + 4 > len(raw):
                return None
            line = struct.unpack_from('<I', raw, p)[0]
            p += 4
            if p + line > len(raw):
                return None
            out.append(raw[p:p + line])
            p += line
        if p != len(raw):
            return None
        return out

    def analyze(self, blob, prefix, vfs):
        pre = prefix.encode('utf-8', 'surrogateescape')
        byte_total = _pack_vfs(vfs)
        rc, raw = _call(self.dll.casc_tvfs_analisa,
                        (blob, len(blob), pre, len(pre), byte_total, len(byte_total)))
        if rc != 0 or raw is None or len(raw) < 4:
            return None
        try:
            n = struct.unpack_from('<I', raw, 0)[0]
            p, out = 4, []
            for _ in range(n):
                kind = raw[p]
                p += 1
                line = struct.unpack_from('<I', raw, p)[0]
                p += 4
                file_path = raw[p:p + line].decode('utf-8', 'replace')
                p += line
                if kind == 0:
                    ns = struct.unpack_from('<I', raw, p)[0]
                    p += 4
                    spans = []
                    for _s in range(ns):
                        off, byte_size, read_data = struct.unpack_from('<III', raw, p)
                        p += 12
                        spans.append((off, byte_size, bytes(raw[p:p + read_data])))
                        p += read_data
                    out.append(('f', file_path, spans))
                elif kind == 1:
                    line = struct.unpack_from('<I', raw, p)[0]
                    p += 4
                    out.append(('s', file_path, bytes(raw[p:p + line])))
                    p += line
                else:
                    return None
            if p != len(raw):
                return None
            return out
        except (IndexError, struct.error):
            return None

    def indices(self, blobs):
        f = getattr(self.dll, 'casc_tvfs_indices', None)
        if f is None:
            return None
        pieces = [struct.pack('<I', len(blobs))]
        for b in blobs:
            pieces.append(struct.pack('<I', len(b)))
            pieces.append(b)
        req = b''.join(pieces)
        rc, raw = _call(f, (req, len(req)))
        if rc != 0 or raw is None:
            return None
        return raw

    def compact_entry(self, root, subs, vfs, index_):
        f = getattr(self.dll, 'casc_tvfs_compact', None)
        if f is None:
            return None
        vbuf = _pack_vfs(vfs)
        pieces = [struct.pack('<I', len(subs))]
        for ek in sorted(subs):
            b = subs[ek]
            pieces += [struct.pack('<I', len(ek)), ek, struct.pack('<I', len(b)), b]
        sbuf = b''.join(pieces)
        over = b'\0\0\0\0'
        for _run_once in range(2):
            rc, raw = _call(f, (root, len(root), sbuf, len(sbuf), vbuf, len(vbuf), over, len(over),
                                index_, len(index_)))
            if rc == 1:
                return None
            if rc == 2 and raw is not None:
                try:
                    n = struct.unpack_from('<I', raw, 0)[0]
                    p = 4
                    missing_items = []
                    for _ in range(n):
                        line = struct.unpack_from('<I', raw, p)[0]
                        p += 4
                        missing_items.append(raw[p:p + line])
                        p += line
                    if p != len(raw):
                        return None
                except (IndexError, struct.error):
                    return None
                item_entries = []
                for m in missing_items:
                    orig = m.decode('utf-8', 'replace')
                    item_entries.append((m, orig.encode('utf-8'), orig.lower().encode('utf-8')))
                pieces = [struct.pack('<I', len(item_entries))]
                for m, orig_b, low_b in item_entries:
                    pieces += [struct.pack('<I', len(m)), m, struct.pack('<I', len(orig_b)), orig_b,
                               struct.pack('<I', len(low_b)), low_b]
                over = b''.join(pieces)
                continue
            if rc == 0 and raw is not None:
                return raw
            return None
        return None

    def assemble(self, root, subs, vfs, with_raw=False):
        import pickle
        vbuf = _pack_vfs(vfs)
        pieces = [struct.pack('<I', len(subs))]
        for ek in sorted(subs):
            b = subs[ek]
            pieces += [struct.pack('<I', len(ek)), ek, struct.pack('<I', len(b)), b]
        sbuf = b''.join(pieces)
        over = b'\0\0\0\0'
        for _run_once in range(2):
            rc, raw = _call(self.dll.casc_tvfs_monta,
                            (root, len(root), sbuf, len(sbuf), vbuf, len(vbuf), over, len(over)))
            if rc == 1:
                return None
            if rc == 2 and raw is not None:
                try:
                    n = struct.unpack_from('<I', raw, 0)[0]
                    p = 4
                    missing_items = []
                    for _ in range(n):
                        line = struct.unpack_from('<I', raw, p)[0]
                        p += 4
                        missing_items.append(raw[p:p + line])
                        p += line
                    if p != len(raw):
                        return None
                except (IndexError, struct.error):
                    return None
                item_entries = []
                for m in missing_items:
                    orig = m.decode('utf-8', 'replace')
                    item_entries.append((m, orig.encode('utf-8'), orig.lower().encode('utf-8')))
                pieces = [struct.pack('<I', len(item_entries))]
                for m, orig_b, low_b in item_entries:
                    pieces += [struct.pack('<I', len(m)), m, struct.pack('<I', len(orig_b)), orig_b,
                               struct.pack('<I', len(low_b)), low_b]
                over = b''.join(pieces)
                continue
            if rc == 0 and raw is not None:
                try:
                    field_value = pickle.loads(raw)
                except Exception:
                    return None
                if not isinstance(field_value, dict):
                    return None
                return (field_value, raw) if with_raw else field_value
            return None
        return None


def load_data():
    if os.environ.get('CASC_NATIVE') == '0' or sys.platform == 'emscripten':
        return None
    if _NATIVE_SOUND[0] is None:
        dll = _dll()
        _NATIVE_SOUND[0] = Native(dll) if dll else False
    return _NATIVE_SOUND[0] or None


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('casc_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None, linux=False):
    folder = output or os.path.normpath(os.path.join(HERE, '..', 'cache', 'casc_tvfs'))
    os.makedirs(folder, exist_ok=True)
    target_dir = os.path.normpath(os.path.join(HERE, '..', 'cache', 'native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'casc_tvfs.dll' if os.name == 'nt' else 'libcasc_tvfs.so', DLL)]
    if linux and os.name == 'nt':
        from doctor.script import jass_native
        targets.append(('x86_64-unknown-linux-gnu', 'libcasc_tvfs.so', 'casc_tvfs.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('casc_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(folder, dest))
        done.append(os.path.join(folder, dest))
    return done
