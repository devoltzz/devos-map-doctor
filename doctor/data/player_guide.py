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
SYSTEM_ABILITIES = frozenset(('Amov', 'Aatk', 'AInv', 'AIi1', 'AIi2', 'AIi3', 'AIi4', 'AIi6', 'Avul', 'Aloc', 'Apit',
                              'Aneu', 'Ane2', 'Asid', 'Asud', 'Aall', 'Adro', 'Abdt', 'Aawa', 'Arev', 'Ahrl', 'Aeth',
                              'Abds', 'Abun', 'Argd', 'Sch2', 'Sch3', 'Sch5', 'Amil', 'Ahar', 'Aloa', 'Atdg', 'Atwa'))
CAMP_RANGE = 640

_ID = r"(?:'([^'\\]{4})'|FourCC\(\s*[\"']([^\"']{4})[\"']\s*\))"
_STR = r'"((?:\\.|[^"\\])*)"'
_NUM = r'(-?\s*(?:\d+(?:\.\d*)?|\.\d+))'
_CALL = r'(?<![\w.:])'
RX_FUNC = re.compile(r'^\s*(?:local\s+)?function\s+([\w.:]+)')
RX_TRIG = re.compile(r'^(?:Trig_(\w+?)_?(?:Actions|Conditions|Func\d+\w*)|InitTrig_(\w+))$')
_ARG = r'("(?:\\.|[^"\\])*"|[A-Za-z_]\w*)'
RX_QUEST_BJ = re.compile(r'\bCreateQuestBJ\(\s*([\w.]+)\s*,\s*' + _ARG + r'\s*,\s*' + _ARG)
RX_QUEST_NEW = re.compile(r'(?:set\s+|local\s+(?:quest\s+)?)?([\w.\[\]]+)\s*=\s*CreateQuest\(\s*\)')
RX_QUEST_LAST = re.compile(r'(?:set\s+|local\s+(?:quest\s+)?)?([\w.\[\]]+)\s*=\s*GetLastCreatedQuestBJ\(\s*\)')
RX_QUEST_SET = re.compile(r'\bQuestSet(Title|Description)\(\s*([\w.\[\]]+)\s*,\s*' + _ARG)
RX_QUEST_REQ = re.compile(r'\bQuestSetRequired\(\s*([\w.\[\]]+)\s*,\s*(true|false)')
RX_QITEM_BJ = re.compile(r'\bCreateQuestItemBJ\(\s*([\w.\[\]]+(?:\(\s*\))?)\s*,\s*' + _ARG)
RX_QITEM_NEW = re.compile(r'(?:set\s+|local\s+(?:questitem\s+)?)?([\w.\[\]]+)\s*=\s*QuestCreateItem\(\s*([\w.\[\]]+)')
RX_QITEM_SET = re.compile(r'\bQuestItemSetDescription\(\s*([\w.\[\]]+)\s*,\s*' + _ARG)
RX_STR_SET = re.compile(r'^(?:set\s+|local\s+string\s+)(\w+)\s*=\s*(.+)$')
RX_STR_PART = re.compile(r'\s*(?:"((?:\\.|[^"\\])*)"|(\w+))\s*(?:\+|$)')
CREATE_ARGS = {'CreateUnit': (0, 1, 2, 3, None), 'BlzCreateUnitWithSkin': (0, 1, 2, 3, None),
               'CreateUnitAtLoc': (0, 1, None, None, 2), 'CreateUnitAtLocSaveLast': (0, 1, None, None, 2),
               'CreateNUnitsAtLoc': (2, 1, None, None, 3)}
RX_CREATE_UNIT = re.compile(_CALL + r'(BlzCreateUnitWithSkin|CreateUnitAtLocSaveLast|CreateUnitAtLoc|CreateNUnitsAtLoc|'
                            r'CreateUnit)\s*\(')
REGISTER_ARGS = {'TriggerRegisterUnitInRangeSimple': (2, None), 'TriggerRegisterUnitInRange': (1, None),
                 'TriggerRegisterUnitEvent': (1, 2), 'TriggerRegisterUnitEventSimple': (1, 2)}
RX_REGISTER = re.compile(_CALL + r'(TriggerRegisterUnitInRangeSimple|TriggerRegisterUnitInRange|'
                         r'TriggerRegisterUnitEventSimple|TriggerRegisterUnitEvent)\s*\(')
HOSTILE = ('Neutral hostile',)
CONTACT_EVENTS = {'EVENT_UNIT_SELL_ITEM': 'sells an item', 'EVENT_UNIT_SELL': 'sells a unit'}
RX_ITEM_CALL = re.compile(_CALL + r'(BlzCreateItemWithSkin|CreateItemLoc|CreateItem|UnitAddItemByIdSwapped|'
                          r'UnitAddItemToSlotById|UnitAddItemById|AddItemToAllStockBJ|AddItemToAllStock|'
                          r'AddItemToStockBJ|AddItemToStock)\s*\(')
STOCK_CALLS = ('AddItemToStock', 'AddItemToAllStock', 'AddItemToStockBJ', 'AddItemToAllStockBJ')
RX_UNIT_STOCK = re.compile(_CALL + r'(AddUnitToStockBJ|AddUnitToStock)\s*\(')
ITEM_PLACING = ('CreateAllItems', 'CreateItems')
RX_DROP_FN = re.compile(r'^(?:Unit\d+|ItemTable\d+)_DropItems$')
RX_DROP_ADD = re.compile(r'\bRandomDistAddItem\(\s*(.+?)\s*,\s*(\d+)\s*\)')
RX_DROP_RANDOM = re.compile(r'\bChooseRandomItemEx\(\s*(ITEM_TYPE_\w+)\s*,\s*(-?\d+)')
RX_DROP_HOOK = re.compile(r'\bTriggerAddAction\(\s*[\w.\[\]]+\s*,\s*(?:function\s+)?(\w+)')
RX_RECT = re.compile(r'(?:set\s+)?(gg_rct_\w+)\s*=\s*Rect\(\s*' + r'\s*,\s*'.join([_NUM] * 4))
RX_ENTER = re.compile(r'\bTriggerRegister(?:Enter|Leave)Rect(?:Simple)?\(\s*([\w.\[\]]+)\s*,\s*(gg_rct_\w+)')
RX_CHAT = re.compile(r'\bTriggerRegisterPlayerChatEvent\(\s*([\w.\[\]]+)\s*,\s*[^,]+?\s*,\s*' + _STR +
                     r'\s*,\s*(true|false)')
RX_CHAT_CMP = re.compile(r'GetEventPlayerChatString\(\s*\)\s*[!=~]=\s*' + _STR + '|' + _STR +
                         r'\s*[!=~]=\s*GetEventPlayerChatString\(\s*\)')
RX_CHAT_SUB = re.compile(r'SubString(?:BJ)?\(\s*GetEventPlayerChatString\(\s*\)\s*,\s*[01]\s*,\s*\d+\s*\)\s*[!=~]=\s*'
                         + _STR)
RX_DIALOG_CALL = re.compile(_CALL + r'(DialogSetMessage(?:BJ)?|DialogAdd(?:Quit)?Button(?:WithHotkey)?(?:BJ)?)\s*\(')
RX_CAMERA = re.compile(r'\bSetCameraBounds\(\s*' + _NUM + r'\s*\+\s*GetCameraMargin\(CAMERA_MARGIN_LEFT\)\s*,\s*' + _NUM
                       + r'\s*\+\s*GetCameraMargin\(CAMERA_MARGIN_BOTTOM\)\s*,\s*' + _NUM
                       + r'\s*-\s*GetCameraMargin\(CAMERA_MARGIN_RIGHT\)\s*,\s*' + _NUM)
RX_COLOR = re.compile(r'\|c[0-9a-fA-F]{8}|\|r', re.I)
RX_ID_ONLY = re.compile(_ID + r'$')
RX_CODE_TOKEN = re.compile(r"""\s*(?:'((?:\\.|[^'\\])*)'|FourCC\(\s*["']([^"']{4})["']\s*\)|\$([0-9A-Fa-f]+)|"""
                           r"""0[xX]([0-9A-Fa-f]+)|(\d+)|([-+()]))\s*""")
RX_NUMBER = re.compile(_NUM + r'$')
RX_LITERAL = re.compile(_STR + r'$')
RX_RECT_CENTER = re.compile(r'GetRectCenter([XY])?\(\s*(gg_rct_\w+)\s*\)$')
RX_LOCATION = re.compile(r'Location\(\s*' + _NUM + r'\s*,\s*' + _NUM + r'\s*\)$')
RX_PLAYER = re.compile(r'(Converted)?Player\(([\w$]+)\)$')
RX_PLAYER_VAR = re.compile(r'^(?:set\s+|local\s+player\s+)(\w+)\s*=\s*((?:Converted)?Player\(\s*[\w$]+\s*\))\s*$')
RX_LOCAL = re.compile(r'^local\s+(\w+)\s+(?:array\s+)?(\w+)\s*(=.*)?$')
RX_LUA_LOCAL = re.compile(r'^local\s+(\w+)\s*(=.*)?$')
RX_TARGET = re.compile(r'([\w.\[\]]+)\s*=\s*$')
RX_YD_SAVE = re.compile(r'\bSaveUnitHandle\(\s*([^,()]+?)\s*,\s*(.+?)\s*,\s*([^,()]+?)\s*,\s*$')
RX_COPY = re.compile(r'^set\s+([\w.\[\]]+)\s*=\s*(\w+)\s*$')
RX_LAST_UNIT = re.compile(r'^set\s+([\w.\[\]]+)\s*=\s*(?:GetLastCreatedUnit\(\s*\)|bj_lastCreatedUnit)\s*$')
RX_GG_TRG = re.compile(r'gg_trg_(\w+)$')
RX_ASSIGN = re.compile(r'^(?:set\s+)?([A-Za-z_]\w*)\s*(?:\[\s*([^\[\]=]+?)\s*\])?\s*=(?!=)\s*(.+?)\s*;?$')
RX_REF = re.compile(r'^([A-Za-z_]\w*)(?:\[(.+)\])?$')
RX_PERIODIC = re.compile(r'\bTriggerRegisterTimerEvent(?:Periodic\(\s*([\w.\[\]]+)\s*,\s*' + _NUM + r'\s*\)|\(\s*'
                         r'([\w.\[\]]+)\s*,\s*' + _NUM + r'\s*,\s*true\s*\))')
RX_TIMER_START = re.compile(r'\bTimerStart\(\s*[^,]+,\s*' + _NUM + r'\s*,\s*true\s*,\s*function\s+(\w+)\s*\)')
RX_QITEM_LAST = re.compile(r'(?:set\s+)?([\w.\[\]]+)\s*=\s*GetLastCreatedQuestItemBJ\(\s*\)')
RX_QUEST_STATE = re.compile(r'\bQuest(Item)?Set(Completed|Failed|Discovered)(?:BJ)?\(\s*([\w.\[\]]+)\s*,\s*true\b')
RX_TYPE_CMP = re.compile(r'GetUnitTypeId\(\s*(.+?)\s*\)\s*==\s*(\'[^\']{4}\'|FourCC\(\s*["\'][^"\']{4}["\']\s*\)|'
                         r'\$[0-9A-Fa-f]+|\d+)')
RX_ADD_ABILITY = re.compile(_CALL + r'(UnitAddAbilityBJ|UnitAddAbility|UnitRemoveAbilityBJ|UnitRemoveAbility)\s*\(')
RX_IF = re.compile(r'^(else)?if\b(.*)\bthen$')
RX_ENUM_TYPE = re.compile(
    r'\bForGroup(?:BJ)?\(\s*(?:GetUnitsOfTypeIdAll|GetUnitsOfPlayerAndTypeId\([^,()]+(?:\([^()]*\))?)'
    r'\s*,?\s*\(?\s*(\'[^\']{4}\'|FourCC\(\s*["\'][^"\']{4}["\']\s*\)|\d+)\s*\)\s*,\s*function\s+'
    r'(\w+)\s*\)'
)
RX_GG_UNIT = re.compile(r'gg_unit_(.{4})_\d+$')
TRICK_ABILITIES = frozenset(('Amrf', 'Arav'))
QUEST_STATES = {'discovered_by': 'Discovered', 'objective_by': 'An objective completed', 'completed_by': 'Completed',
                'failed_by': 'Failed'}
