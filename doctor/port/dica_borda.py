# Adds the map edge-aware tooltip flip after the tooltip builders whose helpers show the tooltip without calling it.
import re


RX_FUNCTION = re.compile(
    r'(?m)^function[ \t]+(\w+)[ \t]+takes[ \t]+([^\r\n]*?)[ \t]+returns[ \t]+(\w+)[ \t]*\r?\n'
    r'(.*?)^endfunction[^\r\n]*', re.S)
RX_CALLS = re.compile(r'(?m)^[ \t]*call[ \t]+([A-Za-z_]\w*)[ \t]*\(')
RX_LINHA_CHAMA = re.compile(r'^([ \t]*)call[ \t]+([A-Za-z_]\w*)[ \t]*\(([^\r\n]*)\r?\n?$')


def _limpa(f):
    m = re.search(r'DzFrameClearAllPoints[ \t]*\([ \t]*\(?[ \t]*([A-Za-z_]\w*)[ \t]*\)?[ \t]*\)', f[3])
    if not m:
        return None
    return m.group(1)


def _setpoints(f, x):
    return len(re.findall(
        r'DzFrameSetPoint[ \t]*\([ \t]*\(?[ \t]*%s[ \t]*\)?[ \t]*,' % re.escape(x), f[3]))


def _mostra(f, x):
    return bool(re.search(
        r'DzFrameShow[ \t]*\([ \t]*\(?[ \t]*%s[ \t]*\)?[ \t]*,[ \t]*\(?[ \t]*true[ \t]*\)?[ \t]*\)'
        % re.escape(x), f[3]))


def _chama_direto(f, tgt):
    return bool(re.search(r'(?m)^[ \t]*call[ \t]+%s[ \t]*\(' % re.escape(tgt), f[3]))


def _functions(body_text):
    fs = []
    for m in RX_FUNCTION.finditer(body_text):
        fs.append((m.group(1), m.group(2).strip(), m.group(3), m.group(4), m.group(0), m.start(), m.end()))
    return fs


def applies(body_text):
    fs = _functions(body_text)
    if not fs:
        return body_text, None
    by_name = dict((f[0], f) for f in fs)
    inversores = []
    for f in fs:
        fname, params, ret, _body, _txt, _i, _j = f
        if params != 'nothing' or ret != 'nothing':
            continue
        x = _limpa(f)
        if not x or _setpoints(f, x) < 3 or 'local boolean' not in f[3]:
            continue
        inversores.append((fname, x))

    pairs = {}
    for inv, x in inversores:
        for f in fs:
            fname = f[0]
            if fname == inv or not _chama_direto(f, inv):
                continue
            g = re.search(r'\b%s[ \t]*==[ \t]*(0|null)\b' % re.escape(x), f[3])
            if not g:
                continue
            for b in sorted(set(RX_CALLS.findall(f[3]))):
                if b == inv or b not in by_name:
                    continue
                fb = by_name[b]
                if _mostra(fb, x) and _setpoints(fb, x) >= 1:
                    pairs[(b, x)] = (inv, g.group(1))
    if not pairs:
        return body_text, None

    targets = []
    for (construtor, x), (inv, zero) in sorted(pairs.items()):
        rx_limpa = re.compile(
            r'DzFrameClearAllPoints[ \t]*\([ \t]*\(?[ \t]*%s[ \t]*\)?[ \t]*\)' % re.escape(x))
        for f in fs:
            fname, _params, ret, body, _txt, _i, _j = f
            if fname in (construtor, inv) or ret != 'nothing':
                continue
            if not _chama_direto(f, construtor) or _chama_direto(f, inv) or rx_limpa.search(body):
                continue
            hash_key = (fname, construtor, x, inv, zero)
            if hash_key not in targets:
                targets.append(hash_key)
    if not targets:
        return body_text, None

    by_function = {}
    for fname, construtor, x, inv, zero in targets:
        by_function.setdefault(fname, []).append((construtor, x, inv, zero))

    modified = []
    for fname, insertions in sorted(by_function.items()):
        f = by_name[fname]
        line_list = f[3].splitlines(True)
        nl = '\r\n' if '\r\n' in f[3] else '\n'
        new_one = []
        changed = False
        for txt_ln in line_list:
            new_one.append(txt_ln)
            m = RX_LINHA_CHAMA.match(txt_ln)
            if not m or txt_ln.lstrip().startswith('//'):
                continue
            for construtor, x, inv, zero in insertions:
                if m.group(2) != construtor:
                    continue
                evidence = m.group(1)
                if not txt_ln.endswith(('\n', '\r')):
                    new_one.append(nl)
                new_one.append('%sif %s != %s then%s' % (evidence, x, zero, nl))
                new_one.append('%scall %s()%s' % (evidence, inv, nl))
                new_one.append('%sendif%s' % (evidence, nl))
                changed = True
        if not changed:
            continue
        novo_corpo = ''.join(new_one)
        begin = body_text.find(f[3], f[5], f[6])
        if begin < 0:
            continue
        new_text = body_text[f[5]:begin] + novo_corpo + body_text[begin + len(f[3]):f[6]]
        modified.append((f[5], f[6], new_text, fname))

    if not modified:
        return body_text, None
    output = []
    pos = 0
    for i, j, new, _name in sorted(modified):
        output.append(body_text[pos:i])
        output.append(new)
        pos = j
    output.append(body_text[pos:])
    info = {
        'functions': [n for _i, _j, _t, n in sorted(modified)],
        'replacements': len(modified),
        'reversoes': [{'construtor': c, 'dica': x, 'inversor': inv} for c, x in sorted(pairs)
                      for inv, _z in (pairs[(c, x)],)],
    }
    return ''.join(output), info
