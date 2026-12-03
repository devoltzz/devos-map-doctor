# Imports the art a map asks for that only the platform packages (.mix, .asi, .mpq) have.
import collections
import os
import re
import struct

from doctor.mpq import mpqread


B = chr(92)
RX_FILE = re.compile(r'[^\x00-\x1f",=|;\r\n]+?\.(?:blp|tga|dds|mdl|mdx)(?![0-9A-Za-z])', re.I)
RX_SOUND = re.compile(r'[^\x00-\x1f",=|;\r\n]+?\.(?:wav|mp3|flac|ogg)(?![0-9A-Za-z])', re.I)
RX_LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
CHANGED_FOLDERS = [
    (
        'units\\undead\\plaguecloud\\plaguecloudcaster.mdx',
        'abilities\\spells\\undead\\plaguecloud\\plaguecloudcaster.mdx',
    ),
]
RX_CIN = re.compile(r'(?i)^(units\\\w+\\)(\w+?)cin\\(\w+cin\.mdx)$')


def norm(p):
    p = p.strip().strip('"').replace('/', B).lstrip(B)
    while B + B in p:
        p = p.replace(B + B, B)
    p = re.sub(r'^[A-Za-z]:', '', p)
    p = B.join(x for x in p.split(B) if x not in ('', '.', '..'))
    if p.lower().endswith('.mdl'):
        p = p[:-4] + '.mdx'
    return p


def emitters(d):
    out = []
    p = 4
    while p + 8 <= len(d):
        tag = d[p:p + 4]
        n = struct.unpack_from('<I', d, p + 4)[0]
        if tag == b'PREM':
            for m in re.finditer(rb'[\x20-\x7e]{3,259}\.(?:mdl|mdx|MDL|MDX)', d[p + 8:p + 8 + n]):
                out.append(m.group(0).decode('latin-1'))
        p += 8 + n
    return out


def mdx_references(d):
    from doctor.models import mdxtex
    try:
        return list(mdxtex.mdx_textures(d)) + emitters(d)
    except Exception:
        return []


RX_SUFFIX = re.compile(r'\.(?:blp|tga|dds|mdl|mdx|wav|mp3|flac|ogg)$', re.I)


def built_names(script):
    pairs, dynamic_fields = set(), []
    for ln in script.split('\n'):
        if '"' not in ln or '.' not in ln:
            continue
        lits = list(RX_LITERAL.finditer(ln))
        for i, m in enumerate(lits):
            end_pos = m.group(1).replace(B + B, B).replace('/', B)
            if not RX_SUFFIX.search(end_pos) or B in end_pos:
                continue
            before = ln[:m.start()].rstrip()
            more = before.endswith('+')
            if not (more or before.endswith(',') and end_pos.startswith('.')):
                continue
            begin = None
            for j in range(i - 1, -1, -1):
                t = lits[j].group(1).replace(B + B, B).replace('/', B)
                if B in t and not RX_SUFFIX.search(t):
                    begin = t
                    break
            if begin is None:
                for j in range(i):
                    t = lits[j].group(1).replace(B + B, B).replace('/', B)
                    if len(t.strip()) >= 3 and not RX_SUFFIX.search(t):
                        begin = t
                        break
            if begin is None:
                if more:
                    dynamic_fields.append(ln.strip()[:160])
                continue
            begin = begin.strip().lstrip(B).lower()
            while B + B in begin:
                begin = begin.replace(B + B, B)
            pairs.add((begin, end_pos.lower()))
    return pairs, dynamic_fields


def package_names(art_pack):
    x = art_pack.art_pack if isinstance(art_pack, WithMhec) else art_pack
    if isinstance(x, Folder):
        out, seen = {}, set()
        for k, c in sorted(x.idx.items()):
            if c not in seen:
                seen.add(c)
                out[os.path.relpath(c, x.root).replace(os.sep, B).replace('/', B)] = os.path.getsize(c)
        return out
    if isinstance(x, Zip):
        out, seen = {}, set()
        for k, i in x.idx.items():
            if id(i) not in seen:
                seen.add(id(i))
                out[Folder.hash_key(i.filename)] = i.file_size
        return out
    try:
        name_list = mpqread.listfile_names(x)
    except Exception:
        return None
    if not name_list:
        return None
    out = {}
    for n in name_list:
        try:
            e = x.find(n)
            out[n] = x.blocks[e[1]][2] if e is not None else 0
        except Exception:
            out[n] = 0
    return out


