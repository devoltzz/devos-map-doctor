# A player guide as one web page made from what a map says: quests, recipes, where items come from, shops, heroes, chat commands and choices, the minimap with pins.
import base64
import html
import io
import json
import os
import re
import struct


SECTIONS = ('quests', 'items', 'heroes', 'modes', 'atlas')
IMAGE_PIXELS = 4 * 1024 * 1024
MOST_PLACES = 4

_ID = r"(?:'([^'\\]{4})'|FourCC\(\s*[\"']([^\"']{4})[\"']\s*\))"
_STR = r'"((?:\\.|[^"\\])*)"'
_NUM = r'(-?\s*\d+(?:\.\d*)?)'
_ARG = r'([^,()]+(?:\([^()]*\))?)'
RX_FUNC = re.compile(r'^\s*(?:local\s+)?function\s+([\w.:]+)')
RX_TRIG = re.compile(r'^(?:Trig_(\w+?)_(?:Actions|Conditions|Func\d+\w*)|InitTrig_(\w+))$')
RX_QUEST_BJ = re.compile(r'\bCreateQuestBJ\(\s*([\w.]+)\s*,\s*' + _STR + r'\s*,\s*' + _STR)
RX_QUEST_NEW = re.compile(r'(?:set\s+|local\s+(?:quest\s+)?)?([\w.\[\]]+)\s*=\s*CreateQuest\(\s*\)')
RX_QUEST_LAST = re.compile(r'(?:set\s+|local\s+(?:quest\s+)?)?([\w.\[\]]+)\s*=\s*GetLastCreatedQuestBJ\(\s*\)')
RX_QUEST_SET = re.compile(r'\bQuestSet(Title|Description)\(\s*([\w.\[\]]+)\s*,\s*' + _STR)
RX_QUEST_REQ = re.compile(r'\bQuestSetRequired\(\s*([\w.\[\]]+)\s*,\s*(true|false)')
RX_QITEM_BJ = re.compile(r'\bCreateQuestItemBJ\(\s*([\w.\[\]]+(?:\(\s*\))?)\s*,\s*' + _STR)
RX_QITEM_NEW = re.compile(r'(?:set\s+|local\s+(?:questitem\s+)?)?([\w.\[\]]+)\s*=\s*QuestCreateItem\(\s*([\w.\[\]]+)')
RX_QITEM_SET = re.compile(r'\bQuestItemSetDescription\(\s*([\w.\[\]]+)\s*,\s*' + _STR)
RX_UNIT = re.compile(r'(?:set\s+|local\s+(?:unit\s+)?)?([\w.\[\]]+)\s*=\s*(?:BlzCreateUnitWithSkin|CreateUnit)\(\s*'
                     + _ARG + r'\s*,\s*' + _ID + r'\s*,\s*' + _NUM + r'\s*,\s*' + _NUM)
RX_UNIT_ANY = re.compile(r'\b(?:BlzCreateUnitWithSkin|CreateUnit|CreateUnitAtLoc|CreateUnitAtLocByName|'
                         r'CreateNUnitsAtLoc|CreateUnitAtLocSaveLast)\(\s*(?:[^,()]+,\s*)?' + _ID)
RX_ITEM_AT = re.compile(r'\b(?:BlzCreateItemWithSkin|CreateItem)\(\s*' + _ID + r'\s*,\s*' + _NUM + r'\s*,\s*' + _NUM)
RX_ITEM_GIVE = re.compile(r'\b(UnitAddItemById|UnitAddItemByIdSwapped|UnitAddItemToSlotById|CreateItem|CreateItemLoc|'
                          r'BlzCreateItemWithSkin)\(\s*(?:[^,()]+(?:\([^()]*\))?\s*,\s*)?' + _ID)
RX_STOCK = re.compile(r'\b(AddItemToStock|AddItemToAllStock|AddItemToStockBJ|AddItemToAllStockBJ)\(\s*'
                      r'(?:[^,()]+(?:\([^()]*\))?\s*,\s*)?' + _ID)
RX_DROP_FN = re.compile(r'^(?:Unit\d+|ItemTable\d+)_DropItems$')
RX_DROP_ADD = re.compile(r'\bRandomDistAddItem\(\s*(?:' + _ID + r'|(-?\d+))\s*,\s*(\d+)')
RX_DROP_RANDOM = re.compile(r'\bChooseRandomItemEx\(\s*(ITEM_TYPE_\w+)\s*,\s*(-?\d+)')
RX_DROP_HOOK = re.compile(r'\bTriggerAddAction\(\s*[\w.\[\]]+\s*,\s*(?:function\s+)?'
                          r'((?:Unit\d+|ItemTable\d+)_DropItems)')
