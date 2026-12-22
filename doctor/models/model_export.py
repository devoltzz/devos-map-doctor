# Export models: every model of a map free to use (protections undone, crash fixes, written for the game version picked), one folder each with its textures, in one zip.
import hashlib
import io
import json
import os
import re
import shutil
import struct
import tempfile
import time
import zipfile

from doctor.viewers import map_files


TARGETS = {
    'reforged': {'label': 'Reforged (3.0)', 'max_version': 1800, 'dds': True, 'game': '3.0'},
    'reforged204': {'label': 'Reforged 2.0.4', 'max_version': 1200, 'dds': True, 'game': '2.0.4'},
    'classic': {'label': 'Classic (1.24 to 1.31)', 'max_version': 800, 'dds': False, 'game': '1.27'},
}
DEFAULT_TARGET = 'reforged'
PATH_FIELD = 260
PREFIX = 'war3mapImported'
README = (
    "Models exported by Devo's Map Doctor\r\n"
    "====================================\r\n\r\n"
    "Each folder is one model with every texture and emitter model it needs from the map.\r\n"
    "The paths inside each model point to war3mapImported\\<folder>\\<file>: in the World Editor's Import Manager\r\n"
    "import the folder's files with that path (keep the folder name).\r\n\r\n"
    "Target: {target}\r\n\r\n"
    "war3-map-framework MDXS models (glTF 2.0) are written as GLB, with their .tex textures as PNG.\r\n"
    "Textures the game already has (its own files) are not included: MANIFEST.json lists them per model.\r\n"
    "\"Compatible\" means the strict model readers accept the file; it was not tested in the game.\r\n\r\n"
    "These models belong to their authors. They are free of protection here, not licensed: ask the author\r\n"
    "before using them in your own map.\r\n")

MAGIC_MDLX, MAGIC_EMAM, MAGIC_MDB3, MAGIC_MDX2, MAGIC_MDXS = b'MDLX', b'EMAM', b'MDB3', b'MDX2', b'MDXS'
MAGIC_BLP1, MAGIC_EBAM, MAGIC_BLX1 = b'BLP1', b'EBAM', b'BLX1'
MAGIC_D7RS = b'D7RSC001'


def _d7rs(data, name, src):
    if src is None or not name or name.startswith('#'):
        raise ValueError('YDWE engine encrypted file (D7RSC001) without its path: it cannot be opened')
    count = {}
    plain = map_files._plain_d7rs(src.opened, name, data, count)
    if not count.get('d7rs', {}).get('decoded'):
        raise ValueError('YDWE engine encrypted file (D7RSC001): the map has no plugin key that opens it')
    return plain
RX_PORTRAIT = re.compile(r'_portrait(?=\.md[lx]$)', re.I)
RX_FOLDER_BAD = re.compile(r'[^A-Za-z0-9_\-]+')
RX_KNOWN_EXT = re.compile(r'\.(mdx|mdl|mdxs|blp|tga|dds|png|jpe?g|bmp|tif|tiff|webp|tex)$', re.I)


def _quiet(*_a, **_k):
    pass


def _error(e):
    return map_files._error(e)


class MapSource(object):
    def __init__(self, path, progress=None):
        self.path = os.path.abspath(path)
        self.tmp = None
        self.notes_ = []
        self._keystream = None
        self._keystream_error = None
        self._release = None
        self._release_done = False
        say = progress or _quiet
        to_open = self.path
        from doctor.mpq import kk_came
        if kk_came.is_came_file(self.path):
            say('The map is a KK CAME container: writing it as a plain map first')
            self.tmp = tempfile.mkdtemp(prefix='devos_models_')
            to_open = os.path.join(self.tmp, 'came.w3x')
            kk_came.to_map(self.path, to_open, (), True, None, True)
            self.notes_.append('KK CAME container opened')
        self.opened = to_open
        map_files.forget()
        self.listing = map_files.list_files(to_open, progress)
        if self.listing.get('error'):
            raise ValueError(self.listing['error'])
        self.a, notes = map_files._open(to_open)
        self.notes_ += notes
        self.memo = {}
        self.by_base = {}
        for f in self.listing.get('files') or []:
            self.by_base.setdefault(f['name'].rsplit('\\', 1)[-1].upper(), []).append(f['name'])

    def close(self):
        map_files.forget()
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.tmp = None

    def keystream(self):
        if self._keystream is None and self._keystream_error is None:
            try:
                from doctor.models import kk_models
                self._keystream = kk_models.Corpus(self.opened)
            except Exception as e:
                self._keystream_error = _error(e)
        return self._keystream

    def release(self):
        if self._release_done:
            return self._release
        self._release_done = True
        try:
            from doctor.models import mdx2_release
        except Exception as e:
            self.notes_.append('release: %s' % _error(e))
            return None
        try:
            index = bytes(self.read(mdx2_release.index_name()))
        except Exception:
            return None
        candidatos = [f for f in self.listing.get('files') or [] if (f.get('size') or 0) >= 262144]
        candidatos += [u for u in self.listing.get('unnamed') or []
                       if u.get('kind') == 'other' and (u.get('size') or 0) >= 262144]
        candidatos.sort(key=lambda f: -(f.get('size') or 0))
        dlls = []
        for f in candidatos:
            try:
                d = bytes(self.read(f['name']))
            except Exception:
                continue
            if d[:2] == b'MZ' and mdx2_release.pe_key(d):
                dlls.append(d)
                try:
                    self._release = mdx2_release.release_key(index, dlls)
                except mdx2_release.Mdx2Error as e:
                    self.notes_.append('release: %s' % e)
                    return None
                self.notes_.append('release key from %s' % f['name'])
                return self._release
        self.notes_.append('release: no DLL of the map has the RSA-3072 key')
        return None

    def models(self):
        out = []
        for f in self.listing.get('files') or []:
            if f.get('kind') == 'model':
                out.append(f['name'])
        for u in self.listing.get('unnamed') or []:
            if u.get('kind') == 'model':
                out.append(u['name'])
        return out

    def read(self, name):
        return map_files._read(self.a, name)[0]

    def resolve(self, ref, model_name):
        return map_files._resolve(self.a, ref, model_name, self.by_base)


