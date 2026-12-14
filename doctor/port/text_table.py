# Puts back into the script the texts and numbers a platform DLL filled in at startup from a hidden Lua table (the script without texts of its own).
import base64
import itertools

from doctor.port import fast_rx as re
from doctor.script import lua_bytecode
from doctor.script import lua53_translate


RX_DECL_LINE = re.compile(r'(?m)^[ \t]*hashtable[ \t]+(\w+)[ \t]*=[ \t]*InitHashtable[ \t]*\([ \t]*\)')
RX_B64 = re.compile(rb'[A-Za-z0-9+/]+={0,2}')
LUA_B64 = b'G0x1YVM'
FLAG_EXISTS = 0x80000000
FLAG_ENCRYPT = 0x00010000
MAX_MIDDLE = 7
DLLS = ['wenhao_plugin.tga']


class TableError(ValueError):
    pass


class NoBytecode(TableError):
    pass


def detect(body_text):
    for m in RX_DECL_LINE.finditer(body_text):
        ht = m.group(1)
        if ('LoadStr(%s,LoadInteger(%s,0,' % (ht, ht)) not in body_text:
            continue
        all_entries = len(re.findall(r'\b%s\b' % ht, body_text))
        read_back = len(re.findall(r'\b(?:LoadStr|LoadInteger|HaveSaved\w+)[ \t]*\([ \t]*%s[ \t]*,' % ht, body_text))
        if all_entries == 1 + read_back:
            return ht
    return None


def rx_reads(ht):
    return (re.compile(r'LoadStr\(%s,LoadInteger\(%s,0,(\d+)\),(\d+)\)' % (ht, ht)),
            re.compile(r'LoadInteger\(%s,0,(\d+)\)' % ht))


def chunks(file_):
    out = {}
    for bi in range(file_.h.block_n):
        fl = file_.blocks[bi][3] if bi < len(file_.blocks) else 0
        if not (fl & FLAG_EXISTS) or fl == 0xFFFFFFFF or fl & FLAG_ENCRYPT:
            continue
        try:
            d = file_.read(None, bi=bi)
        except Exception:
            continue
        if d and RX_B64.fullmatch(d):
            out[bi] = d
    return out


def _simulate(main, ht):
    lt = lua53_translate
    strs, ints = [], []
    for g in lua_bytecode.walk(main):
        k = g['consts']
        reg = {}

        def rk(c):
            return ('k', k[c & 0xFF]) if c & 0x100 else reg.get(c)
        code = g['code']
        for pc, ins in enumerate(code):
            op, a = ins & 0x3F, (ins >> 6) & 0xFF
            c, b, bx = (ins >> 14) & 0x1FF, (ins >> 23) & 0x1FF, (ins >> 14) & 0x3FFFF
            if op == lt.LOADK:
                reg[a] = ('k', k[bx])
            elif op == lt.LOADKX:
                reg[a] = ('k', k[code[pc + 1] >> 6]) if pc + 1 < len(code) else None
            elif op == lt.MOVE:
                reg[a] = reg.get(b)
            elif op == lt.GETTABUP:
                ch = rk(c)
                reg[a] = ('g', ch[1]) if ch and ch[0] == 'k' and isinstance(ch[1], bytes) else None
            elif op == lt.CALL:
                f = reg.get(a)
                fname = f[1] if f and f[0] == 'g' else None
                if fname in (b'SaveStr', b'SaveInteger', b'SaveReal', b'SaveBoolean'):
                    args = [reg.get(a + 1 + i) for i in range(max(b - 1, 0))]
                    if not args or args[0] != ('g', ht.encode()):
                        pass
                    elif fname not in (b'SaveStr', b'SaveInteger') or b != 5 or any(
                            x is None or x[0] != 'k' for x in args[1:]):
                        raise TableError('a write to %s that is not a constant (%s, pc %d)' % (ht, fname.decode(), pc))
                    else:
                        v = tuple(x[1] for x in args[1:])
                        (strs if fname == b'SaveStr' else ints).append(v)
                for r in range(a, a + 256):
                    reg.pop(r, None)
            elif op in (lt.JMP, lt.EQ, lt.LT, lt.LE, lt.TEST, lt.FORLOOP, lt.FORPREP, lt.TFORLOOP):
                reg.clear()
            elif op in (lt.LOADNIL, lt.SELF, lt.VARARG, lt.TFORCALL):
                for r in range(a, a + 256):
                    reg.pop(r, None)
            elif op not in (lt.SETTABUP, lt.SETTABLE, lt.SETLIST, lt.RETURN, lt.EXTRAARG):
                reg[a] = None
    return strs, ints


