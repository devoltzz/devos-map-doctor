# Finds the handle leaks of a JASS script, weighed by how often they run, and its unset globals.
import re

from doctor.script import jass_ast


HEATS = ('hot', 'repeat', 'once', 'unused')
CREATORS = {}
for _n in ('Location', 'GetUnitLoc', 'GetSpellTargetLoc', 'GetOrderPointLoc', 'GetRectCenter', 'GetRandomLocInRect',
           'PolarProjectionBJ', 'OffsetLocation', 'GetUnitRallyPoint', 'GetPlayerStartLocationLoc',
           'GetCameraTargetPositionLoc', 'GetCameraEyePositionLoc', 'CameraSetupGetDestPositionLoc',
           'GetDestructableLoc', 'GetItemLoc', 'GetLocationOf', 'MoveLocation_never'):
    CREATORS[_n] = ('location', 'RemoveLocation')
for _n in ('CreateGroup', 'GetUnitsInRangeOfLocAll', 'GetUnitsInRangeOfLocMatching', 'GetUnitsInRectAll',
           'GetUnitsInRectMatching', 'GetUnitsInRectOfPlayer', 'GetUnitsOfPlayerAll', 'GetUnitsOfPlayerMatching',
           'GetUnitsOfPlayerAndTypeId', 'GetUnitsOfTypeIdAll', 'GetUnitsSelectedAll', 'GetRandomSubGroup'):
    CREATORS[_n] = ('group', 'DestroyGroup')
for _n in ('CreateForce', 'GetPlayersAllies', 'GetPlayersEnemies', 'GetPlayersMatching', 'GetPlayersByMapControl',
           'GetForceOfPlayer'):
    CREATORS[_n] = ('force', 'DestroyForce')
for _n in ('AddSpecialEffect', 'AddSpecialEffectLoc', 'AddSpecialEffectTarget', 'AddSpellEffect',
           'AddSpellEffectLoc', 'AddSpellEffectById', 'AddSpellEffectByIdLoc', 'AddSpellEffectTarget',
           'AddSpellEffectTargetById'):
    CREATORS[_n] = ('effect', 'DestroyEffect')
NEW_CREATORS = {'AddLightning': ('lightning', 'DestroyLightning'), 'AddLightningEx': ('lightning', 'DestroyLightning'),
                'CreateTimer': ('timer', 'DestroyTimer'), 'CreateTextTag': ('texttag', 'DestroyTextTag')}
NEW_DESTROYERS = frozenset(d for _k, d in NEW_CREATORS.values())
HANDS_OVER = frozenset(('TimerStart', 'SetTextTagLifespan', 'SetTextTagPermanent', 'DestroyLightningBJ'))
DESTROYERS = frozenset(d for _k, d in CREATORS.values())
INLINE_KINDS = ('location', 'group', 'force')
SYNC_CALLBACKS = frozenset(('ForGroup', 'ForGroupBJ', 'ForForce', 'EnumDestructablesInRect', 'EnumItemsInRect',
                            'GroupEnumUnitsInRange', 'GroupEnumUnitsInRangeOfLoc', 'GroupEnumUnitsInRect',
                            'GroupEnumUnitsOfPlayer', 'GroupEnumUnitsOfType', 'GroupEnumUnitsSelected',
                            'GroupEnumUnitsInRangeCounted', 'GroupEnumUnitsInRectCounted', 'ForceEnumPlayers',
                            'ForceEnumAllies', 'ForceEnumEnemies', 'EnumDestructablesInRectAll',
                            'EnumItemsInRectBJ', 'Filter', 'Condition', 'GetUnitsInRangeOfLocMatching',
                            'GetUnitsInRectMatching', 'GetUnitsOfPlayerMatching', 'GetPlayersMatching',
                            'ForGroupBJ'))
START = (('InitGlobals', 'init_globals_not_called'), ('RunInitializationTriggers', 'init_triggers_not_called'))
LIST_MAX = 40


def _text(e):
    try:
        return jass_ast._ue(e)
    except Exception:
        return '?'


def _refs(e):
    return [n.name for n in jass_ast.walk(e) if type(n) is jass_ast.FuncRef]


def _calls(node):
    return [n for n in jass_ast.walk(node) if type(n) is jass_ast.Call]