RX_RECT = re.compile(r'(?:set\s+)?(gg_rct_\w+)\s*=\s*Rect\(\s*' + r'\s*,\s*'.join([_NUM] * 4))
RX_ENTER = re.compile(r'\bTriggerRegister(?:Enter|Leave)Rect(?:Simple)?\(\s*[\w.\[\]]+\s*,\s*(gg_rct_\w+)')
RX_CHAT = re.compile(r'\bTriggerRegisterPlayerChatEvent\(\s*[\w.\[\]]+\s*,\s*[^,]+?\s*,\s*' + _STR +
                     r'\s*,\s*(true|false)')
RX_DIALOG_MSG = re.compile(r'\bDialogSetMessage(?:BJ)?\(\s*([\w.\[\]]+)\s*,\s*' + _STR)
RX_DIALOG_BTN = re.compile(r'\bDialogAdd(?:Quit)?Button(?:BJ)?\(\s*(?:true\s*,\s*|false\s*,\s*)?([\w.\[\]]+)\s*,\s*'
                           + _STR)
RX_CAMERA = re.compile(r'\bSetCameraBounds\(\s*' + _NUM + r'\s*\+\s*GetCameraMargin\(CAMERA_MARGIN_LEFT\)\s*,\s*' + _NUM
                       + r'\s*\+\s*GetCameraMargin\(CAMERA_MARGIN_BOTTOM\)\s*,\s*' + _NUM
                       + r'\s*-\s*GetCameraMargin\(CAMERA_MARGIN_RIGHT\)\s*,\s*' + _NUM)
RX_COLOR = re.compile(r'\|c[0-9a-fA-F]{8}|\|r', re.I)
PLACING = re.compile(r'^(?:CreateUnitsForPlayer(\d+)|CreateBuildingsForPlayer(\d+)|CreateNeutral(Passive|Hostile)\w*|'
                     r'CreatePlayerUnits|CreatePlayerBuildings|CreateNeutralUnits)$')
QUEST_KINDS = {'bj_QUESTTYPE_REQ_DISCOVERED': 'Required', 'bj_QUESTTYPE_REQ_UNDISCOVERED': 'Required, hidden',
               'bj_QUESTTYPE_OPT_DISCOVERED': 'Optional', 'bj_QUESTTYPE_OPT_UNDISCOVERED': 'Optional, hidden'}
GAME_UNIT_FILES = ('units\\unitabilities.slk',) + tuple('units\\%sunitfunc.txt' % r for r in (
    'campaign', 'human', 'neutral', 'nightelf', 'orc', 'undead'))
MAP_UNIT_FILES = ('Units\\UnitAbilities.slk',) + tuple('Units\\%sUnitFunc.txt' % r for r in (
    'Campaign', 'Human', 'Neutral', 'NightElf', 'Orc', 'Undead'))
FIELDS = {'uhab': 'heroabillist', 'usei': 'sellitems', 'useu': 'sellunits', 'umki': 'makeitems'}
_GAME = None


def _nothing(*_a):
    pass


def _id(m, i=1):
    return m.group(i) or m.group(i + 1)


def _ids(value):
    return [x for x in re.split(r'[\s,"]+', value or '') if len(x) == 4 and x != '_']


def _trigger(fn):
    m = RX_TRIG.match(fn or '')
    return (m.group(1) or m.group(2)).replace('_', ' ') if m else (fn or '')


def _float(x):
    return float(x.replace(' ', '').rstrip('.') or 0)


class Text(object):
    def __init__(self, wts):
        self.wts = wts

    def __call__(self, s):
        s = re.sub(r'TRIGSTR_(\d+)', lambda m: self.wts.get(int(m.group(1)), m.group(0)), s or '')
        s = s.replace('\\"', '"').replace('\\\\', '\\').replace('|n', '\n').replace('|N', '\n')
        return RX_COLOR.sub('', s).strip()


def _game_units():
    global _GAME
    if _GAME is None:
        _GAME = {}
        try:
            from doctor.data import casc_wc3
            casc = casc_wc3.CascWC3()
            try:
                for name in GAME_UNIT_FILES:
                    key = None
                    for prefix in ('war3.w3mod:_balance\\custom_v1.w3mod:', 'war3.w3mod:'):
                        if prefix + name in casc.file_set:
                            key = prefix + name
                            break
                    if key:
                        _merge(_GAME, name, casc.read_data(casc.file_set[key][0]))
            finally:
                casc.on_close()
        except Exception:
            _GAME = {}
    return _GAME