NAMES_OF_THE_MAP = ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'war3map.w3i', 'war3map.wts', 'war3map.wtg',
                    'war3map.wct', 'war3map.w3e', 'war3map.doo', 'war3mapUnits.doo', 'war3map.w3r', 'war3map.w3c',
                    'war3map.w3s', 'war3map.shd', 'war3map.mmp', 'war3map.imp', 'war3mapMisc.txt', 'war3mapSkin.txt',
                    'war3mapExtra.txt', 'war3map.w3u', 'war3map.w3t', 'war3map.w3b', 'war3map.w3d', 'war3map.w3a',
                    'war3map.w3h', 'war3map.w3q', '(listfile)', '(attributes)')


def named_blocks(file_):
    from doctor.mpq import mpqread
    try:
        name_list = list(mpqread.listfile_names(file_))
    except Exception:
        name_list = []
    out = set()
    for n in name_list + list(NAMES_OF_THE_MAP):
        try:
            e = file_.find(n)
        except Exception:
            return set()
        if e:
            out.add(e[1])
    return out


def chunk(file_, ht):
    ps = chunks(file_)
    if not any(d.startswith(LUA_B64) for d in ps.values()):
        raise NoBytecode('no base64 chunk starts with the Lua 5.3 header')
    with_name = named_blocks(file_)
    unnamed = dict((bi, d) for bi, d in ps.items() if bi not in with_name)
    if len(unnamed) < len(ps) and sum(1 for d in unnamed.values() if d.startswith(LUA_B64)) == 1:
        proven = _arrangements(unnamed, ht)
        if proven:
            if len(proven) != 1:
                raise TableError('%d arrangement(s) of the %d base64 pieces prove out (1 expected)'
                                 % (len(proven), len(unnamed)))
            return proven[0]
    proven = _arrangements(ps, ht)
    if len(proven) != 1:
        raise TableError('%d arrangement(s) of the %d base64 pieces prove out (1 expected)' % (len(proven), len(ps)))
    return proven[0]


def _pieces_read(ps, order, n):
    missing = (n + 2) // 3 * 4
    for k, bi in enumerate(order):
        missing -= len(ps[bi])
        if missing <= 0:
            return order[:k + 1]
    return order


def _arrangements(ps, ht):
    first_pieces = [bi for bi, d in ps.items() if d.startswith(LUA_B64)]
    if len(first_pieces) != 1:
        raise TableError('%d base64 piece(s) start with the Lua 5.3 header (1 expected)' % len(first_pieces))
    rest = [bi for bi in sorted(ps) if bi != first_pieces[0]]
    if not rest:
        candidates = [()]
        last = []
    else:
        with_padding = [bi for bi in rest if ps[bi].endswith(b'=')]
        short_record = min(len(ps[bi]) for bi in rest)
        short_names = [bi for bi in rest if len(ps[bi]) == short_record]
        last = with_padding if len(with_padding) == 1 else (short_names if len(short_names) == 1 else [])
        middle = [bi for bi in rest if bi not in last]
        if len(middle) > MAX_MIDDLE:
            raise TableError('%d pieces without a known order (the limit is %d)' % (len(middle), MAX_MIDDLE))
        candidates = itertools.permutations(middle)
    prune = not any(b'=' in ps[bi] for bi in first_pieces + [bi for bi in rest if bi not in last])
    stall = None
    proven = []
    for perm in candidates:
        order = first_pieces + list(perm) + last
        if stall is not None and order[:len(stall)] == stall:
            continue
        reader = None
        try:
            data_bytes = base64.b64decode(b''.join(ps[bi] for bi in order), validate=True)
            reader = lua_bytecode.Reader(data_bytes)
            main = reader.function()
        except Exception:
            main = None
        if main is None or reader.i != len(data_bytes):
            if prune and reader is not None:
                stall = _pieces_read(ps, order, reader.i)
            continue
        table = lua53_translate.opcode_table(main)
        if table is None:
            continue
        try:
            lua53_translate.translate(data_bytes, 'text_table')
            lua53_translate.renumber(main, table)
            strs, ints = _simulate(main, ht)
        except Exception:
            continue
        children = [f for _, f, _ in strs]
        if not strs or children != sorted(children):
            continue
        proven.append((data_bytes, order, strs, ints))
    return proven