def _is_true(e):
    return type(e) is jass_ast.Literal and e.text == 'true' or type(e) is jass_ast.Name and e.name == 'true'


def _trigger_key(e, f, own):
    base = e
    while type(base) is jass_ast.Index or type(base) is jass_ast.Paren:
        base = base.base if type(base) is jass_ast.Index else base.inner
    text = _text(e)
    return (f.name, text) if type(base) is jass_ast.Name and base.name in own else text


def code_aliases(tree):
    out = {}
    for g in tree.globals:
        if type(g.initializer) is jass_ast.FuncRef:
            out.setdefault(g.name, set()).add(g.initializer.name)
    for f in tree.functions:
        for st in jass_ast.walk(f):
            if type(st) is jass_ast.SetStmt and type(st.value) is jass_ast.FuncRef:
                t = st.target.base if type(st.target) is jass_ast.Index else st.target
                if type(t) is jass_ast.Name:
                    out.setdefault(t.name, set()).add(st.value.name)
    return out


def _refs_via(e, aliases):
    out = _refs(e)
    base = e
    while type(base) is jass_ast.Index or type(base) is jass_ast.Paren:
        base = base.base if type(base) is jass_ast.Index else base.inner
    if type(base) is jass_ast.Name and base.name in aliases:
        out = out + sorted(aliases[base.name])
    return out


def heat_of(tree, code_vars=True):
    funcs = dict((f.name, f) for f in tree.functions)
    aliases = code_aliases(tree) if code_vars else {}
    edges = dict((n, set()) for n in funcs)
    hot_roots, cb_roots = set(), set()
    trig_actions, periodic = {}, set()
    for f in tree.functions:
        own = set(n for _t, n in f.params) | set(l.name for l in f.locals)
        for c in _calls(f):
            if c.name in funcs:
                edges[f.name].add(c.name)
            elif c.name == 'ExecuteFunc' and c.args and type(c.args[0]) is jass_ast.Literal and \
                    c.args[0].kind == 'string':
                target = c.args[0].value
                if target in funcs:
                    edges[f.name].add(target)
            if c.name in ('TriggerAddAction', 'TriggerAddCondition') and len(c.args) == 2:
                trig_actions.setdefault(_trigger_key(c.args[0], f, own), set()).update(_refs_via(c.args[1], aliases))
            elif c.name == 'TriggerRegisterTimerEvent' and len(c.args) == 3 and _is_true(c.args[2]):
                periodic.add(_trigger_key(c.args[0], f, own))
            elif c.name == 'TriggerRegisterTimerEventPeriodic' and c.args:
                periodic.add(_trigger_key(c.args[0], f, own))
            elif c.name == 'TimerStart' and len(c.args) == 4 and _is_true(c.args[2]):
                hot_roots.update(_refs_via(c.args[3], aliases))
            if c.name in SYNC_CALLBACKS:
                for a in c.args:
                    edges[f.name].update(r for r in _refs(a) if r in funcs)
            else:
                for a in c.args:
                    while type(a) is jass_ast.Paren:
                        a = a.inner
                    if (
                        type(a) is jass_ast.FuncRef
                        or type(a) is jass_ast.Call
                        and a.name in ('Condition', 'Filter')
                        or type(a) is jass_ast.Name
                        and a.name in aliases
                    ):
                        cb_roots.update(r for r in _refs_via(a, aliases) if r in funcs)
        for st in jass_ast.walk(f):
            if type(st) is jass_ast.SetStmt:
                cb_roots.update(r for r in _refs(st.value) if r in funcs)
    for trig in periodic:
        hot_roots.update(trig_actions.get(trig, ()))
    for acts in trig_actions.values():
        cb_roots.update(acts)

    def reach(roots):
        seen, stack = set(), [r for r in roots if r in funcs]
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            seen.add(n)
            stack.extend(edges.get(n, ()))
        return seen

    hot = reach(hot_roots)
    rep = reach(cb_roots)
    once = reach([n for n in ('main', 'config') if n in funcs])
    return dict((n, 'hot' if n in hot else 'repeat' if n in rep else 'once' if n in once else 'unused')
                for n in funcs)


