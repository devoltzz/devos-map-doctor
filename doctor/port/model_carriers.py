# Gives every model a map script sets on a unit its own unit type, so Warcraft III 3.0 can show it.
import io
import os

from doctor.port import fast_rx as re
from doctor.data import slk_cols as C
from doctor.port import morph_chaos

AQUI = os.path.dirname(os.path.abspath(__file__))

RX_SET_MODEL = re.compile(r'\bDzSetUnitModel\s*\(')
RX_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')
ID_COLUMNS = {'unitdata.slk': 'unitID', 'unitui.slk': 'unitUIID', 'unitbalance.slk': 'unitBalanceID',
              'unitweapons.slk': 'unitWeapID', 'unitabilities.slk': 'unitAbilID'}
OVERRIDES = {'unitui.slk': {'modelScale': '1', 'scale': '1', 'red': '255', 'green': '255', 'blue': '255'},
             'unitabilities.slk': {'abilList': '"_"', 'heroAbilList': '"_"'}}
PREFIX = 'z'
DIGITS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
RX_CARRIER_B = re.compile(rb'(?=(' + PREFIX.encode('ascii') + rb'[0-9A-Z]{3}))')
OBJECT_EXTS = ('.w3u', '.w3t', '.w3a', '.w3b', '.w3d', '.w3h', '.w3q')


def _unescape(s):
    return re.sub(r'\\(.)', r'\1', s)


def key(path):
    p = path.replace('/', '\\').lower()
    return p[:-4] if p[-4:] in ('.mdl', '.mdx') else p


RX_DYN_MODEL = re.compile(r'^"((?:[^"\\]|\\.)+)"\s*\+\s*I2S\s*\(([^"]+)\)\s*\+\s*"((?:[^"\\]|\\.)*\.md[xl])"$', re.I)


def _balanced_parens(text):
    depth = 0
    for ch in text:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def dynamic_script_models(body_text, extract):
    if not extract or not os.path.isdir(extract):
        return []
    patterns = []
    for m in RX_SET_MODEL.finditer(body_text):
        end = morph_chaos.on_close(body_text, m.end())
        if end < 0:
            continue
        args = morph_chaos.arguments(body_text[m.end():end])
        if len(args) != 2:
            continue
        dm = RX_DYN_MODEL.fullmatch(args[1].strip())
        if not dm or not _balanced_parens(dm.group(2)):
            continue
        prefix = _unescape(dm.group(1)).replace('/', '\\')
        suffix = _unescape(dm.group(3)).replace('/', '\\')
        if prefix and suffix:
            patterns.append(re.compile(r'^' + re.escape(prefix) + r'(\d+)' + re.escape(suffix) + r'$', re.I))
    if not patterns:
        return []
    found = []
    for root, _dirs, files in os.walk(extract):
        for fn in files:
            low = fn.lower()
            if not (low.endswith('.mdx') or low.endswith('.mdl')):
                continue
            rel = os.path.relpath(os.path.join(root, fn), extract).replace('/', '\\')
            for i, pat in enumerate(patterns):
                pm = pat.match(rel)
                if pm:
                    found.append((i, int(pm.group(1)), rel.lower(), rel))
                    break
    found.sort()
    return list(dict.fromkeys(item[3] for item in found))


def script_models(body_text):
    out = []
    for m in RX_SET_MODEL.finditer(body_text):
        end = morph_chaos.on_close(body_text, m.end())
        if end < 0:
            continue
        args = morph_chaos.arguments(body_text[m.end():end])
        if len(args) != 2:
            continue
        lit = RX_LITERAL.fullmatch(args[1].strip())
        if lit:
            p = _unescape(lit.group(1))
            if p.strip():
                out.append(p)
    return list(dict.fromkeys(out))


RX_LUA_MODEL = re.compile(r'''(?m)^\s*model\s*=\s*(?:\[(=*)\[([^\]\r\n]+)\]\1\]|'([^'\r\n]+)'|"([^"\r\n]+)")''')
RX_LUA_ID = re.compile(r'''(?m)^\s*id\s*=\s*['"][A-Za-z0-9]{4}['"]''')


def lua_unit_models(texts, window=20):
    out = []
    for t in texts:
        if not t or 'model' not in t:
            continue
        lines = t.split('\n')
        ids = [i for i, l in enumerate(lines) if RX_LUA_ID.match(l)]
        if not ids:
            continue
        for i, l in enumerate(lines):
            m = RX_LUA_MODEL.match(l)
            if not m or not any(abs(i - j) <= window for j in ids):
                continue
            p = (m.group(2) or m.group(3) or m.group(4) or '').strip()
            if p and p.lower().endswith(('.mdx', '.mdl')):
                out.append(p.replace('\\\\', '\\'))
    return list(dict.fromkeys(out))