def _merge(table, name, data):
    from doctor.data import slk
    if not data:
        return
    try:
        if name.lower().endswith('.slk'):
            rows = slk.parse_slk_bytes(data)[1]
        else:
            rows = slk.parse_ini_bytes(data)
    except Exception:
        return
    for ident, fields in rows.items():
        if len(str(ident)) != 4:
            continue
        row = table.setdefault(str(ident), {})
        for k, v in fields.items():
            k = str(k).lower()
            if k in FIELDS.values() and v not in (None, ''):
                row[k] = str(v)


def unit_table(read, game=True):
    from doctor.data import objbin
    base = _game_units() if game else {}
    own = {}
    for name in MAP_UNIT_FILES:
        _merge(own, name, read(name))
    made, set_by = {}, {}
    for name in ('war3map.w3u', 'war3mapSkin.w3u'):
        data = read(name)
        if not data:
            continue
        try:
            _v, tables, _end = objbin.read_data(data, False)
        except Exception:
            continue
        for ti, objs in enumerate(tables):
            for original, new, mods in objs:
                ident = new if (ti and new.strip('\x00')) else original
                made.setdefault(ident, original)
                for mid, vt, _l, _d, val in mods:
                    if mid in FIELDS and vt == 3:
                        v = val.decode('utf-8', 'replace') if isinstance(val, bytes) else str(val)
                        set_by.setdefault(ident, {})[FIELDS[mid]] = v
    out = {}
    for ident in set(base) | set(own) | set(made):
        root = made.get(ident, ident)
        row = {'base': root}
        for f in FIELDS.values():
            for src in (set_by.get(ident), own.get(ident), own.get(root), base.get(ident), base.get(root)):
                if src and f in src:
                    row[f] = src[f]
                    break
        out[ident] = row
    return out


