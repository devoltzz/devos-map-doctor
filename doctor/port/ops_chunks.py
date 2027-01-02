# Splits map functions that build their interface in one call into sequential chunks and loop helpers, so no thread passes the game operation limit.
import os
import re


MIN_CALLS = 250
MAX_CALLS = 30
MAX_LINES = 80
RX_FUNC = re.compile(r'^[ \t]*function[ \t]+(\w+)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*$')
RX_END = re.compile(r'^[ \t]*endfunction\b')
RX_LOCAL = re.compile(r'^[ \t]*local[ \t]+(\w+)[ \t]+(array[ \t]+)?(\w+)[ \t]*(?:=[ \t]*(.*?))?[ \t]*$')
RX_GLOBALS = re.compile(r'(?m)^([ \t]*)globals[ \t]*\r?\n')
RX_ENDGLOBALS = re.compile(r'(?m)^([ \t]*)endglobals\b')
RX_CALL = re.compile(r'\bcall[ \t]+(\w+)[ \t]*\(')
RX_FRAME = re.compile(r'\b(?:Dz|Blz)\w*Frame\w*[ \t]*\(')
RX_ID = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//.*|\b[A-Za-z_]\w*\b')
KEYWORDS = frozenset(('local', 'set', 'call', 'if', 'elseif', 'else', 'endif', 'loop', 'exitwhen', 'endloop',
                      'return', '//', ''))
DEFAULTS = {'integer': '0', 'real': '0.0', 'boolean': 'false', 'string': '""'}


def _first(line):
    m = re.match(r'^\s*(\w+|//)', line)
    return m.group(1) if m else ''


def _code_line(line, within):
    out = []
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if within:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                within = False
            i += 1
            continue
        if c == '"':
            within = True
            out.append('"')
            i += 1
            continue
        if c == "'":
            i += 1
            while i < n:
                if line[i] == '\\':
                    i += 2
                    continue
                if line[i] == "'":
                    i += 1
                    break
                i += 1
            out.append("''")
            continue
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            break
        out.append(c)
        i += 1
    return ''.join(out), within


def _codes(line_list):
    out = []
    within = False
    for line in line_list:
        begin = within
        c, within = _code_line(line, within)
        out.append((line, c, begin))
    return out


def _code(line, within=False):
    return _code_line(line, within)[0]


def _replace_snippet(t, map_path):
    out = []
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        if c == '"' or c == "'":
            q = c
            j = i + 1
            while j < n:
                if t[j] == '\\':
                    j += 2
                    continue
                if t[j] == q:
                    j += 1
                    break
                j += 1
            out.append(t[i:j])
            i = j
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            out.append(t[i:])
            break
        if c.isalpha() or c == '_':
            j = i + 1
            while j < n and (t[j].isalnum() or t[j] == '_'):
                j += 1
            w = t[i:j]
            out.append(map_path.get(w, w))
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def _replace_lines(line_list, map_path):
    out = []
    within = False
    for line in line_list:
        if within:
            i = 0
            n = len(line)
            while i < n:
                c = line[i]
                if c == '\\':
                    i += 2
                    continue
                if c == '"':
                    within = False
                    i += 1
                    break
                i += 1
            out.append(line)
            continue
        parts = []
        i = 0
        n = len(line)
        code_part = []
        while i < n:
            c = line[i]
            if c == '"':
                q = c
                j = i + 1
                within = True
                while j < n:
                    if line[j] == '\\':
                        j += 2
                        continue
                    if line[j] == '"':
                        j += 1
                        within = False
                        break
                    j += 1
                parts.append(_replace_snippet(''.join(code_part), map_path))
                parts.append(line[i:j])
                code_part = []
                i = j
                continue
            if c == "'":
                j = i + 1
                while j < n:
                    if line[j] == '\\':
                        j += 2
                        continue
                    if line[j] == "'":
                        j += 1
                        break
                    j += 1
                parts.append(_replace_snippet(''.join(code_part), map_path))
                parts.append(line[i:j])
                code_part = []
                i = j
                continue
            if c == '/' and i + 1 < n and line[i + 1] == '/':
                parts.append(_replace_snippet(''.join(code_part), map_path))
                parts.append(line[i:])
                code_part = []
                i = n
                break
            code_part.append(c)
            i += 1
        parts.append(_replace_snippet(''.join(code_part), map_path))
        out.append(''.join(parts))
    return out