def hero_unit_models(units, ids_citados=None):
    if not units or not os.path.isdir(units):
        return []
    ui = _tables(units).get('unitui.slk')
    if not ui:
        return []
    _path, _lines, _crlf, col, x_id, ids, cells = ui
    x_file = next((x for x, n in col.items() if n.lower() == 'file'), None)
    if x_id is None or x_file is None:
        return []
    out = []
    for uid, y in ids.items():
        if not uid[:1].isupper() or len(uid) != 4 or (ids_citados is not None and uid not in ids_citados):
            continue
        v = dict(cells.get(y, [])).get(x_file)
        v = (v or '').strip().strip('"').replace('\\\\', '\\')
        if v and v != '-' and v != '_':
            out.append(v if v.lower().endswith(('.mdx', '.mdl')) else v + '.mdl')
    return list(dict.fromkeys(out))


def _files(units):
    return dict((f.lower(), os.path.join(units, f)) for f in os.listdir(units) if f.lower() in ID_COLUMNS)


def _rows(line_list, id_column):
    col, _ = C.slk_columns(line_list)
    x_id = next((x for x, n in col.items() if n.lower() == id_column.lower()), None)
    if x_id is None:
        return col, None, {}, {}
    ids, cells = {}, {}
    for _i, x, y, k in C.slk_cells(line_list):
        if y is None or y < 2 or k is None:
            continue
        cells.setdefault(y, []).append((x, k))
        if x == x_id:
            ids[k.strip('"')] = y
    return col, x_id, ids, cells


def taken_ids(units, body_text, extract=None):
    out = set()
    blobs = [body_text.encode('utf-8', 'surrogateescape')]
    folders = [units] + ([extract, os.path.join(extract, 'Units'), os.path.join(extract, 'units')] if extract else [])
    for d in dict.fromkeys(os.path.normcase(os.path.abspath(x)) for x in folders):
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            low = f.lower()
            if low.endswith(('.slk', '.txt')) or (low.startswith('war3map') and low.endswith(OBJECT_EXTS)):
                blobs.append(open(os.path.join(d, f), 'rb').read())
    for b in blobs:
        out.update(m.decode('latin-1') for m in RX_CARRIER_B.findall(b))
    return out


def _new_ids(n, taken):
    out = []
    if n <= 0:
        return out
    for a in DIGITS:
        for b in DIGITS:
            for c in DIGITS:
                cand = PREFIX + a + b + c
                if cand not in taken:
                    out.append(cand)
                if len(out) == n:
                    return out
    raise ValueError('no free unit id for the model carriers')


def template_unit(tables):
    with_id = [t for t in tables.values() if t[4] is not None]
    if not with_id:
        return None
    common = set(with_id[0][5])
    for t in with_id[1:]:
        common &= set(t[5])
    cols = [(t, dict((n.lower(), x) for x, n in t[3].items())) for t in with_id]

    def field(u, name):
        for t, c in cols:
            x = c.get(name.lower())
            if x is not None:
                return next((k.strip('"') for x2, k in t[6].get(t[5][u], []) if x2 == x), '')
        return ''
    plain = [u for u in sorted(common) if u[:1].islower() and not u.startswith(PREFIX)
             and field(u, 'isbldg') in ('', '0') and field(u, 'buildingShadow') in ('', '_')
             and field(u, 'uberSplat') in ('', '_')]
    return next((u for u in plain if field(u, 'movetp') == 'foot'), None) or next(iter(plain), None)