SPAWN_HOW_MOST = 6
PLACING = re.compile(r'^(?:CreateUnitsForPlayer(\d+)|CreateBuildingsForPlayer(\d+)|CreateNeutral(Passive|Hostile)\w*|'
                     r'CreatePlayerUnits|CreatePlayerBuildings|CreateNeutralUnits|CreateUnits)$')
EDITOR_UNIT_LOCALS = frozenset(('integer unitID', 'real life'))
EDITOR_ITEM_LOCALS = frozenset(('integer itemID',))
NEUTRAL_NAMES = {'PLAYER_NEUTRAL_PASSIVE': 'Neutral passive', 'PLAYER_NEUTRAL_AGGRESSIVE': 'Neutral hostile',
                 'bj_PLAYER_NEUTRAL_VICTIM': 'Neutral', 'bj_PLAYER_NEUTRAL_EXTRA': 'Neutral'}
QUEST_KINDS = {'bj_QUESTTYPE_REQ_DISCOVERED': 'Required', 'bj_QUESTTYPE_REQ_UNDISCOVERED': 'Required, hidden',
               'bj_QUESTTYPE_OPT_DISCOVERED': 'Optional', 'bj_QUESTTYPE_OPT_UNDISCOVERED': 'Optional, hidden',
               '0': 'Required', '1': 'Required, hidden', '2': 'Optional', '3': 'Optional, hidden'}
GAME_UNIT_FILES = ('units\\unitabilities.slk',) + tuple('units\\%sunitfunc.txt' % r for r in (
    'campaign', 'human', 'neutral', 'nightelf', 'orc', 'undead'))
MAP_UNIT_FILES = ('Units\\UnitAbilities.slk',) + tuple('Units\\%sUnit%s.txt' % (r, k) for k in ('Func', 'Strings')
                                                        for r in ('Campaign', 'Human', 'Neutral', 'NightElf', 'Orc',
                                                                  'Undead'))
FIELDS = {'uhab': 'heroabillist', 'usei': 'sellitems', 'useu': 'sellunits', 'umki': 'makeitems'}
_GAME = None


def _nothing(*_a):
    pass


def _id(m, i=1):
    return m.group(i) or m.group(i + 1)


def _ids(value):
    return [x for x in re.split(r'[\s,"]+', value or '') if len(x) == 4 and x != '_']


def _spaced(name):
    return re.sub(r'\s+', ' ', (name or '').replace('_', ' ')).strip() or (name or '')


def _trigger(fn):
    m = RX_TRIG.match(fn or '')
    return _spaced(m.group(1) or m.group(2)) if m else (fn or '')


def _float(x):
    return float(x.replace(' ', '').rstrip('.') or 0)


class Text(object):
    def __init__(self, wts):
        self.wts = wts
        self.missing = set()

    def _get(self, m):
        n = int(m.group(1))
        if n in self.wts:
            return self.wts[n]
        self.missing.add(n)
        return ''

    def __call__(self, s):
        s = re.sub(r'\\(.)', lambda m: {'n': '\n', 'r': '', 't': ' '}.get(m.group(1), m.group(1)), s or '')
        s = re.sub(r'TRIGSTR_(\d+)', self._get, s)
        s = s.replace('|n', '\n').replace('|N', '\n')
        if re.search('[\udc80-\udcff]', s):
            s = s.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace').replace('�', '')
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


def _code(arg, known=None):
    a = (arg or '').strip()
    m = RX_ID_ONLY.match(a)
    if m and _id(m).isascii():
        return _id(m)
    if not a or len(a) > 200:
        return None
    expr, p = [], 0
    while p < len(a):
        m = RX_CODE_TOKEN.match(a, p)
        if not m:
            return None
        p = m.end()
        if m.group(1) is not None:
            raw = m.group(1).encode('utf-8', 'surrogateescape')
            if not 1 <= len(raw) <= 4:
                return None
            v = 0
            for c in raw:
                v = v * 256 + (c - 256 if c > 127 else c)
            expr.append('(%d)' % v)
        elif m.group(2) is not None:
            expr.append(str(int.from_bytes(m.group(2).encode('latin-1', 'replace'), 'big')))
        elif m.group(3) is not None or m.group(4) is not None:
            expr.append(str(int(m.group(3) or m.group(4), 16)))
        elif m.group(5) is not None:
            expr.append(m.group(5))
        elif m.group(6):
            expr.append(m.group(6))
    try:
        v = eval(' '.join(expr), {'__builtins__': {}}, {})
    except Exception:
        return None
    if not isinstance(v, int):
        return None
    b = (v & 0xFFFFFFFF).to_bytes(4, 'big')
    if all(0x21 <= c <= 0x7e for c in b):
        return b.decode('ascii')
    s = b.decode('latin-1')
    return s if known and s in known else None


def _is_hero(ident, units):
    if ident.isascii() and ident.isalnum():
        return ident[:1].isupper()
    root = (units.get(ident) or {}).get('base') or ''
    return root.isascii() and root.isalnum() and root[:1].isupper()


def _shown(ident):
    if len(ident) != 4 or all(0x21 <= ord(c) <= 0x7e for c in ident):
        return ident
    return '#%08X' % int.from_bytes(ident.encode('latin-1', 'replace'), 'big')


def _int(v):
    v = (v or '').strip()
    try:
        if v[:1] == '$':
            return int(v[1:], 16)
        return int(v, 16) if v[:2].lower() == '0x' else int(v)
    except ValueError:
        return None


def _slot(n, base):
    if n == base + 3:
        return 'Neutral passive'
    if n == base:
        return 'Neutral hostile'
    if base < n < base + 3:
        return 'Neutral'
    return 'Player %d' % (n + 1) if 0 <= n < base else ''


def _owner(arg, players, base):
    a = re.sub(r'\s+', '', arg or '')
    a = players.get(a, a)
    m = RX_PLAYER.match(a)
    if not m:
        return ''
    if m.group(2) in NEUTRAL_NAMES:
        return NEUTRAL_NAMES[m.group(2)]
    n = _int(m.group(2))
    return '' if n is None else _slot(n - 1 if m.group(1) else n, base)


def _coord(arg):
    a = (arg or '').strip()
    if RX_NUMBER.match(a):
        return _float(a)
    m = RX_RECT_CENTER.match(a)
    return ('at', m.group(2)) if m and m.group(1) else None


def _place(x, y, loc):
    if loc is not None:
        a = loc.strip()
        m = RX_RECT_CENTER.match(a)
        if m and not m.group(1):
            return None, m.group(2)
        m = RX_LOCATION.match(a)
        if m:
            return [_float(m.group(1)), _float(m.group(2))], None
        return None, None
    cx, cy = _coord(x), _coord(y)
    if isinstance(cx, float) and isinstance(cy, float):
        return [cx, cy], None
    if isinstance(cx, tuple) and cx == cy:
        return None, cx[1]
    return None, None


def _literal(arg, clean):
    m = RX_LITERAL.match((arg or '').strip())
    return clean(m.group(1)) if m else None


def _trigger_of(trig, fn):
    m = RX_GG_TRG.match(re.sub(r'\s+', '', trig or ''))
    return _spaced(m.group(1)) if m else _trigger(fn)


def _calls(rx, t):
    from doctor.viewers import map_card
    for m in rx.finditer(t):
        args = map_card._args(t, m.end() - 1)
        if args is not None:
            yield m.group(1), args, m.start()


