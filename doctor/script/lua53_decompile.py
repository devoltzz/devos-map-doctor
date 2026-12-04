# Turns a precompiled Lua 5.3 chunk back into readable Lua source (if, loops, and/or, tables, the names of locals), checked by compiling it again.
import math
import os
import re
import sys

from doctor.script import lua_bytecode


(MOVE, LOADK, LOADKX, LOADBOOL, LOADNIL, GETUPVAL, GETTABUP, GETTABLE, SETTABUP, SETUPVAL, SETTABLE, NEWTABLE, SELF,
 ADD, SUB, MUL, MOD, POW, DIV, IDIV, BAND, BOR, BXOR, SHL, SHR, UNM, BNOT, NOT, LEN, CONCAT, JMP, EQ, LT, LE, TEST,
 TESTSET, CALL, TAILCALL, RETURN, FORLOOP, FORPREP, TFORCALL, TFORLOOP, SETLIST, CLOSURE, VARARG, EXTRAARG) = range(47)
OPNAMES = ('MOVE LOADK LOADKX LOADBOOL LOADNIL GETUPVAL GETTABUP GETTABLE SETTABUP SETUPVAL SETTABLE NEWTABLE SELF ADD '
           'SUB MUL MOD POW DIV IDIV BAND BOR BXOR SHL SHR UNM BNOT NOT LEN CONCAT JMP EQ LT LE TEST TESTSET CALL '
           'TAILCALL RETURN FORLOOP FORPREP TFORCALL TFORLOOP SETLIST CLOSURE VARARG EXTRAARG').split()
ARITH = {ADD: '+', SUB: '-', MUL: '*', MOD: '%', POW: '^', DIV: '/', IDIV: '//', BAND: '&', BOR: '|', BXOR: '~',
         SHL: '<<', SHR: '>>'}
UNARY_OPS = {UNM: '-', BNOT: '~', NOT: 'not', LEN: '#'}
TESTS = frozenset((EQ, LT, LE, TEST, TESTSET))
KEYWORDS = frozenset('and break do else elseif end false for function goto if in local nil not or repeat return then '
                     'true until while'.split())
IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
PRIO = {'or': (1, 1), 'and': (2, 2), '<': (3, 3), '<=': (3, 3), '>': (3, 3), '>=': (3, 3), '==': (3, 3), '~=': (3, 3),
        '|': (4, 4), '~': (5, 5), '&': (6, 6), '<<': (7, 7), '>>': (7, 7), '..': (9, 8), '+': (10, 10), '-': (10, 10),
        '*': (11, 11), '/': (11, 11), '//': (11, 11), '%': (11, 11), '^': (14, 13)}
UNARY_PRIO = 12


class Fail(Exception):
    pass


def decode(i):
    op = i & 0x3F
    a = (i >> 6) & 0xFF
    c = (i >> 14) & 0x1FF
    b = (i >> 23) & 0x1FF
    bx = (i >> 14) & 0x3FFFF
    return op, a, b, c, bx, bx - 131071, i >> 6


def is_name(s):
    return isinstance(s, str) and bool(IDENT.match(s)) and s not in KEYWORDS


def lua_ident(name):
    if is_name(name):
        return name
    out = []
    for ch in name:
        out.append(ch if (ch.isascii() and (ch.isalnum() or ch == '_')) else '_%x' % ord(ch))
    return 'v' + ('' if out and out[0].startswith('_') else '_') + ''.join(out)


def name_of(b):
    if not isinstance(b, bytes):
        return None
    try:
        s = b.decode('ascii')
    except UnicodeDecodeError:
        return None
    return s if is_name(s) else None


def string_literal(v):
    try:
        v.decode('utf-8')
        utf8 = True
    except UnicodeDecodeError:
        utf8 = False
    out = ['"']
    text = v.decode('utf-8', 'surrogateescape') if utf8 else None
    if utf8:
        for ch in text:
            o = ord(ch)
            if ch == '"':
                out.append('\\"')
            elif ch == '\\':
                out.append('\\\\')
            elif ch == '\n':
                out.append('\\n')
            elif ch == '\r':
                out.append('\\r')
            elif ch == '\t':
                out.append('\\t')
            elif o < 0x20 or o == 0x7F:
                out.append('\\%03d' % o)
            else:
                out.append(ch)
    else:
        for o in v:
            if o == 0x22:
                out.append('\\"')
            elif o == 0x5C:
                out.append('\\\\')
            elif o == 0x0A:
                out.append('\\n')
            elif 0x20 <= o < 0x7F:
                out.append(chr(o))
            else:
                out.append('\\%03d' % o)
    out.append('"')
    return ''.join(out)


def number_literal(v):
    if isinstance(v, bool):
        raise ValueError(v)
    if isinstance(v, int):
        if v == -2 ** 63:
            return 'math.mininteger', False
        return '%d' % v, v < 0
    if v != v:
        return '(0/0)', False
    if v == math.inf:
        return 'math.huge', False
    if v == -math.inf:
        return '-math.huge', True
    if v == 0.0 and math.copysign(1.0, v) < 0:
        return '-0.0', True
    s = repr(v)
    if 'e' not in s and '.' not in s:
        s += '.0'
    return s, v < 0


class Ex(object):
    atom = True
    single = False
    open = False

    def lp(self):
        return 100


class K(Ex):
    def __init__(self, v, loadnil=False):
        self.v = v
        self.loadnil = loadnil
        self.atom = False

    def neg(self):
        return isinstance(self.v, (int, float)) and not isinstance(self.v, bool) and number_literal(self.v)[1]


class Nm(Ex):
    def __init__(self, name):
        self.name = name


class Ix(Ex):
    def __init__(self, obj, key):
        self.obj, self.key = obj, key


class Call(Ex):
    def __init__(self, f, args, method=None):
        self.f, self.args, self.method = f, args, method


class Vararg(Ex):
    def __init__(self):
        self.atom = False


class Fn(Ex):
    def __init__(self, dec):
        self.dec = dec
        self.atom = False


class Tb(Ex):
    def __init__(self):
        self.items = []
        self.atom = False


class Bin(Ex):
    def __init__(self, op, l, r):
        self.op, self.l, self.r = op, l, r
        self.atom = False


class Un(Ex):
    def __init__(self, op, e, real=False):
        self.op, self.e = op, e
        self.atom = False
        self.real = real


class Cat(Ex):
    def __init__(self, parts):
        flat = list(parts[:-1])
        last = parts[-1]
        flat.extend(last.parts if isinstance(last, Cat) else [last])
        self.parts = flat
        self.atom = False


class MP(Ex):
    def __init__(self, src, i, n):
        self.src, self.i, self.n = src, i, n


class SelfFn(Ex):
    def __init__(self, obj, name):
        self.obj, self.name = obj, name


class SelfArg(Ex):
    pass


def neg(e):
    if isinstance(e, Un) and e.op == 'not' and not e.real:
        return e.e
    if isinstance(e, Bin):
        if e.op == '==':
            return Bin('~=', e.l, e.r)
        if e.op == '~=':
            return Bin('==', e.l, e.r)
        if e.op == 'and':
            return Bin('or', neg(e.l), neg(e.r))
        if e.op == 'or':
            return Bin('and', neg(e.l), neg(e.r))
    if isinstance(e, K) and isinstance(e.v, bool):
        return K(not e.v)
    return Un('not', e)


def is_bool(e):
    return (
        (isinstance(e, Un) and e.op == 'not')
        or (isinstance(e, Bin) and e.op in ('==', '~=', '<', '<=', '>', '>='))
        or (isinstance(e, K) and isinstance(e.v, bool))
        or (isinstance(e, Bin) and e.op in ('and', 'or') and is_bool(e.l) and is_bool(e.r))
    )


def truth(e):
    return e if is_bool(e) else Un('not', Un('not', e))


