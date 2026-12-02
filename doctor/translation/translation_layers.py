# One map for two languages: the translation as the default text and the map's own text in the layer of its language, read back.
import collections
import os
import re
import shutil
import tempfile

from doctor.data import map_formats
from doctor.translation import multi_language
from doctor.data import w3i
from doctor.translation import wts


OBJECT_FILES = tuple(multi_language.BINARY_FILES) + tuple(
    'war3mapSkin' + n[len('war3map') :] for n in multi_language.BINARY_FILES
)
TEXT_EXTENSIONS = ('.txt', '.fdf')
W3I_FIELDS = ('name', 'author', 'description', 'players_recommended', 'loading_title', 'loading_subtitle',
              'loading_text', 'prologue_title', 'prologue_subtitle', 'prologue_text')
KEPT_FIELDS = ('upro',)
RX_REF = re.compile(rb'TRIGSTR_0*(\d+)')
RX_ONE = re.compile(r'TRIGSTR_0*(\d+)$')
SCRIPTS = (('jaJP', re.compile('[぀-ヿ]')),
           ('koKR', re.compile('[가-힣ᄀ-ᇿ㄰-㆏]')),
           ('zhCN', re.compile('[一-鿿]')),
           ('ruRU', re.compile('[Ѐ-ӿ]')),
           ('thTH', re.compile('[฀-๿]')))


class LayerError(Exception):
    pass


def locale_of(texts):
    count = collections.Counter()
    for t in texts:
        for loc, rx in SCRIPTS:
            if rx.search(t):
                count[loc] += 1
                break
    if not count:
        return []
    best = count.most_common(1)[0][0]
    return ['zhCN', 'zhTW'] if best == 'zhCN' else [best]


def layer_name(locale, name):
    if name.lower() == 'war3map.wts':
        return wts.layer_path(locale)
    return multi_language.layer_txt_path(locale, name)


def _local(folder, name):
    return os.path.join(folder, *name.replace('/', '\\').split('\\'))


def _put(folder, name, data):
    p = _local(folder, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)


def _get(folder, name):
    p = _local(folder, name)
    if not os.path.isfile(p):
        return None
    with open(p, 'rb') as f:
        return f.read()


def _decode(b):
    return b.decode('utf-8', 'surrogateescape')


def _encode(s):
    return s.encode('utf-8', 'surrogateescape')


def is_object(name):
    return name.lower() in [n.lower() for n in OBJECT_FILES]


def is_text(name):
    return name.lower().endswith(TEXT_EXTENSIONS)


def is_jass(name):
    return name.lower().replace('/', '\\') in ('war3map.j', 'scripts\\war3map.j')