def add(units, body_text, extract=None, write=True, extra_models=(), skin_txt=False):
    info = {'carriers': [], 'models': 0, 'template': None}
    files = _files(units)
    if 'unitui.slk' not in files or 'unitdata.slk' not in files:
        return info
    models = list(dict.fromkeys(script_models(body_text) + dynamic_script_models(body_text, extract)
                                + list(extra_models or ())))
    info['models'] = len(models)
    if not models:
        return info
    tables = {}
    for name, path in files.items():
        line_list, crlf = C.read_data(path)
        tables[name] = (path, line_list, crlf) + _rows(line_list, ID_COLUMNS[name])
    ui = tables['unitui.slk']
    col_ui = dict((n.lower(), x) for x, n in ui[3].items())
    skin_path = None
    if 'file' not in col_ui and skin_txt:
        skin_path = next((os.path.join(units, f) for f in os.listdir(units) if f.lower() == 'unitskin.txt'), None)
    if ('file' not in col_ui and skin_path is None) or ui[4] is None:
        return info
    template = template_unit(tables)
    if template is None:
        return info
    info['template'] = template
    taken = taken_ids(units, body_text, extract)
    for t in tables.values():
        taken |= set(t[5])
    seen, wanted = set(), []
    for p in models:
        k = key(p)
        if k not in seen:
            seen.add(k)
            wanted.append(p)
    pairs = list(zip(_new_ids(len(wanted), taken), wanted))
    info['carriers'] = pairs
    if not write:
        return info
    for name, (path, line_list, crlf, col, x_id, row_ids, cells) in tables.items():
        if x_id is None:
            continue
        by_name = dict((n.lower(), x) for x, n in col.items())
        over = dict((by_name[c.lower()], v) for c, v in OVERRIDES.get(name, {}).items() if c.lower() in by_name)
        bi = [i for i, line in enumerate(line_list) if line.startswith('B;')]
        if len(bi) != 1:
            raise ValueError('%s with %d B records (normalize it first)' % (name, len(bi)))
        mx = int(re.search(r'X(\d+)', line_list[bi[0]]).group(1))
        my = max(int(re.search(r'Y(\d+)', line_list[bi[0]]).group(1)), max(cells) if cells else 1)
        end_pos = max(i for i, line in enumerate(line_list) if line.strip() == 'E')
        template_cells = dict(cells.get(row_ids[template], []))
        extra = []
        y = my
        for new_id, model in pairs:
            y += 1
            row = dict(template_cells)
            row[x_id] = '"%s"' % new_id
            row.update(over)
            if name == 'unitui.slk' and 'file' in col_ui:
                row[col_ui['file']] = '"%s"' % model
            for x in sorted(row):
                extra.append('C;X%d;Y%d;K%s' % (x, y, row[x]))
        line_list = line_list[:end_pos] + extra + line_list[end_pos:]
        line_list[bi[0]] = 'B;X%d;Y%d;D0' % (mx, y)
        io.open(path, 'wb').write(C.join_lines(line_list, crlf))
    if skin_path is not None:
        _skin_sections(skin_path, template, pairs)
    return info


def _skin_sections(path, template, pairs):
    raw = io.open(path, 'rb').read()
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(eol)
    head = ('[%s]' % template).encode('latin-1').lower()
    body, inside = [], False
    for ln in lines:
        if ln.strip().startswith(b'['):
            if inside:
                break
            inside = ln.strip().lower() == head
            continue
        if inside and ln.strip() and not ln.lower().startswith(b'file='):
            body.append(ln)
    out = raw if raw.endswith(eol) or not raw else raw + eol
    for new_id, model in pairs:
        out += ('[%s]' % new_id).encode('latin-1') + eol
        out += b''.join(x + eol for x in body)
        out += b'file=' + model.encode('utf-8') + eol
    io.open(path, 'wb').write(out)


W3U_BASE = 'hfoo'
RX_W3U_CARRIER = re.compile(r'^' + PREFIX + r'[0-9A-Z]{3}$')


def add_w3u(dest, w3u_src, body_text, extract=None, extra_models=(), write=True):
    from doctor.data import objects
    info = {'carriers': [], 'models': 0, 'template': None}
    if not w3u_src or not os.path.isfile(w3u_src):
        return info
    models = list(dict.fromkeys(script_models(body_text) + dynamic_script_models(body_text, extract)
                                + list(extra_models or ())))
    info['models'] = len(models)
    if not models:
        return info
    ver, objs, _ = objects.read_objects(w3u_src, with_levels=False, with_end=True)
    taken = taken_ids(dest, body_text, extract)
    taken |= set(o[2] for o in objs) | set(o[1] for o in objs)
    seen, wanted = set(), []
    for p in models:
        k = key(p)
        if k not in seen:
            seen.add(k)
            wanted.append(p)
    pairs = list(zip(_new_ids(len(wanted), taken), wanted))
    info['carriers'] = pairs
    info['template'] = W3U_BASE
    if not write:
        return info
    novos = []
    for cid, model in pairs:
        mods = [('umdl', 3, 0, 0, model.encode('utf-8'), b'\0\0\0\0')]
        if ver >= 3:
            m = objects.Mods(mods)
            m.conjuntos = [(0, 1)]
            mods = m
        novos.append((1, W3U_BASE, cid, mods))
    data = objects.write_objects_bytes(ver, list(objs) + novos, False)
    if not os.path.isdir(dest):
        os.makedirs(dest)
    io.open(os.path.join(dest, 'war3map.w3u'), 'wb').write(data)
    return info


def w3u_carriers(path):
    from doctor.data import objects
    out = {}
    if not path or not os.path.isfile(path):
        return out
    _ver, objs, _ = objects.read_objects(path, with_levels=False)
    for tabela, orig, novo, mods in objs:
        if tabela != 1 or orig != W3U_BASE or not RX_W3U_CARRIER.match(novo):
            continue
        for m in mods:
            if m[0] == 'umdl':
                v = m[4]
                out[novo] = v.decode('utf-8', 'replace') if isinstance(v, bytes) else str(v)
    return out


