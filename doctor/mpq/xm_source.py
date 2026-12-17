# The readable source of an xmload map: its Lua modules decompiled, its JASS, its loader and what its DLL holds, in one folder.
import collections
import os
import re
import struct



DLL_NAME = 'luahelper.tga'
NATIVE_SIG = re.compile(rb'(?<=\x00)([A-Za-z_][A-Za-z0-9_]*)\(((?:[IRSBCV]|H[a-z]+;)*)\)([IRSBCV]|H[a-z]+;)(?=\x00)')
LIBRARY_MARKS = (
    ('Lua 5.3', rb'Lua 5\.3(?:\.\d)?'),
    ('cocos2d-x', rb'cocos2d-x[- ][0-9.]+'),
    ('libcurl', rb'libcurl/[0-9.]+|CURLOPT_|A libcurl function'),
    ('OpenSSL', rb'OpenSSL [0-9][0-9a-z.]+'),
    ('libsodium', rb'sodium_init|crypto_secretbox|libsodium'),
    ('LZ4', rb'LZ4_decompress_safe'),
    ('zlib', rb'(?:inflate|deflate) [0-9.]+ Copyright'),
    ('spine', rb'spine::|Spine'),
    ('libpng', rb'libpng'),
    ('libjpeg', rb'JPEGLIB|libjpeg'),
    ('FreeType', rb'FreeType'),
    ('tolua++', rb'tolua'),
    ('Detours', rb'\.detour'),
)


class SourceError(Exception):
    pass


def _pe(dll):
    import pefile
    return pefile.PE(data=dll, fast_load=False)


def natives_table(dll):
    out, seen = [], set()
    for m in NATIVE_SIG.finditer(dll):
        k = m.group(1).decode('ascii')
        if k in seen:
            continue
        seen.add(k)
        out.append((k, m.group(2).decode('ascii'), m.group(3).decode('ascii')))
    return out


def _jass_type(t):
    return {'I': 'integer', 'R': 'real', 'S': 'string', 'B': 'boolean', 'C': 'code', 'V': 'nothing'}.get(t) or \
        (t[1:-1] if t.startswith('H') else t)


def native_line(name, params, ret):
    ps = re.findall(r'[IRSBCV]|H[a-z]+;', params)
    args = ', '.join(_jass_type(p) for p in ps) or 'nothing'
    return 'native %s takes %s returns %s' % (name, args, _jass_type(ret))


def embedded_lua(dll):
    out = []
    for m in re.finditer(rb'[\t\n\r\x20-\x7e\x80-\xfe]{300,}', dll):
        t = m.group()
        if b'uniform ' in t or b'#ifdef' in t or b'#if ' in t:
            continue
        kw = len(re.findall(rb'\b(?:local|function|end|return|then)\b', t))
        if kw < 8 or b'end' not in t:
            continue
        try:
            text = t.decode('gbk')
        except UnicodeDecodeError:
            text = t.decode('utf-8', 'replace')
        out.append((m.start(), text))
    return out


