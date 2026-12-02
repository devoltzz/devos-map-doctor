# Joins back the script text the GRT protector split into letters, into whole literals.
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


def dobra(body_text, tables=None):
    body_text, vectors = fold_arrays(body_text)
    consts, refusal = _constant_tables(body_text, tables)
    info = {'tables': dict((tb, len(d)) for tb, d in consts.items()), 'folded': 0, 'joined': 0,
            'refused_files': refusal, 'missing_key': 0, 'vectors': vectors}
    if not consts:
        if any(u for _n, u in vectors.values()):
            body_text, info['joined'] = _join_literals(body_text)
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
    return new, info