def scan(text, clean):
    out = {k: [] for k in ('quests', 'placed_units', 'placed_items', 'drops', 'given', 'stock', 'created_units',
                           'regions', 'watched', 'commands', 'dialogs', 'difficulty')}
    out['camera'] = None
    fn = ''
    qvar, qitems, last_q = {}, {}, None
    last_unit = None
    drop_tables, drop_cur = {}, None
    dialogs = {}

    def quest(title='', description='', kind='', line=0):
        q = {'title': title, 'description': description, 'kind': kind, 'objectives': [], 'line': line,
             'trigger': _trigger(fn)}
        out['quests'].append(q)
        return q

    for n, line in enumerate(text.splitlines(), 1):
        t = line.strip()
        if not t or t.startswith(('//', '--')):
            continue
        m = RX_FUNC.match(t)
        if m:
            fn = m.group(1)
            qvar, qitems, last_unit = {}, {}, None
            drop_cur = [] if RX_DROP_FN.match(fn) else None
            if drop_cur is not None:
                drop_tables[fn] = [drop_cur]
            continue
        if 'Quest' in t:
            m = RX_QUEST_BJ.search(t)
            if m:
                last_q = quest(clean(m.group(2)), clean(m.group(3)), QUEST_KINDS.get(m.group(1), ''), n)
            m = RX_QUEST_NEW.search(t)
            if m:
                last_q = qvar[m.group(1)] = quest(line=n)
            m = RX_QUEST_LAST.search(t)
            if m and last_q is not None:
                qvar[m.group(1)] = last_q
            m = RX_QUEST_SET.search(t)
            if m and m.group(2) in qvar:
                qvar[m.group(2)]['title' if m.group(1) == 'Title' else 'description'] = clean(m.group(3))
            m = RX_QUEST_REQ.search(t)
            if m and m.group(1) in qvar:
                qvar[m.group(1)]['kind'] = 'Required' if m.group(2) == 'true' else 'Optional'
            m = RX_QITEM_BJ.search(t)
            if m:
                q = qvar.get(m.group(1), last_q if 'GetLastCreatedQuestBJ' in m.group(1) or m.group(1) not in qvar
                             else None)
                if q is None:
                    q = last_q or quest('', '', '', n)
                q['objectives'].append(clean(m.group(2)))
            m = RX_QITEM_NEW.search(t)
            if m:
                qitems[m.group(1)] = qvar.get(m.group(2)) or last_q
            m = RX_QITEM_SET.search(t)
            if m and qitems.get(m.group(1)) is not None:
                qitems[m.group(1)]['objectives'].append(clean(m.group(2)))
        if drop_cur is not None:
            if 'RandomDistReset' in t and drop_cur:
                drop_cur = []
                drop_tables[fn].append(drop_cur)
            m = RX_DROP_ADD.search(t)
            if m:
                drop_cur.append({'item': _id(m) or None, 'chance': int(m.group(4))})
            m = RX_DROP_RANDOM.search(t)
            if m:
                drop_cur.append({'item': None, 'random': '%s level %s' % (
                    m.group(1)[10:].replace('_', ' ').lower(), m.group(2)), 'chance': None})
            continue
        placing = PLACING.match(fn)
        if 'Unit' in t:
            m = RX_UNIT.search(t)
            if m and placing:
                g = placing.groups()
                owner = ('Neutral ' + g[2].lower()) if g[2] else ('Player %d' % (int(g[0] or g[1]) + 1)
                                                                  if (g[0] or g[1]) else 'Player')
                last_unit = {'id': _id(m, 3), 'point': [_float(m.group(5)), _float(m.group(6))], 'owner': owner,
                             'line': n, 'drops': None}
                out['placed_units'].append(last_unit)
            elif not placing:
                m = RX_UNIT_ANY.search(t)
                if m and _id(m)[:1].isupper():
                    out['created_units'].append({'id': _id(m), 'trigger': _trigger(fn), 'line': n})
        if '_DropItems' in t:
            m = RX_DROP_HOOK.search(t)
            if m and last_unit is not None:
                last_unit['drops'] = m.group(1)
        if 'Item' in t:
            if fn == 'CreateAllItems':
                m = RX_ITEM_AT.search(t)
                if m:
                    out['placed_items'].append({'id': _id(m), 'point': [_float(m.group(3)), _float(m.group(4))],
                                                'line': n})
            else:
                m = RX_STOCK.search(t)
                if m:
                    out['stock'].append({'id': _id(m, 2), 'trigger': _trigger(fn), 'line': n})
                else:
                    m = RX_ITEM_GIVE.search(t)
                    if m and not placing:
                        out['given'].append({'id': _id(m, 2), 'trigger': _trigger(fn), 'line': n})
        if 'gg_rct_' in t:
            m = RX_RECT.search(t)
            if m:
                out['regions'].append({'id': m.group(1), 'bounds': [_float(m.group(i)) for i in range(2, 6)],
                                       'line': n})
            m = RX_ENTER.search(t)
            if m:
                out['watched'].append({'region': m.group(1), 'trigger': _trigger(fn), 'line': n})
        if 'ChatEvent' in t:
            m = RX_CHAT.search(t)
            if m:
                out['commands'].append({'text': clean(m.group(1)), 'exact': m.group(2) == 'true',
                                        'trigger': _trigger(fn), 'line': n})
        if 'Dialog' in t:
            m = RX_DIALOG_MSG.search(t)
            if m:
                d = dialogs[(fn, m.group(1))] = {'title': clean(m.group(2)), 'buttons': [], 'trigger': _trigger(fn),
                                                 'line': n}
                out['dialogs'].append(d)
            m = RX_DIALOG_BTN.search(t)
            if m:
                d = dialogs.get((fn, m.group(1)))
                if d is None:
                    d = dialogs[(fn, m.group(1))] = {'title': '', 'buttons': [], 'trigger': _trigger(fn), 'line': n}
                    out['dialogs'].append(d)
                d['buttons'].append(clean(m.group(2)))
        if 'GetGameDifficulty' in t:
            out['difficulty'].append({'trigger': _trigger(fn), 'line': n, 'code': t[:200]})
        if out['camera'] is None and 'SetCameraBounds' in t:
            m = RX_CAMERA.search(t)
            if m:
                out['camera'] = [_float(m.group(i)) for i in range(1, 5)]
    for u in out['placed_units']:
        if u['drops']:
            u['drops'] = [s for s in drop_tables.get(u['drops'], []) if s]
    out['drop_tables'] = len(drop_tables)
    return out


def _bounds(read, camera):
    if camera and camera[0] < camera[2] and camera[1] < camera[3]:
        return camera
    data = read('war3map.w3e')
    try:
        if not data or data[:4] != b'W3E!':
            return None
        p = 13
        p += 4 + 4 * struct.unpack_from('<I', data, p)[0]
        p += 4 + 4 * struct.unpack_from('<I', data, p)[0]
        w, h, x, y = struct.unpack_from('<IIff', data, p)
    except struct.error:
        return None
    if not 2 <= w <= 1025 or not 2 <= h <= 1025:
        return None
    return [x, y, x + (w - 1) * 128.0, y + (h - 1) * 128.0]


def _minimap(read, warnings):
    from doctor.viewers import map_card
    for name in map_card.MINIMAP:
        data = read(name)
        if not data:
            continue
        try:
            w, h, _kind = map_card._header_size(data, name)
            if w and h and w * h > IMAGE_PIXELS:
                raise ValueError('%dx%d is larger than a minimap' % (w, h))
            w, h, px, _fmt = map_card.decode(data, name)
            from PIL import Image
            buf = io.BytesIO()
            Image.frombytes('RGBA', (w, h), px).convert('RGB').save(buf, 'PNG')
            return base64.b64encode(buf.getvalue()).decode('ascii')
        except Exception as e:
            warnings.append('%s does not decode (%s): the atlas shows a grid.' % (name, e))
    return ''


