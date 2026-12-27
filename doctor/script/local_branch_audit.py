# Finds the script lines, JASS and Lua, that change the game inside a branch that runs for one player only (GetLocalPlayer): the usual cause of a multiplayer desync.
import bisect
import functools
import io
import itertools
import os
import re
from collections import Counter, OrderedDict


LOCAL_SOURCES = re.compile(
    r'\b(?:GetLocalPlayer|__so_local|BlzGetLocalClientWidth|BlzGetLocalClientHeight|'
    r'GetLocalizedString|GetLocalizedHotkey|BlzGetMouseFocusUnit|BlzIsLocalClientActive|'
    r'BlzGetLocale)\b')
TAUTOLOGY = re.compile(r'\bGetLocalPlayer\s*\(\s*\)\s*==\s*GetLocalPlayer\s*\(\s*\)')

FRAME_CREATE = re.compile(
    r'^(?:BlzCreateFrame|BlzCreateSimpleFrame|BlzCreateFrameByType|DzCreateFrame|'
    r'DzCreateSimpleFrame|DzCreateFrameByTagName)$')
FRAME_LOOKUP = re.compile(
    r'^(?:BlzGetFrameByName|BlzGetOriginFrame|BlzFrameGetChild|DzFrameFindByName|'
    r'DzSimpleFrameFindByName|DzSimpleFontStringFindByName|DzSimpleTextureFindByName)$')
EVENT_REGISTER = re.compile(r'^(?:BlzTriggerRegister\w*|DzTriggerRegister\w*)$')

UI = re.compile(
    r'^(?:Dz[A-Z]\w*|Blz(?:Frame|GetFrame|GetOriginFrame|CreateFrame|LoadTOC)\w*|'
    r'DisplayText\w*|DisplayTimedText\w*|ClearTextMessages|PanCamera\w*|SetCamera\w*|'
    r'CameraSet\w*|ResetToGameCamera|StopCamera|SelectUnit|ClearSelection|'
    r'SetTextTagVisibility|ShowInterface|EnableUserControl|EnableUserUI|'
    r'TimerDialogDisplay|MultiboardDisplay|LeaderboardDisplay|QuestSetEnabled|'
    r'FlashQuestDialogButton|SetCineFilter\w*|DisplayCineFilter|EnableOcclusion|'
    r'SetDayNightModels|SetSkyModel|VolumeGroup\w*|SetMusicVolume|StopMusic|'
    r'ClearMapMusic|EnableWorldFogBoundary|FogMaskEnable|FogEnable|PingMinimap\w*|'
    r'SetUnitVertexColor|BlzSetSpecialEffectAlpha|SetUnitAnimation|PlaySoundBJ|'
    r'StartSound|StopSound|BlzFrameSet\w*|BlzFrameGet\w*|BlzGetOriginFrame|'
    r'BlzFrameSetVisible|BlzFrameSetText|BlzFrameSetTexture|BlzEnableCursor|'
    r'SetTerrainFogEx|SetTerrainFog\w*|DisplayTimedTextToForce|DisplayTextToForce|'
    r'SetTextTag\w*|BlzSetUnitName|SetUnitName|BlzFrame\w*)$')

CALLBACK = re.compile(
    r'^(?:TriggerEvaluate|TriggerExecute|ConditionalTriggerExecute|ExecuteFunc|'
    r'ForGroup|ForForce|ForGroupBJ|ForForceBJ|EnumItemsInRect|EnumDestructablesInRect|'
    r'GroupEnum\w*|CountPlayersInForceBJ|TriggerRegister\w*|Filter|Condition|'
    r'EnumUnitsInRange|EnumUnitsOfPlayer|EnumUnitsOfType)$')
RUNS_CALLBACK = re.compile(
    r'\b(?:ForGroup|ForForce|ForGroupBJ|ForForceBJ|EnumItemsInRect|EnumDestructablesInRect|'
    r'GroupEnum\w*|EnumUnitsInRange|EnumUnitsOfPlayer|EnumUnitsOfType)\s*\(')