def built_requests(pairs, lists_out):
    ped = collections.defaultdict(set)
    imp = 'war3mapimported' + B
    for begin, end_pos in sorted(pairs):
        who = 'script (built name %s*%s)' % (begin, end_pos)
        for _n, listing in lists_out:
            for fname in listing or ():
                low = fname.replace('/', B).lower()
                if not low.endswith(end_pos):
                    continue
                if low.startswith(begin):
                    ped[norm(fname)].add(who)
                elif begin.startswith(imp) and low.startswith(begin[len(imp):]):
                    ped[norm('war3mapImported' + B + fname)].add(who)
                elif low.startswith(imp) and low[len(imp):].startswith(begin):
                    ped[norm(fname[len(imp):])].add(who)
    return ped


def requested_ones(script, data_bytes=None, extract=None):
    ped = collections.defaultdict(set)
    for m in RX_LITERAL.finditer(script):
        lit = m.group(1).replace(B + B, B)
        for a in RX_FILE.finditer(lit):
            ped[norm(a.group(0))].add('script')
        for a in RX_SOUND.finditer(lit):
            ped[norm(a.group(0))].add('script (sound)')
    sources = []
    if data_bytes and os.path.isdir(data_bytes):
        sources += [os.path.join(data_bytes, f) for f in os.listdir(data_bytes)]
    if extract:
        sources += [os.path.join(extract, 'Doodads', 'Doodads.slk'), os.path.join(extract, 'war3mapSkin.txt'),
                    os.path.join(extract, 'war3mapMisc.txt')]
        if (not data_bytes or not os.path.isdir(data_bytes)) and os.path.isdir(os.path.join(extract, 'Units')):
            sources += [os.path.join(extract, 'Units', f) for f in os.listdir(os.path.join(extract, 'Units'))]
        sources += [os.path.join(extract, n) for n in ('war3map.w3u', 'war3map.w3t', 'war3map.w3a', 'war3map.w3b',
                                                       'war3map.w3d', 'war3map.w3h', 'war3map.w3q', 'war3mapSkin.w3u',
                                                       'war3mapSkin.w3t', 'war3mapSkin.w3a', 'war3mapSkin.w3b',
                                                       'war3mapSkin.w3d', 'war3mapSkin.w3h', 'war3mapSkin.w3q')]
    for p in sources:
        if os.path.isfile(p):
            for a in RX_FILE.finditer(open(p, 'rb').read().decode('utf-8', 'surrogateescape')):
                ped[norm(a.group(0))].add(os.path.basename(p))
    if extract:
        for root, _d, fs in os.walk(extract):
            for f in fs:
                p = os.path.join(root, f)
                with open(p, 'rb') as h:
                    if h.read(4) != b'MDLX':
                        continue
                for t in mdx_references(open(p, 'rb').read()):
                    ped[norm(t)].add('a model of the map')
    return ped


class Folder:
    def __init__(self, root):
        self.root = root
        self.idx = {}
        fname = os.path.basename(os.path.normpath(root))
        for d, subs, fs in os.walk(root):
            subs.sort()
            for f in sorted(fs):
                c = os.path.join(d, f)
                details = os.path.relpath(c, root).replace(os.sep, B).replace('/', B)
                self.idx.setdefault(details.lower(), c)
                self.idx.setdefault((fname + B + details).lower(), c)

    @staticmethod
    def hash_key(p):
        p = p.strip().replace('/', B).lstrip(B)
        while B + B in p:
            p = p.replace(B + B, B)
        return p.lower()

    def find(self, p):
        return self.hash_key(p) in self.idx

    def read(self, p):
        c = self.idx.get(self.hash_key(p))
        if c is None:
            return None
        with open(c, 'rb') as f:
            return f.read()


