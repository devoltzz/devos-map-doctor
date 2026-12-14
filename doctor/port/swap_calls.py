# Renames calls in a script, outside strings and comments.
from doctor.port import fast_rx as re
from doctor.port import class1


RX_NATIVE = re.compile(r'^\s*(?:constant\s+)?native\s')


skip_string, skip_rawcode = class1.skip_string, class1.skip_rawcode


_RX_SITE = re.compile(r'''"(?:[^"\\]|\\[\s\S])*"?|(//)|'[^']{0,4}'|(?<![\w.])(\w+)(?=[ \t]*\()''')
_FILTER_CAP = 32


def sitios(ln, replacements, _matches=_RX_SITE.finditer):
    if '(' not in ln:
        return []
    if len(replacements) <= _FILTER_CAP:
        for k in replacements:
            if k in ln:
                break
        else:
            return []
    out = []
    for m in _matches(ln):
        fname = m.group(2)
        if fname is None:
            if m.group(1) is not None:
                break
            continue
        if fname in replacements and (fname[0] == '_' or fname[0].isalpha()):
            out.append((m.start(), m.end(), fname))
    return out


def _lines_with(body_text, replacements):
    matches = set()
    for k in replacements:
        p = body_text.find(k)
        while p >= 0:
            matches.add(p)
            p = body_text.find(k, p + 1)
    out, ln, pos = [], 0, 0
    for p in sorted(matches):
        ln += body_text.count('\n', pos, p)
        pos = p
        if not out or out[-1] != ln:
            out.append(ln)
    return out


def pluralize(body_text, replacements):
    r = dict((k, 0) for k in replacements)
    comment, line_list = _lines_with(body_text, replacements), body_text.split('\n')
    if all(RX_NATIVE.match(line_list[i]) and '"' not in line_list[i] for i in comment):
        return r
    masked_text_lines = class1.masked_lines(body_text)
    for i in comment:
        line = masked_text_lines[i]
        if RX_NATIVE.match(line):
            continue
        if not any(k in line for k in replacements):
            continue
        for _, _, fname in sitios(line, replacements):
            r[fname] += 1
    return r


def applies(body_text, replacements, expected_count=None, to_report=False, label='call swap'):
    line_list = body_text.split('\n')
    comment = [i for i in _lines_with(body_text, replacements) if not RX_NATIVE.match(line_list[i])]
    masked_text_lines = class1.masked_lines(body_text) if comment else []
    by = dict((k, 0) for k in replacements)
    failures = []
    for idx in comment:
        line = line_list[idx]
        if not any(k in masked_text_lines[idx] for k in replacements):
            continue
        ss = sitios(masked_text_lines[idx], replacements)
        if not ss:
            continue
        for begin, end_pos, fname in sorted(ss, reverse=True):
            line = line[:begin] + replacements[fname] + line[end_pos:]
            by[fname] += 1
        line_list[idx] = line
    swapped = sum(by.values())
    if swapped and expected_count is not None:
        for k, exp_len in expected_count.items():
            if by[k] != exp_len:
                failures.append('%s: %d calls replaced, the count measured in the raw is %d' % (k, by[k], exp_len))
    info = {'by_native': by, 'swapped': swapped, 'failures': failures}
    if failures:
        return body_text, info
    new = '\n'.join(line_list)
    if new.count('\n') != body_text.count('\n'):
        failures.append('the line count changed')
        return body_text, info
    rest = pluralize(new, replacements)
    if any(rest.values()):
        failures.append('calls to the replaced natives remain: %s' % rest)
        return body_text, info
    if to_report:
        report_data(info, label)
    return new, info


def report_data(info, label='call swap'):
    print('%s: %d calls rewritten (%s)'
          % (label, info['swapped'], ', '.join('%s=%d' % (k, v) for k, v in info['by_native'].items())))

