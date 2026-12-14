# Checks each translated text against its original.
import collections
import os
import re
import unicodedata


HERE = os.path.dirname(os.path.abspath(__file__))
TR_DIR = os.environ.get('TR_DIR') or os.path.join(HERE, 'tr')
OUT = os.path.join(TR_DIR, 'out')
os.environ.setdefault('TR_DIR', TR_DIR)
from doctor.translation import tr_validate as tv
from doctor.translation import tr_gradient as tg

RX_COLOR = re.compile(r'\|[cC][0-9a-fA-F]{8}|\|[rRnN]')
RX_GRADIENT_COLOR = re.compile(r'\|[cC][0-9a-fA-F]{8}|\|[rR]')


def without_gradient_color(s):
    return re.sub(r'\|[nN]', ' ', RX_GRADIENT_COLOR.sub('', s))
RX_NUMBER = re.compile(r'\d+(?:\.\d+)?')
RX_MULT = re.compile(r'(\d+(?:\.\d+)?)[ \t]*([百千万亿]|[wW](?![A-Za-z]))')
MULT = {'百': 100, '千': 1000, '万': 10000, '亿': 100000000, 'w': 10000, 'W': 10000,
        '백': 100, '천': 1000, '만': 10000, '억': 100000000}
RX_MULT_KO = re.compile(r'(\d+(?:\.\d+)?)([천백]?[만억](?!큼)|[천백])')
RX_MULT_VI = re.compile(r'(\d+(?:\.\d+)?)[ \t]+(vạn|triệu|tỷ)(?![^\W\d_])', re.I)
MULT_VI = {'vạn': 10000, 'triệu': 1000000, 'tỷ': 1000000000}
def _expande_mult(m):
    v = float(m.group(1)) * MULT[m.group(2)]
    return ' %d ' % round(v) if abs(v - round(v)) < 1e-6 else ' %s ' % v


RX_EACH1_ZH = re.compile(r'每\s*1(?![\d.])')
RX_EACH1_EN = re.compile(r'\b(every|each|per)\s+1(?![\d.])', re.I)


RX_CIRCLED = re.compile('[①-⓿❶-➓]')


def numbers(t, origin=True):
    t = RX_CIRCLED.sub(lambda m: m.group(0) + '·', t)
    t = unicodedata.normalize('NFKC', t)
    t = RX_COLOR.sub(' ', RX_EACH1_EN.sub(r'\1', RX_EACH1_ZH.sub('每', t)))
    if origin:
        t = RX_MULT.sub(_expande_mult, t)
    return sorted(RX_NUMBER.findall(t))


def _expand_mult_vi(m):
    v = float(m.group(1)) * MULT_VI[m.group(2).lower()]
    return ' %d ' % round(v) if abs(v - round(v)) < 1e-6 else ' %s ' % v


def vi_readings(t, out_limit=8):
    t = RX_COLOR.sub(' ', t)
    ms = list(RX_MULT_VI.finditer(t))
    clusters = sorted(set(m.group(0).lower() for m in ms))
    if not ms or len(clusters) > out_limit:
        return []
    out = []
    for bitmask in range(1, 2 ** len(clusters)):
        step_on = set(g for i, g in enumerate(clusters) if bitmask >> i & 1)
        pieces, end_pos = [], 0
        for m in ms:
            if m.group(0).lower() in step_on:
                pieces += [t[end_pos:m.start()], _expand_mult_vi(m)]
                end_pos = m.end()
        pieces.append(t[end_pos:])
        out.append(numbers(''.join(pieces)))
    return out


def _vi_levels_match(t, en):
    if not isinstance(en, str) or not RX_MULT_VI.search(RX_COLOR.sub(' ', t)) or ',' not in t:
        return False
    quoted = list_with_quotes(t)
    nv, ne = levels_of(t, quoted), levels_of(en, quoted)
    if len(nv) != len(ne):
        return False
    for v, e in zip(nv, ne):
        b = collections.Counter(numbers(without_thousands(e) if not quoted else e, origin=False))
        if not any(set((collections.Counter(lst) - b) + (b - collections.Counter(lst))) <= {'1'}
                   for lst in [numbers(v)] + vi_readings(v)):
            return False
    return True


