# Finds and removes the lock that ends the game when a map is played alone, reusing the shared map script and strings of the Doctor context.
import bisect
import collections
import gc
import os
import re
import shutil
import tempfile

from doctor.fix import unprotect
from doctor.mpq import map_context
from doctor.script import jass_ast
from doctor.script import lua_ast
from doctor.mpq import mpqadd
from doctor.mpq import mpqdoctor
from doctor.data import object_names
from doctor.fix import single_player_native

HERE = os.path.dirname(os.path.abspath(__file__))
REF_30 = os.path.normpath(os.path.join(HERE, '..', 'ref', '3.0'))

R_NATIVE = 'ReloadGameCachesFromDisk'
JASS_FILES = ('war3map.j', 'scripts\\war3map.j')
LUA_FILE = 'war3map.lua'
ENDS = {'EndGame': 'ends the game', 'EndGameBJ': 'ends the game', 'CustomVictoryBJ': 'ends the game',
        'CustomDefeatBJ': 'defeats the players', 'CustomDefeatDialogBJ': 'defeats the players',
        'MeleeDoDefeat': 'defeats the players', 'RemovePlayer': 'removes the players',
        'RemovePlayerPreserveUnitsBJ': 'removes the players', 'RestartGame': 'restarts the game',
        'CustomRestartBJ': 'restarts the game'}
CRASH, FREEZE = 'crashes the game', 'freezes the game'
NO_SAVE, SAVE_FLAG = 'disables saving', 'breaks the save code'
SP_MESSAGE = 'shows a single player message'
CHEAT_GUARD = 'turns on a cheat detection that defeats the players'
PUNISH = frozenset(ENDS.values()) | frozenset((CRASH, FREEZE, NO_SAVE, SAVE_FLAG, CHEAT_GUARD))
TRIGGER_OFF = frozenset(('DisableTrigger', 'DestroyTrigger'))
TRIGGER_ON = 'EnableTrigger'
RX_CHEAT_CODE = re.compile(r'whosyourdaddy|greedisgood|keysersoze|leafittome|thereisnospoon|iseedeadpeople|pointbreak'
                           r'|warpten|iocainepowder|strengthandhonor|thedudeabides|synergy|sharpandshiny'
                           r'|allyourbasearebelongtous|somebodysetupusthebomb|itvexesme|motherland|riseandshine'
                           r'|lightsout|daylightsavings|tenthleveltaurenchieftain|whoisjohngalt|\bcheat'
                           r'|作弊|치트', re.I)
FORCE_ADD = {'ForceAddPlayer': 0}
FORCE_ENUM = {'ForceEnumPlayers': 1, 'ForceEnumPlayersCounted': 1, 'ForceEnumAllies': 2, 'ForceEnumEnemies': 2}
RX_SAVE_NAME = re.compile(r'sav(?:e|ing)|(?<!un)load', re.I)
RX_SAVE_TEXT = re.compile(r'\bsav(?:e|ing)\b|\bload\b|存档|儲存|세이브|저장', re.I)
D_RELOAD, D_FLAG = 'ReloadGameCachesFromDisk()', 'bj_isSinglePlayer'
D_COUNT, D_CHEAT = 'the count of human players', 'a cheat code probe (Cheat)'
FLAG = 'bj_isSinglePlayer'
CMP_OPS = {'==': lambda a, b: a == b, '!=': lambda a, b: a != b, '<': lambda a, b: a < b,
           '<=': lambda a, b: a <= b, '>': lambda a, b: a > b, '>=': lambda a, b: a >= b}
COUNT_FORCE = frozenset(('CountPlayersInForceBJ',))
PLAYING = 'PLAYER_SLOT_STATE_PLAYING'
USER_CONTROL = 'MAP_CONTROL_USER'
RX_ANY = re.compile(r'ReloadGameCachesFromDisk|bj_isSinglePlayer|PLAYER_SLOT_STATE_PLAYING|ConvertPlayerSlotState'
                    r'|MAP_CONTROL_USER|(?<![\w.])Cheat\s*\(')
_RX_CHEAT_REST = re.compile(r'\s*\(')
_LOCK_LITERALS = ('ReloadGameCachesFromDisk', 'bj_isSinglePlayer', 'PLAYER_SLOT_STATE_PLAYING',
                  'ConvertPlayerSlotState', 'MAP_CONTROL_USER')


def _has_cheat_call(text):
    i = text.find('Cheat')
    while i >= 0:
        if i == 0 or not (text[i - 1] == '.' or text[i - 1] == '_' or text[i - 1].isalnum()):
            if _RX_CHEAT_REST.match(text, i + 5):
                return True
        i = text.find('Cheat', i + 1)
    return False


def _has_lock_candidate(text):
    for lit in _LOCK_LITERALS:
        if lit in text:
            return True
    return 'Cheat' in text and _has_cheat_call(text)
MESSAGES = frozenset(('DisplayTextToPlayer', 'DisplayTimedTextToPlayer', 'DisplayTextToForce',
                      'DisplayTimedTextToForce', 'DisplayTimedTextFromPlayer', 'BJDebugMsg', 'QuestMessageBJ'))
RENAME = 'SetPlayerName'
QUIET = MESSAGES | frozenset((RENAME, 'PlaySoundBJ', 'StartSound', 'TriggerSleepAction', 'PolledWait', 'DoNothing',
                              'ClearTextMessages', 'ClearTextMessagesBJ', 'Player', 'GetPlayersAll', 'GetLocalPlayer',
                              'GetEnumPlayer', 'GetPlayerId', 'ConvertedPlayer', 'I2S', 'GetPlayerName'))
EXECUTORS = frozenset(('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerExecuteWait', 'TriggerEvaluate'))
FOLLOW_DEPTH = 2
RX_SINGLE = re.compile(r'single[\s_-]*player|\bSP\b|\bLAN\b|offline'
                       r'|\uc2f1\uae00|\u5355\u673a|\u55ae\u6a5f|\u5355\u4eba', re.I)
RX_LOCK_MESSAGE = re.compile(r"(?:cannot|can't|can not|not|only)\b[^.!]{0,40}(?:single[\s_-]*player|offline)"
                             r"|single[\s_-]*player\b[^.!]{0,20}\b(?:not allowed|forbidden|detected|not supported)"
                             r"|\bplay(?: it)? (?:in|on|with) (?:lan|multiplayer|battle\.?net)", re.I)
RX_TRIGSTR = re.compile(r'^TRIGSTR_(\d+)$')


def _nothing(*_a, **_k):
    pass


class E(object):
    __slots__ = ('op', 'kids', 'name', 'value', 'node', 'body')

    def __init__(self, op, kids=(), name=None, value=None, node=None, body=None):
        self.op, self.kids, self.name, self.value, self.node, self.body = op, list(kids), name, value, node, body


class S(object):
    __slots__ = ('op', 'exprs', 'branches', 'body', 'name', 'line', 'node', 'flat')

    def __init__(self, op, exprs=(), branches=None, body=None, name=None, line=0, node=None):
        self.op, self.exprs, self.branches, self.body, self.name = op, list(exprs), branches, body, name
        self.line, self.node, self.flat = line, node, None


class F(object):
    __slots__ = ('name', 'params', 'locals', 'body', 'boolean', 'line')

    def __init__(self, name, params, local_names, body, boolean, line):
        self.name, self.params, self.locals, self.body, self.boolean, self.line = (name, params, set(local_names),
                                                                                   body, boolean, line)


def _jx(e):
    t = type(e)
    if t is jass_ast.Call:
        return E('call', [_jx(a) for a in e.args], name=e.name, node=e)
    if t is jass_ast.Name:
        return E('name', name=e.name, node=e)
    if t is jass_ast.Paren:
        return _jx(e.inner)
    if t is jass_ast.Unary:
        return E('not' if e.op == 'not' else 'other', [_jx(e.operand)], name=e.op, node=e)
    if t is jass_ast.Binary:
        return E(e.op if e.op in ('and', 'or') or e.op in CMP_OPS else 'other', [_jx(e.left), _jx(e.right)],
                 name=e.op, node=e)
    if t is jass_ast.Literal:
        if e.kind == 'boolean':
            return E('bool', value=e.text == 'true', node=e)
        if e.kind == 'string':
            return E('str', value=e.value, node=e)
        if e.kind == 'integer':
            return E('int', value=e.value, node=e)
        return E('other', node=e)
    if t is jass_ast.FuncRef:
        return E('ref', name=e.name, node=e)
    if t is jass_ast.Index:
        return E('other', [_jx(e.index)], node=e)
    return E('other', node=e)


def _js(s):
    t = type(s)
    if t is jass_ast.SetStmt:
        if type(s.target) is jass_ast.Name:
            return S('set', [_jx(s.value)], name=s.target.name, line=s.line, node=s)
        return S('other', [_jx(s.target), _jx(s.value)], line=s.line, node=s)
    if t is jass_ast.CallStmt:
        return S('call', [_jx(s.call)], line=s.line, node=s)
    if t is jass_ast.IfStmt:
        return S('if', branches=[(None if c is None else _jx(c), [_js(x) for x in b]) for c, b in s.branches],
                 line=s.line, node=s)
    if t is jass_ast.LoopStmt:
        return S('loop', body=[_js(x) for x in s.body], line=s.line, node=s)
    if t is jass_ast.ExitWhenStmt:
        return S('exitwhen', [_jx(s.cond)], line=s.line, node=s)
    if t is jass_ast.ReturnStmt:
        return S('return', [] if s.value is None else [_jx(s.value)], line=s.line, node=s)
    if t is jass_ast.DebugStmt:
        return _js(s.stmt)
    return S('comment', line=s.line, node=s)


