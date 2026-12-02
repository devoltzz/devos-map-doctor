# The heroes' bottom row abilities on Q W E R, with the tooltips' key hints, written into the map's ability object data.
import collections
import io
import os
import re
import sys


LETTERS = 'QWER'
_SEC = re.compile(r'^\[(\w{4})\]\s*$')


def _read_slk(p):
    line_list = collections.defaultdict(dict)
    y = 0
    for txt_ln in io.open(p, encoding='utf-8', errors='surrogateescape'):
        if not txt_ln.startswith('C;'):
            continue
        x = k = None
        for q in txt_ln.rstrip('\r\n').split(';')[1:]:
            if q[:1] == 'X':
                x = int(q[1:])
            elif q[:1] == 'Y':
                y = int(q[1:])
            elif q[:1] == 'K':
                k = q[1:].strip('"')
        if k is not None and x is not None:
            line_list[y][x] = k
    header = line_list.pop(1, {})
    out = {}
    for _y, r in line_list.items():
        d = dict((header[x], v) for x, v in r.items() if x in header)
        if header.get(1) in d:
            out[d[header[1]]] = d
    return out


def _find(units, fname):
    for f in os.listdir(units):
        if f.lower() == fname.lower():
            return os.path.join(units, f)
    return None


class _Txt(object):
    def __init__(self, p):
        self.p = p
        self.raw_bytes = open(p, 'rb').read()
        self.line_list = self.raw_bytes.decode('utf-8', 'surrogateescape').splitlines(True)
        self.sections = {}
        cur = None
        for i, txt_ln in enumerate(self.line_list):
            m = _SEC.match(txt_ln)
            if m:
                cur = m.group(1)
                self.sections.setdefault(cur, []).append(i)

    def band(self, oid):
        for begin in self.sections.get(oid, []):
            end_pos = begin + 1
            while end_pos < len(self.line_list) and not _SEC.match(self.line_list[end_pos]):
                end_pos += 1
            yield begin, end_pos

    def fields(self, oid):
        d = collections.defaultdict(list)
        for begin, end_pos in self.band(oid):
            for i in range(begin + 1, end_pos):
                txt_ln = self.line_list[i]
                if '=' in txt_ln and not txt_ln.startswith('//'):
                    d[txt_ln.split('=', 1)[0].strip().lower()].append(i)
        return d

    def field_value(self, i):
        return self.line_list[i].split('=', 1)[1].rstrip('\r\n')

    def swap(self, i, field_value):
        txt_ln = self.line_list[i]
        hash_key = txt_ln.split('=', 1)[0]
        end_pos = txt_ln[len(txt_ln.rstrip('\r\n')):]
        self.line_list[i] = hash_key + '=' + field_value + end_pos

    def put_value(self, oid, hash_key, field_value):
        begin, end_pos = next(self.band(oid))
        nl = '\r\n' if self.line_list[begin].endswith('\r\n') else '\n'
        k = end_pos
        while k > begin + 1 and not self.line_list[k - 1].strip():
            k -= 1
        self.line_list.insert(k, hash_key + '=' + field_value + nl)
        self.sections = {}
        cur = None
        for i, txt_ln in enumerate(self.line_list):
            m = _SEC.match(txt_ln)
            if m:
                cur = m.group(1)
                self.sections.setdefault(cur, []).append(i)

    def save(self):
        new_text = ''.join(self.line_list).encode('utf-8', 'surrogateescape')
        if new_text != self.raw_bytes:
            open(self.p, 'wb').write(new_text)
            self.raw_bytes = new_text
            return True
        return False


def _coord(v):
    v = (v or '').strip().strip('"')
    x, _, y = v.partition(',')
    try:
        return int(x.strip() or 0), int(y.strip() or 0)
    except ValueError:
        return None