def _blocks(line_list):
    outside = []
    current = []
    max_depth = 0
    within = False
    for line in line_list:
        init_in = within
        c, within = _code_line(line, within)
        if init_in:
            if current:
                current.append(line)
            else:
                outside.append((line, None))
            continue
        t = line.strip()
        cs = c.strip()
        if not t or t.startswith('//') or (not cs and not within):
            if current:
                current.append(line)
            else:
                outside.append((line, None))
            continue
        w = _first(cs)
        if w not in KEYWORDS:
            return False, []
        if max_depth == 0:
            if not current:
                current = [line]
            else:
                outside.append((None, current))
                current = [line]
        else:
            current.append(line)
        if w == 'if':
            if not re.search(r'\bthen\s*$', cs):
                return False, []
            max_depth += 1
        elif w == 'loop':
            if cs != 'loop':
                return False, []
            max_depth += 1
        elif w in ('endif', 'endloop'):
            if cs != w:
                return False, []
            max_depth -= 1
            if max_depth < 0:
                return False, []
            if max_depth == 0:
                outside.append((None, current))
                current = []
        elif w == 'elseif':
            if not re.search(r'\bthen\s*$', cs):
                return False, []
        elif w == 'else':
            if cs != 'else':
                return False, []
        elif max_depth == 0 and w not in ('elseif', 'else'):
            outside.append((None, current))
            current = []
    if within:
        return False, []
    if current or max_depth != 0:
        return False, []
    return True, outside

def _rename_locals(line_list, F, in_use):
    decls = []
    init = []
    i = 0
    map_path = {}
    global_line = []
    while i < len(line_list):
        line = line_list[i]
        t = line.strip()
        if not t or t.startswith('//'):
            i += 1
            continue
        m = re.match(r'^[ \t]*local[ \t]+', line)
        if not m:
            break
        mm = RX_LOCAL.match(line)
        if not mm or '//' in line and '//' in _code(line):
            return None, None, None, None, 'local in unrecognized form: %s' % t[:80]
        kind, arr, fname, val = mm.group(1), mm.group(2), mm.group(3), mm.group(4)
        if arr:
            return None, None, None, None, 'array local: %s' % fname
        if fname in map_path:
            return None, None, None, None, 'duplicate local: %s' % fname
        g = 'KKoc_%s_%s' % (F, fname)
        while g in in_use:
            g += '_'
        in_use.add(g)
        map_path[fname] = g
        global_line.append('%s %s' % (kind, g))
        init.append((g, kind, val))
        i += 1
    if not map_path and i == 0:
        pass
    for line in line_list[i:]:
        if re.match(r'^[ \t]*local[ \t]+', line):
            return None, None, None, None, 'local outside the top'
    body = _replace_lines(line_list[i:], map_path)
    init_lines = []
    for g, kind, val in init:
        if val is None or val == '':
            v = DEFAULTS.get(kind, 'null')
        else:
            v = _replace_snippet(val, map_path).strip()
        init_lines.append('set %s = %s' % (g, v))
    return body, global_line, init_lines, map_path, None


def _remove_loop(loop_lines, F, n, stopped, output, calls_before):
    helper = 'KKoc_%s_L%d' % (F, n)
    body = loop_lines[1:-1]
    out = []
    loop_depth = 0
    within = False
    m_indent = re.match(r'^([ \t]*)', loop_lines[0])
    evidence = m_indent.group(1) if m_indent else ''
    for line in body:
        init_in = within
        c, within = _code_line(line, within)
        if init_in:
            out.append(line)
            continue
        cs = c.strip()
        w = _first(cs)
        if w == 'loop':
            loop_depth += 1
        elif w == 'endloop':
            loop_depth -= 1
        if w == 'exitwhen' and loop_depth == 0:
            cond = cs[len('exitwhen'):].strip()
            out += ['%sif %s then' % (evidence, cond), '%s    set %s = true' % (evidence, output),
                    '%s    return' % evidence, '%sendif' % evidence]
            continue
        if w == 'return':
            out += ['%sset %s = true' % (evidence, output), '%sreturn' % evidence]
            continue
        out.append(line)
    parent = ['%sset %s = false' % (evidence, output), '%sloop' % evidence,
              '%s    call ExecuteFunc("%s")' % (evidence, helper), '%s    exitwhen %s' % (evidence, output),
              '%sendloop' % evidence]
    helper_lines = ['function %s takes nothing returns nothing' % helper] + out + ['endfunction']
    return parent, helper, helper_lines