def _call_targets(dll, pe):
    import capstone
    base = pe.OPTIONAL_HEADER.ImageBase
    text = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text']
    if not text:
        return set()
    s = text[0]
    lo, hi = base + s.VirtualAddress, base + s.VirtualAddress + s.Misc_VirtualSize
    raw = dll[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    targets = set()
    for k in range(len(raw) - 5):
        if raw[k] == 0xE8:
            t = (lo + k + 5 + struct.unpack_from('<i', raw, k + 1)[0]) & 0xFFFFFFFF
            if lo <= t < hi:
                targets.add(t)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    good = set()
    for t in targets:
        o = t - lo
        if o + 16 > len(raw):
            continue
        ins = list(md.disasm(raw[o:o + 16], t, count=2))
        if ins and ins[0].mnemonic not in ('add', 'int3') or (ins and raw[o] == 0x55):
            good.add(t)
    return good


def _pe_lite(dll):
    if dll[:2] != b'MZ':
        raise SourceError('the DLL is not a PE file')
    p = struct.unpack_from('<I', dll, 0x3C)[0]
    if dll[p:p + 4] != b'PE\0\0':
        raise SourceError('the DLL is not a PE file')
    machine, nsec, stamp = struct.unpack_from('<HHI', dll, p + 4)
    optsize = struct.unpack_from('<H', dll, p + 20)[0]
    base = struct.unpack_from('<I', dll, p + 24 + 28)[0]
    secs = []
    q = p + 24 + optsize
    for k in range(nsec):
        name, vsize, va, rsize, roff = struct.unpack_from('<8sIIII', dll, q + 40 * k)
        secs.append((name.rstrip(b'\0').decode('latin-1'), va, vsize, roff, rsize))
    return machine, base, stamp, secs


def _entropy(b):
    import math
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = float(len(b))
    return -sum(v / n * math.log(v / n, 2) for v in c.values())


def dll_report(dll):
    machine, base, stamp, secs = _pe_lite(dll)
    r = {'size': len(dll), 'machine': hex(machine), 'image_base': hex(base),
         'timestamp': stamp, 'sections': [], 'imports': {}, 'exports': [], 'libraries': {},
         'rtti_namespaces': {}, 'natives': {}, 'embedded_lua': 0, 'functions': None, 'cjk_strings': 0}
    for name, va, vsize, roff, rsize in secs:
        r['sections'].append((name, hex(base + va), vsize, round(_entropy(dll[roff:roff + rsize]), 2)))
    try:
        pe = _pe(dll)
    except ImportError:
        pe = None
    if pe is not None:
        for d in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
            r['imports'][d.dll.decode('latin-1')] = [i.name.decode('latin-1') if i.name else '#%d' % (i.ordinal or 0)
                                                     for i in d.imports]
        if hasattr(pe, 'DIRECTORY_ENTRY_EXPORT'):
            r['exports'] = [(e.name or b'').decode('latin-1') for e in pe.DIRECTORY_ENTRY_EXPORT.symbols]
    for name, pat in LIBRARY_MARKS:
        m = re.search(pat, dll)
        if m:
            r['libraries'][name] = m.group().decode('latin-1')[:60]
    ns = collections.Counter()
    for m in re.finditer(rb'\.\?A[VU]([A-Za-z0-9_<>$?@]+?)@@', dll):
        parts = m.group(1).split(b'@')
        ns[(parts[-1] if len(parts) > 1 else b'(global)').decode('latin-1')] += 1
    r['rtti_namespaces'] = dict(ns.most_common(25))
    r['rtti_classes'] = sum(ns.values())
    nat = natives_table(dll)
    c = collections.Counter('XM' if n.startswith('XM') else 'Dz' if n.startswith('Dz') else 'game'
                            for n, _p, _r in nat)
    r['natives'] = dict(c)
    r['embedded_lua'] = len(embedded_lua(dll))
    if pe is not None:
        try:
            r['functions'] = len(_call_targets(dll, pe))
        except ImportError:
            r['functions'] = None
    r['cjk_strings'] = len(re.findall(rb'(?:[\xe4-\xe9][\x80-\xbf]{2}){2,}', dll))
    r['source_files'] = sorted(set(m.group(1).decode('latin-1') for m in
                                   re.finditer(rb'(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9_]{2,40}\.cpp)(?=\x00)', dll)))
    return r


def report_text(r, natives_used=None):
    L = ['The DLL (%s, %d bytes, machine %s, image base %s)' % (DLL_NAME, r['size'], r['machine'], r['image_base']), '']
    L.append('Sections:')
    for n, va, size, ent in r['sections']:
        L.append('  %-9s %s  %10d bytes  entropy %.2f' % (n, va, size, ent))
    L.append('')
    L.append(
        'Functions found by their calls (x86 has no function table; called only through pointers are not counted):'
        ' %s' % (r['functions'] if r['functions'] is not None else 'not counted here (pefile and capstone missing)')
    )
    L.append('C++ classes (RTTI type names): %d; by namespace: %s' % (
        r.get('rtti_classes', 0), ', '.join('%s %d' % kv for kv in r['rtti_namespaces'].items())))
    L.append('Libraries recognized by their own strings: %s' % (
        '; '.join('%s (%s)' % kv for kv in r['libraries'].items()) or 'none'))
    L.append('Exports: %d (%s...)' % (len(r['exports']), ', '.join(r['exports'][:6])))
    L.append('Imports: %s' % '; '.join('%s %d' % (k, len(v)) for k, v in r['imports'].items()))
    L.append('Native signatures the DLL lists (the list its [AC] checker hooks; dll/natives.txt): %s' % ', '.join(
        '%s %d' % kv for kv in sorted(r['natives'].items())))
    L.append('The names the Lua calls on `japi` (XMShowEffect, XMGetLocalPlayer...) are not in the DLL as text: not in '
             'clear, UTF-16 or one-byte XOR (its strings are built at run time, as the pack salt is).')
    if r.get('source_files'):
        L.append('C++ source files it names (%d): %s' % (len(r['source_files']), ', '.join(r['source_files'])))
    L.append('Lua source compiled into the DLL as text: %d piece(s) (dll/embedded_N.lua)' % r['embedded_lua'])
    L.append('UTF-8 Chinese strings in the DLL: %d (the game text is in the Lua modules)' % r['cjk_strings'])
    return '\n'.join(L) + '\n'


def loader_text(code, dll):
    from doctor.script import lua53_decompile
    text, st = lua53_decompile.decompile(code)
    m = re.search(r'local (\w+) = function\((\w+)\)\n\s+return (\w+)\((\w+), \2, \2\)\nend', text)
    if m and dll:
        h = m.group(1)

        def byte(mm):
            k = int(mm.group(1))
            return str(dll[k - 1]) if 0 < k <= len(dll) else mm.group(0)
        text = re.sub(r'\b%s\((\d+)\)' % h, byte, text)
        text = re.sub(r'\b(\d+) << 24 \| (\d+) << 16 \| (\d+) << 8 \| (\d+)\b',
                      lambda mm: '0x%08x' % ((int(mm.group(1)) << 24) | (int(mm.group(2)) << 16) |
                                             (int(mm.group(3)) << 8) | int(mm.group(4))), text)
        c = re.search(r'local (\w+) = string\.char\n', text)
        if c:
            def chars(mm):
                nums = [int(x) for x in mm.group(1).split(', ')]
                if any(n > 255 for n in nums):
                    return mm.group(0)
                return lua53_decompile.string_literal(bytes(nums))
            text = re.sub(r'\b%s\(((?:\d+, )*\d+)\)' % c.group(1), chars, text)
    return text, st


def lua_modules(archive, log=print):
    from doctor.mpq import xm_pkg
    if xm_pkg.opens(archive):
        package = archive.read('game.pkg')
        if package[:5] == b'XMPKG':
            zf = xm_pkg.xmpkg_zip(package, archive.read(DLL_NAME))
            mods = {}
            with zf:
                for n in zf.namelist():
                    d = zf.read(n)
                    if d[:4] == b'\x1bLua':
                        mods[n] = d
            return 'xmpkg', mods
        mods = {}
        for name, data in xm_pkg.entries(archive):
            if data[:4] == b'\x1bLua':
                mods[name] = data
        return 'pkg', mods
    if xm_pkg.opens_loose(archive):
        mods = {}
        for bi in archive.pointed_blocks():
            try:
                data = archive.read(None, bi=bi, hash_key=archive.unnamed_key(bi))
            except Exception:
                continue
            if not data or data[:4] != b'LuaB':
                continue
            try:
                plain = xm_pkg.undo_luab(data)
            except xm_pkg.PackError:
                continue
            name = xm_pkg.module_name(xm_pkg.lua_source(plain)) or 'unnamed/block_%d.lua' % bi
            mods[name.replace(chr(92), '/')] = plain
        return 'loose', mods
    return None, {}


def _natives_used(mods):
    from doctor.script import lua_bytecode
    c = collections.Counter()
    for data in mods.values():
        try:
            main, _w = lua_bytecode.load(data)
        except ValueError:
            continue
        for s in lua_bytecode.strings(main):
            if s[:2] in (b'XM', b'Dz') and re.match(rb'^(?:XM|Dz)[A-Za-z0-9_]+$', s):
                c[s.decode('ascii')] += 1
    return c


def _safe(folder, name):
    parts = [p for p in name.replace(chr(92), '/').split('/') if p not in ('', '.', '..')]
    parts = [re.sub(r'[<>:"|?*\x00-\x1f]', '_', p) for p in parts]
    return os.path.join(folder, *parts) if parts else None


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode('utf-8', 'surrogateescape'))