def scan(text, clean, base=None, units=None, known=None):
    units = units or {}
    out = {k: [] for k in ('quests', 'placed_units', 'placed_items', 'drops', 'given', 'stock', 'created_units',
                           'scripted_units', 'contacts', 'regions', 'watched', 'commands', 'compared', 'dialogs',
                           'difficulty', 'unit_stock', 'spawned', 'hero_abilities')}
    out['camera'] = None
    if base is None:
        base = 12 if (re.search(r'Player\(\s*1[2-5]\s*\)', text) and not
                      re.search(r'Player\(\s*(?:1[6-9]|2[0-7])\s*\)', text)) else 24
    fn = ''
    qvar, qitems, last_q = {}, {}, None
    last_unit = None
    drop_tables, drop_cur, drop_named = {}, None, False
    dialogs = {}
    gvars = {}
    flocal, fnames, players, last_rec = {}, set(), {}, None
    assign = {}
    gplayers = {}
    periodic = {}
    qglobal, qiglobal, qstate, last_qi = {}, {}, [], None
    cmps, stack, removed, enum_type, last_code = {}, [], set(), {}, None
    jass_like = 'endfunction' in text
    svals = {}

    def sv(arg):
        if arg is None:
            return None
        if arg[:1] == '"':
            return arg[1:-1]
        return svals.get(arg)

    def title_id(q, raw):
        if q is not None and not q['title']:
            mm = re.search(r'TRIGSTR_\d+', raw or '')
            if mm:
                q['title_id'] = mm.group(0)

    def keep_q(name, q, table, glob):
        table[name] = q
        if name not in fnames:
            glob[name] = q

    def quest(title='', description='', kind='', line=0):
        q = {'title': title, 'description': description, 'kind': kind, 'objectives': [], 'line': line,
             'trigger': _trigger(fn)}
        out['quests'].append(q)
        return q

    def bind(name, rec):
        if name in fnames:
            flocal[name] = rec
        else:
            gvars[name] = rec
            if rec is not None and name.startswith('gg_unit_'):
                rec.setdefault('var', name)

    for n, line in enumerate(text.splitlines(), 1):
        t = line.strip()
        if not t or t.startswith(('//', '--')):
            continue
        m = RX_FUNC.match(t)
        if m:
            fn = m.group(1)
            qvar, qitems, last_unit = {}, {}, None
            stack, last_code, svals = [], None, {}
            flocal, fnames, players, last_rec = {}, set(), {}, None
            drop_named = bool(RX_DROP_FN.match(fn))
            drop_cur = [] if drop_named else None
            if drop_cur is not None:
                drop_tables[fn] = [drop_cur]
            continue
        if t.startswith('local '):
            m = RX_LOCAL.match(t)
            if m:
                fnames.add(m.group(2))
                if m.group(3) is None:
                    fnames.add(m.group(1) + ' ' + m.group(2))
            else:
                m = RX_LUA_LOCAL.match(t)
                if m:
                    fnames.add(m.group(1))
        if 'Player(' in t:
            m = RX_PLAYER_VAR.match(t)
            if m:
                players[m.group(1)] = re.sub(r'\s+', '', m.group(2))
                if m.group(1) not in fnames and t.startswith('set '):
                    gplayers.setdefault(m.group(1), set()).add(players[m.group(1)])
        if '=' in t and not t.startswith(('local ', 'return', 'if', 'elseif', 'call ')):
            m = RX_ASSIGN.match(re.sub(r'\s*//.*$', '', t) if '"' not in t else t)
            if m and m.group(1) not in fnames and m.group(1) != 'set':
                v = re.sub(r'\s+', '', m.group(3))
                if re.match(r'[A-Za-z_]\w*$', v) or _code(v, known):
                    assign.setdefault(m.group(1), []).append(
                        (re.sub(r'\s+', '', m.group(2)) if m.group(2) is not None else None, v))
        if '=' in t and t.startswith(('set ', 'local string ')):
            m = RX_STR_SET.match(t)
            if m and ('"' in m.group(2) or m.group(1) in svals):
                svals[m.group(1)] = _concat(m.group(2), m.group(1), svals)
        if 'Quest' in t:
            m = RX_QUEST_BJ.search(t)
            if m:
                a, b = sv(m.group(2)), sv(m.group(3))
                last_q = quest(clean(a or ''), clean(b or ''), QUEST_KINDS.get(m.group(1), ''), n)
                title_id(last_q, a)
            m = RX_QUEST_NEW.search(t)
            if m:
                last_q = quest(line=n)
                keep_q(m.group(1), last_q, qvar, qglobal)
            m = RX_QUEST_LAST.search(t)
            if m and last_q is not None:
                keep_q(m.group(1), last_q, qvar, qglobal)
            m = RX_QUEST_SET.search(t)
            q = m and (qvar.get(m.group(2)) or qglobal.get(m.group(2)))
            if q and sv(m.group(3)) is not None:
                q['title' if m.group(1) == 'Title' else 'description'] = clean(sv(m.group(3)))
                if m.group(1) == 'Title':
                    title_id(q, sv(m.group(3)))
            m = RX_QUEST_REQ.search(t)
            q = m and (qvar.get(m.group(1)) or qglobal.get(m.group(1)))
            if q:
                q['kind'] = 'Required' if m.group(2) == 'true' else 'Optional'
            m = RX_QITEM_BJ.search(t)
            if m:
                q = qvar.get(m.group(1), last_q if 'GetLastCreatedQuestBJ' in m.group(1) or m.group(1) not in qvar
                             else None)
                if q is None:
                    q = qglobal.get(m.group(1)) or last_q or quest('', '', '', n)
                if sv(m.group(2)) is not None:
                    q['objectives'].append(clean(sv(m.group(2))))
                last_qi = q
            m = RX_QITEM_LAST.search(t)
            if m and last_qi is not None:
                keep_q(m.group(1), last_qi, qitems, qiglobal)
            m = RX_QITEM_NEW.search(t)
            if m:
                last_qi = qvar.get(m.group(2)) or qglobal.get(m.group(2)) or last_q
                keep_q(m.group(1), last_qi, qitems, qiglobal)
            m = RX_QITEM_SET.search(t)
            if m and qitems.get(m.group(1)) is not None and sv(m.group(2)) is not None:
                qitems[m.group(1)]['objectives'].append(clean(sv(m.group(2))))
            for m in RX_QUEST_STATE.finditer(t):
                item, var = bool(m.group(1)), re.sub(r'\s+', '', m.group(3))
                qstate.append((item, var, m.group(2), _trigger(fn), (qitems if item else qvar).get(var)))
        if drop_cur is None and ('RandomDistAddItem' in t or 'RandomDistReset' in t) and fn:
            drop_cur = []
            drop_tables[fn] = [drop_cur]
        if drop_cur is not None:
            if 'RandomDistReset' in t and drop_cur:
                drop_cur = []
                drop_tables[fn].append(drop_cur)
            m = RX_DROP_ADD.search(t)
            if m:
                code = _code(m.group(1), known)
                drop_cur.append({'item': code if code else None, 'chance': int(m.group(2))})
            m = RX_DROP_RANDOM.search(t)
            if m:
                drop_cur.append({'item': None, 'random': '%s level %s' % (
                    m.group(1)[10:].replace('_', ' ').lower(), m.group(2)), 'chance': None})
            if drop_named:
                continue
        named = PLACING.match(fn)
        placing = bool(named) or EDITOR_UNIT_LOCALS <= fnames
        if 'Unit' in t:
            for name, args, start in _calls(RX_CREATE_UNIT, t):
                pi, ii, xi, yi, li = CREATE_ARGS[name]
                target = RX_TARGET.search(t[:start])
                rec = last_rec = None
                enough = len(args) > max(i for i in (pi, ii, xi, yi, li) if i is not None)
                code = _code(args[ii], known) if enough else None
                if enough and not placing:
                    many = _int(args[0]) if name == 'CreateNUnitsAtLoc' else 1
                    expr = re.sub(r'\s+', '', args[ii])
                    if code or (RX_REF.match(expr) and RX_REF.match(expr).group(1) not in fnames):
                        out['spawned'].append({'id': code, 'expr': None if code else expr, 'count': many,
                                               'owner': _owner(args[pi], players, base),
                                               'owner_arg': re.sub(r'\s+', '', args[pi]), 'trigger': _trigger(fn),
                                               'line': n})
                if not code:
                    if target:
                        bind(target.group(1), None)
                    continue
                last_code = code
                point, at = _place(args[xi] if xi is not None else None, args[yi] if yi is not None else None,
                                   args[li] if li is not None else None)
                if placing and point is not None and name in ('CreateUnit', 'BlzCreateUnitWithSkin'):
                    g = named.groups() if named else (None, None, None)
                    owner = (('Neutral ' + g[2].lower()) if g[2] else ('Player %d' % (int(g[0] or g[1]) + 1)
                                                                       if (g[0] or g[1]) else ''))
                    owner = owner or _owner(args[pi], players, base) or 'Player'
                    rec = last_unit = {'id': code, 'point': point, 'owner': owner, 'line': n, 'drops': None}
                    out['placed_units'].append(rec)
                elif not placing:
                    if _is_hero(code, units):
                        out['created_units'].append({'id': code, 'trigger': _trigger(fn), 'line': n})
                    if point is not None or at:
                        rec = {'id': code, 'point': point, 'at': at, 'owner': _owner(args[pi], players, base),
                               'line': n, 'drops': None, 'trigger': _trigger(fn), 'scripted': True}
                        out['scripted_units'].append(rec)
                last_rec = rec
                if target:
                    bind(target.group(1), rec)
                elif 'Handle(' in t[:start]:
                    m = RX_YD_SAVE.search(t[:start])
                    if m:
                        flocal[re.sub(r'\s+', '', 'LoadUnitHandle(%s,%s,%s)' % m.groups())] = rec
            if 'Register' in t and not placing:
                for name, args, _s in _calls(RX_REGISTER, t):
                    ui, ei = REGISTER_ARGS[name]
                    if len(args) <= max(ui, ei if ei is not None else 0):
                        continue
                    if ei is None:
                        event, strong = 'comes in range', True
                    else:
                        ev = args[ei].strip()
                        strong = ev in CONTACT_EVENTS
                        event = CONTACT_EVENTS.get(ev) or ev.replace('EVENT_UNIT_', '').replace('_', ' ').lower()
                    unit = re.sub(r'\s+', '', args[ui])
                    out['contacts'].append({'unit': unit, 'record': flocal.get(unit) or gvars.get(unit), 'event': event,
                                            'strong': strong,
                                            'trigger': _trigger_of(args[0], fn), 'line': n})
            if 'GetLastCreatedUnit' in t or 'bj_lastCreatedUnit' in t:
                m = RX_LAST_UNIT.match(t)
                if m and last_rec is not None:
                    bind(m.group(1), last_rec)
        if t.startswith('set ') and '(' not in t:
            m = RX_COPY.match(t)
            if m and m.group(2) in flocal:
                bind(m.group(1), flocal[m.group(2)])
        if placing and 'TriggerAddAction' in t:
            m = RX_DROP_HOOK.search(t)
            if m and last_unit is not None and (m.group(1) in drop_tables or RX_DROP_FN.match(m.group(1))):
                last_unit['drops'] = m.group(1)
        if 'ToStock' in t:
            for name, args, _s in _calls(RX_UNIT_STOCK, t):
                ui, ci = (1, 0) if name == 'AddUnitToStockBJ' else (0, 1)
                if len(args) <= max(ui, ci):
                    continue
                code = _code(args[ci], known)
                expr = re.sub(r'\s+', '', args[ci])
                if code or RX_REF.match(expr):
                    unit = re.sub(r'\s+', '', args[ui])
                    out['unit_stock'].append({'id': code, 'expr': None if code else expr, 'trigger': _trigger(fn),
                                              'line': n, 'unit': unit, 'fn': fn,
                                              'record': flocal.get(unit) or gvars.get(unit)})
        if 'Item' in t:
            if fn in ITEM_PLACING or EDITOR_ITEM_LOCALS <= fnames:
                for name, args, _s in _calls(RX_ITEM_CALL, t):
                    if name in ('CreateItem', 'BlzCreateItemWithSkin') and len(args) >= 3:
                        code, x, y = _code(args[0], known), _coord(args[1]), _coord(args[2])
                        if code and isinstance(x, float) and isinstance(y, float):
                            out['placed_items'].append({'id': code, 'point': [x, y], 'line': n})
            else:
                for name, args, _s in _calls(RX_ITEM_CALL, t):
                    code = next((c for c in (_code(x, known) for x in args[:2]) if c), None)
                    expr = None
                    if not code and name in STOCK_CALLS:
                        ci = 1 if name == 'AddItemToStock' else 0
                        expr = re.sub(r'\s+', '', args[ci]) if len(args) > ci else ''
                        if not RX_REF.match(expr):
                            expr = None
                    if not code and not expr:
                        continue
                    if name in STOCK_CALLS:
                        ui = 0 if name == 'AddItemToStock' else 1 if name == 'AddItemToStockBJ' else None
                        unit = re.sub(r'\s+', '', args[ui]) if ui is not None and len(args) > ui else None
                        out['stock'].append({'id': code, 'expr': expr, 'trigger': _trigger(fn), 'line': n,
                                             'unit': unit, 'fn': fn,
                                             'record': flocal.get(unit) or gvars.get(unit) if unit else None})
                    elif not placing:
                        out['given'].append({'id': code, 'trigger': _trigger(fn), 'line': n})
        if 'gg_rct_' in t:
            m = RX_RECT.search(t)
            if m:
                out['regions'].append({'id': m.group(1), 'bounds': [_float(m.group(i)) for i in range(2, 6)],
                                       'line': n})
            m = RX_ENTER.search(t)
            if m:
                out['watched'].append({'region': m.group(2), 'trigger': _trigger_of(m.group(1), fn), 'line': n})
        if 'ChatEvent' in t:
            m = RX_CHAT.search(t)
            if m:
                out['commands'].append({'text': clean(m.group(2)), 'exact': m.group(3) == 'true',
                                        'trigger': _trigger_of(m.group(1), fn), 'line': n})
        if 'GetEventPlayerChatString' in t and '"' in t:
            for m in RX_CHAT_CMP.finditer(t):
                out['compared'].append({'text': clean(m.group(1) if m.group(1) is not None else m.group(2)),
                                        'exact': None, 'match': 'compared', 'trigger': _trigger(fn), 'line': n})
            for m in RX_CHAT_SUB.finditer(t):
                out['compared'].append({'text': clean(m.group(1)), 'exact': None, 'match': 'starts with',
                                        'trigger': _trigger(fn), 'line': n})
        if 'Dialog' in t:
            for name, args, _s in _calls(RX_DIALOG_CALL, t):
                if len(args) < 2:
                    continue
                key = (fn, re.sub(r'\s+', '', args[0]))
                if name.startswith('DialogSetMessage'):
                    title = _literal(args[1], clean)
                    if title is not None:
                        d = dialogs[key] = {'title': title, 'buttons': [], 'trigger': _trigger(fn), 'line': n}
                        out['dialogs'].append(d)
                    continue
                label = next((x for x in (_literal(a, clean) for a in args[1:3]) if x is not None), None)
                if label is None:
                    continue
                d = dialogs.get(key)
                if d is None:
                    d = dialogs[key] = {'title': '', 'buttons': [], 'trigger': _trigger(fn), 'line': n}
                    out['dialogs'].append(d)
                d['buttons'].append(label)
        if 'TimerEvent' in t or 'TimerStart' in t:
            m = RX_PERIODIC.search(t)
            if m:
                periodic[_trigger_of(m.group(1) or m.group(3), fn)] = _float(m.group(2) or m.group(4))
            m = RX_TIMER_START.search(t)
            if m:
                periodic.setdefault(_trigger(m.group(2)), _float(m.group(1)))
        if 'ForGroup' in t and 'TypeId' in t:
            m = RX_ENUM_TYPE.search(t)
            if m and _code(m.group(1), known):
                enum_type.setdefault(m.group(2), set()).add(_code(m.group(1), known))
        if 'GetUnitTypeId' in t:
            for m in RX_TYPE_CMP.finditer(t):
                c = _code(m.group(2), known)
                if c and _is_hero(c, units):
                    cmps.setdefault(fn, []).append((re.sub(r'\s+', '', m.group(1)), c))
        if jass_like:
            if t == 'endif':
                if stack:
                    stack.pop()
            elif t == 'else':
                if stack:
                    stack[-1] = None
            else:
                m = RX_IF.match(t)
                if m:
                    frame = [(re.sub(r'\s+', '', x.group(1)), _code(x.group(2), known))
                             for x in RX_TYPE_CMP.finditer(m.group(2))]
                    for f in re.findall(r'(\w+)\(\s*\)', m.group(2)):
                        frame += cmps.get(f, [])
                    frame = [(e, c) for e, c in frame if c and _is_hero(c, units)] or None
                    if m.group(1):
                        if stack:
                            stack[-1] = frame
                    else:
                        stack.append(frame)
        if 'Ability' in t:
            for name, args, _s in _calls(RX_ADD_ABILITY, t):
                if len(args) < 2:
                    continue
                ui, ai = (1, 0) if name.endswith('BJ') else (0, 1)
                ability, unit = _code(args[ai], known), re.sub(r'\s+', '', args[ui])
                if not ability:
                    continue
                if 'Remove' in name:
                    removed.add((fn, ability))
                    continue
                hero, rec = None, flocal.get(unit) or gvars.get(unit)
                if rec is not None:
                    hero = rec['id']
                elif RX_GG_UNIT.match(unit):
                    hero = RX_GG_UNIT.match(unit).group(1)
                elif unit in ('GetLastCreatedUnit()', 'bj_lastCreatedUnit'):
                    hero = last_code
                else:
                    frames = list(reversed(stack))
                    mt = RX_TRIG.match(fn or '')
                    if mt and mt.group(1):
                        frames += [cmps.get('Trig_%s_Conditions' % mt.group(1)),
                                   cmps.get('Trig_%sConditions' % mt.group(1))]
                    for frame in frames:
                        types = set(c for e, c in frame or () if e == unit)
                        if types:
                            hero = types.pop() if len(types) == 1 else None
                            break
                if hero and _is_hero(hero, units) and ability not in SYSTEM_ABILITIES and \
                        ability not in TRICK_ABILITIES:
                    out['hero_abilities'].append({'hero': hero, 'ability': ability, 'trigger': _trigger(fn),
                                                  'line': n, 'fn': fn})
        if 'GetGameDifficulty' in t:
            out['difficulty'].append({'trigger': _trigger(fn), 'line': n, 'code': t[:200]})
        if out['camera'] is None and 'SetCameraBounds' in t:
            m = RX_CAMERA.search(t)
            if m:
                out['camera'] = [_float(m.group(i)) for i in range(1, 5)]
    for u in out['placed_units']:
        if u['drops']:
            u['drops'] = [s for s in drop_tables.get(u['drops'], []) if s]
    for c in out['contacts'] + out['stock'] + out['unit_stock']:
        if c.get('unit') and c.get('record') is None:
            c['record'] = gvars.get(c['unit'])
    _resolve(out, assign, gvars, gplayers, periodic, enum_type, base, known)
    for item, var, kind, trig, q in qstate:
        q = q or (qiglobal if item else qglobal).get(var)
        if q is not None:
            k = 'objective_by' if item else kind.lower() + '_by'
            if trig and trig not in q.setdefault(k, []):
                q[k].append(trig)
    out['hero_abilities'] = [h for h in out['hero_abilities'] if (h['fn'], h['ability']) not in removed]
    out['drop_tables'] = len(drop_tables)
    out['base'] = base
    return out


