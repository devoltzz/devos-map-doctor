# Runs the per-model MDX checks and the full sanity, lint and camera-at-risk check of model_check in native code (native/mdx_scan, Rust) when its library is there; the same issues as the Python without it.
import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CRATE = os.path.join(ROOT, 'common', 'native', 'mdx_scan')
DLL = 'mdx_scan.so' if sys.platform.startswith('linux') else 'mdx_scan.dll'
VERSION = 1
_LOADED_DLL = [None]
_NATIVE_SOUND = [None]


def _paths():
    out = [os.environ.get('MDX_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.join(ROOT, 'common', 'cache', 'mdx_scan', DLL)]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('MDX_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.mdx_scan_versao.argtypes = []
                    dll.mdx_scan_versao.restype = ctypes.c_uint32
                    if dll.mdx_scan_versao() != VERSION:
                        continue
                    dll.mdx_scan_model.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int,
                                                   ctypes.POINTER(ctypes.c_void_p),
                                                   ctypes.POINTER(ctypes.c_size_t)]
                    dll.mdx_scan_model.restype = ctypes.c_int
                    dll.mdx_scan_free.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
                    dll.mdx_scan_free.restype = None
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0] or None


class Native(object):
    def __init__(self, dll):
        self.dll = dll

    def scan(self, data, game=False):
        b = bytes(data)
        p, n = ctypes.c_void_p(), ctypes.c_size_t()
        rc = self.dll.mdx_scan_model(b, len(b), 1 if game else 0, ctypes.byref(p), ctypes.byref(n))
        if rc != 0 or not p.value:
            return None
        try:
            raw = ctypes.string_at(p.value, n.value)
        finally:
            self.dll.mdx_scan_free(p, n.value)
        issues = json.loads(raw.decode('utf-8'))
        for it in issues:
            if it.get('code') == 'mdx_emitter_time':
                examples = it.get('examples') or []
                for k, ex in enumerate(examples):
                    a = ex.find('\u0100')
                    b = ex.find('\u0101', a + 1) if a >= 0 else -1
                    if a >= 0 and b > a:
                        bits = int(ex[a + 1:b], 16)
                        num = str(struct.unpack('<f', struct.pack('<I', bits))[0])
                        examples[k] = ex[:a] + num + ex[b + 1:]
        return issues


def load_data():
    if os.environ.get('MDX_NATIVE') == '0' or sys.platform == 'emscripten':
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
    raise SystemExit('mdx_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output, linux=False):
    from doctor.script import jass_native
    os.makedirs(output, exist_ok=True)
    target_dir = os.environ.get('MDX_NATIVE_TARGET') or os.path.normpath(
        os.path.join(ROOT, 'common', 'cache', 'native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'libmdx_scan.so' if os.name != 'nt' else 'mdx_scan.dll', DLL)]
    if linux and os.name == 'nt':
        targets.append(('x86_64-unknown-linux-gnu', 'libmdx_scan.so', 'mdx_scan.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('mdx_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(output, dest))
        done.append(os.path.join(output, dest))
    return done