def color_groups(clusters, preferred):
    neighbors = collections.defaultdict(set)
    for g in clusters:
        if len(set(g)) > len(LETTERS):
            raise ValueError('more than %d abilities on the row: %s' % (len(LETTERS), ','.join(g)))
        for a in g:
            neighbors[a].update(b for b in g if b != a)
    nodes = sorted(neighbors, key=lambda a: (-len(neighbors[a]), a))
    for g in clusters:
        for a in g:
            if a not in neighbors:
                neighbors[a] = set()
                nodes.append(a)
    color = {}
    sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))

    def options(a):
        p = preferred.get(a)
        slot_order = ([p] if p in range(len(LETTERS)) else []) + [c for c in range(len(LETTERS)) if c != p]
        used_entries = set(color[b] for b in neighbors[a] if b in color)
        return [c for c in slot_order if c not in used_entries]

    def next_steps():
        best = None
        for a in nodes:
            if a in color:
                continue
            n = len(options(a))
            if best is None or n < best[0]:
                best = (n, a)
                if n == 0:
                    break
        return best[1] if best else None

    def fits():
        a = next_steps()
        if a is None:
            return True
        for c in options(a):
            color[a] = c
            if fits():
                return True
            del color[a]
        return False

    if not fits():
        raise ValueError('there isn' + "'" + 't a distinct column for all the abilities')
    return color


MARKS = 'ZXCV' + LETTERS


def _swap_tip(v, old_ones, new_one):
    ls = ''.join(sorted(set((''.join(old_ones) + MARKS).upper()) - set([new_one])))
    if not ls:
        return v, 0
    rx = re.compile(r'\((\|c[0-9a-fA-F]{8})?([' + re.escape(ls) + r'])(\|r)?\)')
    return rx.subn(lambda m: '(' + (m.group(1) or '') + new_one + (m.group(3) or '') + ')', v)


def applies(units, hero_ids=None, log=None, save=True):
    log = log or (lambda s: None)
    ua = _find(units, 'unitabilities.slk')
    if not ua:
        raise ValueError('no unitabilities.slk in %s' % units)
    tab = _read_slk(ua)
    txts = [_Txt(os.path.join(units, f)) for f in sorted(os.listdir(units)) if f.lower().endswith('.txt')]

    def where(oid):
        return [t for t in txts if oid in t.sections]

    def field_id(oid, fname):
        for t in where(oid):
            c = t.fields(oid)
            if c.get(fname):
                return t.field_value(c[fname][0])
        return None

    if hero_ids is None:
        hero_ids = [u for u, r in sorted(tab.items()) if r.get('heroAbilList', '').strip('_ ')]
    clusters, pref, nameless = [], {}, set()
    for h in hero_ids:
        lst = [a for a in tab.get(h, {}).get('heroAbilList', '').split(',') if a.strip() and a.strip() != '_']
        g = []
        for a in lst:
            a = a.strip()
            if not where(a):
                nameless.add(a)
                continue
            c = _coord(field_id(a, 'buttonpos'))
            if c and c[1] == 2:
                g.append(a)
                pref.setdefault(a, c[0])
        if g:
            clusters.append(g)
    name_conflicts = sum(1 for g in clusters if len(set(pref[a] for a in g)) != len(g))
    color = color_groups(clusters, pref)
    info = collections.OrderedDict([('hero_ids', len(clusters)), ('key_candidates', len(color)),
                                    ('column_changed', sorted(a for a in color if color[a] != pref.get(a))),
                                    ('conflicts_before', name_conflicts), ('tips', 0), ('tips_without_key', []),
                                    ('no_section', sorted(nameless)), ('file_set', [])])
    for a in sorted(color):
        c = color[a]
        L = LETTERS[c]
        ts = where(a)
        old_hk = field_id(a, 'hotkey') or ''
        old_rhk = field_id(a, 'researchhotkey') or ''
        achou = set()
        for t in ts:
            cs = t.fields(a)
            for fname, val in (('buttonpos', '%d,2' % c), ('unbuttonpos', '%d,2' % c), ('hotkey', L),
                               ('unhotkey', L), ('researchhotkey', L), ('researchbuttonpos', '%d,0' % c)):
                for i in cs.get(fname, []):
                    t.swap(i, val)
                    achou.add(fname)
            for fname in ('tip', 'untip', 'researchtip'):
                old_keys = (old_hk, old_rhk)
                for i in cs.get(fname, []):
                    v = t.field_value(i)
                    new_text, n = _swap_tip(v, old_keys, L)
                    if n:
                        t.swap(i, new_text)
                        info['tips'] += 1
                    elif not re.search(r'\((\|c[0-9a-fA-F]{8})?' + L + r'(\|r)?\)', v):
                        if re.search(r'\((\|c[0-9a-fA-F]{8})?[A-Z](\|r)?\)', v):
                            info['tips_without_key'].append('%s %s' % (a, fname))
        tgt = next((t for t in ts if t.fields(a).get('buttonpos')), ts[0])
        for fname, hash_key, val in (('buttonpos', 'Buttonpos', '%d,2' % c), ('hotkey', 'Hotkey', L),
                                     ('researchhotkey', 'Researchhotkey', L),
                                     ('researchbuttonpos', 'Researchbuttonpos', '%d,0' % c)):
            if fname not in achou:
                tgt.put_value(a, hash_key, val)
    info['learn_relocated'] = []
    by_ability = collections.defaultdict(list)
    for h in hero_ids:
        for a in [x.strip() for x in tab.get(h, {}).get('heroAbilList', '').split(',') if x.strip() not in ('', '_')]:
            by_ability[a].append(h)

    def rpos(a):
        c = _coord(field_id(a, 'researchbuttonpos'))
        return c if c else (0, 0)

    def occupied(h, outside):
        lst = [x.strip() for x in tab.get(h, {}).get('heroAbilList', '').split(',') if x.strip() not in ('', '_')]
        return set(((color[x], 0) if x in color else rpos(x)) for x in lst if x != outside and where(x))

    for a in sorted(by_ability):
        if a in color or not where(a):
            continue
        hs = by_ability[a]
        if not any(rpos(a) in occupied(h, a) for h in hs):
            continue
        bp = _coord(field_id(a, 'buttonpos'))
        slot_order = ([bp] if bp else []) + [(x, y) for y in (1, 2) for x in range(len(LETTERS))]
        free_slot = next((s for s in slot_order if all(s not in occupied(h, a) for h in hs)), None)
        if free_slot is None:
            continue
        val = '%d,%d' % free_slot
        done = False
        for t in where(a):
            for i in t.fields(a).get('researchbuttonpos', []):
                t.swap(i, val)
                done = True
        if not done:
            tgt = next((t for t in where(a) if t.fields(a).get('buttonpos')), where(a)[0])
            tgt.put_value(a, 'Researchbuttonpos', val)
        info['learn_relocated'].append('%s %s' % (a, val))
    if save:
        for t in txts:
            if t.save():
                info['file_set'].append(os.path.basename(t.p))
    log(
        'qwer_keys: %d heroes, %d abilities (column changed on %d; %d heroes with a repeated slot before), %d tip(s), '
        'files %s'
        % (
            info['hero_ids'],
            info['key_candidates'],
            len(info['column_changed']),
            name_conflicts,
            info['tips'],
            ','.join(info['file_set']) or '-',
        )
    )
    return info