def _jass_ir(tree):
    functions = {}
    for f in tree.functions:
        body = [S('local', [] if d.initializer is None else [_jx(d.initializer)], name=d.name, line=d.line, node=d)
                for d in f.locals]
        body += [_js(x) for x in f.body]
        names = [n for _t, n in f.params] + [d.name for d in f.locals]
        functions.setdefault(f.name, F(f.name, [n for _t, n in f.params], names, body, f.return_type == 'boolean',
                                       f.line))
    glob = {}
    for g in tree.globals:
        if g.type == 'boolean' and not g.is_array and not g.is_constant:
            glob[g.name] = None if g.initializer is None else _jx(g.initializer)
    return {'functions': functions, 'globals': glob, 'top': []}


def _lx(e):
    t = type(e)
    if t is lua_ast.Call:
        args = [_lx(a) for a in e.args]
        if type(e.func) is lua_ast.Name and e.method is None:
            return E('call', args, name=e.func.name, node=e)
        return E('other', [_lx(e.func)] + args, node=e)
    if t is lua_ast.Name:
        return E('name', name=e.name, node=e)
    if t is lua_ast.Paren:
        return _lx(e.inner)
    if t is lua_ast.Unary:
        return E('not' if e.op == 'not' else 'other', [_lx(e.operand)], name=e.op, node=e)
    if t is lua_ast.Binary:
        op = '!=' if e.op == '~=' else e.op
        return E(op if op in ('and', 'or') or op in CMP_OPS else 'other', [_lx(e.left), _lx(e.right)], name=op,
                 node=e)
    if t is lua_ast.Literal:
        if e.kind == 'boolean':
            return E('bool', value=bool(e.value), node=e)
        if e.kind == 'string':
            return E('str', value=e.value, node=e)
        if e.kind == 'number' and type(e.value) is int:
            return E('int', value=e.value, node=e)
        return E('other', node=e)
    if t is lua_ast.FunctionExpr:
        return E('func', node=e, body=[_ls(x) for x in e.body])
    if t is lua_ast.Index:
        return E('other', [_lx(e.base), _lx(e.key)], node=e)
    if t is lua_ast.Table:
        kids = []
        for k, v in e.fields:
            if k is not None and not isinstance(k, str):
                kids.append(_lx(k))
            kids.append(_lx(v))
        return E('other', kids, node=e)
    return E('other', node=e)


_LUA_LOOPS = (lua_ast.WhileStmt, lua_ast.RepeatStmt, lua_ast.NumericForStmt, lua_ast.GenericForStmt, lua_ast.DoStmt)


def _ls(s):
    t = type(s)
    if t is lua_ast.LocalStmt:
        if len(s.names) == 1 and len(s.values) == 1:
            return S('local', [_lx(s.values[0])], name=s.names[0], line=s.line, node=s)
        return S('other', [_lx(v) for v in s.values], line=s.line, node=s)
    if t is lua_ast.AssignStmt:
        if len(s.targets) == 1 and len(s.values) == 1 and type(s.targets[0]) is lua_ast.Name:
            return S('set', [_lx(s.values[0])], name=s.targets[0].name, line=s.line, node=s)
        return S('other', [_lx(x) for x in list(s.targets) + list(s.values)], line=s.line, node=s)
    if t is lua_ast.CallStmt:
        return S('call', [_lx(s.call)], line=s.line, node=s)
    if t is lua_ast.IfStmt:
        return S('if', branches=[(None if c is None else _lx(c), [_ls(x) for x in b]) for c, b in s.branches],
                 line=s.line, node=s)
    if t in _LUA_LOOPS:
        ex = [getattr(s, n) for n in ('cond', 'start', 'stop', 'step') if n in t.__slots__]
        ex += list(s.exprs) if t is lua_ast.GenericForStmt else []
        return S('loop', [_lx(x) for x in ex if x is not None], body=[_ls(x) for x in s.body], line=s.line, node=s)
    if t is lua_ast.ReturnStmt:
        return S('return', [_lx(v) for v in s.values], line=s.line, node=s)
    if t is lua_ast.FunctionStmt:
        return S('def', line=s.line, node=s)
    if t in (lua_ast.BreakStmt, lua_ast.GotoStmt, lua_ast.LabelStmt):
        return S('other', line=s.line, node=s)
    return S('comment', line=s.line, node=s)


_LUA_STMT_FIELDS = ('values', 'targets', 'call', 'cond', 'exprs', 'start', 'stop', 'step')
_LUA_FIELDS_OF = {}


def _lua_nodes(body):
    stack = list(body)
    fields_of = _LUA_FIELDS_OF
    leaves = (lua_ast.Name, lua_ast.Literal)
    while stack:
        s = stack.pop()
        yield s
        t = type(s)
        if t is lua_ast.IfStmt:
            for _c, b in s.branches:
                stack.extend(b)
        elif t in _LUA_LOOPS or t is lua_ast.FunctionStmt:
            stack.extend(s.body)
        names = fields_of.get(t)
        if names is None:
            names = fields_of[t] = tuple(n for n in _LUA_STMT_FIELDS if n in t.__slots__)
        todo = []
        for n in names:
            v = getattr(s, n)
            if v is not None:
                todo.extend(v if isinstance(v, (list, tuple)) else [v])
        if t is lua_ast.IfStmt:
            todo.extend(c for c, _b in s.branches if c is not None)
        while todo:
            x = todo.pop()
            k = type(x)
            if k in leaves:
                continue
            if k is lua_ast.FunctionExpr:
                yield x
                stack.extend(x.body)
            elif k is lua_ast.Call:
                todo.append(x.func)
                todo.extend(x.args)
            elif k is lua_ast.Binary:
                todo.extend((x.left, x.right))
            elif k is lua_ast.Unary:
                todo.append(x.operand)
            elif k is lua_ast.Paren:
                todo.append(x.inner)
            elif k is lua_ast.Index:
                todo.extend((x.base, x.key))
            elif k is lua_ast.Table:
                todo.extend(v for _k, v in x.fields)
                todo.extend(k2 for k2, _v in x.fields if k2 is not None and not isinstance(k2, str))


def _lua_declared(body, nodes=None):
    out = set()
    for s in (_lua_nodes(body) if nodes is None else nodes):
        t = type(s)
        if t is lua_ast.LocalStmt or t is lua_ast.GenericForStmt:
            out.update(s.names)
        elif t is lua_ast.NumericForStmt:
            out.add(s.var)
        elif t is lua_ast.FunctionStmt:
            out.update(s.params)
            if s.is_local:
                out.add(s.name)
        elif t is lua_ast.FunctionExpr:
            out.update(s.params)
    return out


def _lua_ir(chunk):
    nodes = list(_lua_nodes(chunk.body))
    declared = _lua_declared(chunk.body, nodes)
    start = {}
    top = set(map(id, chunk.body))
    for k, s in enumerate(nodes):
        if id(s) in top:
            start[id(s)] = k
    ends = dict(zip([id(s) for s in reversed(chunk.body)], [start[id(s)] for s in reversed(chunk.body)][1:] +
                    [len(nodes)]))
    functions = {}
    for s in chunk.body:
        if type(s) is lua_ast.FunctionStmt and not s.is_local and re.match(r'[A-Za-z_]\w*\Z', s.name):
            own = nodes[start[id(s)] + 1:ends[id(s)]]
            functions[s.name] = F(s.name, list(s.params), _lua_declared(s.body, own) | set(s.params),
                                  [_ls(x) for x in s.body], True, s.line)
    glob = {}
    for s in nodes:
        if type(s) is lua_ast.AssignStmt:
            for tg in s.targets:
                if type(tg) is lua_ast.Name and tg.name not in declared:
                    glob[tg.name] = None
    top = F('(main chunk)', [], set(), [_ls(x) for x in chunk.body], False, 1)
    top.locals = set(n for x in chunk.body if type(x) is lua_ast.LocalStmt for n in x.names)
    return {'functions': functions, 'globals': glob, 'top': [top]}


def _stmt_exprs(s):
    return s.exprs + ([c for c, _b in s.branches if c is not None] if s.op == 'if' else [])


def _stmt_bodies(s):
    if s.op == 'if':
        return [b for _c, b in s.branches]
    return [s.body] if s.op == 'loop' else []


def _deep(body, inline=False):
    stack = list(reversed(body))
    while stack:
        s = stack.pop()
        yield s
        for b in reversed(_stmt_bodies(s)):
            stack.extend(reversed(b))
        if inline:
            for x in _flat(s):
                if x.op == 'func':
                    stack.extend(reversed(x.body))


def _exprs(e):
    stack = [e]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(reversed(x.kids))


def _flat(s):
    out = s.flat
    if out is None:
        out = []
        add = out.append
        for e in _stmt_exprs(s):
            stack = [e]
            pop, extend = stack.pop, stack.extend
            while stack:
                x = pop()
                add(x)
                if x.kids:
                    extend(reversed(x.kids))
        s.flat = out
    return out


def _int(e):
    if e.op == 'int':
        return e.value
    if e.op == 'other' and e.name == '-' and len(e.kids) == 1 and e.kids[0].op == 'int':
        return -e.kids[0].value
    return None


def _reads_state(stmts):
    return any(x.op == 'call' and x.name == 'GetPlayerState' for s in stmts for x in _flat(s))


