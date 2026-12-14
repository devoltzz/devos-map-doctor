# Writes the locals of the editor trigger functions as generated globals where that is the same program, so the trigger comes back as GUI.
import collections
import os
import re

from doctor.script import jass_ast


WAITS = frozenset(('TriggerSleepAction', 'PolledWait', 'TriggerWaitForSound', 'TriggerSyncReady', 'TriggerSyncStart',
                   'SyncSelections', 'WaitForSoundBJ', 'TriggerExecuteWait', 'QueuedTriggerDoneBJ'))
RUNNERS = frozenset(('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerEvaluate', 'TriggerExecuteBJ',
                     'TriggerExecuteWait', 'ExecuteFunc', 'QueuedTriggerAddBJ'))
DAMAGE = frozenset(('UnitDamageTarget', 'UnitDamagePoint', 'UnitDamageTargetBJ', 'UnitDamagePointLoc'))
LIFE = frozenset(('KillUnit', 'SetUnitState', 'SetWidgetLife', 'SetUnitLifeBJ', 'SetUnitLifePercentBJ',
                  'ExplodeUnitBJ', 'KillDestructable', 'SetDestructableLife', 'RemoveUnit')) | DAMAGE
ITEM = frozenset(('UnitAddItem', 'UnitAddItemById', 'UnitAddItemToSlotById', 'UnitAddItemByIdSwapped',
                  'UnitAddItemSwapped', 'UnitDropItemPoint', 'UnitDropItemSlot', 'UnitDropItemTarget',
                  'UnitRemoveItem', 'UnitRemoveItemSwapped', 'UnitRemoveItemFromSlot', 'UnitRemoveItemFromSlotSwapped',
                  'RemoveItem', 'UnitUseItem', 'UnitUseItemPoint', 'UnitUseItemTarget', 'SetItemPosition',
                  'UnitDropItemPointLoc', 'UnitDropItemSlotBJ', 'UnitDropItemTargetBJ', 'UnitUseItemPointLoc',
                  'UnitUseItemTargetBJ', 'UnitUseItemPointBJ'))
HERO = frozenset(('SetHeroLevel', 'SetHeroLevelBJ', 'AddHeroXP', 'AddHeroXPSwapped', 'SetHeroXP',
                  'UnitStripHeroLevel', 'SelectHeroSkill', 'UnitModifySkillPoints', 'ModifyHeroSkillPoints'))
SELECT = frozenset(('SelectUnit', 'SelectUnitSingle', 'SelectUnitForPlayerSingle', 'SelectUnitAdd', 'SelectUnitRemove',
                    'SelectGroupBJ', 'ClearSelection', 'SelectUnitAddForPlayer', 'SelectGroupForPlayerBJ'))
LINE_MAX = 259
SAVE_LAST = True
RING = 32767
ALL_FIRING = DAMAGE | LIFE | ITEM | HERO | SELECT
RX_ISSUE = re.compile(r'^Issue')
QUIET = ('CHAT', 'TIMER', 'PERIODIC', 'KEY', 'DIALOG', 'LEAVE_GAME', 'PLAYER_LEAVE', 'GAME_STATE', 'GAMESTATE', 'SAVE',
         'FRAME', 'SYNC', 'END_CINEMATIC', 'MOUSE', 'TRACKABLE', 'ARROW', 'ESCAPES', 'PLAYER_STATE', 'ALLIANCE',
         'VICTORY', 'DEFEAT', 'TIME_OF_DAY', 'UPGRADE', 'RESEARCH', 'TRAIN', 'CONSTRUCT', 'SUMMON', 'SELL',
         'ENTERREGION', 'LEAVEREGION', 'ENTERRECT', 'LEAVERECT', 'ENTER_REGION', 'LEAVE_REGION')
WAIT = 'a wait'
RX_VJASS_OPENER = re.compile(r'^[ \t]*(?:private[ \t]+|public[ \t]+)?(?:scope|library|library_once|struct|module|'
                             r'interface)\b', re.M)
RX_VJASS_OPENER_NEXT = re.compile(r'\n' + RX_VJASS_OPENER.pattern[1:])
RX_HOOK = re.compile(r'^[ \t]*hook[ \t]+(\w+)', re.M)
RX_WORD = re.compile(r'\b[A-Za-z_]\w*\b')
RX_BLOCK_FUNCTION = re.compile(r'^[ \t]*(?:(?:private|public|static|stub|constant)[ \t]+)*(?:function|method)[ \t]+'
                               r'(\w+)[ \t]+takes\b', re.M)
_GAME_NAMES = set()


def game_names():
    if not _GAME_NAMES:
        ref = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0')
        for name in ('common.j', 'blizzard.j', 'common.ai'):
            path = os.path.join(ref, name)
            if os.path.isfile(path):
                with open(path, encoding='latin-1') as f:
                    _GAME_NAMES.update(re.findall(r'^\s*(?:constant\s+)?(?:native|function)\s+(\w+)', f.read(), re.M))
    return _GAME_NAMES


class _Opaque(object):
    def __init__(self, text, blocks):
        all_lines = text.split('\n')
        self.lines = frozenset(k for a, b in blocks for k in range(a, b + 1))
        code = '\n'.join(all_lines[k] for k in sorted(self.lines))
        self.text = code
        self.names = frozenset(RX_WORD.findall(code))
        self.hooked = frozenset(RX_HOOK.findall(code))
        self.known = game_names()
        self.defined = frozenset(RX_BLOCK_FUNCTION.findall(code))

    def runs(self, name):
        return name in self.names and name not in self.defined

    def foreign(self, name, fs):
        return name in self.hooked or (name not in fs and name not in self.known)


def masked_text(text):
    if not RX_VJASS_OPENER.match(text) and not RX_VJASS_OPENER_NEXT.search(text):
        return text, None
    if _LAST[0] is not None and _LAST[0] == text and not isinstance(_LAST[1], BaseException):
        return _LAST[1][1], _LAST[1][2]
    try:
        jass_ast.parse(text)
        return text, None
    except jass_ast.JassSyntaxError:
        pass
    from doctor.triggers import trigger_restore
    blocks = []
    masked, n = trigger_restore.mascara_vjass(text, blocks)
    if not n:
        return text, None
    return masked, _Opaque(text, blocks)


_LAST = [None, None]
_FACTS = [None, None]


def _parse(text):
    if _LAST[0] is not None and _LAST[0] == text and not isinstance(_LAST[1], BaseException) and \
            _LAST[1][2] is None:
        return _LAST[1][0]
    forget()
    tree = jass_ast.parse_shared(text)
    _LAST[:] = [text, (tree, text, None)]
    return tree


