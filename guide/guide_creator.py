# Guide Creator: a first static pass over the open map (quests, items, recipes, heroes, difficulty, map pins).
# It only reads: every member comes from the read_member callback the caller gives, from the map it already opened.
import base64
from collections import Counter, defaultdict
from html import escape
from io import BytesIO
import json
import os
import re
import struct


SECTIONS = ('quests', 'items', 'heroes', 'difficulty', 'atlas')
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'guide-template.html')

ID = r"'([A-Za-z0-9]{4})'"
STR = r'"((?:\\.|[^"\\])*)"'
NUM = r'(-?\s*\d+(?:\.\d+)?)'
XY = NUM + r'\s*,\s*' + NUM
FAMILIES = ('Campaign', 'Human', 'Orc', 'Undead', 'NightElf', 'Neutral', 'Common')
SCRIPTS = ('war3map.j', 'Scripts\\war3map.j')
MEMBERS = (list(SCRIPTS) + ['war3map.lua', 'war3map.wts', 'war3map.w3e', 'war3mapMap.blp', 'war3mapMap.tga',
                            'war3mapPreview.tga', 'Units\\ItemStrings.txt', 'Units\\UnitAbilities.slk'] +
           ['Units\\%s%sStrings.txt' % (f, t) for f in FAMILIES for t in ('Unit', 'Ability')])
IMAGE_PIXELS = 4000000


def text(b):
    return b.decode('utf-8-sig', errors='replace') if b else ''


def clean(t, strings):
    t = re.sub(r'TRIGSTR_(\d+)', lambda m: strings.get(int(m[1]), m[0]), t)
    t = re.sub(r'\|c[\da-f]{8}|\|r', '', t, flags=re.I)
    return t.replace('|n', '\n').replace(r'\n', '\n').replace(r'\"', '"').strip().strip('"')


def strings_table(t):
    for m in re.finditer(r'(?ms)^\[([A-Za-z0-9]{4})\][^\S\n]*\n(.*?)(?=^\[|\Z)', t):
        yield m[1], {k.lower(): v.strip() for k, v in re.findall(r'(?m)^([a-zA-Z]+)=(.*)$', m[2])}


def slk(t):
    y = 0
    rows = defaultdict(dict)
    for line in t.splitlines():
        m = re.match(r'C;X(\d+)(?:;Y(\d+))?;K(.*)$', line)
        if m:
            x, yy, v = m.groups()
            y = int(yy or y)
            rows[y][int(x)] = v.strip('"')
    return {r[1]: {rows[1][x]: v for x, v in r.items() if x in rows[1]} for y, r in rows.items() if y > 1 and 1 in r}


def coords(m):
    return [float(x.replace(' ', '')) for x in m]


def _quest_lines(script):
    out = {}
    for m in re.finditer(r'\bCreateQuestBJ\(\s*(\w+)\s*,\s*' + STR + r'\s*,\s*' + STR, script):
        if not script[script.rfind('\n', 0, m.start()) + 1:m.start()].lstrip().startswith('//'):
            out[script.count('\n', 0, m.start()) + 1] = m.groups()
    return out


ITEM_KIND = {'CreateItem': 'Scripted ground spawn', 'CreateItemLoc': 'Scripted ground spawn',
             'AddItemToStockBJ': 'Scripted stock', 'RandomDistAddItem': 'Drop-table entry'}