WAITS = frozenset(('TriggerSleepAction', 'PolledWait', 'TriggerWaitForSound'))


def _leaves(body, inner=False):
    for s in body:
        if s.op == 'return' or (s.op == 'exitwhen' and not inner):
            return True
        if s.op == 'call' and s.exprs and s.exprs[0].op == 'call' and s.exprs[0].name in WAITS:
            return True
        if s.op == 'if' and any(_leaves(b, inner) for _c, b in s.branches):
            return True
        if s.op == 'loop' and _leaves(s.body, True):
            return True
    return False


def _exits(body):
    rest = [s for s in body if s.op != 'comment']
    return bool(rest) and rest[-1].op == 'return'


LABEL_ORDER = ('ends the game', 'restarts the game', CRASH, FREEZE, 'defeats the players', 'removes the players',
               CHEAT_GUARD, NO_SAVE, SAVE_FLAG, 'renames the players', SP_MESSAGE)


class _Analysis(object):
    def __init__(self, ir, language, strings=None):
        self.lang = language
        self.funcs = ir['functions']
        self.units = list(self.funcs.values()) + ir['top']
        self.globals = ir['globals']
        self.strings = strings or {}
        self.inline = language == 'lua'
        self.alias_funcs, self.alias_vars = {}, {}
        self._triggers = None
        self._trig_conds = None
        self._units_deep = {}
        self.sets = {}
        self.set_stmts = {}
        for f in self.units:
            for s in self._deep_of(f):
                if s.op in ('set', 'local'):
                    key = (f.name, s.name) if s.name in f.locals else s.name
                    if isinstance(key, tuple) or key in self.globals:
                        self.sets.setdefault(key, []).append((s.exprs[0] if s.exprs else None, f))
                        self.set_stmts.setdefault(key, []).append((s, f))
        self._counts()
        self._aliases()

    def _deep_of(self, f):
        out = self._units_deep.get(id(f))
        if out is None:
            out = self._units_deep[id(f)] = list(_deep(f.body, inline=self.inline))
        return out

    def _playing(self, e, f):
        for x in _exprs(e):
            if x.op == 'name' and x.name in (PLAYING, USER_CONTROL):
                return True
            if x.op == 'call':
                if x.name == 'ConvertPlayerSlotState' and len(x.kids) == 1 and x.kids[0].op == 'int' and \
                        x.kids[0].value == 1:
                    return True
                if x.name in self.slot_funcs and (f is None or x.name not in f.locals):
                    return True
            if x.op == 'ref' and x.name in self.slot_funcs:
                return True
        return False

    def _count_call(self, e, f):
        if e.op != 'call' or e.name not in COUNT_FORCE or len(e.kids) != 1:
            return False
        a = e.kids[0]
        if a.op == 'name' and a.name in self.player_forces and (f is None or a.name not in f.locals):
            return True
        return self._playing(a, f)

    def _player_forces(self):
        adders = dict(FORCE_ADD)
        for _round in range(6):
            n = len(adders)
            for g in self.funcs.values():
                if g.name in adders:
                    continue
                for s in self._deep_of(g):
                    for x in _flat(s):
                        i = adders.get(x.name) if x.op == 'call' else None
                        if i is not None and i < len(x.kids) and x.kids[i].op == 'name' and x.kids[i].name in g.params:
                            adders[g.name] = g.params.index(x.kids[i].name)
            if len(adders) == n:
                break
        ok, bad = set(), set()

        def global_name(e, f):
            return e.name if e.op == 'name' and e.name not in f.locals else None

        def walk(f, body, conds):
            for s in body:
                if s.op == 'if':
                    for c, b in s.branches:
                        walk(f, b, conds + ([c] if c is not None else []))
                    continue
                if s.op == 'loop':
                    walk(f, s.body, conds)
                    continue
                for x in _flat(s):
                    if x.op == 'func' and self.inline:
                        walk(f, x.body, [])
                    if x.op != 'call' or x.name in f.locals:
                        continue
                    i = adders.get(x.name)
                    if i is not None and i < len(x.kids) and global_name(x.kids[i], f):
                        (ok if any(self._playing(c, f) for c in conds) else bad).add(x.kids[i].name)
                    j = FORCE_ENUM.get(x.name)
                    if j is not None and len(x.kids) > j and global_name(x.kids[0], f):
                        (ok if self._playing(x.kids[j], f) else bad).add(x.kids[0].name)

        for f in self.units:
            walk(f, f.body, [])
        return ok - bad

    def _counts(self):
        self.slot_funcs = set()
        for f in self.funcs.values():
            if any(x.op == 'name' and x.name == PLAYING for s in _deep(f.body) for x in _flat(s)):
                self.slot_funcs.add(f.name)
        self.player_forces = self._player_forces()
        kinds = {}
        kinds_fn = {}

        def walk(f, body, conds):
            for s in body:
                if s.op == 'if':
                    for c, b in s.branches:
                        walk(f, b, conds + ([c] if c is not None else []))
                elif s.op == 'loop':
                    walk(f, s.body, conds)
                elif s.op in ('set', 'local') and s.exprs:
                    key = (f.name, s.name) if s.name in f.locals else s.name
                    v = s.exprs[0]
                    if v.op == 'int' and v.value == 0:
                        kind = 'zero'
                    elif self._count_call(v, f):
                        kind = 'count'
                    elif v.op == 'other' and v.name == '+' and len(v.kids) == 2 and \
                            sorted((k.op, k.name if k.op == 'name' else k.value) for k in v.kids) == \
                            sorted((('name', s.name), ('int', 1))):
                        kind = 'inc' if any(self._playing(c, f) for c in conds) else 'other'
                    else:
                        kind = 'other'
                    kinds.setdefault(key, set()).add(kind)
                    if s.name not in f.locals:
                        kinds_fn.setdefault((f.name, s.name), set()).add(kind)
                if self.inline:
                    for x in _flat(s):
                        if x.op == 'func':
                            walk(f, x.body, [])

        for f in self.units:
            walk(f, f.body, [])
        self.count_vars = set(k for k, v in kinds.items() if 'other' not in v and ('inc' in v or 'count' in v))
        self.count_fn_vars = set(k for k, v in kinds_fn.items()
                                 if 'other' not in v and ('inc' in v or 'count' in v))

    def _is_count(self, e, f):
        if e.op == 'name':
            key = (f.name, e.name) if f is not None and e.name in f.locals else e.name
            if key in self.count_vars:
                return True
            return f is not None and (f.name, e.name) in self.count_fn_vars
        return self._count_call(e, f)

    def _count_term(self, e, f):
        if e.op not in CMP_OPS or len(e.kids) != 2:
            return None
        a, b = e.kids
        cmp = CMP_OPS[e.op]
        if b.op == 'int' and self._is_count(a, f):
            n = b.value
            fn = lambda c: cmp(c, n)
        elif a.op == 'int' and self._is_count(b, f):
            n = a.value
            fn = lambda c: cmp(n, c)
        else:
            return None
        mp = set(fn(c) for c in range(2, 25))
        return mp.pop() if len(mp) == 1 and fn(1) not in mp else None

    def term(self, e, f):
        if e.op == 'call' and not e.kids:
            if e.name == R_NATIVE:
                return 'call', False
            v = self.alias_funcs.get(e.name)
            if v is not None and (f is None or e.name not in f.locals):
                return 'call', v
        elif e.op == 'name':
            if e.name == FLAG and (f is None or e.name not in f.locals):
                return 'flag', False
            key = (f.name, e.name) if f is not None and e.name in f.locals else e.name
            v = self.alias_vars.get(key)
            if v is not None:
                return 'var', v
        elif e.op in CMP_OPS and (self.count_vars or self.count_fn_vars or self.slot_funcs or self.player_forces):
            v = self._count_term(e, f)
            if v is not None:
                return 'count', v
        return None

    def detection(self, terms, f):
        return ', '.join(self._detections(terms, f))

    def _detections(self, terms, f, seen=None):
        out = []
        seen = set() if seen is None else seen
        for x, _mp in terms:
            kind = (self.term(x, f) or ('call',))[0]
            if kind == 'flag':
                ds = [D_FLAG]
            elif kind == 'count':
                ds = [D_COUNT]
            elif x.op == 'call' and x.name == R_NATIVE:
                ds = [D_RELOAD]
            else:
                key = x.name if kind == 'call' or x.name not in f.locals else (f.name, x.name)
                ds = []
                if key not in seen:
                    seen.add(key)
                    if kind == 'call' and x.name in self.funcs:
                        g = self.funcs[x.name]
                        src = [(e, g) for s in _deep(g.body) if s.op == 'return' for e in s.exprs]
                    else:
                        src = [(e, g) for e, g in self.sets.get(key, ()) if e is not None]
                    for e, g in src:
                        ds += [d for d in self._detections(self.terms_in(e, g), g, seen) if d not in ds]
                ds = ds or [D_RELOAD]
            out += [d for d in ds if d not in out]
        return out

    def terms_in(self, e, f):
        out = []
        stack = [e]
        while stack:
            x = stack.pop()
            t = self.term(x, f)
            if t is not None:
                out.append((x, t[1]))
            else:
                stack.extend(reversed(x.kids))
        return out

    def value(self, e, f, sp):
        t = self.term(e, f)
        if t is not None:
            if not sp:
                return t[1]
            return None if t[0] == 'var' else (not t[1])
        op = e.op
        if op == 'bool':
            return e.value
        if op == 'not':
            v = self.value(e.kids[0], f, sp)
            return None if v is None else not v
        if op in ('and', 'or', '==', '!='):
            a, b = self.value(e.kids[0], f, sp), self.value(e.kids[1], f, sp)
            if op == 'and':
                return False if (a is False or b is False) else (True if (a and b) else None)
            if op == 'or':
                return True if (a is True or b is True) else (False if (a is False and b is False) else None)
            if a is None or b is None:
                return None
            return (a == b) if op == '==' else (a != b)
        return None

    def _decided(self, e, f):
        sp, mp = self.value(e, f, True), self.value(e, f, False)
        return mp if (sp is not None and mp is not None and sp != mp) else None

    def _returns(self, body, f, sp):
        for s in [x for x in body if x.op != 'comment']:
            if s.op == 'return':
                return self.value(s.exprs[0], f, sp) if len(s.exprs) == 1 else None
            if s.op != 'if':
                return None
            for cond, b in s.branches:
                v = True if cond is None else self.value(cond, f, sp)
                if v is None:
                    return None
                if v:
                    if [x for x in b if x.op != 'comment']:
                        return self._returns(b, f, sp)
                    break
        return None

    def _aliases(self):
        for _round in range(6):
            before = (dict(self.alias_funcs), dict(self.alias_vars))
            for f in self.funcs.values():
                if f.params or not f.boolean or [s for s in f.body if s.op == 'local']:
                    continue
                sp, mp = self._returns(f.body, f, True), self._returns(f.body, f, False)
                if sp is not None and mp is not None and sp != mp:
                    self.alias_funcs[f.name] = mp
            for key, values in self.sets.items():
                init = None if isinstance(key, tuple) else self.globals.get(key)
                mp, ok = None, True
                decided = []
                for e, f in values + ([(init, None)] if init is not None else []):
                    if e is None:
                        continue
                    d = self._decided(e, f) if e.op != 'bool' else None
                    if d is not None:
                        decided.append(d)
                if not decided or len(set(decided)) != 1:
                    continue
                mp = decided[0]
                if not isinstance(key, tuple) and init is None and mp is not False:
                    continue
                for e, f in values + ([(init, None)] if init is not None else []):
                    if e is None:
                        ok = ok and mp is False
                    elif e.op == 'bool':
                        ok = ok and e.value == mp
                    else:
                        ok = ok and self._decided(e, f) == mp
                if ok:
                    self.alias_vars[key] = mp
            if (dict(self.alias_funcs), dict(self.alias_vars)) == before:
                break

    @property
    def triggers(self):
        if self._triggers is None:
            self._triggers = self._trigger_actions()
        return self._triggers

    def _trigger_actions(self):
        out = {}
        for f in self.units:
            for s in self._deep_of(f):
                for x in _flat(s):
                    if x.op == 'call' and x.name == 'TriggerAddAction' and len(x.kids) == 2 and \
                            x.kids[0].op == 'name':
                        a = x.kids[1]
                        if a.op in ('ref', 'name') and a.name in self.funcs:
                            out.setdefault(x.kids[0].name, []).append(a.name)
                        elif a.op == 'func':
                            out.setdefault(x.kids[0].name, []).append(a)
        return out

    @property
    def trigger_conditions(self):
        if self._trig_conds is None:
            self._trig_conds = self._trigger_conditions()
        return self._trig_conds

    def _trigger_conditions(self):
        out = {}
        for f in self.units:
            for s in self._deep_of(f):
                for x in _flat(s):
                    if x.op == 'call' and x.name == 'TriggerAddCondition' and len(x.kids) == 2 and \
                            x.kids[0].op == 'name':
                        c = x.kids[1]
                        if c.op == 'call' and c.name == 'Condition' and len(c.kids) == 1:
                            c = c.kids[0]
                        if c.op in ('ref', 'name') and c.name in self.funcs:
                            out.setdefault(x.kids[0].name, []).append(c.name)
        return out

    def scan(self):
        sites, others = [], []
        for f in self.units:
            if f.name not in self.alias_funcs:
                self._scan_body(f, f.body, [], sites, others)
        self._probes(sites)
        self._trigger_locks(sites, others)
        self._flag_sites(sites)
        return sites, others

    def _flag_sites(self, sites):
        keys = []
        for site in sites:
            for key in site.get('_vars', ()):
                if key not in keys:
                    keys.append(key)
        for key in keys:
            for st, f in self.set_stmts.get(key, ()):
                if st.op in ('set', 'local') and st.exprs:
                    sites.append({'function': f.name, 'line': st.line, 'detection': D_RELOAD,
                                  'what': 'keeps the single player flag at its multiplayer value',
                                  '_set': st, '_mp': self.alias_vars[key]})

    def _trigger_locks(self, sites, others):
        for t, conds in self.trigger_conditions.items():
            acts = self.triggers.get(t) or []
            labels = set()
            for a in acts:
                if isinstance(a, str):
                    fa = self.funcs.get(a)
                    if fa is not None:
                        labels |= self._locks([fa.body], fa)
                else:
                    body = getattr(a, 'body', None)
                    if body is not None:
                        labels |= self._locks([body], F('', [], [], body, False, 0))
            if not (labels & PUNISH):
                continue
            for cname in conds:
                if self.alias_funcs.get(cname) is not False:
                    continue
                fc = self.funcs.get(cname)
                if fc is None:
                    continue
                rets = [s for s in fc.body if s.op == 'return']
                if len(rets) != 1 or not rets[0].exprs:
                    others.append({'function': cname, 'line': fc.line, 'kind': 'unfollowed', 'detection': D_FLAG})
                    continue
                st = rets[0]
                terms = self.terms_in(st.exprs[0], fc)
                if not terms:
                    continue
                if any(site.get('_ret') is st and site.get('function') == cname for site in sites):
                    continue
                what = ', '.join(lb for lb in LABEL_ORDER if lb in labels)
                sites.append({'function': cname, 'line': st.line, 'detection': ', '.join(self._detections(terms, fc)),
                              'what': what, '_ret': st, '_term': terms})

    def _probes(self, sites):
        for f in self.units:
            flat = self._deep_of(f)
            for i, s in enumerate(flat):
                c = s.exprs[0] if s.op == 'call' and s.exprs else None
                if c is None or c.op != 'call' or c.name != 'Cheat' or len(c.kids) != 1 or c.name in f.locals:
                    continue
                arg = c.kids[0]
                if arg.op == 'call' and arg.name == 'SubString' and len(arg.kids) == 3 and \
                        _int(arg.kids[1]) == 0 and _int(arg.kids[2]) == 0:
                    continue
                t = self._text(arg)
                if t is not None and t.strip().lower().startswith('exec-lua'):
                    continue
                if not (_reads_state(flat[:i]) and _reads_state(flat[i + 1:])):
                    continue
                labels = self._locks([flat[i + 1:]], f)
                if labels & PUNISH:
                    sites.append({'function': f.name, 'line': s.line, 'detection': D_CHEAT,
                                  'what': ', '.join(lb for lb in LABEL_ORDER if lb in labels), '_cheat': s})

    def _scan_body(self, f, body, path, sites, others):
        for k, s in enumerate(body):
            here = path + [(body, k)]
            if s.op == 'if':
                terms = [(i, self.terms_in(c, f)) for i, (c, _b) in enumerate(s.branches) if c is not None]
                terms = [(i, t) for i, t in terms if t]
                if terms:
                    self._decision(f, s, here, terms, sites, others)
            else:
                found = [t for e in _stmt_exprs(s) for t in self.terms_in(e, f)]
                found += [x for x in _flat(s) if x.op in ('ref', 'name') and
                          x.name in self.alias_funcs and x.name not in f.locals]
                if found and not self._alias_use(f, s):
                    bare = s.op == 'call' and s.exprs[0].op == 'call' and s.exprs[0].name == R_NATIVE
                    others.append({'function': f.name, 'line': s.line, 'kind': 'reload' if bare else 'unfollowed',
                                   'detection': ', '.join(self._detections(
                                       [t for t in found if isinstance(t, tuple)], f)) or D_RELOAD})
            for b in _stmt_bodies(s):
                self._scan_body(f, b, here, sites, others)
            if self.inline:
                for x in _flat(s):
                    if x.op == 'func':
                        self._scan_body(f, x.body, [], sites, others)

    def _alias_use(self, f, s):
        if s.op in ('set', 'local'):
            if s.name == FLAG and s.name not in f.locals:
                return True
            return ((f.name, s.name) if s.name in f.locals else s.name) in self.alias_vars
        return s.op == 'return' and f.name in self.alias_funcs

    def _taken(self, branches, f, sp):
        out, reach = [], 'yes'
        for cond, _body in branches:
            if reach == 'no':
                out.append('no')
                continue
            v = True if cond is None else self.value(cond, f, sp)
            if v is True:
                out.append(reach)
                reach = 'no'
            elif v is False:
                out.append('no')
            else:
                out.append('maybe')
                reach = 'maybe'
        return out

    def _decision(self, f, s, path, terms, sites, others):
        branches = list(s.branches)
        if branches[-1][0] is not None:
            branches.append((None, []))
        tsp, tmp = self._taken(branches, f, True), self._taken(branches, f, False)
        regions = [b for (_c, b), a, m in zip(branches, tsp, tmp) if m == 'no' and a != 'no']
        mp_live = [b for (_c, b), m in zip(branches, tmp) if m != 'no']
        sp_live = [b for (_c, b), a in zip(branches, tsp) if a != 'no']
        if mp_live and all(_exits(b) for b in mp_live) and any(not _exits(b) for b in sp_live):
            body, k = path[-1]
            regions.append(body[k + 1:])
        found = self._detections([t for _i, ts in terms for t in ts], f)
        use = {'function': f.name, 'line': s.line, 'detection': ', '.join(found)}
        if not regions:
            use['kind'] = 'branch' if tsp == tmp else 'unfollowed'
            others.append(use)
            return
        labels = self._locks(regions, f)
        what = ', '.join(lb for lb in LABEL_ORDER if lb in labels)
        lock = bool(labels & PUNISH) or (self._only_message(regions, f) and self._lock_message)
        if lock and found == [D_COUNT] and not labels & set((SP_MESSAGE, CRASH, FREEZE, CHEAT_GUARD)):
            lock = False
        if lock:
            use.update({'what': what, '_stmt': s, '_terms': terms})
            vars_ = []
            for _i, ts in terms:
                for x, _mp in ts:
                    t = self.term(x, f)
                    if t is not None and t[0] == 'var':
                        key = (f.name, x.name) if x.name in f.locals else x.name
                        if key in self.alias_vars and key not in vars_:
                            vars_.append(key)
            if vars_:
                use['_vars'] = vars_
            sites.append(use)
        else:
            use['kind'] = 'branch'
            if what:
                use['what'] = what
            others.append(use)

    def _text(self, e):
        if e.op != 'str' or not isinstance(e.value, str):
            return None
        m = RX_TRIGSTR.match(e.value)
        return self.strings.get(int(m.group(1)), '') if m else e.value

    def _locks(self, regions, f, texts=None, arm=True):
        labels = set()
        self._lock_message = False
        seen = set()
        off, on, save_text = [], [], []

        def follow(name, depth):
            if depth < FOLLOW_DEPTH and name in self.funcs and name not in seen:
                seen.add(name)
                visit(self.funcs[name].body, depth + 1, self.funcs[name])

        def visit(body, depth, fn):
            for st in _deep(body):
                if st.op == 'set' and st.name not in fn.locals and RX_SAVE_NAME.search(st.name):
                    labels.add(SAVE_FLAG)
                elif st.op == 'loop' and self.lang == 'jass' and not _leaves(st.body):
                    labels.add(FREEZE)
                for x in _flat(st):
                    if x.op == 'call':
                        if texts is not None:
                            texts.extend(t for t in map(self._text, x.kids) if t)
                        if x.name in ENDS:
                            labels.add(ENDS[x.name])
                            for a in x.kids:
                                t = self._text(a)
                                if t and RX_SINGLE.search(t):
                                    labels.add(SP_MESSAGE)
                                    self._lock_message = self._lock_message or bool(RX_LOCK_MESSAGE.search(t))
                        elif x.name == 'Player' and len(x.kids) == 1 and (_int(x.kids[0]) or 0) < 0:
                            labels.add(CRASH)
                        elif x.name in TRIGGER_OFF and len(x.kids) == 1 and x.kids[0].op == 'name':
                            off.append(x.kids[0].name)
                        elif x.name == TRIGGER_ON and arm and len(x.kids) == 1 and x.kids[0].op == 'name':
                            on.append(x.kids[0].name)
                        elif x.name == RENAME:
                            labels.add('renames the players')
                        elif x.name in MESSAGES:
                            for a in x.kids:
                                t = self._text(a)
                                if t and RX_SAVE_TEXT.search(t):
                                    save_text.append(t)
                                if t and RX_SINGLE.search(t):
                                    labels.add(SP_MESSAGE)
                                    self._lock_message = self._lock_message or bool(RX_LOCK_MESSAGE.search(t))
                        elif x.name in EXECUTORS and x.kids and x.kids[0].op == 'name':
                            for target in self.triggers.get(x.kids[0].name, ()):
                                if isinstance(target, str):
                                    follow(target, depth)
                                else:
                                    visit(target.body, depth, fn)
                        elif x.name == 'ExecuteFunc' and x.kids and self._text(x.kids[0]):
                            follow(self._text(x.kids[0]), depth)
                        elif x.name == 'PauseGameOn' or (x.name == 'PauseGame' and len(x.kids) == 1 and
                                                          x.kids[0].op == 'bool' and x.kids[0].value):
                            labels.add(FREEZE)
                        elif x.name in self.funcs and x.name not in fn.locals:
                            follow(x.name, depth)
                    elif x.op == 'ref' or (x.op == 'name' and self.lang == 'lua' and x.name not in fn.locals):
                        follow(x.name, depth)
                    elif x.op == 'func':
                        visit(x.body, depth, fn)
                    elif x.op == 'other' and x.name == '/' and len(x.kids) == 2 and _int(x.kids[1]) == 0:
                        labels.add(CRASH)

        for b in regions:
            visit(b, 0, f)
        for name in off:
            actions = [a for a in self.triggers.get(name, ()) if isinstance(a, str)]
            if save_text or RX_SAVE_NAME.search(name) or any(RX_SAVE_NAME.search(a) for a in actions):
                labels.add(NO_SAVE)
        if on and self._cheat_guard(on):
            labels.add(CHEAT_GUARD)
        return labels

    def _cheat_guard(self, names):
        keep = self._lock_message
        try:
            for name in dict.fromkeys(names):
                for a in self.triggers.get(name, ()):
                    fn = self.funcs[a] if isinstance(a, str) else F('', [], [], a.body, False, 0)
                    texts = []
                    labels = self._locks([fn.body], fn, texts=texts, arm=False)
                    if labels & frozenset(ENDS.values()) and any(RX_CHEAT_CODE.search(t) for t in texts):
                        return True
        finally:
            self._lock_message = keep
        return False

    def _only_message(self, regions, f):
        for b in regions:
            for st in _deep(b):
                if st.op in ('comment', 'loop', 'exitwhen', 'if'):
                    pass
                elif st.op in ('set', 'local'):
                    if st.name not in f.locals:
                        return False
                elif st.op != 'call':
                    return False
                for x in _flat(st):
                    if x.op in ('call', 'func', 'ref') and (x.op != 'call' or x.name not in QUIET):
                        return False
        return True