def tolerant(text):
    if _LAST[0] is not None and _LAST[0] == text:
        if isinstance(_LAST[1], BaseException):
            raise _LAST[1]
        return _LAST[1]
    forget()
    try:
        out = jass_ast.parse_shared(text), text, None
    except jass_ast.JassSyntaxError as e:
        masked, opaque = masked_text(text)
        if opaque is None:
            _LAST[:] = [text, e]
            raise
        try:
            out = jass_ast.parse(masked), masked, opaque
        except Exception as e2:
            _LAST[:] = [text, e2]
            raise
    _LAST[:] = [text, out]
    return out


def forget():
    _LAST[:] = [None, None]
    _FACTS[:] = [None, None]


class _Facts(object):
    def __init__(self, tree):
        self.calls, self.refs, self.stmts = {}, {}, {}
        sets = []
        for f in tree.functions:
            calls, refs, stmts = [], [], []
            for n in jass_ast.walk(f):
                t = type(n)
                if t is jass_ast.Call:
                    calls.append(n)
                    refs.append(n)
                elif t is jass_ast.FuncRef:
                    refs.append(n)
                elif t is jass_ast.CallStmt:
                    stmts.append(n)
                elif t is jass_ast.SetStmt:
                    sets.append(n)
            self.calls[id(f)], self.refs[id(f)], self.stmts[id(f)] = calls, refs, stmts
        stored = collections.defaultdict(set)
        for f in tree.functions:
            for n in self.calls[id(f)]:
                if n.name in ('TriggerAddAction', 'TriggerAddCondition') and len(n.args) == 2:
                    t, a = n.args
                    t = t.base if type(t) is jass_ast.Index else t
                    if type(a) is jass_ast.Call and a.name in ('Condition', 'Filter') and a.args:
                        a = a.args[0]
                    if type(t) is jass_ast.Name and type(a) is jass_ast.FuncRef:
                        stored[t.name].add(a.name)
        holds = collections.defaultdict(set)
        for n in sets:
            if type(n.value) is jass_ast.Name and n.value.name in stored:
                t = n.target.base if type(n.target) is jass_ast.Index else n.target
                if type(t) is jass_ast.Name:
                    holds[t.name].add(n.value.name)
        self.stored, self.holds = stored, holds
        self.graphs, self.early = [], []


def _facts(tree):
    if _FACTS[0] is not tree:
        _FACTS[:] = [tree, _Facts(tree)]
    return _FACTS[1]


def _fcalls(tree, f):
    return _facts(tree).calls[id(f)]


def _first_endglobals(text, masked=None):
    lines = (masked if masked is not None else text).split('\n')
    return next((k for k, x in enumerate(lines) if re.match(r'^\s*endglobals\b', x)), None)


def firing(event):
    e = event.upper().replace('REGISTERENTER', 'ENTER').replace('REGISTERLEAVE', 'LEAVE')
    if 'ENTER' in e and ('REGION' in e or 'RECT' in e) or 'LEAVE' in e and ('REGION' in e or 'RECT' in e):
        return frozenset()
    if any(k in e for k in QUIET):
        return frozenset()
    if 'DAMAG' in e:
        return DAMAGE
    if 'DEATH' in e or 'DECAY' in e or 'LIFE' in e or 'STATE' in e:
        return LIFE
    if 'ITEM' in e:
        return ITEM
    if 'ORDER' in e or 'SPELL' in e or 'ATTACK' in e or 'CAST' in e or 'CHANNEL' in e or 'ACQUIRED' in e:
        return 'issue'
    if 'LEVEL' in e or 'SKILL' in e:
        return HERO
    if 'SELECT' in e:
        return SELECT
    return None


def _calls(node):
    for n in jass_ast.walk(node):
        if type(n) is jass_ast.Call:
            yield n


def _stored(tree):
    facts = _facts(tree)
    return facts.stored, facts.holds


def _targets(c, fs, stored, holds, opaque=None):
    out, unknown = set(), False
    if c.name in fs:
        out.add(c.name)
    a = c.args[0] if c.args else None
    if c.name == 'ExecuteFunc':
        if type(a) is jass_ast.Literal and a.kind == 'string' and a.text[1:-1] in fs:
            out.add(a.text[1:-1])
        else:
            unknown = True
    elif c.name in RUNNERS:
        base = a.base if type(a) is jass_ast.Index else a
        if type(base) is jass_ast.Name and (base.name in stored or base.name in holds) and not (
                opaque is not None and (opaque.runs(base.name) or
                                        any(opaque.runs(t) for t in holds.get(base.name, ())))):
            out |= stored.get(base.name, set())
            for t in holds.get(base.name, ()):
                out |= stored[t]
        else:
            unknown = True
    for x in c.args:
        if type(x) is jass_ast.FuncRef and x.name in fs:
            out.add(x.name)
        elif type(x) is jass_ast.FuncRef and opaque is not None:
            unknown = True
    if opaque is not None and opaque.foreign(c.name, fs):
        unknown = True
    return out, unknown


def graph(tree, opaque=None):
    facts = _facts(tree)
    for o, out in facts.graphs:
        if o is opaque:
            return out
    fs = dict((f.name, f) for f in tree.functions)
    stored, holds = facts.stored, facts.holds
    edges = collections.defaultdict(set)
    unresolved = set()
    for f in tree.functions:
        for n in facts.refs[id(f)]:
            if type(n) is jass_ast.FuncRef:
                if n.name in fs:
                    edges[f.name].add(n.name)
                elif opaque is not None:
                    unresolved.add(f.name)
                continue
            tg, unknown = _targets(n, fs, stored, holds, opaque)
            edges[f.name] |= tg
            if unknown:
                unresolved.add(f.name)
    facts.graphs.append((opaque, (edges, unresolved)))
    return edges, unresolved


def _closure_facts(fs, edges, unresolved, tree=None):
    calls_of = _calls if tree is None else (lambda f, _c=_facts(tree).calls: _c[id(f)])
    bits, facts = {}, {}
    for n, f in fs.items():
        facts[n] = 1 if n in unresolved else 0
        for c in calls_of(f):
            b = bits.get(c.name)
            if b is None:
                firing_call = c.name in ALL_FIRING or RX_ISSUE.match(c.name)
                b = bits[c.name] = 2 << sum(1 for x in bits.values() if x) if firing_call else 0
            facts[n] |= b
    rev = collections.defaultdict(list)
    for x, ys in edges.items():
        if x in facts:
            for y in ys:
                rev[y].append(x)
    work = [n for n, b in facts.items() if b]
    waiting = set(work)
    while work:
        y = work.pop()
        waiting.discard(y)
        mine = facts[y]
        for x in rev.get(y, ()):
            if mine & ~facts[x]:
                facts[x] |= mine
                if x not in waiting:
                    waiting.add(x)
                    work.append(x)
    names = dict((b, frozenset(n for n, x in bits.items() if x & b)) for b in set(facts.values()))
    return dict((n, names[b]) for n, b in facts.items()), dict((n, bool(b & 1)) for n, b in facts.items())


