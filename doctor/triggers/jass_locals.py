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
RING = 32767
ALL_FIRING = DAMAGE | LIFE | ITEM | HERO | SELECT
RX_ISSUE = re.compile(r'^Issue')
QUIET = ('CHAT', 'TIMER', 'PERIODIC', 'KEY', 'DIALOG', 'LEAVE_GAME', 'PLAYER_LEAVE', 'GAME_STATE', 'GAMESTATE', 'SAVE',
         'FRAME', 'SYNC', 'END_CINEMATIC', 'MOUSE', 'TRACKABLE', 'ARROW', 'ESCAPES', 'PLAYER_STATE', 'ALLIANCE',
         'VICTORY', 'DEFEAT', 'TIME_OF_DAY', 'UPGRADE', 'RESEARCH', 'TRAIN', 'CONSTRUCT', 'SUMMON', 'SELL',
         'ENTERREGION', 'LEAVEREGION', 'ENTERRECT', 'LEAVERECT', 'ENTER_REGION', 'LEAVE_REGION')
WAIT = 'a wait'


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
    stored = collections.defaultdict(set)
    for f in tree.functions:
        for n in _calls(f):
            if n.name in ('TriggerAddAction', 'TriggerAddCondition') and len(n.args) == 2:
                t, a = n.args
                t = t.base if type(t) is jass_ast.Index else t
                if type(a) is jass_ast.Call and a.name in ('Condition', 'Filter') and a.args:
                    a = a.args[0]
                if type(t) is jass_ast.Name and type(a) is jass_ast.FuncRef:
                    stored[t.name].add(a.name)
    holds = collections.defaultdict(set)
    for f in tree.functions:
        for n in jass_ast.walk(f):
            if type(n) is jass_ast.SetStmt and type(n.value) is jass_ast.Name and n.value.name in stored:
                t = n.target.base if type(n.target) is jass_ast.Index else n.target
                if type(t) is jass_ast.Name:
                    holds[t.name].add(n.value.name)
    return stored, holds


def _targets(c, fs, stored, holds):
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
        if type(base) is jass_ast.Name and (base.name in stored or base.name in holds):
            out |= stored.get(base.name, set())
            for t in holds.get(base.name, ()):
                out |= stored[t]
        else:
            unknown = True
    for x in c.args:
        if type(x) is jass_ast.FuncRef and x.name in fs:
            out.add(x.name)
    return out, unknown


def graph(tree):
    fs = dict((f.name, f) for f in tree.functions)
    stored, holds = _stored(tree)
    edges = collections.defaultdict(set)
    unresolved = set()
    for f in tree.functions:
        for n in jass_ast.walk(f):
            if type(n) is jass_ast.FuncRef and n.name in fs:
                edges[f.name].add(n.name)
            if type(n) is not jass_ast.Call:
                continue
            tg, unknown = _targets(n, fs, stored, holds)
            edges[f.name] |= tg
            if unknown:
                unresolved.add(f.name)
    return edges, unresolved


def _closure_facts(fs, edges, unresolved):
    fires = dict((n, set(c.name for c in _calls(f) if c.name in ALL_FIRING or RX_ISSUE.match(c.name)))
                 for n, f in fs.items())
    unres = dict((n, n in unresolved) for n in fs)
    rev = collections.defaultdict(set)
    for x, ys in edges.items():
        for y in ys:
            rev[y].add(x)
    work = list(fs)
    while work:
        y = work.pop()
        for x in rev.get(y, ()):
            if x not in fires:
                continue
            grow = not fires[y] <= fires[x]
            if grow:
                fires[x] |= fires[y]
            if unres[y] and not unres[x]:
                unres[x] = grow = True
            if grow:
                work.append(x)
    return fires, unres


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


def _per_run(f, seq, danger):
    names = set(d.name for d in f.locals)
    if any(d.is_array for d in f.locals):
        return 'kept: an array local'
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
            if type(t) is not jass_ast.Name or t.name in names:
                return 'kept: a local set from a dangerous call'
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