class Printer(object):
    def __init__(self, indent='  '):
        self.ind = indent

    def top(self, e):
        if isinstance(e, Bin):
            return PRIO[e.op]
        if isinstance(e, Cat):
            return PRIO['..']
        if isinstance(e, Un):
            return (UNARY_PRIO, UNARY_PRIO)
        if isinstance(e, K) and e.neg():
            return (UNARY_PRIO, UNARY_PRIO)
        return (100, 100)

    def left(self, e, op, lvl):
        t = self.ex(e, lvl)
        if isinstance(e, (Un,)) or (isinstance(e, K) and e.neg()):
            return '(%s)' % t if PRIO[op][0] > UNARY_PRIO else t
        if isinstance(e, (Bin, Cat)):
            return '(%s)' % t if PRIO[op][0] > self.top(e)[1] else t
        return t

    def right(self, e, op, lvl):
        t = self.ex(e, lvl)
        if isinstance(e, (Bin, Cat)):
            return '(%s)' % t if self.top(e)[0] <= PRIO[op][1] else t
        return t

    def prefix(self, e, lvl):
        t = self.ex(e, lvl)
        if isinstance(e, (Nm, Ix, Call, MP)) and not (isinstance(e, MP) and not e.src.atom):
            return t
        return '(%s)' % t

    def ex(self, e, lvl=0):
        if isinstance(e, K):
            v = e.v
            if v is None:
                return 'nil'
            if v is True:
                return 'true'
            if v is False:
                return 'false'
            if isinstance(v, bytes):
                return string_literal(v)
            return number_literal(v)[0]
        if isinstance(e, Nm):
            return e.name
        if isinstance(e, Ix):
            k = name_of(e.key.v) if isinstance(e.key, K) else None
            if k:
                return '%s.%s' % (self.prefix(e.obj, lvl), k)
            return '%s[%s]' % (self.prefix(e.obj, lvl), self.ex(e.key, lvl))
        if isinstance(e, Call):
            args = self.exlist(e.args, lvl)
            if e.method:
                return '%s:%s(%s)' % (self.prefix(e.f, lvl), e.method, args)
            return '%s(%s)' % (self.prefix(e.f, lvl), args)
        if isinstance(e, Vararg):
            return '...'
        if isinstance(e, MP):
            return self.ex(e.src, lvl)
        if isinstance(e, Bin):
            return '%s %s %s' % (self.left(e.l, e.op, lvl), e.op, self.right(e.r, e.op, lvl))
        if isinstance(e, Cat):
            out = []
            for k, p in enumerate(e.parts):
                t = self.ex(p, lvl)
                if isinstance(p, (Bin, Cat)) and self.top(p)[0] <= 9 or (k < len(e.parts) - 1 and (
                        isinstance(p, Un) or isinstance(p, K) and p.neg())) and False:
                    t = '(%s)' % t
                elif isinstance(p, (Bin,)) and self.top(p)[0] <= 9:
                    t = '(%s)' % t
                out.append(t)
            return ' .. '.join(out)
        if isinstance(e, Un):
            t = self.ex(e.e, lvl)
            inner = e.e
            if isinstance(inner, (Bin, Cat)) and self.top(inner)[0] <= UNARY_PRIO:
                t = '(%s)' % t
            if e.op == 'not':
                return 'not ' + t
            if e.op == '-' and t.startswith('-'):
                return '- ' + t
            return e.op + t
        if isinstance(e, Fn):
            return self.function(e.dec, lvl)
        if isinstance(e, Tb):
            return self.table(e, lvl)
        if isinstance(e, SelfFn):
            return '%s.%s' % (self.prefix(e.obj, lvl), e.name)
        raise Fail('cannot print %s' % type(e).__name__)

    def exlist(self, items, lvl, targets=None):
        out = []
        for k, e in enumerate(items):
            t = self.ex(e, lvl)
            if k == len(items) - 1 and e.single and (targets is None or len(items) < targets):
                t = '(%s)' % t
            out.append(t)
        return ', '.join(out)

    def table(self, t, lvl):
        if not t.items:
            return '{}'
        parts = []
        last_array = max((k for k, it in enumerate(t.items) if it[1] == 'a'), default=-1)
        for k, (_tick, kind, key, val) in enumerate(t.items):
            if kind == 'a':
                s = self.ex(val, lvl + 1)
                if k == last_array and val.single:
                    s = '(%s)' % s
                parts.append(s)
            else:
                n = name_of(key.v) if isinstance(key, K) else None
                parts.append('%s = %s' % (n, self.ex(val, lvl + 1)) if n else
                             '[%s] = %s' % (self.ex(key, lvl + 1), self.ex(val, lvl + 1)))
        one = '{' + ', '.join(parts) + '}'
        if len(one) <= 100 and '\n' not in one:
            return one
        pad = self.ind * (lvl + 1)
        return '{\n' + ',\n'.join(pad + p for p in parts) + '\n' + self.ind * lvl + '}'

    def function(self, dec, lvl, name=None, method=False):
        params = list(dec.params)
        if method:
            params = params[1:]
        if dec.vararg:
            params.append('...')
        head = 'function%s(%s)' % ((' ' + name) if name else '', ', '.join(params))
        body = self.block(dec.body, lvl + 1)
        if not body:
            return head + ' end'
        return head + '\n' + body + '\n' + self.ind * lvl + 'end'

    def block(self, stmts, lvl):
        lines = []
        for k, s in enumerate(stmts):
            t = self.stmt(s, lvl)
            if s[0] in ('return', 'break') and k < len(stmts) - 1 and not all(x[0] == 'label' for x in stmts[k + 1:]):
                t = self.ind * lvl + 'do ' + t.strip() + ' end'
            lines.append(t)
        return '\n'.join(lines)

    def stmt(self, s, lvl):
        p = self.ind * lvl
        kind = s[0]
        if kind == 'local':
            names, vals = s[1], s[2]
            note = ('  -- ' + s[4]) if len(s) > 4 and s[4] else ''
            if vals:
                return p + 'local %s = %s' % (', '.join(names), self.exlist(vals, lvl, len(names))) + note
            return p + 'local %s' % ', '.join(names) + note
        if kind == 'localfunction':
            return p + 'local ' + self.function(s[2], lvl, s[1])
        if kind == 'function':
            target, dec, method = s[1], s[2], s[3]
            return p + self.function(dec, lvl, self.funcname(target, method, lvl), method)
        if kind == 'assign':
            return p + '%s = %s' % (', '.join(self.ex(t, lvl) for t in s[1]), self.exlist(s[2], lvl, len(s[1])))
        if kind == 'call':
            return p + self.ex(s[1], lvl)
        if kind == 'return':
            return p + ('return ' + self.exlist(s[1], lvl) if s[1] else 'return')
        if kind == 'break':
            return p + 'break'
        if kind == 'goto':
            return p + 'goto ' + s[1]
        if kind == 'label':
            return p + '::%s::' % s[1]
        if kind == 'if':
            out = []
            conds = s[1]
            for k, (cond, body) in enumerate(conds):
                out.append(p + ('if ' if k == 0 else 'elseif ') + self.ex(cond, lvl) + ' then')
                b = self.block(body, lvl + 1)
                if b:
                    out.append(b)
            if s[2] is not None:
                out.append(p + 'else')
                b = self.block(s[2], lvl + 1)
                if b:
                    out.append(b)
            out.append(p + 'end')
            return '\n'.join(out)
        if kind == 'while':
            b = self.block(s[2], lvl + 1)
            return p + 'while %s do\n' % self.ex(s[1], lvl) + (b + '\n' if b else '') + p + 'end'
        if kind == 'repeat':
            b = self.block(s[1], lvl + 1)
            return p + 'repeat\n' + (b + '\n' if b else '') + p + 'until ' + self.ex(s[2], lvl)
        if kind == 'fornum':
            var, a, b_, c, body = s[1:]
            rng = '%s, %s' % (self.ex(a, lvl), self.ex(b_, lvl))
            if c is not None:
                rng += ', ' + self.ex(c, lvl)
            b = self.block(body, lvl + 1)
            return p + 'for %s = %s do\n' % (var, rng) + (b + '\n' if b else '') + p + 'end'
        if kind == 'forin':
            names, exprs, body = s[1:]
            b = self.block(body, lvl + 1)
            return p + 'for %s in %s do\n' % (', '.join(names), self.exlist(exprs, lvl)) + (b + '\n' if b else '') \
                + p + 'end'
        if kind == 'do':
            b = self.block(s[1], lvl + 1)
            return p + 'do\n' + (b + '\n' if b else '') + p + 'end'
        if kind == 'comment':
            return '\n'.join(p + '-- ' + x for x in s[1].split('\n'))
        raise Fail('cannot print statement %s' % kind)

    def funcname(self, target, method, lvl):
        if isinstance(target, Nm):
            return target.name
        parts = []
        e = target
        while isinstance(e, Ix):
            k = name_of(e.key.v) if isinstance(e.key, K) else None
            if not k:
                return None
            parts.append(k)
            e = e.obj
        if not isinstance(e, Nm):
            return None
        parts.append(e.name)
        parts.reverse()
        if method:
            return '.'.join(parts[:-1]) + ':' + parts[-1]
        return '.'.join(parts)