def _flatten(stmts, loops, out):
    for s in stmts:
        out.append((s, loops))
        if type(s) is jass_ast.IfStmt:
            for _c, body in s.branches:
                _flatten(body, loops, out)
        elif type(s) is jass_ast.LoopStmt:
            _flatten(s.body, loops + (id(s),), out)


def _own(s):
    if type(s) is jass_ast.LocalDecl:
        return [s.initializer] if s.initializer is not None else []
    if type(s) is jass_ast.IfStmt:
        return [c for c, _b in s.branches if c is not None]
    if type(s) is jass_ast.LoopStmt:
        return []
    return [s]


def _reads(s, name):
    for n in _own(s):
        for x in jass_ast.walk(n):
            if type(x) is jass_ast.Name and x.name == name and not (type(s) is jass_ast.SetStmt and x is s.target):
                return True
            if type(x) is jass_ast.Index and type(x.base) is jass_ast.Name and x.base.name == name and \
                    not (type(s) is jass_ast.SetStmt and x is s.target):
                return True
            if type(s) is jass_ast.SetStmt and type(s.target) is jass_ast.Index and x is s.target.index:
                for y in jass_ast.walk(x):
                    if type(y) is jass_ast.Name and y.name == name:
                        return True
    return False


def _mentions(s, names):
    for n in _own(s):
        for x in jass_ast.walk(n):
            if type(x) is jass_ast.Name and x.name in names:
                return True
    return False


def _trigger_of(name, idents):
    if not name.startswith('Trig_'):
        return None
    rest = name[5:]
    k = rest.rfind('_')
    while k > 0:
        if rest[:k] in idents:
            return rest[:k]
        k = rest.rfind('_', 0, k)
    return None


def _base36(n):
    digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    out = ''
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if not n:
            return out


def _reverse_reach(rev, starts):
    out, stack = set(), list(starts)
    while stack:
        x = stack.pop()
        for y in rev.get(x, ()):
            if y not in out:
                out.add(y)
                stack.append(y)
    return out


def _bare(e):
    while type(e) is jass_ast.Paren:
        e = e.inner
    return e


def _per_run(f, seq, danger, names=None):
    names = set(d.name for d in f.locals) if names is None else set(names)
    first = len(f.locals)
    points = {}
    for k, _loops, why, c in danger:
        s = seq[k][0]
        if type(s) not in (jass_ast.CallStmt, jass_ast.SetStmt):
            return 'kept: a dangerous call in a declaration or a condition'
        top = _bare(s.call if type(s) is jass_ast.CallStmt else s.value)
        if top is not c or k - first in points:
            return 'kept: a dangerous call inside an expression'
        if type(s) is jass_ast.SetStmt:
            t = s.target.base if type(s.target) is jass_ast.Index else s.target
            if type(t) is not jass_ast.Name:
                return 'kept: a local set from a dangerous call'
            if t.name in names:
                return ('kept: a local set from a dangerous call', t.name)
        if why == WAIT:
            a = _bare(c.args[0]) if c.name == 'TriggerSleepAction' and len(c.args) == 1 else None
            if type(s) is not jass_ast.CallStmt or type(a) is not jass_ast.Literal or a.kind not in ('integer', 'real'):
                return 'kept: a wait of no constant duration (PolledWait, computed, in a called function)'
            points[k - first] = 'wait'
        else:
            points[k - first] = 'sync'
    used = dict((o, any(_mentions(seq[j][0], names) for j in range(o + first + 1, len(seq))) or (
        seq[o + first][1] and any(set(seq[o + first][1]) & set(seq[j][1]) and _mentions(seq[j][0], names)
                                  for j in range(first, len(seq))))) for o in points)
    return dict((o, k) for o, k in points.items() if used[o])


def _entry(fname, conv, kept, points, tag, named, stack, compact=False):
    form = 'udg_%s%s' if compact else 'udg_%s_%s'
    if points is None:
        if not kept:
            return [(d.name, named(form % (d.name, tag)), d.type, d.is_array) for d in conv]
        entry = {'rename': [], 'kept': list(kept), 'decls': []}
        for d in conv:
            g = named(form % (d.name, tag))
            entry['rename'].append((d.name, g))
            entry['decls'].append((d.type, False, g, None))
        return entry
    if not stack and any(v == 'sync' for v in points.values()):
        stack[:] = [named('udg_LS', True), named('udg_LSP', True)]
    counter, inst = named(('udg_N%s' if compact else 'udg_N_%s') % tag), named(
        ('udg_I%s' if compact else 'udg_I_%s') % tag)
    entry = {'rename': [], 'alloc': (counter, inst), 'points': {}, 'stack': None, 'decls': [], 'kept': list(kept)}
    entry['decls'] += [('integer', False, counter, '0'), ('integer', False, inst, '0')]
    for d in conv:
        g = named(form % (d.name, tag))
        entry['rename'].append((d.name, '%s[%s]' % (g, inst)))
        entry['decls'].append((d.type, True, g, None))
    q = 0
    for o, kind in sorted(points.items()):
        if kind == 'sync':
            entry['points'][o] = ('sync',)
            entry['stack'] = tuple(stack)
        else:
            q += 1
            sep = '' if compact else '_'
            qv, qh, qt = (named('udg_%s%d%s%s' % (x, q, sep, tag)) for x in ('Q', 'Qh', 'Qt'))
            entry['points'][o] = ('wait', qv, qh, qt)
            entry['decls'] += [('integer', True, qv, None), ('integer', False, qh, '0'), ('integer', False, qt, '0')]
    return entry


def _move_of(entry):
    return sorted((x[0], x[1]) for x in entry) if isinstance(entry, list) else entry


def _globals_of(entry, local):
    if isinstance(entry, list):
        return [g for n, g, _t, _a in entry if n == local]
    return [r.split('[')[0] for n, r in entry['rename'] if n == local]