class Zip:
    TETO = 256 << 20

    def __init__(self, file_path):
        import zipfile
        self.z = zipfile.ZipFile(file_path)
        self.idx = {}
        fname = os.path.splitext(os.path.basename(file_path))[0]
        members = [i for i in self.z.infolist() if not i.is_dir() and not i.flag_bits & 1 and i.file_size <= self.TETO]
        for variante in (lambda r: r, lambda r: fname + B + r, lambda r: r.split(B, 1)[1] if B in r else None):
            for i in members:
                c = variante(Folder.hash_key(i.filename))
                if c:
                    self.idx.setdefault(c.lower(), i)

    def find(self, p):
        return Folder.hash_key(p) in self.idx

    def read(self, p):
        i = self.idx.get(Folder.hash_key(p))
        return None if i is None else self.z.read(i)


def open_packs(paths, log=print):
    import zipfile
    out = []
    for c in paths:
        if os.path.isdir(c):
            p = Folder(c)
            if not p.idx:
                log('package %s: an empty folder' % os.path.basename(os.path.normpath(c)))
                continue
            out.append((os.path.basename(os.path.normpath(c)) + os.sep, p))
            continue
        a = err = None
        if not c.lower().endswith('.zip'):
            try:
                a = mpqread.Archive(c)
            except BaseException as e:
                err = e
        if a is None and os.path.isfile(c) and zipfile.is_zipfile(c):
            try:
                a = Zip(c)
            except Exception as e:
                err = e
            else:
                if not a.idx:
                    log('package %s: an empty zip' % os.path.basename(c))
                    continue
        if a is None:
            log('package %s: no MPQ inside (%s)' % (os.path.basename(c), err))
            continue
        out.append((os.path.basename(c), a))
    return out


class Mhec:
    def __init__(self, map_path):
        self.map_path = map_path
        self.hash_key = None
        self.key_searched = False
        self.decoded_count = 0
        self.failures = []
        self.xor = 0
        self.xor_keys = None

    def _find_key(self, d):
        from doctor.models import mhec
        self.key_searched = True
        key_candidates = []
        try:
            k = mhec.key_of_map(self.map_path)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            k = None
        if k is not None:
            mhec.store_key(k)
            key_candidates.append(k)
        key_candidates += mhec.stored_keys()
        self.hash_key = mhec.key_for([(0, d)], key_candidates)

    def read_data(self, p, d):
        from doctor.models import mhec
        if d and not mhec.is_mhec(d):
            from doctor.models import xor_package
            if self.xor_keys is None:
                self.xor_keys = list(xor_package.KEY_NAMES)
            m, k = xor_package.read_data(d, self.xor_keys)
            if k is not None:
                self.xor += 1
            return m
        if not d:
            return d
        if not self.key_searched:
            self._find_key(d)
        try:
            m = mhec.decode_mhec(d, self.hash_key)
        except mhec.MhecError as e:
            self.failures.append((p, str(e)))
            return d
        self.decoded_count += 1
        return m


class WithMhec:
    def __init__(self, art_pack, mhec_reader):
        self.art_pack = art_pack
        self.mhec = mhec_reader

    def _name(self, p):
        if self.art_pack.find(p) is None:
            from doctor.models import xor_package
            other = xor_package.name_in_package(os.path.basename(p.replace('/', B)))
            if other is not None and self.art_pack.find(other) is not None:
                return other
        return p

    def find(self, p):
        return self.art_pack.find(self._name(p))

    def read(self, p):
        q = self._name(p)
        return self.mhec.read_data(q, self.art_pack.read(q))


def converte(d, new_value):
    import io
    import shutil
    import tempfile
    from PIL import Image
    from doctor.models import blpwrite
    from doctor.models import blpread
    tmp = tempfile.mkdtemp()
    try:
        if d[:4] in (b'BLP1', b'BLP2'):
            ent = os.path.join(tmp, 'x.blp')
            open(ent, 'wb').write(d)
            im, _info = blpread.read_data(ent)
        else:
            im = Image.open(io.BytesIO(d))
            im.load()
        if new_value == 'blp':
            output = os.path.join(tmp, 'x.blp')
            blpwrite.save_blp(im, output)
            return open(output, 'rb').read()
        buf = io.BytesIO()
        im.convert('RGBA').save(buf, format='TGA')
        return buf.getvalue()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def variants(p):
    out = []
    low = p.lower()
    imp = 'war3mapimported' + B
    if low.startswith(imp):
        out.append((p[len(imp):], None))
    else:
        out.append(('war3mapImported' + B + p, None))
    if low.endswith('.mdx.mdx') or low.endswith('.mdl.mdx'):
        out.append((p[:-4], None))
    base, ext = os.path.splitext(p)
    ext = ext.lower()
    if ext in ('.blp', '.tga', '.dds'):
        for other_table in ('.blp', '.tga', '.dds', '.png'):
            if other_table != ext:
                out.append((base + other_table, ext[1:] if ext in ('.blp', '.tga') else None))
    for from_, new_value in CHANGED_FOLDERS:
        if low == from_:
            out.append((new_value, None))
    m = RX_CIN.match(p)
    if m:
        out.append((m.group(1) + m.group(2) + B + m.group(3), None))
    return out


