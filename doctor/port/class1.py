# Rewrites the EXExecuteScript calls that only read an object field into a table lookup.
import os

from doctor.port import fast_rx as re


TARGET = 'EXExecuteScript('
TABS = {'unit': 'DB_TAB_UNIT', 'ability': 'DB_TAB_ABILITY', 'item': 'DB_TAB_ITEM'}
RX_PREFIX_MATCH = re.compile(
    r'^"\(?\s*require\s*\(?\s*(?:\'|\\")jass\.slk(?:\'|\\")\s*\)?\s*\)?\.(unit|ability|item)\[\s*"$'
)
RX_I2S = re.compile(r'^I2S\s*\((.*)\)$', re.S)
RX_SUFFIX = re.compile(r'^"\s*\]\.([A-Za-z][A-Za-z0-9]*)\s*"$')
RX_LITERAL = re.compile(r'^"\(?\s*require\s*\(?\s*(?:\'|\\")jass\.slk(?:\'|\\")\s*\)?\s*\)?\.(unit|ability|item)\.'
                        r'([A-Za-z0-9]{4})\.([A-Za-z][A-Za-z0-9]*)\s*"$')


PCALL_PRE = "\"(function() local ok, v = pcall(function() return (require'jass.slk')."
RX_PCALL_SUF_ONLY = re.compile(
    r"""\s*\+\s*"\s*end\)\s*if ok and v then return tostring\(v\) end return '' end\)\(\)\""""
)
RX_PCALL_SUF = re.compile(r"""\s*end\)\s*if ok and v then return tostring\(v\) end return '' end\)\(\)\"""")


RX_STR_CONCAT = re.compile(r'"((?:\\.|[^"\\])*)"(?:[ \t]*\+[ \t]*"((?:\\.|[^"\\])*)")+')
RX_STR_PAIR = re.compile(r'"((?:\\.|[^"\\])*)"')


def _join_str_concat(raw_line):
    def _merge(m):
        return '"' + ''.join(p.group(1) for p in RX_STR_PAIR.finditer(m.group(0))) + '"'
    out = RX_STR_CONCAT.sub(_merge, raw_line)
    return re.sub(r'\(\s*("[^"]*jass\.slk[^"]*")\s*\)', r'\1', out)


def unwrap_pcall(body_text):
    has_pcall = PCALL_PRE in body_text
    has_concat = TARGET in body_text and '+' in body_text and 'slk' in body_text
    if not has_pcall and not has_concat:
        return body_text
    line_list = body_text.split('\n')
    for i, line in enumerate(line_list):
        if has_concat and TARGET in line and '+' in line and 'slk' in line:
            joined = _join_str_concat(line)
            if 'jass.slk' in joined:
                line = joined
                line_list[i] = line
        if has_pcall and PCALL_PRE in line:
            line = line.replace(PCALL_PRE, "\"(require'jass.slk').")
            line = RX_PCALL_SUF_ONLY.sub('', line)
            line_list[i] = RX_PCALL_SUF.sub('"', line)
    return '\n'.join(line_list)


RX_LOCAL_STR = re.compile(r'^(\s*local\s+string\s+)([A-Za-z_]\w*)(\s*=\s*)(.*?)\s*$')
RX_NAME_TOKEN = re.compile(r'[A-Za-z_]\w*')
RX_FUNC_START = re.compile(r'^\s*(?:constant\s+)?function\s+\w+\s+takes\s+(.*?)\s+returns\b')
RX_STR_LIT = re.compile(r'"(?:\\.|[^"\\])*"')


def _blind(ln):
    c = without_comment(ln)
    return RX_STR_LIT.sub(lambda m: '"' + ' ' * (len(m.group(0)) - 2) + '"', c)