def _concat(expr, name, svals):
    out, p = [], 0
    while p < len(expr):
        m = RX_STR_PART.match(expr, p)
        if not m or m.end() == p:
            return None
        p = m.end()
        if m.group(1) is not None:
            out.append(m.group(1))
        elif m.group(2) == name and svals.get(name) is not None and not out:
            out.append(svals[name])
        else:
            return None
    return ''.join(out)


def _entries(assign, expr):
    m = RX_REF.match(expr or '')
    if not m or m.group(1) not in assign:
        return [], False
    name, idx = m.group(1), m.group(2)
    rows = assign[name]
    if idx is None:
        got = [(name, v) for i, v in rows if i is None]
    else:
        k = _int(idx)
        got = [('%s[%s]' % (name, i), v) for i, v in rows if i is not None and (k is None or _int(i) == k)]
        if k is None:
            return got, len(set(v for _l, v in got)) == 1
    return got, len(set(v for _l, v in got)) == 1


def _resolve(out, assign, gvars, gplayers, periodic, enum_type, base, known):
    def ids(expr):
        got, one = _entries(assign, expr)
        seen, rows = set(), []
        for label, v in got:
            c = _code(v, known)
            if c and c not in seen:
                seen.add(c)
                rows.append((label, c))
        return rows, one

    def units(expr):
        got, one = _entries(assign, expr)
        m = RX_REF.match(expr or '')
        rows = []
        for label, v in got:
            rec = gvars.get(v) or gvars.get(label) or (v if v.startswith('gg_unit_') else None)
            if rec is not None and not any(r is rec for r in rows):
                rows.append(rec)
        if m and m.group(2) is not None and _int(m.group(2)) is None:
            for k, rec in gvars.items():
                if rec is not None and k.startswith(m.group(1) + '[') and not any(r is rec for r in rows):
                    rows.append(rec)
        return rows
    trig_units = {}
    for c in out['contacts']:
        trig_units.setdefault(c['trigger'], {})[c['unit']] = c.get('record') or c['unit']
    for key in ('stock', 'unit_stock'):
        rows = []
        for r in out[key]:
            u = r.get('unit')
            if r.get('record') is None and u:
                if u == 'GetEnumUnit()' and len(enum_type.get(r.get('fn'), ())) == 1:
                    r['shop_type'] = next(iter(enum_type[r['fn']]))
                elif u in ('GetSellingUnit()', 'GetTriggerUnit()') and len(trig_units.get(r['trigger'], ())) == 1:
                    one = next(iter(trig_units[r['trigger']].values()))
                    if isinstance(one, dict):
                        r['record'] = one
                    else:
                        r['unit'] = one
                elif RX_REF.match(u):
                    cands = units(u)
                    if len(cands) == 1 and isinstance(cands[0], dict):
                        r['record'] = cands[0]
                    elif cands:
                        r['records'], r['via'] = cands, RX_REF.match(u).group(1)
            if r['id'] is None:
                got, one = ids(r.get('expr'))
                for label, c in got:
                    rows.append(dict(r, id=c, via_item=None if one else RX_REF.match(r['expr']).group(1)))
            else:
                rows.append(r)
        out[key] = rows
    spawned = []
    for r in out['spawned']:
        if not r['owner'] and len(gplayers.get(r['owner_arg'], ())) == 1:
            r['owner'] = _owner(next(iter(gplayers[r['owner_arg']])), {}, base)
        if not r['owner']:
            continue
        r['every'] = periodic.get(r['trigger'])
        if r['id']:
            spawned.append(r)
            continue
        got, one = ids(r['expr'])
        for label, c in got:
            spawned.append(dict(r, id=c, table=None if one else label))
    out['spawned'] = spawned


LUA_NATIVES = frozenset(list(CREATE_ARGS) + list(REGISTER_ARGS) + list(STOCK_CALLS) + [
    'CreateItem', 'BlzCreateItemWithSkin', 'CreateItemLoc', 'UnitAddItemById', 'UnitAddItemByIdSwapped',
    'UnitAddItemToSlotById', 'TriggerRegisterPlayerChatEvent', 'CreateQuest', 'CreateQuestBJ', 'QuestSetTitle',
    'QuestSetDescription', 'QuestSetRequired', 'CreateQuestItemBJ', 'QuestCreateItem', 'QuestItemSetDescription',
    'DialogSetMessage', 'DialogSetMessageBJ', 'DialogAddButton', 'DialogAddButtonBJ', 'DialogAddButtonWithHotkeyBJ',
    'DialogAddQuitButton', 'GetGameDifficulty'])
RX_LUA_COMMAND = re.compile(r'^[-.!/][^\s"\\]{1,23}$')
RX_LNI_SECTION = re.compile(r'^\[\s*[\'"]?([^\]\'"]+)[\'"]?\s*\]\s*$')
RX_LNI_ID = re.compile(r'^id\s*=\s*[\'"]([^\'"]{4})[\'"]\s*$')


def _lua_str(b):
    for enc in ('utf-8', 'gbk'):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode('utf-8', 'surrogateescape')


def _lua_arg(v, known):
    if v is None:
        return 'lua_unknown'
    kind, x = v[0], v[1]
    if kind == 'k':
        if isinstance(x, bool) or x is None:
            return 'null' if x is None else ('true' if x else 'false')
        if isinstance(x, int):
            return str(x)
        if isinstance(x, float):
            return repr(x)
        if len(x) == 4 and x.isascii() and x in known:
            return "'%s'" % x
        return '"%s"' % x.replace('\\', '\\\\').replace('"', '\\"').replace('\r', '').replace('\n', '|n')
    if kind in ('x', 'v'):
        return x
    return 'lua_unknown'