def build(path, sections=SECTIONS, progress=None, game=True):
    p = progress or _nothing
    sections = [s for s in SECTIONS if s in (sections or SECTIONS)]
    out = {'map': os.path.abspath(path), 'title': os.path.splitext(os.path.basename(path))[0], 'language': None,
           'sections': sections, 'warnings': [], 'error': None, 'quests': [], 'recipes': [], 'items': [],
           'shops': [], 'heroes': [], 'commands': [], 'dialogs': [], 'difficulty': [], 'pins': [], 'bounds': None,
           'image': ''}
    try:
        from doctor.fix import unprotect
        from doctor.viewers import map_files
        from doctor.data import object_names
        p('Reading the map')
        a, notes = map_files._open(path)
        language, _name, data, note, _compiled = map_files._script_file(a)
        out['language'] = language
        out['warnings'] += [x for x in list(notes) + [note] if x]

        def read(name):
            return unprotect._read(a, name)
        try:
            from doctor.data import w3i
            info = w3i.parse(read('war3map.w3i') or b'')
            name = info.get('name') or ''
            if isinstance(name, bytes):
                name = name.decode('utf-8', 'replace')
        except Exception:
            name = ''
        wts = object_names.strings(read('war3map.wts'))
        clean = Text(wts)
        if name:
            out['title'] = clean(name) or out['title']
        p('Reading the object names')
        try:
            names = object_names.names(read, game=game)
        except Exception:
            names = {}
        out['names'] = names
        if language not in ('jass', 'lua') or not data:
            out['error'] = note or 'The map has no script to read.'
            return out
        text = data.decode('utf-8', 'surrogateescape').lstrip('\ufeff')
        p('Reading the script')
        s = scan(text, clean)
        units = unit_table(read, game) if ('items' in sections or 'heroes' in sections or 'atlas' in sections) else {}
        if 'quests' in sections:
            out['quests'] = [q for q in s['quests'] if q['title'] or q['description'] or q['objectives']]
        if 'items' in sections:
            p('Looking for the recipes')
            try:
                from doctor.data import recipes
                r = recipes.find_text(text, language, names, set(names) or None)
                out['recipes'] = r['recipes']
            except Exception as e:
                out['warnings'].append('The recipes could not be read (%s: %s).' % (type(e).__name__, e))
            _items(out, s, units, names)
        if 'heroes' in sections:
            _heroes(out, s, units, names)
        if 'modes' in sections:
            seen = set()
            for c in s['commands']:
                key = (c['text'].lower(), c['exact'])
                if key not in seen and c['text']:
                    seen.add(key)
                    out['commands'].append(c)
            out['dialogs'] = [d for d in s['dialogs'] if d['buttons']]
            out['difficulty'] = s['difficulty']
        if 'atlas' in sections:
            out['bounds'] = _bounds(read, s['camera'])
            if out['bounds']:
                p('Reading the minimap')
                out['image'] = _minimap(read, out['warnings'])
                _pins(out, s, units, names)
            else:
                out['warnings'].append('The playable area could not be read: no atlas.')
        if language == 'lua':
            out['warnings'].append('Lua script: read as text, like a JASS one; a call written through a local alias '
                                   'or a table is not seen.')
    except (Exception, SystemExit) as e:
        out['error'] = '%s: %s' % (type(e).__name__, e)
    return out


def _name(names, ident):
    n = names.get(ident)
    if n and re.match(r'TRIGSTR_\d+$', n):
        n = None
    return '%s (%s)' % (n, ident) if n and n != ident else ident


def _places(rows):
    trig = []
    for r in rows:
        if r['trigger'] and r['trigger'] not in trig:
            trig.append(r['trigger'])
    more = len(trig) - MOST_PLACES
    return ', '.join(trig[:MOST_PLACES]) + (' (and %d more)' % more if more > 0 else '')


