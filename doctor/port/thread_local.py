# Finds the threads and the handle-creating calls reached from code that runs on one machine only (they desync).
import os

from doctor.port import fast_rx as re


RX_FUNCTION = re.compile(r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes\b')
RX_CALL = re.compile(r'\b(\w+)[ \t]*\(')
RX_EXEC = re.compile(r'\bExecuteFunc[ \t]*\([ \t]*"(\w+)"')
THREAD = re.compile(r'\b(TriggerEvaluate|TriggerExecute|TriggerExecuteWait|ConditionalTriggerExecute|ExecuteFunc|'
                    r'ForForce|ForGroup|ForGroupBJ|EnumItemsInRect|EnumItemsInRectBJ|EnumDestructablesInRect|'
                    r'EnumDestructablesInRectAll|EnumDestructablesInCircleBJ)[ \t]*\(')
CREATES = re.compile(
    r'\b(CreateTrigger|CreateTimer|CreateGroup|CreateForce|Location|Rect|RectFromLoc|CreateRegion|'
    r'InitHashtable|AddSpecialEffect|AddSpecialEffectLoc|AddSpecialEffectTarget|CreateTextTag|CreateUnit|'
    r'CreateUnitByName|CreateUnitAtLoc|CreateItem|CreateDestructable|BlzCreateFrame|BlzCreateSimpleFrame|'
    r'BlzCreateFrameByType|Condition|Filter|TriggerAddAction|TriggerAddCondition|CreateSound|'
    r'CreateLeaderboard|CreateMultiboard|DialogCreate|DialogAddButton|CreateImage|AddLightning|'
    r'AddLightningEx|CreateFogModifierRect|CreateFogModifierRadius|CreateQuest|CreateTimerDialog|'
    r'GetUnitLoc|GetSpellTargetLoc|GetRectCenter|CreateMinimapIcon|CreateMinimapIconOnUnit|'
    r'TriggerRegister\w+|BlzTriggerRegister\w+|CreateCameraSetup|CreateUnitPool|CreateItemPool|'
    r'AddWeatherEffect|BlzCreateUnitWithSkin|BlzCreateItemWithSkin|CreateTrackable|CreateUbersplat)'
    r'[ \t]*\('
)
RX_LOCAL_BODY = re.compile(r'\b(?:call|return)[ \t]+(\w+)[ \t]*\(')
RX_COMMENT = re.compile(r'//[^\r\n]*')

BLIZZARD_REF = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0', 'blizzard.j')
)
RX_GROUPENUM = re.compile(r'\b(GroupEnumUnits\w*)[ \t]*\(')
RX_PARAMS = re.compile(r'\btakes[ \t]+(.*?)[ \t]+returns\b')
_BJ_CACHE = {}


def _args(body_text, i):
    out, max_depth, begin, k, n = [], 0, i, i, len(body_text)
    while k < n:
        ch = body_text[k]
        if ch in '"\'':
            k += 1
            while k < n and body_text[k] != ch:
                k += 2 if body_text[k] == '\\' else 1
        elif ch in '([':
            max_depth += 1
        elif ch in ')]':
            if max_depth == 0:
                break
            max_depth -= 1
        elif ch == ',' and max_depth == 0:
            out.append(body_text[begin:k].strip())
            begin = k + 1
        elif ch in '\r\n':
            break
        k += 1
    last_pos = body_text[begin:k].strip()
    if out or last_pos:
        out.append(last_pos)
    return out