class Unit(object):
    def __init__(self, kind, start, fall, e=None, j=None, c=None):
        self.kind, self.start, self.fall, self.e, self.j, self.c = kind, start, fall, e, j, c


class Loop(object):
    def __init__(self, exit_, cont, kind):
        self.exit, self.cont, self.kind = exit_, cont, kind
        self.label = None
        self.until_at = None
        self.cond = None
        self.head = None


class Ctx(object):
    def __init__(self, loops=()):
        self.loops = list(loops)

    def inner(self, loop):
        return Ctx(self.loops + [loop])


class Decompiler(object):
    def __init__(self, proto, upnames=None, depth=0, stats=None):
        self.p = proto
        self.stats = stats if stats is not None else {'functions': 0, 'structured': 0, 'failed': 0, 'reasons': {}}
        self.depth = depth
        self.code = [decode(i) for i in proto['code']]
        self.n = len(self.code)
        self.consts = proto['consts']
        self.upnames = [(lua_ident(u.decode('utf-8', 'replace')) if u else None) for u in proto['upnames']] or \
            ['u%d' % k for k in range(len(proto['upvals']))]
        if len(self.upnames) < len(proto['upvals']):
            self.upnames += ['u%d' % k for k in range(len(self.upnames), len(proto['upvals']))]
        self.nparams = proto['params']
        self.vararg = bool(proto['vararg'])
        self._locals()
        self.params = [self.lvname[k] for k in range(self.nparams)] if len(self.lvs) >= self.nparams else \
            ['p%d' % k for k in range(self.nparams)]
        self.children = [None] * len(proto['protos'])

    def _locals(self):
        lvs = [(n.decode('utf-8', 'replace') if n else '?', s, e) for (n, s, e) in self.p['locvars']]
        self.stripped = not lvs and (self.nparams > 0)
        if self.stripped:
            lvs = [('p%d' % k, 0, self.n) for k in range(self.nparams)]
        self.lvs = lvs
        self.lvreg = []
        for i, (n, s, e) in enumerate(lvs):
            self.lvreg.append(sum(1 for j in range(i) if lvs[j][1] <= s < lvs[j][2] or
                                  (s == e and lvs[j][1] <= s == lvs[j][2])))
        names = {}
        self.lvname = []
        used = set()
        self.orig = {}
        for i, (n, s, e) in enumerate(lvs):
            nm = n if (is_name(n) or n.startswith('(')) else lua_ident(n)
            if nm != n and not n.startswith('('):
                self.orig[nm] = n
            self.lvname.append(nm)
            used.add(nm)
            names[i] = nm
        self.byreg = {}
        for i, r in enumerate(self.lvreg):
            self.byreg.setdefault(r, []).append(i)
        self.starts = {}
        for i, (n, s, e) in enumerate(lvs):
            if i >= self.nparams:
                self.starts.setdefault(s, []).append(i)

    def local_at(self, r, pc):
        for i in self.byreg.get(r, ()):
            s, e = self.lvs[i][1], self.lvs[i][2]
            if s <= pc < e:
                return i
        return None

    def internal(self, i):
        return i is not None and self.lvs[i][0].startswith('(')

    def kexpr(self, k):
        return K(self.consts[k])

    def res(self, t, guard=0):
        seen = 0
        while 0 <= t < self.n and self.code[t][0] == JMP and seen < 64:
            op, a, b, c, bx, sbx, ax = self.code[t]
            if a != 0 or sbx == 0 and False:
                break
            t2 = t + 1 + sbx
            if t2 == t:
                break
            t = t2
            seen += 1
        return t

    def jtarget(self, pc):
        return pc + 1 + self.code[pc][5]

    def is_test_at(self, pc, end):
        return pc + 1 < end and self.code[pc][0] in TESTS and self.code[pc + 1][0] == JMP

    def rd(self, r, pc):
        i = self.local_at(r, pc)
        if i is not None and not self.internal(i) and r not in self.force:
            return Nm(self.lvname[i])
        if r in self.pend:
            e = self.pend.pop(r)
            self.ptick.pop(r, None)
            return e
        if i is not None and not self.internal(i):
            return Nm(self.lvname[i])
        raise Fail('read of register %d with nothing in it at %d' % (r, pc + 1))

    def rk(self, x, pc):
        return self.kexpr(x & 0xFF) if x & 0x100 else self.rd(x, pc)

    def peek(self, r, pc):
        i = self.local_at(r, pc)
        if i is not None and not self.internal(i) and r not in self.force:
            return None
        return self.pend.get(r)

    def wr(self, r, pc, e, out):
        i = self.local_at(r, pc)
        if i is None or self.internal(i) or r in self.force:
            self.pend[r] = e
            self.ptick[r] = self.tick
            return
        self.store(Nm(self.lvname[i]), e, out, pc)

    def store(self, target, e, out, pc):
        if out is None:
            raise Fail('a statement inside an expression at %d' % (pc + 1))
        live = [r for r in self.pend if not isinstance(self.pend[r], Tb)]
        if self.massign is not None or live:
            if self.massign is None:
                self.massign = ([], [])
            self.massign[0].append(target)
            self.massign[1].append(e)
            if not live:
                self.flush(out)
            return
        out.append(('assign', [target], [e]))

    def flush(self, out):
        if self.massign is None:
            return
        targets, vals = self.massign
        self.massign = None
        targets, vals = targets[::-1], vals[::-1]
        out.append(('assign', targets, self.collapse(vals)))

    def collapse(self, vals, drop_nils=False):
        out = []
        k = 0
        while k < len(vals):
            v = vals[k]
            if isinstance(v, MP):
                if v.i != 0:
                    raise Fail('a value of a call used apart from the others')
                n = 1
                while k + n < len(vals) and isinstance(vals[k + n], MP) and vals[k + n].src is v.src \
                        and vals[k + n].i == n:
                    n += 1
                if n != v.n:
                    if k + n == len(vals) and n < v.n:
                        pass
                    else:
                        raise Fail('the values of a call split')
                src = v.src
                out.append(src)
                if k + n < len(vals) or True:
                    src.single = False
                k += n
                continue
            out.append(v)
            k += 1
        while drop_nils and out and isinstance(out[-1], K) and out[-1].v is None and out[-1].loadnil:
            out.pop()
        return out

    def take_range(self, a, n, pc):
        vals = []
        if n is None:
            r = a
            while True:
                v = self.rd(r, pc)
                vals.append(v)
                if v.open:
                    break
                r += 1
                if r > a + 260:
                    raise Fail('open list without an end')
            return self.collapse_open(vals)
        for r in range(a, a + n):
            vals.append(self.rd(r, pc))
        return self.collapse(vals)

    def collapse_open(self, vals):
        out = self.collapse(vals[:-1]) if len(vals) > 1 else []
        last = vals[-1]
        last.open = False
        last.single = False
        return out + [last]

    def declare(self, pc, out, end_only=False):
        idx = [i for i in self.starts.get(pc, ()) if not self.internal(i) and i not in self.declared]
        if end_only:
            idx = [i for i in idx if self.lvs[i][2] == pc]
        if not idx:
            return False
        self.declared.update(idx)
        regs = [self.lvreg[i] for i in idx]
        if out is None:
            raise Fail('a local declared inside an expression at %d' % (pc + 1))
        self.flush(out)
        vals = []
        for r in regs:
            if r not in self.pend:
                raise Fail('local %s declared with no value at %d' % (self.lvs[idx[0]][0], pc + 1))
            vals.append(self.pend.pop(r))
            self.ptick.pop(r, None)
        vals = self.collapse(vals, drop_nils=True)
        if len(idx) == 1 and len(vals) == 1 and isinstance(vals[0], Fn) and \
                (1, regs[0]) in [tuple(u) for u in vals[0].dec.p['upvals']]:
            out.append(('localfunction', self.lvname[idx[0]], vals[0].dec, idx))
            return True
        names = [self.lvname[i] for i in idx]
        note = ', '.join('%s is %s' % (x, self.orig[x]) for x in names if x in self.orig)
        out.append(('local', names, vals, idx, note))
        return True

    def simple(self, pc, out):
        op, a, b, c, bx, sbx, ax = self.code[pc]
        self.tick += 1
        if op == MOVE:
            self.wr(a, pc, self.rd(b, pc), out)
        elif op == LOADK:
            self.wr(a, pc, self.kexpr(bx), out)
        elif op == LOADKX:
            if pc + 1 >= self.n or self.code[pc + 1][0] != EXTRAARG:
                raise Fail('LOADKX without EXTRAARG')
            self.wr(a, pc, self.kexpr(self.code[pc + 1][6]), out)
            return pc + 2
        elif op == LOADBOOL:
            if c:
                raise Fail('LOADBOOL that skips, outside an expression, at %d' % (pc + 1))
            self.wr(a, pc, K(bool(b)), out)
        elif op == LOADNIL:
            for r in range(a, a + b + 1):
                self.wr(r, pc, K(None, loadnil=True), out)
        elif op == GETUPVAL:
            self.wr(a, pc, Nm(self.upnames[b]), out)
        elif op == GETTABUP:
            key = self.rk(c, pc)
            if self.upnames[b] == '_ENV' and isinstance(key, K) and name_of(key.v):
                self.wr(a, pc, Nm(name_of(key.v)), out)
            else:
                self.wr(a, pc, Ix(Nm(self.upnames[b]), key), out)
        elif op == GETTABLE:
            t = self.rd(b, pc)
            self.wr(a, pc, Ix(t, self.rk(c, pc)), out)
        elif op == SETTABUP:
            key = self.rk(b, pc)
            val = self.rk(c, pc)
            if self.upnames[a] == '_ENV' and isinstance(key, K) and name_of(key.v):
                self.setstmt(Nm(name_of(key.v)), val, out, pc)
            else:
                self.setstmt(Ix(Nm(self.upnames[a]), key), val, out, pc)
        elif op == SETUPVAL:
            self.setstmt(Nm(self.upnames[b]), self.rd(a, pc), out, pc)
        elif op == SETTABLE:
            t = self.peek(a, pc)
            if isinstance(t, Tb):
                key = self.rk(b, pc)
                val = self.rk(c, pc)
                t.items.append((self.tick, 'h', key, val))
            else:
                tab = self.rd(a, pc)
                key = self.rk(b, pc)
                val = self.rk(c, pc)
                self.setstmt(Ix(tab, key), val, out, pc)
        elif op == NEWTABLE:
            self.wr(a, pc, Tb(), out)
        elif op == SELF:
            obj = self.rd(b, pc)
            key = self.rk(c, pc)
            if not (isinstance(key, K) and name_of(key.v)):
                raise Fail('SELF with a key that is not a name')
            self.pend[a] = SelfFn(obj, name_of(key.v))
            self.pend[a + 1] = SelfArg()
        elif op in ARITH:
            l = self.rk(b, pc)
            r = self.rk(c, pc)
            self.wr(a, pc, Bin(ARITH[op], l, r), out)
        elif op in UNARY_OPS:
            self.wr(a, pc, Un(UNARY_OPS[op], self.rd(b, pc), real=(op == NOT)), out)
        elif op == CONCAT:
            parts = [self.rd(r, pc) for r in range(b, c + 1)]
            self.wr(a, pc, Cat(parts), out)
        elif op == CALL:
            call = self.make_call(pc, a, b)
            if c == 1:
                if out is None:
                    raise Fail('a call statement inside an expression at %d' % (pc + 1))
                self.flush(out)
                out.append(('call', call))
            elif c == 0:
                call.open = True
                self.pend[a] = call
                self.ptick[a] = self.tick
            elif c == 2:
                call.single = True
                self.wr(a, pc, call, out)
            else:
                for k in range(c - 1):
                    self.wr(a + k, pc, MP(call, k, c - 1), out)
        elif op == CLOSURE:
            dec = self.child(bx)
            self.wr(a, pc, Fn(dec), out)
        elif op == VARARG:
            v = Vararg()
            if b == 0:
                v.open = True
                self.pend[a] = v
                self.ptick[a] = self.tick
            elif b == 2:
                v.single = True
                self.wr(a, pc, v, out)
            else:
                for k in range(b - 1):
                    self.wr(a + k, pc, MP(v, k, b - 1), out)
        elif op == SETLIST:
            t = self.peek(a, pc)
            if not isinstance(t, Tb):
                raise Fail('SETLIST on no table at %d' % (pc + 1))
            n = None if b == 0 else b
            regs = []
            if n is None:
                r = a + 1
                while True:
                    v = self.pend.get(r)
                    if v is None:
                        raise Fail('SETLIST open list without an end')
                    regs.append(r)
                    if v.open:
                        break
                    r += 1
            else:
                regs = list(range(a + 1, a + 1 + n))
            ticks = [self.ptick.get(r, self.tick) for r in regs]
            vals = [self.rd(r, pc) for r in regs]
            for k, v in enumerate(vals):
                if v.open:
                    v.open = False
                    v.single = False
                elif isinstance(v, MP):
                    raise Fail('a split call in a table constructor')
                t.items.append((ticks[k], 'a', None, v))
            t.items.sort(key=lambda it: it[0])
            if c == 0:
                return pc + 2
        else:
            raise Fail('%s where a plain instruction was expected at %d' % (OPNAMES[op], pc + 1))
        return pc + 1

    def setstmt(self, target, val, out, pc):
        if out is None:
            raise Fail('an assignment inside an expression at %d' % (pc + 1))
        if isinstance(val, Fn) and self.massign is None and not [r for r in self.pend
                                                                 if not isinstance(self.pend[r], Tb)]:
            dec = val.dec
            method = bool(dec.params) and dec.params[0] == 'self' and isinstance(target, Ix)
            pr = Printer()
            if pr.funcname(target, method, 0):
                self.flush(out)
                out.append(('function', target, dec, method))
                return
        self.store(target, val, out, pc)

    def make_call(self, pc, a, b):
        f = self.rd(a, pc)
        if isinstance(f, SelfFn):
            if not isinstance(self.pend.get(a + 1), SelfArg):
                raise Fail('SELF without its object')
            self.pend.pop(a + 1)
            args = self.take_range(a + 2, None if b == 0 else b - 2, pc) if (b == 0 or b > 2) else []
            return Call(f.obj, args, method=f.name)
        args = self.take_range(a + 1, None if b == 0 else b - 1, pc) if (b == 0 or b > 1) else []
        return Call(f, args)

    def child(self, k):
        if self.children[k] is None:
            sub = Decompiler(self.p['protos'][k], depth=self.depth + 1, stats=self.stats)
            sub.run()
            self.children[k] = sub
        return self.children[k]

    def reach(self, pc, end):
        far = pc
        p = pc
        while True:
            if p >= end:
                return None
            op = self.code[p][0]
            if op in TESTS:
                if p + 1 >= end or self.code[p + 1][0] != JMP:
                    return None
                t = self.jtarget(p + 1)
                if t <= p:
                    return None
                far = max(far, t)
                p += 2
            elif op == JMP:
                t = self.jtarget(p)
                if t <= p:
                    return None
                far = max(far, t)
                p += 1
            elif op == LOADBOOL and self.code[p][3]:
                far = max(far, p + 2)
                p += 1
            elif op in (FORPREP, FORLOOP, TFORCALL, TFORLOOP, RETURN, TAILCALL):
                return None
            else:
                p += 1
            if p >= far:
                return p if p <= end else None

    def value(self, pc, end, out):
        m = self.reach(pc, end)
        if m is None or m - 1 <= pc:
            return None
        op, a = self.code[m - 1][0], self.code[m - 1][1]
        tail = None
        if op == JMP and m >= 2 and self.code[m - 2][0] == TESTSET and self.jtarget(m - 1) == m:
            i = self.local_at(self.code[m - 2][1], m - 2)
            if i is None or self.internal(i):
                return None
            tail = Nm(self.lvname[i])
            a = self.code[m - 2][1]
        elif op in (JMP, EQ, LT, LE, TEST, SETTABUP, SETUPVAL, RETURN) or \
                (op == CALL and self.code[m - 1][3] == 1):
            return None
        reg = a
        snap = (dict(self.pend), dict(self.ptick), self.tick, self.massign)
        oldforce = self.force
        self.force = oldforce | {reg}
        try:
            units = self.units(pc, m, reg)
            if tail is not None:
                units.append(Unit('L', m, m, e=tail))
            e = self.reduce_value(units, m)
        except Fail:
            self.pend, self.ptick, self.tick, self.massign = snap[0], snap[1], snap[2], snap[3]
            self.force = oldforce
            return None
        self.force = oldforce
        if reg in self.pend:
            return self.restore_none(snap)
        i = self.local_at(reg, m - 1)
        i2 = self.local_at(reg, m)
        if i is not None and not self.internal(i) and i == i2 and reg not in oldforce:
            if out is None:
                self.pend, self.ptick, self.tick, self.massign = snap
                return None
            self.store(Nm(self.lvname[i]), e, out, m - 1)
        else:
            self.pend[reg] = e
            self.ptick[reg] = self.tick
        return m

    def restore_none(self, snap):
        self.pend, self.ptick, self.tick, self.massign = snap
        return None

    def units(self, pc, m, reg):
        units = []
        p = pc
        start = pc
        while p < m:
            op, a, b, c, bx, sbx, ax = self.code[p]
            if op in TESTS:
                if p + 1 >= m or self.code[p + 1][0] != JMP:
                    raise Fail('test without its jump')
                sub = self.reach(p, m)
                if (op == TESTSET and a != reg) or (op != TESTSET and sub is not None and sub < m):
                    if sub is None:
                        raise Fail('inner expression')
                    q = self.value(p, sub, None)
                    if q is None:
                        raise Fail('inner expression did not rebuild')
                    p = q
                    continue
                j = self.jtarget(p + 1)
                if op == TESTSET:
                    if a != reg:
                        raise Fail('TESTSET into another register')
                    v = self.rd(b, p)
                    units.append(Unit('V', start, p + 2, e=v, j=j, c=c))
                elif op == TEST:
                    if a == reg and reg in self.pend and self.res(j) == self.res(m):
                        v = self.pend.pop(reg)
                        self.ptick.pop(reg, None)
                        units.append(Unit('V', start, p + 2, e=v, j=j, c=c))
                    elif a == reg and reg in self.pend:
                        v = self.pend.pop(reg)
                        self.ptick.pop(reg, None)
                        units.append(Unit('T', start, p + 2, e=v if c else neg(v), j=j))
                    else:
                        v = self.rd(a, p)
                        units.append(Unit('T', start, p + 2, e=v if c else neg(v), j=j))
                else:
                    units.append(Unit('T', start, p + 2, e=self.compare(p), j=j))
                p += 2
                start = p
                continue
            if op == JMP:
                j = self.jtarget(p)
                if reg not in self.pend:
                    raise Fail('jump with no value')
                v = self.pend.pop(reg)
                self.ptick.pop(reg, None)
                units.append(Unit('G', start, p + 1, e=v, j=j))
                p += 1
                start = p
                continue
            pair_t = (op == LOADBOOL and a == reg and not c and p + 1 == m and p >= 1 and
                      self.code[p - 1][0] == LOADBOOL and self.code[p - 1][1] == reg and self.code[p - 1][3])
            if op == LOADBOOL and a == reg and (c or pair_t):
                if start != p:
                    raise Fail('LOADBOOL after a value')
                if c:
                    units.append(Unit('G', p, p + 1, e=K(bool(b)), j=p + 2))
                else:
                    units.append(Unit('L', p, p + 1, e=K(bool(b))))
                units[-1].lb = True
                p += 1
                start = p
                continue
            q = self.simple(p, None)
            p = q
        if start < m:
            if reg not in self.pend:
                raise Fail('the last value of the expression is missing')
            v = self.pend.pop(reg)
            self.ptick.pop(reg, None)
            units.append(Unit('L', start, m, e=v))
        return units

    def compare(self, p):
        op, a, b, c = self.code[p][:4]
        l = self.rk(b, p)
        r = self.rk(c, p)
        if op == EQ:
            return Bin('==' if a else '~=', l, r)
        swapped = (b & 0x100 and not c & 0x100) or (not b & 0x100 and not c & 0x100 and b > c and
                                                      self.local_at(b, p) is None and self.local_at(c, p) is None)
        if swapped:
            e = Bin('>' if op == LT else '>=', r, l)
        else:
            e = Bin('<' if op == LT else '<=', l, r)
        return e if a else Un('not', e)

    def targeted(self, units, k, skip):
        s = self.res(units[k].start)
        for i, u in enumerate(units):
            if i != skip and u.kind in ('T', 'V', 'G') and u.j is not None and self.res(u.j) == s:
                return True
        return False

    def fall(self, units, k, end):
        return units[k + 1].start if k + 1 < len(units) else end

    def merge_tests(self, units, end, allow_v=False):
        changed = True
        while changed and len(units) > 1:
            changed = False
            for k in range(len(units) - 1):
                a, b = units[k], units[k + 1]
                if self.targeted(units, k + 1, k):
                    continue
                fb = self.fall(units, k + 1, end)
                new = None
                if a.kind == 'T' and b.kind == 'T':
                    if self.res(a.j) == self.res(b.j):
                        new = Unit('T', a.start, b.fall, e=Bin('or', a.e, b.e), j=b.j)
                    elif self.res(a.j) == self.res(fb):
                        new = Unit('T', a.start, b.fall, e=Bin('and', neg(a.e), b.e), j=b.j)
                elif allow_v and a.kind == 'V' and b.kind == 'V' and a.c == b.c and self.res(a.j) == self.res(b.j):
                    new = Unit('V', a.start, b.fall, e=Bin('or' if a.c else 'and', a.e, b.e), j=b.j, c=b.c)
                elif allow_v and a.kind == 'T' and b.kind == 'V' and self.res(a.j) == self.res(fb):
                    e = Bin('and', neg(a.e), b.e) if b.c else Bin('or', a.e, b.e)
                    new = Unit('V', a.start, b.fall, e=e, j=b.j, c=b.c)
                if new is not None:
                    units[k:k + 2] = [new]
                    changed = True
                    break
        return units

    def reduce_value(self, units, m):
        if not units:
            raise Fail('empty expression')
        for _ in range(4 * len(units) + 8):
            if len(units) == 1:
                u = units[0]
                if u.kind == 'L':
                    return u.e
                if u.kind == 'G' and self.res(u.j) == self.res(m):
                    return u.e
                raise Fail('expression ends in a %s' % u.kind)
            units = self.merge_tests(units, m, allow_v=True)
            if len(units) == 1:
                continue
            changed = False
            lbs = [k for k, u in enumerate(units) if getattr(u, 'lb', False)]
            if len(lbs) == 2 and lbs[1] == lbs[0] + 1 and lbs[1] == len(units) - 1:
                kf, kt = lbs
                lf, lt = units[kf], units[kt]
                if lf.kind == 'G' and lf.e.v is False and lt.kind == 'L' and lt.e.v is True:
                    if kf >= 1 and units[kf - 1].kind == 'T' and self.res(units[kf - 1].j) == self.res(lt.start) \
                            and not self.targeted(units, kf, kf - 1) and not any(
                                u.kind in ('T', 'V', 'G') and u.j is not None and self.res(u.j) == self.res(lt.start)
                                for i, u in enumerate(units) if i != kf - 1):
                        t = units[kf - 1]
                        units[kf - 1:] = [Unit('L', t.start, m, e=truth(t.e))]
                        changed = True
                    else:
                        for i, u in enumerate(units[:kf]):
                            if u.kind == 'T' and self.res(u.j) == self.res(lt.start):
                                units[i] = Unit('V', u.start, u.fall, e=truth(u.e), j=m, c=1)
                                changed = True
                            elif u.kind == 'T' and self.res(u.j) == self.res(lf.start):
                                units[i] = Unit('V', u.start, u.fall, e=neg(truth(u.e)) if not is_bool(u.e) else
                                                neg(u.e), j=m, c=0)
                                changed = True
                        refs = any(u.kind in ('T', 'V', 'G') and u.j is not None and
                                   self.res(u.j) in (self.res(lt.start), self.res(lf.start)) for u in units[:kf])
                        if not refs and kf >= 1 and units[kf - 1].kind == 'G' and \
                                self.res(units[kf - 1].j) == self.res(m):
                            g = units[kf - 1]
                            units[kf - 1:] = [Unit('L', g.start, m, e=g.e)]
                            changed = True
                if changed:
                    continue
            if len(units) >= 2 and units[-1].kind == 'L' and units[-2].kind == 'V' and \
                    self.res(units[-2].j) == self.res(m) and not self.targeted(units, len(units) - 1, len(units) - 2):
                v, l = units[-2], units[-1]
                units[-2:] = [Unit('L', v.start, m, e=Bin('or' if v.c else 'and', v.e, l.e))]
                continue
            if not changed:
                raise Fail('expression not reduced (%s)' % ''.join(u.kind for u in units))
        raise Fail('expression not reduced')

    def cond(self, pc, end, want=None):
        snap0 = (dict(self.pend), dict(self.ptick), self.tick)
        tries = []
        units = []
        p = pc
        start = pc
        while p < end:
            if p > pc and p in self.backjumps:
                break
            snap = (dict(self.pend), dict(self.ptick), self.tick)
            try:
                q = p
                while True:
                    if q >= end:
                        raise Fail('no test')
                    if q > pc and any(not self.internal(i) for i in self.starts.get(q, ())):
                        raise Fail('local')
                    if self.is_test_at(q, end):
                        q2 = self.value(q, end, None)
                        if q2 is not None:
                            q = q2
                            continue
                        break
                    if self.code[q][0] in (JMP, FORPREP, FORLOOP, TFORCALL, TFORLOOP, RETURN, TAILCALL):
                        raise Fail('statement')
                    q = self.simple(q, None)
                op, a, b, c = self.code[q][:4]
                if op == TESTSET:
                    raise Fail('value test')
                if op == TEST:
                    if a in self.pend or self.local_at(a, q) is not None and not self.internal(self.local_at(a, q)):
                        v = self.rd(a, q)
                    else:
                        raise Fail('test of nothing')
                    e = v if c else neg(v)
                else:
                    e = self.compare(q)
                if any(r for r in self.pend if not isinstance(self.pend[r], Tb) and r not in snap0[0]):
                    raise Fail('values left')
                units.append(Unit('T', start, q + 2, e=e, j=self.jtarget(q + 1)))
                p = q + 2
                start = p
                tries.append((list(units), (dict(self.pend), dict(self.ptick), self.tick)))
            except Fail:
                self.pend, self.ptick, self.tick = snap
                break
            if len(units) > 64:
                break
        for us, st in reversed(tries):
            red = self.merge_tests(list(us), us[-1].fall)
            if len(red) == 1:
                u = red[0]
                if want is None or want(u.j, u.fall):
                    self.pend, self.ptick, self.tick = st
                    return u.e, u.j, u.fall
        self.pend, self.ptick, self.tick = snap0
        return None

    def run(self):
        self.stats['functions'] += 1
        self.prepare()
        self.flat = False
        for attempt in range(4):
            self.ifdepth = 0
            self.labels = getattr(self, 'labels', set())
            self.emitted = set()
            self.pend, self.ptick, self.tick = {}, {}, 0
            self.force = frozenset()
            self.massign = None
            self.localfunc = None
            self.declared = set()
            self.loopsused = set()
            self.nlabels = 0
            self.new_labels = False
            try:
                body = self.block(0, self.n, Ctx())
                if self.pend:
                    raise Fail('values left at the end: registers %s' % sorted(self.pend))
                missing = self.labels - self.emitted
                if missing:
                    if attempt < 2:
                        continue
                    raise Fail('jump to a place with no label')
                self.body = body
                self.ok = True
                self.stats['structured'] += 1
                return
            except Fail as e:
                if self.new_labels and attempt < 3:
                    continue
                if str(e) == 'if/else nested too deep' and not self.flat:
                    self.flat = True
                    self.labels = set()
                    continue
                self.fail(str(e))
                return
            except (IndexError, KeyError, AttributeError, TypeError, ValueError, RecursionError) as e:
                self.fail('%s: %s' % (type(e).__name__, e))
                return

    def fail(self, why):
        self.ok = False
        self.reason = why
        self.stats['failed'] += 1
        key = re.sub(r'\d+', 'N', why)[:80]
        self.stats['reasons'][key] = self.stats['reasons'].get(key, 0) + 1
        self.body = [('comment', 'not decompiled (%s); the instructions:\n%s' % (why, listing(self.p))),
                     ('call', Call(Nm('error'), [K(b'function not decompiled')]))]
        for k in range(len(self.p['protos'])):
            if self.children[k] is None:
                self.child(k)

    def label_name(self, pc):
        return 'L%d' % (pc + 1)

    def block(self, start, end, ctx):
        out = []
        pcs = []
        pc = start
        while pc < end:
            for _x in range(len(out) - len(pcs)):
                pcs.append(last)
            last = pc
            self.declare(pc, out)
            if pc in self.labels and pc not in self.emitted:
                self.flush(out)
                out.append(('label', self.label_name(pc)))
                self.emitted.add(pc)
            if self.localfunc and self.localfunc[0] == pc:
                i = self.localfunc[1]
                self.localfunc = None
                self.flush(out)
                op, a, b, c, bx, sbx, ax = self.code[pc]
                out.append(('localfunction', self.lvname[i], self.child(bx)))
                pc += 1
                continue
            op, a, b, c, bx, sbx, ax = self.code[pc]
            q = self.loop_at(pc, end, ctx, out)
            if q is not None:
                pc = q
                continue
            if op == FORPREP:
                pc = self.fornum(pc, end, ctx, out)
                continue
            if op == JMP:
                t = self.jtarget(pc)
                if sbx == 0 or (a > 0 and self.is_close(pc, t, end)):
                    pc += 1
                    continue
                if self.is_forin(pc):
                    pc = self.forin(pc, end, ctx, out)
                    continue
                self.flush(out)
                out.append(self.jump_stmt(pc, t, ctx, end))
                pc += 1
                continue
            if op in TESTS and self.is_test_at(pc, end + 1):
                q = self.value(pc, end, out)
                if q is not None:
                    pc = q
                    continue
                if ctx.loops and ctx.loops[-1].kind == 'repeat' and ctx.loops[-1].until_at is not None:
                    q = self.until(pc, end, ctx, out)
                    if q is not None:
                        pc = q
                        continue
                pc = self.ifstmt(pc, end, ctx, out)
                continue
            if op == RETURN:
                self.flush(out)
                if pc == self.n - 1 and b == 1:
                    pc += 1
                    continue
                vals = [] if b == 1 else self.take_range(a, None if b == 0 else b - 1, pc)
                out.append(('return', vals))
                pc += 1
                continue
            if op == TAILCALL:
                call = self.make_call(pc, a, b)
                self.flush(out)
                out.append(('return', [call]))
                if pc + 1 < end and self.code[pc + 1][0] == RETURN:
                    pc += 2
                else:
                    pc += 1
                continue
            if op in (FORLOOP, TFORCALL, TFORLOOP, EXTRAARG):
                raise Fail('%s out of place at %d' % (OPNAMES[op], pc + 1))
            pc = self.simple(pc, out)
        if out:
            pcs += [last] * (len(out) - len(pcs))
        if end == self.n and end in self.labels and end not in self.emitted:
            self.flush(out)
            out.append(('label', self.label_name(end)))
            self.emitted.add(end)
        self.declare(end, out, end_only=True)
        self.flush(out)
        pcs += [end] * (len(out) - len(pcs))
        return self.wrap_do(out, pcs, end)

    def wrap_do(self, out, pcs, end):
        res = []
        k = 0
        while k < len(out):
            s = out[k]
            e = None
            if s[0] in ('local', 'localfunction') and len(s) > 3 and s[3]:
                e = max(self.lvs[i][2] for i in s[3])
            if e is not None and e < end:
                j = k + 1
                while j < len(out) and pcs[j] < e:
                    j += 1
                if j < len(out):
                    res.append(('do', [s] + self.wrap_do(out[k + 1:j], pcs[k + 1:j], e)))
                    k = j
                    continue
            res.append(s)
            k += 1
        return res

    def jump_stmt(self, pc, t, ctx, end):
        rt = self.res(t)
        for k in range(len(ctx.loops) - 1, -1, -1):
            lp = ctx.loops[k]
            if rt == self.res(lp.exit):
                if k == len(ctx.loops) - 1:
                    return ('break',)
                break
            if lp.cont is not None and rt in lp.cont and k == len(ctx.loops) - 1:
                if lp.label is None:
                    self.nlabels += 1
                    lp.label = 'continue' if self.nlabels == 1 else 'continue_%d' % self.nlabels
                return ('goto', lp.label)
        if t not in self.labels:
            self.labels.add(t)
            self.new_labels = True
        return ('goto', self.label_name(t))

    def ifstmt(self, pc, end, ctx, out):
        self.flush(out)
        r = self.cond(pc, end)
        if r is None:
            raise Fail('a test that makes no condition at %d' % (pc + 1))
        e, f, s = r
        rf = self.res(f)
        if (f <= pc or f > end) and rf != self.res(end):
            st = self.jump_stmt(s - 1, f, ctx, end)
            out.append(('if', [(e, [st])], None))
            return s
        tend = self.same_end(s, end, f)
        if tend is None:
            raise Fail('the end of an if at %d' % (pc + 1))
        then_end = tend
        else_body = None
        nxt = tend
        if tend - 1 >= s and self.code[tend - 1][0] == JMP and self.code[tend - 1][1] == 0:
            j = self.jtarget(tend - 1)
            if j == tend:
                then_end = tend - 1
                else_body = 'empty'
            elif (j > tend and j <= end) or (self.res(j) == self.res(end) and tend < end):
                eend = self.same_end(tend, end, j)
                if eend is not None and eend > tend and not self.jumps_into(s, tend - 1, tend, eend) and not (
                        self.flat and self.ifdepth > 8 and self.jumps_into(tend, eend, j, j + 1, res=True)):
                    then_end = tend - 1
                    nxt = eend
                    else_body = True
        cond = neg(e)
        before = set(self.pend)
        body = self.block(s, then_end, ctx)
        self.no_leak(before, pc)
        if else_body == 'empty':
            out.append(('if', [(cond, body)], []))
        elif else_body:
            self.ifdepth += 1
            if self.ifdepth > 120:
                raise Fail('if/else nested too deep')
            try:
                eb = self.block(tend, nxt, ctx)
            finally:
                self.ifdepth -= 1
            self.no_leak(before, pc)
            conds = [(cond, body)]
            if len(eb) == 1 and eb[0][0] == 'if':
                conds += eb[0][1]
                out.append(('if', conds, eb[0][2]))
            else:
                out.append(('if', conds, eb))
        if not else_body:
            out.append(('if', [(cond, body)], None))
        return nxt

    def is_close(self, pc, t, end):
        if not (t == end or self.res(t) == self.res(end)):
            return False
        for p in range(pc + 1, end):
            op, a, _b, _c, _bx, sbx, _ax = self.code[p]
            if op != JMP or (a == 0 and sbx != 0):
                return False
        return True

    def jumps_into(self, a, b, lo, hi, res=False):
        for p in range(a, b):
            op, _a, _b, _c, _bx, sbx, _ax = self.code[p]
            if op in (JMP, FORLOOP, FORPREP, TFORLOOP):
                t = p + 1 + sbx
                if res:
                    if self.res(t) == self.res(lo) and op == JMP:
                        return True
                elif lo <= t < hi:
                    return True
        return False

    def no_leak(self, before, pc):
        if set(self.pend) - before:
            raise Fail('a value left inside a branch of the statement at %d' % (pc + 1))

    def same_end(self, s, end, f):
        rf = self.res(f)
        if s <= f <= end:
            best = f
        else:
            best = None
        if self.res(end) == rf:
            best = end
        if best is None:
            for p in range(end - 1, s - 1, -1):
                if self.code[p][0] == JMP and self.code[p][1] == 0 and self.res(p) == rf:
                    best = p
                    break
        return best

    def loop_at(self, pc, end, ctx, out):
        backs = [j for j in self.backjumps.get(pc, ()) if j < end and (pc, j) not in self.loopsused]
        if not backs:
            return None
        j = max(backs)
        self.loopsused.add((pc, j))
        self.flush(out)
        conditional = j >= 1 and self.code[j - 1][0] in TESTS
        if conditional:
            lp = Loop(j + 1, None, 'repeat')
            lp.until_at = j
            lp.head = pc
            sub = ctx.inner(lp)
            body = self.block(pc, j + 1, sub)
            if not getattr(lp, 'cond', None):
                raise Fail('repeat without its until at %d' % (pc + 1))
            out.append(('repeat', body, lp.cond))
            return j + 1
        exit_ = j + 1
        lp = Loop(exit_, {self.res(pc), self.res(j)}, 'while')
        lp.until_at = None
        r = self.cond(pc, j, want=lambda f, s: self.res(f) == self.res(exit_) and s <= j)
        if r is not None:
            e, f, s = r
            cond = neg(e)
            bstart = s
        else:
            cond = K(True)
            bstart = pc
            for jj in self.backjumps.get(pc, ()):
                if jj < j:
                    self.loopsused.add((pc, jj))
        sub = ctx.inner(lp)
        body = self.block(bstart, j, sub)
        if lp.label:
            body.append(('label', lp.label))
        out.append(('while', cond, body))
        return j + 1

    def until(self, pc, end, ctx, out):
        lp = ctx.loops[-1]
        j = lp.until_at
        r = self.cond(pc, j + 1, want=lambda f, s: s == j + 1 and self.res(f) == self.res(lp.head))
        if r is None:
            return None
        e, f, s = r
        lp.cond = neg(e)
        self.flush(out)
        return j + 1

    def fornum(self, pc, end, ctx, out):
        op, a, b, c, bx, sbx, ax = self.code[pc]
        loop_end = pc + 1 + sbx
        if not (pc < loop_end < self.n and self.code[loop_end][0] == FORLOOP):
            raise Fail('FORPREP without FORLOOP')
        self.flush(out)
        init = self.rd(a, pc)
        limit = self.rd(a + 1, pc)
        step = self.rd(a + 2, pc)
        i = self.local_at(a + 3, pc + 1)
        var = self.lvname[i] if i is not None else 'i_%d' % (pc + 1)
        if i is not None:
            self.declared.add(i)
        lp = Loop(loop_end + 1, {self.res(loop_end)}, 'for')
        body = self.block(pc + 1, loop_end, ctx.inner(lp))
        if lp.label:
            body.append(('label', lp.label))
        if isinstance(step, K) and step.v == 1 and not isinstance(step.v, bool) and isinstance(step.v, int):
            step = None
        out.append(('fornum', var, init, limit, step, body))
        return loop_end + 1

    def is_forin(self, pc):
        t = self.jtarget(pc)
        return (pc < t < self.n - 1 and self.code[t][0] == TFORCALL and self.code[t + 1][0] == TFORLOOP and
                self.jtarget(t + 1) == pc + 1)

    def forin(self, pc, end, ctx, out):
        t = self.jtarget(pc)
        op, a, b, c = self.code[t][:4]
        self.flush(out)
        vals = []
        r = a
        v0 = self.rd(a, pc)
        if isinstance(v0, MP) and v0.i == 0:
            n = v0.n
            vals_raw = [v0] + [self.rd(a + k, pc) for k in range(1, 3)]
            exprs = self.collapse(vals_raw)
        else:
            exprs = self.collapse([v0] + [self.rd(a + k, pc) for k in (1, 2)])
        names = []
        for k in range(c):
            i = self.local_at(a + 3 + k, pc + 1)
            names.append(self.lvname[i] if i is not None else 'v%d_%d' % (k, pc + 1))
            if i is not None:
                self.declared.add(i)
        lp = Loop(t + 2, {self.res(t)}, 'forin')
        body = self.block(pc + 1, t, ctx.inner(lp))
        if lp.label:
            body.append(('label', lp.label))
        out.append(('forin', names, exprs, body))
        return t + 2

    def prepare(self):
        self.backjumps = {}
        for pc, ins in enumerate(self.code):
            if ins[0] == JMP:
                t = pc + 1 + ins[5]
                if t <= pc and not self.is_forin_back(pc):
                    self.backjumps.setdefault(t, []).append(pc)

    def is_forin_back(self, pc):
        return False