class _LuaWalk(object):
    def __init__(self, known, by_name):
        from doctor.script import lua53_translate as L
        self.L = L
        self.known, self.by_name = known, by_name
        self.lines, self.n = [], 0

    def module(self, name, data):
        from doctor.script import lua_bytecode
        L = self.L
        main, _whole = lua_bytecode.load(data)
        table = L.opcode_table(main)
        if table is None:
            raise ValueError('not standard Lua 5.3 nor the KK YDWE numbering')
        L.renumber(main, table)
        self.chat, self.compared = False, []
        title = re.sub(r'[^\w.]', '_', name.replace('\\', '.').replace('/', '.'))
        self.lines.append('function %s takes nothing returns nothing' % title)
        self._function(main, [('g', '')])
        if self.chat:
            for x in dict.fromkeys(self.compared):
                self.lines.append('if GetEventPlayerChatString() == %s then' % _lua_arg(('k', x), ()))

    def _function(self, f, ups):
        L = self.L
        code, consts = f['code'], f['consts']
        n = len(code)
        targets = set()
        for pc, ins in enumerate(code):
            op, a, b, c, bx, sbx, ax = L._decode(ins)
            if op in (L.JMP, L.FORLOOP, L.FORPREP, L.TFORLOOP):
                targets.add(pc + 1 + sbx)
            elif op in (L.EQ, L.LT, L.LE, L.TEST, L.TESTSET) or (op == L.LOADBOOL and c):
                targets.add(pc + 2)
        R = {}

        def K(k):
            v = consts[k]
            return ('k', _lua_str(v) if isinstance(v, bytes) else v)

        def RK(x):
            return K(x & 0xFF) if x & 0x100 else R.get(x)
        for pc in range(n):
            if pc in targets:
                R = {}
            op, a, b, c, bx, sbx, ax = L._decode(code[pc])
            if op == L.MOVE:
                R[a] = R.get(b)
            elif op == L.LOADK:
                R[a] = K(bx)
            elif op == L.LOADBOOL:
                R[a] = ('k', bool(b))
            elif op == L.LOADNIL:
                for k in range(a, a + b + 1):
                    R[k] = ('k', None)
            elif op == L.GETUPVAL:
                R[a] = ups[b] if b < len(ups) else None
            elif op == L.GETTABUP:
                key = RK(c)
                R[a] = self._index(ups[b] if b < len(ups) else None, key)
            elif op == L.GETTABLE:
                R[a] = self._index(R.get(b), RK(c))
            elif op == L.SELF:
                obj, key = R.get(b), RK(c)
                R[a + 1] = obj
                R[a] = ('m', obj, key[1]) if key and isinstance(key[1], str) else None
            elif op in (L.CALL, L.TAILCALL):
                args = [R.get(a + 1 + k) for k in range(b - 1)] if b else None
                res = self._call(R.get(a), args)
                for k in [k for k in R if k >= a]:
                    del R[k]
                if res is not None and c != 1:
                    R[a] = res
            elif op == L.EQ:
                for side in (RK(b), RK(c)):
                    if side and side[0] == 'k' and isinstance(side[1], str) and RX_LUA_COMMAND.match(side[1]):
                        self.compared.append(side[1])
            elif op == L.CLOSURE:
                child = f['protos'][bx]
                self._function(child, [R.get(idx) if instack else (ups[idx] if idx < len(ups) else None)
                                       for instack, idx in child['upvals']])
                R[a] = None
            elif op in (L.VARARG, L.TFORCALL, L.FORPREP, L.FORLOOP, L.TFORLOOP):
                R = dict((k, v) for k, v in R.items() if k < a)
            elif op not in (L.SETTABUP, L.SETUPVAL, L.SETTABLE, L.SETLIST, L.JMP, L.EQ, L.LT, L.LE, L.TEST,
                            L.RETURN, L.EXTRAARG):
                R[a] = None

    def _index(self, base, key):
        if base is None or base[0] != 'g' or not key or key[0] != 'k':
            return None
        k = key[1]
        if base[1] == 'ac.player' and isinstance(k, int) and not isinstance(k, bool):
            return ('x', 'Player(%d)' % (k - 1))
        if isinstance(k, str):
            return ('g', (base[1] + '.' + k) if base[1] else k)
        return None

    def _emit(self, native, args):
        self.n += 1
        var = 'lua_v%d' % self.n
        self.lines.append('set %s = %s(%s)' % (var, native, ', '.join(_lua_arg(x, self.known) for x in args)))
        return ('v', var)

    def _call(self, fn, args):
        if fn is None:
            return None
        args = args or []
        if fn[0] == 'g':
            path = fn[1]
            last = path.rsplit('.', 1)[-1]
            a0 = args[0] if args else None
            if path == 'require' and a0 and a0[0] == 'k' and isinstance(a0[1], str) and a0[1].startswith('jass.'):
                return ('g', '')
            if last == 'Player' and a0 and a0[0] == 'k' and isinstance(a0[1], int):
                return ('x', 'Player(%d)' % a0[1])
            if path == 'ac.player' and a0 and a0[0] == 'k' and isinstance(a0[1], int):
                return ('x', 'Player(%d)' % (a0[1] - 1))
            if path == 'ac.point' and len(args) >= 2 and all(x and x[0] == 'k' and isinstance(x[1], (int, float))
                                                             and not isinstance(x[1], bool) for x in args[:2]):
                return ('x', 'Location(%r, %r)' % (float(args[0][1]), float(args[1][1])))
            if last in ('GetEventPlayerChatString', 'TriggerRegisterPlayerChatEvent'):
                self.chat = True
            if last in LUA_NATIVES:
                return self._emit(last, args)
            return None
        if fn[0] == 'm':
            obj, meth = fn[1], fn[2]
            if meth == 'event' and obj and obj[0] == 'g' and len(args) > 1 and args[1] and args[1][0] == 'k' and \
                    isinstance(args[1][1], str) and ('聊天' in args[1][1] or 'chat' in args[1][1].lower()):
                self.chat = True
            if meth == 'create_unit' and obj and obj[0] == 'x' and obj[1].startswith('Player(') and len(args) >= 3:
                ident = args[1]
                if ident and ident[0] == 'k' and isinstance(ident[1], str) and ident[1] in self.by_name:
                    ident = ('x', "'%s'" % self.by_name[ident[1]])
                return self._emit('CreateUnitAtLoc', [obj, ident, args[2], args[3] if len(args) > 3 else None])
        return None


def _lni(files):
    by_name, items = {}, []
    for fname, data in sorted(files.items()):
        parts = fname.replace('\\', '/').split('/')
        low = parts[-1].lower()
        kind = 'unit' if low in ('unit.ini',) or low.endswith('_unit.ini') else \
            'item' if low in ('item.ini',) or low.endswith('_item.ini') else None
        if kind is None:
            continue
        label = '/'.join(parts[-2:])
        text = _lua_str(data)
        cur = None
        for line in text.splitlines():
            m = RX_LNI_SECTION.match(line.strip())
            if m:
                cur = m.group(1).strip()
                if kind == 'item' and cur not in ('default',) and not cur.startswith('@'):
                    items.append((cur, label))
                continue
            m = RX_LNI_ID.match(line.strip())
            if m and cur and kind == 'unit':
                by_name.setdefault(cur, m.group(1))
    return by_name, items


def lua_text(modules, files, known=(), names=None, warnings=None):
    names = names or {}
    by_name, items = _lni(files)
    for ident, n in names.items():
        by_name.setdefault(n, ident)
    walk = _LuaWalk(set(known), by_name)
    parts, bad = [], 0
    for name, (form, data) in sorted(modules.items()):
        if form == 'bytecode':
            try:
                walk.module(name, data)
            except Exception:
                bad += 1
        else:
            parts.append(_lua_str(data))
    if bad and warnings is not None:
        warnings.append('%d of the Lua modules could not be read.' % bad)
    return '\n'.join(walk.lines + parts), items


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


TILE_TINTS = ((96, 128, 64), (128, 112, 72), (80, 112, 80), (144, 136, 96), (104, 96, 80), (88, 128, 96),
              (120, 120, 120), (136, 120, 88), (72, 104, 64), (112, 128, 88), (96, 96, 104), (152, 140, 104),
              (100, 116, 72), (124, 104, 84), (84, 120, 112), (116, 132, 108))