def _bj_table(file_path=None):
    file_path = os.path.abspath(file_path or BLIZZARD_REF)
    if file_path in _BJ_CACHE:
        return _BJ_CACHE[file_path]
    if not os.path.isfile(file_path):
        raise SystemExit('ABORTS: the reference %s is missing (thread_local.bj_dirty)' % file_path)
    body_text = open(file_path, 'rb').read().decode('latin-1').replace('\r\n', '\n').replace('\r', '\n')
    fs = functions(body_text)
    params, th, cr, cond, calls = {}, {}, {}, {}, {}
    for f, c in fs.items():
        m = RX_PARAMS.search(c[:c.find('\n') if '\n' in c else len(c)])
        ps = m.group(1).strip() if m else 'nothing'
        params[f] = [] if ps == 'nothing' else [p.split()[-1] for p in ps.split(',')]
        cond[f] = {}
        for t in sorted(set(x.group(1) for x in THREAD.finditer(c) if x.group(1) not in fs)):
            th.setdefault(f, f + '>' + t)
        for t in sorted(set(x.group(1) for x in CREATES.finditer(c) if x.group(1) not in fs)):
            cr.setdefault(f, f + '>' + t)
        for x in RX_GROUPENUM.finditer(c):
            a = _args(c, x.end())
            filtro = (a[-2] if x.group(1).endswith('Counted') else a[-1]) if len(a) >= 2 else ''
            if filtro == 'null':
                continue
            if filtro in params[f]:
                cond[f].setdefault(params[f].index(filtro), f + '>' + x.group(1))
            else:
                th.setdefault(f, f + '>' + x.group(1))
        calls[f] = [(x.group(1), x.end()) for x in RX_CALL.finditer(c) if x.group(1) in fs and x.group(1) != f]
    change = True
    while change:
        change = False
        for f in sorted(fs):
            for g, pos in calls[f]:
                if g in th and f not in th:
                    th[f] = f + '>' + th[g]
                    change = True
                if g in cr and f not in cr:
                    cr[f] = f + '>' + cr[g]
                    change = True
                if cond[g]:
                    a = _args(fs[f], pos)
                    for k, chain in sorted(cond[g].items()):
                        arg = a[k] if k < len(a) else ''
                        if arg == 'null':
                            continue
                        if arg in params[f]:
                            j = params[f].index(arg)
                            if j not in cond[f]:
                                cond[f][j] = f + '>' + chain
                                change = True
                        elif f not in th:
                            th[f] = f + '>' + chain
                            change = True
    dirty = dict((f, ('thread', th[f]) if f in th else ('cria', cr[f])) for f in fs if f in th or f in cr)
    cond = dict((f, d) for f, d in cond.items() if d and f not in th)
    _BJ_CACHE[file_path] = (dirty, cond)
    return dirty, cond


def _bj_in_span(segment, fs, creation):
    dirty, cond = _bj_table()
    out = []
    for m in RX_CALL.finditer(segment):
        g = m.group(1)
        if (
            g in fs
            or (g not in dirty and g not in cond)
            or THREAD.match(g + '(')
            or (creation and CREATES.match(g + '('))
        ):
            continue
        s = dirty.get(g)
        if s and s[0] == 'thread':
            out.append((g, 'thread', s[1]))
            continue
        a = _args(segment, m.end())
        chain = next((c for k, c in sorted(cond.get(g, {}).items()) if (a[k] if k < len(a) else '') != 'null'), None)
        if chain:
            out.append((g, 'thread', chain))
        elif s:
            out.append((g, 'cria', s[1]))
    return out


def _bj_found(segment, fs, creation):
    th, cr = set(), set()
    for _g, classe, chain in _bj_in_span(segment, fs, creation):
        if classe == 'thread':
            th.add(chain)
        elif creation:
            cr.add('+' + chain)
    return th, cr


def functions(body_text):
    pos = [(m.start(), m.group(1)) for m in RX_FUNCTION.finditer(body_text)]
    out = {}
    for k, (a, fname) in enumerate(pos):
        b = pos[k + 1][0] if k + 1 < len(pos) else len(body_text)
        out[fname] = RX_COMMENT.sub('', body_text[a:b])
    return out


RX_LINE = re.compile(r'[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$')
RX_LOCAL = re.compile(r'\bGetLocalPlayer[ \t]*\([ \t]*\)')
RX_LOCAL_NE = re.compile(r'\bGetLocalPlayer[ \t]*\([ \t]*\)[ \t]*!=|!=[ \t]*GetLocalPlayer[ \t]*\([ \t]*\)')


