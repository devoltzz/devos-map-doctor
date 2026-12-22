# Turns the bytecode of a compiled map script (KKWE, j2b) back into JASS.
import array
import collections
import copy
import os
import re
import struct
import sys

from doctor.script import kkwe
from doctor.script import kkwe_compile as KC

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULT_NATIVES = os.path.join(HERE, 'kk_natives.j')

LIT, MOVRR, MOVRV, MOVRCODE, MOVRA, MOVVR, MOVAR = 12, 13, 14, 15, 16, 17, 18
PUSH, POP, CALLN, CALLJ, I2R, NEG, NOT, RET, LABEL, JIT, JIF, JUMP = 19, 20, 21, 22, 23, 37, 38, 39, 40, 41, 42, 43
FUNCTION, ENDFUNCTION, LOCAL, GLOBAL, CONSTANT, FUNCARG, POPN = 3, 4, 5, 6, 7, 8, 11
ENDPROGRAM = 1
EXTENDS_OP, TYPE_OP = 9, 10
BINOP = {26: '==', 27: '!=', 28: '<=', 29: '>=', 30: '<', 31: '>', 32: '+', 33: '-', 34: '*', 35: '/'}
BASIC = {0: 'nothing', 3: 'code', 4: 'integer', 5: 'real', 6: 'string', 7: 'handle', 8: 'boolean'}


class DecompileError(Exception):
    pass


class NotExpression(Exception):
    pass


class Reference(object):
    def __init__(self, common, blizzard, extra_natives, map_own=''):
        self.parent = {'handle': None}
        self.natives = {}
        self.funcs = {}
        self.globals_block = {}
        for body_text in (common, blizzard):
            for it in KC.analyze(body_text):
                if it[0] == 'type':
                    self.parent[it[1]] = it[2]
                elif it[0] == 'native':
                    self.natives[it[1]] = (it[2], it[3])
                elif it[0] == 'function':
                    self.funcs[it[1]] = (it[2], it[3])
                elif it[0] == 'globals':
                    for _c, t, is_array, n, _e in it[1]:
                        self.globals_block[n] = (t, is_array)
        self.extra = {}
        self.extra_text = {}
        self.extra_types = collections.OrderedDict()
        self.bytecode_type_list = []
        self.inferred = {}
        self.not_inferred = {}
        for body_text, own in ((map_own, True), (extra_natives, False)):
            for ln in body_text.splitlines():
                s = ln.strip()
                if s.startswith('type '):
                    it = KC.analyze(s)[0]
                    if it[1] not in self.parent:
                        self.parent[it[1]] = it[2]
                        self.extra_types[it[1]] = it[2]
                    continue
                if s.startswith('native ') or s.startswith('constant native '):
                    it = KC.analyze(s)[0]
                    signature = (it[2], it[3])
                    if it[1] in self.extra:
                        continue
                    if own and self.natives.get(it[1]) == signature:
                        continue
                    if own or it[1] not in self.natives:
                        self.extra[it[1]] = signature
                        self.extra_text[it[1]] = ' '.join(s.split()) if own else s

    def bytecode_types(self, bc):
        for k in [i for i, op in enumerate(bc.op) if op == EXTENDS_OP]:
            if k + 1 < bc.n and bc.op[k + 1] == TYPE_OP:
                fname, parent = bc.fname(bc.arg[k + 1]), bc.fname(bc.arg[k])
                if fname not in self.parent or fname in self.extra_types:
                    self.parent.setdefault(fname, parent)
                    self.extra_types[fname] = self.parent[fname]
                    if fname not in self.bytecode_type_list:
                        self.bytecode_type_list.append(fname)

    def type_lines(self, body_text):
        wanted = list(self.bytecode_type_list) + [t for t in self.extra_types if t not in self.bytecode_type_list and
                                             re.search(r'\b%s\b' % re.escape(t), body_text)]
        output, seen_types = [], set()

        def place(t, in_progress=()):
            if t in seen_types or t not in self.extra_types:
                return
            if t in in_progress:
                raise DecompileError('the type hierarchy has a cycle at %s' % t)
            place(self.extra_types[t], in_progress + (t,))
            seen_types.add(t)
            output.append('type %s extends %s' % (t, self.extra_types[t]))
        for t in wanted:
            place(t)
        return output

    def native(self, fname):
        if fname in self.extra:
            return self.extra[fname]
        if fname in self.natives:
            return self.natives[fname]
        if fname in self.inferred:
            return self.inferred[fname]
        if fname in self.not_inferred:
            raise DecompileError('the signature of the native %s is not known (it is not in kk_natives.j)' % fname +
                                 '; the bytecode does not show it either: ' + self.not_inferred[fname])
        raise DecompileError('the signature of the native %s is not known (it is not in kk_natives.j)' % fname)

    def from_game(self, fname):
        return fname in self.natives and fname not in self.extra

    def signature(self, fname):
        if fname in self.extra:
            return self.extra[fname]
        if fname in self.funcs:
            return self.funcs[fname]
        return self.native(fname)

    def is_handle(self, t):
        return t in self.parent

    def ancestors(self, t):
        out = []
        while t is not None:
            if t in out:
                raise DecompileError('the type hierarchy has a cycle at %s' % t)
            out.append(t)
            t = self.parent.get(t)
        return out

    def sub(self, a, b):
        return b in self.ancestors(a)

    def lub(self, a, b):
        if a is None:
            return b
        if b is None:
            return a
        anc = self.ancestors(a)
        for t in self.ancestors(b):
            if t in anc:
                return t
        return 'handle'

    def glb(self, a, b):
        if a is None:
            return b
        if b is None:
            return a
        if self.sub(a, b):
            return a
        if self.sub(b, a):
            return b
        return None


INFERRED_NOTE = '// inferred from the bytecode (this native is not in kk_natives.j)'
CODE_TYPE = {3: 'code', 4: 'integer', 5: 'real', 6: 'string', 7: 'handle', 8: 'boolean'}


class _CallTokens(object):
    def __init__(self, bc, call_statements=()):
        after_diag = set(call_statements)
        free = max([bc.arg[k] for k in range(bc.n) if bc.op[k] in (LABEL, JUMP, JIT, JIF)] or [0]) + 1
        op, b0, b1, b2, arg = bytearray(), bytearray(), bytearray(), bytearray(), array.array('i')
        for k in range(bc.n):
            o, x0, x1, x2 = bc.op[k], bc.b0[k], bc.b1[k], bc.b2[k]
            if o == 36:
                o = 32
            elif o == CALLN or o == CALLJ:
                o, x0, x1, x2 = 36, 0, 0, 0
            op.append(o)
            b0.append(x0)
            b1.append(x1)
            b2.append(x2)
            arg.append(bc.arg[k])
            if k in after_diag:
                op.append(LABEL)
                b0.append(0)
                b1.append(0)
                b2.append(0)
                arg.append(free)
        self.op, self.b0, self.b1, self.b2 = bytes(op), bytes(b0), bytes(b1), bytes(b2)
        self.arg, self.n, self.fname, self.name_list = arg, len(op), bc.fname, bc.name_list


_R0 = {LIT: (0, 0, 0, 1), MOVRR: (0, 1, 0, 1), MOVRV: (0, 0, 0, 1), MOVRCODE: (0, 0, 0, 1), MOVRA: (0, 1, 0, 1),
       MOVVR: (0, 0, 1, 0), MOVAR: (0, 1, 1, 0), PUSH: (0, 0, 1, 0), POP: (0, 0, 0, 1), I2R: (0, 0, 1, 1),
       NEG: (0, 0, 1, 1), NOT: (0, 0, 1, 1)}
for _o in range(24, 37):
    _R0[_o] = (1, 1, 0, 1)


def result_is_dead(bc, k, pos_label, limit=4096):
    the_whole, seen_pos, steps, unsure = [k + 1], set(), 0, False
    while the_whole:
        j = the_whole.pop()
        while True:
            if j in seen_pos:
                break
            seen_pos.add(j)
            steps += 1
            if steps > limit or j >= bc.n:
                return None
            o = bc.op[j]
            if o in (CALLN, CALLJ, ENDFUNCTION, FUNCTION, RET):
                break
            if o == I2R and stray_i2r(bc, j):
                j += 1
                continue
            if o in _R0:
                r0, r1, r2, w2 = _R0[o]
                if (r0 and bc.b0[j] == 0) or (r1 and bc.b1[j] == 0) or (r2 and bc.b2[j] == 0):
                    return False
                if w2 and bc.b2[j] == 0:
                    break
                j += 1
            elif o in (LABEL, POPN, LOCAL):
                j += 1
            elif o == JUMP or o == JIT or o == JIF:
                if o != JUMP and bc.b2[j] == 0:
                    return False
                p = pos_label.get(bc.arg[j])
                if p is None:
                    unsure = True
                    break
                if o == JUMP:
                    j = p
                else:
                    the_whole.append(p)
                    j += 1
            else:
                unsure = True
                break
    return None if unsure else True


def infer_natives(bc, ref):
    op, arg = bc.op, bc.arg
    tokens = collections.OrderedDict()
    for k in range(bc.n):
        o = op[k]
        if o == CALLN or o == CALLJ:
            t = arg[k] & 0xFFFFFFFF
            if t not in tokens:
                tokens[t] = (bc.fname(arg[k]), o, k)
    unknown = [t for t, (n, o, _k) in tokens.items() if o == CALLN and n not in ref.extra and n not in ref.natives and
               n not in ref.inferred]
    if not unknown:
        return []
    try:
        return _infer_natives(bc, ref, tokens, unknown)
    except (IndexError, KeyError, ValueError, TypeError) as e:
        for t in unknown:
            ref.not_inferred.setdefault(tokens[t][0], 'the inference stopped (%s)' % type(e).__name__)
        return []