JAPI_REF = re.compile(r'\bjapi\.([A-Za-z_][A-Za-z0-9_]*)')
LUA_DEF = re.compile(r'(?m)^\s*(?:function\s+)?[a-z]+\.((?:XM|Dz)[A-Za-z0-9_]*)\s*(?:=\s*([^\n]+)|\()')


def extract(map_path, out, verify=False, log=print, progress=None, game_dir=None):
    from doctor.mpq import mpqread
    from doctor.script import lua53_decompile
    a = mpqread.Archive(map_path)
    has = dict((n, bool(a.find(n))) for n in (DLL_NAME, 'war3map.jx', 'xmload.lua', 'game.pkg', 'game.pem'))
    if not (has[DLL_NAME] or has['war3map.jx']):
        raise SourceError('not an xmload map: no %s and no war3map.jx' % DLL_NAME)
    s = {'map': map_path, 'out': out, 'written': [], 'form': None, 'modules': 0, 'functions': 0, 'structured': 0,
         'listing': 0, 'identical': None, 'compiled': None, 'jass': None, 'loader': None, 'dll': None,
         'natives_used': 0, 'natives_missing': [], 'native_map': None}
    japi_refs, lua_defs = set(), set()
    dll = a.read(DLL_NAME) if has[DLL_NAME] else b''
    form, mods = lua_modules(a, log)
    s['form'] = form
    log('%d Lua module(s) (%s)' % (len(mods), form or 'no pack this reads'))
    tot_same = tot_comp = 0
    for k, (name, data) in enumerate(sorted(mods.items())):
        text, st = lua53_decompile.decompile(data, name)
        rel = name if name.lower().endswith('.lua') else name + '.lua'
        p = _safe(os.path.join(out, 'lua'), rel)
        if p is None:
            continue
        head = '-- %s: decompiled from Lua 5.3 bytecode (%s)\n' % (rel, lua53_decompile.lua_bytecode_source(data) or
                                                                   'no debug source')
        _write(p, head + text)
        s['written'].append(os.path.relpath(p, out))
        japi_refs.update(JAPI_REF.findall(text))
        lua_defs.update(n for n, rhs in LUA_DEF.findall(text) if not rhs.strip().startswith('japi.'))
        s['functions'] += st['functions']
        s['structured'] += st['structured']
        s['listing'] += st['failed']
        if verify:
            v = lua53_decompile.verify(data, text)
            tot_same += v['same']
            tot_comp += 1 if v['compiled'] else 0
        if progress and k % 25 == 0:
            progress(k, len(mods))
        if k and k % 100 == 0:
            log('   %d/%d modules' % (k, len(mods)))
    s['modules'] = len(mods)
    if verify:
        s['identical'], s['compiled'] = tot_same, tot_comp
    if has['war3map.jx']:
        from doctor.mpq import xm_jx
        try:
            j = xm_jx.decode(a.read('war3map.jx'), xm_jx.archive_key(a))
            p = os.path.join(out, 'jass', 'war3map.j')
            _write(p, j if isinstance(j, bytes) else j.encode('utf-8', 'surrogateescape'))
            s['written'].append(os.path.relpath(p, out))
            txt = j.decode('utf-8', 'replace') if isinstance(j, bytes) else j
            s['jass'] = {'lines': txt.count('\n'), 'functions': len(re.findall(r'(?m)^\s*function\s', txt)),
                         'exec_lua': re.findall(r'exec-lua:\s*([^"]+)"', txt)}
        except Exception as e:
            s['jass'] = {'error': '%s: %s' % (type(e).__name__, e)}
    if has['xmload.lua']:
        code = a.read('xmload.lua')
        if code[:4] == b'\x1bLua':
            text, st = loader_text(code, dll)
            p = os.path.join(out, 'loader', 'xmload.lua')
            _write(
                p, '-- xmload.lua: the loader of the map, decompiled; byte(dll, n) folded from %s\n' % DLL_NAME + text
            )
            s['written'].append(os.path.relpath(p, out))
            s['loader'] = {'functions': st['functions'], 'listing': st['failed'],
                           'writes_dll': bool(re.search(r'\.dll ', text)), 'hooks': sorted(set(
                               re.findall(r'\["(\w+)"\] = function', text)))}
    used = _natives_used(mods)
    if dll:
        r = dll_report(dll)
        nat = natives_table(dll)
        declared = set(n for n, _p, _r in nat)
        s['dll'] = r
        p = os.path.join(out, 'dll', 'report.txt')
        _write(p, report_text(r))
        s['written'].append(os.path.relpath(p, out))
        p = os.path.join(out, 'dll', 'natives.txt')
        _write(p, '// the native signatures %s lists (%d; the list its [AC] checker hooks), as JASS\n'
               % (DLL_NAME, len(nat)) +
               '\n'.join(native_line(*x) for x in nat) + '\n')
        s['written'].append(os.path.relpath(p, out))
        for k, (off, text) in enumerate(embedded_lua(dll), 1):
            p = os.path.join(out, 'dll', 'embedded_%d.lua' % k)
            _write(p, '-- Lua text inside %s at file offset 0x%x\n' % (DLL_NAME, off) + text)
            s['written'].append(os.path.relpath(p, out))
        s['natives_missing'] = sorted(n for n in used if n not in declared)
    else:
        declared = set()
    mapped = {}
    game_dir = game_dir or os.environ.get('XM_GAME_DIR')
    if dll and game_dir:
        mapped = _native_map(a, dll, out, game_dir, used, s, log)
    elif dll:
        s['native_map'] = {'error': 'no Warcraft III 1.27a folder given (--game=), so the encrypted native names '
                                    'were not read'}
    s['natives_used'] = len(used)

    def where(n):
        if n in mapped:
            return 'native of the DLL', 'native of the DLL: C function 0x%08x %s' % mapped[n]
        if n in lua_defs:
            return "defined in the map's Lua", "defined in the map's Lua"
        if mapped and n in japi_refs:
            return ('japi name the DLL does not register',
                    "japi name the DLL does not register (the platform client's own, or nil)")
        if n in declared:
            return 'in the [AC] list of the DLL', 'in the [AC] list of the DLL'
        if mapped:
            return 'cited without a binding', 'cited without a japi or Lua binding (a string)'
        return 'not in the list', ('not in the list' if dll else '?')
    p = os.path.join(out, 'natives_used.txt')
    _write(p, '// the XM*/Dz* names the Lua modules cite: constant uses, and where each one comes from\n'
           + '\n'.join('%-44s %6d  %s' % (n, c, where(n)[1])
                        for n, c in sorted(used.items(), key=lambda kv: (-kv[1], kv[0]))) + '\n')
    if mapped:
        s['natives_kinds'] = dict(collections.Counter(where(n)[0] for n in used))
    s['written'].append(os.path.relpath(p, out))
    p = os.path.join(out, 'README.txt')
    _write(p, readme(s))
    s['written'].append(os.path.relpath(p, out))
    return s