def plan(text, types=None, skip=()):
    tree, _masked, opaque = tolerant(text)
    fs = dict((f.name, f) for f in tree.functions)
    globals_ = set(g.name for g in tree.globals)
    idents = set(n[len('InitTrig_'):] for n in fs if n.startswith('InitTrig_'))
    stored, holds = _stored(tree)
    edges, unresolved = graph(tree, opaque)
    fires, unres = _closure_facts(fs, edges, unresolved, tree)
    rev = collections.defaultdict(set)
    for x, ys in edges.items():
        for y in ys:
            rev[y].add(x)
    direct_waits = set(n for n, f in fs.items() if any(c.name in WAITS or opaque is not None and
                                                        opaque.foreign(c.name, fs) for c in _fcalls(tree, f)))
    can_wait = direct_waits | _reverse_reach(rev, direct_waits)
    owner = dict((n, _trigger_of(n, idents)) for n in fs)
    order = dict((i, k) for k, i in enumerate(sorted(idents)))
    out, rep = {}, collections.Counter()
    taken = set(globals_)
    entries = set()
    if opaque is not None:
        taken |= opaque.names
        entries = set(n for n in fs if opaque.runs(n))
        for v in opaque.names:
            if not opaque.runs(v):
                continue
            entries |= stored.get(v, set())
            for t in holds.get(v, ()):
                entries |= stored.get(t, set())
        entries = entries | _reverse_reach(edges, entries)
    lines_of = text.split('\n')
    cache = {}

    def fresh(g):
        x, n = g, 2
        while x in taken:
            x = '%s%d' % (g, n)
            n += 1
        taken.add(x)
        return x

    stack = []
    for name, f in fs.items():
        def named(g, shared=False, _fn=name):
            k = (None if shared else _fn, g)
            if k not in cache:
                cache[k] = fresh(g)
            return cache[k]
        ident = owner.get(name)
        if ident is None or not f.locals or name in skip:
            continue
        if f.params:
            rep['kept: a function with parameters'] += len(f.locals)
            continue
        if name in entries:
            rep['kept: run by the raw vJass blocks'] += len(f.locals)
            continue
        back = _reverse_reach(rev, {name}) | {name}
        fire, issue, unknown = set(), False, False
        init = fs.get('InitTrig_' + ident)
        for c in (_fcalls(tree, init) if init is not None else ()):
            if not c.name.startswith(('TriggerRegister', 'BlzTriggerRegister')):
                continue
            x = firing(c.name + ' ' + ' '.join(y.name for y in jass_ast.walk(c) if type(y) is jass_ast.Name))
            if x is None:
                unknown = True
            elif x == 'issue':
                issue = True
            else:
                fire |= x

        def hits(calls):
            return any(x in fire or (issue or unknown) and RX_ISSUE.match(x) or unknown and x in ALL_FIRING
                       for x in calls)

        seq = [(d, ()) for d in f.locals]
        _flatten(f.body, (), seq)
        danger = []
        for k, (s, loops) in enumerate(seq):
            for nd in _own(s):
                for c in _calls(nd):
                    tg, unk = _targets(c, fs, stored, holds, opaque)
                    why = None
                    if c.name in WAITS or (c.name in can_wait and c.name not in RUNNERS) or (
                            opaque is not None and opaque.foreign(c.name, fs)):
                        why = WAIT
                    elif hits((c.name,)) or any(hits(fires.get(t, ())) for t in tg):
                        why = 'a call that fires its own event'
                    elif c.name in fs and c.name in back:
                        why = 'a call that comes back to it'
                    elif unk or any(unres.get(t) for t in tg):
                        why = 'a run of an unknown target'
                    elif any(t in back for t in tg):
                        why = 'a callback or run that comes back to it'
                    if why:
                        danger.append((k, loops, why, c))
        kept = collections.OrderedDict()
        for d in f.locals:
            if types is not None and d.type not in types:
                kept[d.name] = 'kept: type %s is no GUI variable' % d.type
            elif d.is_array:
                kept[d.name] = 'kept: an array local'
        live = collections.OrderedDict()
        for d in f.locals:
            if d.name in kept:
                continue
            for k, loops, why, _c in danger:
                if any(_reads(seq[j][0], d.name) for j in range(k + 1, len(seq))) or (
                        loops and any(set(loops) & set(seq[j][1]) and _reads(seq[j][0], d.name)
                                      for j in range(len(seq)))):
                    live[d.name] = why
                    break
        tag = 'L' + _base36(order[ident])
        span = lines_of[f.line - 1:min(f.end_line, len(lines_of))]
        long_before = max(len(x.strip()) for x in span) > LINE_MAX
        compact = False
        for _round in range(2 * len(f.locals) + 2):
            points = None
            if any(n not in kept for n in live):
                points = _per_run(f, seq, danger, set(d.name for d in f.locals if d.name not in kept))
                if isinstance(points, tuple):
                    kept[points[1]] = points[0]
                    continue
                if isinstance(points, str):
                    for n, why in live.items():
                        if n not in kept:
                            kept[n] = points
                    points = None
            conv = [d for d in f.locals if d.name not in kept]
            if not conv:
                break
            entry = _entry(name, conv, kept, points, tag if not compact else tag[1:], named, stack, compact)
            if long_before:
                break
            new = rewrite_function('\n'.join(span), _move_of(entry)).split('\n')
            too_long = [x for x in new if len(x.strip()) > LINE_MAX]
            if not too_long:
                break
            if not compact:
                compact = True
                continue
            hit = [d.name for d in conv if any(re.search(r'\b%s\b' % re.escape(g), x) for x in too_long
                                               for g in _globals_of(entry, d.name))]
            for n in hit or [d.name for d in conv]:
                kept[n] = 'kept: a line would pass %d characters' % LINE_MAX
            compact = False
        else:
            conv = []
        for n, why in kept.items():
            rep[why] += 1
        if not conv:
            continue
        for d in conv:
            rep['free' if isinstance(entry, list) or 'alloc' not in entry else 'per run'] += 1
        if isinstance(entry, dict) and 'alloc' in entry:
            rep['per run: wait points'] += sum(1 for v in entry['points'].values() if v[0] == 'wait')
            rep['per run: sync points'] += sum(1 for v in entry['points'].values() if v[0] == 'sync')
        if kept:
            rep['functions with locals kept'] += 1
        out[name] = entry
    if stack:
        rep['stack'] = stack
    return out, rep


def globalize(text, types=None, skip=()):
    try:
        moves, rep = plan(text, types, skip)
    except Exception:
        return text, {'error': 'the script does not parse'}
    if not moves:
        return text, dict((k, v) for k, v in rep.items() if k != 'stack')
    rep = collections.Counter(rep)
    stack = rep.pop('stack', None)
    tree, masked, _opaque = tolerant(text)
    spans = dict((f.name, (f.line, f.end_line)) for f in tree.functions)
    lines = text.split('\n')
    decls = []
    moved = {}
    uses_stack = False
    for fname, entry in sorted(moves.items(), key=lambda x: -spans[x[0]][0]):
        start, end = spans[fname]
        old = lines[start - 1:min(end, len(lines))]
        free = isinstance(entry, list)
        new = rewrite_function('\n'.join(old), [x[:2] for x in entry] if free else entry).split('\n')
        n = len(entry) if free else len(entry['rename'])
        if max(len(x.strip()) for x in new) > LINE_MAX >= max(len(x.strip()) for x in old):
            rep['kept: a line would pass %d characters' % LINE_MAX] += n
            rep['free' if free or 'alloc' not in entry else 'per run'] -= n
            continue
        rep['functions'] += 1
        lines[start - 1:min(end, len(lines))] = new
        if free:
            moved[fname] = sorted((loc, g) for loc, g, _t, _a in entry)
            decls += ['    %s %s%s' % (t, 'array ' if arr else '', g) for _loc, g, t, arr in entry]
        else:
            moved[fname] = entry
            uses_stack = uses_stack or entry.get('stack') is not None
            decls += ['    %s %s%s%s' % (t, 'array ' if arr else '', g, '' if v is None else ' = ' + v)
                      for t, arr, g, v in entry['decls']]
    if uses_stack:
        decls += ['    integer array %s' % stack[0], '    integer %s = 0' % stack[1]]
    if not decls:
        return text, dict(rep)
    eg = next((k for k, x in enumerate(lines) if re.match(r'^\s*endglobals\b', x)), None) if masked is text else \
        _first_endglobals(text, masked)
    if masked is not text and eg is not None and any(spans[n][0] - 1 <= eg for n in moved):
        return text, {'error': 'a trigger function above the globals block'}
    if eg is None:
        return text, {'error': 'no globals block'}
    lines[eg:eg] = decls
    rep = dict(rep)
    rep['globals'] = [d.split('=')[0].split()[-1] for d in decls]
    rep['moves'] = moved
    return '\n'.join(lines), rep