def port_owned(map_data):
    if not map_data:
        return None

    def owned(p):
        tgt = os.path.join(map_data, *[x for x in p.split(B) if x])
        if os.path.isfile(tgt):
            return True
        return tgt.lower().endswith('.mdx') and os.path.isfile(tgt[:-4] + '.mdl')
    return owned


def portrait_of(p):
    low = p.lower()
    if not low.endswith('.mdx') or low.endswith('_portrait.mdx'):
        return None
    return p[:-4] + '_portrait.mdx'


def resolve(map_path, packages, ped, in_game, log=print, owned=None, portrait_paths=False):
    import_it, missing_items, seen = {}, {}, set()
    optional_paths = set()
    work_queue = list(ped)

    def asks_portrait(p):
        r = portrait_of(p) if portrait_paths else None
        if r and r.lower() not in seen and r not in ped:
            optional_paths.add(r.lower())
            ped[r].add('portrait of ' + p)
            work_queue.append(r)

    def finds(p):
        for pack_name, art_pack in packages:
            if art_pack.find(p):
                return pack_name, art_pack, p
            if p.lower().endswith('.mdx') and art_pack.find(p[:-4] + '.mdl'):
                return pack_name, art_pack, p[:-4] + '.mdl'
        return None

    while work_queue:
        p = work_queue.pop()
        k = p.lower()
        if k in seen:
            continue
        seen.add(k)
        if map_path.find(p) or (owned is not None and owned(p)):
            asks_portrait(p)
            continue
        if in_game(p):
            continue
        origin = finds(p)
        conv = None
        if origin is None:
            for height, c in variants(p):
                if map_path.find(height):
                    origin = ('map', map_path, height)
                elif in_game(height):
                    origin = ('game', None, height)
                else:
                    origin = finds(height)
                if origin:
                    conv = c
                    break
        if origin is None:
            if k not in optional_paths:
                missing_items[p] = ped.get(p, {'an imported model'})
            continue
        import_it[p] = origin + (conv,)
        if origin[0] != 'game':
            asks_portrait(p)
        if p.lower().endswith('.mdx') and origin[1] is not None:
            try:
                d = origin[1].read(origin[2]) or b''
            except Exception as e:
                log('%s: the package file could not be read (%s): counted as missing' % (p, str(e)[:80]))
                missing_items[p] = ped.get(p, {'an imported model'})
                del import_it[p]
                continue
            for t in mdx_references(d):
                t = norm(t)
                ped[t].add('imported model ' + p)
                work_queue.append(t)
    return import_it, missing_items