def _result(language=None, file=None):
    return {'found': False, 'language': language, 'file': file, 'sites': [], 'other_uses': [], 'notes': [],
            'reason': None}


def _analyze(text, language, strings=None, tree=None):
    res = _result(language)
    if not _has_lock_candidate(text):
        return res, [], tree
    enabled = gc.isenabled()
    gc.disable()
    try:
        try:
            if tree is None:
                tree = jass_ast.parse(text) if language == 'jass' else lua_ast.parse(text)
            ir = _jass_ir(tree) if language == 'jass' else _lua_ir(tree)
        except (jass_ast.JassSyntaxError, lua_ast.LuaSyntaxError) as e:
            res['reason'] = 'The script does not parse (%s).' % e
            return res, [], None
        an = _Analysis(ir, language, strings)
        sites, others = an.scan()
    finally:
        if enabled:
            gc.enable()
    sites.sort(key=lambda x: x['line'])
    res['sites'] = [dict((k, v) for k, v in x.items() if not k.startswith('_')) for x in sites]
    res['other_uses'] = others
    res['found'] = bool(sites)
    if sites and not any('_cheat' in x for x in sites) and _has_cheat_call(text):
        res['notes'].append('The script also calls Cheat(), another test that works only in single player; it is '
                            'left as it is.')
    return res, sites, tree


