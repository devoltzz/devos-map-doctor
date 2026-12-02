# The multi-language map: screen texts as string table entries, one table per game language.
import collections
import os
import re
import shutil

from doctor.translation import kr_inventory as ki
from doctor.data import map_formats
from doctor.translation import tr_apply
from doctor.translation import tr_extract as tx
from doctor.translation import wts


BINARY_FILES = ('war3map.w3a', 'war3map.w3t', 'war3map.w3u', 'war3map.w3d', 'war3map.w3q', 'war3map.w3b', 'war3map.w3h')
MISC = ('war3mapMisc.txt', 'war3mapSkin.txt')
TXT_ROUTES = ('trigstr', 'layer', 'is_binary')
_ESC = {'\\': '\\', '"': '"', 'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'f': '\f'}
RX_TRIGSTR = re.compile(rb'TRIGSTR_(\d+)')
RX_LIT_TRIGSTR = re.compile(r'"(TRIGSTR_\d+)"')
RX_GLS = re.compile(r'GetLocalizedString\(("TRIGSTR_\d+")\)')
RX_SIGNATURE = re.compile(r'(?m)^\s*(?:constant\s+)?function\s+(\w+)\s+takes\s+(.+?)\s+returns\b')


def unescape(lit):
    out, i = [], 0
    while i < len(lit):
        c = lit[i]
        if c == '\\' and i + 1 < len(lit) and lit[i + 1] in _ESC:
            out.append(_ESC[lit[i + 1]])
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def level_list(field_value):
    out, cur, quoted = [], [], False
    for c in field_value:
        if c == '"':
            quoted = not quoted
        elif c == ',' and not quoted:
            out.append(''.join(cur))
            cur = []
        else:
            cur.append(c)
    out.append(''.join(cur))
    return out


class Ids(object):
    def __init__(self, first_pos=1):
        self.next_item = first_pos
        self.by_text_map = {}

    def id_of(self, original):
        if original not in self.by_text_map:
            self.by_text_map[original] = self.next_item
            self.next_item += 1
        return self.by_text_map[original]


def _local_name(dest, fname):
    return os.path.join(dest, *fname.replace('/', '\\').split('\\'))


def layer_txt_path(locale, details):
    wts.layer_path(locale)
    return '%s%s.w3mod\\%s' % (map_formats.LOCALE_DIR, locale, details.replace('/', '\\'))


def _w3i_texts(data):
    out, q = {}, 12
    for lab in ('name', 'author', 'description', 'players'):
        e = data.index(b'\0', q)
        out['w3i:' + lab] = data[q:e].decode('utf-8', 'surrogateescape')
        q = e + 1
    q += 32 + 16 + 8 + 4 + 1 + 4
    for lab in ('loading_model', 'loading_text', 'loading_title', 'loading_sub'):
        e = data.index(b'\0', q)
        out['w3i:' + lab] = data[q:e].decode('utf-8', 'surrogateescape')
        q = e + 1
    return out


RX_TOKEN_CMP = re.compile(r'"(?:[^"\\]|\\.)*"|\w+|==|!=|<=|>=|\S')
_OPERAND_END = {'(', ',', '=', '<', '>', '<=', '>=', 'and', 'or', 'not', 'then', 'return', 'if', 'elseif', 'exitwhen',
                'set', 'call', 'local', '==', '!='}
_TRANSPARENT = {'StringCase'}


def _compared_literals(line):
    toks = [(m.group(0), m.start()) for m in RX_TOKEN_CMP.finditer(line)]
    out = set()
    for k, (t, _p) in enumerate(toks):
        if t not in ('==', '!='):
            continue
        for step_size in (-1, 1):
            j, max_depth, begin = k + step_size, 0, None
            while 0 <= j < len(toks):
                tj = toks[j][0]
                opens, on_close = ('(', ')') if step_size > 0 else (')', '(')
                if tj == opens:
                    max_depth += 1
                elif tj == on_close:
                    if max_depth == 0:
                        break
                    max_depth -= 1
                elif max_depth == 0 and tj in _OPERAND_END:
                    break
                j += step_size
            a, b = (j + 1, k) if step_size < 0 else (k + 1, j)
            if a >= b:
                continue
            begin = toks[a][1]
            for t2, p2 in toks[a:b]:
                if t2[0] != '"':
                    continue
                calls = [n for n, _i in ki.enclosing_calls(line[begin:p2])]
                if all(n in _TRANSPARENT for n in calls):
                    out.add(ki.literals(t2)[0][1] if ki.literals(t2) else t2[1:-1])
    return out


def _protected_lits(src, lits):
    lines0, _sep0 = tx.line_break(src, jass=True)
    _c0, detail0, _n0 = tr_apply.apply_by_occurrence_lines(list(lines0), dict((line, 'x') for line in lits))
    protected_lits = set(line for line, d in detail0.items() if any(g != 'screen' for g in d))
    for line in lines0:
        if 'TriggerRegisterPlayerChatEvent' not in line:
            continue
        for pos, lit in ki.literals(line):
            if lit in lits and tr_apply.call_envolvente(line[:pos]) == ('TriggerRegisterPlayerChatEvent', 2):
                protected_lits.add(lit)
    protected_lits.update(line for line in lits if RX_COMMAND.match(line))
    regs = {}
    for m in RX_SIGNATURE.finditer(src):
        params = [p.split() for p in m.group(2).split(',') if p.split()]
        types = [p[0] for p in params]
        if 'trigger' in types and 'string' in types:
            regs[m.group(1)] = set(i for i, t in enumerate(types) if t == 'string')
        name_list = [p[1] for p in params if len(p) > 1 and p[0] == 'string']
        if name_list:
            end_pos = src.find('\nendfunction', m.end())
            body = src[m.end():end_pos if end_pos > 0 else len(src)]
            for line in body.split('\n'):
                if 'SetPlayerName' in line:
                    for i, p in enumerate(params):
                        if len(p) > 1 and p[0] == 'string' and re.search(r'\b%s\b' % re.escape(p[1]), line):
                            regs.setdefault(m.group(1), set()).add(i)
    for line in lines0:
        if '"' in line and ('==' in line or '!=' in line):
            protected_lits.update(x for x in _compared_literals(line) if x in lits)
    if regs:
        for line in lines0:
            if '"' not in line or not any(n in line for n in regs):
                continue
            for pos, lit in ki.literals(line):
                if lit in lits:
                    fname, idx = tr_apply.call_envolvente(line[:pos])
                    if idx in regs.get(fname, ()):
                        protected_lits.add(lit)
    for line in lines0:
        if 'SetPlayerName' not in line:
            continue
        for pos, lit in ki.literals(line):
            if lit in lits and tr_apply.call_envolvente(line[:pos])[0] == 'SetPlayerName':
                protected_lits.add(lit)
    return protected_lits


def _swap_screen(src, trig):
    new, cats, _detail, n_screen = tr_apply.apply_by_occurrence(src, trig)
    ours = set(trig.values())
    new = RX_LIT_TRIGSTR.sub(lambda m: ((' ' if m.start() > 0 and (new[m.start() - 1].isalnum() or
                                                                   new[m.start() - 1] == '_') else '') +
                                        'GetLocalizedString(%s)' % m.group(0)) if m.group(1) in ours else m.group(0),
                             new)
    m_cfg = re.search(r'(?m)^function config takes nothing returns nothing\r?$', new)
    if m_cfg:
        f_cfg = re.compile(r'(?m)^endfunction').search(new, m_cfg.end()).start()
        new = new[:m_cfg.start()] + RX_GLS.sub(r'\1', new[m_cfg.start():f_cfg]) + new[f_cfg:]
    goes_back = dict(('"%s"' % t, '"%s"' % lit) for lit, t in trig.items())
    for m_globals in reversed(list(re.finditer(r'(?ms)^globals\r?$.*?^endglobals\r?$', new))):
        block_entry = RX_GLS.sub(lambda m: goes_back.get(m.group(1), m.group(1)), m_globals.group(0))
        new = new[:m_globals.start()] + block_entry + new[m_globals.end():]
    return new, cats, n_screen


def add_levels(dest, body_text, translations, same_locales=None, protect=()):
    same_locales = same_locales or {}
    p_root = os.path.join(dest, 'war3map.wts')
    root = wts.read_data(open(p_root, 'rb').read()) if os.path.isfile(p_root) else {}
    p_loc = os.path.join(dest, '_Locales')
    locs = sorted(n[:-len('.w3mod')] for n in (os.listdir(p_loc) if os.path.isdir(p_loc) else [])
                  if n.endswith('.w3mod') and n[:-len('.w3mod')] not in same_locales)
    layers = dict((line, wts.read_data(open(_local_name(dest, wts.layer_path(line)), 'rb').read())) for line in locs)
    lits = [line for line in translations if '"%s"' % line in body_text]
    protected_lits = _protected_lits(body_text, lits) | (set(protect) & set(lits))
    next_item = (max(root) + 1) if root else 1
    trig = {}
    for lit in lits:
        if lit in protected_lits:
            continue
        n = next_item
        next_item += 1
        en = translations[lit].get('enUS', unescape(lit))
        root[n] = en
        for line in locs:
            layers[line][n] = translations[lit].get(line, en)
        trig[lit] = 'TRIGSTR_%d' % n
    new, _cats_, n_screen = _swap_screen(body_text, trig)
    open(p_root, 'wb').write(wts.write_wts(root))
    for line in locs:
        open(_local_name(dest, wts.layer_path(line)), 'wb').write(wts.write_wts(layers[line]))
    for loc, source in same_locales.items():
        out = _local_name(dest, wts.layer_path(loc))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(_local_name(dest, wts.layer_path(source)), out)
    return new, {
        'ids': len(trig),
        'screen': n_screen,
        'protected_lits': len([line for line in lits if line in protected_lits]),
    }


def assemble(entries, translations, original, script, extract, dest, txt_route='layer', same_locales=None):
    if 'enUS' not in translations:
        raise SystemExit('multi_language: the translations need the enUS (the default)')
    if txt_route not in TXT_ROUTES:
        raise SystemExit('multi_language: txt_route %r (%s)' % (txt_route, ', '.join(TXT_ROUTES)))
    if txt_route == 'is_binary':
        raise SystemExit('binary route: convert the object .txt files to w3t/w3a first (outside this step)')
    same_locales = same_locales or {}
    for loc in list(translations) + [original] + list(same_locales) + list(same_locales.values()):
        wts.layer_path(loc)
    en = translations['enUS']
    others = [line for line in translations if line != 'enUS']
    if original in others:
        raise SystemExit('multi_language: the original language %s is also among the translations' % original)
    p_wts = os.path.join(extract, 'war3map.wts')
    base = wts.read_data(open(p_wts, 'rb').read()) if os.path.isfile(p_wts) else {}
    ids = Ids((max(base) + 1) if base else 1)
    layers = dict((line, dict(base)) for line in ['enUS', original] + others)
    gaps = collections.Counter()
    done = set()

    def save(n, orig, by_loc):
        if n in done:
            return n
        done.add(n)
        layers['enUS'][n] = by_loc['enUS']
        layers[original][n] = orig
        for line in others:
            t = by_loc.get(line)
            if t is None:
                gaps[line] += 1
                t = by_loc['enUS']
            layers[line][n] = t
        return n

    def register(orig, by_loc):
        return save(ids.id_of(orig), orig, by_loc)

    def by_id(eid, f=lambda t: t):
        return dict((line, f(translations[line][eid]) if eid in translations[line] else None) for line in translations)

    if os.path.isdir(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    res = {'level_list': []}

    by_lit = collections.OrderedDict()
    for e in entries:
        if e['src'] == 'war3map.j' and e['kind'] in ('script', 'command') and e['id'] in en:
            by_lit.setdefault(e['text'], e['id'])
    src = open(script, 'rb').read().decode('utf-8', 'surrogateescape')
    protected_lits = sorted(_protected_lits(src, by_lit))
    for lit in protected_lits:
        by_lit.pop(lit, None)
    res['protected_lits'] = len(protected_lits)
    trig = dict((lit, 'TRIGSTR_%d' % register(unescape(lit), by_id(eid, unescape)))
                for lit, eid in by_lit.items())
    new, cats, n_screen = _swap_screen(src, trig)
    open(os.path.join(dest, 'war3map.j'), 'wb').write(new.encode('utf-8', 'surrogateescape'))
    res['screen'] = n_screen
    res['mantidas'] = sum(v for k, v in cats.items() if not k.startswith('screen'))

    for e in entries:
        if e['src'] == 'war3map.wts' and e['id'] in en:
            save(int(e['key'].split()[1]), base.get(int(e['key'].split()[1]), e['text']), by_id(e['id']))

    before = tr_apply.BUILD
    tr_apply.BUILD = dest
    try:
        tr_bin = {}
        res['upro_kept'] = 0
        for e in entries:
            if e['src'] in BINARY_FILES and e['id'] in en:
                if e.get('key') == 'upro' and ',' in e['text']:
                    res['upro_kept'] += 1
                    continue
                tr_bin[e['id']] = 'TRIGSTR_%d' % register(e['text'], by_id(e['id']))
        tr_apply.apply_objbin(extract, entries, tr_bin, {})
        tr_misc = {}
        for e in entries:
            if e['src'] in MISC and e['id'] in en:
                tr_misc[e['id']] = 'TRIGSTR_%d' % register(e['text'], by_id(e['id']))
        p_w3i = os.path.join(extract, 'war3map.w3i')
        if os.path.isfile(p_w3i):
            orig_w3i = _w3i_texts(open(p_w3i, 'rb').read())
            for k in en:
                if k.startswith('w3i:') and k in orig_w3i:
                    tr_misc[k] = 'TRIGSTR_%d' % register(orig_w3i[k], by_id(k))
        tr_apply.apply_misc(extract, [e for e in entries if e['src'] in MISC], tr_misc, {})
    finally:
        tr_apply.BUILD = before

    txt = collections.OrderedDict()
    for e in entries:
        if e['src'].endswith('.txt') and e['src'] not in MISC and e['id'] in en:
            txt.setdefault(e['src'], []).append(e)
    for details, es in txt.items():
        line_list, sep = tx.misc_parts(tx.read_text(os.path.join(extract, details.replace('/', os.sep))))
        if txt_route == 'trigstr':
            for e in es:
                raw_bytes = lambda t: ('"%s"' % t) if e.get('quoted') else t
                no = level_list(raw_bytes(e['text']))
                part = (lambda t: [t]) if len(no) == 1 else (lambda t: level_list(raw_bytes(t)))
                trs = dict((line, part(t) if t is not None else None) for line, t in by_id(e['id']).items())
                if len(trs['enUS']) != len(no):
                    res['level_list'].append(e['id'])
                    no = [e['text']]
                    trs = dict((line, [t] if t is not None else None) for line, t in by_id(e['id']).items())
                value_list = []
                for i, o in enumerate(no):
                    pl = dict(
                        (line, (v[i] if v is not None and len(v) == len(no) else None)) for line, v in trs.items()
                    )
                    value_list.append('TRIGSTR_%d' % register(o, pl))
                line_list[e['line']] = '%s=%s' % (e['key'], ','.join(value_list))
            out = _local_name(dest, details)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'wb').write(sep.join(line_list).encode('utf-8', 'surrogateescape'))
        else:
            for loc in ['enUS'] + others:
                ls = list(line_list)
                for e in es:
                    t = translations[loc].get(e['id'], en[e['id']])
                    ls[e['line']] = '%s=%s' % (e['key'], tr_apply.fix_value(t, e))
                fname = details if loc == 'enUS' else layer_txt_path(loc, details)
                out = _local_name(dest, fname)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                open(out, 'wb').write(sep.join(ls).encode('utf-8', 'surrogateescape'))
            out = _local_name(dest, layer_txt_path(original, details))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(os.path.join(extract, details.replace('/', os.sep)), out)

    open(os.path.join(dest, 'war3map.wts'), 'wb').write(wts.write_wts(layers['enUS']))
    for loc in [original] + others:
        out = _local_name(dest, wts.layer_path(loc))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(wts.write_wts(layers[loc]))
    for loc, source in same_locales.items():
        out = _local_name(dest, wts.layer_path(loc))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(_local_name(dest, wts.layer_path(source)), out)
        if txt_route == 'layer':
            for details in txt:
                o = _local_name(dest, layer_txt_path(loc, details))
                os.makedirs(os.path.dirname(o), exist_ok=True)
                shutil.copyfile(_local_name(dest, layer_txt_path(source, details)), o)
    res.update({'ids': len(done), 'layers': [original] + others + list(same_locales),
                'gaps': dict(gaps)})
    return res


RX_COMMAND = re.compile(r'^[-!][^\s"\\]+ ?$')
RX_CALL = re.compile(r'^\s*call\s+(\w+)\(')
RX_TOKEN_J = re.compile(r'''//[^\r\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.){1,4}'|\r\n|\r|\n|[^"'/\r\n]+|.''', re.S)
RX_NUMBER = re.compile(r'(?<![0-9A-Za-wyz.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![0-9A-Za-rt-wyz])')


def paired_literals(original, translated, unique_names=False, ambiguous=None):
    def lits(t):
        return [m.group(0)[1:-1] for m in RX_TOKEN_J.finditer(t) if m.group(0)[0] == '"']

    def rest(t):
        return ''.join('""' if g[0] == '"' else ('\n' if g[0] in '\r\n' else g)
                       for g in (m.group(0) for m in RX_TOKEN_J.finditer(t)))
    if rest(original) != rest(translated):
        raise ValueError('paired_literals: the scripts differ outside the literals')
    tally = collections.defaultdict(collections.Counter)
    identical = set()
    for o, t in zip(lits(original), lits(translated)):
        if o != t:
            tally[t][o] += 1
        else:
            identical.add(t)
    if unique_names:
        outside = sorted(t for t, c in tally.items() if len(c) > 1 or t in identical)
        if ambiguous is not None:
            ambiguous.extend(outside)
        for t in outside:
            del tally[t]
    return dict((t, c.most_common(1)[0][0]) for t, c in tally.items())


def _numbers_in(s):
    return [m.group(0) for m in RX_NUMBER.finditer(s)]


CJK_UNITS = {'만': 10 ** 4, '억': 10 ** 8, '万': 10 ** 4, '萬': 10 ** 4, '亿': 10 ** 8, '億': 10 ** 8}


def _norm(v):
    v = v.replace(',', '')
    return v.rstrip('0').rstrip('.') if '.' in v else v


def _orig_values(orig):
    out = []
    for m in RX_NUMBER.finditer(orig):
        u = orig[m.end():m.end() + 1]
        if u in CJK_UNITS:
            x = float(m.group(0).replace(',', '')) * CJK_UNITS[u]
            out.append((m, _norm(('%.6f' % x) if x != int(x) else str(int(x))), u))
        else:
            out.append((m, _norm(m.group(0)), ''))
    return out


def _writes(m, unit, d):
    if unit:
        x = float(d.replace(',', '')) / CJK_UNITS[unit]
        return ('%g' % x) if x != int(x) else str(int(x))
    return d if ',' in m.group(0) else d.replace(',', '')


def numbers_follow(orig, before, after_diag):
    if before == after_diag:
        return orig, 'equal'
    native_result, nd = _numbers_in(before), _numbers_in(after_diag)
    if len(native_result) != len(nd):
        return orig, 'no_pair'
    vo = _orig_values(orig)

    def assemble(replacements):
        pieces, k = [], 0
        for m, u, d in replacements:
            pieces += [orig[k:m.start()], _writes(m, u, d)]
            k = m.end()
        return ''.join(pieces) + orig[k:]
    if [v for _m, v, _u in vo] == [_norm(a) for a in native_result]:
        new = assemble([(m, u, d) for (m, _v, u), a, d in zip(vo, native_result, nd) if _norm(a) != _norm(d)])
        return new, ('equal' if new == orig else 'followed_on')
    swap = {}
    for a, d in zip(native_result, nd):
        if swap.setdefault(_norm(a), d) != d and _norm(swap[_norm(a)]) != _norm(d):
            return orig, 'no_pair'
    swap = dict((a, d) for a, d in swap.items() if a != _norm(d))
    if not swap:
        return orig, 'equal'
    in_use = [(m, u, swap[v]) for m, v, u in vo if v in swap]
    achou = set(v for _m, v, _u in vo if v in swap)
    return assemble(in_use), ('followed_on' if achou == set(swap) else 'partial')


def objects_in_layers(original, translated, dest, original_locale, before=None, next_item=1, file_set=BINARY_FILES,
                      all_items=False, keep=(), without_fields=()):
    from doctor.data import objects as OB
    p_root = os.path.join(dest, 'war3map.wts')
    p_layer = _local_name(dest, wts.layer_path(original_locale))
    root = wts.read_data(open(p_root, 'rb').read()) if os.path.isfile(p_root) else {}
    layer = wts.read_data(open(p_layer, 'rb').read()) if os.path.isfile(p_layer) else {}
    next_item = max([next_item] + [n + 1 for n in root] + [n + 1 for n in layer])
    outside = tx.fields_outside()
    ids, info = {}, {'fields': 0, 'per_file': {}, 'numbers': collections.Counter(), 'no_pair': []}

    def keys(objs):
        out = {}
        for t, a, b, mods in objs:
            turn_count = collections.Counter()
            for m in mods:
                k = (m[0], m[2])
                out[(t, a, b, k, turn_count[k])] = m[4]
                turn_count[k] += 1
        return out
    for file_ in file_set:
        p_t = os.path.join(translated, file_)
        p_o = os.path.join(original, file_)
        if not (os.path.isfile(p_t) and os.path.isfile(p_o)):
            continue
        with_levels = OB.uses_levels(p_o)
        ver, objs, _n = OB.read_objects(p_t, with_end=True)
        orig = keys(OB.read_objects(p_o, with_end=True)[1])
        prev_item = keys(OB.read_objects(os.path.join(before, file_), with_end=True)[1]) \
            if before and os.path.isfile(os.path.join(before, file_)) else {}
        n_files = 0
        for t, a, b, mods in objs:
            turn_count = collections.Counter()
            for i, m in enumerate(mods):
                k = (m[0], m[2])
                hash_key = (t, a, b, k, turn_count[k])
                turn_count[k] += 1
                if (
                    m[1] != 3
                    or not isinstance(m[4], bytes)
                    or m[0].encode('latin-1') in outside
                    or m[0] in without_fields
                ):
                    continue
                vo = orig.get(hash_key)
                if not isinstance(vo, bytes) or vo == m[4] or not (
                        all_items or tx.cjk_text(vo.decode('utf-8', 'surrogateescape'))):
                    continue
                en = m[4].decode('utf-8', 'surrogateescape')
                if en in keep:
                    continue
                ko = vo.decode('utf-8', 'surrogateescape')
                current_val = prev_item.get(hash_key)
                if isinstance(current_val, bytes):
                    ko, status = numbers_follow(ko, current_val.decode('utf-8', 'surrogateescape'), en)
                    info['numbers'][status] += 1
                    if status in ('no_pair', 'partial'):
                        info['no_pair'].append((file_, (b.strip('\0') or a), m[0], status))
                pair = (en, ko)
                if pair not in ids:
                    ids[pair] = next_item
                    root[next_item], layer[next_item] = en, ko
                    next_item += 1
                mods[i] = m[:4] + (('TRIGSTR_%d' % ids[pair]).encode('ascii'),) + tuple(m[5:])
                n_files += 1
        if n_files:
            open(os.path.join(dest, file_), 'wb').write(OB.write_objects_bytes(ver, objs, with_levels))
        info['per_file'][file_] = n_files
        info['fields'] += n_files
    os.makedirs(os.path.dirname(p_layer), exist_ok=True)
    open(p_root, 'wb').write(wts.write_wts(root))
    open(p_layer, 'wb').write(wts.write_wts(layer))
    info['ids'] = len(ids)
    return info


def logic_literals(body_text, compare_functions=(), compare_variables=(), return_functions=()):
    out = set()
    rx_var = re.compile(r'^\s*set\s+(%s)\s*(?:\[|=)' % '|'.join(re.escape(v) for v in compare_variables)) \
        if compare_variables else None
    funcs = set(compare_functions)
    if return_functions:
        rx_func_ref = re.compile(r'^\s*(?:constant\s+)?function\s+(\w+)\b')
        inside = False
        for ln in body_text.split('\n'):
            mf = rx_func_ref.match(ln)
            if mf:
                inside = mf.group(1) in return_functions
            elif ln.strip().startswith('endfunction'):
                inside = False
            elif inside and re.match(r'^\s*return\b', ln):
                out.update(lit for _p, lit in ki.literals(ln))
    for ln in body_text.split('\n'):
        if rx_var and rx_var.match(ln):
            out.update(lit for _p, lit in ki.literals(ln))
            continue
        if funcs and any(f + '(' in ln for f in funcs):
            for pos, lit in ki.literals(ln):
                if tr_apply.call_envolvente(ln[:pos])[0] in funcs:
                    out.add(lit)
    return out


def script_in_layers(original, translated, final, dest, original_locale, protect=(), compare_functions=(),
                     compare_variables=(), unique_names=False, return_functions=()):
    env_fn = []
    pairs = paired_literals(original, translated, unique_names=unique_names, ambiguous=env_fn)
    transl = dict((t, {'enUS': unescape(t), original_locale: unescape(o)}) for t, o in pairs.items())
    extra = set(protect) | logic_literals(final, compare_functions, compare_variables, return_functions)
    body_text, info = add_levels(dest, final, transl, protect=extra)
    if unique_names:
        info['ambiguous'] = len(env_fn)
    return body_text, info


def verify(dest, cjk=True):
    error_list = []
    pad = os.path.join(dest, 'war3map.wts')
    if not os.path.isfile(pad):
        return ['without the default war3map.wts']
    default_value = wts.read_data(open(pad, 'rb').read())
    layers = {}
    loc_root = os.path.join(dest, '_Locales')
    if os.path.isdir(loc_root):
        for d in sorted(os.listdir(loc_root)):
            p = os.path.join(loc_root, d, 'war3map.wts')
            if os.path.isfile(p):
                layers[d[:-len('.w3mod')]] = wts.read_data(open(p, 'rb').read())
    refs = set()
    for root, _ds, files_ in os.walk(dest):
        for a in files_:
            if a.lower().endswith('.wts'):
                continue
            refs.update(int(m) for m in RX_TRIGSTR.findall(open(os.path.join(root, a), 'rb').read()))
    nameless = sorted(n for n in refs if n not in default_value)
    if nameless:
        error_list.append('TRIGSTR without an entry in the default: %s' % nameless[:10])
    for loc, d in sorted(layers.items()):
        nameless = sorted(n for n in refs if n not in d)
        if nameless:
            error_list.append('TRIGSTR without an entry in the layer %s: %s' % (loc, nameless[:10]))
    pj = os.path.join(dest, 'war3map.j')
    if os.path.isfile(pj):
        for txt_ln, ln in enumerate(open(pj, 'rb').read().decode('utf-8', 'surrogateescape').split('\n')):
            if 'TRIGSTR_' not in ln:
                continue
            ln = RX_GLS.sub(r'\1', ln)
            for pos, lit in ki.literals(ln):
                if lit.startswith('TRIGSTR_'):
                    cat = tr_apply.classifica_occurrence(ln, pos, lit)
                    if not cat.startswith('screen'):
                        error_list.append('war3map.j line %d: %s at position %s' % (txt_ln + 1, lit, cat))
    with_cjk = [n for n, t in default_value.items() if tx.cjk_text(t)] if cjk else []
    if with_cjk:
        error_list.append('the default has Hangul/Hanzi in %d entries (e.g. %s)' % (len(with_cjk), with_cjk[:5]))
    return error_list
