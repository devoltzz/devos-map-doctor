# Runs the local_branch_audit and fdf_lint kernels in native code (native/lint_scan, Rust) when its library is there; the same findings as the Python without it.
import ctypes
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CRATE = os.path.normpath(os.path.join(HERE, '..', 'native', 'lint_scan'))
DLL = 'lint_scan.so' if sys.platform.startswith('linux') else 'lint_scan.dll'
VERSION = 1
_LOADED_DLL = [None]
_NATIVE_SOUND = [None]


def _paths():
    out = [os.environ.get('LINT_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.normpath(os.path.join(HERE, '..', 'cache', 'lint_scan', DLL))]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('LINT_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.lint_scan_versao.argtypes = []
                    dll.lint_scan_versao.restype = ctypes.c_uint32
                    if dll.lint_scan_versao() != VERSION:
                        continue
                    vp, sz, cp, i32, u32, i64 = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p,
                                                 ctypes.c_int, ctypes.c_uint32, ctypes.c_int64)
                    f = dll.lint_scan_lba
                    f.argtypes = [cp, sz, i32, u32, i32, cp, sz, vp, sz]
                    f.restype = i64
                    for fname in ('lint_scan_fdf_defs', 'lint_scan_fdf_lint'):
                        g = getattr(dll, fname)
                        g.argtypes = [cp, sz, vp, sz]
                        g.restype = i64
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0] or None


def _call(f, args, initial_size=1024):
    if f is None:
        return None
    sz = max(256, initial_size)
    while True:
        out = ctypes.create_string_buffer(sz)
        n = f(*args, ctypes.cast(out, ctypes.c_void_p), sz)
        if n >= 0:
            return out.raw[:n]
        if n == -1:
            sz *= 2
            if sz > (1 << 30):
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
        v = struct.unpack_from('<I', self.b, self.p)[0]
        self.p += 4
        return v

    def i64(self):
        v = struct.unpack_from('<q', self.b, self.p)[0]
        self.p += 8
        return v

    def blob(self):
        n = self.u32()
        v = self.b[self.p:self.p + n]
        if len(v) != n:
            raise ValueError('short response')
        self.p += n
        return v

    def opt_blob(self):
        return self.blob() if self.u8() else None

    def opt_i64(self):
        return self.i64() if self.u8() else None


class Native(object):
    def __init__(self, dll):
        self.dll = dll

    def lba(self, text, lua, maximum, follow, marks):
        try:
            tb = text.encode('utf-8', 'surrogateescape')
        except UnicodeEncodeError:
            return None
        mb = bytearray()
        for txt_ln, jl in marks:
            mb += struct.pack('<Qq', int(txt_ln), int(jl))
        mb = bytes(mb)
        raw = _call(self.dll.lint_scan_lba,
                    (tb, len(tb), 1 if lua else 0, int(maximum), 1 if follow else 0, mb, len(marks)),
                    initial_size=max(1024, int(maximum) * 96))
        if raw is None:
            return None
        try:
            r = _R(raw)
            n_lines = r.u32()
            n = r.u32()
            out = []
            for _ in range(n):
                line = r.u32()
                jass = r.opt_i64()
                fn = r.opt_blob()
                cat = r.blob().decode('utf-8')
                call_name = r.blob().decode('utf-8')
                via = r.opt_blob()
                out.append((line, jass, None if fn is None else fn.decode('utf-8'), cat, call_name,
                            None if via is None else via.decode('utf-8')))
            if r.p != len(raw):
                return None
            return n_lines, out
        except (ValueError, IndexError, struct.error, UnicodeDecodeError):
            return None

    def fdf_definitions(self, text):
        try:
            tb = text.encode('utf-8')
        except UnicodeEncodeError:
            return None
        raw = _call(self.dll.lint_scan_fdf_defs, (tb, len(tb)))
        if raw is None:
            return None
        try:
            r = _R(raw)
            n = r.u32()
            out = set()
            for _ in range(n):
                out.add(r.blob().decode('utf-8'))
            if r.p != len(raw):
                return None
            return out
        except (ValueError, IndexError, struct.error, UnicodeDecodeError):
            return None

    def fdf_lint_text(self, text):
        try:
            tb = text.encode('utf-8')
        except UnicodeEncodeError:
            return None
        raw = _call(self.dll.lint_scan_fdf_lint, (tb, len(tb)))
        if raw is None:
            return None
        try:
            r = _R(raw)
            nf = r.u32()
            findings = []
            for _ in range(nf):
                code = r.blob().decode('utf-8')
                sev = r.blob().decode('utf-8')
                line = r.u32()
                txt = r.blob().decode('utf-8')
                findings.append((code, sev, line, txt))
            ni = r.u32()
            includes = []
            for _ in range(ni):
                includes.append((r.u32(), r.blob().decode('utf-8')))
            nh = r.u32()
            inherits = []
            for _ in range(nh):
                line = r.u32()
                parent = r.blob().decode('utf-8')
                in_mains = bool(r.u8())
                inherits.append((line, parent, in_mains))
            if r.p != len(raw):
                return None
            return findings, includes, inherits
        except (ValueError, IndexError, struct.error, UnicodeDecodeError):
            return None


def load_data():
    if os.environ.get('LINT_NATIVE') == '0' or sys.platform == 'emscripten':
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
    raise SystemExit('lint_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None, linux=False):
    from doctor.script import jass_native
    folder = output or os.path.normpath(os.path.join(HERE, '..', 'cache', 'lint_scan'))
    os.makedirs(folder, exist_ok=True)
    target_dir = os.environ.get('LINT_NATIVE_TARGET') or os.path.normpath(
        os.path.join(HERE, '..', 'cache', 'native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'liblint_scan.so' if os.name != 'nt' else 'lint_scan.dll', DLL)]
    if linux and os.name == 'nt':
        targets.append(('x86_64-unknown-linux-gnu', 'liblint_scan.so', 'lint_scan.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('lint_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(folder, dest))
        done.append(os.path.join(folder, dest))
    return done