HANDLE = re.compile(
    r'^(?:GetUnitLoc|GetSpellTargetLoc|GetOrderPointLoc|GetRectCenter|GetWorldBounds|'
    r'GetRandomLocInRect|PolarProjectionBJ|GetCameraTargetPositionLoc|'
    r'GetCameraEyePositionLoc|GetStartLocationLoc|OffsetLocation|Location|'
    r'Create(?:Group|Force|Timer|Trigger|Region|Rect|Multiboard|Leaderboard|TextTag|'
    r'TimerDialog|Dialog|Image|Ubersplat|Lightning|Sound|Quest|Destructable|Item|Unit|'
    r'Corpse|FogModifier)\w*|GetUnits\w*|GetPlayers\w*|Rect|RectFromLoc|'
    r'GetRectFromCircleBJ|AddSpecialEffect\w*|AddSpellEffect\w*|AddLightning\w*|'
    r'DialogAddButton|MultiboardGetItem|MultiboardCreateItem|'
    r'GetPlayerUnitTypeCount|GetPlayerStructureCount|InitHashtable)$')

LOCAL_KEY = re.compile(
    r'(?:Load|Save|HaveSaved)\w*\s*\([^)]*GetHandleId\s*\(\s*GetLocalPlayer|'
    r'(?:Load|Save|HaveSaved)\w*\s*\([^)]*GetLocalPlayer\s*\(|'
    r'\bGetHandleId\s*\(\s*GetLocalPlayer\s*\)')

ENGINE_CALLS = re.compile(
    r'^(?:Create|Destroy|Kill|Remove|Issue|UnitAdd|UnitRemove|UnitApplyTimedLife|'
    r'SetUnit|SetHero|SetPlayer|SetItem|SetDestructable|SetTerrain|Save|Flush|'
    r'EnableTrigger|DisableTrigger|EnableWeatherEffect|SetRandomSeed|GetRandom|'
    r'RandomInt|RandomReal|SetTimeOfDay|'
    r'UnitDamage\w*|AddHeroXP|SetHeroLevel\w*|RemovePlayer|EndGame|CustomDefeat\w*|'
    r'CustomVictory\w*|RestartGame|StoreInteger|StoreReal|StoreBoolean|StoreString|'
    r'SyncStored\w*|CopySaveGame|ForceUIKey|ForceUICancel|TimerStart|PauseTimer|'
    r'ResumeTimer)\w*$')

SUPPRESSED = re.compile(r'^(?:SyncStored\w*|EndGame|SetUnitScale\w*|SetUnitTimeScale\w*|SetUnitVertexColorBJ|'
                        r'SetUnitAnimation\w*|QueueUnitAnimation\w*|SetUnitLookAt|ResetUnitLookAt)$')

WARNING_CATS = ('frame-lookup',)
HASH_WRITE = re.compile(r'^(?:Save\w*|Flush\w*|RemoveSaved\w*)$')
ORDER = ('callback', 'handle', 'engine', 'local-key', 'frame-lookup')

CALL = re.compile(r'(?<![A-Za-z0-9_.:])([A-Za-z_][A-Za-z0-9_]*)\s*\(')
FUNC_REF = re.compile(r'\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)')
EXEC_LITERAL = re.compile(r'\bExecuteFunc\s*\(\s*"([A-Za-z_][A-Za-z0-9_]*)"')
RE_JASS = re.compile(r'^\s*--\s*@jass\s+(\d+)')
FUNC_DEF_JASS = re.compile(r'^\s*(?:private\s+|public\s+|static\s+)?(?:constant\s+)?function\s+'
                           r'([A-Za-z_][A-Za-z0-9_]*)\s+takes\b', re.I)
FUNC_DEF_LUA = re.compile(r'^\s*(?:local\s+)?function\s+([A-Za-z_][A-Za-z0-9_.:]*)\s*\(|'
                          r'^\s*(?:local\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*=\s*function\s*\(')
ASSIGN_JASS = re.compile(r'^\s*(?:local\s+\w+\s+|set\s+)([A-Za-z_]\w*)\s*=(?!=)(.*)$', re.I)
ASSIGN_LUA = re.compile(r'^\s*(?:local\s+)?([A-Za-z_]\w*)\s*=(?!=)(.*)$')

