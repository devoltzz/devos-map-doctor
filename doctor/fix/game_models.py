# What the models of the game name and whether a click can hit them, from a list that comes with the Doctor.
import gzip
import json
import os


HERE = os.path.dirname(os.path.abspath(__file__))

NAME = 'game_models.json.gz'
KEY_BYTES = 8
_TABLE = {}


def _load():
    if 't' not in _TABLE:
        _TABLE['t'] = ([], {})
        try:
            from doctor.data import wc3_versions
            roots = wc3_versions._ref_roots()
        except Exception:
            roots = [os.path.normpath(os.path.join(HERE, '..', 'ref'))]
        for root in roots:
            p = os.path.join(root, NAME)
            if os.path.isfile(p):
                try:
                    with gzip.open(p, 'rb') as f:
                        data = json.loads(f.read().decode('utf-8'))
                    _TABLE['t'] = (data['paths'], data['models'])
                except (OSError, EOFError, ValueError, KeyError):
                    pass
                break
    return _TABLE['t']


def content_key(casc, key):
    try:
        entry = casc.file_set.get(key)
        if entry is None or getattr(casc, 'is_pack', None) or len(entry[1]) != 1:
            return None
        return bytes(entry[1][0][2][:KEY_BYTES]).hex()
    except (AttributeError, IndexError, TypeError):
        return None


def _row(casc, key):
    ck = content_key(casc, key)
    return _load()[1].get(ck) if ck else None


def refs(casc, key):
    row = _row(casc, key)
    if row is None:
        return None
    paths = _load()[0]
    return [paths[i] for i in row[1:]]


def pick(casc, key):
    row = _row(casc, key)
    return None if row is None or row[0] is None else bool(row[0])


def _measure(data, key):
    from doctor.fix import item_pick
    from doctor.fix import gfx_modes
    try:
        area = int(item_pick.pick_area(data)['pick'])
    except Exception:
        area = None
    return area, gfx_modes._model_refs(data, {}, key)


def check(n=200, casc=None):
    from doctor.data import casc_wc3
    c = casc or casc_wc3.CascWC3()
    keys = sorted(k for k in c.file_set if k.endswith(('.mdx', '.mdl')))
    keys = keys[::max(1, len(keys) // n)]
    compared, absent, bad = 0, 0, []
    for k, data in c.le_many(keys):
        if data is None:
            continue
        if refs(c, k) is None:
            absent += 1
            continue
        area, names = _measure(data, k)
        compared += 1
        if names != refs(c, k) or (None if area is None else bool(area)) != pick(c, k):
            bad.append(k)
    return compared, absent, bad