def import_it(map_path, packages, script, dest, data_bytes=None, extract=None, casc=None, log=print, local=None,
              map_data=None):
    import shutil
    a = mpqread.Archive(map_path)
    mh = Mhec(map_path)
    art_pack = [(n, x if isinstance(x, Folder) else WithMhec(x, mh)) for n, x in open_packs(packages, log)]
    if casc is None:
        try:
            from doctor.data import casc_wc3
            casc = casc_wc3.CascWC3()
        except Exception as e:
            log('the game files cannot be read (%s): everything the map lacks is looked up in the packages' % e)
            casc = None

    def in_game(p):
        if casc is None:
            return False
        try:
            if casc.resolve(p):
                return True
            base, ext = os.path.splitext(p)
            if ext.lower() in ('.blp', '.tga') and casc.resolve(base + '.dds'):
                return True
            return ext.lower() in ('.wav', '.mp3') and bool(casc.resolve(base + '.flac'))
        except Exception:
            return False

    def read_game(p):
        try:
            return casc.read_wc3(p)
        except Exception:
            return None

    ped = requested_ones(script, data_bytes, extract)
    lists_out = [(n, package_names(x)) for n, x in art_pack]
    pairs, dynamic_fields = built_names(script)
    for p, who in built_requests(pairs, lists_out).items():
        ped[p] |= who
    imp, missing_items = resolve(a, art_pack, ped, in_game, log, port_owned(map_data), portrait_paths=True)
    for folder in (dest, local):
        if folder and os.path.isdir(folder):
            shutil.rmtree(folder)
    details = {
        'imported': 0,
        'missing_items': sorted(missing_items, key=str.lower),
        'bytes': 0,
        'by_pack': collections.Counter(),
        'unclosed': [n for n, _a in art_pack],
        'warnings': [],
        'manifest': [],
        'local_vars': 0,
        'local_bytes': 0,
        'identical': {'map_path': 0, 'is_pack': 0, 'game': 0},
    }
    import hashlib
    from doctor.models import mdxfix
    map_sha = {}
    if extract and os.path.isdir(extract):
        for root_, _d, fs in os.walk(extract):
            for f in fs:
                c = os.path.join(root_, f)
                try:
                    with open(c, 'rb') as h:
                        map_sha.setdefault(hashlib.sha1(h.read()).hexdigest(), os.path.relpath(c, extract))
                except OSError:
                    pass
    import_sha = {}
    by_size = None

    def same_in_game(d, p):
        nonlocal by_size
        if casc is None or not getattr(casc, 'file_set', None):
            return None
        if by_size is None:
            by_size = collections.defaultdict(list)
            for k, (orig, spans) in casc.file_set.items():
                if spans:
                    by_size[(max(o + t for o, t, _e in spans), os.path.splitext(k)[1])].append(k)
        for k in by_size.get((len(d), os.path.splitext(p)[1].lower()), ())[:12]:
            try:
                if casc.read_data(k) == d:
                    return k.split(':')[-1]
            except Exception:
                continue
        return None
    for p in sorted(imp, key=str.lower):
        source, file_, cpath, conv = imp[p]
        try:
            d = read_game(cpath) if source == 'game' else (file_.read(cpath) or b'')
        except Exception as e:
            details['warnings'].append('%s: %s could not be read (%s)' % (p, cpath, str(e)[:80]))
            d = b''
        if not d:
            details['missing_items'].append(p)
            continue
        if conv in ('blp', 'tga') and not cpath.lower().endswith('.' + conv):
            try:
                d = converte(d, conv)
            except Exception as e:
                details['warnings'].append('%s: the image could not be converted (%s)' % (p, e))
                continue
        if p.lower().endswith('.mdx'):
            if d[:4] != b'MDLX':
                details['warnings'].append('%s: %s is not a binary model' % (p, cpath))
                continue
            new, n = mdxfix.fix_geoa_alfa(d)
            if n:
                d = new
            details['warnings'] += check_mdx(p, d)
        outside = bool(local) and isinstance(file_, Folder)
        tgt = os.path.join(local if outside else dest, *[x for x in p.split(B) if x])
        os.makedirs(os.path.dirname(tgt), exist_ok=True)
        with open(tgt, 'wb') as f:
            f.write(d)
        if outside:
            details['local_vars'] += 1
            details['local_bytes'] += len(d)
        else:
            details['imported'] += 1
            details['bytes'] += len(d)
            details['by_pack'][source] += 1
        sha = hashlib.sha1(d).hexdigest()
        equal = ''
        if sha in map_sha:
            equal, details['identical']['map_path'] = 'map:' + map_sha[sha], details['identical']['map_path'] + 1
        elif sha in import_sha:
            equal, details['identical']['is_pack'] = 'pack:' + import_sha[sha], details['identical']['is_pack'] + 1
        else:
            j = same_in_game(d, p)
            if j:
                equal, details['identical']['game'] = 'game:' + j, details['identical']['game'] + 1
        import_sha.setdefault(sha, p)
        details['manifest'].append((p, source, cpath, len(d), '; '.join(sorted(ped.get(p, set())))[:200], sha, equal))
    details['by_pack'] = dict(details['by_pack'])
    details['built_names'] = {'pairs': sorted(pairs), 'file_set': sum(1 for p in imp if any(
        q.startswith('script (built name') for q in ped.get(p, ()))), 'dynamic_fields': len(dynamic_fields),
        'examples': dynamic_fields[:5]}
    details['portrait_paths'] = sum(1 for p in imp if any(q.startswith('portrait of ') for q in ped.get(p, ())))
    in_use = collections.defaultdict(set)
    for p, (source, _arq, cpath, _c) in imp.items():
        in_use[source].add(cpath.replace('/', B).lower())
    all_items = set(p.lower() for p in imp)
    details['left_out'], details['no_list'] = {}, []
    for n, listing in lists_out:
        if listing is None:
            details['no_list'].append(n)
            continue
        by = {}
        for fname, sz in listing.items():
            low = fname.replace('/', B).lower()
            if low in in_use[n]:
                continue
            kind = 'same path taken from another package' if low in all_items else \
                (os.path.splitext(low)[1] or '(no extension)')
            x = by.setdefault(kind, [0, 0])
            x[0] += 1
            x[1] += sz
        details['left_out'][n] = by
    details['mhec'] = {'decoded_count': mh.decoded_count, 'failures': len(mh.failures)}
    details['xor'] = mh.xor
    if mh.failures:
        details['warnings'].insert(
            0,
            '%d model(s) of the packages are in the StarWE/MemHack format (MHEC) and could not be '
            'decoded (%s): no key opens them (the map that uses these packages has the plugin with '
            'the key)' % (len(mh.failures), mh.failures[0][1][:80]),
        )
    details['missing_items'] = sorted(set(details['missing_items']), key=str.lower)
    log(
        'art from packages: %d file(s) imported (%.1f MB; %s); %d left out of the map as loose files (%.1f MB); %d asked'
        ' for and found nowhere; byte-for-byte copies: %d of a file the map has, %d of another import, %d of a game file'
        % (
            details['imported'],
            details['bytes'] / 1e6,
            details['by_pack'],
            details['local_vars'],
            details['local_bytes'] / 1e6,
            len(details['missing_items']),
            details['identical']['map_path'],
            details['identical']['is_pack'],
            details['identical']['game'],
        )
    )
    left_out_count = sum(x[0] for by in details['left_out'].values() for x in by.values())
    left_out_bytes = sum(x[1] for by in details['left_out'].values() for x in by.values())
    log(
        'art from packages: %d file(s) of the packages (%.1f MB) left out: nothing of the map asks for them%s; %d built '
        'name(s) of the script brought %d file(s), %d built from no literal start (not resolvable); %d portrait(s)'
        % (
            left_out_count,
            left_out_bytes / 1e6,
            ('; packages that cannot list their files: %s' % ', '.join(details['no_list']))
            if details['no_list']
            else '',
            len(pairs),
            details['built_names']['file_set'],
            len(dynamic_fields),
            details['portrait_paths'],
        )
    )
    if mh.decoded_count:
        log('art from packages: %d StarWE/MemHack model(s) (MHEC) decoded to MDX' % mh.decoded_count)
    if mh.xor:
        log('art from packages: %d model(s) and image(s) encrypted with a 16-byte XOR decoded' % mh.xor)
    return details


def check_mdx(p, d):
    out = []
    try:
        from doctor.models import mdxgroups
        gs = mdxgroups.group_stats(d)
        if gs and max(gs) >= 256:
            out.append('%s: a geoset with %d matrix groups (the hover can freeze the game)' % (p, max(gs)))
    except Exception:
        pass
    try:
        from doctor.models import mdxdeep
        r = mdxdeep.deep(d)
        if r.get('max_objid', -1) >= 256:
            out.append('%s: objectId %d (>= 256 corrupts the geometry)' % (p, r['max_objid']))
    except Exception:
        pass
    return out


def write_manifest(details, file_path):
    with open(file_path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('path\tsource\tpath_in_source\tbytes\tasked_by\tsha1\tsame_as\n')
        for x in details['manifest']:
            fh.write('%s\t%s\t%s\t%d\t%s\t%s\t%s\n' % x)
        for p in details['missing_items']:
            fh.write('%s\tMISSING\t\t0\t\t\t\n' % p)