NOT_A_CALL = {'if', 'elseif', 'while', 'for', 'return', 'and', 'or', 'not',
              'function', 'local', 'end', 'then', 'do', 'until', 'repeat',
              'takes', 'returns', 'call', 'set', 'loop', 'exitwhen', 'else'}


def bitmask(body_text, lua=True):
    def _swap(m):
        s = m.group(0)
        if s[0] in '"\'':
            return s[0] * 2
        if s.startswith('--[') or s.startswith('/*'):
            return _breaks(m)
        return ' '
    return (_MASK_LUA if lua else _MASK_JASS).sub(_swap, body_text)


_STR = r'"(?:[^"\\\n]|\\.)*"|' + r"'(?:[^'\\\n]|\\.)*'"
_MASK_LUA = re.compile(_STR + r'|--\[(=*)\[.*?\]\1\]|--[^\n]*', re.S)
_MASK_JASS = re.compile(_STR + r'|//[^\n]*|/\*.*?\*/', re.S)


def _breaks(m):
    return ' ' + '\n' * m.group(0).count('\n')


_FUNCTION_LUA = re.compile(r'^(?:(?:local\s+)?function\b|\w[\w.:]*\s*=\s*function\b)')
_IF_LUA = re.compile(r'^if\b.*\bthen\b')
_FOR_LUA = re.compile(r'^for\b.*\bdo\b')
_WHILE_LUA = re.compile(r'^while\b.*\bdo\b')
_ANONYMOUS_LUA = re.compile(r'\bfunction\s*\(')
_FUNCTION_JASS = re.compile(r'^(?:private\s+|public\s+|static\s+)?(?:constant\s+)?function\b', re.I)
_IF_JASS = re.compile(r'^if\b', re.I)
_LOOP_JASS = re.compile(r'^loop\b', re.I)
_END_LUA = re.compile(r'\bend\b')
_UNTIL_LUA = re.compile(r'\buntil\b')
_ELSE_LUA = re.compile(r'^(else|elseif)\b')
_ELSE_JASS = re.compile(r'^(else|elseif)\b', re.I)
_STATEMENT = re.compile(r'^(?:if|elseif|while|until|return)\b')
_RETURN = re.compile(r'\breturn\b')
_WORD_RUN = re.compile(r'\w+')


def _opens_block(t, lua):
    s = t.strip()
    if not s:
        return None
    if lua:
        com_funcao = 'function' in s
        if com_funcao and _FUNCTION_LUA.match(s):
            return 'function'
        if s.startswith('if') and _IF_LUA.match(s):
            return 'if'
        if s.startswith('for') and _FOR_LUA.match(s):
            return 'for'
        if s.startswith('while') and _WHILE_LUA.match(s):
            return 'while'
        if s == 'do':
            return 'do'
        if s == 'repeat':
            return 'repeat'
        if com_funcao and _ANONYMOUS_LUA.search(s):
            return 'anonymous'
        return None
    if _FUNCTION_JASS.match(s):
        return 'function'
    if _IF_JASS.match(s):
        return 'if'
    if _LOOP_JASS.match(s):
        return 'loop'
    return None


_OPENS_JASS = re.compile(
    r'^[^\S\n]*(?:(?:private\s+|public\s+|static\s+)?(?:constant\s+)?function|if|loop)\b', re.I | re.M
)
_CLOSES_JASS = re.compile(r'\bend(?:if|loop|function)\b', re.I)


_OPENS_LOWER = re.compile(
    r'\n[^\S\n]*(?:(?:(?:private|public|static)[^\S\n]+)?(?:constant[^\S\n]+)?function|if|loop)\b'
)
_CLOSES_LOWER = re.compile(r'end(?<!\wend)(?:if|loop|function)\b')


def _closes_block(t, lua):
    s = t.strip()
    if not s:
        return 0
    if lua:
        return (len(_END_LUA.findall(s)) if 'end' in s else 0) + (len(_UNTIL_LUA.findall(s)) if 'until' in s else 0)
    return len(_CLOSES_JASS.findall(s))


