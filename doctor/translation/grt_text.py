# Joins back the script text a protector split into letters or bytes, into whole literals.
import collections
import re

from doctor.translation import hashtable_dump as hd


RX_LOAD = re.compile(r'\bLoadStr\s*\(')
RX_TOKEN = re.compile(r'''//[^\r\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.){1,4}'|\s+|.''', re.S)


def _constant_tables(body_text, tables=None):
    writing_systems = collections.defaultdict(dict)
    refusal = {}
    for m in hd.RX_SAVE.finditer(body_text):
        args = hd._args(body_text, m.end() - 1)
        if not args or len(args) != 4:
            continue
        tb = args[0].strip()
        if tables and tb not in tables:
            continue
        if m.group(1) != 'Str':
            refusal.setdefault(tb, 'Save%s on it' % m.group(1))
            continue
        p, c = hd.key_of(args[1]), hd.key_of(args[2])
        ok, _v = hd.value_of('Str', args[3])
        if p is None or c is None or not ok:
            refusal.setdefault(tb, 'SaveStr with a key or value that is not constant')
            continue
        if (p, c) in writing_systems[tb]:
            refusal.setdefault(tb, 'the same key written twice')
            continue
        writing_systems[tb][(p, c)] = args[3].strip()
    for tb in list(writing_systems):
        if tb in refusal:
            continue
        rx = re.compile(r'\b(?:Remove\w*|Flush\w*|Save\w*)\s*\(\s*' + re.escape(tb) + r'\b')
        for m in rx.finditer(body_text):
            if not m.group(0).startswith('SaveStr'):
                refusal[tb] = 'another write to the table (%s)' % m.group(0).split('(')[0]
                break
        else:
            uses = len(re.findall(r'\b' + re.escape(tb) + r'\b', body_text))
            read_count = len(re.findall(r'\bLoad\w*\s*\(\s*' + re.escape(tb) + r'\b', body_text))
            saved = len(re.findall(r'\bSave\w*\s*\(\s*' + re.escape(tb) + r'\b', body_text))
            declared = len(re.findall(r'\bhashtable\s+' + re.escape(tb) + r'\b', body_text))
            created = len(re.findall(r'\bset\s+' + re.escape(tb) + r'\s*=\s*InitHashtable\s*\(\s*\)', body_text))
            if uses != read_count + saved + declared + created:
                refusal[tb] = 'the table shows up outside Load/Save (%d uses, %d explained)' % (
                    uses, read_count + saved + declared + created)
    return dict((tb, d) for tb, d in writing_systems.items() if tb not in refusal), refusal


def _join_literals(body_text):
    toks = [m.group(0) for m in RX_TOKEN.finditer(body_text)]
    out, n, i = [], 0, 0
    while i < len(toks):
        t = toks[i]
        if t.startswith('"'):
            current = t
            j = i + 1
            while True:
                k = j
                while k < len(toks) and toks[k].isspace() and '\n' not in toks[k]:
                    k += 1
                if k < len(toks) and toks[k] == '+':
                    k2 = k + 1
                    while k2 < len(toks) and toks[k2].isspace() and '\n' not in toks[k2]:
                        k2 += 1
                    if k2 < len(toks) and toks[k2].startswith('"'):
                        current = current[:-1] + toks[k2][1:]
                        n += 1
                        j = k2 + 1
                        continue
                break
            out.append(current)
            i = j
            continue
        out.append(t)
        i += 1
    return ''.join(out), n


_NUM_V = r"(?:\$[0-9A-Fa-f]+|0x[0-9A-Fa-f]+|0[0-7]*|[1-9][0-9]*|'[^']')"
_EXPR_V = r"[-+]?" + _NUM_V + r"(?:[-+*]+" + _NUM_V + r")*"


def _count_v(e):
    python_result = []
    for k in re.findall(r"\$[0-9A-Fa-f]+|0x[0-9A-Fa-f]+|'[^']'|\d+|[-+*]", e):
        if k.startswith('$'):
            python_result.append(str(int(k[1:], 16)))
        elif k.startswith('0x'):
            python_result.append(str(int(k[2:], 16)))
        elif k.startswith("'"):
            python_result.append(str(ord(k[1])))
        elif k.isdigit():
            python_result.append(str(int(k, 8)) if len(k) > 1 and k[0] == '0' else str(int(k)))
        else:
            python_result.append(k)
    return eval(' '.join(python_result))


