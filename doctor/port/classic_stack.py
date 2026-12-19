# Measures how deep a script goes in the script reader of the game up to 1.28 (it holds 600 entries) and splits the if/elseif chains and the and/or runs that are too long for it.
import re


LIMITE = 600
BASE = 18
SLACK = 8
SAFE_DEPTH = 480
PART = 40
GROUP_SIZE = 40
LOCAL = 'dv_ec'

RX_NL = re.compile(r'\r\n|\r|\n')
RX_TEXT = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|//[^\r\n]*', re.S)
RX_WORD = re.compile(r'[A-Za-z_]\w*')
RX_TOKEN = re.compile(r'[A-Za-z_]\w*|\$[0-9A-Fa-f]+|\d[\w.]*|==|!=|<=|>=|[()\[\],=]')
RX_FUNCTION = re.compile(r'^[ \t]*(?:constant[ \t]+)?function[ \t]+\w+[ \t]+takes\b')
BARRIERS = frozenset(('if', 'elseif', 'then', 'exitwhen', 'set', 'call', 'return', 'local', 'debug'))


def reader_known(version_num):
    from doctor.data import wc3_versions
    if not version_num or wc3_versions.is_reforged(version_num):
        return None
    return 'unchecked' if wc3_versions.range_of(version_num) == '1.29' else 'read_value'


def _mask(body_text):
    def swap(m):
        t = m.group(0)
        return ''.join(c if c in '\r\n' else ' ' for c in t)
    return RX_TEXT.sub(swap, body_text)


def _lines(body_text):
    nl = '\r\n' if '\r\n' in body_text else '\r' if '\r' in body_text else '\n'
    return RX_NL.split(body_text), RX_NL.split(_mask(body_text)), nl


def _word(m):
    p = RX_WORD.match(m.lstrip())
    return p.group(0) if p else ''


def _expression_cost(m):
    level_list = [[0, 0, 0]]
    larger = ops_max = 0
    previous = ''
    for t in RX_TOKEN.findall(m):
        if t in '([':
            call_expr = t == '(' and previous and (previous[0].isalpha() or previous[0] == '_') \
                and previous not in BARRIERS and previous not in ('and', 'or', 'not')
            level_list.append([7 if call_expr else 2, 0, 0])
        elif t in ')]':
            if len(level_list) > 1:
                level_list.pop()
        elif t == ',':
            level_list[-1][1] = level_list[-1][2] = 0
        elif t in ('and', 'or'):
            level_list[-1][1] += 1
            level_list[-1][2] = 0
            ops_max = max(ops_max, level_list[-1][1])
        elif t == 'not':
            level_list[-1][2] += 1
        elif (t in BARRIERS or t == '=') and len(level_list) == 1:
            level_list[-1][1] = level_list[-1][2] = 0
        custo = sum(c + 3 * o + 2 * n for c, o, n in level_list)
        if custo > larger:
            larger = custo
        previous = t
    return larger, ops_max


def _structure(masked_text_lines):
    unclosed = []
    by_line, chains = [], []
    for i, m in enumerate(masked_text_lines):
        p = _word(m)
        if p == 'endif' and unclosed and unclosed[-1][0] == 'if':
            reg = unclosed.pop()[3]
            reg['end_pos'] = i
            chains.append(reg)
        elif p == 'endloop' and unclosed and unclosed[-1][0] == 'loop':
            unclosed.pop()
        elif p in ('endfunction', 'function', 'globals'):
            del unclosed[:]
        if p == 'elseif' and unclosed and unclosed[-1][0] == 'if':
            unclosed[-1][1] += 1
            unclosed[-1][3]['clauses'].append(i)
        elif p == 'else' and unclosed and unclosed[-1][0] == 'if':
            unclosed[-1][2] = 1
            unclosed[-1][3]['else_body'] = i
        base = BASE + sum((3 + 5 * b[1] + 4 * b[2]) if b[0] == 'if' else 2 for b in unclosed)
        custo, ops = _expression_cost(m) if p else (0, 0)
        by_line.append((base, custo, ops))
        if p == 'if':
            unclosed.append(
                ['if', 0, 0, {'begin': i, 'clauses': [i], 'else_body': None, 'end_pos': None, 'base': base}]
            )
        elif p == 'loop':
            unclosed.append(['loop'])
    return by_line, chains


