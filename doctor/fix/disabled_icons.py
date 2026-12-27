# Makes the disabled art (DISBTN) of the imported icons, which the game draws green without it.
import os
import shutil
import struct

from doctor.app import job_progress
from doctor.fix import unprotect
from doctor.mpq import import_lint


DISABLED_FOLDER = 'ReplaceableTextures\\CommandButtonsDisabled\\'
OBJECT_FIELDS = {'w3u': (b'uico',), 'w3t': (b'iico',), 'w3a': (b'aart', b'arar', b'auar'), 'w3q': (b'gar1',)}
LEVELLED = ('w3a', 'w3d', 'w3q')
OBJECT_FILES = tuple('%s.%s' % (base, ext) for base in ('war3map', 'war3mapSkin') for ext in OBJECT_FIELDS)
TXT_KEYS = ('art', 'researchart', 'unart')
IMAGE_EXTS = ('.blp', '.dds', '.tga', '.png', '.jpg', '.jpeg')
DARKEN, GREY = 0.50, 0.70
QUALITY = 100


def _nothing(*_a, **_k):
    pass


def _field_strings(data, levelled, fields):
    try:
        from doctor.fix import checks_native
        nat = checks_native.load_data()
        if nat is not None:
            r = nat.object_icon(data, levelled, fields)
            if r is not checks_native.NO and r is not None:
                return r
    except Exception:
        pass
    return ((ident, field, value) for ident, field, value in object_strings(data, levelled) if field in fields)


def object_strings(data, levelled):
    ver = struct.unpack_from('<I', data, 0)[0]
    if ver not in (1, 2, 3):
        raise ValueError('object file version %d' % ver)
    p = 4
    for _table in range(2):
        n = struct.unpack_from('<I', data, p)[0]
        p += 4
        for _ in range(n):
            old, new = data[p:p + 4].decode('latin-1'), data[p + 4:p + 8].decode('latin-1')
            ident = new if new.strip('\0') else old
            p += 8
            sets = 1
            if ver >= 3:
                sets = struct.unpack_from('<I', data, p)[0]
                p += 4
            for _s in range(sets):
                if ver >= 3:
                    p += 4
                nm = struct.unpack_from('<I', data, p)[0]
                p += 4
                for _m in range(nm):
                    field = data[p:p + 4]
                    vt = struct.unpack_from('<I', data, p + 4)[0]
                    p += 16 if levelled else 8
                    if vt == 3:
                        end = data.index(b'\0', p)
                        yield ident, field, data[p:end]
                        p = end + 1
                    elif vt in (0, 1, 2):
                        p += 4
                    else:
                        raise ValueError('value type %d in field %r of %r' % (vt, field, ident))
                    p += 4
    if p > len(data) or data[p:].strip(b'\0'):
        raise ValueError('the file does not close (%d of %d bytes)' % (p, len(data)))


def txt_strings(data):
    section = ''
    for line in data.decode('utf-8', 'surrogateescape').splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1]
        elif '=' in line and not line.startswith('//'):
            key, value = line.split('=', 1)
            if key.strip().lower() in TXT_KEYS:
                yield section, key.strip(), value.strip()


def _paths(value):
    if isinstance(value, bytes):
        value = value.decode('utf-8', 'surrogateescape')
    out = []
    for part in value.split(','):
        part = part.strip().strip('"').strip().replace('/', '\\')
        if not part or part.upper().startswith('TRIGSTR_'):
            continue
        if not os.path.splitext(part)[1]:
            part += '.blp'
        out.append(part)
    return out


def disabled_path(icon):
    return DISABLED_FOLDER + 'DIS' + icon.replace('/', '\\').rsplit('\\', 1)[-1]


_ERRO_ICONES = object()


def _linhas_icones(a, name):
    from doctor.mpq import map_context

    def calcula():
        data = unprotect._read(a, name)
        if not data:
            return None
        ext = name.rsplit('.', 1)[1]
        try:
            return tuple(_field_strings(data, ext in LEVELLED, OBJECT_FIELDS[ext]))
        except (ValueError, struct.error):
            return _ERRO_ICONES
    return map_context.memo(a, ('disabled_icons.rows', name), calcula)


def icons(a, names):
    out = {}

    def add(value, where):
        for icon in _paths(value):
            out.setdefault(icon, []).append(where)

    for name in OBJECT_FILES:
        linhas = _linhas_icones(a, name)
        if linhas is None:
            continue
        if linhas is _ERRO_ICONES:
            data = unprotect._read(a, name)
            if not data:
                continue
            ext = name.rsplit('.', 1)[1]
            try:
                for ident, field, value in _field_strings(data, ext in LEVELLED, OBJECT_FIELDS[ext]):
                    add(value, '%s %s %s' % (name, ident, field.decode('latin-1')))
            except (ValueError, struct.error):
                continue
            continue
        for ident, field, value in linhas:
            add(value, '%s %s %s' % (name, ident, field.decode('latin-1')))
    tables = sorted(n for n in names if n.lower().endswith('.txt') and
                    (n.lower().startswith('units\\') or n.lower() == 'war3mapskin.txt'))
    for name in tables:
        data = unprotect._read(a, name)
        if data:
            for section, key, value in txt_strings(data):
                add(value, '%s [%s] %s' % (name, section, key))
    return out


