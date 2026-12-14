# Makes the editor object data (w3u, w3t, w3a) from the SLK and TXT tables of an optimized map.
import collections
import fnmatch
import functools
import os
import re


SPECIES = ('unit', 'item', 'ability')
OBJECT_VERSION = 2
NONE_ID = '\0\0\0\0'
INT_TYPES = frozenset(('bool', 'int', 'attackBits', 'channelFlags', 'channelType', 'deathType', 'defenseTypeInt',
                       'detectionType', 'fullFlags', 'interactionFlags', 'morphFlags', 'pickFlags', 'silenceFlags',
                       'spellDetail', 'stackFlags', 'teamColor', 'versionFlags', 'techAvail'))
USE = {'unit': ('useunit', 'usehero', 'usebuilding', 'usecreep'), 'item': ('useitem',), 'ability': ()}
RX_LEVEL = re.compile(r'^(.*?)(\d+)$')
RX_EFFECT_KEY = re.compile(r'^(?:missile|caster|effect|target|special|areaeffect)art$|^effectsound(?:looped)?$')


def _objetos():
    from doctor.data import objects
    return objects


INTERNAL_NAME = {('unit', 'units\\unitui.slk'): ('name',)}


def map_tables(read, names, species, columns=None, first=False):
    ob = _objetos()
    cfg = ob.OBJ_KINDS[species]
    tab = {}
    for rel in cfg['slk']:
        data = read(rel)
        if not data:
            continue
        _h, rows = ob.slk.parse_slk_bytes(data)
        fora = INTERNAL_NAME.get((species, rel), ())
        for rid, row in rows.items():
            dst = tab.setdefault(rid, {})
            for k, v in row.items():
                if columns is not None and k.lower() not in fora:
                    columns.add(k.lower())
                if v != '' and v is not None and k.lower() not in fora:
                    dst[k.lower()] = v
    ids = set(tab)
    cru = {}
    lower = {n.replace('/', '\\').lower(): n for n in names}
    for pad in list(cfg['txt']) + list(cfg['locale']):
        for low in sorted(k for k in lower if fnmatch.fnmatchcase(k, pad)):
            data = read(lower[low])
            if not data:
                continue
            for sid, sec in ob._raw_ini(data, first).items():
                if sid not in ids:
                    continue
                dst = tab[sid]
                c = cru.setdefault(sid, {})
                for k, v in ob._variants(sec).items():
                    s = ob._unquoted(v)
                    if s == '':
                        continue
                    dst[k] = s
                    c[k] = v
    return tab, cru


def _tipo(meta_type, text):
    if meta_type in INT_TYPES:
        n = _num(text)
        return 2 if n is not None and n != int(n) else 0
    if meta_type == 'real':
        return 1
    if meta_type == 'unreal':
        return 2
    return 3


@functools.lru_cache(maxsize=1 << 16)
def _num(text):
    t = '' if text is None else str(text).strip()
    if t in ('', '-', '_'):
        return 0.0
    try:
        return float(t)
    except ValueError:
        return None


def _norm(text):
    t = '' if text is None else str(text).strip()
    return '' if t in ('-', '_') else t


def _equal(a, b, tipo):
    if tipo != 3:
        x, y = _num(a), _num(b)
        if x is not None and y is not None:
            return abs(x - y) < 1e-6 * max(1.0, abs(x), abs(y))
    return _norm(a) == _norm(b)


def _codes(text):
    return frozenset(x.strip() for x in str(text or '').strip('"').split(',') if x.strip())