def stack_depths(body_text):
    _l, masked_text_lines, _nl = _lines(body_text)
    by_line, _c = _structure(masked_text_lines)
    return [(i + 1, b + c + SLACK) for i, (b, c, _o) in enumerate(by_line) if b + c + SLACK > SAFE_DEPTH]


def measure(body_text):
    _l, masked_text_lines, _nl = _lines(body_text)
    by_line, chains = _structure(masked_text_lines)
    larger = ln = 0
    logic_run = None
    for i, (b, c, o) in enumerate(by_line):
        if b + c > larger:
            larger, ln = b + c, i + 1
        if o and (logic_run is None or o > logic_run[1]):
            logic_run = (i + 1, o)
    chain = None
    for c in chains:
        n = len(c['clauses']) - 1
        if n and (chain is None or n > chain[1]):
            chain = (c['begin'] + 1, n)
    return {'larger': larger, 'ln': ln, 'chain': chain, 'logic_run': logic_run,
            'above_cap': [(i + 1, b + c) for i, (b, c, _o) in enumerate(by_line) if b + c > LIMITE],
            'near_limit': [(i + 1, b + c) for i, (b, c, _o) in enumerate(by_line) if b + c <= LIMITE < b + c + SLACK]}


def _segmentos(m, begin, end_pos):
    output = []
    a = begin
    ops, inner_ones = [], []
    max_depth = 0
    opens = 0
    for t in RX_TOKEN.finditer(m, begin, end_pos):
        s = t.group(0)
        if s in '([':
            if max_depth == 0:
                opens = t.end()
            max_depth += 1
        elif s in ')]':
            max_depth -= 1
            if max_depth == 0:
                inner_ones.append((opens, t.start()))
            elif max_depth < 0:
                max_depth = 0
        elif max_depth == 0:
            if s in ('and', 'or'):
                ops.append((t.start(), s))
            elif s == ',' or s == '=' or s in BARRIERS:
                output.append((a, t.start(), ops, inner_ones))
                a, ops, inner_ones = t.end(), [], []
    output.append((a, end_pos, ops, inner_ones))
    return output


def _regroup(ln, m, begin=0, end_pos=None):
    end_pos = len(m) if end_pos is None else end_pos
    replacements, done, mixed_runs = [], 0, 0
    for a, b, ops, inner_ones in _segmentos(m, begin, end_pos):
        for ia, ib in inner_ones:
            _n, f, x = _regroup(ln, m, ia, ib)
            if f or x:
                replacements.append((ia, ib, _n[ia:ia + len(_n) - len(ln) + (ib - ia)]))
                done += f
                mixed_runs += x
        if len(ops) < GROUP_SIZE:
            continue
        if len(set(o for _p, o in ops)) > 1:
            mixed_runs += len(ops)
            continue
        op = ops[0][1]
        cuts = [a] + [p for p, _o in ops] + [b]
        pieces = []
        for k in range(len(cuts) - 1):
            x = cuts[k] + (len(op) if k else 0)
            pieces.append((x, cuts[k + 1]))
        texts = []
        for x, y in pieces:
            t = ln[x:y]
            for ia, ib, new in sorted((tr for tr in replacements if x <= tr[0] and tr[1] <= y), reverse=True):
                t = t[:ia - x] + new + t[ib - x:]
            texts.append(t.strip())
        replacements = [tr for tr in replacements if not (a <= tr[0] and tr[1] <= b)]
        clusters = [texts[k:k + GROUP_SIZE] for k in range(0, len(texts), GROUP_SIZE)]
        join_lines = (' %s ' % op).join
        new = join_lines(('(' + join_lines(g) + ')') if len(g) > 1 else g[0] for g in clusters)
        left = ln[a:b][:len(ln[a:b]) - len(ln[a:b].lstrip())]
        right = ln[a:b][len(ln[a:b].rstrip()):]
        replacements.append((a, b, left + new + right))
        done += len(ops)
    new_one = ln
    for a, b, new in sorted(replacements, reverse=True):
        new_one = new_one[:a] + new + new_one[b:]
    return new_one, done, mixed_runs