def _process_function(fname, line_list, in_use):
    body, globals_block, begin, map_path, failure = _rename_locals(line_list, fname, in_use)
    if failure:
        return None, failure
    if any(
        re.search(r'\b(TriggerSleepAction|PolledWait|TriggerWaitForSound)\b', c)
        for _l, c, em0 in _codes(body)
        if not em0
    ):
        return None, 'wait (TriggerSleepAction/PolledWait) in the body'
    for _l, c, em0 in _codes(line_list):
        if not em0 and re.search(r'\b(GetTrigger\w*|GetEvent\w*|DzGetTrigger\w*)\b', c):
            return None, 'reads event/trigger context'
    ok, stmts = _blocks(body)
    if not ok:
        return None, 'block/line in unsupported form'
    stopped = 'KKoc_%s_parou' % fname
    output = 'KKoc_%s_saida' % fname
    for g in (stopped, output):
        while g in in_use:
            g += '_'
        in_use.add(g)
    globals_block = list(globals_block) + ['boolean %s' % stopped, 'boolean %s' % output]
    call_statements = []
    helpers = []
    n_loop = 0
    for prev_item, st in stmts:
        if st is None:
            call_statements.append([prev_item])
            continue
        cs_all = _codes(st)
        txt = '\n'.join(c for _l, c, _e in cs_all)
        w = _first(cs_all[0][1].strip())
        if w == 'loop':
            n_loop += 1
            parent, helper, helper_lines = _remove_loop(st, fname, n_loop, stopped, output, 0)
            call_statements.append(parent)
            helpers.append((helper, helper_lines))
            continue
        new = []
        within = False
        for line in st:
            init_in = within
            c, within = _code_line(line, within)
            cs = c.strip()
            if not init_in and _first(cs) == 'return' and cs == 'return':
                evidence = re.match(r'^([ \t]*)', line).group(1)
                new += ['%sset %s = true' % (evidence, stopped), '%sreturn' % evidence]
            else:
                new.append(line)
        call_statements.append(new)

    chunks = []
    current = []
    ca = la = 0
    for st in call_statements:
        if st[0] is not None and not st[0].strip():
            if current:
                current.append(st[0])
            continue
        txt = '\n'.join(st)
        c = len(RX_CALL.findall('\n'.join(cc for _l, cc, _e in _codes(st) if not _e)))
        n = len(st)
        if current and (ca + c > MAX_CALLS or la + n > MAX_LINES):
            chunks.append(current)
            current, ca, la = [], 0, 0
        current += st
        ca += c
        la += n
    if current:
        chunks.append(current)

    chunk_names = []
    for k, ch in enumerate(chunks, 1):
        fn = 'KKoc_%s_%d' % (fname, k)
        while fn in in_use:
            fn += '_'
        in_use.add(fn)
        chunk_names.append(fn)
        while ch and not ch[-1].strip():
            ch.pop()
        chunks[k - 1] = (fn, ch)

    new_one = ['function %s takes nothing returns nothing' % fname,
               'set %s = false' % stopped]
    new_one += begin
    for k, (fn, _ch) in enumerate(chunks):
        new_one.append('call ExecuteFunc("%s")' % fn)
        if k + 1 < len(chunks):
            new_one += ['if %s then' % stopped, '    return', 'endif']
    new_one.append('endfunction')

    output_lines = list(new_one)
    for fn, ch in chunks:
        output_lines += ['function %s takes nothing returns nothing' % fn] + ch + ['endfunction']
    for _h, hl in helpers:
        output_lines += hl
    return (output_lines, globals_block, {'fname': fname, 'globals_block': [g.split()[-1] for g in globals_block],
                                          'helpers': [h for h, _x in helpers], 'chunks': [f for f, _x in chunks],
                                          'line_list': len(line_list), 'calls': sum(
                                        len(RX_CALL.findall(_code(line))) for line in line_list)}), None