def build(read_in, single, script_file, locales, kept=(), kept_files=None):
    if not locales:
        raise LayerError('the original language is unknown')
    for loc in locales:
        if loc not in map_formats.LOCALES:
            raise LayerError('the game has no %r language' % loc)
        if read_in(wts.layer_path(loc)) is not None:
            raise LayerError('the map already has a %s language layer' % loc)
    locale = locales[0]
    kept = set(kept)
    kept_files = kept_files or {}
    files = dict(single)
    info = {'locales': list(locales), 'objects': 0, 'w3i': 0, 'script': 0, 'text_files': 0}
    work = tempfile.mkdtemp(prefix='devos_layers_')
    try:
        d_orig, d_single, d_out = (os.path.join(work, x) for x in ('orig', 'single', 'out'))
        for x in (d_orig, d_single, d_out):
            os.makedirs(x)
        b_orig = read_in('war3map.wts')
        t_orig = wts.read_data(b_orig) if b_orig else {}
        t_single = wts.read_data(single['war3map.wts']) if 'war3map.wts' in single else dict(t_orig)
        root = dict(t_single)
        layer = dict((n, t_single[n] if t_single.get(n) in kept else t_orig.get(n, t_single[n])) for n in t_single)
        _put(d_out, 'war3map.wts', wts.write_wts(root))
        _put(d_out, wts.layer_path(locale), wts.write_wts(layer))
        objects = [n for n in sorted(single) if is_object(n)]
        for n in objects:
            o = read_in(n)
            if o is None:
                continue
            _put(d_orig, os.path.basename(n), o)
            _put(d_single, os.path.basename(n), single[n])
        if objects:
            multi_language.objects_in_layers(d_orig, d_single, d_out, locale, None, 1,
                                             [os.path.basename(n) for n in objects], True, kept, KEPT_FIELDS)
            new = set(wts.read_data(_get(d_out, 'war3map.wts'))) - set(t_single)
            for n in objects:
                b = _get(d_out, os.path.basename(n))
                if b is not None:
                    files[n] = b
                    info['objects'] += sum(1 for v in _fields(b, n).values()
                                           if RX_ONE.match(v) and int(RX_ONE.match(v).group(1)) in new)
        if 'war3map.w3i' in single and read_in('war3map.w3i') is not None:
            root = wts.read_data(_get(d_out, 'war3map.wts'))
            layer = wts.read_data(_get(d_out, wts.layer_path(locale)))
            m_o, m_t = w3i.parse(read_in('war3map.w3i')), w3i.parse(single['war3map.w3i'])
            nxt = max([0] + list(root) + list(layer)) + 1
            for k in W3I_FIELDS:
                vo, vt = m_o.get(k), m_t.get(k)
                if not isinstance(vt, bytes) or vt == vo or RX_ONE.match(_decode(vt)) or _decode(vt) in kept:
                    continue
                root[nxt], layer[nxt] = _decode(vt), _decode(vo or b'')
                m_t[k] = ('TRIGSTR_%d' % nxt).encode('ascii')
                nxt += 1
                info['w3i'] += 1
            if info['w3i']:
                files['war3map.w3i'] = w3i.write(m_t)
                _put(d_out, 'war3map.wts', wts.write_wts(root))
                _put(d_out, wts.layer_path(locale), wts.write_wts(layer))
        if script_file and script_file in single and is_jass(script_file) and read_in(script_file) is not None:
            final = _decode(single[script_file])
            protect = set(k for k in kept if '"' not in k and '\\' not in k)
            text, r = multi_language.script_in_layers(_decode(read_in(script_file)), final, final, d_out, locale,
                                                      protect, (), (), True)
            files[script_file] = _encode(text)
            info['script'] = len(multi_language.RX_GLS.findall(text)) - len(multi_language.RX_GLS.findall(final))
        for n in sorted(single):
            if is_text(n):
                o = kept_files.get(n, read_in(n))
                if o is not None and o != single[n]:
                    for loc in locales:
                        files[layer_name(loc, n)] = o
                    info['text_files'] += 1
        root_b, layer_b = _get(d_out, 'war3map.wts'), _get(d_out, wts.layer_path(locale))
        if b_orig is not None or len(wts.read_data(root_b)) or 'war3map.wts' in single:
            files['war3map.wts'] = root_b
            for loc in locales:
                files[wts.layer_path(loc)] = layer_b
        info['ids'] = len(set(wts.read_data(root_b)) - set(t_single))
        d_check = os.path.join(work, 'check')
        for n, b in files.items():
            _put(d_check, 'war3map.j' if n == script_file else n, b)
        problems = multi_language.verify(d_check, False)
        if problems:
            raise LayerError('; '.join(problems[:3]))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return files, info


def _resolve(value, table, new):
    m = RX_ONE.match(value)
    if m and int(m.group(1)) in new:
        return table.get(int(m.group(1)))
    return value


def _fields(data, name):
    from doctor.data import objects
    out = {}
    for t, a, b, mods in objects.read_objects_bytes(data, objects.uses_levels(name))[1]:
        seen = collections.Counter()
        for m in mods:
            k = (m[0], m[2])
            if m[1] == 3 and isinstance(m[4], bytes):
                out[(t, a, b, k, seen[k])] = _decode(m[4])
            seen[k] += 1
    return out


def _literals(text):
    return [m.group(0)[1:-1] for m in multi_language.RX_TOKEN_J.finditer(text) if m.group(0)[0] == '"']


def _rest(text):
    return ''.join('""' if g[0] == '"' else ('\n' if g[0] in '\r\n' else g.replace(' ', ''))
                   for g in (m.group(0) for m in multi_language.RX_TOKEN_J.finditer(text)))


def _mixed(layer, orig, translated):
    a, b, c = (x.splitlines(True) for x in (layer, orig, translated))
    return len(a) == len(b) == len(c) and all(x in (y, z) for x, y, z in zip(a, b, c))