def unprotect_model(data, name, src):
    done = []
    for _turn in range(4):
        head = bytes(data[:4])
        if head == MAGIC_MDLX:
            return data, done
        if bytes(data[:8]) == MAGIC_D7RS:
            data = _d7rs(data, name, src)
            done.append('d7rs')
            continue
        if head == MAGIC_EMAM:
            from doctor.models import kk_models
            keystream = src.keystream() if src is not None else None
            if keystream is None:
                raise ValueError('KK encrypted model (EMAM) and the map keystream could not be built')
            data, _st = kk_models.decrypt(data, keystream)
            done.append('kk_emam')
            continue
        if head == MAGIC_MDB3:
            from doctor.mpq import xm_mdb3
            data = xm_mdb3.convert(data)
            done.append('mdb3')
            continue
        from doctor.models import xor4
        if xor4.is_masked(data):
            c, info = xor4.restore(data, 6, name.rsplit('\\', 1)[-1] if name and not name.startswith('#') else None)
            if c is None:
                raise ValueError('masked model (xor4): %s' % info.get('reason'))
            data = c
            done.append('xor4')
            continue
        if head == MAGIC_MDX2:
            from doctor.models import mdx2_release
            chave = getattr(src, 'release', lambda: None)() if src is not None else None
            if chave is None:
                raise EncryptedModel(MDX2_REASON)
            try:
                data, _undone = mdx2_release.unprotect(data, chave)
            except mdx2_release.Mdx2Error as e:
                raise EncryptedModel('%s (%s)' % (MDX2_REASON, e))
            done.append('mdx2')
            continue
        if _is_mdl(data):
            return data, done
        from doctor.script import ydwe_aes
        if ydwe_aes.looks_ciphered(data):
            raise EncryptedModel(YDWE_REASON)
        raise NotAModel('named like a model, but it is %s' % _what_it_is(data))
    raise ValueError('too many protection layers')


MDX2_REASON = ("MDX2 model: encrypted for the map's own renderer (a War3JS protected release). The map has no "
               "readable release key: it needs its war3-release.index and the RSA-3072 key in a DLL the map carries")
YDWE_REASON = ("model encrypted by the map's own Lua engine (Base64 text of AES-128 blocks): only the engine opens it "
               "while the map runs, with a key the Doctor does not have")


class EncryptedModel(ValueError):
    pass


class NotAModel(ValueError):
    pass