RX_NUMERAL_ZH = re.compile(r'[零〇一二两三四五六七八九十百千万亿]+')
DIGIT_ZH = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
UNIT_ZH = {'十': 10, '百': 100, '千': 1000}
BIG_UNIT_ZH = {'万': 10 ** 4, '亿': 10 ** 8}


def _zh_value(s):
    total, secao, num, last_unit, big_unit = 0, 0, None, 10 ** 4, 10 ** 12
    for c in s:
        if c in '零〇':
            if num is not None:
                return None
            continue
        if c in DIGIT_ZH:
            if num is not None:
                return None
            num = DIGIT_ZH[c]
        elif c in UNIT_ZH:
            u = UNIT_ZH[c]
            if u >= last_unit or (num is None and (u != 10 or secao)):
                return None
            secao += (1 if num is None else num) * u
            num, last_unit = None, u
        else:
            g = BIG_UNIT_ZH[c]
            if g >= big_unit:
                return None
            secao += num or 0
            total += (secao or 1) * g
            secao, num, last_unit, big_unit = 0, None, 10 ** 4, g
    total += secao + (num or 0)
    return total or None


def zh_readings(t, en):
    t = RX_MULT.sub(_expande_mult, unicodedata.normalize('NFKC', RX_COLOR.sub(' ', t)))
    extra = collections.Counter()
    for m in RX_NUMERAL_ZH.finditer(t):
        v = _zh_value(m.group(0))
        if v and v != 1:
            extra[str(v)] += 1
    if not extra:
        return []
    base = collections.Counter(numbers(t))
    read_counts = base + ((collections.Counter(en) - base) & extra)
    return [sorted(x for x, n in read_counts.items() for _k in range(n))]


def _value_ko(m):
    v = float(m.group(1))
    for c in m.group(2):
        v *= MULT[c]
    return ' %d ' % round(v) if abs(v - round(v)) < 1e-6 else ' %s ' % v


def readings_ko(t, out_limit=8):
    ms = list(RX_MULT_KO.finditer(t))
    clusters = sorted(set(m.group(0) for m in ms))
    if not ms:
        return []
    if len(clusters) > out_limit:
        pieces, end_pos = [], 0
        for m in ms:
            pieces += [t[end_pos:m.start()], _value_ko(m)]
            end_pos = m.end()
        return [numbers(''.join(pieces + [t[end_pos:]]))]
    out = []
    for bitmask in range(1, 2 ** len(clusters)):
        step_on = set(g for i, g in enumerate(clusters) if bitmask >> i & 1)
        pieces, end_pos = [], 0
        for m in ms:
            if m.group(0) in step_on:
                pieces.append(t[end_pos:m.start()])
                pieces.append(_value_ko(m))
                end_pos = m.end()
        pieces.append(t[end_pos:])
        out.append(numbers(''.join(pieces)))
    return out


RX_COMPOSTO_KO = re.compile(r'(\d+)\s*억((?:\s*\d+\s*[천백십만])+)')
RX_DECIMAL_VIRGULA = re.compile(r'(?<![\d,])(\d+),(\d{1,2})(?![\d,])')
RX_PART_KO = re.compile(r'(\d+)\s*([천백십만])')
VALUE_PART_KO = {'mentions': {'천': 10 ** 7, '백': 10 ** 6, '십': 10 ** 5, '만': 10 ** 4},
                 'literal': {'천': 1000, '백': 100, '십': 10, '만': 10000}}


def compound_readings_ko(t, out_limit=4):
    ms = list(RX_COMPOSTO_KO.finditer(t))
    if not ms or len(ms) > out_limit:
        return []
    out = []
    for method in ('mentions', 'literal'):
        pieces, end_pos = [], 0
        for m in ms:
            v = int(m.group(1)) * 10 ** 8
            for p in RX_PART_KO.finditer(m.group(2)):
                v += int(p.group(1)) * VALUE_PART_KO[method][p.group(2)]
            pieces += [t[end_pos:m.start()], ' %d ' % v]
            end_pos = m.end()
        pieces.append(t[end_pos:])
        s = ''.join(pieces)
        out.append(numbers(s))
        out.extend(readings_ko(s))
    return out


