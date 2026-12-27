# Runs the single-player analysis of single_player.analyze in native code (native/single_player_scan, Rust), over the text or the shared JASS tree stream, and reads the war3map.wts table when its library is there; the same result as the Python without it.
import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CRATE = os.path.join(ROOT, 'common', 'native', 'single_player_scan')
DLL = 'single_player_scan.so' if sys.platform.startswith('linux') else 'single_player_scan.dll'
VERSION = 2
_LOADED_DLL = [None]
_NATIVE_SOUND = [None]


def _paths():
    out = [os.environ.get('SINGLE_PLAYER_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.join(ROOT, 'common', 'cache', 'single_player_scan', DLL)]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('SINGLE_PLAYER_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.single_player_scan_versao.argtypes = []
                    dll.single_player_scan_versao.restype = ctypes.c_uint32
                    if not 1 <= dll.single_player_scan_versao() <= VERSION:
                        continue
                    vp, sz = ctypes.c_void_p, ctypes.c_size_t
                    f = dll.single_player_scan_analyze
                    f.argtypes = [ctypes.c_char_p, sz, ctypes.c_uint32, ctypes.c_char_p, sz,
                                  ctypes.POINTER(vp), ctypes.POINTER(sz)]
                    f.restype = ctypes.c_int
                    if hasattr(dll, 'single_player_scan_analyze_stream'):
                        g = dll.single_player_scan_analyze_stream
                        g.argtypes = [ctypes.c_char_p, sz, ctypes.c_char_p, sz,
                                      ctypes.POINTER(vp), ctypes.POINTER(sz)]
                        g.restype = ctypes.c_int
                    if hasattr(dll, 'single_player_scan_wts'):
                        g = dll.single_player_scan_wts
                        g.argtypes = [ctypes.c_char_p, sz, ctypes.POINTER(vp), ctypes.POINTER(sz)]
                        g.restype = ctypes.c_int
                    dll.single_player_scan_free.argtypes = [vp, sz]
                    dll.single_player_scan_free.restype = None
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0] or None


def _encode_strings(strings):
    if not strings:
        return struct.pack('<I', 0)
    if not isinstance(strings, dict):
        return None
    pieces = [struct.pack('<I', len(strings))]
    for k, v in strings.items():
        if isinstance(k, bool) or not isinstance(k, int) or not isinstance(v, str):
            return None
        if not -(1 << 63) <= k < (1 << 63):
            return None
        byte_total = v.encode('utf-8', 'surrogatepass')
        if len(byte_total) > 0xFFFFFFFF:
            return None
        pieces.append(struct.pack('<qI', k, len(byte_total)))
        pieces.append(byte_total)
    return b''.join(pieces)


class Native(object):
    def __init__(self, dll):
        self.dll = dll
        self.stream_fn = getattr(dll, 'single_player_scan_analyze_stream', None)
        self.wts_fn = getattr(dll, 'single_player_scan_wts', None)

    def _decode(self, p, n, rc):
        if rc != 0 or not p.value:
            if p.value:
                self.dll.single_player_scan_free(p, n.value)
            return None
        try:
            raw = ctypes.string_at(p.value, n.value)
        finally:
            self.dll.single_player_scan_free(p, n.value)
        try:
            out = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            return None
        if not isinstance(out, dict) or 'found' not in out or 'sites' not in out or \
                'other_uses' not in out or 'cheat' not in out:
            return None
        return out

    def analyze(self, text, language, strings=None):
        if language not in ('jass', 'lua') or not isinstance(text, str):
            return None
        try:
            tb = text.encode('utf-8', 'surrogatepass')
            sb = _encode_strings(strings)
        except (UnicodeError, TypeError, ValueError):
            return None
        if sb is None:
            return None
        p, n = ctypes.c_void_p(), ctypes.c_size_t()
        rc = self.dll.single_player_scan_analyze(
            tb, len(tb), 0 if language == 'jass' else 1, sb, len(sb), ctypes.byref(p), ctypes.byref(n))
        return self._decode(p, n, rc)

    def analyze_stream(self, stream, strings=None):
        if self.stream_fn is None or not isinstance(stream, (bytes, bytearray, memoryview)):
            return None
        try:
            sb = _encode_strings(strings)
            tb = bytes(stream)
        except (UnicodeError, TypeError, ValueError):
            return None
        if sb is None:
            return None
        p, n = ctypes.c_void_p(), ctypes.c_size_t()
        rc = self.stream_fn(tb, len(tb), sb, len(sb), ctypes.byref(p), ctypes.byref(n))
        return self._decode(p, n, rc)

    def wts_strings(self, raw):
        if self.wts_fn is None or raw is None:
            return {} if raw is None or raw == b'' else None
        if not isinstance(raw, (bytes, bytearray, memoryview)):
            return None
        tb = bytes(raw)
        p, n = ctypes.c_void_p(), ctypes.c_size_t()
        rc = self.wts_fn(tb, len(tb), ctypes.byref(p), ctypes.byref(n))
        if rc != 0 or not p.value:
            if p.value:
                self.dll.single_player_scan_free(p, n.value)
            return None
        try:
            buf = ctypes.string_at(p.value, n.value)
        finally:
            self.dll.single_player_scan_free(p, n.value)
        try:
            if len(buf) < 4:
                return None
            count = struct.unpack_from('<I', buf, 0)[0]
            off, out = 4, {}
            for _ in range(count):
                kl = struct.unpack_from('<I', buf, off)[0]
                off += 4
                kb = buf[off:off + kl]
                off += kl
                bl = struct.unpack_from('<I', buf, off)[0]
                off += 4
                byte_total = buf[off:off + bl]
                off += bl
                out[int(kb)] = byte_total.decode('utf-8', 'replace')
            if off != len(buf):
                return None
            return out
        except (ValueError, IndexError, struct.error):
            return None


def load_data():
    if os.environ.get('SINGLE_PLAYER_NATIVE') == '0' or sys.platform == 'emscripten':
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
    raise SystemExit('single_player_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None, linux=False):
    folder = output or os.path.normpath(os.path.join(HERE, '..', 'cache', 'single_player_scan'))
    os.makedirs(folder, exist_ok=True)
    target_dir = os.environ.get('SINGLE_PLAYER_NATIVE_TARGET') or os.path.normpath(
        os.path.join(HERE, '..', 'cache', 'native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'libsingle_player_scan.so' if os.name != 'nt' else 'single_player_scan.dll', DLL)]
    if linux and os.name == 'nt':
        from doctor.script import jass_native
        targets.append(('x86_64-unknown-linux-gnu', 'libsingle_player_scan.so', 'single_player_scan.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('single_player_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(folder, dest))
        done.append(os.path.join(folder, dest))
    return done
