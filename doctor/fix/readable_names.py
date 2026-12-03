# Gives the obfuscated names of a JASS script readable names by role and type.
import collections
import re



MINIMUM = 30
RX_SOUP = re.compile(r'(?<![\w$])(?:[Oo][Oo0_]+)(?![\w])')
_RX_WHOLE_SOUP = re.compile(r'(?:[Oo][Oo0_]+)\Z')
RX_TOKEN = re.compile(
    r'''//[^\r\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[A-Za-z_]\w*|\$\w*|\d\w*|[^"'/A-Za-z_$\d]+|.''', re.S
)
KEPT = ('main', 'config')
def is_soup(fname):
    return bool(_RX_WHOLE_SOUP.match(fname)) and len(fname) >= 2


def pluralize(body_text):
    if isinstance(body_text, (bytes, bytearray)):
        body_text = bytes(body_text).decode('latin-1')
    return len(set(RX_SOUP.findall(body_text)))


def _mask(toks):
    out = []
    for t in toks:
        if t.startswith('//'):
            out.append(' ' * len(t))
        elif t[0] in '"\'' and len(t) >= 2:
            out.append(t[0] + re.sub(r'[^\r\n]', ' ', t[1:-1]) + t[-1])
        else:
            out.append(t)
    return ''.join(out)


_RX_GLOBAL = re.compile(r'^[ \t]*(?:constant[ \t]+)?([A-Za-z_]\w*)[ \t]+(?:(array)[ \t]+)?([A-Za-z_]\w*)', re.M)
_RX_FUNC = re.compile(r'^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]+returns[ \t]+(\w+)',
                      re.M)
_RX_NATIVE = re.compile(r'^[ \t]*(?:constant[ \t]+)?native[ \t]+(\w+)', re.M)
_RX_TYPE = re.compile(r'^[ \t]*type[ \t]+(\w+)', re.M)
_RX_LOCAL = re.compile(r'^[ \t]*local[ \t]+(\w+)[ \t]+(?:(array)[ \t]+)?(\w+)', re.M)
_RX_GLOBALS_BLOCK = re.compile(r'^[ \t]*globals\b(.*?)^[ \t]*endglobals\b', re.M | re.S)
_RX_BODY = re.compile(r'^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)\b(.*?)^[ \t]*endfunction\b', re.M | re.S)
_RX_REG = re.compile(r'\b(TriggerRegister\w*)\s*\(\s*([^,()]+?)\s*,([^\r\n]*)')
_RX_ACTION = re.compile(r'\bTriggerAddAction\s*\(\s*([^,()]+?)\s*,\s*function\s+(\w+)')
_RX_COND = re.compile(r'\bTriggerAddCondition\s*\(\s*([^,()]+?)\s*,\s*(?:Condition|Filter)\s*\(\s*function\s+(\w+)')
_RX_CREATE = re.compile(r'\bset\s+(\w+)\s*=\s*CreateTrigger\s*\(')
_RX_FUNC_REF = re.compile(r'\bfunction\s+(\w+)')
_RX_EVENT = re.compile(r'\b(EVENT_\w+)')
_RX_EXEC = re.compile(r'\b(?:Dz)?ExecuteFunc\s*\(\s*([^)]*)\)')


def _camel(script_words):
    return ''.join(p[:1].upper() + p[1:].lower() for p in script_words.split('_') if p)


def event_label(function, rest):
    m = _RX_EVENT.search(rest)
    if m:
        ev = m.group(1)[len('EVENT_'):]
        for pre in ('PLAYER_UNIT_', 'PLAYER_HERO_'):
            if ev.startswith(pre):
                ev = pre.split('_')[1] + '_' + ev[len(pre):]
                break
        else:
            for pre in ('PLAYER_', 'GAME_', 'WIDGET_', 'DIALOG_'):
                if ev.startswith(pre) and len(ev) > len(pre):
                    ev = ev[len(pre):]
                    break
        r = _camel(ev)
    else:
        r = function[len('TriggerRegister'):]
        for left_out in ('BJ', 'Simple', 'Event'):
            r = r.replace(left_out, '')
    r = re.sub(r'\W', '', r)
    return r or 'Event'