def analyze(text, language, strings=None, tree=None, stream=None):
    nat = single_player_native.load_data()
    if nat is not None and language in ('jass', 'lua'):
        if not _has_lock_candidate(text):
            return _result(language)
        out = None
        if language == 'jass':
            got = jass_ast.native_stream_info_cached(text)
            if got is not None:
                cached_stream, latin = got
                if stream is None or stream is cached_stream or stream == cached_stream:
                    stream = cached_stream
                if not latin or text.isascii():
                    try:
                        text.encode('utf-8')
                        valid = True
                    except UnicodeEncodeError:
                        valid = False
                    if valid:
                        out = nat.analyze_stream(stream, strings)
        if out is None:
            out = nat.analyze(text, language, strings)
        if out is not None:
            notes = []
            if out['sites'] and not out['cheat'] and _has_cheat_call(text):
                notes.append('The script also calls Cheat(), another test that works only in single player; it is '
                             'left as it is.')
            return {'found': out['found'], 'language': language, 'file': None, 'sites': out['sites'],
                    'other_uses': out['other_uses'], 'notes': notes, 'reason': None}
    return _analyze(text, language, strings, tree)[0]


def script_of(a):
    j_name = j = None
    for n in JASS_FILES:
        b = unprotect._read(a, n)
        if b is not None:
            j_name, j = n, b
            break
    lang = unprotect.language_from_w3i(unprotect._read(a, 'war3map.w3i'))
    out = {'language': None, 'file': None, 'bytes': None, 'copies': [], 'compiled': False}
    if a.find(LUA_FILE) and (lang == 1 or j is None):
        out.update({'language': 'lua', 'file': LUA_FILE, 'bytes': unprotect._read(a, LUA_FILE)})
    elif j is not None:
        compiled = (len(j) < 450 and bool((a.find('kkmap.jc') or a.find('kkmap.jc1')))) or unprotect.script_j2b(a, j)
        copies = [n for n in JASS_FILES if n != j_name and a.find(n) and unprotect._read(a, n) == j]
        out.update({'language': 'jass', 'file': j_name, 'bytes': j, 'copies': copies, 'compiled': bool(compiled)})
    return out