class Columns(object):
    def __init__(self, species, meta):
        ob = _objetos()
        self.species = species
        self.simple = {}
        self.levels = {}
        self.levels_all = {}
        self.spec = {}
        self.per_level = set()
        self._known, self._chosen = {}, {}
        self.multi = ob._multipart(meta)
        use = USE[species]
        for code, m in meta.items():
            flags = {k.lower(): v for k, v in m.items() if k.lower().startswith('use')}
            if use and not any(str(flags.get(u) or '0') == '1' for u in use):
                continue
            slk_name = m.get('slk') or ''
            name = (m.get('field') or '').lower()
            if not name:
                continue
            idx = ob._int(m.get('index'), -1)
            data = ob._int(m.get('data'), 0)
            rep = ob._int(m.get('repeat'), 0)
            entry = (code, idx, m.get('type'), data, rep)
            self.spec[code] = (_codes(m.get('useSpecific')), _codes(m.get('notSpecific')))
            if species == 'ability' and slk_name != 'Profile':
                col = name + (ob.LETTERS[data - 1].lower() if 0 < data <= len(ob.LETTERS) else '')
                if rep > 0:
                    self.levels.setdefault(col, entry)
                    self.levels_all.setdefault(col, []).append(entry)
                else:
                    self.simple.setdefault(col, []).append(entry)
            elif species == 'ability' and rep > 0:
                self.per_level.add(name)
                self.levels.setdefault(name + '#', entry)
                self.simple.setdefault(name, []).append(entry)
            else:
                self.simple.setdefault(name, []).append(entry)

    def applies(self, field, code):
        use, excluded = self.spec.get(field, (frozenset(), frozenset()))
        return code in use if use else code not in excluded

    def _of(self, ents, code):
        index = self._chosen.get(id(ents))
        if index is None:
            by_code, rest = {}, []
            for i, e in enumerate(ents):
                use, excluded = self.spec.get(e[0], (frozenset(), frozenset()))
                if use:
                    for c in use:
                        by_code.setdefault(c, []).append(i)
                else:
                    rest.append((i, excluded))
            index = self._chosen[id(ents)] = (by_code, rest)
        by_code, rest = index
        return [ents[i] for i in sorted(by_code.get(code, []) + [i for i, excluded in rest if code not in excluded])]

    def resolve(self, col, code=None):
        key = (col, code)
        out = self._known.get(key)
        if out is None:
            out = self._known[key] = self._resolve(col, code)
        return out

    def _resolve(self, col, code):
        if col in self.simple:
            ents = self.simple[col]
            if code is not None and self.species == 'ability':
                ents = self._of(ents, code)
            return [(c, i, 0, t, d) for c, i, t, d, _r in ents]
        m = RX_LEVEL.match(col)
        if m and m.group(1) in self.levels:
            if code is not None and self.species == 'ability':
                ents = self._of(self.levels_all[m.group(1)], code)
                if not ents:
                    return []
                c, i, t, d, _r = ents[0]
            else:
                c, i, t, d, _r = self.levels[m.group(1)]
            return [(c, i, int(m.group(2)), t, d)]
        return []


def balance_of(w3i_bytes):
    import tempfile
    ob = _objetos()
    if not w3i_bytes:
        return 'custom_v1'
    fd, tmp = tempfile.mkstemp(suffix='.w3i', prefix='slk_objects_')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(w3i_bytes)
        return ob.w3i_balance(tmp)[0]
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


CLASSIC_FOR_OLDER = '1.27b'


def game_of(path=None, version=None):
    from doctor.data import wc3_versions
    if version:
        if wc3_versions.is_reforged(version):
            return None, 'Reforged (the target)'
        v = wc3_versions.normalize(version) or version
        return v, '%s (the target)' % v
    if not path:
        return None, 'Reforged'
    try:
        d = wc3_versions.detect(path)
    except Exception as e:
        return None, 'Reforged (the version of the map was not found: %s)' % str(e)[:60]
    rng = d.get('range')
    if rng == 'pre-1.24':
        return CLASSIC_FOR_OLDER, '%s (the map is older than 1.24)' % CLASSIC_FOR_OLDER
    if rng in ('1.24-1.28', '1.29') and d.get('version'):
        return d['version'], '%s (the map is for %s)' % (d['version'], rng)
    return None, 'Reforged (the map is for %s)' % (rng or 'Reforged')


def game_base(version, w3i=None):
    ob = _objetos()
    if version:
        from doctor.data import wc3_versions
        g = wc3_versions.game(version)
        if g is None:
            raise RuntimeError('the game data of Warcraft III %s is not here' % version)
        return ob.GameBase(casc=g, balance=balance_of(w3i))
    return ob.GameBase(balance=balance_of(w3i))