def local_regions(body, elseif_local=False):
    nameless = RX_COMMENT.sub(lambda m: ' ' * len(m.group()), body)
    out, stack = [], []
    for m in RX_LINE.finditer(nameless):
        txt_ln = m.group().strip()
        if re.match(r'if\b', txt_ln):
            if stack:
                stack[-1]['plain_globals'] = False
            stack.append(
                {
                    'loc': bool(RX_LOCAL.search(txt_ln)),
                    'ne': bool(RX_LOCAL_NE.search(txt_ln)),
                    'begin': m.end(),
                    'plain_globals': True,
                    'ret': False,
                    'branch': None,
                }
            )
        elif not stack:
            continue
        elif re.match(r'(elseif|else)\b', txt_ln):
            stack[-1]['plain_globals'] = False
            if elseif_local and not stack[-1]['loc']:
                if stack[-1]['branch'] is not None:
                    out.append((stack[-1]['branch'], m.start()))
                stack[-1]['branch'] = m.end() if re.match(r'elseif\b', txt_ln) and RX_LOCAL.search(txt_ln) else None
        elif re.match(r'endif\b', txt_ln):
            b = stack.pop()
            if b['branch'] is not None:
                out.append((b['branch'], m.start()))
            if b['loc']:
                out.append((b['begin'], m.start()))
                if b['ne'] and b['plain_globals'] and b['ret']:
                    out.append((m.end(), len(body)))
        elif re.match(r'return\b', txt_ln):
            stack[-1]['ret'] = True
        elif txt_ln and not re.match(r'set[ \t]+\w+[ \t]*=[ \t]*null\b', txt_ln):
            stack[-1]['plain_globals'] = False
    out.sort()
    joined_ones = []
    for a, b in out:
        if joined_ones and a <= joined_ones[-1][1]:
            joined_ones[-1] = (joined_ones[-1][0], max(b, joined_ones[-1][1]))
        else:
            joined_ones.append((a, b))
    return joined_ones


def _roots_of(fs, branches, extra_roots=None, elseif_local=False):
    roots = [(r, 'recipe root') for r in (extra_roots or ()) if r in fs]
    for fname, c in fs.items():
        if fname.startswith('KK_loc_'):
            m = RX_LOCAL_BODY.search(c)
            if m and m.group(1) in fs:
                roots.append((m.group(1), fname))
        elif branches and RX_LOCAL.search(c):
            for a, b in local_regions(c, elseif_local):
                for g in set(RX_CALL.findall(c[a:b])) | set(RX_EXEC.findall(c[a:b])):
                    if g in fs and g != fname:
                        roots.append((g, 'local branch of ' + fname))
    return roots


def audit(body_text, creation=False, branches=False, roots=None, elseif_local=False, bj=False):
    fs = functions(body_text)
    roots = _roots_of(fs, branches, roots, elseif_local)
    file_path = {}
    work_queue = [(r, [loc]) for r, loc in roots]
    while work_queue:
        f, cpath = work_queue.pop(0)
        if f in file_path or f not in fs:
            continue
        file_path[f] = cpath
        c = fs[f]
        next_item = set(m.group(1) for m in RX_CALL.finditer(c))
        next_item |= set(RX_EXEC.findall(c))
        for g in next_item:
            if g in fs and g not in file_path:
                work_queue.append((g, cpath + [f]))
    matches = []

    def _find(c):
        th = set(m.group(1) for m in THREAD.finditer(c))
        cr = set('+' + m.group(1) for m in CREATES.finditer(c)) if creation else set()
        if bj:
            a, b = _bj_found(c, fs, creation)
            th |= a
            cr |= b
        return sorted(th) + sorted(cr)
    for f in sorted(file_path):
        ths = _find(fs[f])
        if ths:
            matches.append((f, ths, ' <- '.join([f] + list(reversed(file_path[f])))))
    if branches:
        for f in sorted(fs):
            if f in file_path or not RX_LOCAL.search(fs[f]):
                continue
            segments = ''.join(fs[f][a:b] for a, b in local_regions(fs[f], elseif_local))
            ths = _find(segments)
            if ths:
                matches.append((f, ths, f + ' (local branch)'))
    return matches