def scan(script, wts):
    keys = ('quests', 'objectives', 'tracker', 'recipes', 'item_sources', 'units', 'regions', 'contacts', 'entries',
            'difficulty_checks')
    out = {k: [] for k in keys}
    quest_lines = _quest_lines(script)
    q, branch, fn, tag = '', [], '', ''
    placed = None
    recipes = out['recipes']

    def recipe(kind, result, inputs, line, activation=''):
        recipes.append(dict(kind=kind, result=result, ingredients=dict(inputs), line=line, function=fn,
                            activation=activation))

    for n, line in enumerate(script.splitlines(), 1):
        t = line.strip()
        if t.startswith('// Trigger:'):
            tag = t.split(':', 1)[1].strip()
        if t.startswith('//'):
            continue
        m = re.match(r'function (\w+) ', t)
        if m:
            fn, branch, q, placed = m[1], [], '', None
        elif t == 'endfunction':
            fn, branch, placed = '', [], None
        m = re.match(r'(if|elseif)\s+(.+?)\s+then(?:\s*//.*)?$', t)
        if m:
            row = dict(line=n, condition=m[2], items=[], positive=True)
            if m[1] == 'elseif' and branch:
                branch[-1] = row
            else:
                branch.append(row)
        elif t == 'else' and branch:
            branch[-1] = dict(line=n, condition='', items=[], positive=False)
        elif t == 'endif' and branch:
            branch.pop()
        if n in quest_lines:
            kind, q, desc = quest_lines[n]
            q = clean(q, wts)
            out['quests'].append(dict(title=q, description=clean(desc, wts), kind=kind, line=n))
        if 'CreateQuestItemBJ(' in t:
            vals = re.findall(STR, t)
            key = None
            m = re.search(r'YDWEGetQuestByString\(\s*' + STR, t)
            if m:
                key = clean(m[1], wts)
            if vals:
                out['objectives'].append(dict(quest_key=key or q or None, text=clean(vals[-1], wts), line=n))
        m = re.search(r'set udg_RenWuChuan\[(\d+)\]\s*=\s*' + STR, t)
        if m:
            out['tracker'].append(dict(slot=int(m[1]), text=clean(m[2], wts), line=n))
        m = re.search(r'\bYDWENewItemsFormula\((.*)\)', t)
        if m:
            pattern = ','.join([ID + r'\s*,\s*(\d+)\s*'] * 6 + [ID])
            args = re.fullmatch(pattern.replace(',', r',\s*'), m[1].strip())
            if args:
                c = Counter()
                values = args.groups()
                for x, count in zip(values[:12:2], values[1:12:2]):
                    if int(count):
                        c[x] += int(count)
                if c:
                    recipe('YDWE inventory formula', values[-1], c, n)
        m = re.search(r'\bRemoveItem\(YDWEGetItemOfTypeFromUnitBJNull\([^,]+,\s*' + ID, t)
        if m and branch:
            branch[-1]['items'].append(m[1])
        m = re.search(r'\b(UnitAddItemById\w*|CreateItem(?:Loc)?|AddItemToStockBJ|RandomDistAddItem)\(\s*' + ID, t)
        if m:
            op, x = m.groups()
            pt = re.search(r"CreateItem\(\s*" + ID + r',\s*' + XY, t)
            kind = 'Preplaced pickup' if pt and fn == 'CreateItems' else ITEM_KIND.get(op, 'Inventory grant')
            out['item_sources'].append(dict(
                item=x, kind=kind, line=n, function=fn, trigger=tag, point=coords(pt.groups()[1:]) if pt else None,
                guards=[{'line': b['line'], 'condition': b['condition']} for b in branch if b['condition']]))
            b = branch[-1] if branch else None
            if op.startswith('UnitAddItem') and b and b['positive'] and b['items'] and ' or ' not in b['condition']:
                need = re.findall(r'YDWEUnitHasItemOfTypeBJNull\([^,]+,\s*' + ID, b['condition'])
                if len(need) >= 2 and Counter(need) == Counter(b['items']):
                    recipe('Direct exchange candidate', x, Counter(need), b['line'], b['condition'])
        m = re.search(r"set (\w+)\s*=\s*CreateUnit\(.+?,\s*" + ID + r',\s*' + XY + r'\s*,', t)
        if m:
            var, k, x, y = m.groups()
            owner = 'neutral passive' if 'Player(15)' in t or 'PLAYER_NEUTRAL_PASSIVE' in t else 'other'
            placed = dict(id=k, point=coords((x, y)), line=n, handle=var, owner=owner)
            out['units'].append(placed)
        m = re.search(r'set (gg_unit_\w+)\s*=\s*(\w+)\s*$', t) if placed else None
        if m and placed['handle'] == m[2] and m[1].startswith('gg_unit_' + placed['id'] + '_'):
            placed['handle'] = m[1]
        m = re.search(r'set (gg_rct_\w+)\s*=\s*Rect\(' + XY + r'\s*,\s*' + XY, t)
        if m:
            key, *vals = m.groups()
            out['regions'].append(dict(id=key, bounds=coords(vals), line=n))
        if re.search(r'TriggerRegisterUnitInRangeSimple|EVENT_UNIT_SELL_ITEM\)', t):
            m = re.search(r'gg_unit_\w+', t)
            if m:
                out['contacts'].append(dict(handle=m[0], line=n, trigger=tag))
        if 'TriggerRegisterEnterRect' in t:
            m = re.search(r'gg_rct_\w+', t)
            if m:
                out['entries'].append(dict(region=m[0], line=n, trigger=tag))
        if 'udg_NanDu' in t and re.search(r'udg_NanDu\s*(?:[<>]=?|==|!=)\s*\d+', t):
            out['difficulty_checks'].append(dict(line=n, trigger=tag, function=fn, condition=t))
    return out