def _native_map(a, dll, out, game_dir, used, s, log):
    from doctor.mpq import xm_emu

    def read_file(n):
        try:
            return a.read(n)
        except Exception:
            return None
    try:
        r = xm_emu.native_map(dll, read_file, game_dir, log=log)
    except xm_emu.EmuError as e:
        s['native_map'] = {'error': str(e)}
        return {}
    except Exception as e:
        s['native_map'] = {'error': '%s: %s' % (type(e).__name__, e)}
        return {}
    s['native_map'] = {'count': len(r['natives']), 'seconds': r['seconds'], 'stop': r['stop'],
                       'used': sum(1 for n, _f, _g in r['natives'] if n in used)}
    if not r['natives']:
        s['native_map']['error'] = 'the start-up ran (%s) but no native table was found' % r['stop']
        return {}
    p = os.path.join(out, 'dll', 'natives_map.txt')
    _write(p, xm_emu.map_text(r, xm_emu.summaries(dll, r['natives']), {n: '%d uses' % c for n, c in used.items()}))
    s['written'].append(os.path.relpath(p, out))
    return {n: (f, g) for n, f, g in r['natives']}


def readme(s):
    L = ['The readable source of %s' % os.path.basename(s['map']), '']
    L.append('Where the game is:')
    if s['modules']:
        L.append('  lua/      %d Lua module(s) from %s, decompiled: %d functions, %d rebuilt as Lua, %d as an '
                 'instruction listing' % (s['modules'], {'pkg': 'game.pkg', 'xmpkg': 'the XMPKG package',
                                                        'loose': 'the LuaB files of the MPQ'}.get(s['form'], '?'),
                                          s['functions'], s['structured'], s['listing']))
        if s['identical'] is not None:
            L.append('            compiled again by Lua 5.3: %d of %d functions give the same instructions and '
                     'constants as the map (%d of %d modules compile)' % (s['identical'], s['functions'], s['compiled'],
                                                                         s['modules']))
    else:
        L.append('  lua/      no Lua module this can open')
    j = s.get('jass') or {}
    if j.get('error'):
        L.append('  jass/     war3map.jx did not read: %s' % j['error'])
    elif j:
        L.append('  jass/     war3map.j from war3map.jx: %d lines, %d functions (common.j and Blizzard.j included); '
                 'it starts the Lua with %s' % (j['lines'], j['functions'],
                                                ', '.join('"exec-lua: %s"' % x for x in j['exec_lua']) or 'nothing'))
    lo = s.get('loader')
    if lo:
        L.append('  loader/   xmload.lua, the first Lua the map runs: it %s and replaces %s' % (
            'writes the DLL to disk under a game AI file name' if lo['writes_dll'] else 'loads the DLL',
            ', '.join(lo['hooks']) or 'nothing'))
    r = s.get('dll')
    if r:
        L.append('  dll/      %s: the runtime of the xmload family, not the game: %s functions, %d C++ classes '
                 '(%s), libraries %s; it lists %d native signatures (%s)' % (
                     DLL_NAME, r['functions'] if r['functions'] is not None else 'its', r.get('rtti_classes', 0),
                     ', '.join(list(r['rtti_namespaces'])[:5]), ', '.join(r['libraries']) or 'none',
                     sum(r['natives'].values()), ', '.join('%s %d' % kv for kv in sorted(r['natives'].items()))))
    m = s.get('native_map')
    if m and m.get('count') and not m.get('error'):
        L.append('  dll/natives_map.txt: the %d natives the DLL registers (name, C function, signature), read from its '
                 'own memory after its start-up ran under CPU emulation (%.0f s); the Lua cites %d of them' % (
                     m['count'], m['seconds'], m['used']))
    elif m and m.get('error'):
        L.append('  dll/natives_map.txt: not made: %s' % m['error'])
    if s.get('natives_kinds'):
        L.append('  natives_used.txt: %d XM*/Dz* names the Lua cites: %s' % (
            s['natives_used'], ', '.join('%d %s' % (c, k) for k, c in sorted(s['natives_kinds'].items(),
                                                                              key=lambda kv: -kv[1]))))
    else:
        L.append('  natives_used.txt: %d XM*/Dz* names the Lua cites%s' % (
            s['natives_used'], ('; %d of them are not in the native list of the DLL' % len(s['natives_missing']))
            if s['natives_missing'] else ''))
    return '\n'.join(L) + '\n'