def _leaks(f, map_funcs, globals_, creators=None, destroyers=None):
    creators = CREATORS if creators is None else creators
    destroyers = DESTROYERS if destroyers is None else destroyers
    out = []
    want_destroy = any(type(s) is jass_ast.SetStmt and _text(s.target) == 'bj_wantDestroyGroup' and _is_true(s.value)
                       for s in jass_ast.walk(f))
    locals_ = dict((l.name, l) for l in f.locals)
    created = {}
    escaped = set()
    for st in jass_ast.walk(f):
        t = type(st)
        if t is jass_ast.CallStmt and st.call.name in creators:
            out.append({'rule': 'discarded', 'creator': st.call.name, 'line': st.line})
        if t is jass_ast.LocalDecl and st.initializer is not None and type(st.initializer) is jass_ast.Call and \
                st.initializer.name in creators:
            created[st.name] = (st.initializer.name, st.line)
        if t is jass_ast.SetStmt:
            tgt = _text(st.target)
            if type(st.value) is jass_ast.Call and st.value.name in creators and tgt in locals_:
                created.setdefault(tgt, (st.value.name, st.line))
            if type(st.value) is jass_ast.Name and st.value.name in locals_ and tgt not in locals_:
                escaped.add(st.value.name)
        if t is jass_ast.ReturnStmt and st.value is not None:
            escaped.update(n.name for n in jass_ast.walk(st.value) if type(n) is jass_ast.Name)
        if t is jass_ast.Call:
            for a in st.args:
                if type(a) is jass_ast.Call and a.name in creators:
                    kind, destroyer = creators[a.name]
                    if kind in INLINE_KINDS and st.name != destroyer and st.name not in creators and \
                            not (kind == 'group' and want_destroy):
                        out.append({'rule': 'inline', 'creator': a.name, 'line': a.line or st.line, 'into': st.name})
            names = [a.name for a in st.args if type(a) is jass_ast.Name and a.name in locals_]
            if st.name in destroyers or st.name in map_funcs or st.name.startswith('Save') or \
                    st.name in ('ExecuteFunc',):
                escaped.update(names)
    for name, (creator, line) in created.items():
        if name not in escaped:
            out.append({'rule': 'never_destroyed', 'creator': creator, 'line': line, 'local': name})
    return out


_NATIVE = [None]


def _native():
    if _NATIVE[0] is None:
        try:
            from doctor.script import jass_native
            _NATIVE[0] = jass_native.load_data() or False
        except ImportError:
            _NATIVE[0] = False
    return _NATIVE[0]


def check_text(text, native=True, extended=False):
    out = None
    if native and extended and RX_EXTENDED.search(text):
        out = _base_extended(text)
    if out is None:
        out = _base(text, native)
        if extended and 'error' not in out and RX_EXTENDED.search(text):
            _supplement(out, text)
            out['lines'] = summary(out)
    if out.get('start') and _start_done_elsewhere(out, text):
        out['lines'] = summary(out)
    return out


RX_FUNCTION_BODY = re.compile(
    r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes\b[^\r\n]*\r?\n(.*?)^[ \t]*endfunction\b', re.S
)
RX_CALLED = re.compile(r'\b(\w+)[ \t]*\(|\bfunction[ \t]+(\w+)(?![ \t]+takes\b)|\bExecuteFunc[ \t]*\([ \t]*"(\w+)"')


def _start_done_elsewhere(out, text):
    bodies = {}
    for m in RX_FUNCTION_BODY.finditer(text):
        bodies[m.group(1)] = [re.sub(r'\s+', '', l.split('//', 1)[0]) for l in m.group(2).split('\n')]
    called = {'main', 'config'}
    for m in RX_CALLED.finditer(text):
        called.add(m.group(1) or m.group(2) or m.group(3))
    lines = set()
    for name, body in bodies.items():
        if name in called:
            lines.update(body)
    kept = []
    for s in out['start']:
        own = [l for l in bodies.get(s['name'], ['?']) if l and not l.startswith('local')]
        if s['name'] in bodies and all(l in lines for l in own):
            continue
        kept.append(s)
    if len(kept) == len(out['start']):
        return False
    out['start'] = kept
    out.setdefault('counts', {})['start'] = len(kept)
    return True