def _items(out, s, units, names):
    src = {}

    def add(ident, how):
        if ident:
            src.setdefault(ident, [])
            if how not in src[ident]:
                src[ident].append(how)
    for it in s['placed_items']:
        add(it['id'], 'On the ground')
    for u in s['placed_units']:
        for group in u['drops'] or []:
            for d in group:
                if d['item']:
                    add(d['item'], 'Dropped by %s (%d%%)' % (_name(names, u['id']), d['chance']))
    shops = {}
    for u in s['placed_units']:
        row = units.get(u['id']) or {}
        sold = _ids(row.get('sellitems')) + _ids(row.get('makeitems'))
        if sold and u['id'] not in shops:
            shops[u['id']] = {'id': u['id'], 'items': sold, 'count': 0}
        if sold:
            shops[u['id']]['count'] += 1
    for shop in shops.values():
        for ident in shop['items']:
            add(ident, 'Sold by %s' % _name(names, shop['id']))
    by = {}
    for r in s['stock']:
        by.setdefault(r['id'], []).append(r)
    for ident, rows in by.items():
        add(ident, 'Added to a shop by ' + _places(rows))
    by = {}
    for r in s['given']:
        by.setdefault(r['id'], []).append(r)
    for ident, rows in by.items():
        add(ident, 'Given by ' + (_places(rows) or 'the script'))
    for r in out['recipes']:
        for it in r['results']:
            add(it['id'], 'Recipe')
    out['items'] = [{'id': k, 'name': _name(names, k), 'sources': v}
                    for k, v in sorted(src.items(), key=lambda kv: (names.get(kv[0]) or kv[0]).lower())]
    out['shops'] = [dict(x, name=_name(names, x['id'])) for x in shops.values()]


def _heroes(out, s, units, names):
    src = {}

    def add(ident, how):
        if ident and ident[:1].isupper():
            src.setdefault(ident, [])
            if how not in src[ident]:
                src[ident].append(how)
    for u in s['placed_units']:
        for ident in _ids((units.get(u['id']) or {}).get('sellunits')):
            add(ident, 'Sold by %s' % _name(names, u['id']))
        add(u['id'], 'On the map (%s)' % u['owner'])
    by = {}
    for r in s['created_units']:
        by.setdefault(r['id'], []).append(r)
    for ident, rows in by.items():
        add(ident, 'Created by ' + (_places(rows) or 'the script'))
    rows = []
    for ident, how in src.items():
        row = units.get(ident) or {}
        abilities = _ids(row.get('heroabillist'))
        if ident not in units and ident not in names:
            continue
        rows.append({'id': ident, 'name': _name(names, ident), 'sources': how,
                     'abilities': [_name(names, x) for x in abilities]})
    out['heroes'] = sorted(rows, key=lambda r: r['name'].lower())


def _pins(out, s, units, names):
    x0, y0, x1, y1 = out['bounds']
    pins = out['pins']

    def pin(title, kind, point, detail=''):
        x, y = point
        if x0 <= x <= x1 and y0 <= y <= y1:
            pins.append({'title': title, 'kind': kind, 'x': round(x, 1), 'y': round(y, 1), 'detail': detail})
    for u in s['placed_units']:
        row = units.get(u['id']) or {}
        if _ids(row.get('sellitems')) or _ids(row.get('sellunits')) or _ids(row.get('makeitems')):
            pin(_name(names, u['id']), 'Shop', u['point'], u['owner'])
        elif u['id'][:1].isupper():
            pin(_name(names, u['id']), 'Hero', u['point'], u['owner'])
        elif u['drops']:
            items = sorted({_name(names, d['item']) for g in u['drops'] for d in g if d['item']})
            pin(_name(names, u['id']), 'Drops items', u['point'], ', '.join(items[:6]))
    for it in s['placed_items']:
        pin(_name(names, it['id']), 'Item', it['point'])
    rects = dict((r['id'], r['bounds']) for r in s['regions'])
    seen = {}
    for w in s['watched']:
        seen.setdefault(w['region'], []).append(w)
    for rid, rows in seen.items():
        b = rects.get(rid)
        if b:
            pin(rid[7:].replace('_', ' '), 'Trigger region', ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), _places(rows))


COVERAGE = ('quests', 'recipes', 'items', 'shops', 'heroes', 'commands', 'dialogs', 'difficulty', 'pins')
SECTION_OF = {'quests': 'quests', 'recipes': 'items', 'items': 'items', 'shops': 'items', 'heroes': 'heroes',
              'commands': 'modes', 'dialogs': 'modes', 'difficulty': 'modes', 'pins': 'atlas'}


def coverage(d):
    return dict((k, len(d.get(k) or [])) for k in COVERAGE)


def _e(x):
    return html.escape(str(x), quote=True)


def _table(title, cols, rows, empty='Nothing found in the script.'):
    s = '<section><h2>%s</h2>' % _e(title)
    if not rows:
        return s + '<p class="none">%s</p></section>' % _e(empty)
    head = ''.join('<th>%s</th>' % _e(c) for c in cols)
    body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % _e(v).replace('\n', '<br>') for v in r) for r in rows)
    return s + '<div class="scroll"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></section>' % (
        head, body)