RX_RANGE_MULT_KO = re.compile(r'(\d+(?:\.\d+)?)(\s*~\s*)(\d+(?:\.\d+)?)([천백]?[만억]|[천백])')


RX_MAN_REST_KO = re.compile(r'(\d+)만\s*(\d{1,4})(?![\d.천백억])(?!만(?!큼))')
RX_MAN_CHEON_KO = re.compile(r'(\d+)만\s*(\d)천(?![\d.]|만(?!큼))')


def texts_ko(t):
    out = [t]
    if RX_DECIMAL_VIRGULA.search(t):
        out.append(RX_DECIMAL_VIRGULA.sub(r'\1.\2', t))
    if RX_RANGE_MULT_KO.search(t):
        out += [RX_RANGE_MULT_KO.sub(r'\1\4\2\3\4', x) for x in list(out)]
    if RX_MAN_REST_KO.search(t) or RX_MAN_CHEON_KO.search(t):
        def whole(x):
            x = RX_MAN_CHEON_KO.sub(lambda m: ' %d ' % (int(m.group(1)) * 10000 + int(m.group(2)) * 1000), x)
            return RX_MAN_REST_KO.sub(lambda m: ' %d ' % (int(m.group(1)) * 10000 + int(m.group(2))), x)
        out += [whole(x) for x in list(out)]
    return out


RX_LOOSE_QUOTE = re.compile(r'(?<!\\)"')
RX_SEP_LEVEL = re.compile(r',(?=\|[cC][0-9a-fA-F]{8})')
RX_OPEN_COLOR = re.compile(r'\|[cC][0-9a-fA-F]{8}')
RX_LEVEL_BETWEEN_QUOTES = re.compile(r'(?:^|,)"')


def list_with_quotes(t):
    return bool(RX_LEVEL_BETWEEN_QUOTES.search(t))


def level_commas(s, quoted):
    if not quoted:
        return [i for i, c in enumerate(s) if c == ',']
    pos, inside = [], False
    for i, c in enumerate(s):
        if c == '"' and (i == 0 or s[i - 1] != '\\'):
            inside = not inside
        elif c == ',' and not inside:
            pos.append(i)
    return pos


def levels_of(t, quoted):
    cuts = level_commas(t, quoted)
    return [t[a + 1:b] for a, b in zip([-1] + cuts, cuts + [len(t)])]


def fix_levels(item, en):
    n = item.get('level_list')
    quoted = list_with_quotes(item['t'])
    if n and quoted:
        n = len(level_commas(item['t'], True)) + 1
    if not n or len(level_commas(en, quoted)) == n - 1:
        return en
    zh = levels_of(item['t'], quoted)
    if len(zh) != n:
        return en
    if quoted:
        if all(p.startswith('"') for p in zh[1:]):
            virg = level_commas(en, True)
            cuts = [i for i in virg if en[i + 1:i + 2] == '"']
            if len(cuts) == n - 1:
                swap = set(virg) - set(cuts)
                return ''.join(';' if i in swap else ch for i, ch in enumerate(en))
            pieces = en.split('","')
            if len(pieces) == n and en.count('"') == 2 * (n - 1):
                return ','.join('"%s"' % p if z.startswith('"') else p.replace(',', ';') for p, z in zip(pieces, zh))
            if '"' not in en:
                cuts = [i for i, c in enumerate(en) if c == ',' and en[:i].rstrip().endswith('.')]
                if len(cuts) == n - 1:
                    pieces = [en[a + 1:b] for a, b in zip([-1] + cuts, cuts + [len(en)])]
                    if all(_same_numbers(z, p) for z, p in zip(zh, pieces)):
                        return ','.join('"%s"' % p if z.startswith('"') else p.replace(',', ';')
                                        for p, z in zip(pieces, zh))
        return fix_levels_by_numbers(item, en)
    if not all(RX_OPEN_COLOR.match(p) for p in zh[1:]):
        return fix_levels_by_point(zh, en, fix_levels_by_numbers(item, en))
    pieces = RX_SEP_LEVEL.split(en)
    if len(pieces) != n:
        return fix_levels_by_point(zh, en, fix_levels_by_numbers(item, en))
    return ','.join(p.replace(',', ';') for p in pieces)