def fold_arrays(body_text):
    b = body_text.encode('utf-8', 'surrogateescape')
    s = b.decode('latin-1')
    info = {}
    for fname in sorted(set(re.findall(r'\bset (\w+)\[' + _EXPR_V + r'\]="[^"\\]"', s))):
        tab = {}
        for m in re.finditer(r'\bset %s\[(%s)\]="([^"\\])"' % (re.escape(fname), _EXPR_V), s):
            tab[_count_v(m.group(1))] = m.group(2)
        if len(tab) < 8:
            continue
        rx = re.compile(r'"\+%s\[(%s)\]\+"' % (re.escape(fname), _EXPR_V))
        uses = [0]

        def swap(m):
            k = _count_v(m.group(1))
            if k not in tab:
                return m.group(0)
            uses[0] += 1
            return tab[k]
        s = rx.sub(swap, s)
        info[fname] = [len(tab), uses[0]]
    return s.encode('latin-1').decode('utf-8', 'surrogateescape'), info


RX_STRING_VECTOR = re.compile(r'\bstring\s+array\s+(\w+)')
_RX_EXPR_TOK = re.compile(r'''\s+|StringHash\s*\(\s*"((?:[^"\\]|\\.)*)"\s*\)|\$[0-9A-Fa-f]+|0[xX][0-9A-Fa-f]+|\d+|'''
                          r"""'((?:[^'\\]|\\.){1,4})'|[-+*/()]|.""", re.S)
_ESC = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f'}


def _s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= 1 << 31 else v


def _unescaped(t):
    return re.sub(r'\\(.)', lambda m: _ESC.get(m.group(1), m.group(1)), t, flags=re.S)


def _hash_128(b):
    from doctor.script import sstrhash
    return _s32(sstrhash.sstrhash2_bytes(b))


def _hash_no_slash_fold(b):
    from doctor.script import sstrhash
    return _s32(sstrhash._lookup2(bytes(x - 0x20 if 0x61 <= x <= 0x7A else x for x in b)))


HASHES = (_hash_128, _hash_no_slash_fold)


def _expr_tokens(e):
    out = []
    for m in _RX_EXPR_TOK.finditer(e):
        t = m.group(0)
        if t.isspace():
            continue
        if m.group(1) is not None:
            out.append(('h', _unescaped(m.group(1)).encode('latin-1')))
        elif m.group(2) is not None:
            v = 0
            for ch in _unescaped(m.group(2)):
                v = v * 256 + ord(ch)
            out.append(('n', v))
        elif t[0] == '$':
            out.append(('n', int(t[1:], 16)))
        elif t[:2] in ('0x', '0X'):
            out.append(('n', int(t[2:], 16)))
        elif t.isdigit():
            out.append(('n', int(t, 8) if len(t) > 1 and t[0] == '0' else int(t)))
        elif t in '+-*/()':
            out.append(('o', t))
        else:
            return None
    return out or None