def applies(body_text, min_calls=MIN_CALLS):
    info = {'functions': [], 'outside': []}
    if '\r' in body_text.replace('\r\n', ''):
        info['outside'].append('(stray CR: not applied)')
        return body_text, info
    crlf = '\r\n' in body_text
    line_list = (body_text.replace('\r\n', '\n') if crlf else body_text).split('\n')
    in_use = set(re.findall(r'\bKKoc_\w+\b', body_text))
    targets = []
    i = 0
    while i < len(line_list):
        m = RX_FUNC.match(line_list[i].rstrip('\r'))
        if not m:
            i += 1
            continue
        j = i + 1
        while j < len(line_list) and not RX_END.match(line_list[j].rstrip('\r')):
            j += 1
        if j >= len(line_list):
            i += 1
            continue
        fname = m.group(1)
        body = line_list[i + 1:j]
        n_frame = sum(len(RX_FRAME.findall(c)) for _l, c, em0 in _codes(body) if not em0)
        loop_count = sum(1 for _l, c, em0 in _codes(body) if not em0 and _first(c) == 'loop')
        weight = n_frame * (1 + min(loop_count, 6)) if loop_count else n_frame
        if fname.startswith(('KKoc_', 'KK_', 'DB_')) or (n_frame < min_calls and weight < min_calls):
            i = j + 1
            continue
        targets.append((i, j, fname))
        i = j + 1
    if not targets:
        return body_text, info

    global_decls = []
    for begin, end_pos, fname in reversed(targets):
        r, failure = _process_function(fname, line_list[begin + 1:end_pos], in_use)
        if failure:
            info['outside'].append('%s: %s' % (fname, failure))
            continue
        new, globals_block, meta = r
        line_list[begin:end_pos + 1] = new
        global_decls.extend(globals_block)
        info['functions'].append(meta)
    if not info['functions']:
        return body_text, info
    out = '\n'.join(line_list)
    mg = RX_GLOBALS.search(out)
    me = RX_ENDGLOBALS.search(out, mg.end()) if mg else None
    if not mg or not me:
        info['outside'].append('(no globals block for the hoisted variables)')
        return body_text, {'functions': [], 'outside': info['outside'] + [f['fname'] for f in info['functions']]}
    new_block = ''.join('%s\n' % d for d in sorted(global_decls))
    out = out[:me.start()] + new_block + out[me.start():]
    info['functions'].reverse()
    if crlf:
        out = out.replace('\n', '\r\n')
    return out, info


def report_data(info, log=print):
    if not info or not info.get('functions'):
        return
    log('9d op-limit: %d function(s) that assemble frames were split into sequential chunks (ExecuteFunc each) and '
        'their loops into one helper per iteration: %s'
        % (len(info['functions']), ', '.join('%s (%d chunk%s, %d loop%s)' % (
            f['fname'], len(f['chunks']), '' if len(f['chunks']) == 1 else 's',
            len(f['helpers']), '' if len(f['helpers']) == 1 else 's') for f in info['functions'][:6])))
    for outside in info.get('outside', [])[:6]:
        log('   left as is: %s' % outside)


RX_DEF = re.compile(r'(?m)^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes\b')
RX_ACTION_DECL = re.compile(r'TriggerAddAction[ \t]*\([ \t]*(\w+)[ \t]*,[ \t]*function[ \t]+(\w+)[ \t]*\)')
RX_EXEC = re.compile(r'^([ \t]*)call[ \t]+ExecuteFunc[ \t]*\([ \t]*"(\w+)"[ \t]*\)[ \t]*(?://.*)?$')
RX_SIMPLE_CALL = re.compile(r'^[ \t]*call[ \t]+(\w+)[ \t]*\(.*\)[ \t]*(?://.*)?$')
RX_ARG = re.compile(r'\([ \t]*(\w+)[ \t]*\)')
RX_DEINDEX = re.compile(r'^([ \t]*)call[ \t]+TriggerRegisterPlayerUnitEvent[ \t]*\([ \t]*\w+[ \t]*,[ \t]*'
                        r'Player[ \t]*\([^)]*\)[ \t]*,[ \t]*EVENT_PLAYER_UNIT_ISSUED_ORDER[ \t]*,[ \t]*'
                        r'Condition[ \t]*\([ \t]*function[ \t]+(\w+)[ \t]*\)[ \t]*\)[ \t]*(?://.*)?$')