def _declarations(m_text):
    globals_block, functions, local_vars, protected_lits = {}, {}, {}, set()
    for b in _RX_GLOBALS_BLOCK.finditer(m_text):
        for g in _RX_GLOBAL.finditer(b.group(1)):
            kind, arr, fname = g.groups()
            if kind in ('endglobals', 'globals'):
                continue
            globals_block.setdefault(fname, (kind, bool(arr)))
    for n in _RX_NATIVE.finditer(m_text):
        protected_lits.add(n.group(1))
    for t in _RX_TYPE.finditer(m_text):
        protected_lits.add(t.group(1))
    for f in _RX_FUNC.finditer(m_text):
        fname, takes, ret = f.groups()
        params = []
        if takes.strip() != 'nothing':
            for p in takes.split(','):
                param_parts = p.split()
                if len(param_parts) == 2:
                    params.append((param_parts[0], param_parts[1]))
        functions.setdefault(fname, (params, ret))
        for python_time, pn in params:
            local_vars.setdefault(pn, (python_time, False, 'p'))
    for lc in _RX_LOCAL.finditer(m_text):
        kind, arr, fname = lc.groups()
        local_vars.setdefault(fname, (kind, bool(arr), 'l'))
    return globals_block, functions, local_vars, protected_lits


def _call_of(mt, pos):
    k = pos - 1
    while k >= 0 and mt[k] in ' \t':
        k -= 1
    if k < 0 or mt[k] not in '(,=':
        return None
    level = 0
    while k >= 0 and mt[k] not in '\r\n':
        ch = mt[k]
        if ch == ')':
            level += 1
        elif ch == '(':
            if level == 0:
                m = _RX_NAME_BEFORE.search(mt, max(0, k - 80), k)
                return m.group(1) if m else ''
            level -= 1
        k -= 1
    return ''


_RX_NAME_BEFORE = re.compile(r'(\w+)\s*\Z')


def _engine_names():
    try:
        from doctor.fix import jass_minify
        return jass_minify.engine_ids()
    except Exception:
        return frozenset()