def plan(text, types=None, skip=()):
    tree = jass_ast.parse(text)
    fs = dict((f.name, f) for f in tree.functions)
    globals_ = set(g.name for g in tree.globals)
    idents = set(n[len('InitTrig_'):] for n in fs if n.startswith('InitTrig_'))
    stored, holds = _stored(tree)
    edges, unresolved = graph(tree)
    fires, unres = _closure_facts(fs, edges, unresolved)
    rev = collections.defaultdict(set)
    for x, ys in edges.items():
        for y in ys:
            rev[y].add(x)
    direct_waits = set(n for n, f in fs.items() if any(c.name in WAITS for c in _calls(f)))
    can_wait = direct_waits | _reverse_reach(rev, direct_waits)
    owner = dict((n, _trigger_of(n, idents)) for n in fs)
    order = dict((i, k) for k, i in enumerate(sorted(idents)))
    out, rep = {}, collections.Counter()
    taken = set(globals_)

    def fresh(g):
        x, n = g, 2
        while x in taken:
            x = '%s%d' % (g, n)
            n += 1
        taken.add(x)
        return x

    stack = []
    for name, f in fs.items():
        ident = owner.get(name)
        if ident is None or not f.locals or name in skip:
            continue
        if f.params:
            rep['kept: a function with parameters'] += len(f.locals)
            continue
        back = _reverse_reach(rev, {name}) | {name}
        fire, issue, unknown = set(), False, False
        init = fs.get('InitTrig_' + ident)
        for c in (_calls(init) if init is not None else ()):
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
                    tg, unk = _targets(c, fs, stored, holds)
                    why = None
                    if c.name in WAITS or (c.name in can_wait and c.name not in RUNNERS):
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
        chosen, live_any, kept = [], [], 0
        for d in f.locals:
            if types is not None and d.type not in types:
                rep['kept: type %s is no GUI variable' % d.type] += 1
                kept += 1
                continue
            live = None
            for k, loops, why, _c in danger:
                if any(_reads(seq[j][0], d.name) for j in range(k + 1, len(seq))) or (
                        loops and any(set(loops) & set(seq[j][1]) and _reads(seq[j][0], d.name)
                                      for j in range(len(seq)))):
                    live = why
                    break
            if live:
                live_any.append(live)
            chosen.append(d)
        if kept:
            rep['kept: another local of the function stays'] += len(chosen)
            continue
        tag = 'L' + _base36(order[ident])
        if not live_any:
            for d in chosen:
                g = fresh('udg_%s_%s' % (d.name, tag))
                out.setdefault(name, []).append((d.name, g, d.type, d.is_array))
                rep['free'] += 1
            continue
        points = _per_run(f, seq, danger)
        if isinstance(points, str):
            for why in live_any:
                rep['kept: live across %s' % why] += 1
            rep[points] += len(chosen)
            continue
        if not stack and any(v == 'sync' for v in points.values()):
            stack = [fresh('udg_LS'), fresh('udg_LSP')]
        counter, inst = fresh('udg_N_%s' % tag), fresh('udg_I_%s' % tag)
        entry = {'rename': [], 'alloc': (counter, inst), 'points': {}, 'stack': None, 'decls': []}
        entry['decls'] += [('integer', False, counter, '0'), ('integer', False, inst, '0')]
        for d in chosen:
            g = fresh('udg_%s_%s' % (d.name, tag))
            entry['rename'].append((d.name, '%s[%s]' % (g, inst)))
            entry['decls'].append((d.type, True, g, None))
            rep['per run'] += 1
        q = 0
        for o, kind in sorted(points.items()):
            if kind == 'sync':
                entry['points'][o] = ('sync',)
                entry['stack'] = tuple(stack)
            else:
                q += 1
                qv, qh, qt = fresh('udg_Q%d_%s' % (q, tag)), fresh('udg_Qh%d_%s' % (q, tag)), \
                    fresh('udg_Qt%d_%s' % (q, tag))
                entry['points'][o] = ('wait', qv, qh, qt)
                entry['decls'] += [('integer', True, qv, None), ('integer', False, qh, '0'),
                                   ('integer', False, qt, '0')]
                rep['per run: wait points'] += 1
        rep['per run: sync points'] += sum(1 for v in points.values() if v == 'sync')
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
    tree = jass_ast.parse(text)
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
            rep['free' if free else 'per run'] -= n
            continue
        rep['functions'] += 1
        lines[start - 1:min(end, len(lines))] = new
        if free:
            moved[fname] = sorted((loc, g) for loc, g, _t, _a in entry)
            decls += ['    %s %s%s' % (t, 'array ' if arr else '', g) for _loc, g, t, arr in entry]
        else:
            moved[fname] = entry
            uses_stack = uses_stack or entry['stack'] is not None
            decls += ['    %s %s%s%s' % (t, 'array ' if arr else '', g, '' if v is None else ' = ' + v)
                      for t, arr, g, v in entry['decls']]
    if uses_stack:
        decls += ['    integer array %s' % stack[0], '    integer %s = 0' % stack[1]]
    if not decls:
        return text, dict(rep)
    eg = next((k for k, x in enumerate(lines) if re.match(r'^\s*endglobals\b', x)), None)
    if eg is None:
        return text, {'error': 'no globals block'}
    lines[eg:eg] = decls
    rep = dict(rep)
    rep['globals'] = [d.split('=')[0].split()[-1] for d in decls]
    rep['moves'] = moved
    return '\n'.join(lines), rep


def _rx(ren):
    return re.compile(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*|\b(?:%s)\b' % '|'.join(re.escape(x) for x in ren))


def _rewrite_lines(lines, ren, rx=None):
    rx = rx or _rx(ren)
    out = []
    for line in lines:
        m = re.match(r'^(\s*)local\s+\w+\s+(?:array\s+)?(\w+)\b(.*)$', line)
        if m and m.group(2) in ren:
            rest = m.group(3)
            init = re.match(r'^\s*=(.*)$', rest)
            if init:
                line = '%sset %s =%s' % (m.group(1), m.group(2), init.group(1))
            elif rest.strip().startswith('//') or not rest.strip():
                continue
        out.append(rx.sub(lambda x: ren.get(x.group(0), x.group(0)), line))
    return out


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
        lines = _per_run_lines(text.split('\n'), entry)
        return '\n'.join(_rewrite_lines(lines, dict(entry['rename'])))
    ren = dict(entry)
    return '\n'.join(_rewrite_lines(text.split('\n'), ren)) if ren else text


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


RX_BJ_SET = re.compile(r'^(\s*)set\s+(bj_\w+)\s*=\s*(.*?)\s*$')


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


def bj_calls(text, actions=None, skip=(), changed=None):
    lines = text.split('\n')
    n, inside, fname = 0, False, None
    for k, line in enumerate(lines):
        m = re.match(r'^\s*function\s+(\w+)', line)
        if m:
            fname = m.group(1)
            inside = fname.startswith(('Trig_', 'InitTrig_')) and fname not in skip
            continue
        if re.match(r'^\s*endfunction\b', line):
            inside = False
            continue
        if inside and 'bj_' in line:
            new = bj_call(line, actions)
            if new is not None:
                lines[k] = new
                n += 1
                if changed is not None:
                    changed.add(fname)
    return ('\n'.join(lines), n) if n else (text, 0)