def _row_fields(cols, row, code=None):
    mapped, unmapped = [], []
    for col, text in row.items():
        if col.endswith('_lv'):
            continue
        r = cols.resolve(col, code)
        if r:
            mapped.append((col, text, r))
        else:
            unmapped.append(col)
    return mapped, unmapped


def _parts(text):
    return text.split(',') if text else []


def _mods_of(species, cols, meta, row, cru_row, base_row, base_cru, rep, code=None):
    ob = _objetos()
    out = []
    mapped, unmapped = _row_fields(cols, row, code if species == 'ability' else None)
    for col in unmapped:
        rep['unmapped'][col] += 1
    levels = _levels(row, base_row) if species == 'ability' and code is not None else None
    listed = set()
    for col, text, targets in mapped:
        for code, idx, level, mtype, data in targets:
            if levels is not None and level > levels:
                rep['above_levels'] = rep.get('above_levels', 0) + 1
                continue
            if species == 'ability' and col in cols.per_level:
                if (col, code) in listed:
                    continue
                listed.add((col, code))
                if levels is None:
                    mine = ob.value_levels((cru_row or {}).get(col), row.get('levels'))
                    theirs = ob.value_levels((base_cru or {}).get(col), base_row.get('levels')) if base_row else []
                else:
                    mine = _per_level((cru_row or {}).get(col), levels)
                    theirs = _per_level((base_cru or {}).get(col), _levels(base_row, None)) if base_row else []
                for i, v in enumerate(mine):
                    if i < len(theirs) and _norm(theirs[i]) == _norm(v):
                        continue
                    out.append((code, 3, i + 1, 0, _value(3, v, True)))
                continue
            btext = base_row.get(col) if base_row else None
            part = text
            if idx >= 0 and (meta[code].get('slk') or '', col) in cols.multi:
                mine, theirs = _parts(text), _parts(btext)
                part = mine[idx] if idx < len(mine) else ''
                btext = theirs[idx] if idx < len(theirs) else ''
            tipo = _tipo(mtype, part)
            if base_row is not None and _equal(part, btext, tipo):
                if not (levels is not None and level > _levels(base_row, None) and (btext is None or btext == '')
                        and level >= 2):
                    continue
            out.append((code, tipo, level, data, _value(tipo, part, (meta[code].get('slk') or '') == 'Profile')))
    final = []
    taken = set()
    for m in out:
        k = (m[0], m[2])
        if k in taken:
            rep['twins'] += 1
            continue
        taken.add(k)
        final.append(m)
    return final


def _levels(row, base_row):
    for r in (row, base_row):
        n = _num((r or {}).get('levels')) if r else None
        if n:
            return max(1, int(n))
    return 1


def _per_level(raw, levels):
    if raw is None or raw == '':
        return []
    ob = _objetos()
    parts = [ob._unquoted(p.strip()) for p in ob._split_levels(raw)]
    return [parts[min(i, len(parts) - 1)] for i in range(levels)]


def _value(tipo, text, profile=False):
    t = _norm(text)
    if tipo == 3 and profile:
        t = t.replace('|n', '\r\n')
    if tipo == 0:
        n = _num(t)
        return int(n) if n is not None else 0
    if tipo in (1, 2):
        n = _num(t)
        return float(n) if n is not None else 0.0
    return t.encode('utf-8', 'surrogateescape').replace(b'\0', b'')


def _prepare_base(base_tab, cols):
    return {k: {c: _norm(v) for c, v in row.items() if _norm(v) != ''} for k, row in base_tab.items()}


def parent_index(base_norm):
    inv = {}
    order = sorted(base_norm)
    for i, k in enumerate(order):
        for cv in base_norm[k].items():
            ids = inv.get(cv)
            if ids is None:
                inv[cv] = [i]
            else:
                ids.append(i)
    import numpy as np
    return dict((cv, np.array(ids, np.intp)) for cv, ids in inv.items()), order


