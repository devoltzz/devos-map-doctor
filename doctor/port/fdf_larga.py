# Rewrites the X of the FDF templates of the 0..0.8 wide layout for the fixed 16:9 block and compacts the bottom HUD around the native minimap.
import os
import re


ESCALA = 4.0 / 3.0
MINI_LARGURA = 0.139375
MINI_X = 0.009
MINI_GAP = 0.006
FUNDO_Y = -0.4

PONTOS = {
    'TOPLEFT': 0, 'TOP': 1, 'TOPRIGHT': 2, 'LEFT': 3, 'CENTER': 4, 'RIGHT': 5,
    'BOTTOMLEFT': 6, 'BOTTOM': 7, 'BOTTOMRIGHT': 8,
}
RX_FRAME = re.compile(r'\bFrame\s+"([^"]+)"\s+"([^"]+)"\s*\{')
RX_SETPOINT = re.compile(
    r'SetPoint\s+([A-Z]+)\s*,\s*"([^"]+)"\s*,\s*([A-Z]+)\s*,\s*([-+]?[0-9.]+(?:[eE][-+]?[0-9]+)?)'
    r'\s*,\s*([-+]?[0-9.]+(?:[eE][-+]?[0-9]+)?)')
RX_SP_LINHA = re.compile(
    r'(\bSetPoint\s+([A-Z]+)\s*,\s*"([^"]+)"\s*,\s*([A-Z]+)\s*,\s*)'
    r'([-+]?[0-9.]+(?:[eE][-+]?[0-9]+)?)(\s*,\s*[-+]?[0-9.]+(?:[eE][-+]?[0-9]+)?)')