def inline_local_prefix(body_text):
    if 'jass.slk' not in body_text or 'local string' not in body_text:
        return body_text, 0
    line_list = body_text.split('\n')
    masked = masked_lines(body_text)
    n_done = 0
    for i, line in enumerate(masked):
        if 'jass.slk' not in line or 'local' not in line:
            continue
        m = RX_LOCAL_STR.match(without_comment(line).rstrip('\r'))
        if not m:
            continue
        pieces = split_more(m.group(4))
        if len(pieces) != 2 or not RX_PREFIX_MATCH.match(pieces[0]):
            continue
        m1 = RX_I2S.match(pieces[1])
        expr = m1.group(1).strip() if m1 else ''
        if not expr or '(' in expr or '"' in expr or "'" in expr:
            continue
        fname = m.group(2)
        begin = i
        while begin > 0 and not RX_FUNC_START.match(masked[begin]):
            begin -= 1
        mf = RX_FUNC_START.match(masked[begin])
        if not mf:
            continue
        end_pos = i + 1
        while end_pos < len(masked) and not re.match(r'^\s*endfunction\b', masked[end_pos]):
            end_pos += 1
        if end_pos >= len(masked):
            continue
        params = set(p.strip().split()[-1] for p in mf.group(1).split(',') if p.strip() and p.strip() != 'nothing')
        local_vars = set()
        for k in range(begin + 1, end_pos):
            ml = re.match(r'^\s*local\s+\w+\s+(?:array\s+)?([A-Za-z_]\w*)', masked[k])
            if ml:
                local_vars.add(ml.group(1))
        ids = set(RX_NAME_TOKEN.findall(expr))
        if not ids or not ids <= (params | local_vars) or fname in ids:
            continue
        rx_set = re.compile(r'^\s*set\s+(%s)\b' % '|'.join(re.escape(x) for x in sorted(ids | {fname})))
        rx_uso = re.compile(r'\bEXExecuteScript\(\s*%s\s*\+' % re.escape(fname))
        rx_tok = re.compile(r'(?<![\w$])%s\b' % re.escape(fname))
        is_safe = True
        uses = []
        for k in range(i + 1, end_pos):
            cb = _blind(masked[k])
            if rx_set.match(cb):
                is_safe = False
                break
            toks = len(rx_tok.findall(cb))
            matches = list(rx_uso.finditer(cb))
            if toks != len(matches):
                is_safe = False
                break
            if matches:
                uses.append((k, matches))
        if not is_safe or not uses:
            continue
        new_prefix = '%s+I2S(%s)+' % (pieces[0], expr)
        for k, matches in uses:
            lk = line_list[k]
            for a in sorted(matches, key=lambda a: -a.start()):
                lk = lk[:a.start()] + 'EXExecuteScript(' + new_prefix + lk[a.end():]
            line_list[k] = lk
        real = line_list[i]
        cr = '\r' if real.endswith('\r') else ''
        rest = real[len(without_comment(real)):].rstrip('\r')
        line_list[i] = m.group(1) + fname + m.group(3) + '""' + rest + cr
        n_done += 1
    if not n_done:
        return body_text, 0
    return '\n'.join(line_list), n_done


def skip_string(s, i):
    n = len(s)
    k = i + 1
    while k < n:
        c = s[k]
        if c == '\\':
            k += 2
            continue
        if c == '"':
            return k + 1
        k += 1
    return n


def skip_rawcode(s, i):
    j = s.find("'", i + 1)
    if 0 < j - i <= 5:
        return j + 1
    return i + 1


def find_calls(ln):
    out = []
    n = len(ln)
    i = 0
    while i < n:
        c = ln[i]
        if c == '"':
            i = skip_string(ln, i)
            continue
        if c == '/' and ln.startswith('//', i):
            break
        if c == "'":
            i = skip_rawcode(ln, i)
            continue
        if ln.startswith(TARGET, i) and (i == 0 or not (ln[i - 1].isalnum() or ln[i - 1] == '_')):
            k = i + len(TARGET)
            max_depth = 1
            while k < n and max_depth > 0:
                ch = ln[k]
                if ch == '"':
                    k = skip_string(ln, k)
                    continue
                if ch == "'":
                    k = skip_rawcode(ln, k)
                    continue
                if ch == '(':
                    max_depth += 1
                elif ch == ')':
                    max_depth -= 1
                k += 1
            if max_depth != 0:
                return None
            out.append((i, k, ln[i + len(TARGET):k - 1]))
            i = k
            continue
        i += 1
    return out