def local_closure(body_text, branches=False, roots=None, elseif_local=False, bj=False):
    fs = functions(body_text)
    seen = set()
    work_queue = [g for g, _q in _roots_of(fs, branches, roots, elseif_local)]
    while work_queue:
        f = work_queue.pop()
        if f in seen or f not in fs:
            continue
        seen.add(f)
        work_queue.extend(g for g in set(RX_CALL.findall(fs[f])) | set(RX_EXEC.findall(fs[f])) if g not in seen)
    if bj:
        segments = [fs[f] for f in seen]
        if branches:
            segments += [fs[f][a:b] for f in sorted(fs) if RX_LOCAL.search(fs[f])
                         for a, b in local_regions(fs[f], elseif_local)]
        seen |= set(g for t in segments for g, _c, _k in _bj_in_span(t, fs, True))
    return seen


def bj_new(body_text, branches=False, roots=None, elseif_local=False):
    before = set(
        (f, x)
        for f, ths, _c in audit(body_text, creation=True, branches=branches, roots=roots, elseif_local=elseif_local)
        for x in ths
    )
    out = []
    for f, ths, cpath in audit(
        body_text, creation=True, branches=branches, roots=roots, elseif_local=elseif_local, bj=True
    ):
        out += [(f, x, cpath) for x in ths if (f, x) not in before]
    return out


RX_SLOT = re.compile(
    r'set[ \t]+st___prototype(\d+)\[(\d+)\][ \t]*=[ \t]*CreateTrigger\(\)\s*'
    r'call[ \t]+TriggerAddAction\([ \t]*st___prototype\1\[\2\][ \t]*,[ \t]*function[ \t]+(\w+)[ \t]*\)'
)
RX_ST_LIT = re.compile(r'\b(TriggerEvaluate|TriggerExecute)[ \t]*\([ \t]*st___prototype(\d+)\[[ \t]*\(?[ \t]*(\d+)'
                       r'[ \t]*\)?[ \t]*\][ \t]*\)')
RX_SC_LIT = re.compile(r'\bsc___prototype(\d+)_(evaluate|execute)[ \t]*\([ \t]*(\d+)[ \t]*(,[ \t]*|(?=\)))')
RX_SC_ANY = re.compile(r'\bsc___prototype\d+_(?:evaluate|execute)[ \t]*\(')
RX_SLOT_M = re.compile(
    r'set[ \t]+st__([A-Za-z]\w*)[ \t]*=[ \t]*CreateTrigger\(\)\s*call[ \t]+TriggerAddCondition\([ \t]*'
    r'st__\1[ \t]*,[ \t]*Condition\([ \t]*function[ \t]+(\w+)[ \t]*\)[ \t]*\)'
)
RX_ST_M = re.compile(r'\bTriggerEvaluate[ \t]*\([ \t]*st__([A-Za-z]\w*)[ \t]*\)')
RX_SC_M = re.compile(r'\bsc__([A-Za-z]\w*)[ \t]*\(')
RX_REF = re.compile(r'\bfunction[ \t]+(\w+)')
RX_EXEC_LIT = re.compile(r'\bExecuteFunc[ \t]*\([ \t]*"(\w+)"[ \t]*\)')
COPY = 'KKH_'
COPY_CODE = 'KKHC_'
WAITS = re.compile(r'\b(TriggerSleepAction|PolledWait|TriggerWaitOnSleeps|GetTriggeringTrigger|GetTriggerEvalCount|'
                   r'GetTriggerExecCount)[ \t]*\(')


def _gaps_of(body_text):
    pos = [(m.start(), m.group(1)) for m in RX_FUNCTION.finditer(body_text)]
    out = {}
    for k, (a, fname) in enumerate(pos):
        end_pos = re.compile(r'(?m)^[ \t]*endfunction\b[^\r\n]*(?:\r\n|\r|\n|$)').search(body_text, a)
        out[fname] = (a, end_pos.end() if end_pos else (pos[k + 1][0] if k + 1 < len(pos) else len(body_text)))
    return out


