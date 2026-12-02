# Reads the constant values a script saves into a hashtable.
import collections
import re

from doctor.script import sstrhash


RX_SAVE = re.compile(r'\bcall\s+Save(Integer|Real|Str|Boolean)\s*\(')
RX_NUMBER = re.compile(r'^-?(?:0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|\d+)$')
RX_RAW = re.compile(r"^'(.{1,4})'$", re.S)
RX_SH_CALL = re.compile(r'^StringHash\s*\(')
RX_REAL_EXPR = re.compile(r'^[-+*/.\d\s()eE]+$')


def signed(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= 1 << 31 else v


def hash_key(s):
    return signed(sstrhash.sstrhash2(s))


def rawcode_int(s):
    b = s.encode('latin-1', 'replace')
    v = 0
    for c in b:
        v = (v << 8) | c
    return signed(v)


def _strip(arg):
    s = arg.strip()
    while s.startswith('(') and s.endswith(')') and _balanced(s[1:-1]):
        s = s[1:-1].strip()
    return s


def _balanced(s):
    depth, i, n = 0, 0, len(s)
    while i < n:
        c = s[i]
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                i += 2 if s[i] == '\\' else 1
        elif c == "'":
            j = s.find("'", i + 1)
            i = j if j > 0 else n
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth < 0:
                return False
        i += 1
    return depth == 0


def _unescape(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t', 'r': '\r'}.get(m.group(1), m.group(1)), s)


def key_of(arg):
    s = _strip(arg)
    if RX_NUMBER.match(s):
        if s.lstrip('-').lower().startswith('0x'):
            return signed(int(s, 16))
        if s.startswith('$'):
            return signed(int(s[1:], 16))
        return signed(int(s))
    m = RX_RAW.match(s)
    if m:
        return rawcode_int(m.group(1))
    m = RX_SH_CALL.match(s)
    if m and s.endswith(')') and _balanced(s[m.end():-1]):
        inner = _strip(s[m.end():-1])
        if len(inner) >= 2 and inner[0] == '"' and inner[-1] == '"' and '"' not in inner[1:-1].replace('\\"', ''):
            return hash_key(_unescape(inner[1:-1]))
    return None


def value_of(kind, arg):
    s = _strip(arg)
    if kind == 'Str':
        if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
            return True, _unescape(s[1:-1])
        return False, None
    if kind == 'Boolean':
        if s in ('true', 'false'):
            return True, s == 'true'
        return False, None
    m = RX_RAW.match(s)
    if m:
        return True, m.group(1) if kind == 'Integer' else rawcode_int(m.group(1))
    if RX_NUMBER.match(s):
        return True, key_of(s) if kind == 'Integer' else float(key_of(s))
    if kind == 'Real' and RX_REAL_EXPR.match(s):
        try:
            return True, float(eval(s, {'__builtins__': {}}))
        except Exception:
            return False, None
    return False, None


def _args(text, i):
    depth, start, out, k, n = 0, i + 1, [], i, len(text)
    while k < n and k - i < 4000:
        c = text[k]
        if c == '"':
            k += 1
            while k < n and text[k] != '"':
                k += 2 if text[k] == '\\' else 1
        elif c == "'":
            j = text.find("'", k + 1)
            if 0 < j - k <= 5:
                k = j
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                out.append(text[start:k])
                return out
        elif c == ',' and depth == 1:
            out.append(text[start:k])
            start = k + 1
        k += 1
    return None


class Dump(object):
    def __init__(self):
        self.rows = []
        self.skipped = 0
        self._map = {}
        self._by_parent = collections.defaultdict(dict)

    def add(self, kind, table, parent, child, value, line):
        self.rows.append((kind, table, parent, child, value, line))
        self._map[(table, parent, child)] = (kind, value)
        self._by_parent[(table, parent)][child] = (kind, value)

    def get(self, parent, child, table=None, default=None):
        e = self._map.get((table or self.main, parent, child))
        return e[1] if e else default

    def children(self, parent, table=None):
        return self._by_parent.get((table or self.main, parent), {})

    def parents(self, child, table=None):
        t = table or self.main
        return [p for (tb, p), kids in self._by_parent.items() if tb == t and child in kids]

    @property
    def main(self):
        if not hasattr(self, '_main'):
            c = collections.Counter(r[1] for r in self.rows)
            self._main = c.most_common(1)[0][0] if c else None
        return self._main


def dump(text, table=None):
    out = Dump()
    line_starts = None
    for m in RX_SAVE.finditer(text):
        args = _args(text, m.end() - 1)
        if not args or len(args) != 4:
            out.skipped += 1
            continue
        tb = args[0].strip()
        if table and tb != table:
            continue
        kind = m.group(1)
        p, c = key_of(args[1]), key_of(args[2])
        ok, v = value_of(kind, args[3])
        if p is None or c is None or not ok:
            out.skipped += 1
            continue
        if line_starts is None:
            line_starts = [0] + [k + 1 for k, ch in enumerate(text) if ch == '\n']
        import bisect
        out.add(kind, tb, p, c, v, bisect.bisect_right(line_starts, m.start()))
    return out