OBJ_FIELDS = {'buttonpos': ('abpx', 'abpy'), 'unbuttonpos': ('aubx', 'auby'),
              'researchbuttonpos': ('arpx', 'arpy'), 'hotkey': 'ahky', 'unhotkey': 'auhk', 'researchhotkey': 'arhk',
              'tip': 'atp1', 'untip': 'aut1', 'researchtip': 'aret'}
OBJ_LEVELED = ('atp1', 'aut1')
OBJ_TYPE = {'abpx': 0, 'abpy': 0, 'aubx': 0, 'auby': 0, 'arpx': 0, 'arpy': 0}
HINT_COLOR = '|cffffcc00'
_RX_IN_WORD = re.compile(r'(?<!\()\|c[0-9a-fA-F]{8}([A-Za-z])\|r')


def _hint_in_word(v, olds, new):
    if re.search(r'\((\|c[0-9a-fA-F]{8})?[A-Z](\|r)?\)', v):
        return v, 0
    ups = set(x.upper() for x in olds if x)
    m = next((m for m in _RX_IN_WORD.finditer(v) if m.group(1).upper() in ups), None)
    if m is None:
        return v, 0
    v = v[:m.start()] + m.group(1) + v[m.end():]
    mark = ' (%s%s|r)' % (HINT_COLOR, new)
    cut = v.find(' - [')
    return (v[:cut] + mark + v[cut:] if cut >= 0 else v.rstrip() + mark), 1


def _new_hint(v, olds, new):
    out, n = _swap_tip(v, olds, new)
    if n:
        return out, n
    return _hint_in_word(v, olds, new)


def _abil_list(row, key):
    return [x.strip() for x in (row.get(key) or '').split(',') if x.strip() not in ('', '_')]