def read_map(path):
    a = map_context.opens(path)

    def build():
        sc = script_of(a)
        raw = unprotect._read(a, 'war3map.wts')
        nat = single_player_native.load_data()
        strings = nat.wts_strings(raw) if nat is not None else None
        if strings is None:
            strings = object_names.strings(raw)
        return sc, strings

    sc, strings = map_context.memo(a, 'single_player.read_map', build)
    out = dict(sc)
    if isinstance(out.get('copies'), list):
        out['copies'] = list(out['copies'])
    return a, out, strings


def _find(path):
    try:
        a, sc, strings = read_map(path)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        res = _result()
        res['reason'] = 'The map cannot be read (%s).' % unprotect._error(e)
        return res, [], None, None, None, None, None
    res = _result(sc['language'], sc['file'])
    if sc['language'] is None:
        res['reason'] = 'The map has no script.'
    elif sc['bytes'] is None:
        res['reason'] = 'The script cannot be read.'
    elif sc['compiled']:
        res['reason'] = 'The script is compiled (the KK platform bytecode), so it cannot be checked.'
    if res['reason']:
        return res, [], None, None, sc, a, strings
    text = sc['bytes'].decode('utf-8', 'surrogateescape')
    out, sites, tree = _analyze(text, sc['language'], strings)
    out['file'] = sc['file']
    files = _file_locks(a, text, strings)
    if files:
        sites = sites + files
        out['sites'] = sorted(
            out['sites'] + [dict((k, v) for k, v in x.items() if not k.startswith('_')) for x in files],
            key=lambda x: x['line'],
        )
        out['found'] = True
    return out, sites, tree, text, sc, a, strings


RX_PRELOADER = re.compile(r'(?<![\w.])Preloader\s*\(\s*"((?:[^"\\\n]|\\.)*)"\s*\)')
RX_FUNC_AT = re.compile(r'^[ \t]*(?:local[ \t]+)?(?:constant[ \t]+)?function[ \t]+([A-Za-z_][\w.:]*)', re.M)
RX_EMPTY_HEAD = re.compile(
    r'(?im)^[ \t]*function[ \t]+[A-Za-z_]\w*[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t\r]*$'
)
RX_ENDFUNC = re.compile(r'(?im)^[ \t]*endfunction\b')
PRELOAD_FILE_MAX = 1 << 20


def _literal(lit):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t', 'r': '\r'}.get(m.group(1), m.group(1)), lit)


def _file_locks(a, text, strings=None, read=None):
    if 'Preloader' not in text:
        return []
    out = []
    for m in RX_PRELOADER.finditer(text):
        name = _literal(m.group(1))
        raw = (read(name) if read else unprotect._read(a, name)) if name else None
        if not raw or len(raw) > PRELOAD_FILE_MAX or b'\0' in raw[:1024]:
            continue
        ftext = raw.decode('utf-8', 'surrogateescape')
        if not RX_ANY.search(ftext):
            continue
        _res, fsites, ftree = _analyze(ftext, 'jass', strings)
        if not fsites:
            continue
        funcs = RX_FUNC_AT.findall(text, 0, m.start())
        labels = []
        for x in fsites:
            labels += [w for w in x['what'].split(', ') if w and w not in labels]
        out.append({'function': funcs[-1] if funcs else None, 'line': text.count('\n', 0, m.start()) + 1,
                    'detection': 'a file read by Preloader (%s)' % name, 'what': ', '.join(labels), 'file': name,
                    '_file_text': ftext, '_file_bytes': raw, '_file_sites': fsites, '_file_tree': ftree})
    return out


def find(path):
    return _find(path)[0]


class _Refused(Exception):
    pass


def _wrapped(term_text, mp):
    return '(' + term_text + (' or true)' if mp else ' and false)')


def _emptied(code_text):
    return 'SubString(' + code_text + ',0,0)'


def _jass_toks(e):
    t = type(e)
    if t is jass_ast.Name:
        return [e.name]
    if t is jass_ast.Literal:
        return [e.text]
    if t is jass_ast.FuncRef:
        return ['function', e.name]
    if t is jass_ast.Paren:
        x = _jass_toks(e.inner)
        return None if x is None else ['('] + x + [')']
    if t is jass_ast.Unary:
        x = _jass_toks(e.operand)
        return None if x is None else [e.op] + x
    if t is jass_ast.Binary:
        a, b = _jass_toks(e.left), _jass_toks(e.right)
        return None if a is None or b is None else a + [e.op] + b
    if t is jass_ast.Call:
        out = [e.name, '(']
        for k, a in enumerate(e.args):
            x = _jass_toks(a)
            if x is None:
                return None
            out += ([','] if k else []) + x
        return out + [')']
    if t is jass_ast.Index:
        x = _jass_toks(e.index)
        base = e.base.name if type(e.base) is jass_ast.Name else e.base
        return None if x is None or not isinstance(base, str) else [base, '['] + x + [']']
    return None


def _lua_toks(e):
    t = type(e)
    if t is lua_ast.Name:
        return [e.name]
    if t is lua_ast.Literal:
        return None if e.text is None else [e.text]
    if t is lua_ast.Paren:
        x = _lua_toks(e.inner)
        return None if x is None else ['('] + x + [')']
    if t is lua_ast.Unary:
        x = _lua_toks(e.operand)
        return None if x is None else [e.op] + x
    if t is lua_ast.Binary:
        a, b = _lua_toks(e.left), _lua_toks(e.right)
        return None if a is None or b is None else a + [e.op] + b
    if t is lua_ast.Call:
        out = None if e.method is not None else _lua_toks(e.func)
        if out is None:
            return None
        out = out + ['(']
        for k, a in enumerate(e.args):
            x = _lua_toks(a)
            if x is None:
                return None
            out += ([','] if k else []) + x
        return out + [')']
    if t is lua_ast.Index:
        b = _lua_toks(e.base)
        if b is None:
            return None
        if e.dot:
            return b + ['.', e.key.value] if isinstance(e.key.value, str) else None
        k = _lua_toks(e.key)
        return None if k is None else b + ['['] + k + [']']
    return None


def _find_seq(toks, seq, start, stop):
    n = len(seq)
    for j in range(start, stop - n + 1):
        if all(toks[j + k][0] == seq[k] for k in range(n)):
            if n == 1 and j + 1 < len(toks) and (toks[j + 1][0] in ('(', '[', '.', ':') or
                                                 toks[j + 1][0][:1] in ('"', "'", '{')):
                continue
            if j > 0 and toks[j - 1][0] in ('.', ':'):
                continue
            return j
    return -1


def _call_args(toks, start, stop, name='Cheat'):
    for j in range(start, stop - 1):
        if toks[j][0] == name and toks[j + 1][0] == '(' and (j == 0 or toks[j - 1][0] not in ('function', '.', ':')):
            depth = 0
            for k in range(j + 1, stop):
                if toks[k][0] == '(':
                    depth += 1
                elif toks[k][0] == ')':
                    depth -= 1
                    if depth == 0:
                        return (j + 2, k - 1) if k > j + 2 else None
            return None
    return None


def _jass_tokens(line):
    out, pos = [], 0
    for tok in jass_ast.tokenize(line):
        while pos < len(line) and line[pos] in ' \t﻿':
            pos += 1
        if not line.startswith(tok, pos):
            return None
        out.append((tok, pos, pos + len(tok)))
        pos += len(tok)
    return out


def _jass_spans(line, terms):
    toks = _jass_tokens(line)
    words = [t for t, _s, _e in toks or ()]
    if not words or words[0] not in ('if', 'elseif') or 'then' not in words:
        return None
    stop, cur, spans = words.index('then'), 1, []
    for x, mp in terms:
        seq = _jass_toks(x.node)
        j = -1 if seq is None else _find_seq(toks, seq, cur, stop)
        if j < 0:
            return None
        spans.append((toks[j][1], toks[j + len(seq) - 1][2], mp))
        cur = j + len(seq)
    return spans