def fixable(body_text, turns_done=8, methods=False, calls=None, roots=None, elseif_local=False):
    info = {'replacements': 0, 'copies': [], 'failures': []}
    nl = '\r\n' if '\r\n' in body_text[:65536] else '\n'
    rx_kkh = re.compile(r'\b%s\w+' % COPY)
    if roots:
        vaos0 = _gaps_of(body_text)
        info['failures'] += ['root without a function: %s' % r for r in roots if r not in vaos0]
        if info['failures']:
            return body_text, info
    for _goes_back in range(turns_done):
        slots = dict(((n, k), sa) for n, k, sa in RX_SLOT.findall(body_text))
        mslots = dict(RX_SLOT_M.findall(body_text)) if methods else {}
        gaps_found = _gaps_of(body_text)
        closure = local_closure(body_text, branches=True, roots=roots, elseif_local=elseif_local)
        new_ones = []

        def swap_calls(body, where):
            for cmd, targets in (calls or {}).items():
                if cmd not in body:
                    continue
                missing = [g for g in targets if g not in gaps_found]
                if missing:
                    info['failures'].append('%s: %s without the function %s' % (where, cmd, ', '.join(missing)))
                    continue
                for g in targets:
                    new_ones.append((COPY + g, g))
                body = body.replace(cmd, nl.join('call %s%s()' % (COPY, g) for g in targets))
            return body

        def rewrite(body, where):
            def st(m):
                sa = slots.get((m.group(2), m.group(3)))
                if not sa:
                    info['failures'].append(
                        '%s: st___prototype%s[%s] without a trigger' % (where, m.group(2), m.group(3))
                    )
                    return m.group(0)
                new_ones.append((COPY + sa, sa))
                return COPY + sa + '()'

            def sc(m):
                n, method, k = m.group(1), m.group(2), m.group(3)
                sa = slots.get((n, k))
                if not sa:
                    info['failures'].append('%s: sc___prototype%s_%s(%s) without a trigger' % (where, n, method, k))
                    return m.group(0)
                fname = '%ssc%s_%s_%s' % (COPY, n, method, k)
                new_ones.append((fname, ('sc', 'sc___prototype%s_%s' % (n, method), sa)))
                return fname + '('
            def ef(m):
                if m.group(1) not in gaps_found:
                    info.setdefault('without_function', []).append('%s: ExecuteFunc("%s")' % (where, m.group(1)))
                    return 'DoNothing()'
                new_ones.append((COPY + m.group(1), m.group(1)))
                return COPY + m.group(1) + '()'
            def stm(m):
                sa = mslots.get(m.group(1))
                if not sa:
                    return m.group(0)
                new_ones.append((COPY + sa, sa))
                return COPY + sa + '()'

            def scm(m):
                fname = 'sc__' + m.group(1)
                if m.group(1) not in mslots or fname not in gaps_found:
                    return m.group(0)
                new_ones.append((COPY + fname, fname))
                return COPY + fname + '('
            new = swap_calls(RX_SC_LIT.sub(sc, RX_ST_LIT.sub(st, body)), where)
            if methods:
                new = RX_SC_M.sub(scm, RX_ST_M.sub(stm, new))
            new = RX_EXEC_LIT.sub(ef, new)
            for m in RX_SC_ANY.finditer(new):
                info['failures'].append('%s: non-literal index in %s' % (where, new[m.start():m.start() + 60].strip()))
            return new
        replacements = {}
        for f in sorted(closure, key=lambda x: gaps_found[x][0]):
            if f.startswith('sc___prototype') or f.startswith(COPY + 'sc') or (methods and f.startswith('sc__')):
                continue
            a, b = gaps_found[f]
            new = rewrite(body_text[a:b], f)
            if new != body_text[a:b]:
                replacements[f] = new
        for f in sorted(gaps_found, key=lambda x: gaps_found[x][0]):
            if f in closure or f.startswith('sc___prototype') or f.startswith(COPY + 'sc') or \
                    (methods and f.startswith('sc__')):
                continue
            a, b = gaps_found[f]
            body = body_text[a:b]
            if not RX_LOCAL.search(body):
                continue
            new, pos = '', 0
            for ra, rb in local_regions(body, elseif_local):
                new += body[pos:ra] + rewrite(body[ra:rb], f)
                pos = rb
            new += body[pos:]
            if new != body:
                replacements[f] = new
        if info['failures']:
            return body_text, info
        if not replacements:
            break
        point = min(gaps_found[f][0] for f in replacements)
        copies = {}
        moved_ones = set()
        work_queue = list(new_ones)
        while work_queue:
            fname, orig = work_queue.pop()
            if fname in copies:
                continue
            if fname in gaps_found:
                if gaps_found[fname][0] < point:
                    continue
                body = replacements.pop(fname, None) or body_text[gaps_found[fname][0]:gaps_found[fname][1]]
                moved_ones.add(fname)
            elif isinstance(orig, tuple):
                _t, sc_name, sa = orig
                a, b = gaps_found[sc_name]
                body = body_text[a:b]
                header = re.match(r'([ \t]*function[ \t]+)\w+([ \t]+takes[ \t]+)integer[ \t]+i\b[ \t]*(,[ \t]*)?', body)
                if not header:
                    info['failures'].append('%s: unexpected header' % sc_name)
                    continue
                body = (
                    header.group(1)
                    + fname
                    + header.group(2)
                    + ('' if header.group(3) else 'nothing ')
                    + body[header.end() :]
                )
                body = re.sub(r'\b(?:TriggerEvaluate|TriggerExecute)[ \t]*\([ \t]*st___prototype\d+\[[ \t]*i[ \t]*\]'
                              r'[ \t]*\)', COPY + sa + '()', body)
                work_queue.append((COPY + sa, sa))
            else:
                a, b = gaps_found[orig]
                body = body_text[a:b]
                if WAITS.search(body):
                    info['failures'].append('%s: waits or reads its own trigger (%s)'
                                            % (orig, WAITS.search(body).group(1)))
                    continue
                header = body.index('\n')
                body = re.sub(r'(function[ \t]+)%s\b' % re.escape(orig), r'\g<1>' + fname, body[:header], count=1) + \
                    body[header:]
                before_ch = len(new_ones)
                body = body[:header] + swap_calls(body[header:], fname)
                work_queue.extend(new_ones[before_ch:])
                core_part = body[body.index('\n'):]
                for g in sorted(set(RX_CALL.findall(core_part)) | set(RX_REF.findall(core_part))):
                    if g == orig:
                        body = body[:header] + re.sub(r'\b%s\b' % re.escape(g), fname, body[header:])
                    elif g in gaps_found and gaps_found[g][0] >= point and not g.startswith(COPY):
                        body = body[:header] + re.sub(r'\b%s\b' % re.escape(g), COPY + g, body[header:])
                        work_queue.append((COPY + g, g))
                before = len(new_ones)
                body = rewrite(body, fname)
                work_queue.extend(new_ones[before:])
            copies[fname] = body
            for d in set(rx_kkh.findall(body)):
                if d != fname and d in gaps_found and gaps_found[d][0] >= point and d not in copies:
                    work_queue.append((d, d))
        if info['failures']:
            return body_text, info
        order, done_names = [], set()
        globals_block = []
        deps = dict((n, set(d for d in rx_kkh.findall(c) if d != n and (d in copies))) for n, c in copies.items())
        pending_ones = set(copies)
        while pending_ones:
            ready_ones = sorted(n for n in pending_ones if deps[n] <= done_names)
            if not ready_ones and not globals_block:
                for n in sorted(pending_ones):
                    for d in sorted(set(RX_REF.findall(copies[n]))):
                        g = d[len(COPY):]
                        if (
                            d in pending_ones
                            and d != n
                            and d.startswith(COPY)
                            and g in gaps_found
                            and d not in moved_ones
                        ):
                            copies[n] = re.sub(r'\bfunction[ \t]+%s\b' % re.escape(d), COPY_CODE + g, copies[n])
                            if g not in globals_block:
                                globals_block.append(g)
                if globals_block:
                    live_ones, work_queue = (
                        set(),
                        [d for c in replacements.values() for d in rx_kkh.findall(c) if d in copies],
                    )
                    work_queue += [n for n in copies if n in moved_ones]
                    while work_queue:
                        n = work_queue.pop()
                        if n not in live_ones:
                            live_ones.add(n)
                            work_queue.extend(d for d in rx_kkh.findall(copies[n]) if d in copies and d != n)
                    for n in [n for n in copies if n not in live_ones]:
                        del copies[n]
                    deps = dict((n, set(d for d in rx_kkh.findall(c) if d != n and (d in copies)))
                                for n, c in copies.items())
                    order, done_names, pending_ones = [], set(), set(copies)
                    continue
            if not ready_ones:
                info['failures'].append('cycle between copies: %s' % ', '.join(sorted(pending_ones)[:6]))
                return body_text, info
            order.extend(ready_ones)
            done_names.update(ready_ones)
            pending_ones.difference_update(ready_ones)
        edits_made = [(gaps_found[f][0], gaps_found[f][1], c) for f, c in replacements.items()]
        edits_made += [(gaps_found[n][0], gaps_found[n][1], '') for n in moved_ones]
        if globals_block:
            globals_end_pos = re.search(r'(?m)^[ \t]*endglobals\b', body_text)
            main_header = re.search(
                r'(?m)^[ \t]*function[ \t]+main[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*'
                r'(?:\r\n|\r|\n)(?:[ \t]*local\b[^\r\n]*(?:\r\n|\r|\n))*',
                body_text,
            )
            late_ones = [g for g in globals_block if not main_header or gaps_found[g][0] > main_header.start()]
            if (
                not globals_end_pos
                or not main_header
                or late_ones
                or globals_end_pos.start() > point
                or main_header.start() < point
                or 'main' in replacements
            ):
                info['failures'].append('ciclo entre copias pela referencia de %s: sem `globals`/`main` para o global '
                                        '`code`' % ', '.join((late_ones or globals_block)[:4]))
                return body_text, info
            added = [
                g for g in globals_block if not re.search(r'\bcode[ \t]+%s%s\b' % (COPY_CODE, re.escape(g)), body_text)
            ]
            edits_made.append((main_header.end(), main_header.end(), ''.join(
                '\tset %s%s=function %s%s' % (COPY_CODE, g, g, nl) for g in added)))
            info.setdefault('codes', []).extend(added)
        for a, b, c in sorted(edits_made, reverse=True):
            body_text = body_text[:a] + c + body_text[b:]
        info['replacements'] += len(replacements)
        block_entry = (
            '// [KK framework] thread_local.fix: copies for the local code (no trigger; the original stays for the '
            'synchronized code)' + nl + ''.join(copies[n].rstrip('\r\n') + nl for n in order)
        )
        body_text = body_text[:point] + block_entry + body_text[point:]
        if globals_block and added:
            body_text = (
                body_text[: globals_end_pos.start()]
                + ''.join('code %s%s=null%s' % (COPY_CODE, g, nl) for g in added)
                + body_text[globals_end_pos.start() :]
            )
        info['copies'] += [n for n in order if n not in moved_ones]
    return body_text, info


def report_data(matches, log=print):
    if not matches:
        log('thread in local code: none (the KK_loc_ bodies run no trigger and no thread)')
        return
    log('thread in LOCAL code (born on one machine only: it desyncs): %d function(s)' % len(matches))
    for f, ths, cpath in matches:
        log('   %-40s %s  [%s]' % (f, ', '.join(ths), cpath[:200]))