def _rx(ren):
    return re.compile(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*|\b(?:%s)\b' % '|'.join(re.escape(x) for x in ren))


RX_LOCAL_LINE = re.compile(r'^(\s*)local\s+(\w+)\s+(array\s+)?(\w+)\b(.*)$')
RX_CONSTANT_INIT = re.compile(r'^\s*=\s*(?:-\s*)?(?:\d[\w.]*|\.\d+|\'[^\'\n]*\'|"(?:[^"\\\n]|\\.)*"|true|false|null)'
                              r'\s*(?://.*)?$')


def _hoist(lines, kept, marks=None):
    marks = marks or [None] * len(lines)
    first = None
    for k, line in enumerate(lines[1:], 1):
        m = RX_LOCAL_LINE.match(line)
        s = line.strip()
        if m and m.group(4) in kept or not s or s.startswith('//'):
            continue
        first = k
        break
    if first is None:
        return lines
    out, up = list(lines[:first]), []
    passed, quiet = set(), True
    for line, mark in zip(lines[first:], marks[first:]):
        m = RX_LOCAL_LINE.match(line)
        if not m or m.group(4) not in kept:
            out.append(line)
            s = line.strip()
            if mark == 'alloc' or not s or s.startswith('//'):
                pass
            elif mark and mark[0] == 'set' and mark[2]:
                passed.add(mark[1])
            else:
                quiet = False
            continue
        pad, typ, arr, name, rest = m.groups()
        if not rest.strip() or rest.strip().startswith('//') or RX_CONSTANT_INIT.match(rest) or quiet and not (
                passed and re.search(r'\b(?:%s)\b' % '|'.join(re.escape(x) for x in passed), _code_of(rest))):
            up.append(line)
            continue
        init = re.match(r'^\s*=(.*)$', rest)
        up.append('%slocal %s %s%s' % (pad, typ, arr or '', name))
        out.append('%sset %s =%s' % (pad, name, init.group(1)) if init else line)
        quiet = False
    return out[:first] + up + out[first:]


def _code_of(text):
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*', ' ', text)


def _rewrite_lines(lines, ren, rx=None, kept=(), alloc=()):
    rx = rx or _rx(ren)
    out, marks = [], []
    for line in lines:
        m = RX_LOCAL_LINE.match(line)
        mark = None
        if m and m.group(4) in ren:
            rest = m.group(5)
            init = re.match(r'^\s*=(.*)$', rest)
            if init:
                line = '%sset %s =%s' % (m.group(1), m.group(4), init.group(1))
                mark = ('set', m.group(4), bool(RX_CONSTANT_INIT.match(rest)))
            elif rest.strip().startswith('//') or not rest.strip():
                continue
        elif alloc and re.match(r'^\s*set\s+(?:%s)\s*=' % '|'.join(re.escape(x) for x in alloc), line):
            mark = 'alloc'
        out.append(line)
        marks.append(mark)
    if kept:
        out = _hoist(out, set(kept), marks)
    return [rx.sub(lambda x: ren.get(x.group(0), x.group(0)), line) for line in out]


def _per_run_lines(lines, entry):
    f = jass_ast.parse('\n'.join(lines)).functions[0]
    seq = []
    _flatten(f.body, (), seq)
    before, after = collections.defaultdict(list), collections.defaultdict(list)
    counter, inst = entry['alloc']
    before[min([d.line for d in f.locals] + [s.line for s, _l in seq] + [f.end_line])] = [
        'set %s = ModuloInteger(%s, %d) + 1' % (counter, counter, RING), 'set %s = %s' % (inst, counter)]
    for o, p in entry['points'].items():
        o = int(o)
        ln = seq[o][0].line
        if p[0] == 'sync':
            s, sp = entry['stack']
            before[ln] += ['set %s = %s + 1' % (sp, sp), 'set %s[%s] = %s' % (s, sp, inst)]
            after[ln] += ['set %s = %s[%s]' % (inst, s, sp), 'set %s = %s - 1' % (sp, sp)]
        else:
            _w, qv, qh, qt = p
            before[ln] += ['set %s[%s] = %s' % (qv, qt, inst), 'set %s = ModuloInteger(%s, %d) + 1' % (qt, qt, RING)]
            after[ln] += ['set %s = %s[%s]' % (inst, qv, qh), 'set %s = ModuloInteger(%s, %d) + 1' % (qh, qh, RING)]
    out = []
    for k, line in enumerate(lines, 1):
        pad = re.match(r'^\s*', line).group(0) or '    '
        out += [pad + x for x in before.get(k, ())]
        out.append(line)
        out += [pad + x for x in after.get(k, ())]
    return out


def rewrite_function(text, entry):
    if isinstance(entry, dict):
        lines = _per_run_lines(text.split('\n'), entry) if 'alloc' in entry else text.split('\n')
        return '\n'.join(_rewrite_lines(lines, dict(entry['rename']), kept=entry.get('kept') or (),
                                         alloc=entry.get('alloc') or ()))
    ren = dict(entry)
    return '\n'.join(_rewrite_lines(text.split('\n'), ren)) if ren else text


ICT_NAME = 'InitCustomTriggers'
RX_EXECUTE_FUNC = re.compile(r'\bExecuteFunc\s*\(\s*"(\w+)"\s*\)')
RX_CONDITION_FUNCTION = re.compile(r'(?:Conditions|Func\d{3}(?:Func\d{3}|\d{3})*C)$')


def execute_triggers(text, skip=()):
    if 'ExecuteFunc' not in text:
        return text, {}
    try:
        tree, masked, opaque = tolerant(text)
    except Exception:
        return text, {}
    fs = dict((f.name, f) for f in tree.functions)
    if ICT_NAME not in fs:
        return text, {}
    if opaque is not None and re.search(r'\bExecuteFunc\s*\(\s*(?!"\w+"\s*\))', opaque.text):
        return text, {}
    sites = collections.defaultdict(list)
    for f in tree.functions:
        for c in _fcalls(tree, f):
            if c.name != 'ExecuteFunc':
                continue
            a = c.args[0] if len(c.args) == 1 else None
            if type(a) is not jass_ast.Literal or a.kind != 'string':
                return text, {}
            sites[a.text[1:-1]].append(f.name)
    edges, unresolved = graph(tree, opaque)
    globals_ = set(g.name for g in tree.globals) | (opaque.names if opaque is not None else set())
    code = _code_of(text)
    words = _Words(code)
    strings = collections.Counter(m.group(1) for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', text))
    early = init_runs(tree, opaque)
    tainted = _Tainted(edges, lambda: set(n for n, f in fs.items() if any(
        c.name == 'GetTriggeringTrigger' for c in _fcalls(tree, f))) | (unresolved if opaque is not None else set()))
    out = {}
    for name, where in sorted(sites.items()):
        if any(w in early for w in where):
            continue
        f = fs.get(name)
        ident = name
        if f is None or f.params or f.return_type != 'nothing' or name.startswith(('Trig_', 'InitTrig_')) or \
                name.endswith('_') or name in (ICT_NAME, 'main', 'config', 'InitGlobals') or \
                'Trig_%s_Actions' % ident in skip:
            continue
        if any(not w.startswith('Trig_') or RX_CONDITION_FUNCTION.search(w) for w in where):
            continue
        if any(n in fs or n in globals_ for n in ('InitTrig_' + ident, 'Trig_%s_Actions' % ident, 'gg_trg_' + ident)):
            continue
        if strings[name] != len(where) or words.count(name) != 1:
            continue
        if name in tainted:
            continue
        out[name] = ident
    if not out:
        return text, {}
    lines = text.split('\n')
    spans = dict((f.name, (f.line, f.end_line)) for f in tree.functions)
    for name in sorted(out, key=lambda n: -spans[n][0]):
        start, end = spans[name]
        ident = out[name]
        lines[start - 1] = re.sub(r'\bfunction\s+%s\b' % re.escape(name), 'function Trig_%s_Actions' % ident,
                                  lines[start - 1], 1)
        lines[end:end] = _new_trigger(ident)
    end = _ict_end(tree, spans, out)
    lines[end - 1:end - 1] = ['    call InitTrig_%s(  )' % out[n] for n in sorted(out)]
    new = '\n'.join(lines)
    new = RX_EXECUTE_FUNC.sub(lambda m: 'TriggerExecute( gg_trg_%s )' % out[m.group(1)] if m.group(1) in out
                              else m.group(0), new)
    eg = next((k for k, x in enumerate(new.split('\n')) if re.match(r'^\s*endglobals\b', x)), None) \
        if opaque is None else _first_endglobals(new, masked_text(new)[0])
    if eg is None:
        return text, {}
    lines = new.split('\n')
    lines[eg:eg] = ['    trigger gg_trg_%s = null' % out[n] for n in sorted(out)]
    return '\n'.join(lines), out


RX_WORD_RUN = re.compile(r'\w+')
RX_WORD_ONLY = re.compile(r'\w+\Z')


class _Words(object):
    def __init__(self, code):
        self.code, self.counts = code, None

    def count(self, name):
        if not RX_WORD_ONLY.match(name):
            return len(re.findall(r'\b%s\b' % re.escape(name), self.code))
        if self.counts is None:
            self.counts = collections.Counter(RX_WORD_RUN.findall(self.code))
        return self.counts[name]


class _Tainted(object):
    def __init__(self, edges, bad):
        self.edges, self.bad, self.set = edges, bad, None

    def __contains__(self, name):
        if self.set is None:
            rev = collections.defaultdict(list)
            for x, ys in self.edges.items():
                for y in ys:
                    rev[y].append(x)
            bad = set(self.bad())
            self.set = bad | _reverse_reach(rev, bad)
        return name in self.set


def _new_trigger(ident):
    return ['', '//===========================================================================',
            'function InitTrig_%s takes nothing returns nothing' % ident,
            '    set gg_trg_%s = CreateTrigger(  )' % ident,
            '    call TriggerAddAction( gg_trg_%s, function Trig_%s_Actions )' % (ident, ident),
            'endfunction']


def _ict_end(tree, spans, out):
    ict = next(f for f in tree.functions if f.name == ICT_NAME)
    return ict.end_line + len(_new_trigger('')) * sum(1 for n in out if spans[n][0] < ict.line)


CALL_UNMEASURED = frozenset(('GetTriggeringTrigger', 'GetEnumPlayer', 'GetEnumItem', 'GetEnumDestructable',
                             'GetFilterUnit', 'GetFilterPlayer', 'GetFilterItem', 'GetFilterDestructable',
                             'GetExpiredTimer'))
EDITOR_FUNCTIONS = re.compile(r'^(?:main|config|InitGlobals|InitCustomTriggers|RunInitializationTriggers|'
                              r'InitCustomPlayerSlots|InitCustomTeams|InitAllyPriorities|InitSounds|InitUpgrades\w*|'
                              r'InitTechTree\w*|InitRandomGroups|Create\w+|Trig_\w+|InitTrig_\w+)$')


REGISTERS_ONLY = re.compile(r'^(?:(?:Blz)?TriggerRegister\w+|TriggerAddAction|TriggerAddCondition|Condition|Filter)$')


def init_runs(tree, opaque=None):
    facts = _facts(tree)
    for o, out in facts.early:
        if o is opaque:
            return out
    fs = dict((f.name, f) for f in tree.functions)
    stored, holds = facts.stored, facts.holds
    seen = set()
    work =[n for n in fs if n in ('InitGlobals', ICT_NAME) or n.startswith('InitTrig_')]
    first = set(work)
    while work:
        n = work.pop()
        for c in facts.calls[id(fs[n])]:
            if n in first and REGISTERS_ONLY.match(c.name):
                continue
            for t in _targets(c, fs, stored, holds, opaque)[0]:
                if t not in seen and t not in first:
                    seen.add(t)
                    work.append(t)
    facts.early.append((opaque, seen))
    return seen


def call_triggers(text, skip=()):
    if 'call' not in text:
        return text, {}, {}
    try:
        tree, masked, opaque = tolerant(text)
    except Exception:
        return text, {}, {}
    fs = dict((f.name, f) for f in tree.functions)
    if ICT_NAME not in fs:
        return text, {}, {}
    if opaque is not None and re.search(r'\bExecuteFunc\s*\(\s*(?!"\w+"\s*\))', opaque.text):
        return text, {}, {}
    facts = _facts(tree)
    sites = collections.defaultdict(list)
    for f in tree.functions:
        for n in facts.calls[id(f)]:
            if n.name == 'ExecuteFunc' and not (
                    len(n.args) == 1 and type(n.args[0]) is jass_ast.Literal and n.args[0].kind == 'string'):
                return text, {}, {}
        for n in facts.stmts[id(f)]:
            if n.call.name in fs and not n.call.args:
                sites[n.call.name].append((f.name, n.line))
    if not sites:
        return text, {}, {}
    edges, unresolved = graph(tree, opaque)
    globals_ = set(g.name for g in tree.globals) | (opaque.names if opaque is not None else set())
    code = _code_of(text)
    words = _Words(code)
    strings = collections.Counter(m.group(1) for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', text))
    known = game_names()
    early = init_runs(tree, opaque)
    tainted = _Tainted(edges, lambda: set(unresolved) | set(n for n, f in fs.items() if any(
        c.name in WAITS or c.name in CALL_UNMEASURED for c in facts.calls[id(f)])))
    out, where_of = {}, {}
    for name, where in sorted(sites.items()):
        f = fs[name]
        if f.params or f.return_type != 'nothing' or EDITOR_FUNCTIONS.match(name) or name.endswith('_') or \
                name in known or strings[name] or 'Trig_%s_Actions' % name in skip:
            continue
        if any(w in early for w, _k in where):
            continue
        if any(not w.startswith('Trig_') or w.startswith('InitTrig_') or RX_CONDITION_FUNCTION.search(w) or
               fs[w].return_type != 'nothing' for w, _k in where):
            continue
        if any(n in fs or n in globals_ for n in ('InitTrig_' + name, 'Trig_%s_Actions' % name, 'gg_trg_' + name)):
            continue
        if words.count(name) != len(where) + 1:
            continue
        if opaque is not None and (opaque.runs(name) or name in opaque.names):
            continue
        if name in tainted:
            continue
        out[name] = name
        where_of[name] = where
    if not out:
        return text, {}, {}
    lines = text.split('\n')
    for name in out:
        for _w, k in where_of[name]:
            lines[k - 1] = re.sub(
                r'^(\s*)call\s+%s\s*\(\s*\)' % re.escape(name),
                lambda m: m.group(1) + 'call TriggerExecute( gg_trg_%s )' % out[name],
                lines[k - 1],
                1,
            )
    spans = dict((f.name, (f.line, f.end_line)) for f in tree.functions)
    for name in sorted(out, key=lambda n: -spans[n][0]):
        start, end = spans[name]
        ident = out[name]
        lines[start - 1] = re.sub(r'\bfunction\s+%s\b' % re.escape(name), 'function Trig_%s_Actions' % ident,
                                  lines[start - 1], 1)
        lines[end:end] = _new_trigger(ident)
    end = _ict_end(tree, spans, out)
    lines[end - 1:end - 1] = ['    call InitTrig_%s(  )' % out[n] for n in sorted(out)]
    new = '\n'.join(lines)
    eg = next((k for k, x in enumerate(lines) if re.match(r'^\s*endglobals\b', x)), None) \
        if opaque is None else _first_endglobals(new, masked_text(new)[0])
    if eg is None:
        return text, {}, {}
    lines[eg:eg] = ['    trigger gg_trg_%s = null' % out[n] for n in sorted(out)]
    return '\n'.join(lines), out, dict((n, sorted(w for w, _k in where_of[n])) for n in out)


_BJ_SETS = []


def _bj_sets():
    if not _BJ_SETS:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0', 'blizzard.j')
        tree = jass_ast.parse(open(path, encoding='latin-1').read())
        for f in tree.functions:
            body = [s for s in f.body if type(s) is not jass_ast.CommentStmt]
            if f.locals or len(body) != 1 or type(body[0]) is not jass_ast.SetStmt or f.return_type != 'nothing':
                continue
            s = body[0]
            if type(s.target) is not jass_ast.Name or not s.target.name.startswith('bj_'):
                continue
            v = _bare(s.value)
            params = [n for _t, n in f.params]
            if not params and type(v) is jass_ast.Literal:
                _BJ_SETS.append((f.name, params, s.target.name, 'literal', v.text))
            elif len(params) == 1 and type(v) is jass_ast.Name and v.name == params[0]:
                _BJ_SETS.append((f.name, params, s.target.name, 'param', None))
            elif params and type(v) is jass_ast.Call and [getattr(_bare(a), 'name', None) for a in v.args] == params:
                _BJ_SETS.append((f.name, params, s.target.name, 'call', v.name))
        _BJ_SETS.append(None)
    return [x for x in _BJ_SETS if x is not None]


def _top_args(inner):
    out, depth, cur, k = [], 0, '', 0
    while k < len(inner):
        ch = inner[k]
        if ch == '"':
            m = re.match(r'"(?:[^"\\]|\\.)*"', inner[k:])
            if not m:
                return None
            cur += m.group(0)
            k += len(m.group(0))
            continue
        if ch == "'":
            j = inner.find("'", k + 1)
            if j < 0:
                return None
            cur += inner[k:j + 1]
            k = j + 1
            continue
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
            if depth < 0:
                return None
        if ch == ',' and depth == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
        k += 1
    if depth:
        return None
    out.append(cur)
    return [x.strip() for x in out] if inner.strip() else []


RX_FUNCTION_LINE = re.compile(r'^\s*function\s+(\w+)')
RX_ENDFUNCTION_LINE = re.compile(r'^\s*endfunction\b')
RX_SET_LINE = re.compile(r'^\s*set\b')
RX_BJ_SET = re.compile(r'^(\s*)set\s+(bj_\w+)\s*=\s*(.*?)\s*$')
_SAVE_LAST = {}


def _save_last():
    if not _SAVE_LAST:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0', 'blizzard.j')
        tree = jass_ast.parse(open(path, encoding='latin-1').read())
        getters = collections.defaultdict(list)
        for f in tree.functions:
            body = [s for s in f.body if type(s) is not jass_ast.CommentStmt]
            if not f.params and not f.locals and len(body) == 1 and type(body[0]) is jass_ast.ReturnStmt and \
                    type(body[0].value) is jass_ast.Name and body[0].value.name.startswith('bj_'):
                getters[body[0].value.name].append(f.name)
        for f in tree.functions:
            rets = [n for n in jass_ast.walk(f) if type(n) is jass_ast.ReturnStmt]
            names = set(n.value.name if type(n.value) is jass_ast.Name else None for n in rets)
            body = [s for s in f.body if type(s) is not jass_ast.CommentStmt]
            if f.return_type == 'nothing' or len(names) != 1 or None in names or not body or \
                    type(body[-1]) is not jass_ast.ReturnStmt:
                continue
            y = names.pop()
            if y in getters:
                _SAVE_LAST[f.name] = (y, getters[y])
        _SAVE_LAST[None] = None
    return _SAVE_LAST


RX_PURE_INDEX_CALL = re.compile(r'^(?:Get(?!Last|Enum|Filter|Triggering)\w*|GetConvertedPlayerId|I2R|R2I|S2I|I2S|'
                                r'ModuloInteger|IMinBJ|IMaxBJ|IAbsBJ)$')


def _pure_target(target):
    try:
        e = jass_ast.parse('function F takes nothing returns nothing\nset %s = 0\nendfunction' % target)
        s = e.functions[0].body[0]
    except Exception:
        return False
    t = s.target
    base = t.base if type(t) is jass_ast.Index else t
    if type(base) is not jass_ast.Name or base.name.startswith('bj_'):
        return False
    for x in (jass_ast.walk(t.index) if type(t) is jass_ast.Index else ()):
        if type(x) is jass_ast.Name and x.name.startswith('bj_'):
            return False
        if type(x) is jass_ast.Call and not RX_PURE_INDEX_CALL.match(x.name):
            return False
        if type(x) is jass_ast.FuncRef:
            return False
    return True


RX_SAVE_LAST = re.compile(r'^(\s*)set\s+(.+?)\s*=\s*(\w+)\s*\((.*)\)\s*$')


def save_last_call(line, actions=None, calls=None):
    m = RX_SAVE_LAST.match(line)
    if not m or '//' in line or '"' in m.group(2):
        return None
    pad, target, name, inner = m.groups()
    hit = _save_last().get(name)
    if hit is None or actions is not None and name not in actions:
        return None
    getter = next((g for g in hit[1] if calls is None or g in calls), None)
    if getter is None or _top_args(inner) is None or not _pure_target(target):
        return None
    return ['%scall %s(%s)' % (pad, name, inner), '%sset %s = %s()' % (pad, target, getter)]


def bj_call(line, actions=None):
    m = RX_BJ_SET.match(line)
    if not m or '//' in m.group(3):
        return None
    pad, target, value = m.groups()
    for name, params, tgt, kind, body in _bj_sets():
        if tgt != target or actions is not None and name not in actions:
            continue
        if kind == 'literal' and value == body:
            return '%scall %s()' % (pad, name)
        if kind == 'param' and value:
            return '%scall %s(%s)' % (pad, name, value)
        if kind == 'call':
            c = re.match(r'^%s\s*\((.*)\)$' % re.escape(body), value)
            args = _top_args(c.group(1)) if c else None
            if args is not None and len(args) == len(params):
                return '%scall %s(%s)' % (pad, name, ', '.join(args))
    return None


def bj_calls(text, actions=None, skip=(), changed=None, calls=None):
    lines = text.split('\n')
    _masked, opaque = masked_text(text)
    out = []
    n, inside, fname = 0, False, None
    for k, line in enumerate(lines):
        if opaque is not None and k in opaque.lines:
            out.append(line)
            continue
        m = RX_FUNCTION_LINE.match(line)
        if m:
            fname = m.group(1)
            inside = fname.startswith(('Trig_', 'InitTrig_')) and fname not in skip
            out.append(line)
            continue
        if RX_ENDFUNCTION_LINE.match(line):
            inside = False
            out.append(line)
            continue
        new = None
        if inside and 'bj_' in line:
            new = bj_call(line, actions)
            new = None if new is None else [new]
        if inside and new is None and SAVE_LAST and RX_SET_LINE.match(line):
            new = save_last_call(line, actions, calls)
        if new is None:
            out.append(line)
            continue
        out.extend(new)
        n += 1
        if changed is not None:
            changed.add(fname)
    return ('\n'.join(out), n) if n else (text, 0)


RX_GLOBAL_DECL = re.compile(r'^\s*(?:constant\s+)?(\w+)\s+(?:array\s+)?(\w+)\b')
RX_SET_NULL = re.compile(r'^(\s*set\s+)(udg_\w+)(\s*(?:\[.*\])?\s*=\s*)null(\s*(?://.*)?)$')
RX_CMP_NULL = re.compile(r'(?<![\w.])(?P<v1>udg_\w+)(?:\s*\[[^\[\]\n]*\])?\s*(?:==|!=)\s*(?P<n>null)\b'
                         r'|(?<![\w.])(?P<n2>null)\s*(?:==|!=)\s*(?P<v2>udg_\w+)\b(?!\s*\()')


def _split_comment(line):
    for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//', line):
        if m.group(0) == '//':
            return line[:m.start()], '//', line[m.start():]
    return line, '', ''


def _globals_of_text(text):
    out = {}
    for block in re.findall(r'^\s*globals\b(.*?)^\s*endglobals\b', text, re.M | re.S):
        for line in block.split('\n'):
            m = RX_GLOBAL_DECL.match(line)
            if m and m.group(1) not in ('globals', 'endglobals'):
                out[m.group(2)] = m.group(1)
    return out


def null_values(text, null_types, skip=(), changed=None, globals_=None, names=None):
    declared = _globals_of_text(text) if globals_ is None else globals_
    given = names is not None
    names = dict(names or {})
    taken = None
    lines = text.split('\n')
    masked, opaque = masked_text(text)
    plain = None if opaque is None else masked.split('\n')
    n, inside, fname = 0, False, None
    for k, line in enumerate(lines):
        if opaque is not None and k in opaque.lines:
            continue
        m = RX_FUNCTION_LINE.match(line)
        if m:
            fname = m.group(1)
            inside = fname.startswith(('Trig_', 'InitTrig_')) and fname not in skip
            continue
        if RX_ENDFUNCTION_LINE.match(line):
            inside = False
            continue
        if not inside or 'null' not in line or line.lstrip().startswith('//'):
            continue

        def name_of(var):
            t = declared.get(var)
            if not t or t not in null_types or (given and t not in names):
                return None
            if t not in names:
                g, i = 'udg_null_' + t, 2
                while g in taken or g in declared:
                    g, i = 'udg_null_%s%d' % (t, i), i + 1
                taken.add(g)
                names[t] = g
            return names[t]
        if taken is None:
            taken = set(re.findall(r'\b\w+\b', text))
        m = RX_SET_NULL.match(line)
        if m:
            g = name_of(m.group(2))
            new = None if g is None else m.group(1) + m.group(2) + m.group(3) + g + m.group(4)
        else:
            code, _sep, comment = _split_comment(line)
            parts = re.split(r'("(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\')', code)
            hit = [False]

            def sub(mm):
                g = name_of(mm.group('v1') or mm.group('v2'))
                if g is None:
                    return mm.group(0)
                hit[0] = True
                k = 'n' if mm.group('n') else 'n2'
                return mm.group(0)[:mm.start(k) - mm.start(0)] + g + mm.group(0)[mm.end(k) - mm.start(0):]
            for j in range(0, len(parts), 2):
                parts[j] = RX_CMP_NULL.sub(sub, parts[j])
            new = ''.join(parts) + comment if hit[0] else None
        if new is None or len(new.strip()) > LINE_MAX:
            continue
        lines[k] = new
        n += 1
        if changed is not None:
            changed.add(fname)
    if not n:
        return text, {}
    if not given:
        eg = next((k for k, x in enumerate(lines) if re.match(r'^\s*endglobals\b', x)), None) if plain is None else \
            _first_endglobals(text, masked)
        if eg is None:
            return text, {}
        lines[eg:eg] = ['    %s %s' % (t, g) for t, g in sorted(names.items())]
    return '\n'.join(lines), names