def renomeia(body_text, minimum=MINIMUM):
    details = {
        'status': 'nothing',
        'reason': None,
        'name_list': 0,
        'globals_block': 0,
        'functions': 0,
        'local_vars': 0,
        'trigger_list': 0,
        'kept': 0,
        'map_path': {},
    }
    if pluralize(body_text) < minimum:
        details['reason'] = 'too_few'
        return body_text, details
    toks = RX_TOKEN.findall(body_text)
    mt = _mask(toks)
    globals_block, functions, local_vars, protected_lits = _declarations(mt)
    engine = _engine_names()
    forbidden_names = set(protected_lits) | set(engine) | set(KEPT)
    cand = [
        n for n in list(globals_block) + list(functions) + list(local_vars) if is_soup(n) and n not in forbidden_names
    ]
    cand = list(dict.fromkeys(cand))
    if len(cand) < minimum:
        details['reason'] = 'too_few'
        return body_text, details
    literais = collections.Counter()
    inside = set()
    for t in toks:
        if t[0] == '"' and len(t) >= 2:
            v = t[1:-1]
            if is_soup(v):
                literais[v] += 1
            else:
                for w in RX_SOUP.findall(v):
                    inside.add(w)
    dynamic_exec = False
    for m in _RX_EXEC.finditer(mt):
        arg = body_text[m.start(1):m.end(1)].strip()
        if not re.fullmatch(r'"(?:[^"\\]|\\.)*"', arg):
            dynamic_exec = True
    kept = set(n for n in cand if n in inside)
    if dynamic_exec:
        kept |= set(n for n in cand if n in functions)
    cand = [n for n in cand if n not in kept]
    details['kept'] = len(kept)
    existing_ones = set(m.group(0) for m in re.finditer(r'[A-Za-z_]\w*', mt))
    in_use = set()

    def free(base):
        fname, k = base, 1
        while fname in existing_ones or fname in in_use or fname in forbidden_names:
            k += 1
            fname = '%s_%d' % (base, k)
        in_use.add(fname)
        return fname

    name_counters = collections.Counter()

    def numbered_name(base):
        while True:
            name_counters[base] += 1
            fname = '%s_%d' % (base, name_counters[base])
            if fname not in existing_ones and fname not in in_use and fname not in forbidden_names:
                in_use.add(fname)
                return fname

    ren = {}
    candidate_set = set(cand)
    clusters = []
    for c in _RX_BODY.finditer(mt):
        func_name, body = c.group(1), c.group(2)
        per_var = collections.OrderedDict()
        for r in _RX_REG.finditer(body):
            v = re.sub(r'\s+', '', r.group(2))
            per_var.setdefault(v, {'rot': event_label(r.group(1), r.group(3)), 'action_codes': [], 'cond_funcs': []})
        for a in _RX_ACTION.finditer(body):
            v = re.sub(r'\s+', '', a.group(1))
            per_var.setdefault(v, {'rot': None, 'action_codes': [], 'cond_funcs': []})['action_codes'].append(
                a.group(2)
            )
        for a in _RX_COND.finditer(body):
            v = re.sub(r'\s+', '', a.group(1))
            per_var.setdefault(v, {'rot': None, 'action_codes': [], 'cond_funcs': []})['cond_funcs'].append(a.group(2))
        created_here = set(m.group(1) for m in _RX_CREATE.finditer(body))
        for v, g in per_var.items():
            clusters.append((func_name, v, g['rot'], g['action_codes'], g['cond_funcs'], v in created_here))
    def hash_key(func_name, v):
        return v if v.split('[')[0] in globals_block else (func_name, v)
    var_labels = {}
    for func_name, v, rot, _a, _c, _cr in clusters:
        if rot and hash_key(func_name, v) not in var_labels:
            var_labels[hash_key(func_name, v)] = rot
    done_vars = {}
    per_init = collections.Counter(f for f, _v, _r, a, _c, cr in clusters if cr or a)
    for func_name, v, rot, action_codes, cond_funcs, created in clusters:
        k = hash_key(func_name, v)
        rot = rot or var_labels.get(k)
        if not (action_codes or cond_funcs or (v in candidate_set and v in globals_block)):
            continue
        if k in done_vars:
            base = done_vars[k]
        else:
            if not rot:
                rot = 'Event'
            base = numbered_name('Trig_' + rot)
            done_vars[k] = base
            details['trigger_list'] += 1
            if v in candidate_set and v in globals_block and not globals_block[v][1] and v not in ren:
                ren[v] = base
        for f in action_codes:
            if f in candidate_set and f in functions and f not in ren:
                ren[f] = free(base + '_Actions')
        for f in cond_funcs:
            if f in candidate_set and f in functions and f not in ren:
                ren[f] = free(base + '_Conditions')
        if created and per_init[func_name] == 1 and func_name in candidate_set and func_name not in ren:
            ren[func_name] = free('Init' + base)
    role = {}
    for m in _RX_FUNC_REF.finditer(mt):
        f = m.group(1)
        if f not in candidate_set or f in ren or f in role:
            continue
        last_pos = _call_of(mt, m.start())
        if last_pos is None:
            continue
        if last_pos == 'TimerStart':
            role[f] = 'Timer'
        elif last_pos in ('ForGroup', 'ForForce') or last_pos.startswith('Enum') or 'Enum' in last_pos:
            role[f] = 'Enum'
        elif last_pos in ('Condition', 'Filter'):
            role[f] = 'Filter'
    for v, n in literais.items():
        if v in candidate_set and v in functions and v not in ren and v not in role:
            role[v] = 'Exec'
    for f in functions:
        if f not in candidate_set or f in ren:
            continue
        if f in role:
            ren[f] = numbered_name(role[f])
        else:
            ret = functions[f][1]
            ren[f] = numbered_name('Func') if ret == 'nothing' else numbered_name('Get_' + ret)
    for g, (kind, arr) in globals_block.items():
        if g in candidate_set and g not in ren:
            ren[g] = numbered_name(kind + ('_array' if arr else ''))
    for nm, (kind, arr, k) in local_vars.items():
        if nm in candidate_set and nm not in ren:
            ren[nm] = numbered_name(('p_' if k == 'p' else 'l_') + kind + ('_array' if arr else ''))
    ren = dict((a, b) for a, b in ren.items() if a != b)
    if not ren:
        details['reason'] = 'nothing'
        return body_text, details
    out = []
    for t in toks:
        if t in ren:
            out.append(ren[t])
        elif t[0] == '"' and len(t) >= 2 and t[1:-1] in ren:
            out.append('"' + ren[t[1:-1]] + '"')
        else:
            out.append(t)
    new = ''.join(out)
    details.update(
        status='done',
        name_list=len(ren),
        map_path=ren,
        globals_block=sum(1 for a in ren if a in globals_block),
        functions=sum(1 for a in ren if a in functions),
        local_vars=sum(1 for a in ren if a in local_vars and a not in globals_block and a not in functions),
    )
    return new, details