def listing(f):
    lines = []
    consts = f['consts']
    up = [(u.decode('utf-8', 'replace') if u else '?') for u in f['upnames']]

    def kt(x):
        v = consts[x]
        if isinstance(v, bytes):
            return string_literal(v[:60])
        return repr(v)

    for pc, i in enumerate(f['code']):
        op, a, b, c, bx, sbx, ax = decode(i)
        nm = OPNAMES[op] if op < len(OPNAMES) else 'OP%d' % op
        line = f['lineinfo'][pc] if pc < len(f['lineinfo']) else 0
        note = ''
        if op in (LOADK,):
            note = kt(bx)
        elif op in (JMP, FORLOOP, FORPREP, TFORLOOP):
            note = 'to %d' % (pc + 2 + sbx)
        elif op in (GETTABUP, SETTABUP, GETUPVAL, SETUPVAL):
            u = b if op in (GETTABUP, GETUPVAL, SETUPVAL) else a
            note = up[u] if u < len(up) else ''
            ks = [x for x in ((c,) if op == GETTABUP else (b, c)) if x & 0x100]
            if ks:
                note += ' ' + ' '.join(kt(x & 0xFF) for x in ks)
        else:
            ks = [x for x in (b, c) if x & 0x100 and op not in (CALL, TAILCALL, RETURN, LOADBOOL, LOADNIL, VARARG,
                                                                  SETLIST, NEWTABLE, CLOSURE, TEST, TESTSET)]
            if ks:
                note = ' '.join(kt(x & 0xFF) for x in ks if (x & 0xFF) < len(consts))
        args = {JMP: (a, sbx), LOADK: (a, bx), CLOSURE: (a, bx), FORLOOP: (a, sbx), FORPREP: (a, sbx),
                TFORLOOP: (a, sbx), EXTRAARG: (ax,)}.get(op, (a, b, c))
        lines.append('%5d [%d] %-9s %s%s' % (pc + 1, line, nm, ' '.join(str(x) for x in args),
                                              ('  ; ' + note) if note else ''))
    return '\n'.join(lines)