def _without_comments(t):
    out = []
    i, n = 0, len(t)
    while i < n:
        c = t[i]
        if c == '"':
            j = i + 1
            while j < n and t[j] != '"':
                if t[j] == '\\':
                    j += 1
                j += 1
            out.append(t[i:min(n, j + 1)])
            i = j + 1
        elif t[i:i + 2] == '//':
            j = t.find('\n', i)
            i = n if j < 0 else j
        elif t[i:i + 2] == '/*':
            j = t.find('*/', i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def _fecha_chave(t, i):
    max_depth = 1
    n = len(t)
    while i < n:
        c = t[i]
        if c == '"':
            i += 1
            while i < n and t[i] != '"':
                if t[i] == '\\':
                    i += 1
                i += 1
        elif c == '{':
            max_depth += 1
        elif c == '}':
            max_depth -= 1
            if not max_depth:
                return i + 1
        i += 1
    return n


def _corpo_nivel0(body):
    out = []
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if c == '"':
            j = i + 1
            while j < n and body[j] != '"':
                if body[j] == '\\':
                    j += 1
                j += 1
            out.append(body[i:min(n, j + 1)])
            i = j + 1
            continue
        if c == '{':
            i = _fecha_chave(body, i + 1)
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def _le_fdf(body_text):
    t = _without_comments(body_text)
    frames = []
    pos = 0
    while True:
        m = RX_FRAME.search(t, pos)
        if not m:
            break
        end_pos = _fecha_chave(t, m.end())
        body = t[m.end():end_pos - 1]
        nivel0 = _corpo_nivel0(body)
        pts = []
        for sp in RX_SETPOINT.finditer(nivel0):
            p, details, rp, x, y = sp.groups()
            if p in PONTOS and rp in PONTOS:
                try:
                    pts.append((p, details, rp, float(x), float(y)))
                except ValueError:
                    pass
        frames.append({
            'kind': m.group(1), 'fname': m.group(2), 'pts': pts,
            'setall': bool(re.search(r'\bSetAllPoints\b', nivel0)),
            'active': bool(re.search(r'\bUseActiveContext\b', nivel0)),
        })
        pos = end_pos
    return frames


def _ancoras_e_templates(texts):
    frames = []
    for body_text in texts:
        frames.extend(_le_fdf(body_text))
    ancoras = set(q['fname'] for q in frames if q['setall'] and not q['active'] and not q['pts'])
    layout = {}
    used_entries = set()
    for q in frames:
        if len(q['pts']) != 1:
            continue
        pt, details, rp, x, y = q['pts'][0]
        if details not in ancoras:
            continue
        used_entries.add(details)
        if abs(x) > 1e-15:
            layout[q['fname']] = (pt, rp, x, y)
    return used_entries, layout


def _num_escalado(s, fewer=0.0):
    try:
        v = float(s) * ESCALA - fewer
    except ValueError:
        return s
    out = ('%.12f' % v).rstrip('0').rstrip('.')
    if out in ('', '-0'):
        out = '0'
    return out


def _fundo_e_desloc(textos_rel, ancoras, layout):
    name_list = set()
    minx = None
    for details, body_text in textos_rel:
        if 'ui_bhud' not in details.lower():
            continue
        for q in _le_fdf(body_text):
            if q['fname'] not in layout:
                continue
            _pt, _rp, x, y = layout[q['fname']]
            if y <= FUNDO_Y and x > 0.1:
                name_list.add(q['fname'])
                minx = x if minx is None else min(minx, x)
    if minx is None:
        return set(), 0.0
    vao = minx * ESCALA - (MINI_X * ESCALA + MINI_LARGURA) - MINI_GAP * ESCALA
    return name_list, max(0.0, vao / 2.0)


def collect(extract):
    if not extract or not os.path.isdir(extract):
        return {'layout': {}, 'ancoras': [], 'mini_dx': 0.0}
    textos_rel = []
    for base, _dirs, fs in os.walk(extract):
        for f in sorted(fs):
            if f.lower().endswith('.fdf'):
                p = os.path.join(base, f)
                try:
                    textos_rel.append((os.path.relpath(p, extract), open(p, 'rb').read().decode('latin-1')))
                except OSError:
                    pass
    used_entries, layout = _ancoras_e_templates([t for _r, t in textos_rel])
    _fundo, dx = _fundo_e_desloc(textos_rel, used_entries, layout)
    return {'layout': layout, 'ancoras': sorted(used_entries), 'mini_dx': dx}


def rewrite(extract, dados_dir=None):
    if not extract or not os.path.isdir(extract):
        return []
    file_set = []
    for base, _dirs, fs in os.walk(extract):
        for f in sorted(fs):
            if f.lower().endswith('.fdf'):
                p = os.path.join(base, f)
                file_set.append((os.path.relpath(p, extract), p))
    texts = []
    textos_rel = []
    for details, p in file_set:
        try:
            t = open(p, 'rb').read().decode('latin-1')
        except OSError:
            t = ''
        texts.append(t)
        textos_rel.append((details, t))
    ancoras, layout = _ancoras_e_templates(texts)
    if not layout:
        return []
    stack_depth, dx = _fundo_e_desloc(textos_rel, ancoras, layout)
    output = []
    for (details, p), body_text in zip(file_set, texts):
        if not any(('"%s"' % a) in body_text for a in ancoras):
            continue
        source = body_text
        if dados_dir:
            height = os.path.join(dados_dir, *[x for x in details.replace('\\', '/').split('/') if x])
            if os.path.isfile(height):
                try:
                    source = open(height, 'rb').read().decode('latin-1')
                except OSError:
                    source = body_text
        line_list = source.splitlines(True)
        changed = False
        frame_atual = ''

        def swap(m):
            nonlocal changed
            rel_frame = m.group(3)
            if rel_frame not in ancoras:
                return m.group(0)
            x = m.group(5)
            try:
                xf = float(x)
            except ValueError:
                return m.group(0)
            if abs(xf) <= 1e-15:
                return m.group(0)
            changed = True
            fewer = dx if frame_atual in stack_depth else 0.0
            return m.group(1) + _num_escalado(x, fewer) + m.group(6)

        new = []
        for txt_ln in line_list:
            if txt_ln.lstrip().startswith('//'):
                new.append(txt_ln)
                continue
            mfr = RX_FRAME.search(txt_ln)
            if mfr:
                frame_atual = mfr.group(2)
            new.append(RX_SP_LINHA.sub(swap, txt_ln))
        if changed:
            new_t = ''.join(new)
            output.append((details, new_t.encode('latin-1')))
    return output