def without_comment(ln):
    n = len(ln)
    i = 0
    while i < n:
        c = ln[i]
        if c == '"':
            i = skip_string(ln, i)
            continue
        if c == '/' and ln.startswith('//', i):
            return ln[:i]
        if c == "'":
            i = skip_rawcode(ln, i)
            continue
        i += 1
    return ln


RX_OPENS = re.compile(r'["\']|//')
RX_STOPS = re.compile(r'["\\]')


def _closing_quote(line, i):
    while True:
        m = RX_STOPS.search(line, i)
        if m is None:
            return -1
        if line[m.start()] == '"':
            return m.start()
        i = m.start() + 2


def masked_lines(body_text):
    out = []
    inside = False
    for line in body_text.split('\n'):
        if not inside and '"' not in line:
            out.append(line)
            continue
        i = 0
        if inside:
            i = _closing_quote(line, 0)
            if i < 0:
                out.append(' ' * len(line))
                continue
            i += 1
            inside = False
        begin = i
        while True:
            m = RX_OPENS.search(line, i)
            if m is None:
                break
            i = m.start()
            c = line[i]
            if c == '"':
                k = _closing_quote(line, i + 1)
                if k < 0:
                    inside = True
                    break
                i = k + 1
            elif c == '/':
                break
            else:
                i = skip_rawcode(line, i)
        out.append(' ' * begin + line[begin:] if begin else line)
    return out


def count_slk_code(body_text):
    tgt = "require'jass.slk'"
    n = 0
    for line in masked_lines(body_text):
        if tgt in line:
            n += without_comment(line).count(tgt)
    return n


def split_more(arg):
    pieces = []
    max_depth = 0
    begin = 0
    i = 0
    n = len(arg)
    while i < n:
        c = arg[i]
        if c == '"':
            i = skip_string(arg, i)
            continue
        if c == "'":
            i = skip_rawcode(arg, i)
            continue
        if c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
        elif c == '+' and max_depth == 0:
            pieces.append(arg[begin:i])
            begin = i + 1
        i += 1
    pieces.append(arg[begin:])
    return [p.strip() for p in pieces]


def balanced(expr):
    max_depth = 0
    i = 0
    n = len(expr)
    while i < n:
        c = expr[i]
        if c == '"':
            i = skip_string(expr, i)
            continue
        if c == "'":
            i = skip_rawcode(expr, i)
            continue
        if c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
            if max_depth < 0:
                return False
        i += 1
    return max_depth == 0


def paren_balance(ln):
    code = without_comment(ln)
    s = 0
    i = 0
    n = len(code)
    while i < n:
        c = code[i]
        if c == '"':
            i = skip_string(code, i)
            continue
        if c == "'":
            i = skip_rawcode(code, i)
            continue
        if c == '(':
            s += 1
        elif c == ')':
            s -= 1
        i += 1
    return s


def part_literal(p):
    p = p.strip()
    while p.startswith('(') and p.endswith(')') and balanced(p[1:-1]):
        p = p[1:-1].strip()
    if len(p) >= 2 and p[0] == '"' and skip_string(p, 0) == len(p):
        return p[1:-1]
    return None


def join_trailing_literals(pieces):
    rest = [part_literal(q) for q in pieces[2:]]
    if any(r is None for r in rest):
        return pieces
    return pieces[:2] + ['"%s"' % ''.join(rest)]