def map_tables(read, progress=None):
    import shutil
    import tempfile
    _kk = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kk'))
    from doctor.data import objects
    p = progress or (lambda s: None)
    tmp = tempfile.mkdtemp(prefix='qwer_')
    try:
        for n in ('war3map.w3u', 'war3map.w3a', 'war3map.w3t', 'war3map.wts', 'war3map.w3i'):
            d = read(n)
            if d:
                with open(os.path.join(tmp, n), 'wb') as f:
                    f.write(d)
        p('Reading the game\'s object tables')
        w3i = os.path.join(tmp, 'war3map.w3i')
        layer = objects.w3i_balance(w3i)[0] if os.path.isfile(w3i) else 'custom_v1'
        base = objects.GameBase(balance=layer)
        details = {}
        units, abils, items = objects.w3u_tables(tmp, base=base, stats=details)
        wts = objects.read_wts(os.path.join(tmp, 'war3map.wts')) if os.path.isfile(os.path.join(tmp, 'war3map.wts')) \
            else {}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for kind, name, tab in (('unit', 'war3mapSkin.w3u', units), ('ability', 'war3mapSkin.w3a', abils)):
        d = read(name)
        if not d:
            continue
        meta = base.metadata(kind)
        multi = objects._multipart(meta)
        per_level = objects._tips_per_level(meta) if kind == 'ability' else set()
        raw_data = base.raw_data(kind)
        _v, objs, _e = objects.read_objects_bytes(d, kind == 'ability', name)
        for _t, orig, new, mods in objs:
            key = new if new.strip('\0') else orig
            rec = tab.setdefault(key, dict(tab.get(orig) or {}))
            levels = objects.apply_modifications(
                kind, rec, raw_data.get(orig, {}), mods, meta, multi, per_level, wts, details
            )
            for field, lst in levels.items():
                old = list(rec.get(field + '_lv') or ([rec[field]] if field in rec else []))
                lst = [x if x != '' else (old[i] if i < len(old) else '') for i, x in enumerate(lst)]
                lst += old[len(lst):]
                if lst:
                    rec[field] = lst[0]
                    if len(lst) > 1:
                        rec[field + '_lv'] = lst
    return units, abils, items