def export_rows(t):
    """The recipe lines of a recipe export (Inspect, Files, Item recipes, Save as .txt)."""
    for n, line in enumerate(t.splitlines(), 1):
        if ' = ' not in line:
            continue
        a, b = line.split(' = ', 1)
        out = re.search(r'\(([A-Za-z0-9]{4})\)\s*$', a)
        c = Counter()
        if not out:
            continue
        for x in b.split(' + '):
            m = re.search(r'\(([A-Za-z0-9]{4})\)(?:\s*\[.*\])?\s*$', x)
            if not m:
                break
            q = re.match(r'(\d+)x\s+', x.strip())
            c[m[1]] += int(q[1]) if q else 1
        else:
            yield dict(result=out[1], ingredients=dict(c), line=n)


def _terrain_bounds(b):
    if b[:4] != b'W3E!':
        raise ValueError('not a W3E file')
    pos = 17 + 4 * struct.unpack_from('<I', b, 13)[0]
    pos += 4 + 4 * struct.unpack_from('<I', b, pos)[0]
    nx, ny, x, y = struct.unpack_from('<IIff', b, pos)
    if not 2 <= nx <= 1025 or not 2 <= ny <= 1025:
        raise ValueError('unsupported terrain dimensions')
    return [x, y, x + (nx - 1) * 128, y + (ny - 1) * 128]


def _minimap(members, warnings):
    from PIL import Image
    for n in ('war3mapMap.blp', 'war3mapMap.tga'):
        if n not in members:
            continue
        try:
            with Image.open(BytesIO(members[n])) as im:
                if im.width * im.height > IMAGE_PIXELS:
                    raise ValueError('image too large')
                buffer = BytesIO()
                im.convert('RGB').save(buffer, format='PNG')
                return base64.b64encode(buffer.getvalue()).decode('ascii')
        except (OSError, ValueError) as e:
            warnings.append('%s: %s' % (n, e))
    warnings.append('Original minimap unavailable; showing coordinate grid only.')
    return ''