@functools.lru_cache(maxsize=65536)
def _category_of(c):
    if FRAME_CREATE.match(c):
        return 'handle'
    if FRAME_LOOKUP.match(c):
        return 'frame-lookup'
    if EVENT_REGISTER.match(c):
        return 'callback'
    if c in ('BlzSendSyncData', 'DzSyncData', 'DzSyncBuffer'):
        return None
    if SUPPRESSED.match(c):
        return None
    if UI.match(c):
        return None
    if CALLBACK.match(c):
        return 'callback'
    if HANDLE.match(c):
        return 'handle'
    if ENGINE_CALLS.match(c):
        return 'engine'
    return None


def _def_name(line, lua):
    if lua:
        m = FUNC_DEF_LUA.match(line)
        return (m.group(1) or m.group(2)) if m else None
    m = FUNC_DEF_JASS.match(line)
    return m.group(1) if m else None


@functools.lru_cache(maxsize=65536)
def _opaque(c):
    return _category_of(c) is not None or UI.match(c) is not None


def _calls(line, raw_line, defined_ones):
    out = [c for c in (m.group(1) for m in CALL.finditer(line)) if c in defined_ones]
    if RUNS_CALLBACK.search(line):
        out += [c for c in FUNC_REF.findall(line) if c in defined_ones]
    out += [c for c in EXEC_LITERAL.findall(raw_line) if c in defined_ones]
    return [c for c in out if not _opaque(c)]


class _FromBody(object):
    def __init__(self, read_data, half):
        self.read_data, self.half = read_data, half

    def get(self, f, _default=()):
        return self.read_data(f)[self.half]


class _Closer(object):
    def __init__(self, body):
        self.body = body
        self.read_count = {}
        self.effects, self.edges = _FromBody(self._read, 0), _FromBody(self._read, 1)
        self.memo = {}

    def _read(self, f):
        r = self.read_count.get(f)
        if r is None:
            r = self.read_count[f] = self.body(f)
        return r

    def from_(self, root):
        if root in self.memo:
            return self.memo[root]
        seen = {root}
        work_queue = [(root, [root])]
        finding = None
        k = 0
        while k < len(work_queue) and finding is None:
            f, cpath = work_queue[k]
            k += 1
            efs = self.effects.get(f)
            for cat in ORDER:
                for c_cat, c in efs:
                    if c_cat == cat and cat not in WARNING_CATS:
                        finding = (cat, cpath + [c])
                        break
                if finding:
                    break
            if finding:
                break
            for g in self.edges.get(f):
                if g not in seen:
                    seen.add(g)
                    work_queue.append((g, cpath + [g]))
        self.memo[root] = finding
        return finding


_ORIG_CATEGORY = _category_of
_ORIG_CALLS = _calls
_ORIG_CLOSER = _Closer


def _native_lba(raw_bytes, lua, fname, maximum, follow):
    if _category_of is not _ORIG_CATEGORY or _calls is not _ORIG_CALLS or _Closer is not _ORIG_CLOSER:
        return None
    try:
        from doctor.script import lint_native
        nat = lint_native.load_data()
    except Exception:
        return None
    if nat is None:
        return None
    raw_lines = raw_bytes.split('\n')
    marks = []
    if lua and '@jass' in raw_bytes:
        for i, line in enumerate(raw_lines):
            m = RE_JASS.match(line) if '@jass' in line else None
            if m:
                marks.append((i, int(m.group(1))))
    r = nat.lba(raw_bytes, lua, maximum, follow, marks)
    if r is None:
        return None
    n_lines, recs = r
    if n_lines != len(raw_lines):
        return None
    matches = []
    for txt_ln, jl, fn, cat, call_name, via in recs:
        if txt_ln >= len(raw_lines):
            return None
        a = OrderedDict([
            ('file_name', fname), ('ln', txt_ln + 1), ('jass', jl), ('function', fn),
            ('category', cat), ('call_expr', call_name),
            ('body_text', raw_lines[txt_ln].strip()[:150]),
        ])
        if via:
            a['via'] = via
        matches.append(a)
    return matches, lua, n_lines