def plan_map(read, progress=None):
    p = progress or (lambda s: None)
    units, abils, items = map_tables(read, p)
    p('Choosing the keys')
    from doctor.data import objbin
    own = set()
    for name in ('war3map.w3u', 'war3mapSkin.w3u'):
        d = read(name)
        if d:
            _v, tabs, _e = objbin.read_data(d, False)
            for ti, objs in enumerate(tabs):
                for orig, new, _m in objs:
                    own.add(new if (ti and new.strip('\0')) else orig)
    heroes_all = [u for u in sorted(units) if _abil_list(units[u], 'heroabillist')]
    heroes = [u for u in heroes_all if u in own]
    from_game = not heroes
    if from_game:
        heroes = list(heroes_all)

    def row2(h):
        out = []
        for a in _abil_list(units[h], 'heroabillist'):
            c = _coord(abils.get(a, {}).get('buttonpos'))
            if a in abils and c and c[1] == 2 and a not in out:
                out.append(a)
        return out
    chosen = set(heroes)
    cand = set(a for h in heroes for a in row2(h))
    grew = not from_game
    while grew:
        grew = False
        for h in heroes_all:
            if h not in chosen and cand & set(row2(h)):
                chosen.add(h)
                cand |= set(row2(h))
                grew = True
    heroes = sorted(chosen)
    groups, pref, too_many = [], {}, []
    for h in heroes:
        g = row2(h)
        if len(g) > len(LETTERS):
            if h in own or from_game:
                too_many.append(h)
            continue
        if g:
            groups.append(g)
            for a in g:
                pref.setdefault(a, _coord(abils[a].get('buttonpos'))[0])
    clashes = sum(1 for g in groups if len(set(pref[a] for a in g)) != len(g))
    try:
        col = color_groups(groups, pref)
    except ValueError:
        col = None
    info = collections.OrderedDict([
        ('heroes', len(groups)), ('map_heroes', len([h for h in heroes if h in own])), ('from_game', from_game),
        ('abilities', len(col or {})), ('moved_column', []), ('clashes_before', clashes), ('hints', 0),
        ('hints_left', []), ('too_many', too_many), ('learn_moved', []), ('conflicts', []), ('units_sharing', []),
        ('items_sharing', []), ('no_columns', col is None)])
    changes = {}
    if not col:
        return changes, info
    info['moved_column'] = sorted(a for a in col if col[a] != pref.get(a))

    def put(a, field, value, level=0):
        changes[(a, field, level)] = value

    def put_pos(a, name, x, y):
        raw = abils[a].get(name) or ''
        cur = _coord(raw) if raw.count(',') == 1 and all(x.strip() for x in raw.split(',')) else None
        fx, fy = OBJ_FIELDS[name]
        if not cur or cur[0] != x:
            put(a, fx, x)
        if not cur or cur[1] != y:
            put(a, fy, y)

    for a in sorted(col):
        c, L = col[a], LETTERS[col[a]]
        r = abils[a]
        olds = (r.get('hotkey') or '', r.get('researchhotkey') or '')
        put_pos(a, 'buttonpos', c, 2)
        if r.get('unbuttonpos'):
            put_pos(a, 'unbuttonpos', c, 2)
        put_pos(a, 'researchbuttonpos', c, 0)
        for name in ('hotkey', 'researchhotkey') + (('unhotkey',) if r.get('unhotkey') else ()):
            if (r.get(name) or '') != L:
                put(a, OBJ_FIELDS[name], L)
        for name in ('tip', 'untip', 'researchtip'):
            code = OBJ_FIELDS[name]
            vals = list(r.get(name + '_lv') or ([r[name]] if r.get(name) else []))
            if code not in OBJ_LEVELED:
                vals = vals[:1]
            for i, v in enumerate(vals):
                nv, n = _new_hint(v, olds, L)
                if n:
                    put(a, code, nv, i + 1 if code in OBJ_LEVELED else 0)
                    info['hints'] += 1
                elif re.search(r'\((\|c[0-9a-fA-F]{8})?[A-Z](\|r)?\)', v) and \
                        not re.search(r'\((\|c[0-9a-fA-F]{8})?' + L + r'(\|r)?\)', v):
                    info['hints_left'].append('%s %s' % (a, name))
    by_abil = collections.defaultdict(list)
    for h in heroes:
        for a in _abil_list(units[h], 'heroabillist'):
            by_abil[a].append(h)

    def rpos(a):
        return _coord(abils[a].get('researchbuttonpos')) or (0, 0)

    def taken(h, out):
        return set(((col[x], 0) if x in col else rpos(x)) for x in _abil_list(units[h], 'heroabillist')
                   if x != out and x in abils)
    for a in sorted(by_abil):
        if a in col or a not in abils:
            continue
        hs = by_abil[a]
        if not any(rpos(a) in taken(h, a) for h in hs):
            continue
        bp = _coord(abils[a].get('buttonpos'))
        order = ([bp] if bp else []) + [(x, y) for y in (1, 2) for x in range(len(LETTERS))]
        free = next((s for s in order if all(s not in taken(h, a) for h in hs)), None)
        if free is None:
            continue
        put_pos(a, 'researchbuttonpos', free[0], free[1])
        abils[a]['researchbuttonpos'] = '%d,%d' % free
        info['learn_moved'].append('%s %d,%d' % (a, free[0], free[1]))
    for h in heroes:
        if h not in own and not from_game:
            continue
        mine = dict((col[a], a) for a in row2(h) if a in col)
        for a in _abil_list(units[h], 'abillist'):
            if a in col or a not in abils:
                continue
            bp, hk = _coord(abils[a].get('buttonpos')), (abils[a].get('hotkey') or '').upper()
            if bp and bp[1] == 2 and bp[0] in mine:
                info['conflicts'].append('%s: %s on the slot of %s' % (h, a, mine[bp[0]]))
            elif hk and hk in LETTERS and LETTERS.index(hk) in mine:
                info['conflicts'].append('%s: %s on the key %s of %s' % (h, a, hk, mine[LETTERS.index(hk)]))
    hero_set = set(heroes_all)
    for u in sorted(units):
        if u not in hero_set and set(_abil_list(units[u], 'abillist')) & set(col):
            info['units_sharing'].append(u)
    for i in sorted(items):
        if set(_abil_list(items[i], 'abillist')) & set(col):
            info['items_sharing'].append(i)
    return changes, info