def infer_parent(row, base_norm, candidates=None, index=None):
    mine = {c: _norm(v) for c, v in row.items() if _norm(v) != '' and not c.endswith('_lv')}
    if candidates is not None or not base_norm:
        best = (None, -1, 0)
        for k in (candidates if candidates is not None else sorted(base_norm)):
            b = base_norm[k]
            eq = sum(1 for c, v in mine.items() if b.get(c) == v)
            if eq > best[1]:
                best = (k, eq, len(mine))
        return best
    inv, order = index if index is not None else parent_index(base_norm)
    import numpy as np
    found = [ids for ids in map(inv.get, mine.items()) if ids is not None]
    if not found:
        return (order[0], 0, len(mine))
    count = np.bincount(np.concatenate(found), minlength=len(order))
    k = int(count.argmax())
    return (order[k], int(count[k]), len(mine))


def convert(read, names, species, base, w3i=None, progress=None, complete=False, parents=None):
    ob = _objetos()
    p = progress or (lambda *_a, **_k: None)
    cfg = ob.OBJ_KINDS[species]
    rep = {'rows': 0, 'unchanged': 0, 'originals': 0, 'new': 0, 'mods': 0, 'parent_code': 0, 'parent_inferred': 0,
           'parent_equal_columns': 0, 'parent_columns': 0, 'unmapped': collections.Counter(), 'twins': 0,
           'above_levels': 0}
    p('Reading the %s tables' % species)
    slk_cols = set()
    tab, cru = map_tables(read, names, species, slk_cols, first=not getattr(base, '_has_locales', lambda: True)())
    out = {'file': cfg['map_path'], 'bytes': None, 'objects': [], 'report': rep}
    if not tab:
        return out
    meta = dict((k, v) for k, v in base.metadata(species).items() if _id_ok(k))
    cols = Columns(species, meta)
    base_tab = base.table(species)
    base_cru = base.raw_data(species)
    base_norm = _prepare_base(base_tab, cols)
    parents_index = None
    rep['rows'] = len(tab)
    objs = []
    for k, rid in enumerate(sorted(tab)):
        if k % 200 == 0:
            p('Converting %s %d/%d' % (species, k, len(tab)))
        row = tab[rid]
        if complete:
            row = dict(dict((c, '') for c in sorted(slk_cols)), **row)
        if rid in base_tab:
            mods = _mods_of(species, cols, meta, row, cru.get(rid), base_tab[rid], base_cru.get(rid), rep, rid)
            if not mods:
                rep['unchanged'] += 1
                continue
            objs.append((0, rid, NONE_ID, mods))
            rep['originals'] += 1
        else:
            code = row.get('code') if species == 'ability' else None
            owner = (parents or {}).get(rid.lower())
            if owner and owner in base_tab:
                parent = owner
                rep['parent_file'] = rep.get('parent_file', 0) + 1
            elif code and code in base_tab:
                parent = code
                rep['parent_code'] += 1
            else:
                if parents_index is None:
                    parents_index = parent_index(base_norm)
                parent, eq, total = infer_parent(tab[rid], base_norm, index=parents_index)
                rep['parent_inferred'] += 1
                rep['parent_equal_columns'] += max(eq, 0)
                rep['parent_columns'] += total
                if parent is None:
                    continue
            if complete and species == 'ability':
                row = dict(dict((c, '') for c in sorted(base_cru.get(parent) or {}) if RX_EFFECT_KEY.match(c)),
                           **row)
            elif complete:
                pc = base_cru.get(parent) or {}
                row = dict(dict((c, '') for c in sorted(pc) if _norm(ob._unquoted(pc[c])) != '' and cols.resolve(c)),
                           **row)
            mods = _mods_of(species, cols, meta, row, cru.get(rid), base_tab[parent], base_cru.get(parent), rep,
                            parent)
            objs.append((1, parent, rid, mods))
            rep['new'] += 1
        rep['mods'] += len(objs[-1][3])
    def _ids_ok(o):
        return _id_ok(o[1]) and (o[0] == 0 or _id_ok(o[2]))
    ruins = [o for o in objs if not _ids_ok(o)]
    if ruins:
        rep['skipped_ids'] = [o[1] if o[0] == 0 else o[2] for o in ruins][:20]
        rep['skipped'] = len(ruins)
        objs = [o for o in objs if _ids_ok(o)]
    out['objects'] = objs
    if objs:
        out['bytes'] = ob.write_objects_bytes(OBJECT_VERSION, objs, ob.uses_levels(cfg['map_path']))
    return out