def fix_levels_by_point(zh, en, done):
    if done != en or not all(z.rstrip().endswith('.') for z in zh[:-1]):
        return done
    virg = [i for i, c in enumerate(en) if c == ',']
    cuts = [i for i in virg if en[:i].rstrip().endswith('.')]
    if len(cuts) != len(zh) - 1:
        return done
    swap = set(virg) - set(cuts)
    return ''.join(';' if i in swap else ch for i, ch in enumerate(en))


def _same_numbers(a, b):
    ca, field_bytes = collections.Counter(numbers(a)), collections.Counter(numbers(b, origin=False))
    return set((ca - field_bytes) + (field_bytes - ca)) <= {'1'}


def fix_levels_by_numbers(item, en):
    n = item.get('level_list')
    quoted = list_with_quotes(item['t'])
    zh = levels_of(item['t'], quoted)
    if n and quoted:
        n = len(zh)
    virg = level_commas(en, quoted)
    if not n or len(zh) != n or len(virg) < n - 1 or len(virg) > 400:
        return en
    tgt = zh
    sols = []
    steps = [0]

    def lookup(k, begin, cuts):
        steps[0] += 1
        if len(sols) > 8 or steps[0] > 50000:
            return
        if k == n - 1:
            if _same_numbers(tgt[k], en[begin:]):
                sols.append(list(cuts))
            return
        for c in virg:
            if c < begin:
                continue
            seg = en[begin:c]
            if _same_numbers(tgt[k], seg):
                cuts.append(c)
                lookup(k + 1, c + 1, cuts)
                cuts.pop()
            elif collections.Counter(numbers(seg, origin=False)) - collections.Counter(numbers(tgt[k])) - \
                    collections.Counter({'1': 99}):
                break

    lookup(0, 0, [])
    if steps[0] > 50000:
        return en
    if len(sols) > 1:
        def ok_color(c, z):
            mz = RX_OPEN_COLOR.match(z)
            if not mz:
                return True
            me = RX_OPEN_COLOR.match(en[c + 1:])
            return bool(me) and me.group(0).lower() == mz.group(0).lower()
        sols = [s for s in sols if all(ok_color(c, z) for c, z in zip(s, zh[1:]))]
    if len(sols) != 1:
        return en
    cuts = set(sols[0])
    swap = set(virg) - cuts
    return ''.join(';' if i in swap else ch for i, ch in enumerate(en))


def fix_simbolos(orig, en):
    missing_seta = orig.count('→') - en.count('→')
    if missing_seta > 0 and en.count('->') >= missing_seta and '->' not in orig:
        en = en.replace('->', '→', missing_seta)
    order = [c for c in orig if c in '※§']
    existing = [c for c in en if c in '※§']
    extra = en.count('#') - orig.count('#')
    if order and not existing and extra == len(order) and '#' not in orig:
        it = iter(order)
        en = ''.join(next(it) if c == '#' else c for c in en)
    return en


