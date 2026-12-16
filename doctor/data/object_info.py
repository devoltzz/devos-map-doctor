# What the objects of a map are, from its object data over the tables of the game: item tooltips with the ability values filled in, prices, hero stats and abilities, unit levels and drops.
import re
import struct

from doctor.data import objbin
from doctor.data import slk


W3T = {'unam': 'name', 'utip': 'tip', 'utub': 'ubertip', 'ides': 'description', 'igol': 'goldcost',
       'ilum': 'lumbercost', 'ilev': 'level', 'iuse': 'uses', 'icla': 'class', 'iabi': 'abillist'}
W3U = {'unam': 'name', 'utip': 'tip', 'utub': 'ubertip', 'ides': 'description', 'ugol': 'goldcost',
       'ulum': 'lumbercost', 'ulev': 'level', 'uhpm': 'hp', 'umpm': 'manan', 'udef': 'def', 'ua1b': 'dmgplus1',
       'ua1d': 'dice1', 'ua1s': 'sides1', 'ustr': 'str', 'uagi': 'agi', 'uint': 'int', 'upra': 'primary',
       'upro': 'propernames', 'uabi': 'abillist'}
W3A = {'anam': 'name', 'atp1': 'tip', 'aub1': 'ubertip', 'aret': 'researchtip', 'arut': 'researchubertip',
       'alev': 'levels'}
W3A_LEVELED = {'adur': 'dur', 'ahdu': 'herodur', 'acdn': 'cool', 'amcs': 'cost', 'aare': 'area', 'aran': 'rng',
               'acas': 'cast'}
DATA_LETTERS = 'abcdefghi'
KEEP = frozenset(list(W3T.values()) + list(W3U.values()) + list(W3A.values()))
W3T_EXTRA = {'iico': 'art'}
W3U_EXTRA = {'uico': 'art', 'usei': 'sellitems', 'umki': 'makeitems', 'useu': 'sellunits', 'upoi': 'points',
             'ua1c': 'cool1', 'ua1r': 'rangen1', 'umvs': 'spd', 'ustp': 'strplus', 'uagp': 'agiplus',
             'uinp': 'intplus', 'uhab': 'heroabillist'}
W3A_EXTRA = {'aart': 'art'}
KEEP_EXTRA = KEEP | frozenset(list(W3T_EXTRA.values()) + list(W3U_EXTRA.values()) + ['code', 'rangen1'])
MAP_TABLES_EXTRA = ('Units\\UnitData.slk',)
LEVEL_TEXT = ('tip', 'ubertip')
MAP_TABLES = ('Units\\ItemData.slk', 'Units\\UnitBalance.slk', 'Units\\UnitWeapons.slk', 'Units\\AbilityData.slk',
              'Units\\UnitAbilities.slk')
GAME_TABLES = ('itemdata.slk', 'unitbalance.slk', 'unitweapons.slk', 'abilitydata.slk', 'unitabilities.slk')
RX_GAME_STRINGS = re.compile(r'_locales\\enus\.w3mod:units\\\w+strings\.txt$')
RX_PLACEHOLDER = re.compile(r'<(\w{4}),(\w+?)(\d*)(?:,(%|\.))?>')
RX_COLOR = re.compile(r'\|c[0-9a-fA-F]{8}|\|r', re.I)
RX_TRIGSTR = re.compile(r'TRIGSTR_(\d+)')
RX_DATA_COLUMN = re.compile(r'(?:data[a-i]|dur|herodur|cool|cost|area|rng|cast)\d+$')
LEVELED = ('dur', 'herodur', 'cool', 'cost', 'area', 'rng', 'cast')
EMPTY = ('', '-', '_')
RX_CUT = re.compile('\ufffd+"?$')
_GAME = None


def _text(v):
    v = '' if v is None else str(v)
    if any('\udc80' <= c <= '\udcff' for c in v):
        v = v.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace')
    return RX_CUT.sub('', v)


def _first_level(v):
    if '","' in v:
        return v.split('","')[0].strip('"').rstrip('\ufffd')
    return v


