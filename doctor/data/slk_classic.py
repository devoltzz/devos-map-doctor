# Puts the SLK tables of a map saved for Reforged back in the columns an older classic game reads.
import re


BS = chr(92)
TABLES = tuple(
    'Units' + BS + n
    for n in (
        'UnitUI.slk',
        'UnitData.slk',
        'UnitBalance.slk',
        'UnitWeapons.slk',
        'UnitAbilities.slk',
        'AbilityData.slk',
        'AbilityBuffData.slk',
        'ItemData.slk',
        'UpgradeData.slk',
        'DestructableData.slk',
    )
) + ('Doodads' + BS + 'Doodads.slk',)
_RACES = ('Human', 'Orc', 'Undead', 'NightElf', 'Neutral', 'Campaign', 'Common', 'Item')
PROFILES = tuple('Units' + BS + '%s%s%s.txt' % (r, k, s) for r in _RACES for k in ('Unit', 'Ability', 'Upgrade')
                 for s in ('Func', 'Strings')) + tuple('Units' + BS + n for n in (
                     'ItemFunc.txt', 'ItemStrings.txt', 'UnitSkin.txt', 'ItemSkin.txt', 'AbilitySkin.txt',
                     'UpgradeSkin.txt', 'DestructableSkin.txt')) + ('Doodads' + BS + 'DoodadSkins.txt',)
RX_NUMBER = re.compile(r'^-?(?:\d+\.?\d*|\.\d+)$')
RX_CELL = re.compile(r'^C((?:;[XY]\d+)*)(?:;[^K;][^;]*)*;K(.*)$')


def _cells(raw):
    text = raw.decode('utf-8', 'surrogateescape')
    cells = {}
    x = y = 0
    for line in re.split(r'\r\r\n|\r\n|\n|\r', text):
        if not line.startswith('C;'):
            continue
        m = RX_CELL.match(line)
        if not m:
            continue
        for part in m.group(1).split(';')[1:]:
            if part[0] == 'X':
                x = int(part[1:])
            else:
                y = int(part[1:])
        cells[(y, x)] = m.group(2)
    return cells


def _text(tok):
    return tok[1:-1] if len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"' else tok


class _Table(object):
    def __init__(self, raw):
        self.newline = '\r\n' if b'\r\n' in raw else '\n'
        cells = _cells(raw)
        head = sorted((x, _text(t)) for (y, x), t in cells.items() if y == 1)
        self.cols = [c for _x, c in head]
        self.xcol = dict((c.lower(), x) for x, c in reversed(head))
        self.rows = {}
        for (y, x), t in cells.items():
            if y > 1:
                self.rows.setdefault(y, {})[x] = t
        self.by_id = {}
        for y in sorted(self.rows):
            t = self.rows[y].get(1)
            if t is not None:
                self.by_id.setdefault(_text(t).lower(), y)

    def value(self, rid, col):
        y, x = self.by_id.get(rid), self.xcol.get(col.lower())
        if y is None or x is None:
            return None
        return self.rows[y].get(x)


def _token(v):
    v = v.strip()
    if RX_NUMBER.match(v):
        return v
    return '"%s"' % v.replace('"', "'")


def map_profile(read, names=PROFILES):
    from doctor.data import slk
    out = {}
    for n in names:
        raw = read(n)
        if not raw:
            continue
        for sec, fields in slk.parse_ini_bytes(raw).items():
            d = out.setdefault(sec.strip().lower(), {})
            for k, v in fields.items():
                d[k.strip().lower()] = v
    return out


def convert(map_slk, target_slk, profile):
    m, t = _Table(map_slk), _Table(target_slk)
    info = {'missing': [], 'dropped': [], 'rows_out': [], 'from_profile': 0, 'from_game': 0, 'empty': 0,
            'rows': len(m.rows), 'id_renamed': False}
    if not m.cols or not t.cols:
        return None, info
    missing = [c for c in t.cols[1:] if c.lower() not in m.xcol]
    dropped = [c for c in m.cols[1:] if c.lower() not in t.xcol]
    fora = set()
    if 'code' in m.xcol and 'code' in t.xcol:
        codigos = set(_text(t.value(r, 'code') or '').lower() for r in t.by_id) | set(t.by_id)
        for y, row in m.rows.items():
            cod = _text(row.get(m.xcol['code'], '')).lower()
            if cod and cod not in codigos:
                fora.add(y)
                info['rows_out'].append('%s (%s)' % (_text(row.get(1, '')), _text(row.get(m.xcol['code'], ''))))
    if not missing and not dropped and not fora:
        return None, info
    info['missing'], info['dropped'] = missing, dropped
    info['id_renamed'] = m.cols[0] != t.cols[0]
    cols = list(t.cols)
    linhas = [y for y in sorted(m.rows) if y not in fora]
    out = ['ID;PWXL;N;E', 'B;X%d;Y%d;D0' % (len(cols), len(linhas) + 1)]
    for x, c in enumerate(cols, 1):
        out.append('C;X%d;Y1;K"%s"' % (x, c))
    lost = set(c.lower() for c in missing)
    for ny, y in enumerate(linhas, 2):
        row = m.rows[y]
        rid = _text(row.get(1, '')).lower()
        p = profile.get(rid) or {}
        for x, c in enumerate(cols, 1):
            low = c.lower()
            if low in lost:
                v = p.get(low + ':sd', p.get(low))
                if v:
                    tok = _token(v)
                    info['from_profile'] += 1
                else:
                    tok = t.value(rid, c)
                    if tok is None:
                        info['empty'] += 1
                        continue
                    info['from_game'] += 1
            else:
                tok = row.get(m.xcol[low] if x > 1 else 1)
                if tok is None:
                    continue
            out.append('C;X%d;Y%d;K%s' % (x, ny, tok))
    out.append('E')
    return (m.newline.join(out) + m.newline).encode('utf-8', 'surrogateescape'), info
