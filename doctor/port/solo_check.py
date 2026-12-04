# Finds the check of a map that ends the game at the start when there are too few human players, so the port can say so.
import re


START_SECONDS = 30.0
ENDINGS = ('CustomDefeatBJ', 'CustomVictoryBJ', 'CustomDefeatQuitBJ', 'CustomDefeatRestartBJ', 'CustomDefeatDialogBJ',
           'CustomVictoryQuitBJ', 'CustomVictoryDialogBJ', 'CustomVictorySkipBJ', 'EndGame', 'RemovePlayer',
           'MeleeDoDefeat', 'MeleeDoLeave')
COUNTERS = ('CountPlayersInForceBJ', 'CountPlayersInForceEnum', 'GetPlayers')
SINGLE_TESTS = ('bj_isSinglePlayer', 'ReloadGameCachesFromDisk')
RX_FUNC = re.compile(r'(?m)^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes\b')
RX_ENDFUNCTION = re.compile(r'(?m)^[ \t]*endfunction\b')
RX_STRINGS_COMMENTS = re.compile(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*')
RX_CALLS = re.compile(r'\b([A-Za-z_]\w*)[ \t]*\(')
RX_REF = re.compile(r'\bfunction[ \t]+(\w+)')
RX_EXEC = re.compile(r'\bExecuteFunc[ \t]*\([ \t]*"(\w+)"')
RX_ANY_LOCAL = re.compile(r'(?m)^[ \t]*local[ \t]+\w+[ \t]+(?:array[ \t]+)?(\w+)')
RX_LOCAL = re.compile(r'(?m)^[ \t]*local[ \t]+trigger[ \t]+(\w+)')
VAR = r'(\w+(?:[ \t]*\[[^\]\n]*\])?)'
RX_ACTION = re.compile(r'\bTriggerAddAction[ \t]*\([ \t]*' + VAR + r'[ \t]*,[ \t]*function[ \t]+(\w+)')
RX_COND = re.compile(r'\bTriggerAddCondition[ \t]*\([ \t]*' + VAR + r'[ \t]*,[ \t]*(?:Condition|Filter)[ \t]*\([ \t]*'
                     r'function[ \t]+(\w+)')
RX_TIME_SINGLE = re.compile(
    r'\bTriggerRegisterTimerEventSingle[ \t]*\([ \t]*' + VAR + r'[ \t]*,[ \t]*([0-9.]+)[ \t]*\)'
)
RX_TIME_ONCE = re.compile(
    r'\bTriggerRegisterTimerEvent[ \t]*\([ \t]*' + VAR + r'[ \t]*,[ \t]*([0-9.]+)[ \t]*,[ \t]*false\b'
)
RX_EXEC_TRIGGER = re.compile(r'\b(?:ConditionalTriggerExecute|TriggerExecute|TriggerEvaluate)[ \t]*\([ \t]*' + VAR)
RX_TIMER = re.compile(r'\bTimerStart[ \t]*\([^,\n]*,[ \t]*([0-9.]+)[ \t]*,[ \t]*false[ \t]*,[ \t]*function[ \t]+(\w+)')
RX_CMP = re.compile(r'(<=|>=|==|!=|<|>)[ \t]*(\d+)\b(?![.\w])')
RX_CMP_LEFT = re.compile(r'(?<![\w.])(\d+)[ \t]*(<=|>=|==|<|>)(?!=)')
RX_PLUS_ONE = re.compile(r'set[ \t]+(\w+)[ \t]*=[ \t]*\1[ \t]*\+[ \t]*1\b')
RX_HUMAN = re.compile(r'\b(?:GetPlayerSlotState|GetPlayerController|MAP_CONTROL_USER|PLAYER_SLOT_STATE_PLAYING)\b')
REGISTRATIONS = ('TriggerAddAction', 'TriggerAddCondition', 'TriggerRegister')


def _functions(body_text):
    def left_out(m):
        s = m.group(0)
        if s.startswith('//'):
            return ''
        return s if 'ExecuteFunc' in body_text[max(0, m.start() - 20):m.start()] else '""'
    clean = RX_STRINGS_COMMENTS.sub(left_out, body_text)
    out = {}
    pos = 0
    while True:
        m = RX_FUNC.search(clean, pos)
        if not m:
            break
        f = RX_ENDFUNCTION.search(clean, m.end())
        end_pos = f.start() if f else len(clean)
        out[m.group(1)] = clean[m.end():end_pos]
        pos = end_pos + 1 if f else len(clean)
    return out


def _var(func, v, local_vars):
    v = re.sub(r'\s+', '', v)
    return (func, v) if v in local_vars.get(func, ()) else ('', v)


def _num(s):
    try:
        return float(s)
    except ValueError:
        return None


def _start_functions(fs):
    local_vars = dict((n, set(RX_LOCAL.findall(b))) for n, b in fs.items())
    action_codes, cond_funcs, early = {}, {}, {}
    for n, b in fs.items():
        for m in RX_ACTION.finditer(b):
            action_codes.setdefault(_var(n, m.group(1), local_vars), []).append(m.group(2))
        for m in RX_COND.finditer(b):
            cond_funcs.setdefault(_var(n, m.group(1), local_vars), []).append(m.group(2))
        for rx in (RX_TIME_SINGLE, RX_TIME_ONCE):
            for m in rx.finditer(b):
                t = _num(m.group(2))
                turned_off = re.search(r'\bDisableTrigger[ \t]*\([ \t]*%s[ \t]*\)' % re.escape(m.group(1).strip()), b)
                if t is not None and t <= START_SECONDS and not turned_off:
                    k = _var(n, m.group(1), local_vars)
                    early[k] = min(t, early.get(k, t))
    when_of = {'main': 'map initialization'}
    work_queue = ['main']
    trigger_of = {}

    def entra(f, q, trigger=None):
        if f in fs and f not in when_of:
            when_of[f] = q
            work_queue.append(f)
            if trigger is not None:
                trigger_of[f] = trigger
    for k, t in early.items():
        for f in action_codes.get(k, []) + cond_funcs.get(k, []):
            entra(f, 'at %g s' % t, k)
    while work_queue:
        f = work_queue.pop()
        q = when_of[f]
        for ln in fs[f].split('\n'):
            if any(r in ln for r in REGISTRATIONS):
                continue
            for m in RX_TIMER.finditer(ln):
                t = _num(m.group(1))
                if t is not None and t <= START_SECONDS:
                    entra(m.group(2), q if not t else 'at %g s' % t)
            if 'TimerStart' in ln:
                continue
            for g in RX_CALLS.findall(ln) + RX_REF.findall(ln) + RX_EXEC.findall(ln):
                entra(g, q)
            for m in RX_EXEC_TRIGGER.finditer(ln):
                k = _var(f, m.group(1), local_vars)
                for g in action_codes.get(k, []) + cond_funcs.get(k, []):
                    entra(g, q, k)
    return when_of, trigger_of, cond_funcs


def _under_conditions(body, all_entries=False):
    out = []
    stack = []
    for i, line in enumerate(body.split('\n')):
        s = line.strip()
        if re.match(r'if\b', s):
            stack.append([_cond(s)])
            continue
        if re.match(r'elseif\b', s) and stack:
            stack[-1].append(_cond(s))
            continue
        if re.match(r'else\b', s) and stack:
            stack[-1].append('else')
            continue
        if re.match(r'endif\b', s):
            if stack:
                stack.pop()
            continue
        if stack or all_entries:
            out.append((i, [c for fr in stack for c in fr]))
    return out


def _cond(s):
    m = re.match(r'(?:else)?if\b(.*?)(?:\bthen\b.*)?$', s)
    return m.group(1) if m else s


def _expand(cs, fs):
    out = list(cs)
    for c in cs:
        for g in RX_CALLS.findall(c):
            if g in fs:
                out.append(fs[g])
                for h in RX_REF.findall(fs[g]) + RX_CALLS.findall(fs[g]):
                    if h in fs and h != g:
                        out.append(fs[h])
    return '\n'.join(out)


def lookup(body_text):
    if isinstance(body_text, bytes):
        body_text = body_text.decode('latin-1')
    fs = _functions(body_text)
    if 'main' not in fs:
        return []
    when_of, trigger_of, cond_funcs = _start_functions(fs)
    globals_block, local_vars = set(), {}
    for f in when_of:
        ls = fs[f].split('\n')
        decl = set(RX_ANY_LOCAL.findall(fs[f]))
        for i, cs in _under_conditions(fs[f]):
            m = RX_PLUS_ONE.match(ls[i].strip())
            if m and RX_HUMAN.search(_expand(cs, fs)):
                if m.group(1) in decl:
                    local_vars.setdefault(f, set()).add(m.group(1))
                else:
                    globals_block.add(m.group(1))

    def rx_of(name_list):
        return re.compile(r'\b(?:%s)\b' % '|'.join(sorted(map(re.escape, name_list)))) if name_list else None
    matches = []
    for f, q in when_of.items():
        ls = fs[f].split('\n')
        k = trigger_of.get(f)
        extra = [fs[c] for c in cond_funcs.get(k, []) if c in fs] if k is not None else []
        best = None
        for i, cs in _under_conditions(fs[f], all_entries=True):
            end_pos = [x for x in ENDINGS if re.search(r'\b%s[ \t]*\(' % x, ls[i])]
            if not end_pos:
                continue
            condition_text = '\n'.join([_expand(cs, fs)] + extra)
            single = sorted(set(x for x in SINGLE_TESTS if re.search(r'\b%s\b' % x, condition_text)))
            pluralize = sorted(set(x for x in COUNTERS if re.search(r'\b%s[ \t]*\(' % x, condition_text)))
            rx_counter = rx_of(globals_block | local_vars.get(f, set()))
            uses_counter = bool(rx_counter and rx_counter.search(condition_text))
            n = _fewer_than(condition_text) if (pluralize or uses_counter) else None
            if not single and n is None:
                continue
            human = sorted(set(re.findall(r'\b(?:GetPlayerSlotState|GetPlayerController)\b', condition_text)))
            a = {
                'function': f,
                'when_of': q,
                'minimum': n if n is not None else 2,
                'single': bool(single),
                'end_pos': end_pos,
                'fname': 'GetPlayerName' in condition_text,
                'count': pluralize
                + human
                + (['a counter of human players'] if uses_counter and not pluralize else [])
                + single,
            }
            if best is None:
                best = a
            else:
                best['end_pos'] = sorted(set(best['end_pos']) | set(end_pos))
                best['minimum'] = max(best['minimum'], a['minimum'])
                best['fname'] = best['fname'] or a['fname']
        if best:
            matches.append(best)
    matches.sort(key=lambda a: (a['when_of'] != 'map initialization', a['function']))
    return matches


def _fewer_than(body_text):
    ns = []
    for ln in body_text.split('\n'):
        s = ln.strip()
        if 'exitwhen' in s or 'Player(' in s or 'GetPlayerId' in s or s.startswith(('local', 'call')):
            continue
        for op, n in RX_CMP.findall(s):
            n = int(n)
            v = {'<': n, '<=': n + 1, '>=': n, '>': n + 1, '==': n + 1}.get(op)
            if v is not None and 2 <= v <= 24:
                ns.append(v)
        for n, op in RX_CMP_LEFT.findall(s):
            n = int(n)
            v = {'>': n, '>=': n + 1, '<=': n, '<': n + 1, '==': n + 1}.get(op)
            if v is not None and 2 <= v <= 24:
                ns.append(v)
    return max(ns) if ns else None


def ln(a):
    if a['single'] and a['minimum'] == 2:
        rule = 'in single player (fewer than 2 human players)'
    else:
        rule = 'when it has fewer than %d human players' % a['minimum']
    return ('the map ends the game at the start %s: its function %s, run %s, checks the players (%s%s) and calls %s. '
            'In single player or alone in a LAN game it ends at once; the port keeps the map\'s check'
            % (rule, a['function'], a['when_of'], ', '.join(a['count'][:4]),
               '; it also compares a player name, so one named player may be exempt or the only one it applies to'
               if a.get('fname') else '', ', '.join(a['end_pos'][:3])))


def read_script(file_path):
    if file_path.lower().endswith(('.w3x', '.w3m')):
        from doctor.mpq import mpqread
        a = mpqread.Archive(file_path)
        for n in ('war3map.j', 'scripts' + chr(92) + 'war3map.j'):
            try:
                d = a.read(n)
            except Exception:
                d = None
            if d:
                return d
        return b''
    return open(file_path, 'rb').read()