def verify(read_out, single, read_in, script_file, locales, kept_files=None):
    problems, counts = [], collections.Counter()
    kept_files = kept_files or {}
    b_root = read_out('war3map.wts')
    root = wts.read_data(b_root) if b_root else {}
    layers = {}
    for loc in locales:
        b = read_out(wts.layer_path(loc))
        if b_root is not None and b is None:
            problems.append('no %s string table' % loc)
        layers[loc] = wts.read_data(b) if b else {}
    b_orig = read_in('war3map.wts')
    t_orig = wts.read_data(b_orig) if b_orig else {}
    t_single = wts.read_data(single['war3map.wts']) if 'war3map.wts' in single else dict(t_orig)
    new = set(root) - set(t_single)
    names = set(single) | set(layer_name(loc, n) for loc in locales for n in single if is_text(n))
    refs = set()
    for n in names:
        b = read_out(n)
        if b is not None and not n.lower().endswith('.wts'):
            refs.update(int(x) for x in RX_REF.findall(b))
    for where, table in [('the root', root)] + [('the %s layer' % l, t) for l, t in sorted(layers.items())]:
        lost = sorted(x for x in refs if x not in table)
        if lost and (where == 'the root' or b_root is not None):
            problems.append('TRIGSTR not in %s: %s' % (where, lost[:5]))

    def judge(what, through_root, through_layers, translated, original):
        if through_root != translated:
            problems.append('%s: %r through the root, the translation is %r' % (what, (through_root or '')[:40],
                                                                               (translated or '')[:40]))
            return
        if translated == original:
            if any(v != translated for v in through_layers):
                problems.append('%s: an untranslated text changed in a layer' % what)
            return
        counts['same'] += 1
        for v in through_layers:
            if v == original and original != translated:
                counts['original'] += 1
            elif v == translated:
                counts['kept'] += 1
            else:
                problems.append('%s: %r through the layer, the original is %r' % (what, (v or '')[:40],
                                                                                  (original or '')[:40]))
    for n, t in t_single.items():
        judge('STRING %d' % n, root.get(n), [l.get(n) for l in layers.values()], t, t_orig.get(n, t))
    for name in sorted(single):
        out = read_out(name)
        if out is None:
            problems.append('%s missing' % name)
            continue
        orig = read_in(name)
        if is_object(name) and orig is not None:
            f_out, f_single, f_orig = _fields(out, name), _fields(single[name], name), _fields(orig, name)
            if set(f_out) != set(f_single):
                problems.append('%s: the fields differ from the one-language output' % name)
                continue
            for k, v in f_out.items():
                judge('%s %s' % (name, k[1] or k[2]), _resolve(v, root, new),
                      [_resolve(v, l, new) for l in layers.values()], f_single[k], f_orig.get(k, f_single[k]))
        elif name.lower() == 'war3map.w3i' and orig is not None:
            m_out, m_single, m_orig = w3i.parse(out), w3i.parse(single[name]), w3i.parse(orig)
            for k in W3I_FIELDS:
                if isinstance(m_single.get(k), bytes):
                    v = _decode(m_out[k])
                    judge('w3i %s' % k, _resolve(v, root, new), [_resolve(v, l, new) for l in layers.values()],
                          _decode(m_single[k]), _decode(m_orig.get(k) or b''))
            for part in ('players', 'forces'):
                if [x.get('name') for x in m_out[part]] != [x.get('name') for x in m_single[part]]:
                    problems.append('w3i: the %s names differ from the one-language output' % part)
        elif name == script_file and is_jass(name) and orig is not None:
            t_out = multi_language.RX_GLS.sub(r'\1', _decode(out))
            t_single, t_orig2 = _decode(single[name]), _decode(orig)
            if _rest(t_out) != _rest(t_single):
                problems.append('%s: the code outside the texts differs from the one-language output' % name)
                continue
            l_out, l_single, l_orig = _literals(t_out), _literals(t_single), _literals(t_orig2)
            if not len(l_out) == len(l_single) == len(l_orig):
                problems.append('%s: %d texts, the one-language output has %d' % (name, len(l_out), len(l_single)))
                continue
            for i, (v, s, o) in enumerate(zip(l_out, l_single, l_orig)):
                if v == s and not RX_ONE.match(v):
                    judge('%s literal %d' % (name, i), s, [s] * len(layers), s, o)
                    continue
                d = multi_language.unescape
                judge('%s literal %d' % (name, i), _resolve(v, root, new),
                      [_resolve(v, l, new) for l in layers.values()], d(s), d(o))
        elif is_text(name):
            if out != single[name]:
                problems.append('%s differs from the one-language output' % name)
                continue
            counts['same'] += 1
            for loc in locales:
                b = read_out(layer_name(loc, name))
                want = kept_files.get(name, orig)
                if b is not None and name not in kept_files and orig is not None and _mixed(b, orig, single[name]):
                    want = b
                if b is None and want == single[name]:
                    counts['kept'] += 1
                elif b is not None and b == want:
                    counts['original' if want != single[name] else 'kept'] += 1
                else:
                    problems.append('%s: the %s layer is not the original file' % (name, loc))
        elif name.lower() != 'war3map.wts' and out != single[name]:
            problems.append('%s differs from the one-language output' % name)
    return problems, dict(counts)