def _evaluate_sum(toks, hash_fn):
    pos = [0]

    def ve():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def factor():
        k, v = ve()
        if k == 'o' and v == '-':
            pos[0] += 1
            x = factor()
            return None if x is None else _s32(-x)
        if k == 'o' and v == '+':
            pos[0] += 1
            return factor()
        if k == 'o' and v == '(':
            pos[0] += 1
            x = sum_expr()
            if ve() != ('o', ')'):
                return None
            pos[0] += 1
            return x
        if k == 'n':
            pos[0] += 1
            return _s32(v)
        if k == 'h':
            pos[0] += 1
            return hash_fn(v)
        return None

    def term():
        x = factor()
        while x is not None and ve()[0] == 'o' and ve()[1] in '*/':
            op = ve()[1]
            pos[0] += 1
            y = factor()
            if y is None or (op == '/' and y == 0):
                return None
            x = _s32(x * y) if op == '*' else _s32(int(abs(x) // abs(y)) * (1 if (x < 0) == (y < 0) else -1))
        return x

    def sum_expr():
        x = term()
        while x is not None and ve()[0] == 'o' and ve()[1] in '+-':
            op = ve()[1]
            pos[0] += 1
            y = term()
            if y is None:
                return None
            x = _s32(x + y if op == '+' else x - y)
        return x

    v = sum_expr()
    return v if pos[0] == len(toks) else None


def index_values(e):
    toks = _expr_tokens(e)
    if toks is None:
        return set()
    if not any(k == 'h' for k, _v in toks):
        v = _evaluate_sum(toks, None)
        return set() if v is None else {v}
    return set(v for v in (_evaluate_sum(toks, h) for h in HASHES) if v is not None)


def _closing_bracket(s, i):
    level, k, n = 0, i, len(s)
    while k < n:
        ch = s[k]
        if ch == '"' or ch == "'":
            k += 1
            while k < n and s[k] != ch:
                if s[k] in '\r\n' and ch == "'":
                    return -1
                k += 2 if s[k] == '\\' else 1
        elif ch == '[':
            level += 1
        elif ch == ']':
            level -= 1
            if level == 0:
                return k
        elif ch in '\r\n':
            return -1
        k += 1
    return -1


_RX_LIT_AFTER = re.compile(r'\s*=\s*("(?:[^"\\]|\\.)*")')
_RX_ONE_BYTE = re.compile(r'"(?:[^"\\]|\\.)"', re.S)
_RX_SET_BYTE = re.compile(r'\bset\s+(\w+)\s*\[[^\r\n]{1,400}?\]\s*=\s*"(?:[^"\\]|\\.)"')
_RX_SUM = re.compile(r'[-+*/]|StringHash')


def fold_sum_vectors(body_text, minimum=8):
    b = body_text.encode('utf-8', 'surrogateescape')
    s = b.decode('latin-1')
    if '[' not in s:
        return body_text, {}, {}, 0
    counts = collections.Counter(m.group(1) for m in _RX_SET_BYTE.finditer(s))
    name_list = sorted(n for n in set(RX_STRING_VECTOR.findall(s)) if counts[n] >= minimum)
    info, unresolved = {}, {}
    replacements = []
    for fname in name_list:
        rx = re.compile(r'(?<![\w$])' + re.escape(fname) + r'\s*\[')
        tab, readings, invalid, sum_reads = {}, [], False, 0
        for m in rx.finditer(s):
            ab = m.end() - 1
            close_at = _closing_bracket(s, ab)
            if close_at < 0:
                invalid = True
                break
            before = s[max(0, m.start() - 12):m.start()]
            if re.search(r'\bset\s+$', before):
                lit = _RX_LIT_AFTER.match(s, close_at + 1)
                vals = index_values(s[ab + 1:close_at])
                if lit is None or len(vals) != 1 or not _RX_ONE_BYTE.fullmatch(lit.group(1)):
                    invalid = True
                    break
                k = vals.pop()
                if k in tab and tab[k] != lit.group(1):
                    invalid = True
                    break
                tab[k] = lit.group(1)
                if _RX_SUM.search(s[ab + 1:close_at]):
                    sum_reads += 1
            else:
                readings.append((m.start(), close_at + 1, s[ab + 1:close_at]))
        if invalid or len(tab) < minimum or not readings or sum_reads * 2 < len(tab):
            continue
        uses = missing = 0
        for begin, end_pos, e in readings:
            achou = set(tab[v] for v in index_values(e) if v in tab)
            if len(achou) == 1:
                replacements.append((begin, end_pos, achou.pop()))
                uses += 1
            else:
                missing += 1
        if uses:
            info[fname] = [len(tab), uses]
            if missing:
                unresolved[fname] = missing
    if not replacements:
        return body_text, info, unresolved, 0
    replacements.sort()
    out, pos = [], 0
    for begin, end_pos, lit in replacements:
        if begin < pos:
            continue
        out.append(s[pos:begin])
        out.append(lit)
        pos = end_pos
    out.append(s[pos:])
    s, joined = _join_literals(''.join(out))
    return s.encode('latin-1').decode('utf-8', 'surrogateescape'), info, unresolved, joined


MIN_GLOBALS = 100
SHORT_FRACTION = 0.9
MAX_LINE = 1000
_RX_GLOBALS_BLOCK = re.compile(r'(?:(?<=[\r\n])|\A)[ \t]*globals\b.*?(?:(?<=[\r\n])[ \t]*endglobals\b|\Z)', re.S)
_RX_GLOBAL_DECL = re.compile(r'(?:(?<=[\r\n])|\A)[ \t]*(?:constant[ \t]+)?(\w+)[ \t]+(?:(array)[ \t]+)?(\w+)')
_RX_STRING_GLOBAL = re.compile(r'[ \t]*(?:constant[ \t]+)?string[ \t]+(\w+)[ \t]*=[ \t]*("(?:[^"\\\r\n]|\\[^\r\n])*")'
                               r'[ \t]*(?://[^\r\n]*)?(?=[\r\n]|\Z)')
_RX_WRITE = re.compile(r'\bset[ \t]+(\w+)[ \t]*[=\[]')
_RX_LOCAL_DECL = re.compile(r'\blocal[ \t]+\w+[ \t]+(?:array[ \t]+)?(\w+)')
_RX_TAKES = re.compile(r'\btakes[ \t]+([^\r\n]*?)[ \t]+returns\b')


def _meaningless(fname):
    from doctor.fix import readable_names
    return len(fname) <= 4 or readable_names.is_soup(fname)


def fold_globals(body_text):
    from doctor.fix import readable_names
    info = {'globals_block': 0, 'readings': 0, 'long_lines': 0, 'kept': 0}
    if 'globals' not in body_text:
        return body_text, info
    toks = readable_names.RX_TOKEN.findall(body_text)
    bitmask = readable_names._mask(toks)
    block_list = [(m.start(), m.end()) for m in _RX_GLOBALS_BLOCK.finditer(bitmask)]
    if not block_list:
        return body_text, info
    name_list, literais = [], {}
    for a, b in block_list:
        for m in _RX_GLOBAL_DECL.finditer(bitmask, a, b):
            if m.group(1) in ('globals', 'endglobals', 'native', 'type', 'function'):
                continue
            name_list.append(m.group(3))
            if m.group(1) == 'string' and not m.group(2):
                ls = _RX_STRING_GLOBAL.match(body_text, m.start())
                if ls and ls.group(1) == m.group(3):
                    literais[ls.group(1)] = ls.group(2)
    name_list = [n for n in name_list if not n.startswith('gg_')]
    if len(name_list) < MIN_GLOBALS or sum(1 for n in name_list if _meaningless(n)) < SHORT_FRACTION * len(name_list):
        return body_text, info
    cand = dict((n, v) for n, v in literais.items() if _meaningless(n) and not n.startswith('udg_'))
    if not cand:
        return body_text, info
    outside = []
    pos = 0
    for a, b in block_list:
        outside.append(bitmask[pos:a])
        pos = b
    outside.append(bitmask[pos:])
    outside = '\n'.join(outside)
    touched_geosets = set(_RX_WRITE.findall(outside)) | set(_RX_LOCAL_DECL.findall(outside))
    for m in _RX_TAKES.finditer(outside):
        for p in m.group(1).split(','):
            p = p.split()
            if len(p) == 2:
                touched_geosets.add(p[1])
    info['kept'] = sum(1 for n in cand if n in touched_geosets)
    cand = dict((n, v) for n, v in cand.items() if n not in touched_geosets)
    if not cand:
        return body_text, info
    out, ln, extra, off, bi = [], [], 0, 0, 0
    in_use = set()

    def on_close():
        if len(''.join(x[0] for x in ln)) + extra > MAX_LINE and extra > 0:
            info['long_lines'] += sum(1 for x in ln if x[1] is not None)
            out.extend(x[0] for x in ln)
        else:
            for t, n in ln:
                if n is None:
                    out.append(t)
                else:
                    out.append(cand[n])
                    info['readings'] += 1
                    in_use.add(n)
        del ln[:]

    for t in toks:
        while bi < len(block_list) and off >= block_list[bi][1]:
            bi += 1
        inside = bi < len(block_list) and block_list[bi][0] <= off < block_list[bi][1]
        n = t if (not inside and t in cand) else None
        if n is not None:
            extra += len(cand[n]) - len(n)
        if '\r' in t or '\n' in t:
            if t[0] not in '"\'':
                k = max(t.rfind('\r'), t.rfind('\n')) + 1
                ln.append((t[:k], None))
                on_close()
                extra = 0
                ln.append((t[k:], None))
            else:
                ln.append((t, n))
        else:
            ln.append((t, n))
        off += len(t)
    on_close()
    if not info['readings']:
        return body_text, info
    info['globals_block'] = len(in_use)
    return ''.join(out), info


def dobra(body_text, tables=None):
    body_text, vectors = fold_arrays(body_text)
    body_text, sum_vectors, unresolved, joined = fold_sum_vectors(body_text)
    for _n, (_e, _u) in sum_vectors.items():
        if _n in vectors:
            vectors[_n] = [max(vectors[_n][0], _e), vectors[_n][1] + _u]
        else:
            vectors[_n] = [_e, _u]
    consts, refusal = _constant_tables(body_text, tables)
    info = {'tables': dict((tb, len(d)) for tb, d in consts.items()), 'folded': 0, 'joined': 0,
            'refused_files': refusal, 'missing_key': 0, 'vectors': vectors, 'vectors_left': unresolved}
    if not consts:
        if any(u for _n, u in vectors.values()):
            body_text, info['joined'] = _join_literals(body_text)
        info['joined'] += joined
        return body_text, info
    out, pos = [], 0
    for m in RX_LOAD.finditer(body_text):
        if m.start() < pos:
            continue
        args = hd._args(body_text, m.end() - 1)
        if not args or len(args) != 3 or args[0].strip() not in consts:
            continue
        p, c = hd.key_of(args[1]), hd.key_of(args[2])
        lit = consts[args[0].strip()].get((p, c)) if p is not None and c is not None else None
        if lit is None:
            info['missing_key'] += 1
            continue
        level, k = 0, m.end() - 1
        while k < len(body_text):
            ch = body_text[k]
            if ch == '"':
                k += 1
                while k < len(body_text) and body_text[k] != '"':
                    k += 2 if body_text[k] == '\\' else 1
            elif ch == "'":
                k = body_text.index("'", k + 1)
            elif ch == '(':
                level += 1
            elif ch == ')':
                level -= 1
                if level == 0:
                    break
            k += 1
        out.append(body_text[pos:m.start()])
        out.append(lit)
        pos = k + 1
        info['folded'] += 1
    out.append(body_text[pos:])
    new, info['joined'] = _join_literals(''.join(out))
    info['joined'] += joined
    return new, info