def site_parts(arg):
    pieces = split_more(arg)
    m = RX_LITERAL.match(pieces[0]) if len(pieces) == 1 else None
    if m:
        return m.group(1), m.group(3), "'%s'" % m.group(2)
    if len(pieces) > 3:
        pieces = join_trailing_literals(pieces)
    if len(pieces) != 3:
        return None, '%d top-level part(s) (expected 3)' % len(pieces), None
    m0 = RX_PREFIX_MATCH.match(pieces[0])
    m1 = RX_I2S.match(pieces[1])
    m2 = RX_SUFFIX.match(pieces[2])
    if not m0:
        return None, 'prefix does not match: %s' % pieces[0], None
    if not m1:
        return None, 'the middle is not I2S(...): %s' % pieces[1], None
    if not m2:
        return None, 'suffix does not match: %s' % pieces[2], None
    expr = m1.group(1).strip()
    if not expr or not balanced(expr):
        return None, 'unbalanced I2S expression: %s' % pieces[1], None
    return m0.group(1), m2.group(1), expr


def rewrite(arg, nested_ones=None):
    tab, field_id, expr = site_parts(arg)
    if tab is None:
        return None, field_id, None
    if nested_ones is not None and TARGET in expr:
        inside = find_calls(expr) or []
        for begin, end_pos, a in sorted(inside, reverse=True):
            if 'jass.slk' not in a:
                continue
            n, t2, c2 = rewrite(a, nested_ones)
            if n is None:
                return None, t2, None
            nested_ones.append((t2, c2))
            expr = expr[:begin] + n + expr[end_pos:]
    field_id = field_id.upper()
    return 'DB_slk_get(%s,%s,DB_C_%s_%s)' % (TABS[tab], expr, tab.upper(), field_id), tab, field_id


def script_pairs(body_text):
    pairs = {}
    failures = []
    body_text = inline_local_prefix(unwrap_pcall(body_text))[0]
    for i, line in enumerate(masked_lines(body_text)):
        if TARGET not in line:
            continue
        sitios = find_calls(line)
        if sitios is None:
            failures.append('line %d: EXExecuteScript parenthesis does not close' % (i + 1))
            continue
        for _start, _stop, arg in sitios:
            if 'jass.slk' not in arg:
                continue
            for tab, field_id in _site_pairs(arg):
                if tab is None:
                    failures.append('line %d: %s' % (i + 1, field_id))
                    continue
                pairs[(tab, field_id)] = pairs.get((tab, field_id), 0) + 1
    return pairs, failures


def _site_pairs(arg):
    tab, field_id, expr = site_parts(arg)
    if tab is None:
        return [(None, field_id)]
    out = [(tab, field_id)]
    if TARGET in expr:
        for _i, _f, a in find_calls(expr) or []:
            if 'jass.slk' in a:
                out += _site_pairs(a)
    return out


def read_codes(table):
    if not table or not os.path.isfile(table):
        return None
    t = open(table, 'rb').read().decode('latin-1')
    return set(re.findall(r'(?m)^\s*constant\s+integer\s+(DB_(?:C|TAB)_\w+)\s*=', t))


def class_of(arg):
    if 'jass.slk' in arg:
        return 'class 1 (SLK)'
    if 'lua_load(' in arg:
        return 'lua_load'
    if 'lua_save(' in arg:
        return 'lua_save'
    if 'LoadStr(' in arg:
        return 'chunk stored in the hashtable'
    if 'ac.' in arg or "require 'ac" in arg or 'require"ac' in arg:
        return 'framework ac'
    return 'variable/other'