def _patch_jass(text, sites):
    parts = re.split(r'(\r\n|\r|\n)', text)
    lines = parts[0::2]
    edits = {}
    for site in sites:
        if '_cheat' in site:
            ln = site['_cheat'].line
            toks = _jass_tokens(lines[ln - 1]) if 0 < ln <= len(lines) else None
            args = _call_args(toks, 0, len(toks)) if toks else None
            if args is None:
                raise _Refused('The Cheat call at line %d could not be matched to its text.' % ln)
            edits.setdefault(ln - 1, (site['function'], []))[1].append((toks[args[0]][1], toks[args[1]][2], None))
            continue
        if '_set' in site:
            st = site['_set']
            ln = st.line
            toks = _jass_tokens(lines[ln - 1]) if 0 < ln <= len(lines) else None
            toks = [t for t in (toks or ()) if not t[0].startswith('//') and not t[0].startswith('/*')]
            words = [t for t, _s, _e in toks]
            if not toks or words[0] not in ('set', 'local') or '=' not in words:
                raise _Refused('The assignment at line %d could not be matched to its text.' % ln)
            eq = words.index('=')
            if eq + 1 >= len(toks):
                raise _Refused('The assignment at line %d has no value.' % ln)
            edits.setdefault(ln - 1, (site['function'], []))[1].append(
                (toks[eq + 1][1], toks[-1][2], site['_mp']))
            continue
        if '_ret' in site:
            st = site['_ret']
            ln = st.line
            toks = _jass_tokens(lines[ln - 1]) if 0 < ln <= len(lines) else None
            words = [t for t, _s, _e in toks] if toks else []
            if not toks or words[0] != 'return':
                raise _Refused('The return at line %d could not be matched to its text.' % ln)
            cur = 1
            for x, mp in site['_term']:
                seq = _jass_toks(x.node)
                j = -1 if seq is None else _find_seq(toks, seq, cur, len(toks))
                if j < 0:
                    raise _Refused('The return at line %d could not be matched to its text.' % ln)
                edits.setdefault(ln - 1, (site['function'], []))[1].append(
                    (toks[j][1], toks[j + len(seq) - 1][2], mp))
                cur = j + len(seq)
            continue
        node = site['_stmt'].node
        for k, terms in site['_terms']:
            ln = node.branch_lines[k]
            spans = _jass_spans(lines[ln - 1], terms) if 0 < ln <= len(lines) else None
            if spans is None:
                raise _Refused('The condition at line %d could not be matched to its text.' % ln)
            edits.setdefault(ln - 1, (site['function'], []))[1].extend(spans)
    changes = []
    for i in sorted(edits):
        fn, spans = edits[i]
        before = line = lines[i]
        for start, end, mp in sorted(spans, reverse=True):
            line = line[:start] + (_emptied(line[start:end]) if mp is None else _wrapped(line[start:end], mp)) + \
                line[end:]
        lines[i] = line
        changes.append({'function': fn, 'line': i + 1, 'before': before.strip(), 'after': line.strip()})
    parts[0::2] = lines
    return ''.join(parts), changes


def _lua_conditions(kinds, texts, offs, start, end):
    i = bisect.bisect_left(offs, start)
    if i >= len(kinds) or kinds[i] != 'if':
        return None
    ranges, depth, head = [], 0, None
    for j in range(i, len(kinds)):
        if offs[j] >= end:
            break
        k = kinds[j]
        if k in ('if', 'function', 'do', 'repeat'):
            depth += 1
            if depth == 1:
                head = j + 1
        elif k in ('end', 'until'):
            depth -= 1
            if depth == 0:
                break
        elif depth == 1 and k == 'elseif':
            head = j + 1
        elif depth == 1 and k == 'else':
            ranges.append(None)
        elif depth == 1 and k == 'then' and head is not None:
            ranges.append((head, j))
            head = None
    return ranges


def _patch_lua(text, sites):
    kinds, texts, lines, offs = lua_ast._lex(text)[:4]
    toks = [(t, o, o + len(t)) for t, o in zip(texts, offs)]
    edits, changes = [], []
    for site in sites:
        if '_cheat' in site:
            node = site['_cheat'].node
            a = bisect.bisect_left(offs, node.span[0]) if node.span else 0
            b = bisect.bisect_left(offs, node.span[1]) if node.span else 0
            args = _call_args(toks, a, b)
            if args is None or any(text[s:e] != t for t, s, e in toks[args[0]:args[1] + 1]):
                raise _Refused('The Cheat call at line %d could not be matched to its text.' % node.line)
            edits.append((toks[args[0]][1], toks[args[1]][2], None, site['function'], lines[args[0]]))
            continue
        if '_set' in site:
            st = site['_set']
            node = st.node
            a = bisect.bisect_left(offs, node.span[0]) if node.span else 0
            b = bisect.bisect_left(offs, node.span[1]) if node.span else 0
            eq = next((j for j in range(a, b) if toks[j][0] == '='), -1)
            if not node.span or eq < 0 or eq + 1 >= b:
                raise _Refused('The assignment at line %d could not be matched to its text.' % node.line)
            edits.append((toks[eq + 1][1], toks[b - 1][2], site['_mp'], site['function'], lines[a]))
            continue
        if '_ret' in site:
            st = site['_ret']
            node = st.node
            a = bisect.bisect_left(offs, node.span[0]) if node.span else 0
            b = bisect.bisect_left(offs, node.span[1]) if node.span else 0
            if not node.span or a >= len(toks) or toks[a][0] != 'return':
                raise _Refused('The return at line %d could not be matched to its text.' % node.line)
            cur = a + 1
            for x, mp in site['_term']:
                seq = _lua_toks(x.node)
                j = -1 if seq is None else _find_seq(toks, seq, cur, b)
                if j < 0 or any(text[s:e] != t for t, s, e in toks[j:j + len(seq)]):
                    raise _Refused('The return at line %d could not be matched to its text.' % node.line)
                edits.append((toks[j][1], toks[j + len(seq) - 1][2], mp, site['function'], lines[a]))
                cur = j + len(seq)
            continue
        node = site['_stmt'].node
        ranges = _lua_conditions(kinds, texts, offs, node.span[0], node.span[1]) if node.span else None
        if ranges is None or len(ranges) != len(node.branches):
            raise _Refused('The condition at line %d could not be matched to its text.' % node.line)
        for k, terms in site['_terms']:
            a, b = ranges[k]
            cur = a
            for x, mp in terms:
                seq = _lua_toks(x.node)
                j = -1 if seq is None else _find_seq(toks, seq, cur, b)
                if j < 0 or any(text[s:e] != t for t, s, e in toks[j:j + len(seq)]):
                    raise _Refused('The condition at line %d could not be matched to its text.' % lines[a])
                edits.append((toks[j][1], toks[j + len(seq) - 1][2], mp, site['function'], lines[a]))
                cur = j + len(seq)
    out = text
    for s, e, mp, _fn, _ln in sorted(edits, reverse=True):
        out = out[:s] + (_emptied(out[s:e]) if mp is None else _wrapped(out[s:e], mp)) + out[e:]
    for s, e, mp, fn, ln in sorted(edits):
        changes.append({'function': fn, 'line': ln, 'before': text[s:e],
                        'after': _emptied(text[s:e]) if mp is None else _wrapped(text[s:e], mp)})
    return out, changes


def _emptied_node(e, lang):
    if lang == 'jass':
        return jass_ast.Call('SubString', [e, jass_ast.Literal('integer', '0'), jass_ast.Literal('integer', '0')])
    return lua_ast.Call(lua_ast.Name('SubString'), [e, lua_ast.Literal('number', '0', 0),
                                                    lua_ast.Literal('number', '0', 0)])


def _wrap_nodes(e, targets, lang):
    mod = jass_ast if lang == 'jass' else lua_ast
    if id(e) in targets:
        mp = targets[id(e)]
        lit = mod.Literal('boolean', 'true' if mp else 'false') if lang == 'jass' else \
            mod.Literal('boolean', 'true' if mp else 'false', mp)
        return mod.Paren(mod.Binary('or' if mp else 'and', e, lit))
    t = type(e)
    if t is mod.Call:
        e.args = [_wrap_nodes(x, targets, lang) for x in e.args]
    elif t is mod.Paren:
        e.inner = _wrap_nodes(e.inner, targets, lang)
    elif t is mod.Unary:
        e.operand = _wrap_nodes(e.operand, targets, lang)
    elif t is mod.Binary:
        e.left, e.right = _wrap_nodes(e.left, targets, lang), _wrap_nodes(e.right, targets, lang)
    elif t is mod.Index:
        if lang == 'jass':
            e.index = _wrap_nodes(e.index, targets, lang)
        else:
            e.base, e.key = _wrap_nodes(e.base, targets, lang), _wrap_nodes(e.key, targets, lang)
    return e


RX_PJASS_LINE = re.compile(r'^\S+:\d+:\s*')