def merge_new(data, name, objects):
    ob = _objetos()
    levels = ob.uses_levels(name)
    ver, had, _n = ob.read_objects_bytes(data, levels, name, True)
    new = dict((o[2].lower(), o) for o in objects if o[0] == 1)
    orphans = dict((o[1].lower(), o) for o in had if o[0] == 0 and o[1].lower() in new)
    seen = set(o[2].lower() for o in had if o[0] == 1) | set(o[1].lower() for o in had if o[0] == 0 and
                                                              o[1].lower() not in orphans)
    added = []
    for o in objects:
        if o[0] != 1 or o[2].lower() in seen:
            continue
        orphan = orphans.get(o[2].lower())
        if orphan is not None:
            mine = set((m[0], m[2]) for m in orphan[3])
            o = (1, o[1], o[2], [m for m in o[3] if (m[0], m[2]) not in mine] + list(orphan[3]))
        added.append(o)
    changed = dict((o[1].lower(), o) for o in objects if o[0] == 0)
    keep = []
    for o in had:
        if o[0] == 0 and o[1].lower() in orphans:
            continue
        slk = changed.pop(o[1].lower(), None) if o[0] == 0 else None
        if o[0] == 1 and o[2].lower() in new and new[o[2].lower()][1].lower() == o[1].lower():
            slk = new[o[2].lower()]
        if slk is not None:
            mine = set((m[0], m[2]) for m in o[3])
            o = (o[0], o[1], o[2], [m for m in slk[3] if (m[0], m[2]) not in mine] + list(o[3]))
        keep.append(o)
    originals = [o for o in objects if o[0] == 0 and o[1].lower() in changed]
    out = {'bytes': None, 'added': [o[2] for o in added], 'kept': len(had) - len(orphans), 'version': ver,
           'merged': [o[1] for o in orphans.values()], 'originals': len(originals)}
    if added and ver <= 2:
        out['bytes'] = ob.write_objects_bytes(ver, originals + keep + added, levels)
    return out


def _id_ok(s):
    return isinstance(s, str) and len(s) == 4 and all(0x20 <= ord(c) < 0x100 for c in s)


OTHER_TABLES = (
    ('upgrade', 'units\\upgradedata.slk', 'war3map.w3q'),
    ('buff', 'units\\abilitybuffdata.slk', 'war3map.w3h'),
    ('destructable', 'units\\destructabledata.slk', 'war3map.w3b'),
    ('doodad', 'doodads\\doodads.slk', 'war3map.w3d'),
)


def compare(objs, real_objects):
    mine = {(n if n.strip('\0') else o): (t, o, n, m) for t, o, n, m in objs}
    r = collections.Counter()
    for t, o, n, m in real_objects:
        key = n if n.strip('\0') else o
        r['objects_real'] += 1
        got = mine.get(key)
        if got is None:
            continue
        r['objects_found'] += 1
        if got[0] == t and got[1] == o:
            r['parent_same'] += 1
        mm = {(x[0], x[2]): x[4] for x in got[3]}
        for x in m:
            r['fields_real'] += 1
            v = mm.get((x[0], x[2]))
            if v is None:
                continue
            if v == x[4] or (isinstance(v, (int, float)) and isinstance(x[4], (int, float)) and abs(v - x[4]) < 1e-3):
                r['fields_same'] += 1
            else:
                r['fields_other_value'] += 1
    return dict(r)