def decompile_proto(main, name='chunk'):
    stats = {'functions': 0, 'structured': 0, 'failed': 0, 'reasons': {}}
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    d = Decompiler(main, stats=stats)
    d.run()
    pr = Printer()
    body = pr.block(d.body, 0)
    if main['params']:
        pass
    text = body + '\n'
    return text, stats


def decompile(data, name='chunk'):
    main, _whole = lua_bytecode.load(data)
    from doctor.script import lua53_translate
    table = lua53_translate.opcode_table(main)
    if table == 'kk_ydwe':
        lua53_translate.renumber(main, lua53_translate.KK_YDWE_OPCODES)
    elif table is None and main['code']:
        pass
    return decompile_proto(main, name)


_LUA = None


def _lua():
    global _LUA
    if _LUA is None:
        try:
            from lupa import lua53
        except ImportError:
            _LUA = False
            return None
        L = lua53.LuaRuntime(encoding=None)
        _LUA = L.eval('function(s) local f, e = load(s, "=chunk") if not f then return nil, e end '
                      'return string.dump(f) end')
    return _LUA or None


def compile_text(text):
    f = _lua()
    if f is None:
        return None, 'no Lua 5.3 here (pip install lupa)'
    src = text.encode('utf-8', 'surrogateescape') if isinstance(text, str) else text
    r = f(src)
    if isinstance(r, tuple):
        d, err = r[0], r[1]
    else:
        d, err = r, None
    if d is None:
        return None, (err.decode('utf-8', 'replace') if isinstance(err, bytes) else str(err))
    return d, None