def terrain_sketch(read, bounds):
    try:
        from doctor.data import map_formats
        import numpy as np
        from PIL import Image
        g = map_formats.read_w3e(read('war3map.w3e') or b'')
        w, h = g.info['width'], g.info['height']
        offx, offy = struct.unpack_from('<ff', g.head, len(g.head) - 8)
        raw = np.frombuffer(bytes(g.body), dtype=np.uint8).reshape(h, w, g.stride)
    except Exception:
        return ''
    height = (raw[:, :, 0].astype(np.int32) | (raw[:, :, 1].astype(np.int32) << 8))
    height = (np.where(height > 32767, height - 65536, height) - 8192) / 4.0
    water = (raw[:, :, 2].astype(np.int32) | ((raw[:, :, 3].astype(np.int32) & 0x3F) << 8))
    water = (water - 8192) / 4.0 - 89.6
    flags, tile = raw[:, :, 4] & 0xF0, raw[:, :, 4] & 0x0F
    layer = (raw[:, :, g.stride - 1] & 0x0F).astype(np.int32)
    z = height + (layer - 2) * 128.0
    lo, hi = np.percentile(z, 2), np.percentile(z, 98)
    light = np.clip((z - lo) / max(1.0, hi - lo), 0, 1) * 0.7 + 0.45
    tints = np.array(TILE_TINTS, dtype=np.float64)[tile]
    rgb = tints * light[:, :, None]
    wet = ((flags & 0x40) > 0) & (water > z)
    rgb[wet] = (40, 80, 150)
    rgb[(flags & 0x20) > 0] = (110, 70, 120)
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    x0, y0, x1, y1 = bounds
    i0, i1 = int(max(0, (x0 - offx) // 128)), int(min(w - 1, -(-(x1 - offx) // 128)))
    j0, j1 = int(max(0, (y0 - offy) // 128)), int(min(h - 1, -(-(y1 - offy) // 128)))
    if i1 <= i0 or j1 <= j0:
        return ''
    crop = rgb[j0:j1 + 1, i0:i1 + 1][::-1]
    ch, cw = crop.shape[:2]
    side = max(ch, cw)
    sq = np.full((side, side, 3), (23, 42, 44), dtype=np.uint8)
    sq[(side - ch) // 2:(side - ch) // 2 + ch, (side - cw) // 2:(side - cw) // 2 + cw] = crop
    img = Image.fromarray(sq, 'RGB')
    if side < 512:
        img = img.resize((side * (512 // side + 1),) * 2, Image.NEAREST)
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')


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


def _doo(read, units, base, warnings):
    data = read('war3mapUnits.doo')
    if not data:
        return [], []
    try:
        from doctor.fix import inflated_counts
        d = inflated_counts.read_units_doo(data)
    except Exception as e:
        warnings.append('war3mapUnits.doo does not read (%s: %s): the placed units come from the script only.'
                        % (type(e).__name__, e))
        return [], []
    if not d.get('on_close'):
        warnings.append('war3mapUnits.doo does not read to its end: %d of its records were read.' % len(d['regs']))
    out_u, out_i = [], []
    for r in d['regs']:
        ident = r['ident'].decode('latin-1')
        if ident in ('sloc', 'uDNR', 'bDNR') or len(ident) != 4:
            continue
        x, y = round(r['xyz'][0], 1), round(r['xyz'][1], 1)
        if ident not in units and r['gold'] == 0 and r['acq'] == 0.0 and r['level'] == 0:
            out_i.append(
                {'id': ident, 'point': [x, y], 'line': None, 'var': 'gg_item_%s_%04d' % (ident, r['creation'])}
            )
            continue
        drops = [[{'item': (i.decode('latin-1') if i.strip(b'\x00') else None), 'chance': c} for i, c in s]
                 for s in r.get('set_items') or []]
        out_u.append({'id': ident, 'point': [x, y], 'owner': _slot(r['owner'], base) or 'Player', 'line': None,
                      'drops': [s for s in drops if s] or None, 'var': 'gg_unit_%s_%04d' % (ident, r['creation'])})
    return out_u, out_i


def _near(a, b):
    return a['id'] == b['id'] and abs(a['point'][0] - b['point'][0]) <= 1 and abs(a['point'][1] - b['point'][1]) <= 1


def _join(found, more):
    by = {}
    for r in found:
        by.setdefault(r['id'], []).append(r)
    for r in more:
        same = next((x for x in by.get(r['id'], ()) if _near(x, r)), None)
        if same is None:
            found.append(r)
            by.setdefault(r['id'], []).append(r)
            continue
        if r.get('var') and not same.get('var'):
            same['var'] = r['var']
        if r.get('drops') and not same.get('drops'):
            same['drops'] = r['drops']


def _w3r(read, s):
    data = read('war3map.w3r')
    if not data:
        return {}
    try:
        from doctor.fix import inflated_counts
        from doctor.triggers import editor_render
        regs = inflated_counts.read_w3r(data)['regs']
    except Exception:
        return {}
    known = set(r['id'] for r in s['regions'])
    titles = {}
    for r in regs:
        name = r.get('fname') or b''
        if isinstance(name, bytes):
            name = name.decode('utf-8', 'replace')
        rid = 'gg_rct_' + editor_render.identifier(name)
        titles.setdefault(rid, name)
        if rid not in known and len(r.get('rect') or ()) == 4:
            known.add(rid)
            s['regions'].append({'id': rid, 'bounds': [float(v) for v in r['rect']], 'line': None})
    return titles


def _is_shop(units, ident):
    row = units.get(ident) or {}
    return bool(_ids(row.get('sellitems')) or _ids(row.get('sellunits')) or _ids(row.get('makeitems')))


def _gather(s, read, units, names, base, warnings):
    doo_units, doo_items = _doo(read, units, base, warnings)
    _join(s['placed_units'], doo_units)
    _join(s['placed_items'], doo_items)
    s['region_names'] = _w3r(read, s)
    rects = dict((r['id'], r['bounds']) for r in s['regions'])
    by_var = dict((u['var'], u) for u in s['placed_units'] if u.get('var'))
    for c in s['contacts']:
        rec = c.get('record') or by_var.get(c['unit'])
        if rec is not None:
            rec.setdefault('contacts', []).append(dict((k, v) for k, v in c.items() if k != 'record'))
    for r in s['stock'] + s.get('unit_stock', []):
        if r.get('record') is None and r.get('unit') in by_var:
            r['record'] = by_var[r['unit']]
        if r.get('records'):
            recs = []
            for x in r['records']:
                x = by_var.get(x) if isinstance(x, str) else x
                if x is not None and not any(y is x for y in recs):
                    recs.append(x)
            r['records'] = recs
            if len(recs) == 1:
                r['record'] = recs.pop()
        if r.get('shop_type'):
            r['records'] = [u for u in s['placed_units'] if u['id'] == r['shop_type'] and u.get('point')]
    seen = set()
    for u in s['scripted_units']:
        if u['point'] is None and u.get('at') in rects:
            b = rects[u['at']]
            u['point'] = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]
        if u['point'] is None or not _keep(u, units, names):
            continue
        key = (u['id'], round(u['point'][0]), round(u['point'][1]))
        if key in seen:
            continue
        seen.add(key)
        s['placed_units'].append(u)


def _keep(u, units, names):
    if u.get('contacts') or _is_shop(units, u['id']):
        return True
    if _is_hero(u['id'], units) and (u['id'] in units or u['id'] in names):
        return True
    return u['owner'] == 'Neutral passive' and u['point'] != [0.0, 0.0]


def _hostile(info):
    out = list(HOSTILE)
    players = (info or {}).get('players') or []
    humans = set(x.get('number') for x in players if x.get('type') == 1)
    masks = [f.get('mask', 0) & 0xFFFFFFFF for f in (info or {}).get('forces') or []]
    for x in players:
        n = x.get('number')
        if x.get('type') != 2 or not isinstance(n, int):
            continue
        if not any(m >> n & 1 and any(m >> h & 1 for h in humans if isinstance(h, int)) for m in masks):
            out.append('Player %d' % (n + 1))
    return tuple(out)


def _base(info, text):
    if (info or {}).get('version', 0) >= 31 or re.search(r'Player\(\s*(?:1[6-9]|2[0-7])\s*\)', text):
        return 24
    return 12 if (info or {}).get('version') else None


def build(path, sections=SECTIONS, progress=None, game=True):
    p = progress or _nothing
    sections = [s for s in SECTIONS if s in (sections or SECTIONS)]
    out = {
        'map': os.path.abspath(path),
        'title': os.path.splitext(os.path.basename(path))[0],
        'language': None,
        'sections': sections,
        'warnings': [],
        'error': None,
        'quests': [],
        'recipes': [],
        'items': [],
        'shops': [],
        'heroes': [],
        'commands': [],
        'dialogs': [],
        'difficulty': [],
        'pins': [],
        'monsters': [],
        'modes': [],
        'about': {},
        'tips': None,
        'bounds': None,
        'image': '',
    }
    try:
        from doctor.fix import unprotect
        from doctor.viewers import map_files
        from doctor.data import object_names
        p('Reading the map')
        a, notes = map_files._open(path)
        p('Reading the script')
        language, text, more = map_files.readable_script(a, path)
        out['language'] = language
        out['warnings'] += [x for x in list(notes) + more if x]

        def read(name):
            return unprotect._read(a, name)
        info = None
        try:
            from doctor.data import w3i
            info = w3i.parse(read('war3map.w3i') or b'')
            name = info.get('name') or ''
            if isinstance(name, bytes):
                name = name.decode('utf-8', 'replace')
        except Exception:
            name = ''
        wts = dict((k, v.rstrip('\ufffd')) for k, v in object_names.strings(read('war3map.wts')).items())
        clean = Text(wts)
        if name:
            out['title'] = clean(name) or out['title']
        p('Reading the object names')
        try:
            names = object_names.names(read, game=game)
        except Exception:
            names = {}
        out['names'] = names
        out['about'] = _about(info, clean)
        if 'items' in sections or 'heroes' in sections or 'atlas' in sections:
            p('Reading the tooltips')
            try:
                from doctor.data import object_info
                out['tips'] = Tips(object_info.info(read, game), wts)
            except Exception as e:
                out['warnings'].append('The tooltips could not be read (%s: %s).' % (type(e).__name__, e))
        if language not in ('jass', 'lua') or text is None:
            out['error'] = (more[-1] if more else '') or 'The map has no script to read.'
            return out
        units = unit_table(read, game) if ('items' in sections or 'heroes' in sections or 'atlas' in sections) else {}
        known = set(units) | set(names)
        lua_items = []
        if language == 'jass':
            mods, files, lua_notes = map_files.loader_modules(a, text)
            out['warnings'] += lua_notes
            if mods:
                p('Reading the Lua modules')
                extra, lua_items = lua_text(mods, files, known, names, out['warnings'])
                text_scan = text + '\n' + extra
            else:
                text_scan = text
        else:
            text_scan = text
        s = scan(text_scan, clean, _base(info, text), units, known)
        s['hostile'] = _hostile(info)
        s['lua_items'] = lua_items
        _gather(s, read, units, names, s['base'], out['warnings'])
        out['strings_missing'] = len(clean.missing)
        if 'quests' in sections:
            out['quests'] = [q for q in s['quests'] if q['title'] or q['description'] or q['objectives'] or
                             q.get('title_id') or any(q.get(k) for k in QUEST_STATES)]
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
        if 'items' in sections or 'atlas' in sections:
            _monsters(out, s, units, names)
        if 'modes' in sections:
            seen = set()
            for c in s['commands']:
                key = (c['text'].lower(), c['exact'])
                if key not in seen and c['text']:
                    seen.add(key)
                    out['commands'].append(c)
            said = set(c['text'].lower() for c in out['commands'])
            for c in s['compared']:
                if c['text'] and c['text'].lower() not in said:
                    said.add(c['text'].lower())
                    out['commands'].append(c)
            out['dialogs'] = [d for d in s['dialogs'] if d['buttons']]
            out['difficulty'] = s['difficulty']
            out['modes'] = _modes(out)
        if 'atlas' in sections:
            out['bounds'] = _bounds(read, s['camera'])
            if out['bounds']:
                p('Reading the minimap')
                out['image'] = _minimap(read, out['warnings'])
                if not out['image']:
                    out['image'] = terrain_sketch(read, out['bounds'])
                    out['image_kind'] = 'terrain' if out['image'] else ''
                _pins(out, s, units, names)
            else:
                out['warnings'].append('The playable area could not be read: no atlas.')
        if language == 'lua':
            out['warnings'].append('Lua script: read as text, like a JASS one; a call written through a local alias '
                                   'or a table is not seen.')
    except (Exception, SystemExit) as e:
        out['error'] = '%s: %s' % (type(e).__name__, e)
    return out


RX_DIFFICULTY = re.compile(
    r'(?i)(?:\b(?:easy|normal|hard|harder|hardest|insane|nightmare|hell|inferno|extreme|impossible|'
    r'beginner|expert|veteran|legend(?:ary)?|difficulty|casual|heroic|mythic|torment)\b|'
    r'简单|普通|困难|噩梦|地狱|炼狱|难度|簡單|困難|惡夢|難度|쉬움|보통|어려움|지옥|악몽|난이도|'
    r'かんたん|ふつう|むずかしい|難易度)'
)
RX_DIFFICULTY_CMP = re.compile(r'MAP_DIFFICULTY_(EASY|NORMAL|HARD|INSANE)')


def _modes(out):
    rows, seen = [], set()

    def add(mode, how, trigger):
        key = (mode.lower(), how)
        if mode and key not in seen:
            seen.add(key)
            rows.append({'mode': mode, 'how': how, 'trigger': trigger})
    for d in out.get('dialogs') or []:
        about = bool(RX_DIFFICULTY.search(d.get('title') or ''))
        named = [b for b in d['buttons'] if RX_DIFFICULTY.search(b)]
        if not about and len(named) < 2:
            continue
        for b in d['buttons']:
            if about or b in named:
                add(b, 'Dialog button' + (' of "%s"' % d['title'] if d.get('title') else ''), d['trigger'])
    for c in out.get('commands') or []:
        if RX_DIFFICULTY.search(c['text']):
            add(c['text'], 'Chat command', c['trigger'])
    for x in out.get('difficulty') or []:
        for m in RX_DIFFICULTY_CMP.finditer(x.get('code') or ''):
            add(m.group(1).capitalize(), 'Game difficulty (lobby)', x['trigger'])
    return rows


class Tips(object):
    def __init__(self, table, wts):
        self.table, self.wts, self.missing, self.unsaid = table or {}, wts or {}, [], set()

    def row(self, ident):
        return self.table.get(ident) or {}

    def text(self, ident, *fields):
        from doctor.data import object_info
        row = self.row(ident)
        for f in fields:
            raw = row.get(f) or ''
            if raw:
                t = object_info.clean(raw, self.table, self.wts, self.missing)
                if t and not re.match(r'TRIGSTR_\d+$', t):
                    return t
                if t:
                    self.unsaid.add(t)
        return ''

    def what(self, ident):
        return self.text(ident, 'ubertip', 'description')

    def number(self, ident, field):
        v = self.row(ident).get(field)
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return int(x) if x == int(x) else x

    def cost(self, ident):
        g, w = self.number(ident, 'goldcost'), self.number(ident, 'lumbercost')
        out = []
        if g:
            out.append('%s gold' % g)
        if w:
            out.append('%s lumber' % w)
        return ', '.join(out)

    def skill(self, ident):
        t = self.text(ident, 'researchubertip', 'ubertip')
        return re.sub(r'\s*\n\s*', ' ', t)

    def stats(self, ident):
        n = self.number
        out = []
        if all(n(ident, k) is not None for k in ('str', 'agi', 'int')):
            main = (self.row(ident).get('primary') or '').upper()
            out.append('STR %s, AGI %s, INT %s%s' % (n(ident, 'str'), n(ident, 'agi'), n(ident, 'int'),
                                                    ' (main %s)' % main if main in ('STR', 'AGI', 'INT') else ''))
        if n(ident, 'def') is not None:
            out.append('armor %s' % n(ident, 'def'))
        lo, dice, sides = n(ident, 'dmgplus1'), n(ident, 'dice1'), n(ident, 'sides1')
        if lo is not None and dice and sides:
            out.append('damage %s-%s' % (lo + dice, lo + dice * sides))
        return ', '.join(out)


def _about(info, clean):
    out = {}
    for k in ('author', 'description', 'players_recommended', 'loading_title', 'loading_subtitle', 'loading_text'):
        v = (info or {}).get(k) or b''
        if isinstance(v, bytes):
            v = v.decode('utf-8', 'replace')
        v = clean(v)
        if v and not re.match(r'TRIGSTR_\d+$', v):
            out[k] = v
    return out


def _monsters(out, s, units, names):
    tips = out.get('tips') or Tips({}, {})
    hostile = s.get('hostile') or HOSTILE
    by = {}
    members = []
    for u in s['placed_units']:
        if u['owner'] not in hostile or _is_shop(units, u['id']) or u.get('scripted'):
            continue
        m = by.setdefault(u['id'], {'id': u['id'], 'name': _name(names, u['id']), 'count': 0, 'drops': [],
                                    'level': tips.number(u['id'], 'level'), 'hp': tips.number(u['id'], 'hp'),
                                    'owners': []})
        m['count'] += 1
        if u['owner'] not in m['owners']:
            m['owners'].append(u['owner'])
        for g in u['drops'] or []:
            for d in g:
                x = _name(names, d['item']) if d['item'] else d.get('random')
                if x and x not in m['drops']:
                    m['drops'].append(x)
        if not u.get('contacts'):
            members.append(u)
    for r in s.get('spawned') or []:
        ident = r['id']
        if r['owner'] not in hostile or _is_shop(units, ident) or (ident not in units and ident not in names) or \
                'Aloc' in _ids(tips.row(ident).get('abillist')):
            continue
        m = by.setdefault(ident, {'id': ident, 'name': _name(names, ident), 'count': 0, 'drops': [],
                                  'level': tips.number(ident, 'level'), 'hp': tips.number(ident, 'hp'),
                                  'owners': []})
        if r['owner'] not in m['owners']:
            m['owners'].append(r['owner'])
        how = r['trigger'] or 'a trigger'
        extra = [x for x in ('%d at a time' % r['count'] if r.get('count') and r['count'] > 1 else '',
                             'every %g s' % r['every'] if r.get('every') else '',
                             'as %s' % r['table'] if r.get('table') else '') if x]
        how += ' (%s)' % ', '.join(extra) if extra else ''
        sp = m.setdefault('spawned', [])
        if how not in sp:
            sp.append(how)
    out['monsters'] = sorted(by.values(), key=lambda m: (m['level'] is None, m['level'] or 0, m['name'].lower()))
    parent = list(range(len(members)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    grid = {}
    for i, u in enumerate(members):
        cx, cy = int(u['point'][0] // CAMP_RANGE), int(u['point'][1] // CAMP_RANGE)
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for j in grid.get((gx, gy), ()):
                    if _close(u['point'], members[j]['point']):
                        parent[root(i)] = root(j)
        grid.setdefault((cx, cy), []).append(i)
    camps = {}
    for i, u in enumerate(members):
        camps.setdefault(root(i), []).append(u)
    out['camps'] = list(camps.values())


def _close(a, b):
    return abs(a[0] - b[0]) <= CAMP_RANGE and abs(a[1] - b[1]) <= CAMP_RANGE


def _camp_pin(camp, names, tips):
    count = {}
    for u in camp:
        count[u['id']] = count.get(u['id'], 0) + 1
    parts = []
    for ident, n in sorted(count.items(), key=lambda kv: -kv[1]):
        lv = tips.number(ident, 'level')
        parts.append('%s%s%s' % ('%dx ' % n if n > 1 else '', _name(names, ident), ' (level %s)' % lv if lv else ''))
    drops = sorted({_name(names, d['item']) if d['item'] else d.get('random') or ''
                    for u in camp for g in u['drops'] or [] for d in g} - {''})
    detail = ', '.join(parts[:6]) + (' (and %d more kinds)' % (len(parts) - 6) if len(parts) > 6 else '')
    if drops:
        detail += '; drops ' + ', '.join(drops[:6]) + (' ...' if len(drops) > 6 else '')
    levels = [tips.number(u['id'], 'level') or 0 for u in camp]
    x = sum(u['point'][0] for u in camp) / len(camp)
    y = sum(u['point'][1] for u in camp) / len(camp)
    title = 'Camp, level %s' % max(levels) if max(levels) else 'Camp'
    return title, (x, y), detail


def _name(names, ident):
    n = names.get(ident)
    if n and re.match(r'TRIGSTR_\d+$', n):
        n = None
    return '%s (%s)' % (n, _shown(ident)) if n and n != ident else _shown(ident)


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
    for key, rows in (('items', s['stock']), ('units', s.get('unit_stock') or [])):
        for r in rows:
            recs = [x for x in ([r['record']] if r.get('record') is not None else r.get('records') or [])
                    if x.get('point')]
            kinds = set(x['id'] for x in recs)
            for u in recs:
                shop = shops.setdefault(u['id'], {'id': u['id'], 'items': [], 'count': 0})
                if not any(x is u for x in shop.setdefault('_seen', [])):
                    shop['_seen'].append(u)
                if r['id'] not in shop.setdefault(key, []):
                    shop[key].append(r['id'])
                    shop.setdefault('by_trigger', []).append(r['id'])
                note = []
                if r.get('via_item'):
                    note.append('an entry of %s' % r['via_item'])
                if len(kinds) > 1 and r.get('via'):
                    note.append('to one of the shops of %s' % r['via'])
                notes = shop.setdefault('notes', {})
                if not note:
                    notes[r['id']] = ''
                elif r['id'] not in notes:
                    notes[r['id']] = ', '.join(note)
    for shop in shops.values():
        shop['count'] = max(shop['count'], len(shop.pop('_seen', ())))
        for ident in shop['items']:
            add(ident, 'Sold by %s' % _name(names, shop['id']))
    by = {}
    for r in s['stock']:
        if any(x.get('point') for x in ([r['record']] if r.get('record') is not None else r.get('records') or [])):
            continue
        by.setdefault((r['id'], r.get('via_item')), []).append(r)
    for (ident, table), rows in by.items():
        add(ident, 'Added to a shop by ' + _places(rows) + (' (an entry of %s)' % table if table else ''))
    by = {}
    for r in s['given']:
        by.setdefault(r['id'], []).append(r)
    for ident, rows in by.items():
        add(ident, 'Given by ' + (_places(rows) or 'the script'))
    for r in out['recipes']:
        for it in r['results']:
            add(it['id'], 'Recipe')
    for name, table in s.get('lua_items') or []:
        add(name, 'Listed in the Lua item table %s' % table)
    tips = out.get('tips') or Tips({}, {})
    out['items'] = [{'id': k, 'name': _name(names, k), 'sources': v, 'what': tips.what(k), 'cost': tips.cost(k),
                     'level': tips.number(k, 'level'), 'class': tips.row(k).get('class') or ''}
                    for k, v in sorted(src.items(), key=lambda kv: (names.get(kv[0]) or kv[0]).lower())]
    out['shops'] = [dict(x, name=_name(names, x['id'])) for x in shops.values()]


def _heroes(out, s, units, names):
    src = {}

    def add(ident, how):
        if ident and _is_hero(ident, units):
            src.setdefault(ident, [])
            if how not in src[ident]:
                src[ident].append(how)
    hostile = s.get('hostile') or HOSTILE
    for u in s['placed_units']:
        for ident in _ids((units.get(u['id']) or {}).get('sellunits')):
            add(ident, 'Sold by %s' % _name(names, u['id']))
        if not u.get('scripted') and u['owner'] not in hostile:
            add(u['id'], 'On the map (%s)' % u['owner'])
    by = {}
    for r in s['created_units']:
        by.setdefault(r['id'], []).append(r)
    for ident, rows in by.items():
        add(ident, 'Created by ' + (_places(rows) or 'the script'))
    rows = []
    tips = out.get('tips') or Tips({}, {})
    given = {}
    for r in s.get('hero_abilities') or []:
        g = given.setdefault(r['hero'], {})
        if r['trigger'] not in g.setdefault(r['ability'], []):
            g[r['ability']].append(r['trigger'])
    for ident, how in src.items():
        row = units.get(ident) or {}
        abilities = _ids(row.get('heroabillist'))
        learns = bool(abilities)
        if not abilities:
            abilities = [x for x in _ids(tips.row(ident).get('abillist'))
                         if (tips.row(x).get('base') or x) not in SYSTEM_ABILITIES and x not in SYSTEM_ABILITIES]
        if ident not in units and ident not in names:
            continue
        extra = [(x, t) for x, t in (given.get(ident) or {}).items() if x not in abilities and
                 (tips.row(x).get('base') or x) not in SYSTEM_ABILITIES]
        rows.append({'id': ident, 'name': _name(names, ident), 'sources': how, 'learns': learns,
                     'abilities': [_name(names, x) for x in abilities] + [_name(names, x) for x, _t in extra],
                     'stats': tips.stats(ident), 'what': tips.what(ident),
                     'skills': [{'id': x, 'name': _name(names, x), 'what': tips.skill(x)} for x in abilities] +
                               [{'id': x, 'name': _name(names, x), 'what': tips.skill(x), 'given': _places(
                                   [{'trigger': y} for y in t])} for x, t in extra]})
    out['heroes'] = sorted(rows, key=lambda r: r['name'].lower())


def _contact_detail(contacts, extra):
    said = []
    for c in contacts:
        x = '%s (%s)' % (c['trigger'], c['event']) if c['trigger'] else c['event']
        if x not in said:
            said.append(x)
    more = len(said) - MOST_PLACES
    return '; '.join([e for e in extra if e] + said[:MOST_PLACES]) + (' (and %d more)' % more if more > 0 else '')


def _pins(out, s, units, names):
    x0, y0, x1, y1 = out['bounds']
    pins = out['pins']

    def pin(title, kind, point, detail=''):
        x, y = point
        if x0 <= x <= x1 and y0 <= y <= y1:
            pins.append({'title': title, 'kind': kind, 'x': round(x, 1), 'y': round(y, 1), 'detail': detail})
    in_camp = set(id(u) for c in out.get('camps') or [] for u in c)
    for u in s['placed_units']:
        if id(u) in in_camp:
            continue
        shop = _is_shop(units, u['id'])
        hero = _is_hero(u['id'], units)
        contacts = u.get('contacts') or []
        by = 'Placed by %s' % u['trigger'] if u.get('trigger') else ''
        if contacts and not shop and all(c['event'] == 'death' for c in contacts) and \
                u['owner'] in (s.get('hostile') or HOSTILE):
            pin(_name(names, u['id']), 'Boss', u['point'], _contact_detail(contacts, [u['owner'], by]))
        elif any(c['strong'] for c in contacts) or (contacts and not shop and not hero and not u['drops']):
            pin(_name(names, u['id']), 'Contact', u['point'],
                _contact_detail(contacts, ['Shop' if shop else '', u['owner'], by]))
        elif shop:
            pin(_name(names, u['id']), 'Shop', u['point'], _contact_detail(contacts, [u['owner'], by]))
        elif hero:
            pin(_name(names, u['id']), 'Hero', u['point'], _contact_detail(contacts, [u['owner'], by]))
        elif u['drops']:
            items = sorted({_name(names, d['item']) for g in u['drops'] for d in g if d['item']})
            pin(_name(names, u['id']), 'Drops items', u['point'], ', '.join(items[:6]))
        elif u.get('scripted'):
            pin(_name(names, u['id']), 'NPC', u['point'], _contact_detail(contacts, [u['owner'], by]))
    tips = out.get('tips') or Tips({}, {})
    for camp in out.get('camps') or []:
        title, point, detail = _camp_pin(camp, names, tips)
        pin(title, 'Camp', point, detail)
    for it in s['placed_items']:
        pin(_name(names, it['id']), 'Item', it['point'], tips.what(it['id'])[:160])
    rects = dict((r['id'], r['bounds']) for r in s['regions'])
    titles = s.get('region_names') or {}
    seen = {}
    for w in s['watched']:
        seen.setdefault(w['region'], []).append(w)
    for rid, rows in seen.items():
        b = rects.get(rid)
        if b:
            pin(titles.get(rid) or _spaced(rid[7:]) or rid, 'Trigger region', ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2),
                _places(rows))


COVERAGE = ('quests', 'recipes', 'items', 'shops', 'heroes', 'commands', 'dialogs', 'difficulty', 'pins', 'monsters',
            'modes')
SECTION_OF = {'quests': 'quests', 'recipes': 'items', 'items': 'items', 'shops': 'items', 'heroes': 'heroes',
              'commands': 'modes', 'dialogs': 'modes', 'difficulty': 'modes', 'pins': 'atlas', 'monsters': 'items',
              'modes': 'modes'}


def coverage(d):
    return dict((k, len(d.get(k) or [])) for k in COVERAGE)


def _e(x):
    return html.escape(str(x), quote=True)


def _table(title, cols, rows, empty='None found in the map.'):
    s = '<section><h2>%s</h2>' % _e(title)
    if not rows:
        return s + '<p class="none">%s</p></section>' % _e(empty)
    head = ''.join('<th scope="col">%s</th>' % _e(c) for c in cols)
    body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % _e(v).replace('\n', '<br>') for v in r) for r in rows)
    return s + '<div class="scroll"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></section>' % (
        head, body)


PAGE = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>@@TITLE@@ - player guide</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}
body{max-width:72rem;margin:auto;padding:clamp(.9rem,2.5vw,1.6rem);background:#11181c;color:#e8f0ee;
font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
h1,h2{line-height:1.2;text-wrap:balance}h1{font-size:clamp(1.7rem,5vw,3rem);margin:.25em 0 .15em;overflow-wrap:anywhere}
h2{color:#aeebc5;border-bottom:1px solid #2f4443;padding-bottom:.25rem}
a{color:#9fd2ff}a:hover{color:#c8e6ff}
header{border-bottom:1px solid #536363;padding-bottom:1rem}
input,button,select{font:inherit;padding:.4rem .55rem;border-radius:.3rem;border:1px solid #536363;background:#172427;color:inherit}
button{cursor:pointer}button:hover{border-color:#9fd2ff}
input:focus-visible,button:focus-visible,select:focus-visible,summary:focus-visible{outline:2px solid #9fd2ff;outline-offset:2px}
section{margin-block:2.4rem}.scroll{overflow:auto;border:1px solid #354b4a;border-radius:.4rem}
table{width:100%;border-collapse:collapse;font-size:.92em}
th,td{text-align:left;vertical-align:top;padding:.5rem .6rem;border-bottom:1px solid #435352}
th{background:#263534;position:sticky;top:0;z-index:1;white-space:nowrap}
tbody tr:hover{background:#162225}
.none{color:#93a5a2;font-style:italic}
#viewport{overflow:auto;width:min(100%,40rem);aspect-ratio:1;margin-top:.6rem;border:1px solid #617370;border-radius:.4rem}
#map{position:relative;width:100%;height:100%;background:#172a2c}
#map img,#pins{position:absolute;inset:0;width:100%;height:100%}#map img{image-rendering:pixelated}
#map.grid{background-image:linear-gradient(#2c4245 1px,transparent 1px),linear-gradient(90deg,#2c4245 1px,transparent 1px);
background-size:10% 10%}.pin{position:absolute;transform:translate(-50%,-50%);border:1px solid #fff;padding:0;
width:.8rem;height:.8rem;border-radius:100%;background:#e8b36b;cursor:pointer}
.pin:hover,.pin:focus-visible{transform:translate(-50%,-50%) scale(1.35);z-index:2}
.pin[data-kind="Shop"]{background:#8ee9a5}
.pin[data-kind="Hero"]{background:#ff8f8f}.pin[data-kind="Trigger region"]{background:#c9b6ff}
.pin[data-kind="Item"]{background:#7dd5ff}.pin[data-kind="Contact"]{background:#ffe066}
.pin[data-kind="NPC"]{background:#f2a6e8}.pin[data-kind="Camp"]{background:#b07a4f;width:.6rem;height:.6rem}.pin[data-kind="Boss"]{background:#ff5050}#places button{display:block;margin:.2rem 0;text-align:left}
details summary{cursor:pointer;margin-top:.5rem}
footer{margin-top:3rem;padding-top:1rem;border-top:1px solid #2f4443;color:#93a5a2;font-size:.85em}
[hidden]{display:none!important}@media (pointer:coarse){.pin{width:1.1rem;height:1.1rem}}
</style></head><body><header><small>PLAYER GUIDE</small><h1>@@TITLE@@</h1>
<label for="search">Search the guide</label> <input id="search" type="search" placeholder="Name, raw code or word">
<p id="found" role="status"></p></header>@@ATLAS@@<main>@@BODY@@</main>
<footer>Generated by Devo's Map Doctor from the map's own script and data. Not played in game: check before you trust a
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
    body = _about_section(d.get('about') or {})
    if 'quests' in secs:
        body += _table('Quests', ['Quest', 'Kind', 'Description', 'Objectives', 'Triggers'],
                       [(q['title'] or ('(its text is not in the map: %s)' % q['title_id'] if q.get('title_id')
                                        else '(no title)'), q['kind'], q['description'],
                         '\n'.join('- ' + (o or '(no text)') for o in q['objectives']), _quest_triggers(q))
                        for q in d['quests']])
    if 'items' in secs:
        body += _table('Recipes', ['Result', 'Ingredients', 'Also needs', 'Where'],
                       [(' + '.join(_amount(i) + _label(i) for i in r['results']),
                         ' + '.join(_amount(i) + _label(i) for i in r['ingredients']), _needs(r), r.get('where') or '')
                        for r in d['recipes']])
        cost = dict((i['id'], i.get('cost')) for i in d['items'])
        body += _table('Shops', ['Shop', 'On the map', 'Sells'],
                       [(s['name'], s['count'], '\n'.join(
                           _name(d.get('names') or {}, x) + (' - %s' % cost[x] if cost.get(x) else '') +
                           _by_trigger(s, x) for x in s['items'])
                         + ''.join('\n%s (a unit)%s' % (_name(d.get('names') or {}, x), _by_trigger(s, x))
                                   for x in s.get('units') or []))
                        for s in d['shops']])
        body += _table('Items', ['Item', 'What it does', 'Cost', 'From'],
                       [(i['name'], _what(i), i.get('cost') or '', '\n'.join(i['sources'])) for i in d['items']])
        body += _table('Monsters on the map', ['Monster', 'Level', 'Hit points', 'How many', 'Drops',
                                               'Created by a trigger'],
                       [(m['name'], m['level'] if m['level'] is not None else '', m['hp'] if m['hp'] is not None
                         else '', m['count'] or '', ', '.join(m['drops']), _spawned(m))
                        for m in d.get('monsters') or []],
                       'No hostile unit is placed on the map or created by a trigger.')
    if 'heroes' in secs:
        body += _table('Heroes', ['Hero', 'Where', 'Base stats', 'Abilities'],
                       [(h['name'] + ('\n' + h['what'] if h.get('what') else ''), '\n'.join(h['sources']),
                         h.get('stats') or '', _skills(h)) for h in d['heroes']])
    if 'modes' in secs:
        body += _table('Chat commands', ['Command', 'Match', 'Trigger'],
                       [(c['text'], c.get('match') or ('exact' if c['exact'] else 'contains'), c['trigger'])
                        for c in d['commands']])
        body += _table('Choices (dialogs)', ['Dialog', 'Buttons', 'Trigger'],
                       [(x['title'] or '(no title)', '\n'.join(x['buttons']), x['trigger']) for x in d['dialogs']])
        body += _table('Difficulty modes', ['Mode', 'How it is picked', 'Trigger'],
                       [(x['mode'], x['how'], x['trigger']) for x in d.get('modes') or []],
                       'No choice or command that names a difficulty.')
        body += _table('Where the game difficulty is read', ['Trigger', 'Script'],
                       [(x['trigger'], x['code']) for x in d['difficulty']])
    atlas = ''
    if 'atlas' in secs and d.get('bounds'):
        alt = ('A terrain sketch (the map ships no minimap)' if d.get('image_kind') == 'terrain' else 'The minimap')
        pic = '<img alt="%s" src="data:image/png;base64,%s">' % (alt, d['image']) if d.get('image') else ''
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


def _quest_triggers(q):
    out = ['%s by %s' % (label, _places([{'trigger': t} for t in q[k]])) for k, label in QUEST_STATES.items()
           if q.get(k)]
    if q.get('trigger') and not q.get('description') and not out:
        out.insert(0, 'Created by %s' % q['trigger'])
    return '\n'.join(out)


def _spawned(m):
    sp = m.get('spawned') or []
    more = len(sp) - SPAWN_HOW_MOST
    return '\n'.join(sp[:SPAWN_HOW_MOST]) + ('\n(and %d more)' % more if more > 0 else '')


def _by_trigger(shop, ident):
    if ident not in (shop.get('by_trigger') or ()):
        return ''
    note = (shop.get('notes') or {}).get(ident)
    return ' (added by a trigger%s)' % (', ' + note if note else '')


ABOUT = (('author', 'Author'), ('players_recommended', 'Players'), ('description', 'Description'),
         ('loading_title', 'Loading screen'), ('loading_subtitle', ''), ('loading_text', ''))


def _about_section(about):
    rows = [(label, about[k]) for k, label in ABOUT if about.get(k)]
    if not rows:
        return ''
    return '<section><h2>About the map</h2>%s</section>' % ''.join(
        '<p>%s%s</p>' % ('<b>%s:</b> ' % _e(label) if label else '', _e(v).replace('\n', '<br>')) for label, v in rows)


def _skills(h):
    skills = h.get('skills') or []
    own = [k for k in skills if not k.get('given')]
    given = [k for k in skills if k.get('given')]
    out = '\n\n'.join(k['name'] + (': ' + k['what'] if k.get('what') else '') for k in own)
    if not out:
        out = ', '.join((h.get('abilities') or [])[:len(h.get('abilities') or []) - len(given)])
    elif not h.get('learns', True):
        out = 'Has (not learned):\n' + out
    if given:
        out += ('\n\n' if out else '') + 'Given by a trigger:\n' + '\n\n'.join(
            '%s (%s)%s' % (k['name'], k['given'], ': ' + k['what'] if k.get('what') else '') for k in given)
    return out or 'none listed'


def _what(it):
    out = it.get('what') or ''
    extra = ', '.join(x for x in (it.get('class') or '', 'level %s' % it['level'] if it.get('level') else '') if x)
    return out + ('\n(%s)' % extra if extra and out else extra)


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
    nameless = sorted({_shown(i['id']) for i in d.get('items') or [] if i['name'] == _shown(i['id'])})
    out += ['', '## Check by hand before you publish', '',
            '- A quest, a hero or a shop the triggers hide or unlock later shows here as if it were always there.',
            '- An item, a unit or a command whose raw code the script computes (a table, a save code, a random '
            'pick) is not seen.',
            '- Places are the points the editor wrote; a region shows its center.',
            '']
    if 'items' in secs:
        out.insert(-1, '- Items without a name: ' + (', '.join(nameless[:40]) or 'none') +
                   (' ...' if len(nameless) > 40 else ''))
        mute = sorted({_shown(i['id']) for i in d.get('items') or [] if not i.get('what')})
        out.insert(-1, '- Items without a tooltip in the map or the game: ' + (', '.join(mute[:40]) or 'none') +
                   (' ...' if len(mute) > 40 else ''))
        out.insert(-1, '- Monsters are the hostile units the editor placed and the ones a trigger creates for a '
                       'hostile player with a type the script writes (a type it computes is not seen; a table entry '
                       'is every entry written to the table). A camp is the placed hostile units within %d of each '
                       'other.' % CAMP_RANGE)
    if d.get('strings_missing'):
        out.insert(-1, '- %d texts of the script name a string the war3map.wts of the map does not have: they are '
                       'left out (a quest with no other text shows the TRIGSTR_ of its title).' % d['strings_missing'])
    tips = d.get('tips')
    if tips is not None and tips.missing:
        left = sorted(set(tips.missing))
        out.insert(-1, '- Tooltip values the map and the game do not have (shown as ?): ' + ', '.join(left[:20]) +
                   (' ...' if len(left) > 20 else ''))
    if tips is not None and tips.unsaid:
        out.insert(
            -1,
            '- %d tooltips name a string the war3map.wts of the map does not have (%s): the guide '
            'leaves them out (a name shows its raw id).' % (len(tips.unsaid), ', '.join(sorted(tips.unsaid)[:5])),
        )
    if d.get('modes'):
        out.insert(-1, '- Difficulty modes are the dialog buttons and commands whose text names a difficulty: '
                       'check that each one is one.')
    return '\n'.join(out)