game_storage = import_lint.game_storage


def _in_game(casc, path):
    if casc is None:
        return False
    base = os.path.splitext(path)[0]
    for ext in ('.blp', '.dds'):
        try:
            if casc.resolve(base + ext) is not None:
                return True
        except Exception:
            pass
    return False


def _readable(data, name):
    from doctor.viewers import map_card
    if not data:
        return 'the file does not read'
    try:
        map_card.decode(data, name)
        return ''
    except Exception as e:
        return (str(e) or type(e).__name__)[:80]


def _plan(a, names, casc):
    cited = icons(a, names)
    counts = {'icons': 0, 'present': 0, 'game': 0}
    taken, missing, collisions, unreadable = {}, [], [], []
    for icon in sorted(cited, key=str.lower):
        if not icon.lower().endswith(IMAGE_EXTS) or not a.find(icon):
            continue
        counts['icons'] += 1
        dis = disabled_path(icon)
        if a.find(dis):
            counts['present'] += 1
            continue
        if _in_game(casc, dis):
            counts['game'] += 1
            continue
        key = dis.lower()
        if key in taken:
            collisions.append([icon, taken[key]])
            continue
        data = unprotect._read(a, icon)
        why = _readable(data, icon)
        if why:
            unreadable.append([icon, why])
            continue
        taken[key] = icon
        missing.append((icon, dis, cited[icon], data))
    return missing, counts, collisions, unreadable


LAYERS = ('war3.w3mod:', 'war3.w3mod:_hd.w3mod:', 'war3.w3mod:_de.w3mod:')
PLACEHOLDERS = ('', 'none', '.blp', '.mdl', '.mdx', '_', '.')


def _in_any_layer(casc, path):
    try:
        files = casc.file_set
    except AttributeError:
        return _in_game(casc, path)
    base = os.path.splitext(path.replace('/', '\\').lower())[0]
    return any((layer + base + ext) in files for layer in LAYERS for ext in ('.blp', '.dds'))


def missing_icons(path, casc=None):
    out = {'missing': [], 'checked': 0, 'game': False, 'error': None}
    from doctor.models import model_check
    a, err = model_check._open(path)
    if a is None:
        out['error'] = err
        return out
    casc = casc if casc is not None else game_storage()
    if casc is None:
        return out
    out['game'] = True
    values = {}
    for base in ('war3map', 'war3mapSkin'):
        for ext, fields in OBJECT_FIELDS.items():
            name = '%s.%s' % (base, ext)
            linhas = _linhas_icones(a, name)
            if linhas is None:
                continue
            seen = {}
            if linhas is _ERRO_ICONES:
                data = unprotect._read(a, name)
                if not data:
                    continue
                try:
                    for ident, field, value in _field_strings(data, ext in LEVELLED, fields):
                        seen.setdefault((ext, ident, field), []).append(
                            (value, '%s %s %s' % (name, ident, field.decode('latin-1'))))
                except (ValueError, struct.error):
                    continue
            else:
                for ident, field, value in linhas:
                    seen.setdefault((ext, ident, field), []).append(
                        (value, '%s %s %s' % (name, ident, field.decode('latin-1'))))
            values.update(seen)
    cited = {}
    for entries in values.values():
        for value, where in entries:
            for icon in _paths(value):
                stem, ext = os.path.splitext(icon)
                if ext.lower() not in IMAGE_EXTS or os.path.basename(stem).strip().lower() in PLACEHOLDERS:
                    continue
                cited.setdefault(icon, []).append(where)
    for icon in sorted(cited, key=str.lower):
        out['checked'] += 1
        stem = os.path.splitext(icon)[0]
        if a.find(icon) or any(a.find(stem + e) for e in ('.blp', '.dds', '.tga')) or _in_any_layer(casc, icon):
            continue
        out['missing'].append({'icon': icon, 'uses': cited[icon]})
    return out


def scan(path):
    out = {'missing': [], 'icons': 0, 'present': 0, 'game': 0, 'collisions': [], 'unreadable': [], 'error': None}
    from doctor.models import model_check
    a, err = model_check._open(path)
    if a is None:
        out['error'] = err
        return out
    missing, counts, collisions, unreadable = _plan(a, model_check._names(a), game_storage())
    out.update(counts)
    out['collisions'] = collisions
    out['unreadable'] = unreadable
    out['missing'] = [{'icon': i, 'disabled': d, 'uses': len(u)} for i, d, u, _b in missing]
    return out