def _same_consts(a, b):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if type(x) is not type(y):
            return False
        if isinstance(x, float):
            if not (x == y or (x != x and y != y)):
                return False
        elif x != y:
            return False
    return True


def verify(data, text):
    main, _w = lua_bytecode.load(data)
    r = {'functions': sum(1 for _ in lua_bytecode.walk(main)), 'same': 0, 'compiled': False, 'error': None}
    d, err = compile_text(text)
    if d is None:
        r['error'] = err
        return r
    r['compiled'] = True
    new, _w = lua_bytecode.load(d)

    def walk(a, b):
        same = a['code'] == b['code'] and _same_consts(a['consts'], b['consts'])
        n = 1 if same else 0
        if len(a['protos']) == len(b['protos']):
            for x, y in zip(a['protos'], b['protos']):
                n += walk(x, y)
        return n

    r['same'] = walk(main, new)
    return r


def tree(src, dst, check=False, log=print):
    tot = {'modules': 0, 'functions': 0, 'structured': 0, 'failed': 0, 'same': 0, 'compiled': 0, 'not_bytecode': 0,
           'reasons': {}}
    for dp, _dn, fn in os.walk(src):
        for f in sorted(fn):
            p = os.path.join(dp, f)
            with open(p, 'rb') as fh:
                data = fh.read()
            if data[:5] != b'\x1bLuaS':
                if f.lower().endswith('.lua'):
                    tot['not_bytecode'] += 1
                continue
            text, st = decompile(data, f)
            rel = os.path.relpath(p, src)
            q = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            head = '-- %s: decompiled from Lua 5.3 bytecode (%s)\n' % (
                rel.replace(os.sep, '/'), lua_bytecode_source(data) or 'no debug source')
            with open(q, 'wb') as fh:
                fh.write((head + text).encode('utf-8', 'surrogateescape'))
            tot['modules'] += 1
            for k in ('functions', 'structured', 'failed'):
                tot[k] += st[k]
            for k, v in st['reasons'].items():
                tot['reasons'][k] = tot['reasons'].get(k, 0) + v
            if check:
                v = verify(data, text)
                tot['same'] += v['same']
                tot['compiled'] += 1 if v['compiled'] else 0
            if tot['modules'] % 100 == 0:
                log('   %d modules' % tot['modules'])
    return tot


def lua_bytecode_source(data):
    try:
        main, _w = lua_bytecode.load(data)
        s = main.get('source') or b''
        return s.decode('utf-8', 'replace').lstrip('@=')
    except ValueError:
        return ''