ESCAPES = {0x5C: b'\\\\', 0x22: b'\\"', 0x0A: b'\\n', 0x0D: b'\\r', 0x09: b'\\t'}


def literal(s):
    truncated = False
    while True:
        try:
            s.decode('utf-8')
            break
        except UnicodeDecodeError as e:
            if e.end < len(s) or e.start < len(s) - 3:
                raise TableError('text that is not UTF-8 in the middle: %r' % s[:60])
            s, truncated = s[:e.start], True
    return '"' + b''.join(ESCAPES.get(c, bytes([c])) for c in s).decode('latin-1') + '"', truncated


def whole(v):
    v &= 0xFFFFFFFF
    v = v - 0x100000000 if v >= 0x80000000 else v
    return '(%d)' % v if v < 0 else str(v)


def recover(body_text, ht, strs, ints):
    vi = {}
    for parent, n, v in ints:
        if parent != 0 or n in vi:
            raise TableError('SaveInteger(%s, %r, %r) outside the form (0, a unique n)' % (ht, parent, n))
        vi[n] = v
    vs = {}
    for parent, child, s in strs:
        if (parent, child) in vs:
            raise TableError('SaveStr(%s, %r, %r) repeated' % (ht, parent, child))
        vs[(parent, child)] = s
    rs, ri = rx_reads(ht)
    info = {'hashtable': ht, 'texts': len(vs), 'integers': len(vi), 'str_swaps': 0, 'int_swaps': 0, 'cut_texts': 0}
    missing = []

    def swap_str(m):
        hash_key = (vi.get(int(m.group(1))), int(m.group(2)))
        if hash_key not in vs:
            missing.append(m.group(0))
            return m.group(0)
        lit, truncated = literal(vs[hash_key])
        info['str_swaps'] += 1
        info['cut_texts'] += truncated
        return lit

    def swap_int(m):
        n = int(m.group(1))
        if n not in vi:
            missing.append(m.group(0))
            return m.group(0)
        info['int_swaps'] += 1
        return whole(vi[n])
    t = rs.sub(swap_str, body_text)
    t = ri.sub(swap_int, t)
    if missing:
        raise TableError('%d read(s) of %s with no value in the table: %s' % (len(missing), ht, missing[:3]))
    leftover = len(re.findall(r'\b%s\b' % ht, t))
    if leftover != 1:
        raise TableError(
            '%s is left %d time(s) in the script after the swap (1 expected: the declaration)' % (ht, leftover)
        )
    return t, info


def prepare(body_text, map_path):
    ht = detect(body_text)
    if not ht:
        return body_text, None
    from doctor.mpq import mpqread
    try:
        _, order, strs, ints = chunk(mpqread.Archive(map_path), ht)
    except NoBytecode as e:
        print('WARNING text_table: the script only reads the hashtable %s, but %s: it stays as it is' % (ht, e))
        return body_text, None
    t, info = recover(body_text, ht, strs, ints)
    info['chunks'] = order
    return t, info


def report_data(info):
    if info:
        print(
            'table %s: %d text(s) and %d integer(s) from the Lua bytecode (pieces %s); %d LoadStr and %d LoadInteger replaced '
            'by the literal; %d text(s) cut in the middle of a character'
            % (
                info['hashtable'],
                info['texts'],
                info['integers'],
                info['chunks'],
                info['str_swaps'],
                info['int_swaps'],
                info['cut_texts'],
            )
        )