def _pjass(old_bytes, new_bytes):
    pj = jass_ast._load_pjass()
    if pj is None:
        return {'state': 'skipped', 'note': 'pjass was not found'}
    tmp = tempfile.mkdtemp(prefix='single_player_')
    try:
        res = []
        for tag, data in (('a', old_bytes), ('b', new_bytes)):
            src = os.path.join(tmp, tag + '.j')
            with open(src, 'wb') as fh:
                fh.write(data)
            ref = pj.game_scripts_dir(REF_30) or REF_30
            r = pj.run_action([(os.path.join(ref, 'common.j'), 'common.j'), (os.path.join(ref, 'blizzard.j'),
                         'blizzard.j'), (src, 'war3map.j')], tmp=os.path.join(tmp, tag))
            if r.get('missing') or (r['rc'] == 2 and not r['line_list']):
                return {'state': 'skipped', 'note': 'the game scripts (common.j, blizzard.j) were not found'}
            lines = [ln.replace(os.path.join(tmp, tag), '') for ln in r['line_list']]
            msgs = collections.Counter(RX_PJASS_LINE.sub('', ln) for ln in lines)
            res.append((r['rc'] == 0 and not r['error_list'] and not r['warnings'], (r['rc'], msgs),
                        'exit %d, %d errors, %d warnings, %d lines of output' % (
                            r['rc'], len(r['error_list']), len(r['warnings']), len(r['line_list']))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (ok_a, out_a, d_a), (ok_b, out_b, d_b) = res
    state = ('passed' if ok_b else 'failed') if ok_a else ('original_fails' if out_b == out_a else 'failed')
    return {'state': state, 'original': d_a, 'new': d_b}


def _change(text, language, sites, tree, strings):
    new, changes = (_patch_jass if language == 'jass' else _patch_lua)(text, sites)
    try:
        new_tree = jass_ast.parse(new) if language == 'jass' else lua_ast.parse(new)
    except (jass_ast.JassSyntaxError, lua_ast.LuaSyntaxError) as e:
        raise _Refused('The changed script does not parse (%s).' % e)
    for site in sites:
        if '_cheat' in site:
            call = site['_cheat'].node.call
            call.args[0] = _emptied_node(call.args[0], language)
            continue
        if '_set' in site:
            st = site['_set']
            mp = site['_mp']
            mod = jass_ast if language == 'jass' else lua_ast
            lit = mod.Literal('boolean', 'true' if mp else 'false') if language == 'jass' else \
                mod.Literal('boolean', 'true' if mp else 'false', mp)
            if language == 'jass':
                st.node.value = mod.Paren(mod.Binary('or' if mp else 'and', st.node.value, lit))
            else:
                st.node.values[0] = mod.Paren(mod.Binary('or' if mp else 'and', st.node.values[0], lit))
            continue
        if '_ret' in site:
            node = site['_ret'].node
            targets = dict((id(x.node), mp) for x, mp in site['_term'])
            if language == 'jass':
                node.value = _wrap_nodes(node.value, targets, language)
            else:
                node.values = [_wrap_nodes(v, targets, language) for v in node.values]
            continue
        node = site['_stmt'].node
        targets = dict((id(x.node), mp) for _k, terms in site['_terms'] for x, mp in terms)
        node.branches[:] = [(c if c is None else _wrap_nodes(c, targets, language), b) for c, b in node.branches]
    mod = jass_ast if language == 'jass' else lua_ast
    if mod.canonical(tree) != mod.canonical(new_tree):
        raise _Refused('The changed script is not the old one with only the conditions changed.')
    again = _analyze(new, language, strings, new_tree)[0]
    if again['found'] or again['reason']:
        raise _Refused('The changed script still ends the game in single player.')
    proof = {'parses': True, 'same_tree': True, 'sites_left': 0,
             'terms': sum(len(t) for s in sites for _k, t in s.get('_terms', ())) +
                      sum(len(s.get('_term', ())) for s in sites if '_ret' in s),
             'cheat_codes': sum(1 for s in sites if '_cheat' in s)}
    if language == 'jass':
        old_lines, new_lines = re.split(r'\r\n|\r|\n', text), re.split(r'\r\n|\r|\n', new)
        moved = [i + 1 for i, (x, y) in enumerate(zip(old_lines, new_lines)) if x != y]
        if len(old_lines) != len(new_lines) or moved != [c['line'] for c in changes]:
            raise _Refused('The changed script differs from the old one outside the conditions.')
        proof['lines_changed'] = len(moved)
    return new, changes, proof


def neutralize_file(text, strings=None):
    res, sites, tree = _analyze(text, 'jass', strings)
    if res['reason']:
        raise _Refused(res['reason'])
    if not sites:
        raise _Refused('The file holds no single player lock.')
    head = RX_EMPTY_HEAD.search(text)
    if head and len(RX_FUNC_AT.findall(text)) == 1 and len(RX_ENDFUNC.findall(text)) == 1:
        eol = '\r\n' if '\r\n' in text else '\n'
        new, how = head.group(0).strip() + eol + 'endfunction' + eol, 'emptied'
    else:
        new, _changes, _proof = _change(text, 'jass', sites, tree, strings)
        how = 'conditions'
    again = _analyze(new, 'jass', strings)[0]
    if again['found'] or again['reason']:
        raise _Refused('The neutralized file still ends the game in single player.')
    return new, how


def unlock_text(text, language='jass', strings=None, read=None):
    rep = {'state': None, 'reason': None, 'text': None, 'sites': [], 'changes': [], 'proof': {}, 'notes': [],
           'files': {}}

    def stop(state, why):
        rep['state'], rep['reason'] = state, why
        return rep

    res, sites, tree = _analyze(text, language, strings)
    rep['notes'] = res['notes']
    if res['reason']:
        return stop('refused', res['reason'])
    file_sites = _file_locks(None, text, strings, read) if read else []
    rep['sites'] = sorted(res['sites'] + [dict((k, v) for k, v in x.items() if not k.startswith('_'))
                                          for x in file_sites], key=lambda x: x['line'])
    if not sites and not file_sites:
        return stop('nothing', 'The map does not end the game in single player.')
    new, changes, proof = text, [], {'parses': True, 'same_tree': True, 'sites_left': 0, 'terms': 0, 'cheat_codes': 0}
    try:
        if sites:
            new, changes, proof = _change(text, language, sites, tree, strings)
        for x in file_sites:
            if x['file'] in rep['files']:
                continue
            ftext, how = neutralize_file(x['_file_text'], strings)
            rep['files'][x['file']] = (ftext.encode('utf-8', 'surrogateescape'), how)
            changes.append({'function': x['function'], 'line': x['line'], 'file': x['file'],
                            'before': 'Preloader("%s") runs a file that %s in single player' % (x['file'], x['what']),
                            'after': 'the file %s %s' % (x['file'], 'is an empty function' if how == 'emptied'
                                                         else 'has its conditions wrapped')})
    except _Refused as e:
        rep['files'] = {}
        return stop('refused', str(e))
    if rep['files']:
        proof['files'] = dict((n, h) for n, (_b, h) in rep['files'].items())
    rep.update({'text': new, 'changes': changes, 'proof': proof})
    return stop('done', None)


def unlock(path_in, path_out, progress=None):
    p = progress or _nothing
    rep = {'state': None, 'reason': None, 'language': None, 'file': None, 'sites': [], 'changes': [], 'proof': {},
           'notes': [], 'output': None}

    def stop(state, why):
        rep['state'], rep['reason'] = state, why
        return rep

    if os.path.normcase(os.path.abspath(path_out)) == os.path.normcase(os.path.abspath(path_in)):
        return stop('refused', 'The output must be a new file.')
    p('Reading the map')
    res, sites, tree, text, sc, a, strings = _find(path_in)
    rep.update({'language': res['language'], 'file': res['file'], 'sites': res['sites'], 'notes': res['notes']})
    if res['reason']:
        return stop('refused', res['reason'])
    if not sites:
        rep['lines'] = ['The map does not end the game in single player.']
        return stop('nothing', 'The map does not end the game in single player.')
    with unprotect.quiet():
        protected = a.is_malformed or mpqdoctor.virtual_tables(a) or mpqdoctor.is_sprotect(a)[0]
    if protected:
        return stop('refused', 'The archive is protected: remove the protection first.')
    p('Changing the script')
    file_sites = [x for x in sites if '_file_text' in x]
    sites = [x for x in sites if '_file_text' not in x]
    new, changes, proof = text, [], {'parses': True, 'same_tree': True, 'sites_left': 0, 'terms': 0, 'cheat_codes': 0}
    if sites:
        try:
            new, changes, proof = _change(text, sc['language'], sites, tree, strings)
        except _Refused as e:
            return stop('refused', str(e))
    file_out = {}
    for x in file_sites:
        if x['file'] in file_out:
            continue
        try:
            ftext, how = neutralize_file(x['_file_text'], strings)
        except _Refused as e:
            return stop('refused', 'The file %s: %s' % (x['file'], e))
        file_out[x['file']] = (ftext.encode('utf-8', 'surrogateescape'), how)
        changes.append({'function': x['function'], 'line': x['line'], 'file': x['file'],
                        'before': 'Preloader("%s") runs a file that %s in single player' % (x['file'], x['what']),
                        'after': 'the file %s %s' % (x['file'], 'is an empty function' if how == 'emptied'
                                                     else 'has its conditions wrapped')})
    if file_out:
        proof['files'] = dict((n, h) for n, (_b, h) in file_out.items())
    new_bytes = new.encode('utf-8', 'surrogateescape')
    rep['changes'], rep['proof'] = changes, proof
    if sites and sc['language'] == 'jass':
        p('Running pjass')
        try:
            proof['pjass'] = _pjass(sc['bytes'], new_bytes)
        except Exception as e:
            return stop('failed', 'pjass could not run (%s).' % (str(e) or type(e).__name__))
        if proof['pjass']['state'] == 'failed':
            return stop('refused', 'pjass does not accept the changed script (%s).' % proof['pjass']['new'])
    p('Writing the map')
    names = ([sc['file']] + sc['copies']) if sites else []
    writes = [(n, new_bytes) for n in names] + [(n, b) for n, (b, _h) in file_out.items()]
    part = unprotect._part(path_out)
    try:
        shutil.copyfile(path_in, part)
        no_room = []
        with unprotect.quiet():
            mpqadd.add_files(part, writes, all_entries=True, log=_nothing, no_slot=no_room)
        if no_room:
            raise RuntimeError('no room in the hash table for %s' % ', '.join(no_room))
        p('Checking the written map')
        b = unprotect._open(part)
        for n, want in writes:
            if unprotect._read(b, n) != want:
                raise RuntimeError('%s is not read back as written' % n)
        del b
        with unprotect.quiet():
            same = unprotect.check_content(path_in, part, exclude=[n for n, _w in writes])
        if same['different'] or same['missing_items']:
            raise RuntimeError('other files changed: %s' % ', '.join((same['different'] + same['missing_items'])[:5]))
        if _find(part)[0]['found']:
            raise RuntimeError('the written map still ends the game in single player')
        os.replace(part, path_out)
    except Exception as e:
        try:
            os.remove(part)
        except OSError:
            pass
        return stop('failed', 'The map could not be written (%s).' % unprotect._error(e))
    proof['map'] = {'script_read_back': bool(names), 'same_files': same['identical'], 'sites_left': 0}
    rep['state'], rep['output'] = 'done', os.path.abspath(path_out)
    return rep