def _last_level(v):
    if '","' in v:
        return v.split('","')[-1].strip('"').rstrip('�')
    return ''


def _kind_of(name):
    n = name.lower().rsplit('\\', 1)[-1]
    for word, kind in (('upgrade', 'upgrade'), ('ability', 'ability'), ('item', 'item'), ('unit', 'unit')):
        if word in n:
            return kind
    return None


def _row_into(table, ident, fields, keep=KEEP, kind=None):
    row = table.setdefault(ident, {})
    if kind and keep is KEEP_EXTRA:
        row.setdefault('kind', kind)
    for k, v in fields.items():
        k = str(k).lower()
        v = _text(v)
        if v.strip() in EMPTY:
            continue
        if k in keep:
            if k in LEVEL_TEXT:
                if keep is KEEP_EXTRA and _last_level(v):
                    row.setdefault(k + '_last', _last_level(v))
                v = _first_level(v)
            row.setdefault(k, v)
        elif RX_DATA_COLUMN.match(k):
            row.setdefault('data', {}).setdefault(k, v)


def _tables(read_bytes, slks, profiles, keep=KEEP):
    out = {}
    for name in profiles:
        data = read_bytes(name)
        if data:
            try:
                for ident, fields in slk.parse_ini_bytes(data).items():
                    if len(str(ident)) == 4:
                        _row_into(out, str(ident), fields, keep, _kind_of(name))
            except Exception:
                pass
    for name in slks:
        data = read_bytes(name)
        if data:
            try:
                for ident, fields in slk.parse_slk_bytes(data)[1].items():
                    if len(str(ident)) == 4:
                        _row_into(out, str(ident), fields, keep, _kind_of(name))
            except Exception:
                pass
    return out


_GAME_EXTRA = None


def game_info(extra=False):
    global _GAME, _GAME_EXTRA
    if extra:
        if _GAME_EXTRA is None:
            _GAME_EXTRA = _game_tables(KEEP_EXTRA, GAME_TABLES + ('unitdata.slk',))
        return _GAME_EXTRA
    if _GAME is None:
        _GAME = _game_tables(KEEP, GAME_TABLES)
    return _GAME


def _game_tables(keep, game_tables):
    try:
        from doctor.data import casc_wc3
        casc = casc_wc3.CascWC3()
        try:
            keys = casc.file_set
            strings = sorted(k for k in keys if RX_GAME_STRINGS.search(k))
            byname = {}
            for n in game_tables:
                for prefix in ('war3.w3mod:_balance\\custom_v1.w3mod:units\\', 'war3.w3mod:units\\'):
                    if prefix + n in keys:
                        byname[n] = prefix + n
                        break

            def rb(name):
                k = byname.get(name, name)
                return casc.read_data(keys[k][0]) if k in keys else None
            return _tables(rb, list(byname), strings, keep)
        finally:
            casc.on_close()
    except Exception:
        return {}


def _profiles():
    from doctor.data import slk_patch
    return slk_patch.PROFILES


def _decode(b):
    if isinstance(b, str):
        return b
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return b.decode('utf-8', 'replace')


def _value(vt, val):
    if vt == 3:
        return _decode(val).rstrip('\ufffd')
    if vt == 0:
        return str(struct.unpack('<i', val)[0])
    x = struct.unpack('<f', val)[0]
    return ('%.3f' % x).rstrip('0').rstrip('.')


