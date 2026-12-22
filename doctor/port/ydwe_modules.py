# Finds the Lua modules of a YDWE Lua engine map (Lua 5.3 bytecode or text) and the name each one is required by.
import collections
import re

from doctor.script import lua_bytecode
from doctor.script import ydwe_aes


ENGINE_TEMPLATES = ('?.lua', '?\\init.lua', 'scripts\\?.lua', 'scripts\\?\\init.lua', 'script\\?.lua',
                    'script\\?\\init.lua', 'w3x2lni\\plugin\\import\\scripts\\?.lua')
RX_TEXT = re.compile(rb'^(?:\xef\xbb\xbf)?\s*(?:--|local\s|require\s*[\(\'"]|function\s|return\s|if\s|for\s|'
                     rb'[A-Za-z_\x80-\xff][\w.\x80-\xff]*\s*[=(:\[\'"{])')
RX_NAME_TOKEN = re.compile(r'^[^\s\\/:*?"<>|\x00-\x1f]{1,80}$')
RX_PACKED_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_.]{0,40}$')
DATA_EXTS = ('.ini', '.txt', '.json', '.lni', '.xml', '.slk', '.cfg', '.csv', '.lua', '.dat')
RX_CITED_FILE = re.compile(r'[\\/][^\\/]*\.[A-Za-z]\w{1,11}$')
EXT_MEDIA = ('.mdx', '.mdl', '.blp', '.tga', '.dds', '.png', '.jpg', '.mp3', '.wav', '.ogg', '.flac', '.mpq', '.w3x',
             '.w3m', '.dll', '.exe', '.ttf', '.lua')
DATA_CAP = 4 << 20
EHTA_FOLDER = 'ehta\\'
EHTA_TEMPLATE = EHTA_FOLDER + '?.lua'


def _decode_name(b):
    return b.decode('utf-8', 'surrogateescape')


def _spellings(fname):
    if fname.isascii():
        return [fname]
    out = [fname]
    b = fname.encode('utf-8', 'surrogateescape')
    if max(b, default=0) < 0x80:
        return out
    try:
        out.append(b.decode('gbk'))
    except UnicodeDecodeError:
        pass
    try:
        out.append(b.decode('utf-8').encode('gbk').decode('utf-8', 'surrogateescape'))
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass
    return list(dict.fromkeys(out))


_PAIR_TABLE = {}