RX_GLOBAL_DECL = re.compile(r'^[ \t]*(?:constant[ \t]+)?(\w+)[ \t]+(array[ \t]+)?(\w+)[ \t]*(?:=.*)?$')
RX_SET = re.compile(r'^set[ \t]+(\w+)[ \t]*=(.*)$')
MIN_CHAIN = 8


def _without_cr(line):
    return line[:-1] if line.endswith('\r') else line


def _cr(line):
    return '\r' if line.endswith('\r') else ''


def _bodies(line_list):
    out = []
    i = 0
    while i < len(line_list):
        m = RX_DEF.match(_without_cr(line_list[i]))
        if not m:
            i += 1
            continue
        j = i + 1
        while j < len(line_list) and _first(_without_cr(line_list[j])) != 'endfunction':
            j += 1
        if j >= len(line_list):
            i += 1
            continue
        out.append((i, j, m.group(1)))
        i = j + 1
    return out


def _global_types(line_list):
    types = {}
    inside = False
    for line in line_list:
        c = _without_cr(line).strip()
        if c == 'globals':
            inside = True
            continue
        if c == 'endglobals':
            break
        if not inside:
            continue
        m = RX_GLOBAL_DECL.match(_without_cr(line))
        if m:
            types[m.group(3)] = m.group(1) + (' array' if m.group(2) else '')
    return types


def _only_strings(body, types):
    seen = set()
    achou = False
    for line in body.split('\n'):
        c = _code(_without_cr(line)).strip()
        if not c:
            continue
        m = RX_SET.match(c)
        if not m:
            return False
        fname, assign_rhs = m.group(1), m.group(2)
        if types.get(fname) not in ('string', 'integer'):
            return False
        for ref in re.findall(r'\b[A-Za-z_]\w*\b', assign_rhs):
            if ref in types and ref not in seen:
                return False
        seen.add(fname)
        achou = True
    return achou