def darken(im, factor, grey, side):
    from PIL import Image
    im = im.convert('RGBA')
    if im.size != (side, side):
        im = im.resize((side, side), Image.LANCZOS)
    r, g, b, a = im.split()
    grey_im = im.convert('L')
    table = [max(0, min(255, int(round(v * factor)))) for v in range(256)]

    def mix(c):
        return Image.blend(c, grey_im, grey).point(table)
    return Image.merge('RGBA', (mix(r), mix(g), mix(b), a))


def make_disabled(data, name=''):
    from doctor.models import blpwrite
    from doctor.viewers import map_card
    from PIL import Image
    w, h, rgba, _fmt = map_card.decode(data, name)
    im = Image.frombytes('RGBA', (w, h), rgba)
    side = w if w == h and 64 <= w <= 256 else 64
    dark = darken(im, DARKEN, GREY, side)
    return blpwrite.blp_jpeg_bytes(dark, QUALITY, alpha_bits=0, extra=5)[1]


def _make(missing):
    repl, failed = [], []
    with job_progress.stage('make'):
        for k, (icon, dis, _uses, data) in enumerate(missing):
            job_progress.avanca(k, len(missing))
            try:
                repl.append((dis, make_disabled(data, icon)))
            except Exception as e:
                failed.append([icon, str(e)[:80] or type(e).__name__])
    return repl, failed


def files(path, progress=None):
    p = progress or _nothing
    out = {'files': [], 'failed': [], 'icons': 0, 'present': 0, 'game': 0, 'collisions': [], 'unreadable': [],
           'error': None}
    from doctor.models import model_check
    p('Reading the map')
    a, err = model_check._open(path)
    if a is None:
        out['error'] = err
        return out
    missing, counts, out['collisions'], out['unreadable'] = _plan(a, model_check._names(a), game_storage())
    out.update(counts)
    p('Making %d disabled icons' % len(missing))
    out['files'], out['failed'] = _make(missing)
    return out


def fix(path_in, path_out, progress=None):
    p = progress or _nothing
    res = {'state': 'failed', 'written': [], 'failed': [], 'checked': 0, 'collisions': [], 'unreadable': []}
    if os.path.normcase(os.path.abspath(path_in)) == os.path.normcase(os.path.abspath(path_out)):
        res['error'] = 'The output must be a new file.'
        return res
    from doctor.models import model_check
    from doctor.mpq import mpqadd
    from doctor.fix import editor_prep
    p('Reading the map')
    a, err = model_check._open(path_in)
    if a is None:
        res['error'] = err
        return res
    names = model_check._names(a)
    missing, _counts, res['collisions'], res['unreadable'] = _plan(a, names, game_storage())
    if not missing:
        res['state'] = 'nothing_to_do'
        return res
    p('Making %d disabled icons' % len(missing))
    repl, res['failed'] = _make(missing)
    if not repl:
        res['error'] = 'None of the %d icons without disabled art could be read (%s: %s).' % (
            len(res['failed']), res['failed'][0][0], res['failed'][0][1])
        return res
    new_names = [n for n, _d in repl]
    extra = []
    listfile = unprotect._read(a, '(listfile)')
    if listfile is not None:
        eol = b'\r\n' if b'\r\n' in listfile or not listfile else b'\n'
        body = listfile if not listfile or listfile.endswith(b'\n') else listfile + eol
        extra.append(('(listfile)', body + eol.join(n.encode('utf-8') for n in new_names) + eol))
    imp = unprotect._read(a, 'war3map.imp')
    if imp:
        try:
            extra.append(('war3map.imp', editor_prep.imp_with(imp, new_names)))
        except (ValueError, struct.error):
            pass
    part = model_check._part(path_out)
    try:
        p('Writing the new map')
        shutil.copyfile(path_in, part)
        no_room = []
        with unprotect.quiet():
            mpqadd.add_files(part, repl + extra, log=_nothing, no_slot=no_room, grow=list(names))
        if no_room:
            raise RuntimeError('no room in the hash table for %s' % ', '.join(no_room[:5]))
        p('Checking the new map')
        b, err = model_check._open(part)
        if b is None:
            raise RuntimeError(err)
        for name, data in repl + extra:
            if unprotect._read(b, name) != data:
                raise RuntimeError('%s was not read back' % name)
        res['checked'] += unprotect.check_untouched(a, b, names, [n for n, _d in repl + extra])
        del a, b
        os.replace(part, path_out)
    except Exception as e:
        try:
            os.remove(part)
        except OSError:
            pass
        res.update(error='The check of the new map failed (%s).' % (str(e) or type(e).__name__), written=[])
        return res
    res['state'] = 'done'
    res['written'] = new_names
    res['lines'] = ['%d imported icons got their disabled art (they were drawn green where the game shows them '
                    'disabled).' % len(new_names)]
    left = len(res['failed']) + len(res['unreadable'])
    if left:
        res['lines'].append('%d icons were left as they are: their image does not read (an encrypted or unknown '
                            'format).' % left)
    if res['collisions']:
        res['lines'].append('%d icons share the file name of another icon, so the game shows the same disabled art '
                            'for them.' % len(res['collisions']))
    return res