def analyze(file_path, maximum=400, follow=True):
    with io.open(file_path, encoding='utf-8', errors='replace') as fh:
        raw_bytes = fh.read()
    lua = not file_path.lower().endswith('.j')
    return analyze_text(raw_bytes, lua, os.path.basename(file_path), maximum, follow)


def analyze_text(raw_bytes, lua, fname='script', maximum=400, follow=True):
    if not lua:
        from doctor.script import jass_ast
        raw_bytes = jass_ast.lone_cr_to_lf(raw_bytes)
    raw_bytes = raw_bytes.replace('\r\n', '\n').replace('\r', '\n')
    _nat = _native_lba(raw_bytes, lua, fname, maximum, follow)
    if _nat is not None:
        return _nat
    body_text = bitmask(raw_bytes, lua)
    raw_lines = raw_bytes.split('\n')
    line_list = body_text.split('\n')

    if not LOCAL_SOURCES.search(body_text):
        return [], lua, len(line_list)

    marks = []
    if lua and '@jass' in raw_bytes:
        for i, line in enumerate(raw_lines):
            m = RE_JASS.match(line) if '@jass' in line else None
            if m:
                marks.append((i, int(m.group(1))))
    marked = set(i for i, _j in marks)
    defs = []
    low = body_text.lower()
    plain_globals = len(low) == len(body_text) and not any(c in body_text for c in '\u017f\u0130\u0131')
    only_with = 'takes' if plain_globals and not lua else 'function'
    for i, line in enumerate(low.split('\n')):
        if 'function' in line and only_with in line and i not in marked:
            nd = _def_name(line_list[i], lua)
            if nd:
                defs.append((i, nd))
    defined_ones = set(nd for _line, nd in defs)
    def_lines = [x[0] for x in defs]
    mark_lines = [i for i, _j in marks]
    segments = {}
    for k, (_line, nd) in enumerate(defs):
        segments.setdefault(nd, []).append(k)

    def where(i):
        k, j = bisect.bisect_right(def_lines, i) - 1, bisect.bisect_right(mark_lines, i) - 1
        return defs[k][1] if k >= 0 else None, marks[j][1] if j >= 0 else None

    def body(fn):
        effects, edges = [], []
        for k in segments.get(fn, ()):
            for i in range(defs[k][0] + 1, defs[k + 1][0] if k + 1 < len(defs) else len(line_list)):
                line = line_list[i]
                if '(' not in raw_lines[i] or i in marked:
                    continue
                for c in _calls(line, raw_lines[i], defined_ones):
                    if c != fn:
                        edges.append(c)
                for m in CALL.finditer(line):
                    c = m.group(1)
                    if (c in defined_ones and not _opaque(c)) or c in NOT_A_CALL or c.lower() in NOT_A_CALL:
                        continue
                    cat = _category_of(c)
                    if cat and not HASH_WRITE.match(c):
                        effects.append((cat, c))
        return effects, edges
    closure = _Closer(body)

    def new(i, cat, call_expr, jl, fn, via=None):
        a = OrderedDict([
            ('file_name', fname), ('ln', i + 1), ('jass', jl), ('function', fn),
            ('category', cat), ('call_expr', call_expr),
            ('body_text', raw_lines[i].strip()[:150]),
        ])
        if via:
            a['via'] = via
        return a

    stack = []
    local_var_names = set()
    matches = []

    def left_out(n):
        for _ in range(n):
            if not stack:
                return
            b = stack.pop()
            if b['kind'] == 'if' and b['ret'] and b['local'] and \
                    not any(x['local'] for x in stack):
                for x in reversed(stack):
                    if x['kind'] == 'function':
                        x['local'] = True
                        break

    def to_read():
        if lua:
            yield from range(len(line_list))
            return
        pos = line_starts
        cuts = [0] + [i for i in def_lines if i] + [len(line_list)]
        sources = sorted(with_source)
        if plain_globals:
            opening = [m.start() for m in _OPENS_LOWER.finditer('\n' + low)]
            closing = [m.start() for m in _CLOSES_LOWER.finditer(low)]
        for a, b in zip(cuts, cuts[1:]):
            if not stack and bisect.bisect_left(sources, a) == bisect.bisect_left(sources, b):
                begin, end_pos = pos[a], pos[b]
                if plain_globals:
                    identical = bisect.bisect_left(opening, end_pos) - bisect.bisect_left(opening, begin) == \
                        bisect.bisect_left(closing, end_pos) - bisect.bisect_left(closing, begin)
                else:
                    identical = len(_OPENS_JASS.findall(body_text, begin, end_pos)) == len(
                        _CLOSES_JASS.findall(body_text, begin, end_pos)
                    )
                if identical:
                    continue
            yield from range(a, b)

    line_starts = list(itertools.accumulate(map(len, line_list), lambda x, n: x + n + 1, initial=0))
    with_source = set(bisect.bisect_right(line_starts, m.start()) - 1 for m in LOCAL_SOURCES.finditer(body_text))

    for i in to_read():
        line = line_list[i]
        s = line.strip()
        if not s:
            continue
        is_else = (s.startswith('else') and bool(_ELSE_LUA.match(s))) if lua else bool(_ELSE_JASS.match(s))
        opens = _opens_block(s, lua)
        on_close = _closes_block(s, lua)
        if opens == 'function':
            local_var_names = set()

        if not (opens and on_close):
            left_out(on_close)

        local_here = any(b['local'] for b in stack)

        def reads_local(t):
            return (i in with_source and bool(LOCAL_SOURCES.search(TAUTOLOGY.sub(' true ', t)))) or \
                (bool(local_var_names) and not local_var_names.isdisjoint(_WORD_RUN.findall(t)))
        owned = reads_local(s)

        ma = (ASSIGN_LUA if lua else ASSIGN_JASS).match(s) if '=' in s and not opens else None
        if ma and not _STATEMENT.match(s):
            del_name = ma.group(1)
            if reads_local(ma.group(2)):
                local_var_names.add(del_name)
            else:
                local_var_names.discard(del_name)

        if opens and not on_close:
            stack.append({'local': local_here or (owned and opens != 'function'),
                          'kind': opens, 'ret': False})
            local_here = stack[-1]['local']
        elif opens and on_close:
            if on_close > 1:
                left_out(on_close - 1)
                local_here = any(b['local'] for b in stack)
            if opens == 'if' and owned and not local_here and _RETURN.search(s):
                for x in reversed(stack):
                    if x['kind'] == 'function':
                        x['local'] = True
                        break
            local_here = local_here or owned
        elif is_else and stack:
            local_here = stack[-1]['local'] or owned or any(b['local'] for b in stack[:-1])
            stack[-1]['local'] = local_here

        if s.startswith('return') and _RETURN.match(s) and stack and stack[-1]['kind'] == 'if':
            stack[-1]['ret'] = True

        if not local_here:
            continue
        fn, jl = where(i)
        if LOCAL_KEY.search(line):
            matches.append(new(i, 'local-key', 'hashtable@GetLocalPlayer', jl, fn))
        followed = set()
        for m in CALL.finditer(line):
            c = m.group(1)
            if c in NOT_A_CALL or c.lower() in NOT_A_CALL:
                continue
            if c in defined_ones and not _opaque(c):
                if follow and c not in followed and c != fn:
                    followed.add(c)
                    r = closure.from_(c)
                    if r:
                        matches.append(new(i, r[0], c, jl, fn, ' > '.join(r[1])))
                continue
            cat = _category_of(c)
            if cat:
                matches.append(new(i, cat, c, jl, fn))
            if len(matches) >= maximum:
                return matches, lua, len(line_list)
        if follow:
            for c in _calls(line, raw_lines[i], defined_ones):
                if c in followed or c == fn:
                    continue
                followed.add(c)
                r = closure.from_(c)
                if r:
                    matches.append(new(i, r[0], c, jl, fn, ' > '.join(r[1])))
        if len(matches) >= maximum:
            return matches, lua, len(line_list)
    return matches, lua, len(line_list)