def _object_data(read, extra=False):
    set_by, made, last = {}, {}, {}
    for ext, fields, levels in (('w3t', W3T, False), ('w3u', W3U, False), ('w3a', W3A, True)):
        if extra:
            fields = dict(fields, **{'w3t': W3T_EXTRA, 'w3u': W3U_EXTRA, 'w3a': W3A_EXTRA}[ext])
        for name in ('war3map.' + ext, 'war3mapSkin.' + ext):
            data = read(name)
            if not data:
                continue
            try:
                _v, tables, _end = objbin.read_data(data, levels)
            except Exception:
                continue
            for ti, objs in enumerate(tables):
                for original, new, mods in objs:
                    ident = new if (ti and new.strip('\x00')) else original
                    made.setdefault(ident, original)
                    row = set_by.setdefault(ident, {})
                    if extra:
                        row.setdefault('kind', {'w3t': 'item', 'w3u': 'unit', 'w3a': 'ability'}[ext])
                    for mid, vt, lvl, dptr, val in mods:
                        try:
                            v = _value(vt, val)
                        except Exception:
                            continue
                        if mid in fields:
                            col = fields[mid]
                            if col in LEVEL_TEXT and lvl not in (None, 0, 1):
                                if extra and (ident, col) not in last or extra and lvl >= last[(ident, col)][0]:
                                    last[(ident, col)] = (lvl, v)
                                continue
                            row.setdefault(col, v)
                        if levels and lvl:
                            if mid in W3A_LEVELED:
                                row.setdefault('data', {})['%s%d' % (W3A_LEVELED[mid], lvl)] = v
                            elif dptr and 1 <= dptr <= 9:
                                row.setdefault('data', {})['data%s%d' % (DATA_LETTERS[dptr - 1], lvl)] = v
    for (ident, col), (_lvl, v) in last.items():
        set_by[ident].setdefault(col + '_last', v)
    return set_by, made


def info(read, game=True, extra=False):
    base = game_info(extra) if game else {}
    if extra:
        own = _tables(read, MAP_TABLES + MAP_TABLES_EXTRA, _profiles(), KEEP_EXTRA)
    else:
        own = _tables(read, MAP_TABLES, _profiles())
    set_by, made = _object_data(read, extra)
    out = {}
    for ident in set(base) | set(own) | set(set_by):
        root = made.get(ident, ident)
        row, data = {}, {}
        for src in (set_by.get(ident), own.get(ident), own.get(root) if root != ident else None,
                    base.get(ident), base.get(root) if root != ident else None):
            if not src:
                continue
            for k, v in src.items():
                if k == 'data':
                    for dk, dv in v.items():
                        data.setdefault(dk, dv)
                else:
                    row.setdefault(k, v)
        if data:
            row['data'] = data
        if root != ident:
            row['base'] = root
        out[ident] = row
    return out


def _number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _derived(row, col):
    n = dict((k, _number(row.get(k))) for k in ('dmgplus1', 'dice1', 'sides1', 'hp'))
    if col == 'realhp':
        return n['hp']
    if n['dmgplus1'] is None or n['dice1'] is None or n['sides1'] is None:
        return None
    lo, hi = n['dmgplus1'] + n['dice1'], n['dmgplus1'] + n['dice1'] * n['sides1']
    return {'mindmg': lo, 'maxdmg': hi, 'avgdmg': (lo + hi) / 2}.get(col)


def _fmt(x):
    return str(int(x)) if x == int(x) else ('%.2f' % x).rstrip('0').rstrip('.')


def clean(raw, table=None, strings=None, missing=None):
    strings = strings or {}
    s = RX_TRIGSTR.sub(lambda m: strings.get(int(m.group(1)), m.group(0)), raw or '')

    def fill(m):
        aid, col, lvl, flag = m.group(1), m.group(2).lower(), m.group(3) or '1', m.group(4)
        row = (table or {}).get(aid) or {}
        data = row.get('data') or {}
        v = data.get(col + lvl)
        if v is None and col in LEVELED and lvl != '1':
            v = data.get(col + '1')
        if v is None:
            v = row.get(col + (m.group(3) or '')) or row.get(col) or _derived(row, col)
        x = _number(v)
        if x is None:
            if missing is not None:
                missing.append(m.group(0))
            return '?'
        return _fmt(x * 100) if flag == '%' else _fmt(x)
    s = RX_PLACEHOLDER.sub(fill, s)
    s = s.replace('|n', '\n').replace('|N', '\n')
    s = RX_COLOR.sub('', s)
    return '\n'.join(' '.join(line.split()) for line in s.split('\n')).strip()


def text(table, ident, field, strings=None):
    return clean(((table or {}).get(ident) or {}).get(field) or '', table, strings)