EFFECT_CARRIER = 'eLqP'
EFFECT_CARRIER_MODEL = 'KK_Portador.mdl'
EFFECT_CARRIER_MDX = os.path.join(AQUI, 'compat', 'kk_portador.mdx')
EFFECT_CARRIER_FIELDS = {
    'unitui.slk': {
        'file': '"%s"' % EFFECT_CARRIER_MODEL,
        'unitShadow': '"_"',
        'shadowOnWater': '0',
        'hideOnMinimap': '1',
        'modelScale': '1',
        'scale': '1',
        'red': '255',
        'green': '255',
        'blue': '255',
        'uberSplat': '"_"',
        'buildingShadow': '"_"',
        'portrait': '"_"',
    },
    'unitdata.slk': {
        'movetp': '"fly"',
        'moveHeight': '0',
        'moveFloor': '0',
        'collision': '0',
        'pathTex': '"_"',
        'targType': '"_"',
        'death': '0',
        'canFlee': '0',
        'canSleep': '0',
        'points': '0',
        'fused': '0',
        'prio': '0',
        'cargoSize': '0',
        'fmade': '0',
        'fmade1': '0',
        'fused1': '0',
    },
    'unitbalance.slk': {
        'isbldg': '0',
        'sight': '0',
        'nsight': '0',
        'goldcost': '0',
        'lumbercost': '0',
        'bountydice': '0',
        'bountybase': '0',
        'bountysides': '0',
        'HP': '1000',
        'regenHP': '0',
        'mana0': '0',
        'regenMana': '0',
        'def': '0',
        'upgrades': '"_"',
        'Builds': '"_"',
        'Sellunits': '"_"',
        'Sellitems': '"_"',
        'Trains': '"_"',
        'Upgrade': '"_"',
    },
    'unitabilities.slk': {'abilList': '"Aloc,Avul"', 'heroAbilList': '"_"', 'auto': '"_"'},
    'unitweapons.slk': {'weapsOn': '0', 'targs1': '"_"', 'targs2': '"_"'},
}


def _tables(units):
    tables = {}
    for name, path in _files(units).items():
        line_list, crlf = C.read_data(path)
        tables[name] = (path, line_list, crlf) + _rows(line_list, ID_COLUMNS[name])
    return tables


def effect_carrier_check(units, body_text, extract=None):
    files = _files(units)
    if 'unitui.slk' not in files or 'unitdata.slk' not in files:
        return 'the map has no UnitUI.slk/UnitData.slk'
    if not os.path.isfile(EFFECT_CARRIER_MDX):
        return 'the carrier model is missing (%s)' % EFFECT_CARRIER_MDX
    tables = _tables(units)
    for t in tables.values():
        if EFFECT_CARRIER in t[5]:
            return 'the map already has a unit %s' % EFFECT_CARRIER
    if re.search(r"'%s'" % EFFECT_CARRIER, body_text or ''):
        return 'the script already uses the id %s' % EFFECT_CARRIER
    if template_unit(tables) is None:
        return 'no plain unit to copy'
    return None


def add_effect_carrier(units, body_text, extract=None):
    if effect_carrier_check(units, body_text, extract) is not None:
        return None
    tables = _tables(units)
    template = template_unit(tables)
    for name, (path, line_list, crlf, col, x_id, row_ids, cells) in tables.items():
        if x_id is None or template not in row_ids:
            continue
        by_name = dict((n.lower(), x) for x, n in col.items())
        over = dict((by_name[c.lower()], v) for c, v in EFFECT_CARRIER_FIELDS.get(name, {}).items()
                    if c.lower() in by_name)
        bi = [i for i, line in enumerate(line_list) if line.startswith('B;')]
        if len(bi) != 1:
            raise ValueError('%s with %d B records (normalize it first)' % (name, len(bi)))
        mx = int(re.search(r'X(\d+)', line_list[bi[0]]).group(1))
        y = max(int(re.search(r'Y(\d+)', line_list[bi[0]]).group(1)), max(cells) if cells else 1) + 1
        end_pos = max(i for i, line in enumerate(line_list) if line.strip() == 'E')
        row = dict(cells.get(row_ids[template], []))
        row[x_id] = '"%s"' % EFFECT_CARRIER
        row.update(over)
        extra = ['C;X%d;Y%d;K%s' % (x, y, row[x]) for x in sorted(row)]
        line_list = line_list[:end_pos] + extra + line_list[end_pos:]
        line_list[bi[0]] = 'B;X%d;Y%d;D0' % (mx, y)
        io.open(path, 'wb').write(C.join_lines(line_list, crlf))
    return EFFECT_CARRIER

