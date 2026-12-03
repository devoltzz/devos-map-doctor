# The comment Devo's Map Doctor writes at the top of the script of every map it saves: which action made it and where the free program is.
import contextlib
import io
import os
import re



URL = 'https://github.com/devoltzz/devos-map-doctor'
PRODUCT = "Devo's Map Doctor"
VERBS = ('Fixed', 'Ported', 'Translated', 'Prepared', 'Saved')
BOM = b'\xef\xbb\xbf'
SCRIPTS = (('war3map.j', False), ('scripts\\war3map.j', False), ('war3map.lua', True))
COMPILED = ('kkmap.jc', 'kkmap.jc1')
RX = re.compile(rb"^[ \t]*(?://|--)[ \t]*[A-Z][a-z]+ with Devo's Map Doctor [^\r\n]*\(free: "
                rb"https://github\.com/devoltzz/devos-map-doctor\)[ \t]*(?:\r\n|\n|\r(?!\n)|\Z)", re.M)
RX_TEXT = re.compile(RX.pattern.decode('ascii'), re.M)
WCT = 'war3map.wct'


def text(verb, version):
    verb = verb if verb in VERBS else 'Saved'
    version = re.sub(r'[^\w.+-]', '', str(version or '')).strip()
    return '%s with %s%s (free: %s)' % (verb, PRODUCT, ' ' + version if version else '', URL)


def line(verb, version, lua=False):
    return (('-- ' if lua else '// ') + text(verb, version)).encode('ascii')


def strip(data):
    bom = BOM if data.startswith(BOM) else b''
    return bom + RX.sub(b'', data[len(bom):])


def count(data):
    data = data or b''
    return len(RX.findall(data[len(BOM):] if data.startswith(BOM) else data))


def apply(data, verb, version, lua=False):
    bom = BOM if data.startswith(BOM) else b''
    body = strip(data[len(bom):])
    nl = b'\r\n' if b'\r\n' in body[:65536] else b'\n'
    return bom + line(verb, version, lua) + nl + body


@contextlib.contextmanager
def _quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def _nothing(*_a, **_k):
    return None


def _find(a, name):
    try:
        with _quiet():
            return a.find(name)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return None


def _read(a, name):
    try:
        with _quiet():
            r = a.find_locale(name) if a.find(name) else None
            return a.read(name, bi=r[1]) if r else None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return None


def _open(path):
    from doctor.mpq import mpqread
    try:
        with _quiet():
            return mpqread.Archive(path)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return None


def plain(data):
    if not data or not data.strip():
        return 'no_script'
    if data[:4] == b'\x1bLua' or b'\x00' in data[:1 << 20]:
        return 'not_text'
    if b'GENERATED WITH KKWE' in data[:1024]:
        return 'compiled'
    return None


def clean_wct(data):
    if not data or PRODUCT.encode('ascii') not in data:
        return None
    try:
        from doctor.triggers import wtg
        ct = wtg.read_wct(data)
        if wtg.write_wct(ct) != data:
            return None
        changed = False
        if ct.header and RX_TEXT.search(ct.header):
            ct.header = RX_TEXT.sub('', ct.header)
            changed = True
        for i, t in enumerate(ct.texts):
            if t and RX_TEXT.search(t):
                ct.texts[i] = RX_TEXT.sub('', t)
                changed = True
        return wtg.write_wct(ct) if changed else None
    except Exception:
        return None


def mark_map(path, verb, version):
    out = {'state': 'skipped', 'why': None, 'scripts': [], 'text': text(verb, version)}
    if os.path.splitext(path)[1].lower() == '.w3n':
        out['why'] = 'campaign'
        return out
    a = _open(path)
    if a is None:
        out['why'] = 'unreadable'
        return out
    if _find(a, 'war3campaign.w3f') and not _find(a, 'war3map.w3i'):
        out['why'] = 'campaign'
        return out
    if any(_find(a, n) for n in COMPILED):
        out['why'] = 'compiled'
        return out
    repl, why = [], None
    for name, lua in SCRIPTS:
        data = _read(a, name)
        if data is None:
            continue
        no = plain(data)
        if no is None and not lua and b'war3map.bin' in data and _find(a, 'war3map.bin'):
            no = 'compiled'
        if no is not None:
            why = why or no
            continue
        new = apply(data, verb, version, lua)
        out['scripts'].append(name)
        if new != data:
            repl.append((name, new))
    if out['scripts']:
        wct = clean_wct(_read(a, WCT))
        if wct is not None:
            repl.append((WCT, wct))
    del a
    if not out['scripts']:
        out['why'] = why or 'no_script'
        return out
    if repl:
        from doctor.mpq import mpqadd
        if mpqadd.format(path) != 0:
            out['why'] = 'format'
            out['scripts'] = []
            return out
        with _quiet():
            mpqadd.add_files(path, repl, (), False, False, False, _nothing)
    out['state'] = 'marked'
    return out