def fixable(item, entry, en):
    done = []
    if not isinstance(en, str):
        return en, done
    if any(e.startswith('color codes') for e in tv.check(entry, en)):
        cc = tg.copy_codes(item['t'], en)
        if cc is not None and not any(e.startswith('color codes') for e in tv.check(entry, cc)):
            en = cc
            done.append('codes')
        elif tg.e_gradient(item['t']):
            en = tg.recolore(item['t'], en)
            done.append('gradient')
    if '"' not in entry['text'] and RX_LOOSE_QUOTE.search(en):
        en = RX_LOOSE_QUOTE.sub("'", en)
        done.append('quoted')
    if '\n' not in entry['text'] and '\r' not in entry['text'] and ('\n' in en or '\r' in en):
        en = re.sub(r'\s*[\r\n]+\s*', ' ', en)
        done.append('quebra crua')
    new = fix_simbolos(entry['text'], en)
    if new != en:
        en = new
        done.append('symbols')
    new = fix_levels(item, en)
    if new != en:
        en = new
        done.append('level_list')
    from doctor.translation.tr_commands import e_command
    if e_command(entry):
        from doctor.translation.tr_commands import canonico
        new = canonico(en, entry['text'])
        if new != en:
            en = new
            done.append('statement')
    return en, done


RX_THOUSANDS = re.compile(r'(?<![\d.,])\d{1,3}(?:,\d{3})+(?!\d|,\d|\.\d)')


def without_thousands(t):
    if ',' not in t:
        return t
    return ''.join(p if RX_COLOR.fullmatch(p) else RX_THOUSANDS.sub(lambda m: m.group(0).replace(',', ''), p)
                   for p in RX_COLOR_PARTS.split(t))


RX_COLOR_PARTS = re.compile('(' + RX_COLOR.pattern + ')')


def errors_of(item, entry, en):
    errs = tv.check(entry, en)
    if entry['kind'] == 'command' and not entry['text'].startswith('-'):
        errs = [e for e in errs if not e.startswith(('the command is not there', 'espaco final'))]
    if isinstance(en, str) and len(en) <= 3.5 * len(entry['text']) + 40:
        errs = [e for e in errs if not e.startswith('muito longo')]
    if isinstance(en, str):
        en_numbers = en if item.get('level_list') else without_thousands(en)
        if tg.e_gradient(item['t']):
            zh_n, en_n = (
                numbers(without_gradient_color(item['t'])),
                numbers(without_gradient_color(en_numbers), origin=False),
            )
        else:
            zh_n, en_n = (
                numbers(item['t'] if item.get('level_list') else without_thousands(item['t'])),
                numbers(en_numbers, origin=False),
            )
        a, b = collections.Counter(zh_n), collections.Counter(en_n)
        if set((a - b) + (b - a)) <= {'1'}:
            zh_n = en_n
        elif RX_MULT_KO.search(item['t']) or RX_DECIMAL_VIRGULA.search(item['t']) or \
                RX_MULT_VI.search(RX_COLOR.sub(' ', item['t'])) or RX_NUMERAL_ZH.search(item['t']):
            text_ko = without_gradient_color(item['t']) if tg.e_gradient(item['t']) else \
                RX_COLOR.sub(' ', item['t'] if item.get('level_list') else without_thousands(item['t']))
            for tk in texts_ko(text_ko):
                achou = False
                for listing in [numbers(tk)] + readings_ko(tk) + compound_readings_ko(tk) + vi_readings(tk) + \
                        zh_readings(tk, en_n):
                    ko = collections.Counter(listing)
                    if set((ko - b) + (b - ko)) <= {'1'}:
                        achou = True
                        break
                if achou:
                    zh_n = en_n
                    break
            if zh_n != en_n and _vi_levels_match(item['t'], en):
                zh_n = en_n
        if zh_n != en_n:
            errs.append('numbers differ (%s -> %s)' % (' '.join(numbers(item['t']))[:40],
                                                       ' '.join(numbers(en, origin=False))[:40]))
        if item.get('level_list'):
            quoted = list_with_quotes(item['t'])
            expected_len = len(level_commas(item['t'], True)) if quoted else item['level_list'] - 1
            finding = len(level_commas(en, quoted))
            if finding != expected_len:
                errs.append('niveis: %d virgulas, esperado %d' % (finding, expected_len))
            elif quoted and en.count('"') % 2 != item['t'].count('"') % 2:
                errs.append('niveis: %d aspas, esperado %d' % (en.count('"'), item['t'].count('"')))
    return errs