def build(map_name, read_member, overrides=None, export=''):
    """Reads the members with read_member(name) -> bytes | None, from the map the caller already opened."""
    overrides = overrides or {}
    warnings, members = [], {}
    for name in MEMBERS:
        try:
            value = read_member(name)
            if value is not None:
                members[name] = bytes(value)
        except (ValueError, OSError, EOFError, struct.error) as exc:
            warnings.append('%s: %s' % (name, exc))
    key = next((k for k in SCRIPTS if k in members), None)
    if not key:
        warnings.append('JASS unavailable. Lua and other script formats are not parsed; no script coverage is claimed.')
    wts = {int(k): v.strip() for k, v in re.findall(r'(?ms)^STRING\s+(\d+)\s*\{\s*(.*?)^\}',
                                                     text(members.get('war3map.wts')))}
    data = scan(text(members.get(key)), wts)
    tables = {k: {} for k in ('unit', 'item', 'ability')}
    for n, b in members.items():
        for k, table in tables.items():
            if n.lower().endswith(k + 'strings.txt'):
                for rid, row in strings_table(text(b)):
                    table.setdefault(rid, {}).update({f: clean(v, wts) for f, v in row.items()})
    for kind in tables:
        for rid, value in overrides.get('names', {}).get(kind, {}).items():
            tables[kind].setdefault(rid, {})['name'] = value
    base = os.path.basename(map_name)
    title = os.path.splitext(base)[0].removesuffix('.w3x').removesuffix('.w3m')
    data.update(schema_version=1, title=overrides.get('title', title), archive=base, members=sorted(members),
                script_member=key, validation='static_only', warnings=warnings, names=tables,
                notes=overrides.get('notes', []))
    ids = {k['id'] for k in data['units'] if k['owner'] == 'neutral passive'}
    ua = slk(text(members.get('Units\\UnitAbilities.slk')))
    data['placed_hero_candidates'] = [
        dict(id=k, starting=ua[k].get('abilList', '').split(','), learnable=ua[k]['heroAbilList'].split(','))
        for k in sorted(ids & ua.keys()) if re.search(r'[a-zA-Z0-9]{4}', ua[k].get('heroAbilList', ''))]
    data['shop_stock'] = [dict(vendor=k, items=re.findall(r'\b[A-Za-z0-9]{4}\b', row['sellitems']))
                          for k, row in sorted(tables['unit'].items()) if row.get('sellitems')]

    def keyfn(r):
        return r['result'], tuple(sorted(r['ingredients'].items()))
    matches = {keyfn(r) for r in data['recipes']}
    data['recipe_crosscheck'] = [dict(r, status='matched' if keyfn(r) in matches else 'export_only')
                                 for r in export_rows(export)]
    data['map_bounds'] = None
    data['atlas_pins'] = []
    image = ''
    try:
        data['map_bounds'] = _terrain_bounds(members['war3map.w3e'])
    except (KeyError, ValueError, struct.error):
        warnings.append('Terrain bounds unavailable; atlas disabled.')
    if data['map_bounds']:
        image = _minimap(members, warnings)
        contact = {r['handle'] for r in data['contacts']}
        entries = {r['region'] for r in data['entries']}
        stock = {r['vendor'] for r in data['shop_stock']}
        pins = data['atlas_pins']
        for r in data['units']:
            if r['handle'] in contact or r['id'] in stock:
                pins.append(dict(title=tables['unit'].get(r['id'], {}).get('name', r['id']),
                                 kind='Vendor' if r['id'] in stock else 'Contact', point=r['point'], line=r['line']))
        for r in data['regions']:
            if r['id'] in entries:
                a, b, c, d = r['bounds']
                pins.append(dict(title=r['id'].removeprefix('gg_rct_'), kind='Trigger region',
                                 point=[(a + c) / 2, (b + d) / 2], line=r['line']))
        for r in data['item_sources']:
            if r['kind'] == 'Preplaced pickup':
                pins.append(dict(title=tables['item'].get(r['item'], {}).get('name', r['item']), kind='Pickup',
                                 point=r['point'], line=r['line']))
        for r in overrides.get('pins', []):
            pins.append(dict(title=str(r['title']), kind='Manual', point=[float(r['x']), float(r['y'])], line=None))
    for row in data['recipe_crosscheck']:
        if row['status'] == 'export_only':
            data['recipes'].append(dict(kind='Recipe export only', result=row['result'],
                                        ingredients=row['ingredients'], line=None, export_line=row['line']))
    return data, image


def _table(title, cols, rows):
    s = '<section><h2>' + escape(title) + '</h2>'
    if not rows:
        return s + '<p>No records recognized.</p></section>'
    head = ''.join('<th>' + escape(x) + '</th>' for x in cols)
    body = ''.join('<tr>' + ''.join('<td>' + escape(str(v)) + '</td>' for v in row) + '</tr>' for row in rows)
    return s + '<div class="scroll"><table><thead><tr>' + head + '</tr></thead><tbody>' + body + \
        '</tbody></table></div></section>'