def _what_it_is(data):
    head = bytes(data[:4])
    if head == b'RIFF' and bytes(data[8:12]) == b'WEBP':
        return 'an image'
    if head[:3] == b'ID3' or head[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2') or head in (b'RIFF', b'OggS', b'fLaC'):
        return 'a sound'
    if head in (MAGIC_BLP1, b'BLP2', b'DDS ') or head[:3] == b'\xff\xd8\xff' or head == b'\x89PNG':
        return 'an image'
    if not data:
        return 'empty'
    sample = bytes(data[:512])
    if sum(32 <= c < 127 or c in (9, 10, 13) for c in sample) > 0.9 * len(sample):
        return 'text'
    return 'unknown data (starts with %s)' % head.hex()


def unprotect_texture(data, name, src):
    done = []
    for _turn in range(3):
        head = bytes(data[:4])
        if bytes(data[:8]) == MAGIC_D7RS:
            data = _d7rs(data, name, src)
            done.append('d7rs')
            continue
        if head == MAGIC_BLX1:
            from doctor.models import blpread
            data = blpread.decrypt_blx(data)
            done.append('kk_blx1')
            continue
        if head == MAGIC_EBAM:
            from doctor.models import kk_models
            keystream = src.keystream() if src is not None else None
            if keystream is None:
                raise ValueError('KK encrypted texture (EBAM) and the map keystream could not be built')
            data = kk_models.decrypt_texture(data, keystream)
            done.append('kk_ebam')
            continue
        from doctor.models import xor4
        if xor4.is_masked(data):
            c, info = xor4.restore(data, 6, name.rsplit('\\', 1)[-1] if name else None)
            if c is None:
                raise ValueError('masked texture (xor4): %s' % info.get('reason'))
            data = c
            done.append('xor4')
            continue
        return data, done
    return data, done


def _is_mdl(data):
    t = bytes(data[:4096]).lstrip(b'\xef\xbb\xbf \t\r\n')
    return t.startswith(b'//') or t[:7].lower() == b'version' or b'FormatVersion' in t


def trim_padding(data):
    if bytes(data[:4]) != MAGIC_MDLX:
        return None
    p, n_total = 4, len(data)
    while p + 8 <= n_total:
        n = struct.unpack_from('<I', data, p + 4)[0]
        if p + 8 + n > n_total:
            return None
        p += 8 + n
    if p == n_total or any(bytes(data[p:])):
        return None
    return bytes(data[:p])


def mdx_version(data):
    if bytes(data[:8]) == b'MDLXVERS' and len(data) >= 16:
        return struct.unpack_from('<I', data, 12)[0]
    return None


def path_fields(data):
    out = []
    p = 4
    n_total = len(data)
    while p + 8 <= n_total:
        tag = bytes(data[p:p + 4])
        n = struct.unpack_from('<I', data, p + 4)[0]
        body, end = p + 8, p + 8 + n
        if end > n_total:
            break
        if tag == b'TEXS':
            for i in range(n // 268):
                q = body + i * 268 + 4
                path_ = bytes(data[q:q + PATH_FIELD]).split(b'\0')[0].decode('latin-1')
                if path_:
                    out.append((q, 'texture', path_))
        elif tag == b'PREM':
            q = body
            while q + 8 <= end:
                size, node = struct.unpack_from('<II', data, q)
                r = q + 4 + node + 16
                if size <= 0 or node < 96 or r + PATH_FIELD > q + size:
                    break
                path_ = bytes(data[r:r + PATH_FIELD]).split(b'\0')[0].decode('latin-1')
                if path_:
                    out.append((r, 'emitter', path_))
                q += size
        p = end
    return out


def rewrite_paths(data, swap):
    buf = bytearray(data)
    t = dict((_norm(k), v) for k, v in swap.items())
    for off, _kind, path_ in path_fields(data):
        new = t.get(_norm(path_))
        if new is None:
            continue
        b = new.encode('latin-1')
        if len(b) >= PATH_FIELD:
            raise ValueError('path too long for the model field: %s' % new)
        buf[off:off + PATH_FIELD] = b + b'\0' * (PATH_FIELD - len(b))
    return bytes(buf)


def _norm(p):
    return re.sub(r'[\\/]+', r'\\', (p or '').strip()).lstrip('\\').upper()


def folder_name(name):
    base = name.rsplit('\\', 1)[-1]
    if base.startswith('#'):
        base = 'block_' + base[1:]
    base = re.sub(r'\.(mdx|mdl|mdxs)$', '', base, flags=re.I)
    base = RX_PORTRAIT.sub('', base + '.mdx')[:-4]
    try:
        from doctor.fix import model_names
        clean = model_names.clean_name(base + '.mdx')
        if clean:
            base = clean[:-4]
    except Exception:
        pass
    base = RX_FOLDER_BAD.sub('_', base).strip('_') or 'model'
    return base[:60]


def _memo(memo, key, data, fn):
    if memo is None:
        return fn()
    k = (key, len(data), hashlib.sha1(data).digest())
    if k not in memo:
        memo[k] = fn()
    return memo[k]


def clean_texture(data, ref, target, memo=None):
    done, warns = [], []
    ext = os.path.splitext(ref)[1].lower() or '.blp'
    head = bytes(data[:4])
    if head == MAGIC_BLP1:
        ext = '.blp'
        from doctor.fix import blp_check
        game = TARGETS[target]['game']
        try:
            probs = [p for p in _memo(memo, ('blp_check', game), data, lambda: blp_check.check(data, game))
                     if p.get('level') != 'info']
        except Exception:
            probs = []
        if probs:
            try:
                new, _info = blp_check.fix(data)
                if new and new != data:
                    data = new
                    done.append('blp_mip_tail')
            except Exception:
                pass
            for p in blp_check.check(data, TARGETS[target]['game']):
                if p.get('level') != 'info':
                    warns.append('texture %s: %s' % (ref, p.get('text') or p.get('code')))
    elif head == b'DDS ':
        ext = '.dds'
        if not TARGETS[target]['dds']:
            from doctor.models import dds_to_blp
            data, _dim = dds_to_blp._blp_bytes(data)
            ext = '.blp'
            done.append('dds_to_blp')
    elif ext == '.tga':
        from doctor.models import reforged_texture
        new = reforged_texture.without_rle(data)
        if new:
            data = new
            done.append('tga_rle_removed')
    return data, ext, done, warns


def texture_problem(data, ext, memo=None):
    return _memo(memo, ('decodes', ext), data, lambda: _texture_problem(data, ext))


def _texture_problem(data, ext):
    try:
        if ext == '.blp':
            from doctor.models import blpread
            blpread.read_bytes(data)
        else:
            from PIL import Image
            Image.open(io.BytesIO(data)).load()
        return None
    except Exception as e:
        return _error(e)


def process(src, name, target=DEFAULT_TARGET, folder=None, _seen=None):
    if target not in TARGETS:
        raise ValueError('unknown target %r: %s' % (target, ', '.join(TARGETS)))
    folder = folder or folder_name(name)
    rec = {
        'name': name,
        'folder': folder,
        'state': None,
        'version_in': None,
        'version_out': None,
        'protection': [],
        'fixes': [],
        'textures': [],
        'outside': [],
        'emitters': [],
        'warnings': [],
        'notes': [],
        'reason': None,
        'size': None,
    }
    out = {'name': name, 'folder': folder, 'files': {}, 'record': rec}
    seen = _seen if _seen is not None else set()
    seen.add(_norm(name))
    try:
        raw = src.read(name)
    except (Exception, SystemExit) as e:
        rec.update(state='unreadable' if name.startswith('#') else 'failed', reason=_error(e))
        return out
    if raw[:4] == MAGIC_MDXS:
        return _mdxs_model(src, name, folder, raw, rec, out)
    try:
        rec['size'] = len(raw)
        data, undone = unprotect_model(raw, name, src)
        rec['protection'] += undone
    except NotAModel as e:
        rec.update(state='not_model', reason=str(e))
        return out
    except EncryptedModel as e:
        rec.update(state='unreadable', reason=str(e))
        return out
    except (Exception, SystemExit) as e:
        rec.update(state='failed', reason=_error(e))
        return out
    base = name.rsplit('\\', 1)[-1]
    if base.startswith('#'):
        base = 'block_%s.mdx' % base[1:]
    try:
        from doctor.fix import model_names
        clean = model_names.clean_name(base)
        if clean and clean != base:
            rec['protection'].append('model_encrypt_name')
            base = clean
    except Exception:
        pass
    mdl_info = None
    if _is_mdl(data) and bytes(data[:4]) != MAGIC_MDLX:
        try:
            from doctor.models import mdl_text
            data, mdl_info = mdl_text.convert(data)
        except (Exception, SystemExit) as e:
            rec.update(state='failed', version_in='MDL', reason='MDL text model that cannot be converted: %s'
                       % _error(e))
            return out
        rec['fixes'].append('mdl_to_mdx')
        rec['notes'].append('converted from MDL text (version %d, written as MDX %d)'
                            % (mdl_info['version_mdl'], mdl_info['version']))
        rec['notes'] += ['MDL: %s' % n for n in mdl_info['notes'][:20]]
    trimmed = trim_padding(data)
    if trimmed is not None:
        rec['fixes'].append('trailing_padding_removed')
        rec['notes'].append('%d zero bytes after the last chunk removed (the author\'s file; no part of the model is '
                            'in them)' % (len(data) - len(trimmed)))
        data = trimmed
    v = mdx_version(data)
    rec['version_in'] = 'MDL %d' % mdl_info['version_mdl'] if mdl_info else v
    original = data
    parsed = []

    def parsed_original():
        if not parsed:
            parsed.append(_parse(original))
        return parsed[0]
    try:
        from doctor.models import model_check
        new, det = model_check.fix_model(data)
        if new is not None:
            data = new
            rec['fixes'] += det.get('fixed') or []
        elif det.get('problems'):
            rec['warnings'].append('model problem left: %s' % ', '.join(det['problems']))
    except Exception as e:
        rec['warnings'].append('crash check could not run: %s' % _error(e))
    ceiling = TARGETS[target]['max_version']
    to_1200_error = None
    if v is not None and v > ceiling and ceiling == 1200:
        try:
            from doctor.models import mdx_1200
            data, info = mdx_1200.convert(data)
            rec['fixes'].append('version_%d_to_1200' % v)
            if info.get('unknown_light_tracks'):
                rec['warnings'].append('light tracks of a kind no model reader knows dropped: %s'
                                       % ', '.join(sorted(set(info['unknown_light_tracks']))))
            if info.get('lights'):
                rec['notes'].append('%d light(s) written in the 44 bytes of 1200 (the shadow fields of the 3.0 light '
                                    'are left out)' % info['lights'])
            if info.get('camera_tracks_dropped'):
                rec['notes'].append('camera tracks the 1200 has not left out: %s'
                                    % ', '.join(info['camera_tracks_dropped']))
            if info.get('dropped'):
                rec['notes'].append('chunk(s) the 1200 has not left out: %s' % ', '.join(info['dropped']))
            if info.get('layers_rebuilt') or info.get('lods_added'):
                rec['notes'].append('%d material layer(s) and %d geoset(s) of an older layout written in the 1200 one '
                                    '(the version %d did not tell the layout)' % (info.get('layers_rebuilt', 0),
                                                                                  info.get('lods_added', 0), v))
            if info.get('split_geosets'):
                rec['fixes'].append('geoset_split')
                rec['notes'].append('%d geoset(s) of more than %d bones split into %d (the version 1200 holds %d per '
                                    'geoset; the same triangles)' % (info['split_geosets'], mdx_1200.MAX_BONES,
                                                                     info['split_parts'], mdx_1200.MAX_BONES))
        except (Exception, SystemExit) as e:
            to_1200_error = _error(e)
    if v is not None and mdx_version(data) > ceiling:
        try:
            from doctor.models import mdx_800
            data, info = mdx_800.convert(data)
            rec['fixes'].append('version_%d_to_800' % v)
            if info.get('unknown_light_tracks'):
                rec['warnings'].append('light tracks of a kind no model reader knows dropped: %s'
                                       % ', '.join(sorted(set(info['unknown_light_tracks']))))
            if info.get('split_geosets'):
                rec['fixes'].append('geoset_split')
                rec['notes'].append('%d geoset(s) of more than %d vertex groups split into %d (the version 800 holds '
                                    '%d per geoset; the same triangles)' % (info['split_geosets'], mdx_800.MAX_GROUPS,
                                                                            info['split_parts'], mdx_800.MAX_GROUPS))
            if info.get('lod_geosets_dropped'):
                rec['fixes'].append('lod_geosets_dropped')
                rec['notes'].append('%d level of detail geoset(s) left out (the version 800 has no level of detail and '
                                    'would draw them all over the full mesh)' % info['lod_geosets_dropped'])
            if target != 'classic':
                rec['warnings'].append('version %d is above %s: written as 800 (HD materials lost)%s'
                                       % (v, TARGETS[target]['label'], ' because it cannot be written as 1200: %s'
                                          % to_1200_error if to_1200_error else ''))
            elif v >= 1000 and _has_materials(original, parsed_original()):
                rec['warnings'].append('HD materials lost in the classic version')
        except (Exception, SystemExit) as e:
            rec.update(state='failed', reason='cannot write version %d as 800: %s' % (v, _error(e)))
            return out
    left = 'model problem left: matrix_groups'
    if left in rec['warnings'] and mdx_version(data) != v:
        try:
            from doctor.models import model_check
            from doctor.models import mdx_800
            if not any(p['code'] == 'matrix_groups' for p in model_check.check_model(data)):
                rec['warnings'].remove(left)
                rec['notes'].append('the original has a geoset of more than %d matrix groups; the version %d written '
                                    'has none' % (mdx_800.MAX_GROUPS, mdx_version(data)))
        except Exception as e:
            rec['notes'].append('crash check of the result could not run: %s' % _error(e))
    rec['version_out'] = mdx_version(data)
    swap, used = {}, {}
    for _off, kind, ref in path_fields(data):
        if _norm(ref) in swap:
            continue
        got = src.resolve(ref, name)
        if got is None:
            if _norm(ref) not in [_norm(x) for x in rec['outside']]:
                rec['outside'].append(ref)
            continue
        ref_name, _rel = got
        if kind == 'emitter':
            if _norm(ref_name) in seen:
                continue
            sub = process(src, ref_name, target, folder, seen)
            if sub['record']['state'] in ('failed', 'not_model'):
                rec['warnings'].append('emitter model %s: %s' % (ref, sub['record']['reason']))
                continue
            for rel, b in sub['files'].items():
                out['files'].setdefault(rel, b)
            fname = [r for r in sub['files'] if r.lower().endswith(('.mdx', '.mdl'))
                   and _norm(r.split('/', 1)[1]) == _norm(_out_name(ref_name, '.mdx'))]
            fname2 = fname[0].split('/', 1)[1] if fname else _out_name(ref_name, '.mdx')
            swap[ref] = '%s\\%s\\%s' % (PREFIX, folder, fname2)
            rec['emitters'].append(ref)
            rec['outside'] += [x for x in sub['record']['outside'] if x not in rec['outside']]
            rec['textures'] += sub['record']['textures']
            continue
        tex = {'ref': ref, 'file': None, 'state': 'ok', 'steps': []}
        try:
            tdata, tundone = unprotect_texture(src.read(ref_name), ref_name, src)
            tex['steps'] += tundone
            tfree = tdata
            memo = getattr(src, 'memo', None)
            tdata, ext, tdone, twarns = clean_texture(tdata, ref, target, memo)
            tex['steps'] += tdone
            rec['notes'] += twarns
            bad = texture_problem(tdata, ext, memo)
            if bad:
                tex['state'] = 'unreadable'
                before = texture_problem(tfree, os.path.splitext(ref)[1].lower() or ext, memo) \
                    if tfree is not tdata else bad
                (rec['notes'] if before else rec['warnings']).append(
                    'texture %s does not decode%s: %s' % (ref, ' (as in the original)' if before else '', bad))
            fname = _unique(_out_name(ref_name, ext), used, tdata)
            out['files'][folder + '/' + fname] = tdata
            tex['file'] = fname
            swap[ref] = '%s\\%s\\%s' % (PREFIX, folder, fname)
        except (Exception, SystemExit) as e:
            tex['state'] = 'failed'
            rec['warnings'].append('texture %s: %s' % (ref, _error(e)))
        rec['textures'].append(tex)
    try:
        data = rewrite_paths(data, swap)
    except ValueError as e:
        rec['warnings'].append(str(e))
    before, before_notes = _read_problem(original, parsed_original())
    if _only_texture_paths_differ(original, data):
        after, after_notes = before, list(before_notes)
    else:
        after, after_notes = _read_problem(data)
    if after and not before:
        rec.update(state='failed', reason='the result does not read: %s' % after)
        return out
    if after:
        rec['notes'].append('the chunk walk does not close, as in the original%s: %s'
                            % (' (lights whose tracks are left out of the chunk size: harmless, docs/models.md)'
                               if _stops_after_lights(original) else '', after))
    for n in after_notes:
        (rec['notes'] if n in before_notes else rec['warnings']).append('part of the model could not be read: %s' % n)
    strict_version = mdx_version(data)
    if (target == 'classic' and strict_version == 800) or (
            target == 'reforged204' and strict_version == 1200 and mdx_version(original) != 1200):
        try:
            from doctor.models import mdx_strict
            ach = mdx_strict.verify(data)
            antes = set(r for r, _d in mdx_strict.verify(original)) \
                if mdx_version(original) in mdx_strict.VERSIONS else set()
            novos = [(r, d) for r, d in ach if r not in antes]
            velhos = [(r, d) for r, d in ach if r in antes]
            if ach:
                rec['strict'] = [{'rule': r, 'text': mdx_strict.rule_text(r), 'detail': d, 'new': r not in antes}
                                 for r, d in ach[:20]]
            if novos:
                rec['warnings'].append('strict %d reader: %s' % (strict_version, '; '.join(
                    '%s: %s [%s]' % (mdx_strict.rule_text(r), d, r) for r, d in novos[:3])))
            if velhos:
                rec['notes'].append('strict %d reader, as in the original: %s' % (strict_version, '; '.join(
                    '%s: %s [%s]' % (mdx_strict.rule_text(r), d, r) for r, d in velhos[:3])))
        except Exception as e:
            rec['notes'].append('strict %d reader could not run: %s' % (strict_version, _error(e)))
    out['files'][folder + '/' + _out_name_of(base, '.mdx')] = data
    if rec['warnings']:
        rec['state'] = 'warning'
    elif rec['protection'] or rec['fixes'] or any(t['steps'] for t in rec['textures']):
        rec['state'] = 'fixed'
    else:
        rec['state'] = 'clean'
    return out


def _mdxs_model(src, name, folder, raw, rec, out):
    try:
        glb = map_files.mdxs_glb(raw)
        _js, _bin, version = map_files.mdxs_parts(raw)
    except Exception as e:
        rec.update(state='failed', version_in='MDXS', reason='MDXS model that cannot be read: %s' % _error(e))
        return out
    rec['size'] = len(raw)
    rec['version_in'] = 'MDXS %s' % (version or '?')
    rec['version_out'] = 'GLB'
    rec['notes'].append('war3-map-framework MDXS model (glTF 2.0) written as a standard GLB; its .tex textures '
                        'written as PNG')
    out['files'][folder + '/' + _out_name(name, '.glb')] = glb
    listing = getattr(src, 'listing', None) or {}
    names = [f['name'] for f in listing.get('files') or []] + [u['name'] for u in listing.get('unnamed') or []]
    used = {}
    memo = getattr(src, 'memo', None)
    for ref_name in map_files.mdxs_assets(name, names):
        tex = {'ref': ref_name, 'file': None, 'state': 'ok', 'steps': []}
        try:
            tdata = src.read(ref_name)
            tdata, _tundone = unprotect_texture(tdata, ref_name, src)
            png = map_files.tex_png(tdata)
            if png is None:
                raise ValueError('not a PNG .tex texture')
            tdata = png
            bad = texture_problem(tdata, '.png', memo)
            if bad:
                tex['state'] = 'unreadable'
                rec['warnings'].append('texture %s does not decode: %s' % (ref_name, bad))
            fname = _unique(_out_name(ref_name, '.png'), used, tdata)
            out['files'][folder + '/' + fname] = tdata
            tex['file'] = fname
        except (Exception, SystemExit) as e:
            tex['state'] = 'failed'
            rec['warnings'].append('texture %s: %s' % (ref_name, _error(e)))
        rec['textures'].append(tex)
    rec['state'] = 'warning' if rec['warnings'] else 'clean'
    return out


def _parse(data):
    try:
        from doctor.fix import mdx_struct
        return mdx_struct.read(data), None
    except Exception as e:
        return None, _error(e)


def _read_problem(data, parsed=None):
    model, why = parsed or _parse(data)
    return (why, []) if model is None else (None, list(model.notes))


def _has_materials(data, parsed=None):
    model, _why = parsed or _parse(data)
    return True if model is None else bool(model.mats)


def _only_texture_paths_differ(a, b):
    if len(a) != len(b):
        return False
    if a == b:
        return True
    try:
        fields = [off for off, kind, _p in path_fields(a) if kind == 'texture']
    except Exception:
        return False
    if not fields:
        return False
    buf = bytearray(a)
    for off in fields:
        buf[off:off + PATH_FIELD] = b[off:off + PATH_FIELD]
    return buf == b


def _stops_after_lights(data):
    try:
        from doctor.models import mdxcheck
        chunks, err = mdxcheck.walk_path(bytes(data))
        tags = [c[0] for c in chunks]
        return bool(err) and b'LITE' in tags[-3:]
    except Exception:
        return False


def _out_name(name, ext):
    base = name.rsplit('\\', 1)[-1]
    if base.startswith('#'):
        base = 'block_' + base[1:]
    return _out_name_of(base, ext)


def _out_name_of(base, ext):
    try:
        from doctor.fix import model_names
        clean = model_names.clean_name(base)
        if clean:
            base = clean
    except Exception:
        pass
    stem = RX_KNOWN_EXT.sub('', base)
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', stem).strip(' .') or 'file'
    try:
        stem.encode('ascii')
    except UnicodeEncodeError:
        stem = 'f_' + hashlib.md5(stem.encode('utf-8', 'surrogateescape')).hexdigest()[:12]
    return re.sub(r'\.+', '_', stem) + ext


def _unique(fname, used, data):
    h = hashlib.sha1(data).hexdigest()
    k = fname.lower()
    if k not in used or used[k] == h:
        used[k] = h
        return fname
    stem, ext = os.path.splitext(fname)
    i = 2
    while ('%s_%d%s' % (stem, i, ext)).lower() in used:
        i += 1
    new = '%s_%d%s' % (stem, i, ext)
    used[new.lower()] = h
    return new


def preview(path, name, target=DEFAULT_TARGET, original=False):
    from doctor.fix import model_3d
    if original:
        r = model_3d.payload(path, name)
        r.update(record=None, files=[])
        return r
    src = None
    try:
        src = MapSource(path)
        r = process(src, name, target)
    except (Exception, SystemExit) as e:
        return {'name': name, 'error': _error(e), 'record': None, 'files': [], 'drawable': False, 'textures': {},
                'outside': []}
    finally:
        if src is not None:
            src.close()
    rec, files = r['record'], r['files']
    file_list = [{'path': k, 'size': len(v)} for k, v in sorted(files.items())]
    main_file = r['folder'] + '/' + _out_name(name, '.glb' if name.lower().endswith('.mdxs') else '.mdx')
    model = files.get(main_file)
    if model is None:
        cands = [k for k in files if k.lower().endswith(('.mdx', '.mdl', '.glb', '.mdxs'))]
        model = files[cands[-1]] if cands else None
    if rec['state'] == 'failed' or model is None:
        return {'name': name, 'error': None, 'reason': rec.get('reason') or 'nothing was written', 'record': rec,
                'files': file_list, 'drawable': False, 'textures': {}, 'outside': rec['outside']}
    tex = []
    for k, v in files.items():
        ext = os.path.splitext(k)[1].lower()
        if ext in ('.mdx', '.mdl', '.glb', '.mdxs'):
            continue
        tex.append((PREFIX + '\\' + k.replace('/', '\\'), v, ext))
    out = model_3d.payload_bytes(name, model, tex, rec['outside'])
    out.update(record=rec, files=file_list)
    return out


def listing(maps, progress=None):
    say = progress or _quiet
    out = {'maps': [], 'models': [], 'error': None}
    for i, path in enumerate(maps):
        info = {'path': os.path.abspath(path), 'models': 0, 'error': None, 'no_edit': False}
        out['maps'].append(info)
        if _no_edit(path):
            info.update(no_edit=True, error='Not allowed to edit')
            continue
        say('Reading the maps: %d of %d' % (i + 1, len(maps)))
        src = None
        try:
            src = MapSource(path, progress)
            for name in src.models():
                try:
                    head = bytes(src.read(name)[:4])
                except (Exception, SystemExit):
                    head = b''
                out['models'].append({'map': i, 'name': name, 'folder': folder_name(name),
                                      'portrait': bool(RX_PORTRAIT.search(name)),
                                      'magic': head.decode('latin-1', 'replace')})
                info['models'] += 1
        except (Exception, SystemExit) as e:
            info['error'] = _error(e)
        finally:
            if src is not None:
                src.close()
    return out


def _no_edit(path):
    try:
        from doctor.fix import no_edit
        return bool(no_edit.read(path))
    except Exception:
        return False


def export(maps, target, zip_path, selection=None, progress=None):
    say = progress or _quiet
    rep = {'zip': os.path.abspath(zip_path), 'target': target, 'maps': [], 'models': [], 'counts': {}, 'folders': 0,
           'duplicates': 0, 'error': None, 'seconds': None}
    t0 = time.time()
    if target not in TARGETS:
        rep['error'] = 'unknown target %r: %s' % (target, ', '.join(TARGETS))
        return rep
    wanted = None
    if selection is not None:
        wanted = {}
        for mi, nm in selection:
            wanted.setdefault(int(mi), set()).add(_norm(nm))
    part = zip_path + '.part'
    taken = set()
    written = set()
    by_hash = {}
    try:
        os.makedirs(os.path.dirname(os.path.abspath(zip_path)) or '.', exist_ok=True)
        z = zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED)
    except (Exception, SystemExit) as e:
        rep['error'] = _error(e)
        return rep
    try:
        for i, path in enumerate(maps):
            minfo = {'path': os.path.abspath(path), 'models': 0, 'error': None}
            rep['maps'].append(minfo)
            if wanted is not None and i not in wanted:
                continue
            if _no_edit(path):
                minfo['error'] = 'Not allowed to edit'
                continue
            src = None
            folder_of = {}
            try:
                say('Opening the maps: %d of %d' % (i + 1, len(maps)))
                src = MapSource(path, progress)
                names = src.models()
                if wanted is not None:
                    names = [n for n in names if _norm(n) in wanted[i]]
                names = _portraits_last(names)
                for k, name in enumerate(names):
                    say('Exporting the models: %d of %d' % (k + 1, len(names)))
                    base = folder_name(name)
                    new_folder = None
                    if RX_PORTRAIT.search(name) and base.lower() in folder_of:
                        folder = folder_of[base.lower()]
                    else:
                        folder = new_folder = _reserve(base, taken)
                    r = process(src, name, target, folder)
                    rec = r['record']
                    rec['map'] = i
                    rec['origins'] = [{'map': os.path.basename(path), 'name': name}]
                    minfo['models'] += 1
                    if rec['state'] == 'failed' or not r['files']:
                        if new_folder:
                            taken.discard(new_folder.lower())
                        rep['models'].append(rec)
                        continue
                    h = _content_hash(r['files'], folder)
                    if h in by_hash:
                        by_hash[h]['origins'].append(rec['origins'][0])
                        rep['duplicates'] += 1
                        if new_folder:
                            taken.discard(new_folder.lower())
                        folder_of.setdefault(base.lower(), by_hash[h]['folder'])
                        continue
                    folder_of.setdefault(base.lower(), folder)
                    for rel, b in sorted(r['files'].items()):
                        if rel.lower() in written:
                            continue
                        written.add(rel.lower())
                        z.writestr(rel, b, *_zip_how(b))
                    by_hash[h] = rec
                    rep['models'].append(rec)
            except (Exception, SystemExit) as e:
                minfo['error'] = _error(e)
            finally:
                if src is not None:
                    src.close()
        for rec in rep['models']:
            rep['counts'][rec['state']] = rep['counts'].get(rec['state'], 0) + 1
        rep['folders'] = len(taken)
        rep['seconds'] = round(time.time() - t0, 1)
        z.writestr('README.txt', README.format(target=TARGETS[target]['label']))
        z.writestr('MANIFEST.json', json.dumps(_manifest(rep), indent=1, ensure_ascii=False))
        z.close()
        if os.path.exists(zip_path):
            os.remove(zip_path)
        os.rename(part, zip_path)
    except (Exception, SystemExit) as e:
        rep['error'] = _error(e)
        try:
            z.close()
        except Exception:
            pass
        if os.path.exists(part):
            os.remove(part)
    return rep


def _zip_how(data):
    head = bytes(data[:4])
    if (head == MAGIC_BLP1 and len(data) >= 8 and struct.unpack_from('<I', data, 4)[0] == 0) or \
            head == b'\x89PNG' or head[:3] == b'\xff\xd8\xff':
        return zipfile.ZIP_STORED, None
    if head == b'DDS ':
        return zipfile.ZIP_DEFLATED, 1
    return zipfile.ZIP_DEFLATED, None


def _portraits_last(names):
    return [n for n in names if not RX_PORTRAIT.search(n)] + [n for n in names if RX_PORTRAIT.search(n)]


def _reserve(base, taken):
    name_, i = base, 2
    while name_.lower() in taken:
        name_ = '%s_%d' % (base, i)
        i += 1
    taken.add(name_.lower())
    return name_


def _content_hash(files, folder):
    mark = ('\\%s\\' % folder).encode('latin-1', 'replace')
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(rel.split('/', 1)[1].lower().encode('utf-8', 'surrogateescape'))
        h.update(hashlib.sha256(files[rel].replace(mark, b'\\#\\')).digest())
    return h.hexdigest()


def _manifest(rep):
    return {'tool': "Devo's Map Doctor - Export models", 'target': rep['target'],
            'target_label': TARGETS[rep['target']]['label'], 'maps': [os.path.basename(m['path']) for m in rep['maps']],
            'counts': rep['counts'], 'duplicates': rep['duplicates'],
            'models': [dict((k, v) for k, v in m.items() if k not in ('map',)) for m in rep['models']]}