def fix(path_in, path_out, progress=None, base=None, species=SPECIES, version=None):
    from doctor.fix import unprotect
    from doctor.fix import map_rewrite
    from doctor.models import model_check
    p = progress or (lambda *_a, **_k: None)
    rep = {'state': 'failed', 'lines': [], 'species': {}, 'written': []}

    def stop(state, why):
        rep['state'] = state
        rep['lines'] = [('bad' if state == 'failed' else 'warn', why)]
        rep['error' if state == 'failed' else 'reason'] = str(why).rstrip('.')
        return rep

    if os.path.abspath(path_in) == os.path.abspath(path_out):
        return stop('failed', 'The output must be a new file.')
    p('Reading the map')
    a, err = model_check._open(path_in)
    if a is None:
        return stop('failed', err)
    ob = _objetos()

    def read(n):
        try:
            return unprotect._read(a, n)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            return None

    todo = [
        s for s in species if not read(ob.OBJ_KINDS[s]['map_path']) and any(read(r) for r in ob.OBJ_KINDS[s]['slk'])
    ]
    partial = [s for s in species if s not in todo and read(ob.OBJ_KINDS[s]['map_path']) and
               any(read(r) for r in ob.OBJ_KINDS[s]['slk'])]
    outras = [(k, t) for k, t, f in OTHER_TABLES if read(t) and not read(f)]
    if not todo and not partial:
        if outras:
            return stop(
                'nothing_to_do',
                'The map has no unit, item or ability SLK table that lacks its object file. Its '
                '%s tables are not converted by this version: they stay in the SLK, which the game reads and the '
                'editor does not.' % ', '.join(k for k, _t in outras),
            )
        return stop('nothing_to_do', 'The map has no SLK tables that lack their object file.')
    p('Finding the file names')
    names = model_check._names(a)
    lower = {}
    for n in list(names) + [r for s in species for r in ob.OBJ_KINDS[s]['slk']]:
        k = n.replace('/', '\\').lower()
        if k not in lower and read(n) is not None:
            lower[k] = n
    game_line = None
    gv, why = game_of(path_in, version)
    leave = gv is not None
    complete = True
    if base is None:
        try:
            base = game_base(gv, read('war3map.w3i'))
        except Exception as e:
            return stop('refused', 'The game data of Warcraft III %s is needed to tell what the map changed, and it '
                        'cannot be read (%s).' % (gv or 'Reforged', str(e)[:80]))
        game_line = ('info', 'Measured against the tables of Warcraft III %s.' % why)
    files = []
    done = []
    rep['lines'].append(('title', 'Object files made from the SLK tables'))
    if game_line:
        rep['lines'].append(game_line)
    for s in todo:
        try:
            r = convert(read, names, s, base, progress=p, complete=complete)
        except Exception as e:
            rep['lines'].append(('bad', '%s: not converted (%s).' % (s, str(e)[:100])))
            continue
        rep['species'][s] = r['report']
        if r['bytes'] is None:
            rep['lines'].append(('info', '%s: the tables hold nothing the game does not already have.' % s))
            continue
        files.append((r['file'], r['bytes']))
        if leave and not r['report'].get('skipped'):
            done.append(s)
        x = r['report']
        rep['lines'].append(
            (
                'good',
                '%s: %s, %d new and %d changed objects, %d modifications (parents: %d from the code '
                'column, %d by the most equal fields).'
                % (s, r['file'], x['new'], x['originals'], x['mods'], x['parent_code'], x['parent_inferred']),
            )
        )
        if x.get('skipped'):
            rep['lines'].append(('warn', '%s: %d row(s) whose id is not a 4-character code were skipped (%s).' % (
                s, x['skipped'], ', '.join(repr(i) for i in x['skipped_ids'][:5]))))
        unm = [
            (c, n)
            for c, n in x['unmapped'].most_common()
            if not c.lower().endswith('id')
            and c.lower() not in ('alias', 'code', 'comment', 'comments', 'sort', 'version')
        ]
        if unm:
            rep['lines'].append(('info', '%s: %d columns have no field code in the game\'s metadata, skipped (%s).' % (
                s, len(unm), ', '.join(c for c, _n in unm[:5]))))
    for s in partial:
        fname = ob.OBJ_KINDS[s]['map_path']
        try:
            _v, had, _p = ob.read_objects_bytes(read(fname), ob.uses_levels(fname), fname, True)
            file_parents = dict((o[2].lower(), o[1]) for o in had if o[0] == 1)
            r = convert(read, names, s, base, progress=p, complete=complete, parents=file_parents)
            m = merge_new(read(fname), fname, r['objects'])
            other_parent = any(o[0] == 1 and o[2].lower() in file_parents and
                               o[1].lower() != file_parents[o[2].lower()].lower() for o in r['objects'])
        except Exception as e:
            rep['lines'].append(('bad', '%s: the new objects only the SLK tables hold were not added to %s (%s).' % (
                s, fname, str(e)[:100])))
            continue
        if not m['added']:
            continue
        rep['species'][s] = dict(r['report'], kept=m['kept'], added=len(m['added']))
        if m['bytes'] is None:
            rep['lines'].append(
                (
                    'warn',
                    '%s: %s is in the Reforged format (version %d) and lacks %d new objects of the '
                    'SLK tables, which were not added.' % (s, fname, m['version'], len(m['added'])),
                )
            )
            continue
        files.append((fname, m['bytes']))
        if leave and not r['report'].get('skipped'):
            done.append(s)
            if other_parent:
                rep['lines'].append(('warn', '%s: some objects of %s have a parent the game tables lack; they keep '
                                             'their own fields, without the ones only the SLK tables gave them.'
                                             % (s, fname)))
        rep['lines'].append(
            (
                'good',
                '%s: %s kept as the map has it (%d objects), plus %d new objects only the SLK '
                'tables held (%s).'
                % (
                    s,
                    fname,
                    m['kept'],
                    len(m['added']),
                    ', '.join(m['added'][:6]) + ('...' if len(m['added']) > 6 else ''),
                ),
            )
        )
        if m.get('originals'):
            rep['lines'].append(('good', '%s: %d game objects the SLK tables change went into %s too.' % (
                s, m['originals'], fname)))
        if m['merged']:
            rep['lines'].append(('good', '%s: %d of them were in %s as changes to a game object that does not exist '
                                         '(the levels the SLK table has no column for: the editor showed them as '
                                         '"Unknown"); they are new objects now, with those changes (%s).' % (
                                             s, len(m['merged']), fname, ', '.join(m['merged'][:6]) +
                                             ('...' if len(m['merged']) > 6 else ''))))
    if outras:
        rep['lines'].append(
            (
                'warn',
                'The %s tables of the map are not converted by this version (units, items and '
                'abilities only): their objects stay in the SLK, which the game reads and the editor '
                'does not.' % ', '.join(k for k, _t in outras),
            )
        )
    if not files:
        rep['state'] = 'failed' if any(k == 'bad' for k, _t in rep['lines']) else 'nothing_to_do'
        if rep['state'] == 'failed':
            rep['error'] = '; '.join(t.rstrip('.') for k, t in rep['lines'] if k == 'bad')
        return rep
    remove = [n for s in done for n in (lower.get(r) for r in ob.OBJ_KINDS[s]['slk']) if n]
    try:
        w = map_rewrite.write(path_in, path_out, files, p, remove=remove)
    except Exception as e:
        return stop('failed', 'The map could not be written (%s).' % unprotect._error(e))
    rep.update(state='done', file=path_out, same_files=w['same_files'], written=[n for n, _b in files], removed=remove)
    if remove:
        rep['lines'].append(('good', 'The %d SLK tables these objects came from left the map (%s): the game reads them '
                                     'as its own objects and then the object files on top, which made each new object '
                                     'twice and crashed the game at load.' % (len(remove), ', '.join(remove))))
    rep['lines'].append(
        (
            'warn',
            'The parent of a unit or an item is a guess (the SLK does not keep it): the objects are '
            'what the tables hold, but the "based on" unit in the editor may not be the one the author used.',
        )
    )
    return rep