def render(d, image):
    def named(kind, rid):
        n = d['names'][kind].get(rid, {}).get('name')
        return '%s (%s)' % (n, rid) if n and n != rid else rid

    def item(k):
        return named('item', k)

    sections = set(d.get('sections', SECTIONS))
    body = ''
    if 'quests' in sections:
        body += _table('Quest log', ['Title', 'Description', 'JASS'],
                       [(r['title'], r['description'], r['line']) for r in d['quests']])
        body += _table('Objectives and tracker', ['Quest / slot', 'Text', 'JASS'],
                       [(r['quest_key'] or 'Unlinked', r['text'], r['line']) for r in d['objectives']] +
                       [('Slot %d' % r['slot'], r['text'], r['line']) for r in d['tracker']
                        if r['text'] and 'Not enabled' not in r['text']])
    if 'items' in sections:
        body += _table('Recipes', ['Result', 'Ingredients', 'Pattern', 'Source'],
                       [(item(r['result']), ' + '.join('%s × %s' % (n, item(k)) for k, n in r['ingredients'].items()),
                         r['kind'], 'TXT L%s' % r['export_line'] if r['line'] is None else 'JASS L%s' % r['line'])
                        for r in d['recipes']])
        body += _table('Item sources', ['Item', 'Source type', 'Trigger or function', 'Point', 'JASS'],
                       [(item(r['item']), r['kind'], r['trigger'] or r['function'], r['point'] or '', r['line'])
                        for r in d['item_sources']])
        body += _table('Object-defined shop stock', ['Vendor', 'Listed items'],
                       [(named('unit', r['vendor']), ', '.join(map(item, r['items']))) for r in d['shop_stock']])
    if 'heroes' in sections:
        body += _table('Placed hero candidates', ['Hero object', 'Learnable abilities'],
                       [(named('unit', r['id']), ', '.join(named('ability', k) for k in r['learnable']))
                        for r in d['placed_hero_candidates']])
    if 'difficulty' in sections:
        body += _table('Difficulty checks', ['Trigger', 'Script condition', 'JASS'],
                       [(r['trigger'], r['condition'], r['line']) for r in d['difficulty_checks']])
    if d['notes']:
        body += _table('Maintainer notes', ['Note'], [(n,) for n in d['notes']])
    atlas = ''
    if 'atlas' in sections and d['map_bounds'] and d['atlas_pins']:
        pic = '<img alt="Original map minimap" src="data:image/png;base64,%s">' % image if image else ''
        opts = ''.join('<option>%s</option>' % escape(x) for x in sorted({r['kind'] for r in d['atlas_pins']}))
        atlas = ('<section id="atlas"><h2>Atlas</h2><label>Show <select id="kind"><option value="">All locations'
                 '</option>%s</select></label> <button id="plus" aria-label="Zoom in">+</button> <button id="minus" '
                 'aria-label="Zoom out">−</button><div id="viewport"><div id="map">%s<div id="pins"></div></div>'
                 '</div><p id="picked" aria-live="polite">Select a pin. Positions on the minimap are approximate.</p>'
                 '<details><summary>Location list</summary><div id="places"></div></details></section>' % (opts, pic))
    blob = json.dumps([d['map_bounds'], d['atlas_pins']], ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')
    with open(TEMPLATE, encoding='utf-8') as f:
        tmp = f.read()
    fill = {'TITLE': escape(d['title']), 'ATLAS': atlas, 'BODY': body, 'PINS': blob}
    return re.sub(r'@@(TITLE|ATLAS|BODY|PINS)@@', lambda m: fill[m[1]], tmp)


COVERAGE = ('quests', 'objectives', 'tracker', 'recipes', 'item_sources', 'placed_hero_candidates', 'atlas_pins',
            'difficulty_checks')


def coverage(d):
    return {k: len(d[k]) for k in COVERAGE}


def report(d):
    out = ['# Extraction review', '', 'Static analysis only. No routes were playtested.', '', '## Coverage', '']
    for k in COVERAGE:
        out.append('- %s: %d' % (k.replace('_', ' ').capitalize(), len(d[k])))
    out += ['', '## Warnings', *('- %s' % w for w in d['warnings']), '', '## Recipe export cross-check', '']
    cross = d['recipe_crosscheck']
    if cross:
        out.append('- Matched ingredient/result sets: %d / %d. A match does not prove prerequisites or activation.'
                   % (sum(r['status'] == 'matched' for r in cross), len(cross)))
        out.extend('- Export line %s: %s from %s needs review.' % (r['line'], r['result'], r['ingredients'])
                   for r in cross if r['status'] == 'export_only')
    else:
        out.append('- No parseable recipe-export records provided.')
    unknown = sorted({x for r in d['recipes'] for x in [r['result'], *r['ingredients']]
                      if not d['names']['item'].get(x, {}).get('name')})
    out += ['', '## Review before publishing', '',
            '- Direct exchange candidates are local matches, not a fully traced quest or proof of player availability.',
            '- Boss drops, dynamic coordinates, quest branches, hero pickability and vendor visibility need manual '
            'review.',
            '- Object modification files (.w3u/.w3a/.w3t), Lua and non-YDWE custom recipe engines are not implemented.',
            '- Registered trigger rectangles show their center, not a walking entrance.',
            '- Recipe item IDs without resolved names: ' + (', '.join(unknown) or 'none'), '']
    return '\n'.join(out)
