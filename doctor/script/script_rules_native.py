# Runs the script rules, the jass_items facts, the reference tables of reforged_check and the script name words of wc3_versoes in native code (native/script_rules, Rust) over the shared tree stream when its library is there; the same items and tables as the Python without it.
import ctypes
import os
import shutil
import struct
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CRATE = os.path.join(ROOT, 'common', 'native', 'script_rules')
DLL = 'script_rules.so' if sys.platform.startswith('linux') else 'script_rules.dll'
VERSION = 2
OP_REFERENCE = 1
OP_RULES = 2
OP_NAMES = 3
_LOADED_DLL = [None]


def _paths():
    out = [os.environ.get('SCRIPT_RULES_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.join(ROOT, 'common', 'cache', 'script_rules', DLL)]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.environ.get('SCRIPT_RULES_NATIVE') == '0' or sys.platform == 'emscripten':
            return None
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.sr_versao.argtypes = []
                    dll.sr_versao.restype = ctypes.c_uint32
                    if dll.sr_versao() != VERSION:
                        continue
                    dll.sr_call.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                                            ctypes.c_size_t]
                    dll.sr_call.restype = ctypes.c_int64
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                break
    return _LOADED_DLL[0] or None


def available():
    return _dll() is not None


def _pk(b):
    return struct.pack('<I', len(b)) + b


def _call(op, req, initial_size=None):
    dll = _dll()
    if not dll:
        return None
    sz = max(256, len(req) + 256 if initial_size is None else initial_size)
    while True:
        out = ctypes.create_string_buffer(sz)
        n = dll.sr_call(op, req, len(req), ctypes.cast(out, ctypes.c_void_p), sz)
        if n >= 0:
            return out.raw[:n]
        if n == -1:
            sz *= 2
            if sz > (1 << 31):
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

    def i32(self):
        v = struct.unpack_from('<i', self.b, self.p)[0]
        self.p += 4
        return v

    def bytes(self):
        n = self.u32()
        v = self.b[self.p:self.p + n]
        if len(v) != n:
            raise ValueError('short response')
        self.p += n
        return v

    def text(self):
        return self.bytes().decode('utf-8', 'surrogateescape')


def _text_bytes(body_text):
    if isinstance(body_text, bytes):
        return body_text
    return body_text.encode('utf-8', 'surrogateescape')


def _parse_text(body_text):
    if body_text[:1] == '\ufeff':
        body_text = body_text[1:]
    elif body_text[:3] == '\xef\xbb\xbf':
        body_text = body_text[3:]
    return body_text


def _stream(body_text):
    try:
        if os.environ.get('JASS_NATIVE') == '0':
            return None
        from doctor.script import jass_ast
        return jass_ast.native_stream_shared(body_text)
    except Exception:
        return None


def _tables(raw):
    r = _R(raw)
    out = {}
    n = r.u32()
    out['natives'] = {}
    for _ in range(n):
        name = r.text()
        params = r.u32()
        out['natives'][name] = params
    out['common_globals'] = [r.text() for _ in range(r.u32())]
    n = r.u32()
    out['ai_natives'] = {}
    for _ in range(n):
        name = r.text()
        params = r.u32()
        out['ai_natives'][name] = params
    n = r.u32()
    out['functions'] = {}
    for _ in range(n):
        name = r.text()
        params = r.u32()
        out['functions'][name] = params
    out['blizzard_globals'] = [r.text() for _ in range(r.u32())]
    return out


def game_reference(common_text, blizzard_text, ai_text):
    try:
        if any(not isinstance(t, str) for t in (common_text, blizzard_text, ai_text)):
            return None
        req = b''.join(_pk(_text_bytes(t)) for t in (common_text, blizzard_text, ai_text))
        raw = _call(OP_REFERENCE, req)
        if raw is None:
            return None
        return _tables(raw)
    except Exception:
        return None


def script_names_native(body_text):
    try:
        if not isinstance(body_text, str):
            return None
        req = _pk(_text_bytes(body_text))
        raw = _call(OP_NAMES, req, len(req) * 2 + 4096)
        if raw is None:
            return None
        r = _R(raw)
        words = set(r.bytes().decode('ascii') for _ in range(r.u32()))
        clean = r.bytes().decode('ascii')
        if r.p != len(raw):
            return None
        return clean, words
    except Exception:
        return None


def _raw_rules(req, with_facts=False, latin=False):
    raw = _call(OP_RULES, req)
    if raw is None:
        return None
    r = _R(raw)
    hn = {'leaks': r.u32(), 'locals': r.u32(), 'functions': r.u32(), 'locals_leaking': r.u32(),
          'hot': r.u32(), 'repeat': r.u32(), 'once': r.u32(), 'unused': r.u32()}
    n = r.u32()
    item_findings = [{'rule': 'item_type_literal', 'line': r.i32(), 'value': r.i32()} for _ in range(n)]
    item_total = r.u32()
    n = r.u32()
    ren = []
    for _ in range(n):
        line = r.i32()
        old = r.text()
        new = r.text()
        count = r.u32()
        ren.append({'rule': 'renamed_native', 'line': line, 'old': old, 'new': new, 'count': count})
    ren_total = r.u32()
    n = r.u32()
    locks = []
    for _ in range(n):
        rule = r.text()
        fn = r.text()
        line = r.i32()
        sev = r.text()
        locks.append({'rule': rule, 'function': fn, 'line': line, 'severity': sev})
    applicable = r.b[r.p] != 0
    r.p += 1
    vjass = r.b[r.p] != 0
    r.p += 1
    defined = r.u32()
    called = r.u32()
    not_called = [r.text() for _ in range(r.u32())]
    not_defined = [r.text() for _ in range(r.u32())]
    out_of_order = [r.text() for _ in range(r.u32())]
    totals = None
    if r.b[r.p] != 0:
        r.p += 1
        totals = (r.u32(), r.u32(), r.u32())
    else:
        r.p += 1
    outside = []
    for _ in range(r.u32()):
        src = r.text()
        call = r.text()
        line = r.i32()
        outside.append({'from': src, 'call': call, 'line': line})
    signatures = []
    for _ in range(r.u32()):
        sig = r.text()
        count = r.u32()
        line = r.i32()
        signatures.append({'signature': sig, 'count': count, 'line': line})
    counts = tuple(r.u32() for _ in range(5))
    out = {
        'handle_nulls': hn,
        'script_lint': {'findings': item_findings + ren, 'counts': {'item_type_literal': item_total,
                                                                   'renamed_native': ren_total}},
        'script_locks': {'findings': locks, 'script': 'jass'},
        'cheat_signs': {'applicable': applicable, 'vjass': vjass, 'defined': defined, 'called': called,
                        'not_called': not_called, 'not_defined': not_defined, 'out_of_order': out_of_order,
                        'totals': totals, 'outside': outside, 'signatures': signatures,
                        'counts': dict(zip(('not_called', 'not_defined', 'out_of_order', 'outside', 'signatures'),
                                           counts))},
    }
    if not with_facts:
        return out
    def fb():
        b = r.bytes()
        return b.decode('latin-1') if latin else b.decode('utf-8', 'surrogateescape')

    facts = {
        'natives': [(fb(), r.u32()) for _ in range(r.u32())],
        'functions': [(fb(), r.u32()) for _ in range(r.u32())],
        'globals': [fb() for _ in range(r.u32())],
        'uses': [(fb(), r.u32()) for _ in range(r.u32())],
        'calls': [(fb(), r.u32(), r.u32()) for _ in range(r.u32())],
        'team_zero': r.u32(),
    }
    return out, facts


def _call_rules(body_text, old, stream, with_facts):
    if not isinstance(body_text, str):
        return None
    if stream is None:
        stream = _stream(body_text)
    if stream is None:
        return None
    from doctor.fix import handle_nulls
    from doctor.fix import script_lint
    ntypes = sorted(handle_nulls.types(None, None))
    ref = script_lint.ref_natives()
    pairs = script_lint.NATIVE_RENAMES
    if len(pairs) != 10:
        return None
    mask = bytes(1 if (o not in ref and (not ref or n in ref)) else 0 for o, n in pairs)
    tb = _text_bytes(body_text)
    req = bytearray()
    req += struct.pack('<B', 1 if old else 0)
    req += mask
    req += struct.pack('<I', len(ntypes))
    for t in ntypes:
        req += _pk(t.encode('utf-8', 'surrogateescape'))
    req += _pk(stream)
    req += _pk(tb)
    latin = False
    if with_facts:
        try:
            from doctor.script import jass_ast
            enc = jass_ast._native_bytes(_parse_text(body_text))
            latin = bool(enc and enc[1])
        except Exception:
            latin = False
    return _raw_rules(bytes(req), with_facts, latin)


def regras(body_text, old=False):
    try:
        return _call_rules(body_text, old, None, False)
    except Exception:
        return None


def rules_and_facts(body_text, old=False, stream=None):
    try:
        return _call_rules(body_text, old, stream, True)
    except Exception:
        return None


def items_from_rules(raw, old, item):
    from doctor.fix import cheat_signs
    from doctor.fix import handle_nulls
    from doctor.fix import script_lint
    from doctor.fix import script_locks
    out = []
    out += handle_nulls.reforged_items({'counts': raw['handle_nulls']}, item) or []
    out += script_lint.reforged_items(raw['script_lint'], old, item) or []
    out += script_locks.reforged_items(raw['script_locks'], item) or []
    cs = raw['cheat_signs']
    it = {'defined': cs['defined'], 'called': cs['called'], 'not_called': cs['not_called'],
          'not_defined': cs['not_defined'], 'out_of_order': cs['out_of_order']}
    if cs['totals'] is not None:
        it['totals'] = dict(zip(('not_called', 'not_defined', 'out_of_order'), cs['totals']))
    csr = {'language': 'jass', 'applicable': cs['applicable'], 'vjass': cs['vjass'], 'init_trig': it,
           'outside': cs['outside'], 'signatures': cs['signatures'], 'counts': cs['counts']}
    csr['lines'] = cheat_signs.summary(csr)
    out += cheat_signs.reforged_items(csr, item) or []
    return out


def item_entries(tree, body_text, old, item):
    try:
        if tree is not None:
            from doctor.script import jass_ast
            if not isinstance(tree, jass_ast.Script):
                return None
        raw = regras(body_text, old)
        if raw is None:
            return None
        return items_from_rules(raw, old, item)
    except Exception:
        return None


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('script_rules_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output=None, linux=False):
    if output is None:
        output = os.path.join(ROOT, 'common', 'cache', 'script_rules')
    os.makedirs(output, exist_ok=True)
    target_dir = os.environ.get('SCRIPT_RULES_CARGO_TARGET') or os.path.join(ROOT, 'common', 'cache', 'native_target')
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    targets = [(None, 'libscript_rules.so' if os.name != 'nt' else 'script_rules.dll', DLL)]
    if linux and os.name == 'nt':
        from doctor.script import jass_native
        targets.append(('x86_64-unknown-linux-gnu', 'libscript_rules.so', 'script_rules.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    done = []
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('script_rules_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        if os.name == 'nt' and tgt is None:
            origin = os.path.join(target_dir, 'release', 'script_rules.dll')
            if not os.path.isfile(origin):
                origin = os.path.join(target_dir, 'release', 'libscript_rules.dll')
        else:
            origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(output, dest))
        done.append(os.path.join(output, dest))
    return done