def _base(text, native):
    f = _native() if native else False
    if f:
        r = f(text)
        if r is not None:
            out = dict(language='jass', **r)
            out['lines'] = summary(out)
            return out
    try:
        tree = jass_ast.parse(text)
    except jass_ast.JassSyntaxError as e:
        return {'language': 'jass', 'error': 'The script does not parse (%s).' % e}
    heat = heat_of(tree, code_vars=False)
    map_funcs = set(heat)
    globals_ = dict((g.name, g) for g in tree.globals)
    leaks = []
    for f in tree.functions:
        for x in _leaks(f, map_funcs, globals_):
            x['function'] = f.name
            x['heat'] = heat[f.name]
            leaks.append(x)
    leaks.sort(key=lambda x: (HEATS.index(x['heat']), x['line']))
    called = set()
    for n in jass_ast.walk(tree):
        if type(n) is jass_ast.Call:
            called.add(n.name)
            if n.name == 'ExecuteFunc' and n.args and type(n.args[0]) is jass_ast.Literal:
                called.add(n.args[0].value)
        elif type(n) is jass_ast.FuncRef:
            called.add(n.name)
    start = [{'code': code, 'name': name} for name, code in START if name in map_funcs and name not in called]
    assigned, reads, targets = set(), {}, set()
    for f in tree.functions:
        for n in jass_ast.walk(f):
            if type(n) is jass_ast.SetStmt:
                tgt = n.target.base if type(n.target) is jass_ast.Index else n.target
                if type(tgt) is jass_ast.Name:
                    assigned.add(tgt.name)
                    targets.add(id(tgt))
        for n in jass_ast.walk(f):
            if type(n) is jass_ast.Name and n.name in globals_ and id(n) not in targets:
                reads[n.name] = reads.get(n.name, 0) + 1
    never = [{'name': g.name, 'type': g.type + (' array' if g.is_array else ''), 'reads': reads[g.name]}
             for g in tree.globals if not g.is_constant and g.initializer is None and g.name in reads and
             g.name not in assigned]
    never.sort(key=lambda x: (-x['reads'], x['name']))
    counts = {'leaks': len(leaks), 'never_assigned': len(never), 'start': len(start)}
    for h in HEATS:
        counts['leaks_' + h] = sum(1 for x in leaks if x['heat'] == h)
    out = {'language': 'jass', 'leaks': leaks[:LIST_MAX * 5], 'start': start, 'never_assigned': never[:LIST_MAX],
           'heat': dict((h, sum(1 for v in heat.values() if v == h)) for h in HEATS), 'counts': counts}
    out['lines'] = summary(out)
    return out


RX_EXTENDED = re.compile(r'\bCreateTimer\b|\bCreateTextTag\b|\bAddLightning|'
                         r'\bset[ \t]+\w+(?:\[[^\]\r\n]*\])?[ \t]*=[ \t]*function\b')


RX_NEW_CREATORS = re.compile(r'\bCreateTimer\b|\bCreateTextTag\b|\bAddLightning\w*')
ALL_CREATORS = dict(CREATORS, **NEW_CREATORS)
ALL_DESTROYERS = DESTROYERS | NEW_DESTROYERS | HANDS_OVER


def _functions_at(tree, text, rx):
    import bisect
    breaks = [m.end() for m in jass_ast._LINE_BREAK_RE.finditer(text)]
    starts = sorted((f.line, f.end_line, f.name) for f in tree.functions)
    heads = [x[0] for x in starts]
    out = set()
    for m in rx.finditer(text):
        line = bisect.bisect_right(breaks, m.start()) + 1
        i = bisect.bisect_right(heads, line) - 1
        if i >= 0 and starts[i][0] <= line <= starts[i][1]:
            out.add(starts[i][2])
    return out


_NATIVE_EXT = [None]


def _base_extended(text):
    if _NATIVE_EXT[0] is None:
        try:
            from doctor.script import jass_native
            _NATIVE_EXT[0] = jass_native.load_extended() or False
        except ImportError:
            _NATIVE_EXT[0] = False
    f = _NATIVE_EXT[0]
    if not f:
        return None
    lines = []
    if RX_NEW_CREATORS.search(text):
        import bisect
        breaks = [m.end() for m in jass_ast._LINE_BREAK_RE.finditer(text)]
        lines = [bisect.bisect_right(breaks, m.start()) + 1 for m in RX_NEW_CREATORS.finditer(text)]
    r = f(text, lines)
    if r is None:
        return None
    out = dict(language='jass', **r)
    out['lines'] = summary(out)
    return out