def _free_name(body_text):
    fname, n = LOCAL, 1
    in_use = set(RX_WORD.findall(body_text))
    while fname in in_use:
        n += 1
        fname = '%s%d' % (LOCAL, n)
    return fname


def _split_chain(line_list, masked_text_lines, chain, fname, nums):
    header = None
    for i in range(chain['begin'], -1, -1):
        if RX_FUNCTION.match(masked_text_lines[i]):
            header = i
            break
        if _word(masked_text_lines[i]) in ('endfunction', 'globals', 'endglobals'):
            break
    if header is None:
        return None
    cuts = chain['clauses'][PART::PART]
    line_list[chain['end_pos']:chain['end_pos'] + 1] = [line_list[chain['end_pos']], 'endif']
    nums[chain['end_pos']:chain['end_pos'] + 1] = [nums[chain['end_pos']], None]
    for k in range(len(cuts) - 1, -1, -1):
        i = cuts[k]
        cond = re.sub(r'^([ \t]*)elseif\b', r'\1if', line_list[i], count=1)
        new = ['else', 'set %s=true' % fname, 'endif']
        if k:
            new.append('endif')
        new += ['if %s then' % fname, 'set %s=false' % fname, cond]
        line_list[i:i + 1] = new
        nums[i:i + 1] = [None] * (len(new) - 1) + [nums[i]]
    line_list[chain['begin']:chain['begin']] = ['set %s=false' % fname]
    nums[chain['begin']:chain['begin']] = [None]
    return header


def applies(body_text):
    info = {'chains': [], 'logic_runs': [], 'remaining': [], 'local': None}
    if not stack_depths(body_text):
        return body_text, info
    line_list, masked_text_lines, nl = _lines(body_text)
    fname = _free_name(body_text)
    nums = list(range(1, len(line_list) + 1))
    by_line, _c = _structure(masked_text_lines)
    for i, (b, c, o) in enumerate(by_line):
        if b + c + SLACK > SAFE_DEPTH and o >= GROUP_SIZE:
            new_one, done, _x = _regroup(line_list[i], masked_text_lines[i])
            if done:
                line_list[i] = new_one
                info['logic_runs'].append((i + 1, done))
    for _goes_back in range(200):
        masked_text_lines = RX_NL.split(_mask('\n'.join(line_list)))
        by_line, chains = _structure(masked_text_lines)
        above_cap = [i for i, (b, c, _o) in enumerate(by_line) if b + c + SLACK > SAFE_DEPTH]
        if not above_cap:
            break
        tgt = None
        for c in chains:
            n = len(c['clauses']) - 1
            if n > PART and (tgt is None or c['begin'] < tgt[1]['begin']) \
                    and any(c['begin'] <= i <= c['end_pos'] for i in above_cap):
                tgt = (n, c)
        if tgt is None:
            break
        where = nums[tgt[1]['begin']]
        header = _split_chain(line_list, masked_text_lines, tgt[1], fname, nums)
        if header is None:
            break
        info['chains'].append((where, tgt[0]))
        if not any(_word(x) == 'local' and fname in x for x in line_list[header + 1:header + 2]):
            line_list[header + 1:header + 1] = ['local boolean %s=false' % fname]
            nums[header + 1:header + 1] = [None]
    if info['chains']:
        info['local'] = fname
    if not info['chains'] and not info['logic_runs']:
        info['remaining'] = stack_depths(body_text)
        return body_text, info
    new = nl.join(line_list)
    info['remaining'] = stack_depths(new)
    return new, info
