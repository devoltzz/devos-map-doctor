# Runs the small Reforged check kernels (spelled constants, AI calls, BLP, including the flat JPEG alpha proof, icons, literals and citations) in native code (native/checks_native, Rust) when its library is there; the same results as the Python without it.
import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CRATE = os.path.join(ROOT, 'common', 'native', 'checks_native')
DLL = 'checks_native.so' if sys.platform.startswith('linux') else 'checks_native.dll'
VERSION = 1

OP_SPELLED_TEXTS = 1
OP_SOF_SIZE = 2
OP_BLP_CHECK = 3
OP_OBJECT_ICON = 4
OP_SCRIPT_LITERALS = 5
OP_CITED_ANY = 6
OP_AI_CALLS = 7
OP_JPEG_ALPHA_FLAT = 8

NO = object()
_LOADED_DLL = [None]
_DLL_PATH = [None]
_OFF = [False]


def _paths():
    out = [os.environ.get('CHECKS_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.join(ROOT, 'common', 'cache', 'checks_native', DLL)]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('CHECKS_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.checks_native_versao.argtypes = []
                    dll.checks_native_versao.restype = ctypes.c_uint32
                    if dll.checks_native_versao() != VERSION:
                        continue
                    dll.checks_native_call.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t,
                                                       ctypes.c_void_p, ctypes.c_size_t]
                    dll.checks_native_call.restype = ctypes.c_int64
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
    sz = 4096
    while True:
        out = ctypes.create_string_buffer(sz)
        n = dll.checks_native_call(op, req, len(req), ctypes.cast(out, ctypes.c_void_p), sz)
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


def _short_list(raw):
    r = _R(raw)
    n = r.u32()
    out = []
    for _ in range(n):
        out.append(r.bytes())
    if r.p != len(raw):
        raise ValueError('trailing response')
    return out


class Native(object):
    def __init__(self, dll):
        self.dll = dll

    def spelled_texts(self, text):
        try:
            raw = text.encode('latin-1')
        except (UnicodeEncodeError, AttributeError):
            return NO
        resp = _call(OP_SPELLED_TEXTS, raw)
        if resp is None:
            return NO
        try:
            return [b.decode('latin-1') for b in _short_list(resp)]
        except (ValueError, struct.error):
            return NO

    def sof_size(self, jpg, top=None):
        req = struct.pack('<BQ', 1 if top is not None else 0, int(top) if top is not None else 0) + bytes(jpg)
        resp = _call(OP_SOF_SIZE, req)
        if resp is None or len(resp) < 1:
            return NO
        if resp[0] == 1:
            return None
        if resp[0] == 0 and len(resp) >= 9:
            return struct.unpack_from('<II', resp, 1)
        return NO

    def blp_check(self, data, game=None, max_pixels=None):
        if game is not None:
            header = struct.pack('<BIII', 1, int(game[0]), int(game[1]), int(game[2]))
        else:
            header = b'\0'
        if max_pixels is not None:
            header += struct.pack('<BQ', 1, int(max_pixels))
        else:
            header += struct.pack('<BQ', 0, 0)
        resp = _call(OP_BLP_CHECK, header + data)
        if resp is None or len(resp) < 1:
            return NO
        if resp[0] == 1 and len(resp) == 1:
            return None
        if resp[0] == 0 and len(resp) >= 5:
            try:
                r = _R(resp[1:])
                raw = r.bytes()
                if r.p + 8 != len(resp[1:]):
                    return NO
                alpha = struct.unpack_from('<q', resp, 1 + r.p)[0]
                issues = json.loads(raw.decode('utf-8'))
                if not isinstance(issues, list):
                    return NO
                return issues, alpha
            except (ValueError, struct.error, UnicodeDecodeError):
                return NO
        return NO

    def object_icon(self, data, levelled, fields):
        fs = []
        for f in fields:
            fb = f if isinstance(f, bytes) else str(f).encode('latin-1')
            if len(fb) != 4:
                return NO
            fs.append(fb)
        req = struct.pack('<BI', 1 if levelled else 0, len(fs)) + b''.join(fs) + bytes(data)
        resp = _call(OP_OBJECT_ICON, req)
        if resp is None or len(resp) < 1:
            return NO
        if resp[0] == 1 and len(resp) == 1:
            return None
        if resp[0] != 0:
            return NO
        try:
            r = _R(resp[1:])
            n = r.u32()
            out = []
            for _ in range(n):
                if r.p + 8 > len(r.b):
                    return NO
                ident = r.b[r.p:r.p + 4].decode('latin-1')
                r.p += 4
                field = r.b[r.p:r.p + 4]
                r.p += 4
                value = r.bytes()
                out.append((ident, field, value))
            if r.p != len(r.b):
                return NO
            return out
        except (ValueError, struct.error):
            return NO

    def script_literals(self, data, lua):
        req = struct.pack('<B', 1 if lua else 0) + bytes(data)
        resp = _call(OP_SCRIPT_LITERALS, req)
        if resp is None:
            return NO
        try:
            return _short_list(resp)
        except (ValueError, struct.error):
            return NO

    def cited_any(self, data, filter_high=True):
        req = struct.pack('<B', 1 if filter_high else 0) + bytes(data)
        resp = _call(OP_CITED_ANY, req)
        if resp is None:
            return NO
        try:
            return _short_list(resp)
        except (ValueError, struct.error):
            return NO

    def ai_calls(self, text):
        try:
            raw = text.encode('latin-1')
        except (UnicodeEncodeError, AttributeError):
            return NO
        resp = _call(OP_AI_CALLS, raw)
        if resp is None:
            return NO
        try:
            return [b.decode('latin-1') for b in _short_list(resp)]
        except (ValueError, struct.error):
            return NO

    def jpeg_alpha_flat(self, jpg):
        resp = _call(OP_JPEG_ALPHA_FLAT, bytes(jpg))
        if resp is None or len(resp) != 1:
            return NO
        if resp[0] == 0:
            return True
        if resp[0] == 1:
            return None
        return NO


def load_data():
    if _OFF[0] or os.environ.get('CHECKS_NATIVE') == '0' or sys.platform == 'emscripten':
        return None
    dll = _dll()
    return Native(dll) if dll else None


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('checks_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None, linux=False):
    folder = output or os.path.normpath(os.path.join(HERE, '..', 'cache', 'checks_native'))
    os.makedirs(folder, exist_ok=True)
    target_dir = os.path.normpath(os.path.join(HERE, '..', 'cache', 'checks_native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'libchecks_native.so' if os.name != 'nt' else 'checks_native.dll', DLL)]
    if linux and os.name == 'nt':
        from doctor.script import jass_native
        targets.append(('x86_64-unknown-linux-gnu', 'libchecks_native.so', 'checks_native.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('checks_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(folder, dest))
        done.append(os.path.join(folder, dest))
    return done