def _supplement(out, text):
    try:
        tree = jass_ast.parse(text)
    except jass_ast.JassSyntaxError:
        return
    aliases = code_aliases(tree)
    heat = heat_of(tree)
    old = heat_of(tree, code_vars=False) if aliases else heat
    changed = set(n for n in heat if heat[n] != old[n])
    new_only = _functions_at(tree, text, RX_NEW_CREATORS) - changed
    by_name = dict((f.name, f) for f in tree.functions)
    map_funcs = set(heat)
    globals_ = dict((g.name, g) for g in tree.globals)
    c = out.setdefault('counts', {})
    leaks = [x for x in out.get('leaks', ()) if x['function'] not in changed]
    for name in changed:
        f = by_name[name]
        for _x in _leaks(f, map_funcs, globals_):
            c['leaks'] -= 1
            c['leaks_' + old[name]] -= 1
    for name in sorted(changed | new_only):
        f = by_name[name]
        if name in changed:
            found = _leaks(f, map_funcs, globals_, ALL_CREATORS, ALL_DESTROYERS)
        else:
            found = _leaks(f, map_funcs, globals_, NEW_CREATORS, NEW_DESTROYERS | HANDS_OVER)
        for x in found:
            x['function'] = name
            x['heat'] = heat[name]
            leaks.append(x)
            c['leaks'] += 1
            c['leaks_' + heat[name]] += 1
    leaks.sort(key=lambda x: (HEATS.index(x['heat']), x['line']))
    out['leaks'] = leaks[:LIST_MAX * 5]
    out['heat'] = dict((h, sum(1 for v in heat.values() if v == h)) for h in HEATS)


RULE_TEXT = {'discarded': 'created and thrown away', 'inline': 'created inside a call and never destroyed',
             'never_destroyed': 'kept in a local and never destroyed'}
HEAT_TEXT = {'hot': 'on a periodic timer', 'repeat': 'on an event', 'once': 'once, at the start', 'unused': 'never'}


def summary(r):
    if r.get('error'):
        return [r['error']]
    c = r['counts']
    out = []
    if c['leaks']:
        out.append('%d handle leaks: %d run on a periodic timer, %d on an event, %d once at the start, %d in code that '
                   'never runs.' % (c['leaks'], c['leaks_hot'], c['leaks_repeat'], c['leaks_once'], c['leaks_unused']))
        for x in [x for x in r['leaks'] if x['heat'] in ('hot', 'repeat')][:10]:
            out.append('  line %d, %s: %s %s (runs %s).' % (x['line'], x['function'], x['creator'],
                                                             RULE_TEXT[x['rule']], HEAT_TEXT[x['heat']]))
    else:
        out.append('No handle leak the text proves.')
    for s in r['start']:
        out.append('%s is defined and nothing calls it: %s.' % (s['name'], 'every variable reads as its default'
                                                                if s['code'] == 'init_globals_not_called' else
                                                                'the "Map Initialization" triggers never run'))
    if c['never_assigned']:
        out.append('%d globals are read and never set (always the default value): %s.' % (
            c['never_assigned'], ', '.join(x['name'] for x in r['never_assigned'][:8]) +
            (', ...' if c['never_assigned'] > 8 else '')))
    return out


def check(path):
    if path.lower().endswith(('.j', '.ai', '.lua')):
        text = jass_ast.read_script(path)
        lang = 'lua' if path.lower().endswith('.lua') else 'jass'
    else:
        from doctor.fix import single_player
        try:
            _a, sc, _strings = single_player.read_map(path)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            return {'error': 'The map cannot be read (%s).' % e, 'lines': ['The map cannot be read.']}
        if sc['bytes'] is None:
            return {'error': 'The map has no script to check.', 'lines': ['The map has no script to check.']}
        lang = sc['language']
        text = sc['bytes'].decode('utf-8', 'surrogateescape')
    if lang != 'jass':
        return {'language': lang, 'lines': ['The script checks read JASS; this script is %s.' % lang]}
    return check_text(text, extended=True)