def write_changes(read, changes):
    _kk = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kk'))
    from doctor.data import objects
    left = dict(changes)
    files = {}
    for name in ('war3map.w3a', 'war3mapSkin.w3a'):
        d = read(name)
        if d:
            files[name] = list(objects.read_objects_bytes(d, True, name, with_end=True)[:2])
    target = 'war3mapSkin.w3a' if 'war3mapSkin.w3a' in files else 'war3map.w3a'
    if target not in files:
        files[target] = [2, []]
    made = {}
    for name, (ver, objs) in files.items():
        out = []
        for t, orig, new, mods in objs:
            key = new if new.strip('\0') else orig
            made.setdefault(key, (t, orig, new))
            ms = []
            for m in mods:
                k = (key, m[0], m[2] if m[0] in OBJ_LEVELED else 0)
                if k in changes:
                    v = changes[k]
                    left.pop(k, None)
                    if m[1] == 0:
                        v = int(v)
                    elif m[1] in (1, 2):
                        v = float(v)
                    else:
                        v = str(v).encode('utf-8', 'surrogateescape')
                    m = (m[0], m[1], m[2], m[3], v) + tuple(m[5:])
                ms.append(m)
            out.append((t, orig, new, objects.with_item_sets(ms, mods)))
        files[name][1] = out
    add = collections.defaultdict(list)
    for (a, code, level), v in sorted(left.items()):
        if code in OBJ_TYPE:
            add[a].append((code, 0, level, 0, int(v)))
        else:
            add[a].append((code, 3, level, 0, str(v).encode('utf-8', 'surrogateescape')))
    ver, objs = files[target]
    there = set((new if new.strip('\0') else orig) for _t, orig, new, _m in objs)
    objs = [(t, orig, new, objects.with_item_sets(list(mods) + add.get(new if new.strip('\0') else orig, []), mods))
            for t, orig, new, mods in objs]
    for a in sorted(set(add) - there):
        t, orig, new = made.get(a, (0, a, '\0\0\0\0'))
        objs.append((t, orig, new, add[a]))
    files[target][1] = objs
    out = []
    for name in ('war3map.w3a', 'war3mapSkin.w3a'):
        if name in files:
            b = objects.write_objects_bytes(files[name][0], files[name][1], True)
            if b != read(name):
                out.append((name, b))
    return out


def keys_for(read, progress=None):
    if read('Units\\UnitAbilities.slk'):
        raise ValueError('the map keeps its objects in SLK tables, not object data')
    changes, info = plan_map(read, progress)
    info['fields'] = len(changes)
    return (write_changes(read, changes) if changes else []), info


def key_lines(info, written=True):
    out = []
    if info.get('no_columns'):
        out.append(('warn', 'Hero keys Q W E R: the abilities shared between heroes leave no column for each one; '
                            'nothing changed.'))
        return out
    if not info.get('abilities'):
        out.append(('info', 'Hero keys Q W E R: no hero ability on the bottom row of the command card.'))
        return out
    who = ('the game\'s heroes (the map has none of its own)' if info.get('from_game') else
           '%d hero(es) of the map' % info.get('map_heroes', 0))
    out.append(('info' if written else 'good', 'Hero keys Q W E R: %d ability(ies) of %s on Q W E R, %d moved to '
                                               'another column%s.' % (
                    info['abilities'], who, len(info.get('moved_column') or []),
                    ('; %d hero(es) had two abilities on one button before' % info['clashes_before'])
                    if info.get('clashes_before') else '')))
    if not written:
        out.append(('good', 'Hero keys Q W E R: the map already has them.'))
    if info.get('hints'):
        out.append(('info', '%d tooltip(s) now show the new key.' % info['hints']))
    if info.get('learn_moved'):
        out.append(('info', '%d other hero ability(ies) moved in the learn menu: %s.' % (
            len(info['learn_moved']), ', '.join(info['learn_moved'][:8]))))
    if info.get('hints_left'):
        out.append(('warn', '%d tooltip(s) show a key in brackets that is not the new one: %s.' % (
            len(info['hints_left']), ', '.join(info['hints_left'][:8]))))
    if info.get('conflicts'):
        out.append(('warn', '%d other button(s) of a hero on a Q W E R slot or key (left as they are): %s.' % (
            len(info['conflicts']), '; '.join(info['conflicts'][:6]))))
    if info.get('too_many'):
        out.append(('warn', '%d hero(es) with more than 4 abilities on the bottom row (left as they are): %s.' % (
            len(info['too_many']), ', '.join(info['too_many'][:8]))))
    if info.get('units_sharing') or info.get('items_sharing'):
        out.append(('warn', 'The same abilities are also on %d other unit(s) and %d item(s): their buttons move too.'
                    % (len(info.get('units_sharing') or []), len(info.get('items_sharing') or []))))
    return out
