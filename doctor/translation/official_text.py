# The game's own Chinese unit, ability, item and upgrade texts take Blizzard's official English before the machine translation.
import gzip
import json
import os


HERE = os.path.dirname(os.path.abspath(__file__))

NAME = 'official_text.json.gz'
FORMAT = 'official-text 1'
_TABLE = {}


def _table_path():
    try:
        from doctor.data import wc3_versions
        roots = wc3_versions._ref_roots()
    except Exception:
        roots = [os.path.normpath(os.path.join(HERE, '..', 'ref'))]
    for root in roots:
        p = os.path.join(root, NAME)
        if os.path.isfile(p):
            return p
    return None


def table():
    if 't' not in _TABLE:
        data = {}
        p = _table_path()
        if p:
            try:
                with open(p, 'rb') as f:
                    doc = json.loads(gzip.decompress(f.read()).decode('utf-8'))
            except (OSError, ValueError, EOFError):
                doc = {}
            if doc.get('format') == FORMAT:
                for row in doc.get('pairs') or []:
                    if isinstance(row, list) and len(row) == 4 and all(isinstance(x, str) for x in row):
                        data.setdefault((row[0], row[1]), {})[row[2]] = row[3]
        _TABLE['t'] = data
    return _TABLE['t']


def _bare(v):
    v = v.strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] == '"' else v


def lookup(entry):
    ident = entry.get('id') or ''
    if entry.get('source') != 'profile' or entry.get('_misc') or not ident.startswith('txt:'):
        return None
    parts = ident[4:].rsplit(':', 2)
    if len(parts) != 3 or not parts[0].lower().endswith('strings.txt'):
        return None
    pairs = table().get((parts[1].lower(), parts[2].lower()))
    if not pairs:
        return None
    return pairs.get(_bare(entry.get('text') or ''))


def match(entries):
    out = {}
    for e in entries:
        t = lookup(e)
        if t:
            out[e['id']] = t
    return out