def _infer_natives(bc, ref, tokens, unknown):
    from doctor.script import j2b_calls as JC
    op, b2, arg = bc.op, bc.b2, bc.arg
    in_code = {}
    k = 0
    while k < bc.n:
        if op[k] == FUNCTION:
            ps = []
            j = k + 1
            while j < bc.n and op[j] == FUNCARG:
                ps.append(b2[j])
                j += 1
            in_code[bc.fname(arg[k])] = (ps, b2[k])
            k = j
        else:
            k += 1
    call_arity, ret_code, param_codes = {}, {}, {}
    for t, (n, o, k) in tokens.items():
        if t in unknown:
            continue
        if o == CALLJ and n in in_code:
            ps, rc = in_code[n]
        elif o == CALLJ and n in ref.funcs:
            ps, rc = [JC.code_of(x) for x, _p in ref.funcs[n][0]], JC.code_of(ref.funcs[n][1])
        elif o == CALLJ:
            call_arity[t] = b2[k + 1] if k + 1 < bc.n and op[k + 1] == POPN else 0
            continue
        else:
            sig = ref.native(n)
            ps, rc = [JC.code_of(x) for x, _p in sig[0]], JC.code_of(sig[1])
        call_arity[t] = len(ps)
        param_codes[t] = ps
        ret_code[t] = rc
    pos_label = dict((bc.arg[k], k) for k in range(bc.n) if bc.op[k] == LABEL)
    dead = {}
    for k in range(bc.n):
        if bc.op[k] == CALLN and (bc.arg[k] & 0xFFFFFFFF) in unknown:
            dead[k] = result_is_dead(bc, k, pos_label)
    call_statements = [k for k, d in dead.items() if d]
    all_dead = collections.defaultdict(lambda: True)
    int_to_real = set()
    for k, d in dead.items():
        if d is not True:
            all_dead[bc.arg[k] & 0xFFFFFFFF] = False
        if k + 1 < bc.n and bc.op[k + 1] == I2R and bc.b2[k + 1] == 0 and not stray_i2r(bc, k + 1):
            int_to_real.add(bc.arg[k] & 0xFFFFFFFF)
    an = JC.Analysis(_CallTokens(bc, call_statements))
    _args, equations, _dest, _assign = an.simulate(call_arity, ret_code)
    why = {}
    while True:
        votes = collections.defaultdict(collections.Counter)
        for toks, excesses in equations.items():
            unk = [t for t in toks if t not in call_arity]
            if not unk or len(set(unk)) != 1 or unk[0] in why:
                continue
            known_sigs = sum(call_arity[t] for t in toks if t in call_arity)
            for ex, cnt in excesses.items():
                rest_n = ex - known_sigs
                votes[unk[0]][rest_n // len(unk) if rest_n >= 0 and rest_n % len(unk) == 0 else -1] += cnt
        added = 0
        for t, c in votes.items():
            if len(c) == 1 and next(iter(c)) >= 0:
                call_arity[t] = next(iter(c))
                added += 1
            else:
                why[t] = 'its call sites disagree on the argument count (%s)' % ', '.join(
                    '%s x%d' % ('?' if a < 0 else a, m) for a, m in sorted(c.items()))
        if not added:
            break
    for toks, excesses in equations.items():
        if all(t in call_arity for t in toks) and any(sum(call_arity[t] for t in toks) != ex for ex in excesses):
            for t in set(toks):
                if t in unknown:
                    why.setdefault(t, 'the argument count does not close every statement it is in')
    for t in unknown:
        if t not in call_arity and t not in why:
            why[t] = ('every call shares its statement with another unknown call, so the argument count of each one '
                      'is not determined')
    solved = [t for t in unknown if t in call_arity and t not in why]
    args, _eq, dst, _assign = an.simulate(call_arity, ret_code)
    passed_to = collections.defaultdict(set)
    for t2, sites in args.items():
        for _s, srcs in sites:
            for i, src in enumerate(srcs):
                if src[0] == 'r':
                    passed_to[src[1]].add((t2, i))
    norm = lambda c: -1 if c == 2 else c
    rets, params = {}, {}
    null_fits = False
    for _round in range(2 * len(solved) + 2):
        changed_any = False
        for t in solved:
            if t not in rets:
                type_codes, is_numeric = set([4] if t in int_to_real else []), False
                for t2, i in passed_to.get(t, ()):
                    pc = param_codes.get(t2) or params.get(t2)
                    if pc is not None and i < len(pc):
                        type_codes.add(norm(pc[i]))
                    else:
                        is_numeric = True
                for d in dst.get(t, ()):
                    if d[0] == 'v':
                        type_codes.add(norm(d[2]))
                    elif d[0] == 'c':
                        type_codes.add(norm(d[1]))
                    elif d[0] == 'b':
                        type_codes.add(8)
                    elif d[0] == 'n':
                        is_numeric = True
                type_codes.discard(-1)
                if len(type_codes) == 1 and next(iter(type_codes)) in CODE_TYPE:
                    rets[t] = next(iter(type_codes))
                    ret_code[t] = rets[t]
                    changed_any = True
                elif not type_codes and not is_numeric and all_dead[t]:
                    rets[t] = 0
                    ret_code[t] = 0
                    changed_any = True
            if t not in params:
                sites = args.get(t, ())
                cols = [set() for _i in range(call_arity[t])]
                for _s, srcs in sites:
                    if len(srcs) == call_arity[t]:
                        for i, src in enumerate(srcs):
                            cols[i].add(JC._code(src, ret_code))
                for c in cols:
                    only_null = c == {2} or c == {2, -1}
                    c.discard(-1)
                    c.discard(2)
                    if only_null and null_fits:
                        c.add(7)
                if all(len(c) == 1 and next(iter(c)) in CODE_TYPE for c in cols) and (sites or not cols):
                    params[t] = [next(iter(c)) for c in cols]
                    changed_any = True
        if not changed_any:
            if null_fits:
                break
            null_fits = True
    names = []
    for t in solved:
        n = tokens[t][0]
        if t not in rets:
            why[t] = 'the call sites do not show what it returns'
        elif t not in params:
            why[t] = 'the call sites do not show the type of every argument'
        else:
            sig = ([(CODE_TYPE[c], 'p%d' % (i + 1)) for i, c in enumerate(params[t])],
                   CODE_TYPE.get(rets[t], 'nothing'))
            if n in ref.inferred and ref.inferred[n] != sig:
                why[t] = 'two call tokens of the same name disagree'
                continue
            ref.inferred[n] = sig
            names.append(n)
    for t, w in why.items():
        n = tokens[t][0]
        ref.inferred.pop(n, None)
        ref.not_inferred.setdefault(n, w)
        if n in names:
            names.remove(n)
    return names


def signature_of_inferred(ref, inf):
    out = []
    for n, (params, ret) in ref.inferred.items():
        ps = [(inf.kind.get(('line', n, '#%d' % i), 'handle') if t == 'handle' else t, pn)
              for i, (t, pn) in enumerate(params)]
        rt = inf.kind.get(('r', n), 'handle') if ret == 'handle' else ret
        ref.inferred[n] = (ps, rt)
        line = 'native %s takes %s returns %s' % (n, ', '.join('%s %s' % p for p in ps) or 'nothing', rt)
        ref.extra_text[n] = INFERRED_NOTE + '\n' + line
        out.append(line)
    return out


class Function(object):
    def __init__(self, fname, ret, params, k):
        self.fname = fname
        self.ret = ret
        self.params = params
        self.body = []
        self.local_vars = {}
        self.k = k
        self.of_globals = False


class Decompiler(object):
    def __init__(self, bc, ref):
        self.bc = bc
        self.ref = ref
        op, arg = bc.op, bc.arg
        self.label_pos = {}
        self.jumps = collections.defaultdict(list)
        for k in range(bc.n):
            o = op[k]
            if o == LABEL:
                self.label_pos[arg[k]] = k
            elif o == JUMP:
                self.jumps[arg[k]].append(k)
        self.arity = {}
        k = 0
        while k < bc.n:
            if op[k] == FUNCTION:
                n = 0
                while op[k + 1 + n] == FUNCARG:
                    n += 1
                self.arity[bc.fname(arg[k])] = n
            k += 1

    def literal(self, k):
        b1, a = self.bc.b1[k], self.bc.arg[k]
        if b1 == 4:
            return ('int', a)
        if b1 == 5:
            return ('realbits', a)
        if b1 == 6:
            return ('str', self.bc.fname(a)) if a else ('null', 6)
        if b1 == 8:
            return ('bool', a)
        if b1 in (2, 3, 7):
            if a:
                raise DecompileError('instruction %d: literal of type %d with value %d' % (k, b1, a))
            return ('null', b1)
        raise DecompileError('instruction %d: literal of type %d' % (k, b1))

    def function(self, k):
        bc = self.bc
        if bc.op[k] != FUNCTION:
            raise DecompileError('instruction %d is not FUNCTION' % k)
        fname = bc.fname(bc.arg[k])
        params = []
        j = k + 1
        while bc.op[j] == FUNCARG:
            params.append((bc.b2[j], bc.fname(bc.arg[j])))
            j += 1
        f = Function(fname, bc.b2[k], params, k)
        end_pos = j
        while bc.op[end_pos] != ENDFUNCTION:
            end_pos += 1
        f.of_globals = fname == '<init>' or (not params and j < end_pos and bc.op[j] in (GLOBAL, CONSTANT))
        if f.of_globals:
            if bc.op[end_pos - 1] != RET:
                raise DecompileError('%s at %d: unexpected end' % (fname, k))
            body_end = end_pos - 1
        else:
            if not (
                bc.op[end_pos - 1] == RET
                and bc.op[end_pos - 2] == LIT
                and bc.b1[end_pos - 2] == 0
                and bc.b2[end_pos - 2] == 0
            ):
                raise DecompileError('%s at %d: without the standard end (LITERAL nothing; RETURN)' % (fname, k))
            body_end = end_pos - 2
        self.f = f
        self.regs = {}
        self.stack = []
        self.pend = collections.OrderedDict()
        self.execute(j, body_end, f.body, None, False)
        self.flush(f.body)
        if self.stack:
            raise DecompileError('%s: the stack ended with %d items' % (fname, len(self.stack)))
        return f, end_pos + 1

    def read_data(self, r):
        if r not in self.regs:
            raise DecompileError('%s: register r%02x read without a value' % (self.f.fname, r))
        self.pend.pop(r, None)
        return self.regs[r]

    def write(self, r, e, call_expr=False, dest=None, expr_mode=False):
        if r in self.pend:
            if dest is None or expr_mode:
                raise NotExpression()
            while self.pend:
                rr, (ee, ch) = self.pend.popitem(last=False)
                dest.append(('call', ee[1], ee[2]) if ch else ('if', [(ee, [])], None))
                if rr == r:
                    break
        self.regs[r] = e
        self.pend[r] = (e, call_expr)

    def flush(self, body, expr_mode=False):
        if self.pend and expr_mode:
            raise NotExpression()
        while self.pend:
            _r, (e, ch) = self.pend.popitem(last=False)
            body.append(('call', e[1], e[2]) if ch else ('if', [(e, [])], None))

    def is_andor(self, k):
        bc = self.bc
        L = bc.arg[k]
        p = self.label_pos.get(L)
        if p is None or p <= k + 1 or p + 2 >= bc.n:
            return None
        if bc.op[p - 1] != JUMP or bc.op[p + 1] != LIT or bc.b1[p + 1] != 8 or bc.op[p + 2] != LABEL:
            return None
        if bc.arg[p + 2] != bc.arg[p - 1]:
            return None
        v = bc.arg[p + 1]
        if (bc.op[k] == JIF and v != 0) or (bc.op[k] == JIT and v != 1):
            return None
        return p

    def execute(self, k, end_pos, body, loop_exit, expr_mode):
        bc = self.bc
        op, b0s, b1s, b2s, args = bc.op, bc.b0, bc.b1, bc.b2, bc.arg
        f = self.f
        while k < end_pos:
            o = op[k]
            b0, b1, b2, a = b0s[k], b1s[k], b2s[k], args[k]
            if o == LIT:
                self.write(b2, self.literal(k), dest=body, expr_mode=expr_mode)
            elif o == MOVRV:
                self.write(b2, ('var', bc.fname(a)), dest=body, expr_mode=expr_mode)
            elif o == MOVRA:
                i = self.read_data(b1)
                self.write(b2, ('idx', bc.fname(a), i), dest=body, expr_mode=expr_mode)
            elif o == MOVRCODE:
                self.write(b2, ('code', bc.fname(a)), dest=body, expr_mode=expr_mode)
            elif o == PUSH:
                self.stack.append(self.read_data(b2))
            elif o == POP:
                if not self.stack:
                    raise DecompileError('%s at %d: POP with an empty stack' % (f.fname, k))
                self.write(b2, self.stack.pop(), dest=body, expr_mode=expr_mode)
            elif o in BINOP:
                left = self.read_data(b1)
                right = self.read_data(b0)
                self.write(b2, ('bin', BINOP[o], left, right), dest=body, expr_mode=expr_mode)
            elif o == I2R:
                if not stray_i2r(bc, k):
                    self.write(b2, self.read_data(b2), dest=body, expr_mode=expr_mode)
            elif o == NEG:
                self.write(b2, ('neg', self.read_data(b2)), dest=body, expr_mode=expr_mode)
            elif o == NOT:
                self.write(b2, ('not', self.read_data(b2)), dest=body, expr_mode=expr_mode)
            elif o == CALLN or o == CALLJ:
                fname = bc.fname(a)
                if o == CALLN:
                    n = len(self.ref.native(fname)[0])
                else:
                    n = 0
                    if k + 1 < end_pos and op[k + 1] == POPN:
                        n = b2s[k + 1]
                    expected_len = self.arity.get(fname)
                    if expected_len is None and fname in self.ref.funcs:
                        expected_len = len(self.ref.funcs[fname][0])
                    if expected_len is None or expected_len != n:
                        raise DecompileError('%s at %d: CALLJASS %s with %d arguments, the function has %s'
                                             % (f.fname, k, fname, n, expected_len))
                if len(self.stack) < n:
                    raise DecompileError('%s at %d: %s takes %d arguments, the stack has %d'
                                         % (f.fname, k, fname, n, len(self.stack)))
                arguments = self.stack[len(self.stack) - n:] if n else []
                del self.stack[len(self.stack) - n:]
                self.write(0, ('call', fname, arguments), call_expr=True, dest=body, expr_mode=expr_mode)
                if o == CALLJ and n:
                    k += 1
            elif o == MOVVR:
                e = self.read_data(b2)
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                fname = bc.fname(a)
                if body and body[-1][0] in ('local', 'global') and body[-1][2] == fname and body[-1][4] is None:
                    body[-1] = body[-1][:4] + (e,)
                else:
                    body.append(('set', fname, e))
            elif o == MOVAR:
                v = self.read_data(b1)
                i = self.read_data(b2)
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                body.append(('set_array', bc.fname(a), i, v))
            elif o == MOVRR:
                if b2 != 0 or k + 1 >= end_pos or op[k + 1] != RET:
                    raise DecompileError('%s at %d: MOVRR outside a `return`' % (f.fname, k))
                e = self.read_data(b1)
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                body.append(('return', e))
                k += 1
            elif o == RET:
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                body.append(('return', None))
            elif o == LOCAL or o == GLOBAL or o == CONSTANT:
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                fname = bc.fname(a)
                if o == LOCAL:
                    f.local_vars[fname] = b2
                    body.append(('local', b2, fname, False, None))
                else:
                    body.append(('global', b2, fname, o == CONSTANT, None))
            elif o == JIF or o == JIT:
                p = self.is_andor(k)
                done = False
                if p is not None and any(r != b2 for r in self.pend):
                    if expr_mode:
                        raise NotExpression()
                    cond = self.pend.pop(b2)
                    self.flush(body)
                    self.pend[b2] = cond
                if p is not None:
                    saved = (dict(self.regs), list(self.stack), collections.OrderedDict(self.pend))
                    left = self.read_data(b2)
                    try:
                        self.execute(k + 1, p - 1, body, loop_exit, True)
                        rr = b2s[p + 1]
                        if rr not in self.pend or list(self.pend)[-1] != rr:
                            raise NotExpression()
                        right = self.read_data(rr)
                        self.write(rr, ('bin', 'and' if o == JIF else 'or', left, right), dest=body,
                                   expr_mode=expr_mode)
                        k = p + 3
                        done = True
                    except NotExpression:
                        self.regs, self.stack, self.pend = saved
                if done:
                    continue
                if expr_mode:
                    raise NotExpression()
                c = self.read_data(b2)
                self.flush(body)
                if o == JIT:
                    if a != loop_exit:
                        raise DecompileError('%s at %d: JUMPIFTRUE to L%d outside a loop/and/or' % (f.fname, k, a))
                    body.append(('exitwhen', c))
                else:
                    p = self.label_pos.get(a)
                    if p is None or p <= k or op[p - 1] != JUMP:
                        raise DecompileError('%s at %d: `if` without the JUMP before the label L%d' % (f.fname, k, a))
                    lb = args[p - 1]
                    q = self.label_pos.get(lb)
                    if q is None or q < p:
                        raise DecompileError('%s at %d: `if` without the end label L%d' % (f.fname, k, lb))
                    then_body, else_body = [], []
                    self.execute(k + 1, p - 1, then_body, loop_exit, False)
                    self.flush(then_body)
                    self.execute(p + 1, q, else_body, loop_exit, False)
                    self.flush(else_body)
                    if len(else_body) == 1 and else_body[0][0] == 'if':
                        body.append(('if', [(c, then_body)] + else_body[0][1], else_body[0][2]))
                    else:
                        body.append(('if', [(c, then_body)], else_body or None))
                    k = q + 1
                    continue
            elif o == LABEL:
                if expr_mode:
                    raise NotExpression()
                self.flush(body)
                closings = self.jumps.get(a, [])
                if len(closings) != 1 or closings[0] <= k or op[closings[0] + 1] != LABEL:
                    raise DecompileError('%s at %d: loop L%d without its end' % (f.fname, k, a))
                j = closings[0]
                lb = args[j + 1]
                loop_body = []
                self.execute(k + 1, j, loop_body, lb, False)
                self.flush(loop_body)
                body.append(('loop', loop_body))
                k = j + 2
                continue
            else:
                raise DecompileError('%s at %d: unexpected instruction %s' % (f.fname, k, kkwe.OPS.get(o, o)))
            k += 1


ALLOCATING = (LIT, MOVRV, MOVRCODE, MOVRA, POP)
WITH_LABEL = (LABEL, JIT, JIF, JUMP)


def map_region(bc, ref):
    fs = bc.functions()
    begin = None
    real_one = False
    for k, fname in fs:
        if fname != '<init>':
            real_one = True
        elif real_one:
            begin = k
            break
    if begin is None:
        last_pos = None
        for k, fname in fs:
            if fname in ref.funcs:
                last_pos = k
            elif last_pos is not None and fname != '<init>':
                break
        if last_pos is None:
            raise DecompileError('the Blizzard.j functions are not in the bytecode')
        k = last_pos
        while bc.op[k] != ENDFUNCTION:
            k += 1
        begin = k + 1
    end_pos = bc.n
    while end_pos > 0 and bc.op[end_pos - 1] != 1:
        end_pos -= 1
    map_region.last_start = begin
    return begin, end_pos - 1


def _allocated(bc, segment):
    return [bc.b2[k] for k in range(segment[0], segment[1]) if bc.op[k] in ALLOCATING and bc.b2[k]]


def _breaks(bc, order):
    n, before = 0, None
    for t in order:
        a = _allocated(bc, t)
        if not a:
            continue
        if before is not None and before % 255 + 1 != a[0]:
            n += 1
        before = a[-1]
    return n


def _game_init(bc, ref, segment):
    name_list = [bc.fname(bc.arg[k]) for k in range(segment[0], segment[1]) if bc.op[k] in (GLOBAL, CONSTANT)]
    return bool(name_list) and all(n in ref.globals_block for n in name_list)


def _reversed_functions(bc, ref):
    fs = bc.functions()
    program_end = bc.n - 1 if bc.n and bc.op[bc.n - 1] == ENDPROGRAM else bc.n
    bounds = [(k, fs[i + 1][0] if i + 1 < len(fs) else program_end) for i, (k, _n) in enumerate(fs)]
    cut = len(fs)
    while cut > 0 and fs[cut - 1][1] in ref.funcs:
        cut -= 1
    map_path = bounds[:cut]
    bliz = bounds[cut:]
    appended_funcs = []
    if cut == len(fs):
        b = max((i for i, (_k, n) in enumerate(fs) if n == 'BJDebugMsg'), default=None)
        if b is not None and b + 1 < len(fs):
            a = b
            while a > 0 and fs[a - 1][1] in ref.funcs:
                a -= 1
            if b + 1 - a >= 500:
                map_path, bliz, appended_funcs = bounds[:a], bounds[a:b + 1], bounds[b + 1:]
                cut = a
    map_path = map_path + appended_funcs
    if bc.order == kkwe.JC1_ORDER:
        while map_path and bc.fname(bc.arg[map_path[0][0]]) == '<init>' and _game_init(bc, ref, map_path[0]):
            map_path = map_path[1:]
    if not map_path:
        raise DecompileError('the bytecode has no function of the map (only the Blizzard.j ones)')
    of_globals = [t for t in map_path if t[0] + 1 < t[1] and bc.op[t[0] + 1] in (GLOBAL, CONSTANT)]
    order = of_globals + [t for t in reversed(map_path) if t not in of_globals]
    forward = of_globals + [t for t in map_path if t not in of_globals]
    if cut == len(fs) and _breaks(bc, forward) == 0 and _breaks(bc, order) > 0:
        return forward
    before = next((a[-1] for a in (_allocated(bc, t) for t in bliz) if a), None)
    after_diag = next((a[0] for a in (_allocated(bc, t) for t in order) if a), None)
    if appended_funcs:
        bc.hand_rewritten = True
        return order
    if before is not None and after_diag is not None and before % 255 + 1 != after_diag and of_globals:
        bliz_ini = next((a[0] for a in (_allocated(bc, t) for t in reversed(bliz)) if a), None)
        glob_end = next((a[-1] for a in (_allocated(bc, t) for t in reversed(of_globals)) if a), None)
        rest = next((a[0] for a in (_allocated(bc, t) for t in order if t not in of_globals) if a), None)
        if glob_end is not None and bliz_ini == glob_end % 255 + 1 and (rest is None or before % 255 + 1 == rest):
            after_diag = before % 255 + 1
    if before is not None and after_diag is not None and before % 255 + 1 != after_diag:
        raise DecompileError('the boundary between Blizzard.j and the map does not match: Blizzard.j ends at register '
                             '%d and the map (%s) starts at %d' % (before, bc.fname(bc.arg[order[0][0]]), after_diag))
    return order


BLOCK_ENDS = (LABEL, JIT, JIF, JUMP, RET, 4)


def stray_i2r(bc, k):
    return bc.op[k] == I2R and bc.b2[k] == 0 and k + 1 < bc.n and bc.op[k + 1] in BLOCK_ENDS


def map_functions(bc, ref):
    if bc.order in (kkwe.REVERSE_ORDER, kkwe.JC1_ORDER):
        return _reversed_functions(bc, ref)
    begin, end_pos = map_region(bc, ref)
    segments = []
    k = begin
    while k < end_pos:
        if bc.op[k] != FUNCTION:
            raise DecompileError('instruction %d: expected FUNCTION, got %s' % (k, kkwe.OPS.get(bc.op[k])))
        j = k
        while bc.op[j] != ENDFUNCTION:
            j += 1
        segments.append((k, j + 1))
        k = j + 1
    return segments


def decompile(bc, ref):
    d = Decompiler(bc, ref)
    segments = map_functions(bc, ref)
    if not segments:
        raise DecompileError('the bytecode has no function of the map (only the Blizzard.j ones)')
    globals_block = []
    funcs = []
    for begin, _stop in segments:
        f, _next = d.function(begin)
        if f.of_globals:
            for c in f.body:
                if c[0] != 'global':
                    raise DecompileError('%s of the map with the statement %r' % (f.fname, c[0]))
                globals_block.append((c[1], c[2], c[3], c[4]))
        else:
            funcs.append(f)
    used_entries = []
    visited = set()
    for begin, end_pos in segments:
        for k in range(begin, end_pos):
            if bc.op[k] == CALLN:
                n = bc.fname(bc.arg[k])
                if n not in visited and not ref.from_game(n):
                    visited.add(n)
                    used_entries.append(n)
    return globals_block, funcs, used_entries, (min(t[0] for t in segments), max(t[1] for t in segments))


def is_hook(f):
    c = f.body
    if not c or c[0] != ('call', 'GetTriggeringTrigger', []):
        return False
    if len(c) == 1:
        return True
    return len(c) == 2 and c[1][0] == 'return' and (c[1][1] is None or c[1][1][0] in ('int', 'realbits', 'str', 'bool',
                                                                                     'null'))


def walk_expr(e, visit):
    visit(e)
    k = e[0]
    if k == 'idx':
        walk_expr(e[2], visit)
    elif k == 'call':
        for a in e[2]:
            walk_expr(a, visit)
    elif k in ('neg', 'not'):
        walk_expr(e[1], visit)
    elif k == 'bin':
        walk_expr(e[2], visit)
        walk_expr(e[3], visit)


def walk_cmds(cmds, visit_cmd):
    for c in cmds:
        visit_cmd(c)
        if c[0] == 'if':
            for _cond, body in c[1]:
                walk_cmds(body, visit_cmd)
            if c[2]:
                walk_cmds(c[2], visit_cmd)
        elif c[0] == 'loop':
            walk_cmds(c[1], visit_cmd)


class Inference(object):
    def __init__(self, ref, globals_block, funcs):
        self.ref = ref
        self.funcs = {f.fname: f for f in funcs}
        self.g_code = {n: c for c, n, _k, _e in globals_block}
        self.orig_t = collections.defaultdict(set)
        self.orig_n = collections.defaultdict(set)
        self.dst_t = collections.defaultdict(set)
        self.dst_n = collections.defaultdict(set)
        self.nodes = set()
        for c, n, _k, _e in globals_block:
            if c in (7, 12):
                self.nodes.add(('g', n))
        for f in funcs:
            for c, n in f.params:
                if c == 7:
                    self.nodes.add(('line', f.fname, n))
            for n, c in f.local_vars.items():
                if c in (7, 12):
                    self.nodes.add(('line', f.fname, n))
            if f.ret == 7:
                self.nodes.add(('r', f.fname))
        for n, (params, ret) in ref.inferred.items():
            for i, (t, _pn) in enumerate(params):
                if t == 'handle':
                    self.nodes.add(('line', n, '#%d' % i))
            if ret == 'handle':
                self.nodes.add(('r', n))
        self.flows = []

    def expr_type(self, e, f):
        k = e[0]
        if k in ('var', 'idx'):
            n = e[1]
            if f is not None and ('line', f.fname, n) in self.nodes:
                return ('no', ('line', f.fname, n))
            if f is not None and (n in f.local_vars or n in dict((p[1], p[0]) for p in f.params)):
                return None
            if ('g', n) in self.nodes:
                return ('no', ('g', n))
            if n in self.g_code:
                return None
            if n in self.ref.globals_block:
                t = self.ref.globals_block[n][0]
                return ('t', t) if self.ref.is_handle(t) else None
            return None
        if k == 'call':
            n = e[1]
            if n in self.funcs or n in self.ref.inferred:
                return ('no', ('r', n)) if ('r', n) in self.nodes else None
            t = self.ref.signature(n)[1]
            return ('t', t) if self.ref.is_handle(t) else None
        return None

    def var_target(self, n, f):
        if f is not None and ('line', f.fname, n) in self.nodes:
            return ('no', ('line', f.fname, n))
        if f is not None and (n in f.local_vars or n in dict((p[1], p[0]) for p in f.params)):
            return None
        if ('g', n) in self.nodes:
            return ('no', ('g', n))
        if n in self.g_code:
            return None
        if n in self.ref.globals_block:
            t = self.ref.globals_block[n][0]
            return ('t', t) if self.ref.is_handle(t) else None
        return None

    def flow(self, orig, dst, where):
        if orig is None or dst is None:
            return
        self.flows.append((orig, dst, where))
        if dst[0] == 'no':
            if orig[0] == 'no':
                self.orig_n[dst[1]].add(orig[1])
                self.dst_n[orig[1]].add(dst[1])
            else:
                self.orig_t[dst[1]].add(orig[1])
        elif orig[0] == 'no':
            self.dst_t[orig[1]].add(dst[1])

    def collect(self, globals_block):
        for _c, n, _k, e in globals_block:
            if e is not None:
                self.expr(e, None)
                self.flow(self.expr_type(e, None), self.var_target(n, None), 'global ' + n)
        for f in self.funcs.values():
            def visit(c, f=f):
                k = c[0]
                if k == 'local' and c[4] is not None:
                    self.expr(c[4], f)
                    self.flow(self.expr_type(c[4], f), self.var_target(c[2], f), f.fname)
                elif k == 'set':
                    self.expr(c[2], f)
                    self.flow(self.expr_type(c[2], f), self.var_target(c[1], f), f.fname)
                elif k == 'set_array':
                    self.expr(c[2], f)
                    self.expr(c[3], f)
                    self.flow(self.expr_type(c[3], f), self.var_target(c[1], f), f.fname)
                elif k == 'call':
                    self.expr(('call', c[1], c[2]), f)
                elif k == 'if':
                    for cond, _body in c[1]:
                        self.expr(cond, f)
                elif k == 'exitwhen':
                    self.expr(c[1], f)
                elif k == 'return' and c[1] is not None:
                    self.expr(c[1], f)
                    if ('r', f.fname) in self.nodes:
                        self.flow(self.expr_type(c[1], f), ('no', ('r', f.fname)), f.fname)
            walk_cmds(f.body, visit)

    def pin_hook_types(self, funcs):
        for f in funcs:
            if not is_hook(f) or f.fname not in self.ref.extra:
                continue
            params, ret = self.ref.extra[f.fname]
            if len(params) != len(f.params):
                continue
            for (c, pn), (t, _n) in zip(f.params, params):
                no = ('line', f.fname, pn)
                if c == 7 and no in self.nodes and self.ref.is_handle(t):
                    self.flow(('t', t), ('no', no), 'hook %s' % f.fname)
                    self.flow(('no', no), ('t', t), 'hook %s' % f.fname)
            if ('r', f.fname) in self.nodes and self.ref.is_handle(ret):
                self.flow(('t', ret), ('no', ('r', f.fname)), 'hook %s' % f.fname)
                self.flow(('no', ('r', f.fname)), ('t', ret), 'hook %s' % f.fname)

    def expr(self, e, f):
        def visit(x):
            if x[0] == 'call':
                n = x[1]
                if n in self.funcs:
                    g = self.funcs[n]
                    for (c, pn), a in zip(g.params, x[2]):
                        if c == 7:
                            self.flow(self.expr_type(a, f), ('no', ('line', n, pn)), 'arg %s' % n)
                elif n in self.ref.inferred:
                    for i, a in enumerate(x[2]):
                        if ('line', n, '#%d' % i) in self.nodes:
                            self.flow(self.expr_type(a, f), ('no', ('line', n, '#%d' % i)), 'arg %s' % n)
                else:
                    params = self.ref.signature(n)[0]
                    for (t, _pn), a in zip(params, x[2]):
                        if self.ref.is_handle(t):
                            self.flow(self.expr_type(a, f), ('t', t), 'arg %s' % n)
        walk_expr(e, visit)

    def resolve(self):
        ref = self.ref
        kind = {}
        while True:
            changed = True
            while changed:
                changed = False
                for no in self.nodes:
                    t = kind.get(no)
                    for x in self.orig_t.get(no, ()):
                        t = ref.lub(t, x)
                    for o in self.orig_n.get(no, ()):
                        if o in kind:
                            t = ref.lub(t, kind[o])
                    if t is not None and t != kind.get(no):
                        kind[no] = t
                        changed = True
            cand = {}
            without_type = sorted((no for no in self.nodes if no not in kind), key=repr)
            for no in without_type:
                t = None
                for x in sorted(self.dst_t.get(no, ())):
                    t = x if t is None else (ref.glb(t, x) or t)
                if t is not None:
                    cand[no] = t
            changed = True
            while changed:
                changed = False
                for no in without_type:
                    t = cand.get(no)
                    for d in sorted(self.dst_n.get(no, ()), key=repr):
                        td = kind.get(d) or cand.get(d)
                        if td is not None:
                            t = td if t is None else (ref.glb(t, td) or t)
                    if t is not None and t != cand.get(no):
                        cand[no] = t
                        changed = True
            new_ones = 0
            for no in without_type:
                if no in cand:
                    kind[no] = cand[no]
                    new_ones += 1
            if not new_ones:
                break
        for no in self.nodes:
            kind.setdefault(no, 'handle')
        self.kind = kind
        bad_ones = []
        for orig, dst, where in self.flows:
            a = kind[orig[1]] if orig[0] == 'no' else orig[1]
            b = kind[dst[1]] if dst[0] == 'no' else dst[1]
            if not ref.sub(a, b):
                bad_ones.append((where, orig, dst, a, b))
        self.bad_ones = bad_ones
        return kind


def real_text(bits):
    v = struct.unpack('<f', struct.pack('<i', bits))[0]
    if KC.CLASSIC_REALS:
        from doctor.script import classic_real
        t = classic_real.text_for(bits)
        if t:
            return t
        for d in range(1, classic_real.SAFE_DIGITS + 1):
            s = '%.*f' % (d, v)
            if KC.f32_bits(s) == bits:
                return s
        s = '%.*f' % (classic_real.SAFE_DIGITS, v)
        if abs(float(s) - v) > abs(v) * 1e-3 or KC.CLASSIC_APPROX_REALS.get(s, bits) != bits:
            raise DecompileError('real without a text the classic game reads back: %08x' % (bits & 0xFFFFFFFF))
        KC.CLASSIC_APPROX_REALS[s] = bits
        if v < 0 and s.startswith('-'):
            KC.CLASSIC_APPROX_REALS[s[1:]] = bits ^ -0x80000000
        return s
    for d in range(1, 80):
        s = '%.*f' % (d, v)
        if KC.f32_bits(s) == bits:
            return s
    raise DecompileError('real without a text: %08x' % (bits & 0xFFFFFFFF))


def int_text(v):
    b = struct.pack('>I', v & 0xFFFFFFFF)
    if v >= 0x01000000 and all(48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122 for c in b):
        return "'%s'" % b.decode('ascii')
    if v < 0 or v >= 0x10000000:
        return '0x%08X' % (v & 0xFFFFFFFF)
    return str(v)


def str_text(s):
    out = []
    for ch in s:
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        else:
            out.append(ch)
    return '"' + ''.join(out) + '"'


LEVEL = {'and': 1, 'or': 1, '==': 2, '!=': 2, '<': 2, '>': 2, '<=': 2, '>=': 2, '+': 3, '-': 3, '*': 4, '/': 4}


def expr_text(e):
    k = e[0]
    if k == 'int':
        return int_text(e[1])
    if k == 'realbits':
        return real_text(e[1])
    if k == 'str':
        return str_text(e[1])
    if k == 'bool':
        return 'true' if e[1] else 'false'
    if k == 'null':
        return 'null'
    if k == 'var':
        return e[1]
    if k == 'idx':
        return '%s[%s]' % (e[1], expr_text(e[2]))
    if k == 'call':
        return '%s(%s)' % (e[1], ', '.join(expr_text(a) for a in e[2]))
    if k == 'code':
        return 'function ' + e[1]
    if k == 'neg':
        x = e[1]
        return '-' + (('(%s)' % expr_text(x)) if x[0] in ('bin', 'neg', 'not') else expr_text(x))
    if k == 'not':
        x = e[1]
        return 'not ' + (('(%s)' % expr_text(x)) if x[0] in ('bin', 'neg', 'not') else expr_text(x))
    if k == 'bin':
        op, left, right = e[1], e[2], e[3]
        n = LEVEL[op]
        te, td = expr_text(left), expr_text(right)
        if left[0] == 'bin':
            ne = LEVEL[left[1]]
            if ne < n or (n == 1 and ne == 1) or (n == 2 and ne == 2):
                te = '(%s)' % te
        elif left[0] == 'not' or (left[0] == 'neg' and left[1][0] in ('bin', 'neg', 'not')):
            te = '(%s)' % te
        if right[0] == 'bin':
            nd = LEVEL[right[1]]
            if nd < n or (nd == n and not (n == 1 and right[1] == op)):
                td = '(%s)' % td
        elif right[0] == 'neg' or (right[0] == 'not' and n != 1):
            td = '(%s)' % td
        return '%s %s %s' % (te, op, td)
    raise DecompileError('expression %r' % (e,))


class Printer(object):
    def __init__(self, ref, inference):
        self.ref = ref
        self.inf = inference

    def type_name(self, code_part, no):
        base = code_part - 5 if code_part >= 9 else code_part
        if base == 7:
            t = self.inf.kind.get(no, 'handle') if no else 'handle'
        else:
            t = BASIC[base]
        return t

    def statements(self, cmds, f, evidence, line_list):
        pad = '    ' * evidence
        for c in cmds:
            k = c[0]
            if k == 'local':
                code_part, n, _v, e = c[1], c[2], c[3], c[4]
                t = self.type_name(code_part, ('line', f.fname, n))
                if code_part >= 9:
                    line_list.append('%slocal %s array %s' % (pad, t, n))
                elif e is not None:
                    line_list.append('%slocal %s %s = %s' % (pad, t, n, expr_text(e)))
                else:
                    line_list.append('%slocal %s %s' % (pad, t, n))
            elif k == 'set':
                line_list.append('%sset %s = %s' % (pad, c[1], expr_text(c[2])))
            elif k == 'set_array':
                line_list.append('%sset %s[%s] = %s' % (pad, c[1], expr_text(c[2]), expr_text(c[3])))
            elif k == 'call':
                line_list.append('%scall %s(%s)' % (pad, c[1], ', '.join(expr_text(a) for a in c[2])))
            elif k == 'return':
                e = c[1]
                if e is not None and f.ret == 5 and e[0] == 'int':
                    e = ('realbits', struct.unpack('<i', struct.pack('<f', float(e[1])))[0])
                line_list.append('%sreturn%s' % (pad, (' ' + expr_text(e)) if e is not None else ''))
            elif k == 'exitwhen':
                line_list.append('%sexitwhen %s' % (pad, expr_text(c[1])))
            elif k == 'loop':
                line_list.append('%sloop' % pad)
                self.statements(c[1], f, evidence + 1, line_list)
                line_list.append('%sendloop' % pad)
            elif k == 'if':
                for i, (cond, body) in enumerate(c[1]):
                    line_list.append('%s%s %s then' % (pad, 'if' if i == 0 else 'elseif', expr_text(cond)))
                    self.statements(body, f, evidence + 1, line_list)
                if c[2]:
                    line_list.append('%selse' % pad)
                    self.statements(c[2], f, evidence + 1, line_list)
                line_list.append('%sendif' % pad)
            else:
                raise DecompileError('statement %r' % (k,))

    def signature(self, f):
        if f.params:
            ps = ', '.join('%s %s' % (self.type_name(c, ('line', f.fname, pn)), pn) for c, pn in f.params)
        else:
            ps = 'nothing'
        ret = self.type_name(f.ret, ('r', f.fname)) if f.ret else 'nothing'
        return '%s takes %s returns %s' % (f.fname, ps, ret)

    def program(self, globals_block, funcs, natives, header_text, hooks=(), outside=()):
        funcs = [f for f in funcs if f.fname not in outside] if outside else funcs
        header = list(header_text)
        line_list = []
        line_list.append('globals')
        for code_part, n, const, e in globals_block:
            t = self.type_name(code_part, ('g', n))
            if code_part >= 9:
                line_list.append('    %s array %s' % (t, n))
            elif e is not None:
                line_list.append('    %s%s %s = %s' % ('constant ' if const else '', t, n, expr_text(e)))
            else:
                line_list.append('    %s %s' % (t, n))
        line_list.append('endglobals')
        line_list.append('')
        for n in natives:
            line_list.append(self.ref.extra_text[n])
        hooks = set(hooks)
        for f in funcs:
            if f.fname in hooks:
                line_list.append('native ' + self.signature(f))
        line_list.append('')
        for f in funcs:
            if f.fname in hooks:
                continue
            line_list.append('function ' + self.signature(f))
            self.statements(f.body, f, 1, line_list)
            line_list.append('endfunction')
            line_list.append('')
        body = '\n'.join(line_list)
        types = self.ref.type_lines(body)
        return '\n'.join(header + types + ([''] if types else []) + [body])


def proof(bc, common, blizzard, map_text, maximum=5):
    c = KC.Compiler()
    for body_text in (common, blizzard, map_text):
        c.file_name(KC.analyze(body_text))
    c.end_pos()
    real_blocks = []
    where = [k for k in range(bc.n) if not stray_i2r(bc, k)]
    identical, diffs = KC.compare(bc, c.ins, maximum=maximum, real_blocks=real_blocks, where=where)
    begin = map_region.last_start
    return (
        len(c.ins),
        identical,
        diffs,
        [r for r in real_blocks if r[0] < begin],
        [r for r in real_blocks if r[0] >= begin],
        c,
    )


PURE_NATIVES = frozenset((
    'Player', 'GetTriggerPlayer', 'GetOwningPlayer', 'GetLocalPlayer', 'GetEnumPlayer', 'GetFilterPlayer',
    'ConvertedPlayer', 'GetConvertedPlayerId', 'GetPlayerId', 'GetHandleId', 'GetTriggeringTrigger', 'GetExpiredTimer',
    'GetTriggerUnit', 'GetEnumUnit', 'GetFilterUnit', 'GetPlayerName', 'I2S', 'S2I', 'R2S', 'R2I', 'I2R', 'S2R',
    'StringHash', 'LoadInteger', 'LoadReal', 'LoadStr', 'LoadBoolean', 'LoadPlayerHandle', 'LoadUnitHandle',
    'GetUnitTypeId', 'GetItemTypeId', 'GetPlayerController', 'GetPlayerSlotState', 'StringLength', 'SubString',
    'GetUnitUserData', 'GetItemUserData', 'StringHashBJ'))
_WRITES = frozenset((LIT, MOVRV, MOVRCODE, MOVRA, I2R, NEG, NOT, POP, 24, 25, 36)) | frozenset(BINOP)


def _dropped_arguments(bc, ref, p):
    return _dead_code(bc, ref, p - 2, bc.b2[p])


def _dead_code(bc, ref, j, need_stack):
    need_regs, take = set(), []
    if bc.op[j] in _WRITES and bc.b2[j] != 0:
        need_regs.add(bc.b2[j])
    elif bc.op[j] == CALLN or (bc.op[j] == POPN and j >= 1 and bc.op[j - 1] == CALLJ):
        need_regs.add(0)
    while need_stack or need_regs:
        if j < 0:
            return None, 'ran out of code'
        o, b0, b1, b2 = bc.op[j], bc.b0[j], bc.b1[j], bc.b2[j]
        if o == PUSH and need_stack:
            need_stack -= 1
            need_regs.add(b2)
        elif o in (LIT, MOVRV, MOVRCODE) and b2 in need_regs:
            need_regs.discard(b2)
        elif o == MOVRA and b2 in need_regs:
            need_regs.discard(b2)
            need_regs.add(b1)
        elif (o in BINOP or o in (24, 25, 36)) and b2 in need_regs:
            need_regs.discard(b2)
            need_regs.update((b0, b1))
        elif o in (I2R, NEG, NOT) and b2 in need_regs:
            pass
        elif o == POP and b2 in need_regs:
            need_regs.discard(b2)
            need_stack += 1
        elif o == CALLN and 0 in need_regs:
            fname = bc.fname(bc.arg[j])
            if fname not in PURE_NATIVES:
                return None, 'an argument calls %s' % fname
            need_regs.discard(0)
            need_stack += len(ref.native(fname)[0])
        elif o == POPN and 0 in need_regs and j >= 1 and bc.op[j - 1] == CALLJ:
            fname = bc.fname(bc.arg[j - 1])
            if fname not in PURE_NATIVES:
                return None, 'an argument calls %s' % fname
            need_regs.discard(0)
            need_stack += bc.b2[j]
            take.extend((j, j - 1))
            j -= 2
            continue
        elif o == POPN and 0 in need_regs and j >= 1 and bc.op[j - 1] == LIT and bc.b2[j - 1] == 0:
            need_regs.discard(0)
            need_stack += bc.b2[j]
            take.extend((j, j - 1))
            j -= 2
            if j >= 0 and bc.op[j] == LIT and bc.b2[j] != 0 and bc.b2[j] not in need_regs:
                take.append(j)
                j -= 1
            continue
        else:
            return None, '%s inside the dropped arguments' % kkwe.OPS.get(o, o)
        take.append(j)
        j -= 1
    return take, None


def _result_unused(bc, k):
    j = k + 1
    while j < bc.n:
        o, b0, b1, b2 = bc.op[j], bc.b0[j], bc.b1[j], bc.b2[j]
        if (o == LIT and b2 == 0) or o in (CALLN, CALLJ):
            return True
        if o in (LIT, MOVRV, MOVRCODE) and b2 != 0:
            pass
        elif o in (PUSH, POP) and b2 != 0:
            pass
        elif o == MOVRA and b2 != 0 and b1 != 0:
            pass
        elif (o in BINOP or o in (24, 25, 36)) and 0 not in (b0, b1, b2):
            pass
        else:
            return False
        j += 1
    return False


def strip_constant_calls(bc, ref):
    drop, found, skipped = set(), collections.Counter(), []
    fstart, fname = 0, None
    for k in range(bc.n):
        o = bc.op[k]
        if o == FUNCTION:
            fstart, fname = k, bc.fname(bc.arg[k])
        if o != POPN or k < 1 or bc.op[k - 1] == CALLJ:
            continue
        if bc.op[k - 1] != LIT or bc.b2[k - 1] != 0:
            skipped.append((fname, k, 'POPN not after a constant into the result register'))
            continue
        take, why = _dropped_arguments(bc, ref, k)
        if take is None or (take and min(take) <= fstart):
            skipped.append((fname, k, why or 'reaches the function header'))
            continue
        drop.update(take)
        drop.add(k)
        if _result_unused(bc, k):
            drop.add(k - 1)
        found[fname] += 1
    fname = None
    for k in range(bc.n - 1):
        if bc.op[k] == FUNCTION:
            fname = bc.fname(bc.arg[k])
        if bc.op[k] == LIT and bc.b2[k] == 0 and bc.op[k + 1] in (MOVVR, MOVAR, PUSH):
            found[fname] += 1
    comparisons = collections.Counter()
    fname = None
    for k in range(2, bc.n):
        if bc.op[k] == FUNCTION:
            fname = bc.fname(bc.arg[k])
        if bc.op[k] == LIT and bc.op[k - 1] == POP and bc.b2[k] == bc.b2[k - 1] and bc.b2[k] != 0:
            take, why = _dead_code(bc, ref, k - 2, 1)
            if take is None or k - 1 in drop or any(x in drop for x in take):
                skipped.append((fname, k, why or 'overlaps another patched site'))
                continue
            drop.update(take)
            drop.add(k - 1)
            comparisons[fname] += 1
    targets = collections.Counter(bc.arg[k] for k in range(bc.n) if bc.op[k] in (JIT, JIF, JUMP))
    conditions = collections.Counter()
    fname = None
    for k in range(1, bc.n - 1):
        if bc.op[k] == FUNCTION:
            fname = bc.fname(bc.arg[k])
        if (bc.op[k] == LABEL and targets[bc.arg[k]] == 0 and bc.op[k - 1] == JUMP and bc.op[k + 1] == LABEL
                and bc.arg[k + 1] == bc.arg[k - 1] and targets[bc.arg[k + 1]] == 1):
            drop.update((k - 1, k, k + 1))
            conditions[fname] += 1
    if drop:
        keep = [k for k in range(bc.n) if k not in drop]
        bc.b0 = bytes(bytearray(bc.b0[k] for k in keep))
        bc.b1 = bytes(bytearray(bc.b1[k] for k in keep))
        bc.b2 = bytes(bytearray(bc.b2[k] for k in keep))
        bc.op = bytes(bytearray(bc.op[k] for k in keep))
        bc.arg = array.array('i', (bc.arg[k] for k in keep))
        bc.n = len(keep)
    if found:
        b1, arg, fname = bytearray(bc.b1), bc.arg, None
        for k in range(bc.n - 1):
            if bc.op[k] == FUNCTION:
                fname = bc.fname(bc.arg[k])
            if (fname in found and bc.op[k] == LIT and bc.b2[k] == 0 and b1[k] == 4 and bc.op[k + 1] in (JIT, JIF)
                    and bc.b2[k + 1] == 0):
                b1[k] = 8
                arg[k] = 1 if arg[k] else 0
        bc.b1 = bytes(b1)
    bc.constant_calls = dict(found)
    bc.removed_conditions = dict(conditions)
    bc.constant_comparisons = dict(comparisons)
    return dict(found), skipped


def grafts_of(bc, segments):
    out, prev_reg = [], None
    for begin, end_pos in segments:
        if bc.op[begin] != FUNCTION:
            continue
        regs = [bc.b2[k] for k in range(begin, end_pos) if bc.op[k] in ALLOCATING and bc.b2[k]]
        if regs and regs[0] == 1 and prev_reg not in (None, 255):
            out.append(bc.fname(bc.arg[begin]))
        elif regs:
            prev_reg = regs[-1]
    patched = set()
    for kind in ('constant_calls', 'removed_conditions', 'constant_comparisons', 'structured'):
        patched |= set(getattr(bc, kind, None) or ())
    if patched:
        out += [bc.fname(bc.arg[b]) for b, _e in segments
                if bc.op[b] == FUNCTION and bc.fname(bc.arg[b]) in patched and bc.fname(bc.arg[b]) not in out]
    return out


def resume_at(bc, segments, fname):
    after_diag = False
    reg = rot = None
    for begin, end_pos in segments:
        if bc.op[begin] == FUNCTION and bc.fname(bc.arg[begin]) == fname:
            after_diag = True
            continue
        if not after_diag or bc.op[begin] == FUNCTION and bc.fname(bc.arg[begin]) in ():
            continue
        if reg is None:
            reg = next((bc.b2[k] for k in range(begin, end_pos) if bc.op[k] in ALLOCATING and bc.b2[k]), None)
        if rot is None:
            labels = [bc.arg[k] for k in range(begin, end_pos) if bc.op[k] in WITH_LABEL]
            rot = min(labels) if labels else None
        if reg is not None and rot is not None:
            break
    if reg is None or rot is None:
        return None
    return reg - 1, rot - 1


CLOSES_STATEMENT = (MOVVR, MOVAR, RET, LABEL, JIT, JIF, JUMP)


def statements_of(item_entries):
    clusters, current, rot = [], [], {}
    for _b0, b1, b2, op, arg in item_entries:
        if op in (PUSH, POP):
            continue
        if op in (LABEL, JIT, JIF, JUMP):
            arg = rot.setdefault(arg, len(rot))
        if op == LIT:
            tok = (op, b1, arg)
        elif op in (FUNCTION, LOCAL, GLOBAL, CONSTANT, FUNCARG):
            tok = (op, b2, arg)
        else:
            tok = (op, arg)
        current.append(repr(tok))
        if op in CLOSES_STATEMENT:
            clusters.append(sorted(current))
            current = []
    if current:
        clusters.append(sorted(current))
    return clusters


def _segmentos(seq, is_function, name_of):
    out = [(None, [])]
    for x in seq:
        if is_function(x):
            out.append((name_of(x), []))
        out[-1][1].append(x)
    return out


def prove_map(bc, ref, common, blizzard, map_text, maximum=5):
    segments = map_functions(bc, ref)
    where = [k for begin, end_pos in segments for k in range(begin, end_pos) if not stray_i2r(bc, k)]
    grafts = grafts_of(bc, segments)
    c = KC.Compiler()
    c.isolate = dict((n, resume_at(bc, segments, n)) for n in grafts)
    if _hand_rewritten(bc):
        for begin, end_pos in segments:
            fname = bc.fname(bc.arg[begin])
            if bc.op[begin] != FUNCTION or fname in c.isolate:
                continue
            regs = [bc.b2[k] for k in range(begin, end_pos) if bc.op[k] in ALLOCATING and bc.b2[k]]
            labels = [bc.arg[k] for k in range(begin, end_pos) if bc.op[k] in WITH_LABEL]
            c.begin_function[fname] = (regs[0] - 1 if regs else None, min(labels) - 1 if labels else None)
    else:
        c.line_breaks = counter_breaks(bc, segments, c.isolate)
        for fname, r0, l0 in c.line_breaks:
            c.begin_function.setdefault(fname, (r0, l0))
    for body_text in (common, blizzard):
        c.declare_all(KC.analyze(body_text))
    reg = next((bc.b2[k] for k in where if bc.op[k] in ALLOCATING and bc.b2[k]), None)
    rot = next((bc.arg[k] for k in where if bc.op[k] in WITH_LABEL), None)
    c.reg = reg - 1 if reg else 0
    c.rot = rot - 1 if rot else 0
    if segments and segments[0][0] + 1 < segments[0][1] and bc.op[segments[0][0] + 1] in (GLOBAL, CONSTANT):
        c.init_name = bc.fname(bc.arg[segments[0][0]])
        rest = [k for begin, end_pos in segments[1:] for k in range(begin, end_pos) if not stray_i2r(bc, k)]
        reg2 = next((bc.b2[k] for k in rest if bc.op[k] in ALLOCATING and bc.b2[k]), None)
        label2 = next((bc.arg[k] for k in rest if bc.op[k] in WITH_LABEL), None)
        init_end = [k for k in range(segments[0][0], segments[0][1])]
        reg1 = [bc.b2[k] for k in init_end if bc.op[k] in ALLOCATING and bc.b2[k]]
        label1 = [bc.arg[k] for k in init_end if bc.op[k] in WITH_LABEL]
        if reg2 is not None and reg1 and reg1[-1] % 255 + 1 != reg2:
            c.after_init = (
                reg2 - 1,
                (label2 - 1) if label2 is not None and label1 and label1[-1] + 1 != label2 else None,
            )
    c.file_name([it for it in KC.analyze(map_text) if it[0] != 'type'])
    ins, only_problems = c.ins, where
    structure = []
    if grafts:
        outside = set(grafts)
        orig = _segmentos(where, lambda k: bc.op[k] == FUNCTION, lambda k: bc.fname(bc.arg[k]))
        mine = _segmentos(c.ins, lambda x: x[3] == FUNCTION, lambda x: str(x[4]))
        my_parts = dict((n, item_entries) for n, item_entries in mine if n in outside)
        for n, ks in orig:
            if n in outside:
                a = [(bc.b0[k], bc.b1[k], bc.b2[k], bc.op[k], KC.arg_of(bc, k)) for k in ks]
                if n not in my_parts or statements_of(a) != statements_of(my_parts[n]):
                    structure.append((ks[0], 'graft', n))
        only_problems = [k for n, ks in orig if n not in outside for k in ks]
        ins = [x for n, item_entries in mine if n not in outside for x in item_entries]
    if _hand_rewritten(bc):
        mine = dict(_segmentos(ins, lambda x: x[3] == FUNCTION, lambda x: str(x[4])))
        orig = _segmentos(only_problems, lambda k: bc.op[k] == FUNCTION, lambda k: bc.fname(bc.arg[k]))
        if len(mine) == len(orig) and all(n in mine for n, _ks in orig):
            ins = [x for n, _ks in orig for x in mine[n]]
        ins = _original_labels(bc, ins, only_problems)
    ins = fold_negatives(bc, ins, only_problems)
    ins, c.register_stall = fold_register_stall(bc, ins, only_problems)
    real_blocks = []
    identical, diffs = KC.compare(bc, ins, maximum=maximum, real_blocks=real_blocks, where=only_problems)
    return len(ins), len(only_problems), identical, structure + diffs, real_blocks, c, grafts


def fold_negatives(bc, ins, only_problems):
    out, j, i = [], 0, 0
    n = len(ins)
    while i < n:
        x = ins[i]
        if (i + 1 < n and j < len(only_problems) and x[3] == 12 and x[1] == 5 and isinstance(x[4], int)
                and ins[i + 1][3] == 37 and ins[i + 1][2] == x[2]):
            k = only_problems[j]
            if (bc.op[k] == 12 and bc.b1[k] == 5 and bc.b2[k] == x[2] and bc.arg[k] < 0
                    and bc.arg[k] == x[4] ^ -0x80000000):
                out.append((x[0], x[1], x[2], 12, bc.arg[k]))
                i += 2
                j += 1
                continue
        out.append(x)
        i += 1
        j += 1
    return out


_REGS = {12: ((2, 0, 1),), 13: ((1, 1, 0), (2, 0, 1)), 14: ((2, 0, 1),), 15: ((2, 0, 1),),
         16: ((1, 1, 0), (2, 0, 1)), 17: ((2, 1, 0),), 18: ((1, 1, 0), (2, 1, 0)), 19: ((2, 1, 0),),
         20: ((2, 0, 1),), 23: ((2, 1, 1),), 37: ((2, 1, 1),), 38: ((2, 1, 1),), 41: ((2, 1, 0),), 42: ((2, 1, 0),)}
for _op in range(24, 37):
    _REGS[_op] = ((0, 1, 0), (1, 1, 0), (2, 0, 1))


def _next_register(r):
    return r % 255 + 1


def counter_breaks(bc, segments, isolate=()):
    out = []
    last_register = last_label = None
    for begin, end_pos in segments:
        fname = bc.fname(bc.arg[begin])
        if bc.op[begin] == FUNCTION and fname in isolate:
            continue
        regs = [bc.b2[k] for k in range(begin, end_pos) if bc.op[k] in ALLOCATING and bc.b2[k] and not stray_i2r(bc, k)]
        labels = [bc.arg[k] for k in range(begin, end_pos) if bc.op[k] in WITH_LABEL]
        if bc.op[begin] == FUNCTION:
            r0 = (
                regs[0] - 1 if regs and last_register is not None and regs[0] != _next_register(last_register) else None
            )
            l0 = min(labels) - 1 if labels and last_label is not None and min(labels) != last_label + 1 else None
            if r0 is not None or l0 is not None:
                out.append((fname, r0, l0))
        if regs:
            last_register = regs[-1]
        if labels:
            last_label = max(labels)
    return out


def fold_register_stall(bc, ins, only_problems):
    n = min(len(ins), len(only_problems))
    j = None
    for i in range(n):
        x, k = ins[i], only_problems[i]
        if x[3] != bc.op[k] or x[3] not in _REGS:
            continue
        orig = (bc.b0[k], bc.b1[k], bc.b2[k])
        if any(x[c] != orig[c] for c, _l, _e in _REGS[x[3]]):
            j = i
            break
    if j is None:
        return ins, None
    k = only_problems[j]
    m = bc.b2[k]
    if bc.op[k] not in ALLOCATING or not m:
        return ins, None
    before = None
    for i in range(j - 1, -1, -1):
        if bc.op[only_problems[i]] == FUNCTION:
            break
        if bc.op[only_problems[i]] in ALLOCATING and bc.b2[only_problems[i]]:
            before = bc.b2[only_problems[i]]
            break
    if before == m and ins[j][2] == _next_register(m):
        forma, delta, until = 'stall', 1, len(ins)
    elif before is not None and m != _next_register(before) and ins[j][2] == _next_register(before):
        forma, delta = 'jump', (ins[j][2] - m) % 255
        until = next((i for i in range(j + 1, len(ins)) if ins[i][3] == FUNCTION), len(ins))
    else:
        return ins, None

    def shift_register(r):
        return (r - 1 + delta) % 255 + 1
    out = list(ins[:j])
    swapped = 0
    for i in range(j, len(ins)):
        x = ins[i]
        if i >= until or i >= len(only_problems) or x[3] != bc.op[only_problems[i]] or x[3] not in _REGS:
            out.append(x)
            continue
        kk = only_problems[i]
        orig = (bc.b0[kk], bc.b1[kk], bc.b2[kk])
        new = list(x)
        for c, _l, _e in _REGS[x[3]]:
            if (orig[c] == 0 and x[c] != 0) or (orig[c] != 0 and x[c] != shift_register(orig[c])):
                return ins, None
            new[c] = orig[c]
        new = tuple(new)
        swapped += new != x
        out.append(new)
    labels_before = set()
    for kk in range(k - 1, -1, -1):
        if bc.op[kk] == FUNCTION:
            break
        if bc.op[kk] == LABEL:
            labels_before.add(bc.arg[kk])
    written = set()
    for kk in range(k, bc.n):
        op = bc.op[kk]
        if op in (FUNCTION, ENDFUNCTION):
            break
        if op in (JIT, JIF, JUMP) and bc.arg[kk] in labels_before:
            return ins, None
        fields = (bc.b0[kk], bc.b1[kk], bc.b2[kk])
        for c, read_value, _e in _REGS.get(op, ()):
            if read_value and fields[c] and fields[c] not in written:
                return ins, None
        for c, _l, writes_reg in _REGS.get(op, ()):
            if writes_reg and fields[c]:
                written.add(fields[c])
    return out, {'instruction': k, 'function': KC.function_of(bc, k), 'kv_record': 'r%02x' % m, 'swapped': swapped,
                 'forma': forma}


def _readable_difference(bc, d):
    if len(d) != 3 or not isinstance(d[1], tuple) or not isinstance(d[2], tuple) or len(d[2]) != 5:
        return ''
    try:
        orig = bc.render(d[0])
    except (IndexError, KeyError, ValueError, struct.error):
        orig = '%r' % (d[1],)
    b0, b1, b2, op, arg = d[2]
    if isinstance(arg, tuple) and len(arg) == 2 and arg[0] == 's':
        arg = repr(arg[1])
    if op == 12:
        if b1 == 5 and isinstance(arg, int):
            arg = repr(struct.unpack('<f', struct.pack('<i', arg))[0])
        mine = '%s r%02x <- %s %s' % (kkwe.OPS.get(op), b2, kkwe.TYPES.get(b1, b1), arg)
    else:
        mine = '%s %02x %02x %02x %s' % (kkwe.OPS.get(op, '?%02x' % op), b0, b1, b2, arg)
    return '; the map has `%s`, the restored text gives `%s`' % (
        ' '.join(orig.split())[:120],
        ' '.join(mine.split())[:120],
    )


def _original_labels(bc, ins, only_problems):
    out = list(ins)
    m, inv = {}, {}
    for i in range(min(len(out), len(only_problems))):
        x = out[i]
        if x[3] == FUNCTION:
            m, inv = {}, {}
        if x[3] not in WITH_LABEL or bc.op[only_problems[i]] != x[3]:
            continue
        a, b = x[4], bc.arg[only_problems[i]]
        if m.get(a, b) != b or inv.get(b, a) != a:
            continue
        m[a], inv[b] = b, a
        out[i] = x[:4] + (b,)
    return out


def _hand_rewritten(bc):
    return bool(getattr(bc, 'structured', None) or getattr(bc, 'hand_rewritten', False))


_JASS_ID = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')


def rename_invalid_names(bc):
    name_list = getattr(bc, 'name_list', None)
    if name_list is None:
        return {}
    used_names, declared = set(), set()
    for k in range(bc.n):
        o = bc.op[k]
        if o in kkwe.WITH_NAME:
            used_names.add(bc.arg[k])
            if o in (FUNCTION, GLOBAL, CONSTANT):
                declared.add(bc.arg[k])
    bad_ones = sorted(
        i
        for i in used_names
        if 1 <= i <= len(name_list)
        and not (_JASS_ID.match(name_list[i - 1]) and name_list[i - 1] not in KC.KEYWORDS)
        and not re.match(r'<\w+>\Z', name_list[i - 1])
    )
    if not bad_ones:
        return {}
    in_string = set(bc.arg[k] for k in range(bc.n) if bc.op[k] == 12 and bc.b1[k] == 6 and bc.arg[k])
    for i in bad_ones:
        if i in declared and i in in_string:
            raise DecompileError('the name %r of a function or global is not a JASS identifier and a string of the '
                                 'script cites it' % name_list[i - 1][:60])
    existing_ones = set(name_list)
    new, replacements = {}, {}
    for i in bad_ones:
        n = 'devo_nome_%d' % i
        while n in existing_ones:
            n += '_'
        existing_ones.add(n)
        name_list.append(n)
        new[i] = len(name_list)
        replacements[name_list[i - 1]] = n
    for k in range(bc.n):
        if bc.op[k] in kkwe.WITH_NAME and bc.arg[k] in new:
            bc.arg[k] = new[bc.arg[k]]
    return replacements


def declaration_order(funcs):
    import heapq
    name_list = dict((f.fname, i) for i, f in enumerate(funcs))
    deps = []
    for f in funcs:
        called, codes, _t = cited([], [f])
        deps.append(set(name_list[n] for n in called | codes if n in name_list and n != f.fname))
    who = collections.defaultdict(list)
    missing = [len(d) for d in deps]
    for i, d in enumerate(deps):
        for j in d:
            who[j].append(i)
    work_queue = [i for i, n in enumerate(missing) if not n]
    heapq.heapify(work_queue)
    out, done = [], set()
    while work_queue:
        i = heapq.heappop(work_queue)
        out.append(i)
        done.add(i)
        for j in who[i]:
            missing[j] -= 1
            if not missing[j]:
                heapq.heappush(work_queue, j)
    out += [i for i in range(len(funcs)) if i not in done]
    return [funcs[i] for i in out]


def cited(globals_block, funcs):
    called, codes, texts = set(), set(), set()

    def visit(e):
        if e[0] == 'call':
            called.add(e[1])
        elif e[0] == 'code':
            codes.add(e[1])
        elif e[0] == 'str':
            texts.add(e[1])

    def statement(c):
        k = c[0]
        if k == 'call':
            called.add(c[1])
            for a in c[2]:
                walk_expr(a, visit)
        elif k in ('local', 'global') and c[4] is not None:
            walk_expr(c[4], visit)
        elif k == 'set':
            walk_expr(c[2], visit)
        elif k == 'set_array':
            walk_expr(c[2], visit)
            walk_expr(c[3], visit)
        elif k == 'if':
            for cond, _body in c[1]:
                walk_expr(cond, visit)
        elif k in ('exitwhen', 'return') and c[1] is not None:
            walk_expr(c[1], visit)

    for _cod_g, _n, _const, e in globals_block:
        if e is not None:
            walk_expr(e, visit)
    for f in funcs:
        walk_cmds(f.body, statement)
    return called, codes, texts


def check_hooks(faithful, body_text, hooks, outside=()):
    hooks = set(hooks)
    outside = set(outside)
    a, b = KC.analyze(faithful), KC.analyze(body_text)
    nats = {}
    rest = []
    for it in b:
        if it[0] == 'native' and it[1] in hooks:
            nats[it[1]] = (it[2], it[3])
        else:
            rest.append(it)
    expected_len = []
    for it in a:
        if it[0] == 'function' and it[1] in outside:
            continue
        if it[0] == 'function' and it[1] in hooks:
            if nats.pop(it[1], None) != (it[2], it[3]):
                return 'the hook %s did not become the `native` of the same signature' % it[1]
        else:
            expected_len.append(it)
    if nats:
        return 'extra `native`: %s' % ', '.join(sorted(nats)[:5])
    if expected_len != rest:
        return 'the delivered text differs from the faithful one outside the hooks'
    return None


HEADER_LINES = (
    '// war3map.j restored from the compiled script of the map (the bytecode of the game\'s script engine).',
    '// The names are the original ones; comments do not exist in the bytecode; the type of each handle was',
    '// worked out from how it is used. Proof: this text, compiled again, gives the same instructions.',
    '',
)


def recover(bc, common, blizzard, extra_natives=None, map_own='', header_text=HEADER_LINES, no_clash=False,
            classic_reals=False, proof=True):
    old = sys.getrecursionlimit()
    if old < KC._RECURSION:
        sys.setrecursionlimit(KC._RECURSION)
    before = KC.CLASSIC_REALS
    KC.CLASSIC_REALS = classic_reals
    KC.CLASSIC_APPROX_REALS = {}
    try:
        body_text, report = _decompile(bc, common, blizzard, extra_natives, map_own, header_text, no_clash, proof)
        if classic_reals:
            report['approx_reals'] = KC.CLASSIC_APPROX_REALS
        return body_text, report
    except RecursionError:
        raise DecompileError('the script does not come back: an expression of the map is too deep (RecursionError)')
    finally:
        KC.CLASSIC_REALS = before
        if old < KC._RECURSION:
            sys.setrecursionlimit(old)


def restore_jumps(bc):
    op, arg = bc.op, bc.arg
    pos, targets = {}, collections.Counter()
    for k in range(bc.n):
        if op[k] == LABEL:
            pos[arg[k]] = k
        elif op[k] in (JUMP, JIF, JIT):
            targets[arg[k]] += 1
    where = []
    for k in range(bc.n):
        if op[k] != JIF:
            continue
        la = arg[k]
        p = pos.get(la)
        if p is None or p <= k + 1 or p + 1 >= bc.n or op[p - 1] == JUMP:
            continue
        if op[p + 1] == LABEL and arg[p + 1] == la - 1 and not targets.get(la - 1):
            where.append(p)
    if not where:
        return bc, []
    new = copy.copy(bc)
    b0, b1, b2, ops, args = bytearray(), bytearray(), bytearray(), bytearray(), array.array('i')
    cut = 0
    for p in where:
        b0 += bc.b0[cut:p]
        b1 += bc.b1[cut:p]
        b2 += bc.b2[cut:p]
        ops += bc.op[cut:p]
        args.extend(bc.arg[cut:p])
        b0.append(0)
        b1.append(0)
        b2.append(0)
        ops.append(JUMP)
        args.append(bc.arg[p] - 1)
        cut = p
    b0 += bc.b0[cut:]
    b1 += bc.b1[cut:]
    b2 += bc.b2[cut:]
    ops += bc.op[cut:]
    args.extend(bc.arg[cut:])
    new.b0, new.b1, new.b2, new.op, new.arg = bytes(b0), bytes(b1), bytes(b2), bytes(ops), args
    new.n = len(ops)
    return new, where


READS_REGS = dict([(o, (0, 1)) for o in BINOP] + [(MOVRA, (1,)), (PUSH, (2,)), (MOVVR, (2,)), (MOVAR, (1, 2)),
                                                  (MOVRR, (1,)), (I2R, (2,)), (NEG, (2,)), (NOT, (2,)), (JIT, (2,)),
                                                  (JIF, (2,))])
PURE_OPS = (LIT, MOVRV, MOVRCODE, MOVRA, I2R, NEG, NOT) + tuple(BINOP)
WRITES_B2 = PURE_OPS + (POP,)
CODE_TYPES = ('code', 'boolexpr', 'trigger', 'conditionfunc', 'filterfunc')


class _Writes(object):
    def __init__(self, bc, ref):
        self.ref = ref
        self.direct = {}
        self.callees = {}
        fname = None
        for k in range(bc.n):
            o = bc.op[k]
            if o == FUNCTION:
                fname = bc.fname(bc.arg[k])
                self.direct[fname], self.callees[fname] = set(), set()
            elif fname is None:
                continue
            elif o in (MOVVR, MOVAR):
                self.direct[fname].add(bc.fname(bc.arg[k]))
            elif o == CALLJ:
                self.callees[fname].add(bc.fname(bc.arg[k]))
            elif o == CALLN and self.runs_code(bc.fname(bc.arg[k])):
                self.direct[fname].add('*')
        self.memo = {}

    def runs_code(self, native):
        if native == 'ExecuteFunc':
            return True
        try:
            params = self.ref.native(native)[0]
        except DecompileError:
            return True
        if native in self.ref.inferred:
            return any(t in CODE_TYPES or t == 'handle' for t, _n in params)
        return any(t in CODE_TYPES for t, _n in params)

    def from_(self, function):
        if function in self.memo:
            return self.memo[function]
        if function not in self.direct:
            return {'*'}
        seen, work_queue, out = {function}, [function], set()
        while work_queue:
            f = work_queue.pop()
            out |= self.direct.get(f, {'*'})
            for g in self.callees.get(f, ()):
                if g not in seen:
                    seen.add(g)
                    work_queue.append(g)
        self.memo[function] = out
        return out


class _Reload(object):
    def __init__(self, bc, begin, writing_systems, local_vars, fname=None):
        self.bc, self.f_name, self.writing_systems, self.local_vars = (
            bc,
            bc.fname(bc.arg[begin]),
            writing_systems,
            local_vars,
        )
        self.fname = fname or bc.fname
        self.out = []

    @staticmethod
    def new():
        return {'#': 0, '!': (), 'p': ()}

    @staticmethod
    def copy_state(st):
        return dict((r, (list(v) if isinstance(r, int) else v)) for r, v in st.items())

    def change(self, var, since, st):
        for ef, v in st['!']:
            if ef <= since:
                continue
            if v == ('set', var):
                return True
            if v[0] == 'call' and var not in self.local_vars and v[1] != '':
                w = self.writing_systems().from_(v[1]) if v[1] is not None else {'*'}
                if '*' in w or var in w:
                    return True
        return False

    def verify(self, tree, st):
        t, children, ep = tree
        if t[3] in (MOVRV, MOVRA) and self.change(self.fname(t[4]), ep, st):
            raise DecompileError('%s: the register r%02x is read again after %s changed'
                                 % (self.f_name, t[2], self.fname(t[4])))
        for c in children:
            self.verify(c, st)

    def put_back(self, tree):
        for c in tree[1]:
            self.put_back(c)
        self.out.append(tree[0])

    def emit(self, t, st):
        b0, b1, b2, o, a = t
        children = []
        for field_id in READS_REGS.get(o, ()):
            r = (b0, b1, b2)[field_id]
            d = st.get(r)
            if d is None:
                children.append(None)
                continue
            if d[1]:
                if d[0] is None:
                    raise DecompileError('%s: the register r%02x is read again and its value is not pure'
                                         % (self.f_name, r))
                self.verify(d[0], st)
                self.put_back(d[0])
            d[1] += 1
            children.append(d[0])
        self.out.append(t)
        ef = st['#']
        if o in (MOVVR, MOVAR):
            st['#'] = ef = ef + 1
            st['!'] = st['!'] + ((ef, ('set', self.fname(a))),)
        elif o in (CALLN, CALLJ):
            st['#'] = ef = ef + 1
            fname = self.fname(a)
            if o == CALLN:
                fname = None if self.writing_systems().runs_code(fname) else ''
            st['!'] = st['!'] + ((ef, ('call', fname)),)
            st[0] = [None, 0]
            if o == CALLN:
                n = len(self.writing_systems().ref.native(self.fname(a))[0])
                st['p'] = st['p'][:len(st['p']) - n] if n else st['p']
        elif o == POPN:
            st['p'] = st['p'][:len(st['p']) - b2] if b2 else st['p']
        if o == PUSH:
            st['p'] = st['p'] + (children[0],)
        elif o == POP:
            tree = st['p'][-1] if st['p'] else None
            st['p'] = st['p'][:-1]
            if tree is not None:
                x = tree[0]
                tree = ((x[0], x[1], b2, x[3], x[4]), tree[1], tree[2])
            st[b2] = [tree, 0]
        elif o in PURE_OPS:
            ok = all(f is not None for f in children)
            st[b2] = [(t, children, ef) if ok else None, 0]

    def join_lines(self, before, *branches):
        st = self.copy_state(before)
        for r in branches:
            st['#'] = max(st['#'], r['#'])
            st['!'] = tuple(sorted(set(st['!']) | set(r['!'])))
            for reg, v in r.items():
                if not isinstance(reg, int):
                    continue
                if reg in before and v[0] is before[reg][0]:
                    st[reg][1] = max(st[reg][1], v[1])
                elif reg in before and before[reg][0] is not None:
                    st[reg][1] = max(st[reg][1], 1)
                else:
                    st[reg] = [None, 1]
        return st


def _function_parts(bc, begin):
    op = bc.op
    E = begin
    while op[E] != ENDFUNCTION:
        E += 1
    if not (op[E - 1] == RET and op[E - 2] == LIT and bc.b1[E - 2] == 0 and bc.b2[E - 2] == 0):
        return None
    j = begin + 1
    while op[j] == FUNCARG:
        j += 1
    local_vars = set(bc.fname(bc.arg[k]) for k in range(begin + 1, E) if op[k] in (FUNCARG, LOCAL))
    return E, j, local_vars


def _writes_reg(bc, k):
    o = bc.op[k]
    if o in (CALLN, CALLJ):
        return 0
    if o in WRITES_B2:
        return bc.b2[k]
    return None


def _expr_start(bc, ref, i):
    op = bc.op
    o = op[i]
    if o in (LIT, MOVRV, MOVRCODE):
        return i
    if o in (I2R, NEG, NOT, MOVRA):
        r = bc.b1[i] if o == MOVRA else bc.b2[i]
        if i - 1 < 0 or _writes_reg(bc, i - 1) != r:
            return None
        return _expr_start(bc, ref, i - 1)
    if o == CALLN:
        try:
            n = len(ref.native(bc.fname(bc.arg[i]))[0])
        except DecompileError:
            return None
        k = i
        for _a in range(n):
            if op[k - 1] != PUSH or _writes_reg(bc, k - 2) != bc.b2[k - 1]:
                return None
            k = _expr_start(bc, ref, k - 2)
            if k is None:
                return None
        return k
    if o in BINOP:
        if op[i - 1] != POP or _writes_reg(bc, i - 2) is None:
            return None
        k = _expr_start(bc, ref, i - 2)
        if k is None or op[k - 1] != PUSH or _writes_reg(bc, k - 2) != bc.b2[k - 1]:
            return None
        return _expr_start(bc, ref, k - 2)
    return None


END_OF_COMMAND = (MOVVR, MOVAR, LABEL, JUMP, JIT, JIF, LOCAL, FUNCARG, FUNCTION, POPN, CALLN, CALLJ, RET)


def _default_values(bc, begin, E, ref, writing_systems, new_ones):
    op, arg = bc.op, bc.arg
    pos = {}
    jumps = collections.Counter()
    for k in range(begin, E):
        if op[k] == LABEL:
            pos[arg[k]] = k
        elif op[k] in (JIT, JIF, JUMP):
            jumps[arg[k]] += 1
    ins = lambda k: (bc.b0[k], bc.b1[k], bc.b2[k], op[k], arg[k])
    replacements = {}
    for t in range(begin + 4, E - 3):
        if op[t] not in (JIT, JIF) or pos.get(arg[t]) != t + 2 or jumps[arg[t]] != 1 or op[t + 1] != LIT:
            continue
        R, C = bc.b2[t + 1], bc.b2[t]
        if not (op[t - 1] in BINOP and bc.b2[t - 1] == C and op[t - 2] == LIT):
            continue
        O = bc.b2[t - 2]
        if sorted((bc.b0[t - 1], bc.b1[t - 1])) != sorted((R, O)) or R == O:
            continue
        c = t - 3
        if _writes_reg(bc, c) != R:
            continue
        s = _expr_start(bc, ref, c)
        if s is None:
            continue
        if any(
            op[k] == CALLJ or (op[k] == CALLN and writing_systems().runs_code(bc.fname(arg[k])))
            for k in range(s, c + 1)
        ):
            continue
        h = s
        while op[h - 1] in (LIT, MOVRV, MOVRCODE, PUSH):
            h -= 1
        if op[h - 1] not in END_OF_COMMAND:
            continue
        written = set()
        ok = True
        for k in range(h, s):
            if op[k] == PUSH and bc.b2[k] not in written:
                ok = False
            w = _writes_reg(bc, k)
            if w is not None:
                written.add(w)
        if not ok or any(not (t + 3 <= a or b <= h) for a, (b, _n) in replacements.items()):
            continue
        T = bc.b1[t + 1]
        fname = 'devo_valor_%d' % (len(new_ones) + 1)
        while fname in bc.name_list or fname in [n for _t, n in new_ones]:
            fname += '_'
        new_ones.append((T, fname))
        v = len(bc.name_list) + len(new_ones)
        la, lb = -1, -2
        new = [ins(k) for k in range(s, c + 1)]
        new += [(0, 0, R, MOVVR, v), (0, T, R, MOVRV, v), ins(t - 2), ins(t - 1)]
        if op[t] == JIT:
            new.append((0, 0, C, NOT, 0))
        new += [(0, 0, C, JIF, la), ins(t + 1), (0, 0, R, MOVVR, v), (0, 0, 0, JUMP, lb), (0, 0, 0, LABEL, la),
                (0, 0, 0, LABEL, lb)]
        new += [ins(k) for k in range(h, s)]
        new.append((0, T, R, MOVRV, v))
        replacements[h] = (t + 3, new)
    return replacements


def _fix_linear(bc, begin, writing_systems, fresh_label, new_ones=None, ref=None):
    pieces = _function_parts(bc, begin)
    if pieces is None:
        return None
    E, j, local_vars = pieces
    new_ones = [] if new_ones is None else new_ones
    before = len(new_ones)
    op, arg = bc.op, bc.arg
    ins = lambda k: (bc.b0[k], bc.b1[k], bc.b2[k], op[k], arg[k])
    replacements = _default_values(bc, begin, E, ref, writing_systems, new_ones) if ref is not None else {}
    rot = [fresh_label]

    def label():
        rot[0] += 1
        return rot[0]
    seq = []
    k = begin
    while k <= E:
        if k == j:
            for i, (T, _n) in enumerate(new_ones[before:]):
                seq.append((0, 0, T, LOCAL, len(bc.name_list) + before + i + 1))
        if k in replacements:
            end_pos, new = replacements[k]
            ren = {}
            for x in new:
                if x[3] in (JIF, JUMP, LABEL) and x[4] < 0:
                    if x[4] not in ren:
                        ren[x[4]] = label()
                    x = x[:4] + (ren[x[4]],)
                seq.append(x)
            k = end_pos
            continue
        seq.append(ins(k))
        k += 1
    name_of = lambda a: bc.fname(a) if a <= len(bc.name_list) else new_ones[a - len(bc.name_list) - 1][1]
    pos = dict((x[4], i) for i, x in enumerate(seq) if x[3] == LABEL)
    no_jump = set()
    for i, x in enumerate(seq):
        if x[3] == JIF:
            p = pos.get(x[4])
            if p is not None and p > i + 1 and seq[p - 1][3] != JUMP:
                no_jump.add(x[4])
    rc = _Reload(bc, begin, writing_systems, local_vars | set(n for _t, n in new_ones[before:]), name_of)
    st = rc.new()
    for t in seq:
        if t[3] == LABEL and t[4] in no_jump:
            lb = label()
            rc.out.extend([(0, 0, 0, JUMP, lb), t, (0, 0, 0, LABEL, lb)])
            continue
        rc.emit(t, st)
    if rc.out == [ins(k) for k in range(begin, E + 1)]:
        del new_ones[before:]
        return None
    return rc.out, rot[0]


def _structure_function(bc, begin, writing_systems, fresh_label, new_ones=None, ref=None):
    op, arg = bc.op, bc.arg
    if bc.b2[begin] != 0:
        return None
    pieces = _function_parts(bc, begin)
    if pieces is None:
        return None
    E, j, local_vars = pieces
    ins = lambda k: (bc.b0[k], bc.b1[k], bc.b2[k], op[k], arg[k])
    X = E - 2
    pos = {}
    for k in range(j, X):
        if op[k] == LABEL:
            pos[arg[k]] = k
    leaders = {j, X} | set(pos.values())
    for k in range(j, X):
        if op[k] in (JIT, JIF, JUMP, RET):
            leaders.add(k + 1)
            if op[k] != RET and arg[k] not in pos:
                return None
    leaders = sorted(p for p in leaders if j <= p <= X)
    block_list = {}
    for i, p in enumerate(leaders[:-1]):
        q = leaders[i + 1]
        tally = [k for k in range(p, q) if op[k] != LABEL]
        t = tally[-1] if tally and op[tally[-1]] in (JIT, JIF, JUMP, RET) else None
        if t is not None:
            tally = tally[:-1]
        if t is None:
            succ = [q]
        elif op[t] == JUMP:
            succ = [pos[arg[t]]]
        elif op[t] == RET:
            succ = []
        else:
            succ = [pos[arg[t]], q]
        block_list[p] = (tally, t, succ)
    block_list[X] = ([], None, [])

    def resolve(n):
        seen = set()
        while n != X and not block_list[n][0] and (block_list[n][1] is None or op[block_list[n][1]] == JUMP):
            if n in seen:
                return None
            seen.add(n)
            n = block_list[n][2][0]
        return n
    succ = {}
    for n in block_list:
        s = [resolve(m) for m in block_list[n][2]]
        if None in s:
            return None
        succ[n] = s
    S = -1
    order, status = [], {}
    stack = [(resolve(j), 0)]
    while stack:
        n, i = stack.pop()
        if i == 0:
            if status.get(n) == 2:
                continue
            status[n] = 1
        if i < len(succ[n]):
            stack.append((n, i + 1))
            m = succ[n][i]
            if status.get(m) == 1:
                return None
            if status.get(m) != 2:
                stack.append((m, 0))
        else:
            status[n] = 2
            order.append(n)
    pd = {S: [S]}
    for n in order:
        chains = [pd[m] for m in (succ[n] or [S])]
        common_module = set(chains[0])
        for c in chains[1:]:
            common_module &= set(c)
        pd[n] = [n] + [m for m in chains[0] if m in common_module]
    ipd = dict((n, pd[n][1]) for n in order)

    rc = _Reload(bc, begin, writing_systems, local_vars)
    out = rc.out
    rot = [fresh_label]

    def label():
        rot[0] += 1
        return rot[0]

    def lin(n, stop, st, topo):
        while True:
            if n == stop:
                return st
            if n == X:
                if not topo:
                    rc.emit((0, 0, 0, RET, 0), st)
                return st
            tally, t, _s = block_list[n]
            for k in tally:
                rc.emit(ins(k), st)
            if t is None or op[t] == JUMP:
                n = succ[n][0]
                continue
            if op[t] == RET:
                rc.emit(ins(t), st)
                return st
            tgt, falls_to = succ[n]
            r = bc.b2[t]
            j_ = ipd[n]
            then_body, else_body = (tgt, falls_to) if op[t] == JIT else (falls_to, tgt)
            la, lb = label(), label()
            if j_ in (X, S):
                rc.emit((0, 0, r, JIF, la), st)
                s1 = lin(then_body, S, rc.copy_state(st), False)
                out.extend([(0, 0, 0, JUMP, lb), (0, 0, 0, LABEL, la), (0, 0, 0, LABEL, lb)])
                st = rc.join_lines(st, s1)
                n = else_body
                continue
            rc.emit((0, 0, r, JIF, la), st)
            m1 = len(out)
            s1 = lin(then_body, j_, rc.copy_state(st), False)
            m2 = len(out)
            out.extend([(0, 0, 0, JUMP, lb), (0, 0, 0, LABEL, la)])
            s2 = lin(else_body, j_, rc.join_lines(st, s1), False)
            out.append((0, 0, 0, LABEL, lb))
            if m2 == m1 and len(out) == m2 + 3:
                del out[m1 - 1:]
                st[r] = [None, 1]
            else:
                st = rc.join_lines(st, s1, s2)
            n = j_

    for k in range(begin, j):
        out.append(ins(k))
    lin(resolve(j), S, rc.new(), True)
    out.extend([ins(X), ins(X + 1), ins(E)])
    return out, rot[0]


def _function_alone(bc, ref, begin, arity):
    E = begin
    while bc.op[E] != ENDFUNCTION:
        E += 1
    d = Decompiler.__new__(Decompiler)
    d.bc, d.ref, d.arity = bc, ref, arity
    d.label_pos = {}
    d.jumps = collections.defaultdict(list)
    for k in range(begin, E):
        if bc.op[k] == LABEL:
            d.label_pos[bc.arg[k]] = k
        elif bc.op[k] == JUMP:
            d.jumps[bc.arg[k]].append(k)
    return d.function(begin)


def _swap(bc, replacements, new_ones=()):
    b0, b1, b2, ops, args = bytearray(), bytearray(), bytearray(), bytearray(), array.array('i')
    cut = 0
    for begin, end_pos, ins in sorted(replacements, key=lambda x: x[0]):
        b0 += bc.b0[cut:begin]
        b1 += bc.b1[cut:begin]
        b2 += bc.b2[cut:begin]
        ops += bc.op[cut:begin]
        args.extend(bc.arg[cut:begin])
        for x0, x1, x2, o, a in ins:
            b0.append(x0)
            b1.append(x1)
            b2.append(x2)
            ops.append(o)
            args.append(a)
        cut = end_pos
    b0 += bc.b0[cut:]
    b1 += bc.b1[cut:]
    b2 += bc.b2[cut:]
    ops += bc.op[cut:]
    args.extend(bc.arg[cut:])
    new = copy.copy(bc)
    new.b0, new.b1, new.b2, new.op, new.arg = bytes(b0), bytes(b1), bytes(b2), bytes(ops), args
    new.n = len(ops)
    if new_ones:
        new.name_list = list(bc.name_list) + [n for _t, n in new_ones]
    return new


def structure_grafts(bc, ref):
    segments = map_functions(bc, ref)
    d = Decompiler(bc, ref)
    esc = []

    def writing_systems():
        if not esc:
            esc.append(_Writes(bc, ref))
        return esc[0]
    replacements, name_list, new_ones = [], [], []
    rot = max([bc.arg[k] for k in range(bc.n) if bc.op[k] in WITH_LABEL] or [0]) + 1000
    for begin, end_pos in segments:
        if bc.op[begin] != FUNCTION:
            continue
        try:
            d.function(begin)
            continue
        except DecompileError as e:
            err = e
        new = None
        for step_size in (_fix_linear, _structure_function):
            before = len(new_ones)
            try:
                cand = step_size(bc, begin, writing_systems, rot, new_ones, ref)
            except DecompileError:
                cand = None
            if cand is not None:
                trial = _swap(bc, [(begin, end_pos, cand[0])], new_ones)
                try:
                    _function_alone(trial, ref, begin, d.arity)
                    new = cand
                    break
                except DecompileError:
                    pass
            del new_ones[before:]
        if new is None:
            raise err
        replacements.append((begin, end_pos, new[0]))
        rot = new[1]
        name_list.append(bc.fname(bc.arg[begin]))
    if not replacements:
        return bc, []
    new = _swap(bc, replacements, new_ones)
    new.structured = name_list
    return new, name_list


def _decompile(bc, common, blizzard, extra_natives, map_own, header_text, no_clash, proof=True):
    renamed_names = rename_invalid_names(bc)
    bc, restored_jumps = restore_jumps(bc)
    if extra_natives is None:
        with open(DEFAULT_NATIVES, 'rb') as fh:
            extra_natives = fh.read().decode('utf-8', 'surrogateescape')
    try:
        ref = Reference(common, blizzard, extra_natives, map_own)
        ref.bytecode_types(bc)
        infer_natives(bc, ref)
        constant_calls, constants_skipped = strip_constant_calls(bc, ref)
    except DecompileError:
        raise
    except (SyntaxError, NameError, IndexError, KeyError, ValueError, OverflowError, struct.error, RecursionError) as e:
        raise DecompileError('the map reference does not read (%s: %s)' % (type(e).__name__, str(e)[:120]))
    try:
        try:
            globals_block, funcs, natives, _region = decompile(bc, ref)
            structured = []
        except DecompileError:
            bc, structured = structure_grafts(bc, ref)
            if not structured:
                raise
            globals_block, funcs, natives, _region = decompile(bc, ref)
        if _hand_rewritten(bc):
            funcs = declaration_order(funcs)
    except (IndexError, KeyError, struct.error, RecursionError) as e:
        raise DecompileError('the bytecode cannot be read (%s: %s)' % (type(e).__name__, e))
    try:
        inf = Inference(ref, globals_block, funcs)
        inf.collect(globals_block)
        inf.pin_hook_types(funcs)
        types = inf.resolve()
        inferred = signature_of_inferred(ref, inf)
        imp = Printer(ref, inf)
        faithful = imp.program(globals_block, funcs, natives, list(header_text))
    except DecompileError:
        raise
    except (SyntaxError, NameError, IndexError, KeyError, ValueError, OverflowError, struct.error, RecursionError) as e:
        raise DecompileError('the inference/printing failed (%s: %s)' % (type(e).__name__, str(e)[:120]))
    try:
        if proof:
            n, total, identical, diffs, real_blocks, _c, grafted = prove_map(bc, ref, common, blizzard, faithful)
            stall = getattr(_c, 'register_stall', None)
            line_breaks = getattr(_c, 'line_breaks', None) or []
        else:
            n = total = bc.n
            diffs, real_blocks, grafted = [], [], []
            stall = None
            line_breaks = []
    except (SyntaxError, NameError, ValueError, OverflowError, KeyError, RecursionError) as e:
        raise DecompileError('the restored script does not compile again (%s: %s)' % (type(e).__name__, e))
    if diffs or real_blocks or n != total:
        where = ''
        if diffs:
            d = diffs[0]
            where = ' (the first difference at instruction %d, function %s)' % (
                d[0],
                KC.function_of(bc, min(d[0], bc.n - 1)),
            )
            detail = _readable_difference(bc, d)
            if detail:
                where += detail
        raise DecompileError(
            'the proof fails: the restored script compiles to %d instructions and the map has %d; %d '
            'equal, %d real literals with another value%s' % (n, total, identical, len(real_blocks), where)
        )
    called, codes, texts = cited(globals_block, funcs)
    if KC.CLASSIC_REALS:
        from_game0 = set(ref.natives) | set(ref.funcs)
        hooks = [f.fname for f in funcs if is_hook(f) and f.fname in from_game0 and f.fname not in codes and
                 f.fname not in texts]
    elif bc.order == kkwe.REVERSE_ORDER:
        hooks = [f.fname for f in funcs if is_hook(f) and f.fname not in codes and f.fname not in texts]
    else:
        hooks = [f.fname for f in funcs if is_hook(f) and (f.ret == 3 or f.fname in ref.extra) and
                 f.fname not in codes and f.fname not in texts]
    from_game = set(ref.natives) | set(ref.funcs)
    outside = [g for g in hooks if no_clash and g not in called and g in from_game]
    body_text = faithful
    if hooks:
        body_text = imp.program(globals_block, funcs, natives, list(header_text), hooks, outside)
        invalid = check_hooks(faithful, body_text, hooks, outside) if proof else None
        if invalid:
            raise DecompileError(invalid)
    clashes = sorted(set([f.fname for f in funcs if f.fname in from_game and f.fname not in outside] +
                         [n for n in natives if n in from_game] +
                         [n for _c, n, _k, _e in globals_block if n in ref.globals_block or n in from_game]))
    global_clashes = sorted(set(n for _c, n, _k, _e in globals_block if n in ref.globals_block or n in from_game))
    origins = {}
    try:
        from doctor.script import missing_natives
    except ImportError:
        missing_natives = None
    for n in (set(natives) | set(g for g in hooks if g not in outside)) if missing_natives else ():
        o = missing_natives.origin(n)
        origins[o] = origins.get(o, 0) + 1
    report = {'instructions': total, 'globals_block': len(globals_block), 'functions': len(funcs) - len(hooks),
              'natives': len(natives), 'hooks': len(hooks) - len(outside), 'hooks_left_out': outside,
              'origins': origins,
              'clashes': clashes, 'global_clashes': global_clashes, 'handles': len(types),
              'bad_flows': len(inf.bad_ones), 'jumps_restored': len(restored_jumps),
              'renamed_names': renamed_names,
              'structured': structured,
              'grafts_of': [g for g in grafted if g not in constant_calls and g not in bc.removed_conditions
                            and g not in bc.constant_comparisons],
              'constant_calls': constant_calls, 'constant_calls_skipped': constants_skipped,
              'removed_conditions': bc.removed_conditions, 'constant_comparisons': bc.constant_comparisons,
              'register_stall': stall, 'counter_breaks': len(line_breaks), 'notes': [], 'inferred_natives': inferred}
    for ln in inferred:
        report['notes'].append('a native in no table, its signature inferred from the bytecode: %s' % ln)
    if line_breaks:
        report['notes'].append("the map's bytecode was edited after compile: the register numbering jumps at %d "
                               "function(s) (first: `%s`); the restored text compiles with the normal numbering"
                               % (len(line_breaks), line_breaks[0][0]))
    if stall and stall.get('forma') == 'jump':
        report['notes'].append("the map's bytecode was edited after compile: a statement added in `%s` uses another "
                               "register numbering (%s at instruction %d); the restored text compiles with the normal "
                               "numbering" % (stall['function'], stall['kv_record'], stall['instruction']))
    elif stall:
        report['notes'].append("the map's bytecode was patched after compile: one register reused in `%s` (%s at "
                               "instruction %d); the restored text compiles with the normal numbering"
                               % (stall['function'], stall['kv_record'], stall['instruction']))
    if not proof:
        report['unproven'] = True
    return body_text, report