MINIFIED_AVERAGE = 2000


def reforged_items(body_text, lua, item, limit=5, maximum=2000):
    line_list = body_text.replace('\r\n', '\n').replace('\r', '\n').count('\n') + 1
    if len(body_text) > 50000 and len(body_text) // line_list > MINIFIED_AVERAGE:
        return [item('check_failed', 'info', 'The local player branch audit did not run: the script is minified '
                     '(%d line(s) of %d characters on average), and it reads the script line by line.'
                     % (line_list, len(body_text) // line_list), 'none', check='local_branch_audit')]
    matches = [a for a in analyze_text(body_text, lua, 'war3map.lua' if lua else 'war3map.j', maximum)[0]
               if a['category'] not in WARNING_CATS and not HASH_WRITE.match(a['call_expr'])]
    if not matches:
        return []
    by_line = OrderedDict()
    for a in matches:
        by_line.setdefault(a['ln'], a)
    sites = list(by_line.values())

    def where(a):
        o = a['call_expr'] + (' via ' + a['via'] if a.get('via') else '')
        return '%s line %d (%s)' % (a['function'] or 'top level', a['ln'], o)
    return [item('local_branch_changes', 'info', 'The script changes the game state inside a branch that runs for '
                 'one player only (GetLocalPlayer) on %d line(s)%s: %s%s. A change that runs on one machine and not on '
                 'the others is the usual cause of a multiplayer desync. This is a heuristic: if the map desyncs, read '
                 'these lines first.' % (len(sites), ' (the first %d checked)' % maximum if len(matches) >= maximum
                                         else '', '; '.join(where(a) for a in sites[:limit]),
                                         ', ...' if len(sites) > limit else ''),
                 'none', count=len(sites), kinds=dict(Counter(a['category'] for a in matches)),
                 sites=[{'line': a['ln'], 'function': a['function'], 'kind': a['category'], 'call': a['call_expr'],
                         'via': a.get('via')} for a in sites[:limit]])]


def hash_key(a):
    return (a['function'] or '', a['category'], a['call_expr'], re.sub(r'\s+', ' ', a['body_text']))


def stats(matches, lua, n_lines, file_path, base=None):
    L = []
    L.append('local_branch_audit  -  %s (%d lines of %s)'
             % (os.path.basename(file_path), n_lines, 'Lua' if lua else 'JASS'))
    if base is not None:
        L.append('  only what is new against %s (%d findings there)' % (os.path.basename(base[0]), base[1]))
    if not matches:
        L.append('  no game change inside a local player branch.')
        return '\n'.join(L)
    c = Counter(a['category'] for a in matches)
    L.append('  FINDINGS: %d   (engine=%d callback=%d handle=%d local-key=%d)   frame-lookup warnings=%d'
             % (sum(v for k, v in c.items() if k not in WARNING_CATS), c['engine'], c['callback'],
                c['handle'], c['local-key'], c['frame-lookup']))
    L.append('')
    L.append('  category      explanation')
    L.append('  engine        changes synced state: runs on one machine and not on the other')
    L.append('  callback      each run and/or a thread: the COUNT diverges (= ipse registration)')
    L.append('  handle        allocates a handle on one machine only: changes the reuse order (= ipse)')
    L.append('  local-key     reads/writes a hashtable with the local player as key: the content differs per machine')
    L.append('  frame-lookup  WARNING: the first lookup of a frame creates the handle; read case by case')
    L.append('  (via = the script function called in the branch and the path to the effect)')
    L.append('')
    for cat in ORDER:
        cluster = [a for a in matches if a['category'] == cat]
        if not cluster:
            continue
        L.append('== %s (%d)' % (cat.upper(), len(cluster)))
        by_call = Counter(a['call_expr'] for a in cluster)
        L.append('   by call: %s' % dict(by_call.most_common(12)))
        for a in cluster[:60]:
            L.append('   %6d  jass=%-7s %-38s %s'
                     % (a['ln'], a['jass'] if a['jass'] else '-',
                        (a['function'] or '?')[:38], a['call_expr']))
            if a.get('via'):
                L.append('           via %s' % a['via'][:160])
            L.append('           %s' % a['body_text'][:120])
        if len(cluster) > 60:
            L.append('   ... +%d' % (len(cluster) - 60))
        L.append('')
    return '\n'.join(L)