def applies(body_text, to_report=False, codes=None, expected_count=None, table=None, tolerant_mode=False):
    if codes is None:
        codes = read_codes(table)
    body_text = inline_local_prefix(unwrap_pcall(body_text))[0]
    line_list = body_text.split('\n')
    failures = []
    plain_name = []
    n_examples = 0
    n_slk = 0
    by_field = {}
    by_class = {}
    in_use = set()
    n_nested = 0

    for i, line in enumerate(masked_lines(body_text)):
        if TARGET not in line:
            continue
        sitios = find_calls(line)
        if sitios is None:
            failures.append('line %d: EXExecuteScript parenthesis does not close: %s' % (i + 1, line.strip()[:160]))
            continue
        n_examples += len(sitios)
        replacements = []
        for begin, end_pos, arg in sitios:
            if 'jass.slk' not in arg:
                k = class_of(arg)
                by_class[k] = by_class.get(k, 0) + 1
                continue
            n_slk += 1
            inside = []
            new, tab, field_id = rewrite(arg, inside)
            if new is None and tolerant_mode:
                by_class['class 1 in game'] = by_class.get('class 1 in game', 0) + 1
                n_slk -= 1
                continue
            if new is None:
                failures.append('line %d: %s :: %s' % (i + 1, tab, line.strip()[:200]))
                continue
            for t2, c2 in [(tab, field_id)] + inside:
                in_use.add(TABS[t2])
                in_use.add('DB_C_%s_%s' % (t2.upper(), c2))
                hash_key = '%s.%s' % (t2, c2)
                by_field[hash_key] = by_field.get(hash_key, 0) + 1
            n_nested += len(inside)
            replacements.append((begin, end_pos, new))
        if replacements:
            plain_name.append((i, replacements))
    swapped = sum(len(tr) for _, tr in plain_name) + n_nested
    if codes is None:
        failures.append('table %s not found: the DB_C_*/DB_TAB_* codes cannot be checked' % table)
    else:
        missing_items = sorted(in_use - codes)
        if missing_items:
            failures.append('code(s) without `constant integer` in %s: %s'
                            % (os.path.basename(table) if table else 'slk_campos_tabela.j', ', '.join(missing_items)))
    if expected_count is not None and swapped not in (0, expected_count):
        failures.append('%d sites rewritten: expected %d (1st run) or 0 (text already relinked)'
                        % (swapped, expected_count))
    info = {'sitios': n_examples, 'with_slk': n_slk, 'swapped': swapped, 'remaining_count': n_examples - n_slk,
            'by_field': by_field, 'by_class': by_class, 'expected_count': expected_count,
            'slk_get_before': body_text.count('DB_slk_get('), 'slk_get_after': None, 'failures': failures,
            'rewritten_lines': len(plain_name)}
    if failures:
        return body_text, info

    for i, replacements in plain_name:
        line = line_list[i]
        before = paren_balance(line)
        for begin, end_pos, new in sorted(replacements, reverse=True):
            line = line[:begin] + new + line[end_pos:]
        after_diag = paren_balance(line)
        if after_diag != before:
            failures.append('line %d: the parenthesis balance changed (%d -> %d): %s'
                            % (i + 1, before, after_diag, line.strip()[:200]))
        line_list[i] = line
    new_text = '\n'.join(line_list)
    info['slk_get_after'] = new_text.count('DB_slk_get(')

    if new_text.count('\n') != body_text.count('\n'):
        failures.append('the line count changed (%d -> %d)' % (body_text.count('\n') + 1, new_text.count('\n') + 1))
    n_required = count_slk_code(new_text) - by_class.get('class 1 in game', 0)
    if n_required > 0 or (n_required < 0 and not tolerant_mode):
        failures.append("%d `require'jass.slk'` left in CODE (outside comments)" % n_required)
    if info['slk_get_after'] - info['slk_get_before'] != swapped:
        failures.append('`DB_slk_get(` grew %d, expected %d'
                        % (info['slk_get_after'] - info['slk_get_before'], swapped))
    if failures:
        return body_text, info
    if to_report:
        report_data(info)
    return new_text, info


def report_data(info):
    print('EXExecuteScript sites : %d' % info['sitios'])
    print('  with jass.slk (class 1) : %d -> rewritten in DB_slk_get: %d' % (info['with_slk'], info['swapped']))
    print('  without jass.slk (kept) : %d  [%s]'
          % (info['remaining_count'], ', '.join('%s=%d' % kv for kv in sorted(info['by_class'].items(),
                                                                          key=lambda kv: -kv[1]))))
    if info['by_field']:
        print('  per field               : %s'
              % ', '.join('%s=%d' % kv for kv in sorted(info['by_field'].items(), key=lambda kv: -kv[1])))
    print('  DB_slk_get( before/after: %s / %s' % (info['slk_get_before'], info['slk_get_after']))
    if info.get('expected_count') is None:
        print('  (without --esperadas: the count lock is OFF)')