def trigger_list(body_text):
    info = {'trigger_list': [], 'removed': [], 'multiboard': [], 'deindex': [], 'early': []}
    line_list = body_text.split('\n')
    defined_ones = set()
    for line in line_list:
        m = RX_DEF.match(_without_cr(line))
        if m:
            defined_ones.add(m.group(1))
    try:
        file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0', 'blizzard.j')
        with open(file_path, 'rb') as file_:
            defined_ones.update(RX_DEF.findall(file_.read().decode('latin-1')))
    except (OSError, IOError):
        defined_ones.add('InitBlizzard')
    added = []
    for line in line_list:
        c = _without_cr(line)
        m = RX_EXEC.match(c)
        if m and m.group(2) not in defined_ones:
            info['removed'].append(m.group(2))
            added.append(
                m.group(1) + '// [framework KK] ExecuteFunc("' + m.group(2) + '"): no such function' + _cr(line)
            )
            continue
        added.append(line)
    line_list = added
    bodies = _bodies(line_list)
    for begin, end_pos, fname in bodies:
        block_entry = '\n'.join(_without_cr(line) for line in line_list[begin:end_pos + 1])
        if 'CreateMultiboardBJ' in block_entry and 'GetPlayerName(GetLocalPlayer())' in block_entry and \
                'GetForLoopIndexA' in block_entry:
            block2 = block_entry.replace('GetPlayerName(GetLocalPlayer())', 'GetPlayerName(Player(0))')
            block2 = block2.replace('GetConvertedPlayerId(GetLocalPlayer())', '1')
            block2 = block2.replace('GetLocalPlayer()', 'Player(0)')
            if block2 != block_entry:
                cr = _cr(line_list[begin])
                line_list[begin:end_pos + 1] = [x + cr for x in block2.split('\n')]
                info['multiboard'].append(fname)
    bodies = _bodies(line_list)
    bodies_by_name = dict((n, '\n'.join(_without_cr(line) for line in line_list[begin + 1:end_pos]))
                          for begin, end_pos, n in bodies)
    added = []
    for line in line_list:
        c = _without_cr(line)
        m = RX_DEINDEX.match(c)
        if m:
            body = bodies_by_name.get(m.group(2), '')
            if 'GetFilterUnit' in body and 'DestroyTrigger' in body and 'RemoveSavedInteger' in body:
                info['deindex'].append(m.group(2))
                added.append(m.group(1) + '// [framework KK] order deindex filter off: ' + m.group(2) + _cr(line))
                continue
        added.append(line)
    line_list = added
    action_codes = set(
        fn for _trig_var, fn in RX_ACTION_DECL.findall('\n'.join(_without_cr(line) for line in line_list))
    )
    action_by_trigger = dict(
        (trigger_var, fn)
        for trigger_var, fn in RX_ACTION_DECL.findall('\n'.join(_without_cr(line) for line in line_list))
    )
    types = _global_types(line_list)
    in_use = set(re.findall(r'\bKKgf_\w+\b', body_text))
    replacements = []
    early = []
    bodies = _bodies(line_list)
    for begin, end_pos, fname in bodies:
        if fname not in action_codes:
            continue
        block_entry = [_without_cr(line) for line in line_list[begin + 1:end_pos]]
        code_part = [line for line in block_entry if line.strip() and not line.strip().startswith('//')]
        if len(code_part) < MIN_CHAIN:
            continue
        if not all(RX_SIMPLE_CALL.match(line) for line in code_part):
            continue
        ch = [RX_SIMPLE_CALL.match(line).group(1) for line in code_part]
        if not all(x in ('TriggerExecute', 'ConditionalTriggerExecute', 'ExecuteFunc') for x in ch):
            continue
        if len(re.findall(r'\b' + re.escape(fname) + r'\b', '\n'.join(_without_cr(line) for line in line_list))) != 2:
            continue
        cr = _cr(line_list[begin])
        for line, called_fn in zip(code_part, ch):
            if called_fn in ('TriggerExecute', 'ConditionalTriggerExecute'):
                m = RX_ARG.search(line)
                tgt = action_by_trigger.get(m.group(1)) if m else None
                target_body = bodies_by_name.get(tgt, '')
                if tgt and tgt not in early and _only_strings(target_body, types):
                    early.append(tgt)
        block_list = []
        helper_names = []
        for k in range(2, len(code_part) + 1):
            fn = 'KKgf_%s_%d' % (fname, k)
            while fn in in_use:
                fn += '_'
            in_use.add(fn)
            helper_names.append(fn)
        for k in range(len(code_part), 1, -1):
            block_list.append('function ' + helper_names[k - 2] + ' takes nothing returns nothing' + cr)
            block_list.append(code_part[k - 1] + cr)
            if k < len(code_part):
                block_list.append(
                    '    call TimerStart(CreateTimer(), 0.0, false, function ' + helper_names[k - 1] + ')' + cr
                )
            block_list.append('endfunction' + cr)
        new = block_list + ['function ' + fname + ' takes nothing returns nothing' + cr]
        new.append(code_part[0] + cr)
        new.append('    call TimerStart(CreateTimer(), 0.0, false, function ' + helper_names[0] + ')' + cr)
        new.append('endfunction' + cr)
        replacements.append((begin, end_pos + 1, new, fname, len(code_part)))
    for begin, end_pos, new, fname, n in sorted(replacements, reverse=True):
        line_list[begin:end_pos] = new
        info['trigger_list'].append({'fname': fname, 'calls': n})
    info['trigger_list'].reverse()
    if early:
        for begin, end_pos, fname in _bodies(line_list):
            if fname != 'InitCustomTriggers':
                continue
            cr = _cr(line_list[begin])
            body = '\n'.join(_without_cr(line) for line in line_list[begin + 1:end_pos])
            early_calls = [fn for fn in early if ('call ' + fn + '()') not in body]
            if early_calls:
                line_list[begin + 1:begin + 1] = ['    call ' + fn + '()' + cr for fn in early_calls]
                info['early'] = early_calls
            break
    return '\n'.join(line_list), info


def report_trigger_fixes(info, log=print):
    pieces = []
    if info.get('trigger_list'):
        pieces.append('calls split: ' + ', '.join('%s (%d)' % (g['fname'], g['calls']) for g in info['trigger_list']))
    if info.get('removed'):
        pieces.append('missing ExecuteFunc removed: ' + ', '.join(info['removed']))
    if info.get('multiboard'):
        pieces.append('multiboard local player fixed: ' + ', '.join(info['multiboard']))
    if info.get('deindex'):
        pieces.append('order deindex filter off: ' + ', '.join(info['deindex']))
    if info.get('early'):
        pieces.append('early string setup: ' + ', '.join(info['early']))
    if pieces:
        log('9d2 map start and events: ' + '; '.join(pieces))