def _pairs_of(a):
    k = id(a)
    p = _PAIR_TABLE.get(k)
    if p is None or p[0] is not a:
        ht = a.ht
        p = (a, set((ht[4 * i], ht[4 * i + 1]) for i in range(len(ht) // 4) if ht[4 * i + 3] < 0xFFFFFFFE))
        _PAIR_TABLE.clear()
        _PAIR_TABLE[k] = p
    return p[1]


_VAR = {}


def _variants(s):
    v = _VAR.get(s, False)
    if v is not False:
        return v
    if s.isascii():
        v = None
    else:
        b = s.encode('utf-8', 'surrogateescape')
        v = {'raw_data': s}
        try:
            v['g'] = b.decode('gbk')
        except UnicodeDecodeError:
            pass
        try:
            v['u'] = b.decode('utf-8').encode('gbk').decode('utf-8', 'surrogateescape')
        except (UnicodeDecodeError, UnicodeEncodeError):
            pass
    if len(_VAR) > 400000:
        _VAR.clear()
    _VAR[s] = v
    return v


def _combine(pieces):
    vs = [_variants(p) for p in pieces]
    if all(v is None for v in vs):
        return [''.join(pieces)]
    label_set = None
    for v in vs:
        if v is not None:
            label_set = set(v) if label_set is None else label_set & set(v)
    return list(dict.fromkeys(''.join(p if v is None else v[r] for p, v in zip(pieces, vs))
                              for r in ('raw_data', 'g', 'u') if r in label_set))


LOOKUP_BATCH = 50000


def existing_ones(a, cands):
    import itertools
    from doctor.mpq import mpqlib
    pairs = _pairs_of(a)
    out = []
    cands = iter(cands)
    while True:
        batch = list(itertools.islice(cands, LOOKUP_BATCH))
        if not batch:
            return out
        listing = [(''.join(c), g) if isinstance(c, tuple) else (c, g)
                   for c in batch for g in (_combine(c) if isinstance(c, tuple) else _spellings(c))]
        if not listing:
            continue
        bs = [g.replace('/', '\\').encode('utf-8', 'surrogateescape') for _c, g in listing]
        h1 = mpqlib.hashstr_batch(bs, 1)
        h2 = mpqlib.hashstr_batch(bs, 2)
        out += [listing[i] for i in range(len(listing)) if (int(h1[i]), int(h2[i])) in pairs]


_LABEL_CODE = {'raw_data': 0, 'g': 1, 'u': 2}
_SEARCH = []


def _native_search():
    if not _SEARCH:
        try:
            from doctor.script import jass_native
            _SEARCH.append(jass_native.load_names())
        except Exception:
            _SEARCH.append(None)
    return _SEARCH[0]


def existing_product(a, folders, name_list, exts):
    lookup = _native_search()
    if lookup is None:
        return existing_ones(a, ((p, n, e) for p in folders for n in name_list for e in exts))

    def item_entries(listing):
        out = []
        for s in listing:
            v = _variants(s)
            if v is None:
                out.append(s.encode('ascii'))
            else:
                out.append(dict((_LABEL_CODE[r], g.replace('/', '\\').encode('utf-8', 'surrogateescape'))
                                for r, g in v.items()))
        return out
    matches = lookup(item_entries(folders), item_entries(name_list), item_entries(exts), _pairs_of(a))
    if matches is None:
        return existing_ones(a, ((p, n, e) for p in folders for n in name_list for e in exts))
    label_set = dict((v, k) for k, v in _LABEL_CODE.items())
    out = []
    for i, j, k, r in sorted(matches):
        pieces = (folders[i], name_list[j], exts[k])
        g = ''.join(p if _variants(p) is None else _variants(p)[label_set[r]] for p in pieces)
        out.append((''.join(pieces), g))
    return out


def _block_of_name(a, fname, spelling=False):
    from doctor.mpq import mpqlib
    pairs = _pairs_of(a)
    for g in _spellings(fname):
        gb = g.replace('/', '\\')
        if (mpqlib.hashstr(gb, 1), mpqlib.hashstr(gb, 2)) not in pairs:
            continue
        try:
            r = a.find(g)
        except Exception:
            r = None
        if r is not None:
            return (r[1], g) if spelling else r[1]
    return (None, None) if spelling else None


def name_from_source(source):
    if not source:
        return None
    t = _decode_name(source.lstrip(b'@=')).replace('/', '\\')
    low = t.lower()
    i = low.rfind('\\map\\')
    if i >= 0:
        return t[i + 5:]
    return t.rsplit('\\', 1)[-1]


def _classify(d):
    if d[:4] == b'\x1bLua':
        return 'bytecode'
    if d[:2] == b'MZ':
        return 'dll'
    if b'\x00' not in d[:4096] and RX_TEXT.match(d[:300]):
        try:
            d[:65536].decode('utf-8')
        except UnicodeDecodeError as e:
            if not (len(d) > 65536 and e.start >= 65536 - 3):
                try:
                    d[:65536].decode('gbk')
                except UnicodeDecodeError as e2:
                    if not (len(d) > 65536 and e2.start >= 65536 - 3):
                        return None
        if b'end' in d or b'return' in d or _compile_lua(d):
            return 'body_text'
    return None


_LUA = []


def _compile_lua(d):
    try:
        if not _LUA:
            from lupa import lua53
            L = lua53.LuaRuntime(encoding=None)
            _LUA.append(L.eval('function(s) return load(s, "=m", "t", {}) ~= nil end'))
        if _LUA[0](d):
            return True
        from doctor.port import ydwe_port
        segments = ydwe_port._non_ascii_ids(d)
        if not segments:
            return False
        pieces, end_pos = [], 0
        for n, (i, j) in enumerate(segments):
            pieces += [d[end_pos:i], b'__ydwe_u%d__' % n]
            end_pos = j
        pieces.append(d[end_pos:])
        return bool(_LUA[0](b''.join(pieces)))
    except Exception:
        return False


_LUA_ESCAPES = {b'n': b'\n', b't': b'\t', b'r': b'\r', b'a': b'\a', b'b': b'\b', b'f': b'\f', b'v': b'\v'}


def _unescape_2(s):
    if b'\\' not in s:
        return s

    def singular(m):
        e = m.group(1)
        if e[:1].isdigit():
            return bytes([int(e) & 0xFF])
        return _LUA_ESCAPES.get(e, e)
    return re.sub(rb'\\(\d{1,3}|.)', singular, s)


def _text_strings(d):
    return [_unescape_2(m.group(2)) for m in re.finditer(rb'(["\'])((?:(?!\1)[^\\\r\n]|\\.){1,120})\1', d)]


RX_KEY_HEX = re.compile(rb'''['"][0-9a-f]{64}['"]''')


def open_ttp2(block_list, log=None):
    log = log or (lambda s: None)
    stubs = [
        bi for bi, (f, d) in sorted(block_list.items()) if f == 'body_text' and d.startswith(b'return require("__p_')
    ]
    if not stubs:
        return {}
    try:
        from doctor.script import ttp2
    except Exception:
        return {}
    loader_blocks = [
        bi
        for bi, (f, d) in sorted(block_list.items())
        if f == 'body_text' and b'crypto.open(' in d and b'TPS1' in d and ttp2.RX_KEY.search(_decode_name(d))
    ]
    keys = [
        bi for bi, (f, d) in sorted(block_list.items()) if f == 'body_text' and len(d) < 1024 and RX_KEY_HEX.search(d)
    ]
    stub_texts = dict((bi, _decode_name(block_list[bi][1])) for bi in stubs)
    for lb in loader_blocks:
        lt = _decode_name(block_list[lb][1])
        key_mod = ttp2.RX_KEY.search(lt).group(1)
        for kb in keys:
            if kb == lb:
                continue
            name_list = set(s.loader for s in (ttp2.stub_of(t) for t in stub_texts.values()) if s)
            for fname in sorted(name_list):
                texts = dict(('%d.lua' % bi, t) for bi, t in stub_texts.items())
                texts[fname + '.lua'] = lt
                texts[key_mod + '.lua'] = _decode_name(block_list[kb][1])
                try:
                    pr = ttp2.Protection(None, texts=texts)
                    listing = pr.stubs()
                    if not listing:
                        continue
                    pr.opens(listing[0][1])
                except Exception:
                    continue
                out = {}
                for details, s in listing:
                    try:
                        out[int(details[:-4])] = (pr.opens(s), pr, s)
                    except ttp2.TTP2Error as e:
                        log('   TTP2 block %s: %s' % (details[:-4], e))
                log('   TTP2: %d Lua modules decrypted (loader block %d, key block %d)' % (len(out), lb, kb))
                return out
    return {}


def pack_entries(data_bytes):
    try:
        fn, whole = lua_bytecode.load(data_bytes)
    except Exception:
        return []
    if not whole:
        return []
    consts = lua_bytecode.strings(fn)
    if len(consts) < 6 or consts[0] not in (b'_PACK_', '_PACK_'):
        return []
    b = lambda x: x.encode('latin-1') if isinstance(x, str) else bytes(x)
    out = []
    if not (len(consts) > 5 and b(consts[2]) == b'a' and b(consts[4]) == b'd'):
        return []
    pairs = [(b(consts[1]), b(consts[3]), b(consts[5]))]
    i = 6
    while i + 2 < len(consts):
        al = b(consts[i + 1])
        dt = b(consts[i + 2])
        if len(al) != 64:
            break
        try:
            header = pack_decode(al, dt[:16])
        except Exception:
            break
        if not header or (not header.startswith(b'\x1bLua') and not header[:1].isalpha() and header[:1] not in b'-('):
            break
        pairs.append((b(consts[i]), al, dt))
        i += 3
    for nm, al, dt in pairs:
        try:
            out.append((nm.decode('utf-8', 'surrogateescape'), al, dt))
        except Exception:
            pass
    return out


def _b64_translate(alpha):
    global _B64_TABLE
    try:
        return _B64_TABLE[alpha]
    except KeyError:
        pass
    std = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
    tab = bytearray(range(256))
    for i, c in enumerate(alpha):
        tab[c] = std[i]
    for i, c in enumerate(std):
        if c not in alpha:
            tab[c] = 61
    t = bytes(tab)
    _B64_TABLE[alpha] = t
    return t


_B64_TABLE = {}


def pack_decode(alpha, data):
    import base64
    if isinstance(alpha, str):
        alpha = alpha.encode('latin-1')
    if isinstance(data, str):
        data = data.encode('latin-1')
    tab = _b64_translate(alpha)
    try:
        return base64.b64decode(data.translate(tab), validate=False)
    except Exception:
        data = data[:data.find(b'=') if b'=' in data else None]
        data = bytes(c for c in data if c in alpha)
        data += b'=' * (-len(data) % 4)
        return base64.b64decode(data.translate(tab), validate=False)


def _may_be_module(a, bi):
    from doctor.mpq import mpqread
    try:
        _off, _cs, fs, fl = a.blocks[bi]
        if fl & mpqread.FLAG_ENCRYPT:
            return True
        v, p = a.validate_light(bi, None)
    except Exception:
        return True
    if v != 'ok' or not p:
        return True
    p = bytes(p)
    if p[:4] == b'\x1bLua' or p[:2] == b'MZ':
        return True
    if b'\x00' not in p[:4096] and (len(p) < 300 and len(p) < fs or RX_TEXT.match(p[:300])):
        return True
    return not ydwe_aes.start_refuses(p)


def _ehta_folder_modules(a, block_list):
    try:
        lf = a.read('(listfile)') or b''
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return {}
    out = {}
    for ln in lf.decode('utf-8', 'replace').splitlines():
        n = ln.strip().replace('/', '\\')
        if not n.lower().startswith(EHTA_FOLDER) or not n.lower().endswith('.lua'):
            continue
        try:
            r = a.find(n)
        except Exception:
            r = None
        if r is not None and r[1] in block_list:
            out.setdefault(r[1], n)
    return out


def collect(a, hash_entries=(), log=None, ttp2=False):
    from doctor.mpq import mpqnames
    log = log or (lambda s: None)
    block_list = {}
    dll = []
    encrypted_count = {}
    for bi in a.pointed_blocks():
        if not _may_be_module(a, bi):
            continue
        d = mpqnames.read_unnamed(a, bi, whole=True)
        if d is None:
            continue
        if d[:1] != b'\x1b' and ydwe_aes.looks_ciphered(d):
            encrypted_count[bi] = d
            continue
        if not d.strip():
            block_list[bi] = ('body_text', b'')
            continue
        forma = _classify(d)
        if forma == 'dll':
            dll.append((bi, d))
        elif forma:
            block_list[bi] = (forma, d)
    unclosed = ydwe_aes.map_own(a, encrypted_count, log)['lua_modules'] if encrypted_count else {}
    for bi, d in encrypted_count.items():
        d = unclosed.get(bi, d)
        forma = _classify(d) if d else 'body_text'
        if forma in ('bytecode', 'body_text'):
            block_list[bi] = (forma, d)
    opened_ttp2 = open_ttp2(block_list, log) if ttp2 else {}
    for bi, (d, _pr, _s) in opened_ttp2.items():
        block_list[bi] = (_classify(d) if d else 'body_text') or 'body_text', d
    name_list = {}
    origin = {}
    packed = {}
    cited = set(hash_entries)
    paths = set()
    templates = list(ENGINE_TEMPLATES)
    from_ehta = _ehta_folder_modules(a, block_list)
    if from_ehta:
        templates.append(EHTA_TEMPLATE)
    for bi, (forma, d) in sorted(block_list.items()):
        if forma == 'bytecode':
            try:
                fn, _ = lua_bytecode.load(d)
            except Exception as e:
                log('   block %d: bytecode that does not load (%s)' % (bi, e))
                continue
            consts = lua_bytecode.strings(fn)
            if consts and consts[0] in (b'_PACK_', '_PACK_'):
                for _nm, _al, _dt in pack_entries(d):
                    _dec = pack_decode(_al, _dt)
                    _path_of = _nm.replace('/', '\\')
                    if not _path_of.lower().endswith('.lua'):
                        _path_of = _path_of.replace('.', '\\') + '.lua'
                    if _path_of not in packed:
                        packed[_path_of] = {
                            'block_entry': bi, 'data_bytes': _dec, 'origin': 'pack',
                            'forma': 'bytecode' if _dec[:4] == b'\x1bLua' else 'body_text'}
                    if _dec[:5] != b'\x1bLuaS':
                        continue
                    try:
                        _pfn, _ = lua_bytecode.load(_dec)
                        for _c in lua_bytecode.strings(_pfn):
                            _pt = _decode_name(_c)
                            if RX_PACKED_NAME.match(_pt):
                                cited.add(_pt)
                    except Exception:
                        pass
                    _p = 0
                    while True:
                        _p = _dec.find(b'CzDoLib', _p)
                        if _p < 0:
                            break
                        _q = _p + 7
                        _p = _q
                        if _q + 1 < len(_dec) and _dec[_q] == 4:
                            _n = _dec[_q + 1] - 1
                            if 1 <= _n <= 80:
                                _nx = _dec[_q + 2:_q + 2 + _n]
                                try:
                                    _nx = _nx.decode('utf-8', 'surrogateescape')
                                except Exception:
                                    continue
                                if RX_NAME_TOKEN.match(_nx) and not _nx.lower().endswith(
                                        ('.lua', '.mdx', '.mdl', '.blp', '.tga')):
                                    cited.add(_nx)
            n = name_from_source(fn.get('source'))
            if n:
                name_list.setdefault(bi, n)
                origin.setdefault(bi, 'debug')
        else:
            consts = _text_strings(d)
        for c in consts:
            t = _decode_name(c)
            if '?' in t and ('.lua' in t or ';' in t):
                for m in t.split(';'):
                    m = m.strip().replace('/', '\\')
                    if (
                        m.count('?') == 1
                        and m.endswith('.lua')
                        and ':' not in m
                        and '%' not in m
                        and m not in templates
                    ):
                        templates.append(m)
            elif RX_NAME_TOKEN.match(t) and not t.lower().endswith(('.mdx', '.mdl', '.blp', '.tga', '.mp3', '.wav')):
                cited.add(t)
            elif ('\\' in t or '/' in t) and len(t) < 400 and t.rstrip(';').endswith(('\\', '/')):
                paths.add(t)
            elif ('\\' in t or '/' in t) and len(t) < 260 and RX_CITED_FILE.search(t) and \
                    not t.lower().endswith(EXT_MEDIA):
                paths.add(t)
    for bi, n in list(name_list.items()):
        b, g = _block_of_name(a, n, spelling=True)
        if b is not None and b != bi:
            del name_list[bi]
            origin.pop(bi, None)
        elif b == bi:
            name_list[bi] = g
            origin[bi] = 'debug+hash'
    from_block = dict((b, n) for b, n in name_list.items())
    for bi, n in from_ehta.items():
        from_block[bi] = n
        origin[bi] = 'hash'

    def try_batch(cands, matches=None):
        achou = 0
        for _c, g in (existing_ones(a, cands) if matches is None else matches):
            try:
                r = a.find(g)
            except Exception:
                r = None
            if r is not None and r[1] in block_list and (r[1] not in from_block or origin.get(r[1]) == 'debug'):
                from_block[r[1]] = g
                origin[r[1]] = 'hash'
                achou += 1
        return achou
    cands = []
    for c in sorted(cited):
        base = c.replace('.', '\\') if not c.lower().endswith('.lua') else c[:-4].replace('.', '\\')
        for m in templates:
            cands.append(m.replace('?', base))
            cands.append(m.replace('?', c))
        if not c.lower().endswith(('.lua', '.luac', '.mdx', '.mdl', '.blp', '.tga', '.png', '.jpg', '.mp3', '.wav')):
            cands.append(c)
    try_batch(cands)
    file_set = _storm_data(a, cited, block_list, paths, templates)
    from_data = set()
    for d in file_set.values():
        t = d.decode('utf-8', 'surrogateescape')
        from_data.update(m.group(1) or m.group(2) or m.group(3) for m in re.finditer(
            r'''^\s*\[\s*(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^\]\r\n]+?))\s*\]''', t, re.M))
        from_data.update(m.group(2) for m in re.finditer(r'''(["'])([^"'\r\n\\]{1,40})\1''', t))
    short_names = set(c for c in cited | from_data if '\\' not in c and '/' not in c and len(c) <= 40)
    short_names |= set((c[:-4] if c.lower().endswith('.lua') else c).replace('.', '\\') for c in cited
                       if '.' in c.strip('.') and '\\' not in c and '/' not in c and len(c) <= 60)
    short_names = sorted(short_names)
    prefixes = set(c.replace('.', '\\').rstrip('\\') for c in cited if c.endswith(('.', '\\', '/')) and len(c) > 1)
    visited = set()

    def rounds():
        for _run_once in range(6):
            folders = set(n.rsplit('\\', 1)[0] for n in from_block.values() if '\\' in n)
            for p in prefixes:
                for m in templates:
                    if m.endswith('?.lua'):
                        folders.add((m[:-5] + p).strip('\\'))
            added = folders - visited
            if not added or len(from_block) == len(block_list):
                break
            visited.update(added)
            matches = existing_product(a, [p + '\\' for p in sorted(added)], short_names, ['.lua', '\\init.lua'])
            if not try_batch(None, matches):
                break
    rounds()
    nameless = [
        bi for bi in block_list if bi not in from_block and block_list[bi][0] == 'body_text' and block_list[bi][1]
    ]
    if nameless:
        children_of = collections.defaultdict(set)
        for n in from_block.values():
            p = n.rsplit('\\', 1)[0] if '\\' in n else ''
            if '\\' in p:
                children_of[p.rsplit('\\', 1)[0]].add(p)
        parent_folders = sorted(p for p, f in children_of.items() if len(f) >= 2)
        own = set()
        for bi in nameless:
            own.update(t for t in (_decode_name(c) for c in _text_strings(block_list[bi][1]))
                       if t and '\\' not in t and '/' not in t and len(t) <= 40)
        if parent_folders and own:
            subfolders = [m + '\\' + c + '\\' for m in parent_folders for c in short_names]
            if try_batch(None, existing_product(a, subfolders, sorted(own), ['.lua'])):
                rounds()
    lua_modules = {}
    for bi, (forma, d) in sorted(block_list.items()):
        n = from_block.get(bi)
        if n is None:
            continue
        hash_key = n.replace('/', '\\')
        if hash_key.lower() in (k.lower() for k in lua_modules):
            continue
        lua_modules[hash_key] = {'block_entry': bi, 'data_bytes': d, 'forma': forma, 'origin': origin.get(bi, '?')}
    for _name, _m in packed.items():
        lua_modules[_name] = _m
    unnamed = sorted(bi for bi in block_list if bi not in from_block and block_list[bi][1])
    log('   Lua modules: %d named (%d by debug info, %d by the MPQ hash, %d packed), %d without a name; %d DLL(s); '
        '%d data file(s) for jass.storm'
        % (len(lua_modules), sum(1 for m in lua_modules.values() if m['origin'].startswith('debug')),
           sum(1 for m in lua_modules.values() if m['origin'] == 'hash'),
           sum(1 for m in lua_modules.values() if m['origin'] == 'pack'), len(unnamed), len(dll), len(file_set)))
    return {'lua_modules': lua_modules, 'unnamed': unnamed, 'dll': dll, 'templates': templates, 'file_set': file_set,
            'encrypted_count': len(unclosed), 'ttp2': dict((bi, (pr, s)) for bi, (_d, pr, s) in opened_ttp2.items())}


RX_JASS_LITERAL = re.compile(r'"((?:[^"\\\r\n]|\\.){1,260})"')
ORIGINAL_CAP = 256 << 20


def originals(a, jass_text, col):
    import hashlib
    served = set(k.lower() for k in col.get('file_set', {}))
    cands = sorted(set(m.group(1).replace('\\\\', '\\') for m in RX_JASS_LITERAL.finditer(jass_text)
                       if '\n' not in m.group(1) and ' ' not in m.group(1).strip()))
    out = {}
    for c, g in existing_ones(a, cands):
        k = g.replace('/', '\\')
        if k.lower() in served or k.lower().endswith(('.mdx', '.mdl', '.blp', '.tga', '.mp3', '.wav', '.dds')):
            continue
        try:
            d = a.read(g)
        except Exception:
            d = None
        if d is None or len(d) > ORIGINAL_CAP:
            continue
        out[c] = (hashlib.sha1(d).hexdigest(), hashlib.md5(d).hexdigest())
    return out


def _cited_folders(paths, templates):
    import ntpath
    roots = set([''])
    for m in templates:
        for end_pos in ('?\\init.lua', '?.lua'):
            if m.endswith(end_pos):
                roots.add(m[:-len(end_pos)])
    out = set()
    for c in paths:
        for part in c.split(';'):
            part = part.strip().replace('/', '\\')
            if not part.endswith('\\') or ':' in part.replace('$MapPath$', ''):
                continue
            for r in (roots if '$' in part else ('',)):
                p = re.sub(r'\$[^$]*\$', lambda _m: r, part)
                p = ntpath.normpath(p) if p.strip('\\') else ''
                if p.startswith('..') or p == '.':
                    continue
                out.add(p.rstrip('\\') + '\\' if p else '')
    return sorted(out)


def _from_folder(a, folder, ext):
    try:
        lf = a.read('(listfile)') or b''
    except BaseException:
        return []
    folder = folder.lower()
    out = []
    for n in lf.decode('utf-8', 'surrogateescape').splitlines():
        n = n.strip()
        if n.lower().startswith(folder) and n.lower().endswith(ext):
            out.append(n)
    return out


def _storm_data(a, cited, block_list, paths=(), templates=ENGINE_TEMPLATES):
    out = {}
    seen = set()
    total = [0]

    def take_batch(cands, matches=None):
        new_ones = []
        if matches is None:
            matches = existing_ones(a, [c if isinstance(c, tuple) else c.replace('/', '\\') for c in cands])
        for c, g in matches:
            if g.lower() in seen or g.lower().startswith('war3map'):
                continue
            seen.add(g.lower())
            try:
                r = a.find(g)
                d = a.read(g) if r is not None and r[1] not in block_list else None
            except Exception:
                d = None
            if d and len(d) <= DATA_CAP and total[0] + len(d) <= 4 * DATA_CAP:
                out[g] = d
                total[0] += len(d)
                new_ones.append((c, g))
        return new_ones
    take_batch([c for c in sorted(cited) if c.lower().endswith(DATA_EXTS)])
    roots = set([''])
    for m in templates:
        for end_pos in ('?\\init.lua', '?.lua'):
            if m.endswith(end_pos):
                roots.add(m[:-len(end_pos)])
    with_folder = sorted(set(c.replace('/', '\\').lstrip('\\') for c in paths
                             if not c.rstrip(';').endswith(('\\', '/')) and '$' not in c and ':' not in c))
    subfolders = []
    if with_folder:
        for _c, g in take_batch([r + c for c in with_folder for r in sorted(roots)]):
            if g.lower().endswith('.iniconfig') and g in out:
                p = g[:g.rfind('\\') + 1]
                for ln in out[g].decode('utf-8', 'surrogateescape').splitlines():
                    ln = ln.strip().replace('/', '\\').strip('\\')
                    if ln:
                        subfolders.append(p + ln + '\\')
            ext = '.xml' if g.lower().endswith('.xmlconfig') else '.ini' if g.lower().endswith('.iniconfig') else None
            if ext and g in out:
                for ln in out[g].decode('utf-8', 'surrogateescape').splitlines():
                    ln = ln.strip().replace('/', '\\').strip('\\')
                    for folder in (ln, ln.split('\\', 1)[1] if '\\' in ln else ''):
                        if folder:
                            take_batch(_from_folder(a, folder + '\\', ext))
    folders = _cited_folders([c for c in paths if '$' in c], templates)
    name_list = set(c for c in cited if len(c) <= 24 and '.' not in c) | set([''])
    work_queue = list(folders) + subfolders
    visited = set()
    while work_queue and len(visited) < 400:
        batch = sorted(set(work_queue) - visited)
        work_queue = []
        visited.update(batch)
        matches = take_batch(None, existing_product(a, batch, sorted(name_list), ['.ini', '.config', '.iniconfig']))
        while matches:
            new_ones = []
            for c, g in matches:
                if g.lower().endswith('.iniconfig') and g in out:
                    p = g[:g.rfind('\\') + 1]
                    for ln in out[g].decode('utf-8', 'surrogateescape').splitlines():
                        ln = ln.strip().replace('/', '\\').strip('\\')
                        if ln:
                            work_queue.append(p + ln + '\\')
                    continue
                if not g.lower().endswith('.config'):
                    continue
                p = c[:c.rfind('\\') + 1]
                for ln in out[g].decode('utf-8', 'surrogateescape').splitlines():
                    ln = ln.strip().replace('/', '\\').strip('\\')
                    if not ln:
                        continue
                    sub = ln.rsplit('\\', 1)
                    name_list.add(sub[-1])
                    if len(sub) == 2:
                        work_queue.append(p + sub[0] + '\\')
                    new_ones += [(p, ln, ext) for ext in ('.ini', '.config')]
            matches = take_batch(new_ones)
    return out
