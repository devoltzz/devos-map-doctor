# Finds the abilities of one unit type that share an order string (Channel, Spell Book, Neutral Spell), so one order can cast the other.


BASES = {'ANcl': ('Ncl6', 'F', 'channel'), 'Aspb': ('spb5', 'E', 'spellbook'), 'AAns': ('Ans5', 'E', 'neutralspell')}
SPELLBOOK = 'Aspb'


def _txt(v):
    if isinstance(v, (bytes, bytearray)):
        v = bytes(v).decode('latin-1')
    return str(v).strip('\0').strip().strip('"').strip()


def _ids(v):
    return [x.strip() for x in _txt(v).split(',') if len(x.strip()) == 4]


def _abilities(w3a, ability_slk):
    out = {}
    if ability_slk:
        from doctor.data import slk
        for ident, f in slk.parse_slk_bytes(ability_slk)[1].items():
            low = dict((str(k).lower(), v) for k, v in f.items())
            base = _txt(low.get('code') or ident)
            out[ident] = {'base': base, 'raw': low}
    if w3a:
        from doctor.data import objbin
        _v, tabs, _p = objbin.read_data(w3a, True)
        for ti, objs in enumerate(tabs):
            for old, new, mods in objs:
                ident = new if (ti and new.strip('\0')) else old
                rec = out.setdefault(ident, {'base': old, 'raw': {}})
                rec['base'] = old if ti else rec.get('base') or old
                rec['mods'] = mods
    known = {}
    for ident, rec in out.items():
        base = rec['base']
        seen = set()
        while base not in BASES and base in out and base not in seen and out[base]['base'] != base:
            seen.add(base)
            base = out[base]['base']
        if base not in BASES:
            continue
        field, col, default = BASES[base]
        order, book = None, None
        for mid, vt, lvl, _dp, val in rec.get('mods') or ():
            if mid == field and vt == 3 and lvl <= 1:
                order = _txt(val).lower()
            elif base == SPELLBOOK and mid == 'spb1' and vt == 3 and lvl <= 1:
                book = _ids(val)
        raw = rec['raw']
        if order is None and _txt(raw.get('data%s1' % col.lower(), '-')) not in ('-', '_'):
            order = _txt(raw['data%s1' % col.lower()]).lower()
        if book is None and base == SPELLBOOK:
            book = _ids(raw.get('dataa1') or '')
        order = default if order is None else order
        orders = set([order]) - {''}
        known[ident] = {'base': base, 'orders': orders, 'book': book or []}
    return known


def _unit_lists(w3u, unit_slk):
    out = {}
    if unit_slk:
        from doctor.data import slk
        for ident, f in slk.parse_slk_bytes(unit_slk)[1].items():
            low = dict((str(k).lower(), v) for k, v in f.items())
            got = {'uabi': _ids(low.get('abillist') or ''), 'uhab': _ids(low.get('heroabillist') or '')}
            if got['uabi'] or got['uhab']:
                out[ident] = got
    if w3u:
        from doctor.data import objbin
        _v, tabs, _p = objbin.read_data(w3u, False)
        for ti, objs in enumerate(tabs):
            for old, new, mods in objs:
                ident = new if (ti and new.strip('\0')) else old
                for mid, vt, _l, _d, val in mods:
                    if mid in ('uabi', 'uhab') and vt == 3:
                        out.setdefault(ident, {})[mid] = _ids(val)
    return dict((k, v.get('uabi', []) + v.get('uhab', [])) for k, v in out.items())


def scan_bytes(w3a, w3u, ability_slk=None, unit_slk=None):
    known = _abilities(w3a, ability_slk)
    res = {'units': [], 'unit_count': 0, 'collisions': 0, 'merged_books': 0, 'checked': len(known)}
    if not known:
        return res
    for unit, ids in sorted(_unit_lists(w3u, unit_slk).items()):
        have = []
        for x in ids:
            if x not in have:
                have.append(x)
            for y in (known.get(x) or {}).get('book') or ():
                if y not in have:
                    have.append(y)
        by_order = {}
        for x in have:
            for o in (known.get(x) or {}).get('orders') or ():
                by_order.setdefault(o, []).append(x)
        hit = False
        for order, abil in sorted(by_order.items()):
            if len(abil) > 1 and all(known[x]['base'] == SPELLBOOK for x in abil):
                res['merged_books'] += 1
            elif len(abil) > 1:
                res['units'].append({'unit': unit, 'order': order, 'abilities': abil})
                res['collisions'] += 1
                hit = True
        res['unit_count'] += hit
    return res


def scan(path):
    from doctor.fix import unprotect
    from doctor.mpq import map_context
    try:
        a = map_context.opens(path)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return {'units': [], 'unit_count': 0, 'collisions': 0, 'merged_books': 0, 'checked': 0,
                'error': 'The map does not open (%s).' % unprotect._error(e)}
    files = [unprotect._read(a, n) for n in ('war3map.w3a', 'war3map.w3u', 'Units\\AbilityData.slk',
                                             'Units\\UnitAbilities.slk')]
    return scan_bytes(*files)