PAGE = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>@@TITLE@@ - player guide</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{max-width:72rem;margin:auto;padding:1.3rem;background:#11181c;
color:#e8f0ee;font:16px/1.5 system-ui,sans-serif}header{border-bottom:1px solid #536363;padding-bottom:1rem}
h1{font-size:clamp(1.7rem,5vw,3rem);margin:.2em 0}h2{color:#aeebc5}input,button,select{font:inherit;padding:.35rem .55rem}
section{margin-block:2rem}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:.92em}
th,td{text-align:left;vertical-align:top;padding:.45rem;border-bottom:1px solid #435352}th{background:#263534}
.none{color:#93a5a2}#viewport{overflow:auto;width:min(100%,40rem);aspect-ratio:1;margin-top:.6rem;
border:1px solid #617370}#map{position:relative;width:100%;height:100%;background:#172a2c}
#map img,#pins{position:absolute;inset:0;width:100%;height:100%}#map img{image-rendering:pixelated}
#map.grid{background-image:linear-gradient(#2c4245 1px,transparent 1px),linear-gradient(90deg,#2c4245 1px,transparent 1px);
background-size:10% 10%}.pin{position:absolute;transform:translate(-50%,-50%);border:1px solid #fff;padding:0;
width:.8rem;height:.8rem;border-radius:100%;background:#e8b36b;cursor:pointer}.pin[data-kind="Shop"]{background:#8ee9a5}
.pin[data-kind="Hero"]{background:#ff8f8f}.pin[data-kind="Trigger region"]{background:#c9b6ff}
.pin[data-kind="Item"]{background:#7dd5ff}#places button{display:block;margin:.2rem 0;text-align:left}
footer{margin-top:3rem;color:#93a5a2;font-size:.85em}[hidden]{display:none!important}
</style></head><body><header><small>PLAYER GUIDE</small><h1>@@TITLE@@</h1>
<label for="search">Search the guide</label> <input id="search" type="search" placeholder="Name, raw code or word">
<p id="found" role="status"></p></header>@@ATLAS@@<main>@@BODY@@</main>
<footer>Read from the map's own script and data by Devo's Map Doctor. Nothing here was played: check before you trust a
route.</footer><script id="pin-data" type="application/json">@@PINS@@</script><script>
const q=document.querySelector('#search');const rows=[...document.querySelectorAll('tbody tr')].map(r=>[r,r.textContent.toLowerCase()]);
q.oninput=()=>{const v=q.value.trim().toLowerCase();let n=0;for(const [r,t] of rows){r.hidden=!!v&&!t.includes(v);if(!r.hidden)n++}
document.querySelector('#found').textContent=v?n+' matching rows':''};
const map=document.querySelector('#map');if(map){const [[xmin,ymin,xmax,ymax],all]=JSON.parse(document.querySelector('#pin-data').textContent);
const pins=document.querySelector('#pins'),places=document.querySelector('#places'),kind=document.querySelector('#kind'),picked=document.querySelector('#picked');let zoom=1;
const side=Math.max(xmax-xmin,ymax-ymin),dx=(side-(xmax-xmin))/2,dy=(side-(ymax-ymin))/2;
function draw(){pins.replaceChildren();places.replaceChildren();for(const r of all){if(kind.value&&kind.value!==r.kind)continue;
const show=()=>{picked.textContent=r.title+' - '+r.kind+(r.detail?' - '+r.detail:'')+' ('+r.x+', '+r.y+')'};
const b=document.createElement('button');b.className='pin';b.dataset.kind=r.kind;b.style.left=(r.x-xmin+dx)/side*100+'%';
b.style.top=(ymax-r.y+dy)/side*100+'%';b.title=r.title;b.setAttribute('aria-label',r.title+', '+r.kind);b.onclick=show;pins.append(b);
const l=document.createElement('button');l.textContent=r.kind+': '+r.title;l.onclick=()=>{show();b.focus()};places.append(l)}}
kind.onchange=draw;function resize(d){zoom=Math.min(6,Math.max(1,zoom+d));map.style.width=map.style.height=zoom*100+'%'}
document.querySelector('#plus').onclick=()=>resize(.5);document.querySelector('#minus').onclick=()=>resize(-.5);draw()}
</script></body></html>
'''


def render(d):
    secs = set(d.get('sections') or SECTIONS)
    body = ''
    if 'quests' in secs:
        body += _table('Quests', ['Quest', 'Kind', 'Description', 'Objectives'],
                       [(q['title'] or '(no title)', q['kind'], q['description'],
                         '\n'.join('- ' + o for o in q['objectives'])) for q in d['quests']])
    if 'items' in secs:
        body += _table('Recipes', ['Result', 'Ingredients', 'Also needs', 'Where'],
                       [(' + '.join(_amount(i) + _label(i) for i in r['results']),
                         ' + '.join(_amount(i) + _label(i) for i in r['ingredients']), _needs(r), r.get('where') or '')
                        for r in d['recipes']])
        body += _table('Shops', ['Shop', 'On the map', 'Sells'],
                       [(s['name'], s['count'], ', '.join(_name(d.get('names') or {}, x) for x in s['items']))
                        for s in d['shops']])
        body += _table('Where items come from', ['Item', 'From'],
                       [(i['name'], '\n'.join(i['sources'])) for i in d['items']])
    if 'heroes' in secs:
        body += _table('Heroes', ['Hero', 'Where', 'Abilities it learns'],
                       [(h['name'], '\n'.join(h['sources']), ', '.join(h['abilities']) or 'none listed') for h in
                        d['heroes']])
    if 'modes' in secs:
        body += _table('Chat commands', ['Command', 'Match', 'Trigger'],
                       [(c['text'], 'exact' if c['exact'] else 'contains', c['trigger']) for c in d['commands']])
        body += _table('Choices (dialogs)', ['Dialog', 'Buttons', 'Trigger'],
                       [(x['title'] or '(no title)', '\n'.join(x['buttons']), x['trigger']) for x in d['dialogs']])
        body += _table('Where the game difficulty is read', ['Trigger', 'Script'],
                       [(x['trigger'], x['code']) for x in d['difficulty']])
    atlas = ''
    if 'atlas' in secs and d.get('bounds'):
        pic = '<img alt="The minimap" src="data:image/png;base64,%s">' % d['image'] if d.get('image') else ''
        kinds = ''.join('<option>%s</option>' % _e(k) for k in sorted({p['kind'] for p in d['pins']}))
        atlas = (
            '<section id="atlas"><h2>Map</h2><label>Show <select id="kind"><option value="">Every place</option>%s'
            '</select></label> <button id="plus" aria-label="Zoom in">+</button> <button id="minus" '
            'aria-label="Zoom out">-</button><div id="viewport"><div id="map"%s>%s<div id="pins"></div></div></div>'
            '<p id="picked" aria-live="polite">Pick a pin. Places are approximate.</p><details><summary>Every place'
            '</summary><div id="places"></div></details></section>'
        ) % (kinds, '' if pic else ' class="grid"', pic)
    pins = json.dumps([d.get('bounds') or [0, 0, 1, 1], d.get('pins') or []], ensure_ascii=False,
                      allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    fill = {'TITLE': _e(d['title']), 'ATLAS': atlas, 'BODY': body, 'PINS': pins}
    return re.sub(r'@@(TITLE|ATLAS|BODY|PINS)@@', lambda m: fill[m.group(1)], PAGE)


def _label(it):
    return '%s (%s)' % (it.get('name') or '?', it.get('id_text') or it.get('id'))


def _amount(it):
    n = it.get('count')
    return 'all of ' if n is None else ('%dx ' % n if n > 1 else '')


def _needs(r):
    out = []
    if r.get('gold'):
        out.append('%d gold' % r['gold'])
    if r.get('lumber'):
        out.append('%d lumber' % r['lumber'])
    out += ['%s%s (kept)' % (_amount(i), _label(i)) for i in r.get('kept') or []]
    if r.get('level'):
        out.append('level %d' % r['level'])
    if r.get('chance') and r['chance'] != 100:
        out.append('%g%% chance' % r['chance'])
    return ', '.join(out)


def review(d):
    out = ['# Guide review: %s' % d['title'], '', 'Read from the script and the data of the map; nothing was played.',
           '']
    if d.get('error'):
        out += ['**Not made:** %s' % d['error'], '']
    out += ['## Found', '']
    secs = set(d.get('sections') or SECTIONS)
    for k, n in coverage(d).items():
        if SECTION_OF[k] in secs:
            out.append('- %s: %d' % (k.capitalize(), n))
    if d.get('warnings'):
        out += ['', '## Warnings', ''] + ['- %s' % w for w in d['warnings']]
    nameless = sorted({i['id'] for i in d.get('items') or [] if i['name'] == i['id']})
    out += ['', '## Check by hand before you publish', '',
            '- A quest, a hero or a shop the triggers hide or unlock later shows here as if it were always there.',
            '- An item, a unit or a command whose raw code the script computes (a table, a save code, a random '
            'pick) is not seen.',
            '- Places are the points the editor wrote; a region shows its center.',
            '']
    if 'items' in secs:
        out.insert(-1, '- Items without a name: ' + (', '.join(nameless[:40]) or 'none') +
                   (' ...' if len(nameless) > 40 else ''))
    return '\n'.join(out)
