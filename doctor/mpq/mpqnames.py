# Recovers file names from their hashes and from what the map itself mentions, with the icon twins and derived-name caches.
import array
import bisect
import os
import re
import struct
import sys
import zlib


HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
ROOT = os.path.dirname(COMMON)
CACHE = os.path.join(COMMON, 'cache')
INDEX = os.path.join(CACHE, 'names.idx')
MAGIC = b'W3XIDX1\n'


class NameIndex:
    def __init__(self, ha, hb, offs, name_list):
        self.ha = ha
        self.hb = hb
        self.offs = offs
        self.name_list = name_list

    def __len__(self):
        return len(self.ha)

    def fname(self, i):
        return self.name_list[self.offs[i]:self.offs[i + 1]].decode('utf-8', 'replace')

    def lookup(self, hA, hB):
        i = bisect.bisect_left(self.ha, hA)
        while i < len(self.ha) and self.ha[i] == hA:
            if self.hb[i] == hB:
                return self.fname(i)
            i += 1
        return None

    def lookup_a_only(self, hA):
        i = bisect.bisect_left(self.ha, hA)
        out = []
        while i < len(self.ha) and self.ha[i] == hA:
            out.append(self.fname(i))
            i += 1
        return out


def load_data(file_path=INDEX):
    if not os.path.exists(file_path):
        return None
    with open(file_path, 'rb') as fh:
        if fh.read(len(MAGIC)) != MAGIC:
            return None
        (sz,) = struct.unpack('<I', fh.read(4))
        body = zlib.decompress(fh.read())
    if len(body) != sz:
        return None
    (n,) = struct.unpack_from('<I', body, 0)
    p = 4
    ha = array.array('I')
    ha.frombytes(body[p:p + 4 * n])
    p += 4 * n
    hb = array.array('I')
    hb.frombytes(body[p:p + 4 * n])
    p += 4 * n
    offs = array.array('I')
    offs.frombytes(body[p:p + 4 * (n + 1)])
    p += 4 * (n + 1)
    return NameIndex(ha, hb, offs, body[p:])


BIG_INDEX = os.path.join(
    os.path.dirname(sys.executable)
    if getattr(sys, 'frozen', False)
    else os.path.normpath(os.path.join(HERE, '..', '..')),
    'names.npz',
)
NAME_MAX = 300


RX_DRIVE = re.compile(rb'^[A-Za-z]:[\\/]*')
FORBIDDEN = frozenset(b'"*?<>|')


def _sanitize(n):
    n = RX_DRIVE.sub(b'', n).lstrip(b'\\/')
    if not n or n.endswith((b'\\', b'/')) or n.lower().startswith(b'~unknowns') or FORBIDDEN.intersection(n) or \
            b'\xef\xbf\xbd' in n:
        return b''
    return n


WARCRAFT_EXTS = frozenset(e.encode() for e in (
    'mdx mdl blp tga dds jpg jpeg png gif bmp psd ico tif tiff webp '
    'wav mp3 flac ogg mid midi dls aif aiff avi ttf otf fnt woff '
    'j ai lua txt slk fdf toc pld wts wai ini html htm xml json csv js css md cfg log lst '
    'ts '
    'w3a w3b w3c w3d w3e w3f w3g w3h w3i w3l w3m w3n w3o w3q w3r w3s w3t w3u w3x w3z w3grp '
    'wct wtg wpm doo mmp shd imp mpq frag vert material mrf ifl flt m3d '
    'exe dll asi mix bin dat db jc key sign gid ccd ax b00 bak cmd clh exp jx lnk pkg was xlsx 3ds xxx iniconfig '
    'manifest zip rar 7z').split())
def add_levels(name_list, origin=BIG_INDEX, dest=None, log=None):
    import numpy as np
    from doctor.mpq import mpqlib as M
    z = np.load(origin)
    hash_key, h3, offs, blob = z['hash_key'], z['h3'], z['offs'], z['blob'].tobytes()
    new_ones, seen = [], set()
    for n in name_list:
        b = n if isinstance(n, (bytes, bytearray)) else n.encode('utf-8', 'surrogateescape')
        b = _sanitize(bytes(b).strip(b' \t\r\n'))
        if not b or len(b) > NAME_MAX or any(c < 0x20 for c in b):
            continue
        b = b.replace(b'/', b'\\').lstrip(b'\\')
        k = b.translate(M.MPQ_UPPERCASE)
        if k in seen:
            continue
        seen.add(k)
        new_ones.append(b)
    if not new_ones:
        return 0, len(hash_key)
    h1 = np.asarray(M.hashstr_batch(new_ones, 1), dtype=np.uint64)
    h2 = np.asarray(M.hashstr_batch(new_ones, 2), dtype=np.uint64)
    key_new = (h1 << np.uint64(32)) | h2
    pos = np.searchsorted(hash_key, key_new)
    pos[pos >= len(hash_key)] = 0
    missing = hash_key[pos] != key_new if len(hash_key) else np.ones(len(key_new), dtype=bool)
    new_ones = [n for n, f in zip(new_ones, missing) if f]
    key_new = key_new[missing]
    if not new_ones:
        return 0, len(hash_key)
    h3_new = np.asarray(
        M.hashstr_batch([n.replace(b'/', b'\\').rsplit(b'\\', 1)[-1] for n in new_ones], 3), dtype=np.uint32
    )
    all_items = [blob[offs[i]:offs[i + 1]] for i in range(len(hash_key))] + new_ones
    key2 = np.concatenate([hash_key, key_new])
    h3_all = np.concatenate([h3.astype(np.uint32), h3_new])
    order = np.argsort(key2, kind='stable')
    key2, h3_all = key2[order], h3_all[order]
    unique = np.ones(len(key2), dtype=bool)
    unique[1:] = key2[1:] != key2[:-1]
    order, key2, h3_all = order[unique], key2[unique], h3_all[unique]
    sz = np.fromiter((len(all_items[i]) for i in order), dtype=np.int64, count=len(order))
    offs_all = np.zeros(len(order) + 1, dtype=np.int64)
    np.cumsum(sz, out=offs_all[1:])
    blob_all = np.frombuffer(b''.join(all_items[i] for i in order), dtype=np.uint8)
    np.savez_compressed(dest or origin, hash_key=key2, h3=h3_all, offs=offs_all, blob=blob_all)
    if log:
        log('index: +%d names (%d in all) -> %s' % (len(new_ones), len(key2), dest or origin))
    return len(new_ones), len(key2)


class _NpyMmap(object):
    __slots__ = ('_mm', '_v', '_n')

    def __init__(self, file_path, fmt):
        import ast
        import mmap
        with open(file_path, 'rb') as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            if mm[:6] != b'\x93NUMPY':
                raise ValueError('not npy')
            major = mm[6]
            if major == 1:
                hlen, hs = int.from_bytes(mm[8:10], 'little'), 10
            elif major in (2, 3):
                hlen, hs = int.from_bytes(mm[8:12], 'little'), 12
            else:
                raise ValueError('npy version')
            hdr = ast.literal_eval(mm[hs:hs + hlen].decode('latin-1').strip())
            if hdr.get('fortran_order') or len(hdr.get('shape') or ()) != 1 or \
                    hdr.get('descr') != {'Q': '<u8', 'I': '<u4', 'q': '<i8'}[fmt]:
                raise ValueError('npy layout')
            n = int(hdr['shape'][0])
            start = hs + hlen
            size = n * {'Q': 8, 'I': 4, 'q': 8}[fmt]
            if start + size > len(mm):
                raise ValueError('npy size')
            v = memoryview(mm)[start:start + size].cast(fmt)
            self._mm, self._v, self._n = mm, v, n
            mm = None
        finally:
            if mm is not None:
                try:
                    mm.close()
                except Exception:
                    pass

    def __len__(self):
        return self._n

    def __getitem__(self, i):
        return self._v[i]

    def __array__(self, dtype=None, copy=None):
        import numpy as np
        a = np.frombuffer(self._v, dtype={'Q': '<u8', 'I': '<u4', 'q': '<i8'}[self._v.format])
        if dtype is not None:
            return a.astype(dtype, copy=False)
        return a.copy() if copy else a


def _read_open_index_fast(folder):
    import mmap
    if not os.path.isfile(os.path.join(folder, 'ok')):
        return None
    try:
        hash_key = _NpyMmap(os.path.join(folder, 'chave.npy'), 'Q')
        h3 = _NpyMmap(os.path.join(folder, 'h3.npy'), 'I')
        offs = _NpyMmap(os.path.join(folder, 'offs.npy'), 'q')
        p = os.path.join(folder, 'blob.bin')
        blob = b''
        if os.path.getsize(p):
            with open(p, 'rb') as f:
                blob = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        return hash_key, h3, offs, blob
    except (OSError, ValueError, KeyError, SyntaxError, TypeError, IndexError):
        return None


class BigIndex(object):
    def __init__(self, file_path=BIG_INDEX):
        self.np = None
        self._npmod = None
        self._path_of = file_path
        self._folder = None
        self._order3 = None
        r = None
        final = _open_index_folder_path(file_path)
        if final and os.path.isdir(final):
            r = _read_open_index_fast(final)
            if r is not None:
                self._folder = final
        if r is None:
            import numpy as np
            self.np = self._npmod = np
            r = _open_index_arrays(file_path)
        self.hash_key, self.h3, self.offs, self.blob = r

    def _numpy(self):
        np = self._npmod
        if np is None:
            import numpy as _np
            np = self._npmod = self.np = _np
            if self._folder is not None:
                r = _read_open_index(self._folder)
                if r is not None:
                    self.hash_key, self.h3, self.offs, self.blob = r
        return np

    def __len__(self):
        return len(self.hash_key)

    def fname(self, i):
        return self.blob[self.offs[i]:self.offs[i + 1]].decode('utf-8', 'surrogateescape')

    def lookup_batch(self, ha, hb):
        np = self._npmod
        if np is None and 'numpy' in sys.modules:
            np = self._numpy()
        if np is not None:
            k = (np.asarray(ha, dtype=np.uint64) << np.uint64(32)) | np.asarray(hb, dtype=np.uint64)
            pos = np.searchsorted(self.hash_key, k)
            pos[pos >= len(self.hash_key)] = 0
            return np.where(self.hash_key[pos] == k, pos, -1)
        import bisect
        hash_key = self.hash_key
        n = len(hash_key)
        out = []
        for a, b in zip(ha, hb):
            k = (int(a) << 32) | int(b)
            i = bisect.bisect_left(hash_key, k)
            out.append(i if i < n and int(hash_key[i]) == k else -1)
        return out

    def by_key3(self, k):
        np = self._numpy()
        if self._order3 is None:
            self._order3 = np.argsort(self.h3, kind='stable')
            self._h3_ord = self.h3[self._order3]
        a = np.searchsorted(self._h3_ord, np.uint32(k), side='left')
        b = np.searchsorted(self._h3_ord, np.uint32(k), side='right')
        return [int(i) for i in self._order3[a:b]]


OPEN_INDEX_VERSION = 1
OPEN_INDEX_PREFIX = 'nomes_grande_aberto_'
_BIG_ARRAYS = ('hash_key', 'h3', 'offs')


def _open_index_folder(file_path):
    if sys.platform == 'emscripten':
        return None
    owner = os.path.dirname(os.path.abspath(file_path))
    if os.path.normcase(owner) == os.path.normcase(os.path.abspath(CACHE)):
        return owner
    return os.environ.get('DOCTOR_CACHE') or None


def _open_index_folder_path(file_path):
    base_folder = _open_index_folder(file_path)
    if not base_folder:
        return None
    try:
        st = os.stat(file_path)
        import hashlib
        k = hashlib.sha1(repr((os.path.abspath(file_path).lower(), st.st_size, st.st_mtime_ns,
                               OPEN_INDEX_VERSION)).encode('utf-8', 'surrogateescape')).hexdigest()[:16]
        return os.path.join(base_folder, OPEN_INDEX_PREFIX + k)
    except (OSError, ValueError):
        return None


def _read_open_index(folder):
    import mmap
    import numpy as np
    if not os.path.isfile(os.path.join(folder, 'ok')):
        return None
    arrays = [np.load(os.path.join(folder, n + '.npy'), mmap_mode='r') for n in _BIG_ARRAYS]
    p = os.path.join(folder, 'blob.bin')
    if os.path.getsize(p) == 0:
        blob = b''
    else:
        with open(p, 'rb') as f:
            blob = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    return tuple(arrays) + (blob,)


def _open_index_arrays(file_path):
    import shutil
    import numpy as np
    base_folder = _open_index_folder(file_path)
    final = _open_index_folder_path(file_path)
    if final and os.path.isdir(final):
        try:
            r = _read_open_index(final)
            if r is not None:
                return r
        except (OSError, ValueError):
            final = None
    z = np.load(file_path)
    hash_key, h3, offs, blob = z['hash_key'], z['h3'], z['offs'], z['blob']
    if final:
        tmp = '%s.tmp%d' % (final, os.getpid())
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp)
            for n, arr in zip(_BIG_ARRAYS, (hash_key, h3, offs)):
                np.save(os.path.join(tmp, n + '.npy'), arr)
            with open(os.path.join(tmp, 'blob.bin'), 'wb') as f:
                blob.tofile(f)
            with open(os.path.join(tmp, 'ok'), 'w') as f:
                f.write(os.path.abspath(file_path))
            try:
                os.rename(tmp, final)
            except OSError:
                shutil.rmtree(tmp, ignore_errors=True)
            for n in os.listdir(base_folder):
                p = os.path.join(base_folder, n)
                if n.startswith(OPEN_INDEX_PREFIX) and p != final and '.tmp' not in n:
                    shutil.rmtree(p, ignore_errors=True)
            r = _read_open_index(final)
            if r is not None:
                return r
        except (OSError, ValueError):
            shutil.rmtree(tmp, ignore_errors=True)
    return hash_key, h3, offs, blob.tobytes()


def load_big(file_path=BIG_INDEX):
    if not os.path.exists(file_path):
        return None
    return BigIndex(file_path)


EXT_EQUIV = [
    ('.w3m', '.w3x', '.mpq', '.pud'),
    ('.txt', '.ini'),
    ('.j', '.lua'),
    ('.wav', '.mp3', '.ogg', '.flac', '.aif', '.aiff'),
    ('.mdl', '.mdx'),
    ('.blp', '.tga', '.jpg', '.dds', '.gif', '.png'),
    ('.ttf', '.otf', '.woff'),
]
PROTECTOR_PREFIXES = ('DIS', 'PAS', 'DISDIS', 'DISPAS')
_EXT_EQUIV_OF = {}
for _g in EXT_EQUIV:
    for _e in _g:
        _EXT_EQUIV_OF.setdefault(_e, tuple(x for _g2 in EXT_EQUIV if _e in _g2 for x in _g2 if x != _e))


_VARIANTS_MEMO = {}
_VARIANTS_MEMO_CAP = 200000


def variants(fname, cap=48, rounds=3):
    hash_key = (fname, cap, rounds)
    seq = _VARIANTS_MEMO.get(hash_key)
    if seq is None:
        if len(_VARIANTS_MEMO) >= _VARIANTS_MEMO_CAP:
            _VARIANTS_MEMO.clear()
        seq = _VARIANTS_MEMO[hash_key] = _variants_seq(fname, cap, rounds)
    return set(seq)


def _variants_seq(fname, cap=48, rounds=3):
    fname = fname.strip()
    if not fname:
        return ()
    fast_path = ':' not in fname and '/' not in fname and fname[:2] != '\\\\'
    join_lines = None if fast_path else os.path.join
    split, splitext = os.path.split, os.path.splitext
    equivalents = _EXT_EQUIV_OF
    current = {fname}
    direct = set()
    for r in range(rounds):
        new = set(current)
        add = new.add
        for n in sorted(current):
            if r and len(new) >= cap:
                break
            root, ext = splitext(n)
            e = ext.lower()
            for height in equivalents.get(e, ()):
                add(root + height)
            folder, base = split(root)
            if join_lines is None:
                pre = folder if not folder or folder[-1] == '\\' else folder + '\\'
            base_upper = base.upper()
            for p in PROTECTOR_PREFIXES:
                if base_upper.startswith(p):
                    x = base[len(p):].lstrip('_- ')
                    add((pre + x if join_lines is None else join_lines(folder, x)) + ext)
                elif join_lines is None:
                    add(pre + p + base + ext)
                    add(pre + p + '_' + base + ext)
                else:
                    add(join_lines(folder, p + base) + ext)
                    add(join_lines(folder, p + '_' + base) + ext)
            if not root.upper().endswith('_PORTRAIT'):
                add(root + '_PORTRAIT' + ext)
        if r == 0:
            direct = set(new)
        if new == current or len(new) >= cap:
            current = new
            break
        current = new
    if len(direct) >= cap:
        output = [n for n in sorted(direct)[:cap] if n]
    else:
        rest = sorted(current - direct)
        output = [n for n in list(direct) + rest[:cap - len(direct)] if n]
    root, ext = os.path.splitext(fname)
    if ext.lower() == '.mdl' and not root.upper().endswith('_PORTRAIT'):
        output.append(root + '_PORTRAIT.mdx')
    return tuple(output)


_EXTENSIONS_B = (
    rb'(?:mdx|mdl|blp|tga|jpg|dds|gif|png|wav|mp3|ogg|flac|aiff|aif|ttf|otf|woff|fdf|toc|slk|ini|txt|'
    rb'j|lua|w3a|w3t|w3u|w3d|w3b|w3h|w3q|w3i|w3e|w3r|w3c|w3s|wts|doo|shd|wpm|mmp|imp|pld|xlsx)')
RE_PATH_B = re.compile(
    rb'[A-Za-z0-9_\-\\/\.\[\(!#$%&@^~{=][A-Za-z0-9_\-\\/\. \[\]\(\)\+!#$%&@^~{}=]{0,180}?\.' + _EXTENSIONS_B,
    re.I)
RE_EXTENSION_B = re.compile(rb'\.' + _EXTENSIONS_B, re.I)
RE_EXTENSION_NUL_B = re.compile(rb'\.' + _EXTENSIONS_B + rb'(?=\x00)', re.I)
PATH_REACH = 181
PATH_EXT_MAX = 4
RE_REQUIRE_B = re.compile(rb'''require\s*\(?\s*['"]([\w.\-/\\ ]{1,120})['"]''')


def _paths(data_bytes):
    segments = []
    for m in RE_EXTENSION_B.finditer(data_bytes):
        s, e = max(0, m.start() - PATH_REACH), m.start() + 1 + PATH_EXT_MAX
        if segments and s <= segments[-1][1]:
            segments[-1][1] = e
        else:
            segments.append([s, e])
    for s, e in segments:
        yield from RE_PATH_B.finditer(data_bytes, s, min(e, len(data_bytes)))


def nul_values(data_bytes):
    out = set()
    for m in RE_EXTENSION_NUL_B.finditer(data_bytes):
        i = m.start()
        j = i
        lim = max(0, i - 200)
        while j > lim and 0x20 <= data_bytes[j - 1] <= 0x7e:
            j -= 1
        if j < i and j > 0 and data_bytes[j - 1] == 0:
            out.add(data_bytes[j:m.end()])
    return out


def mdx_textures(data_bytes):
    out = set()
    i = data_bytes.find(b'TEXS')
    if i < 0 or i + 8 > len(data_bytes):
        return out
    sz = int.from_bytes(data_bytes[i + 4:i + 8], 'little')
    if sz % 268 or i + 8 + sz > len(data_bytes):
        return out
    for k in range(i + 8, i + 8 + sz, 268):
        c = data_bytes[k + 4:k + 264].split(b'\0')[0].decode('latin-1', 'replace').replace('/', '\\').strip()
        if c:
            out.add(c)
    return out


EXT_MODEL_TEXTURE = ('.mdx', '.mdl', '.blp', '.tga', '.dds', '.jpg')


def slk_dir_file(data_bytes):
    out = set()
    if not data_bytes.startswith(b'ID;'):
        return out
    try:
        from doctor.data import slk
        slk_columns, rows = slk.parse_slk_bytes(data_bytes)
    except Exception:
        return out
    cols = {str(c).lower(): c for c in slk_columns}
    cd, cf = cols.get('dir'), cols.get('file')
    if cd is None or cf is None:
        return out
    for row in rows.values():
        d = (row.get(cd) or '').strip().strip('"').replace('/', '\\').strip('\\')
        f = (row.get(cf) or '').strip().strip('"').replace('/', '\\').strip('\\')
        if not d or not f or d == '-' or f == '-' or f == '_':
            continue
        file_path = d + '\\' + f
        out.add(file_path)
        root = os.path.splitext(file_path)[0] if os.path.splitext(f)[1].lower() in EXT_MODEL_TEXTURE else file_path
        out.update(root + e for e in EXT_MODEL_TEXTURE)
        out.update(file_path + e for e in EXT_MODEL_TEXTURE)
    return out


_CITED = [None]


def _native_cited():
    if _CITED[0] is None:
        try:
            from doctor.script import jass_native
            _CITED[0] = jass_native.load_names_cited() or False
        except Exception:
            _CITED[0] = False
    return _CITED[0]


def _slk_names(data_bytes):
    return set(n for n in slk_dir_file(data_bytes) if not re.search(r'\.\.[\\/]', n))


RE_STR_CONCAT_B = re.compile(rb'"(?:[^"\\\r\n]|\\.)*"(?:[ \t]*\+[ \t]*"(?:[^"\\\r\n]|\\.)*")+')
RE_STR_PART_B = re.compile(rb'"((?:[^"\\\r\n]|\\.)*)"')


def _join_concat_bytes(data_bytes):
    if b'\x00' in data_bytes[:4096] or b'"' not in data_bytes or b'+' not in data_bytes:
        return None
    if not RE_STR_CONCAT_B.search(data_bytes):
        return None
    return RE_STR_CONCAT_B.sub(
        lambda m: b'"' + b''.join(p.group(1) for p in RE_STR_PART_B.finditer(m.group(0))) + b'"', data_bytes
    )


def mine_bytes(data_bytes):
    cite_call = _native_cited()
    if cite_call and isinstance(data_bytes, (bytes, bytearray)):
        got = cite_call([data_bytes])
        if got is not None:
            out = set(got[0])
            if data_bytes[:3] == b'ID;':
                out |= _slk_names(data_bytes)
        else:
            out = _mine_python(data_bytes)
    else:
        out = _mine_python(data_bytes)
    if isinstance(data_bytes, (bytes, bytearray)):
        joined = _join_concat_bytes(data_bytes)
        if joined is not None:
            if cite_call:
                got2 = cite_call([joined])
                out |= set(got2[0]) if got2 is not None else _mine_python(joined)
            else:
                out |= _mine_python(joined)
    return out


def _hash_words(a):
    ht, n_ht = getattr(a, 'ht', None), getattr(a, 'hash_n_read', None)
    if ht is None or n_ht is None:
        return None
    kept = getattr(a, '_hash_words', None)
    if kept is None or kept[0] != n_ht or kept[1] is not ht:
        kept = (n_ht, ht, array.array('I', ht[0:4 * n_ht]))
        try:
            a._hash_words = kept
        except AttributeError:
            pass
    return kept[2]


def cited_variants(datas, more=(), a=None):
    names = set(more)
    if not datas and not names:
        return []
    cite_call = _native_cited()
    got = None
    if cite_call:
        for d in datas:
            if d[:3] == b'ID;':
                names |= _slk_names(d)
        plain = sorted(n for n in names if n.isascii() and '\0' not in n)
        got = cite_call(datas, plain, True, None if a is None else _hash_words(a))
    if got is None:
        for d in datas:
            names |= _mine_python(d)
        found, unexpanded = set(), names
    else:
        found, unexpanded = set(got[0]), set(got[1]).union(n for n in names if not n.isascii() or '\0' in n)
    others = set()
    for n in unexpanded:
        others |= variants(n)
    others = sorted(others)
    if a is not None:
        others = _with_hash_entry(a, others)
    return sorted(found.union(others))


def _mine_python(data_bytes):
    out = set()
    if data_bytes[:4] == b'MDLX':
        out |= mdx_textures(data_bytes)
    elif data_bytes[:3] == b'ID;':
        out |= slk_dir_file(data_bytes)
    if b'\x00' in data_bytes:
        out.update(v.decode('latin-1').replace('/', '\\') for v in nul_values(data_bytes))
    out = set(n for n in out if not re.search(r'\.\.[\\/]', n))
    for m in _paths(data_bytes):
        s = m.group(0).decode('latin-1', 'replace').replace('/', '\\').strip()
        s = s.strip('"\' \t\r\n\x00')
        if not s or re.search(r'\.\.[\\/]', s):
            continue
        readings = [s]
        if '=' in s:
            readings.append(s.rsplit('=', 1)[-1].strip())
        if ' ' in s:
            words = s.split(' ')
            i = next((k for k, p in enumerate(words) if '\\' in p), None)
            if i:
                readings.append(' '.join(words[i:]))
            readings.append(words[-1])
        for s in readings:
            if not s:
                continue
            out.add(s)
            u = re.sub(r'\\{2,}', lambda _m: '\\', s)
            if u != s:
                out.add(u)
    if b'require' in data_bytes:
        for m in RE_REQUIRE_B.finditer(data_bytes):
            module = m.group(1).decode('latin-1').replace('/', '\\')
            file_path = module.replace('.', '\\')
            out.update((file_path + '.lua', file_path + '\\init.lua', module + '.lua'))
    return out


EXT_TO_MINE = frozenset((
    '.j', '.lua', '.txt', '.ini', '.slk', '.wts', '.w3i', '.doo', '.wtg', '.wct',
    '.imp', '.mdx', '.mdl', '.fdf', '.toc', '.pld', '.json', '.xml', '.html',
    '.w3a', '.w3t', '.w3u', '.w3d', '.w3b', '.w3h', '.w3q', '.w3e', '.w3r',
    '.w3c', '.w3s', '.wpm', '.mmp',
))


def _archive_state(a):
    try:
        return (id(a.ht), a.hash_n_read, id(a.blocks), len(a.blocks), len(a.d), a.is_malformed)
    except AttributeError:
        return None


def _warm_hashes(name_list):
    try:
        if not name_list:
            return
        from doctor.mpq import mpqread
        from doctor.mpq import mpqcrypt
        h = mpqcrypt.load_hash()
        if not h:
            return
        hc = mpqread._HASHES3
        canon = []
        seen = set()
        for n in name_list:
            if isinstance(n, str):
                c = n.replace('/', '\\') if '/' in n else n
                if c in hc or c in seen:
                    continue
                seen.add(c)
                canon.append((c, c.encode('utf-8', 'surrogateescape')))
            elif isinstance(n, (bytes, bytearray)):
                c = bytes(n).replace(b'/', b'\\') if b'/' in n else bytes(n)
                if c in hc or c in seen:
                    continue
                seen.add(c)
                canon.append((c, c))
        if not canon:
            return
        bs = [b for _c, b in canon]
        a0, a1, a2 = h[1](bs, 0), h[1](bs, 1), h[1](bs, 2)
        if len(hc) + len(canon) > (1 << 18):
            hc.clear()
        for i, (c, _b) in enumerate(canon):
            hc[c] = (int(a0[i]), int(a1[i]), int(a2[i]))
    except Exception:
        pass


def _entries_cached(a, fname, status=None):
    if getattr(type(a), '__module__', '') != 'mpqread':
        return a.hash_entries(fname)
    if status is None:
        status = _archive_state(a)
        if status is None:
            return a.hash_entries(fname)
    cache = getattr(a, '_entries_cache', None)
    if cache is None or cache[0] != status:
        cache = (status, {})
        try:
            a._entries_cache = cache
        except AttributeError:
            return a.hash_entries(fname)
    m = cache[1]
    r = m.get(fname)
    if r is None:
        r = a.hash_entries(fname)
        m[fname] = r
    return r


def _find_cached(a, fname):
    if getattr(type(a), '__module__', '') != 'mpqread':
        return a.find(fname)
    status = _archive_state(a)
    if status is None:
        return a.find(fname)
    cache = getattr(a, '_find_cache', None)
    if cache is None or cache[0] != status:
        cache = (status, {})
        try:
            a._find_cache = cache
        except AttributeError:
            return a.find(fname)
    m = cache[1]
    if fname in m:
        r = m[fname]
        if r is None or getattr(a, 'exists')(r[1]):
            return r
    es = _entries_cached(a, fname, status)
    if not es:
        r = None
    else:
        neutrals = [e for e in es if e[1] == 0 and e[2] == 0]
        e = neutrals[-1] if neutrals else es[0]
        r = (e[0], e[3]) if getattr(a, 'exists')(e[3]) else None
    m[fname] = r
    return r


def _pairs_of_hash(a, ht, n_ht):
    cache = getattr(a, '_hash_pairs', None)
    if cache is None or cache[0] != n_ht or cache[1] is not ht:
        cache = (n_ht, ht, set(zip(ht[0:4 * n_ht:4], ht[1:4 * n_ht:4])))
        try:
            a._hash_pairs = cache
        except AttributeError:
            pass
    return cache[2]


def _sorted_hash_pairs(a, ht, n_ht):
    cache = getattr(a, '_sorted_hash_pairs_cache', None)
    if cache is None or cache[0] != n_ht or cache[1] is not ht:
        cache = (n_ht, ht, sorted(_pairs_of_hash(a, ht, n_ht)))
        try:
            a._sorted_hash_pairs_cache = cache
        except AttributeError:
            pass
    return cache[2]


def _with_hash_entry(a, name_list):
    ht = getattr(a, 'ht', None)
    n_ht = getattr(a, 'hash_n_read', None)
    if not name_list or ht is None or n_ht is None:
        return name_list
    pairs = _pairs_of_hash(a, ht, n_ht)
    if not pairs:
        return []
    entry_memo = None
    if len(name_list) <= 100000 and getattr(type(a), '__module__', '') == 'mpqread':
        status = _archive_state(a)
        if status is not None:
            kept = getattr(a, '_with_hash_entry_memo', None)
            if kept is None or kept[0] != status:
                kept = (status, {})
                try:
                    a._with_hash_entry_memo = kept
                except AttributeError:
                    kept = None
            if kept is not None:
                entry_memo = kept[1]
    if entry_memo is None:
        enc = [n.encode('utf-8', 'surrogateescape') for n in name_list]
        try:
            from doctor.mpq import blood_native
            if blood_native.has_library():
                idx = blood_native.names_lookup(pairs, enc)
                if idx is not None:
                    return [name_list[i] for i in idx]
        except Exception:
            pass
        from doctor.mpq import mpqlib as M
        h1, h2 = M.hashstr_batch(enc, 1), M.hashstr_batch(enc, 2)
        h1 = h1.tolist() if hasattr(h1, 'tolist') else [int(x) for x in h1]
        h2 = h2.tolist() if hasattr(h2, 'tolist') else [int(y) for y in h2]
        return [n for n, x, y in zip(name_list, h1, h2) if (x, y) in pairs]
    missing = list(dict.fromkeys(n for n in name_list if n not in entry_memo))
    if not missing:
        return [n for n in name_list if entry_memo[n]]
    enc = [n.encode('utf-8', 'surrogateescape') for n in missing]
    matches = None
    try:
        from doctor.mpq import blood_native
        if blood_native.has_library():
            idx = blood_native.names_lookup(pairs, enc)
            if idx is not None:
                matches = set(missing[i] for i in idx)
    except Exception:
        matches = None
    if matches is None:
        from doctor.mpq import mpqlib as M
        h1, h2 = M.hashstr_batch(enc, 1), M.hashstr_batch(enc, 2)
        h1 = h1.tolist() if hasattr(h1, 'tolist') else [int(x) for x in h1]
        h2 = h2.tolist() if hasattr(h2, 'tolist') else [int(y) for y in h2]
        matches = set(n for n, x, y in zip(missing, h1, h2) if (x, y) in pairs)
    if len(entry_memo) + len(missing) > 200000:
        return [n for n in name_list if n in matches or entry_memo.get(n)]
    for n in missing:
        entry_memo[n] = n in matches
    return [n for n in name_list if entry_memo[n]]


MEDIA_WITHOUT_CITATIONS = ('.tga', '.dds', '.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp',
                           '.wav', '.mp3', '.ogg', '.flac', '.aif', '.aiff')


def cites_files(fname):
    return not fname.lower().endswith(MEDIA_WITHOUT_CITATIONS)


READ_BATCH_BYTES = 64 << 20


def read_in_batches(a, pairs, cap=None):
    cap = READ_BATCH_BYTES if cap is None else cap
    batch_of = getattr(a, 'read_batch', None)
    if batch_of is None:
        for n, bi in pairs:
            try:
                yield n, a.read(n, bi=bi)
            except Exception as e:
                yield n, e
        return
    i = 0
    while i < len(pairs):
        j, sum_expr = i, 0
        while j < len(pairs) and (j == i or sum_expr + _block_size(a, pairs[j][1]) <= cap):
            sum_expr += _block_size(a, pairs[j][1])
            j += 1
        for (n, _bi), d in zip(pairs[i:j], batch_of(pairs[i:j])):
            yield n, d
        i = j


def _block_size(a, bi):
    try:
        return int(a.blocks[bi][2])
    except Exception:
        return 0


def _validate_ahead(a, name_list, keys=(), matches=None):
    batch = getattr(a, 'validate_batch', None)
    if batch is None or len(name_list) < 2:
        return
    _warm_hashes(name_list)
    try:
        pairs = []
        for c in name_list:
            if c.upper() in keys:
                continue
            r = _find_cached(a, c)
            if matches is not None:
                matches[c] = r
            if r:
                pairs.append((r[1], c))
        if len(pairs) >= 2:
            batch(pairs)
    except Exception:
        pass


def referenced_closure(a, seeds=None, log=None, mines=None):
    if mines is None:
        mines = cites_files
    if seeds is None:
        seeds = list(BASE_NAMES) + ['scripts\\war3map.j', 'war3map.imp', 'war3mapSkin.txt', 'war3mapMisc.txt',
                                    'war3mapPath.tga', 'war3map.w3s', 'war3mapUnits.doo']
        from doctor.data import map_formats
        seeds += [n for n in map_formats.standard_names() if n.startswith(map_formats.LOCALE_DIR)]
    seen = {}
    work_queue = []
    keys = set()

    _absent = object()

    def accept(n, from_game=False, r=_absent):
        k = n.upper()
        if k in keys:
            return
        if r is _absent:
            r = _find_cached(a, n)
        ok = bool(r) and is_valid_name(a, r[1], n)
        if r and not ok and hasattr(a, 'find_locale'):
            r2 = a.find_locale(n)
            if r2 and r2[1] != r[1] and is_valid_name(a, r2[1], n):
                r, ok = r2, True
        if ok:
            if from_game:
                try:
                    d = a.read(n, bi=r[1])
                except Exception:
                    return
                if d is None or (d and not content_matches(n, d)) or (
                        not d and not n.lower().endswith(('.txt', '.slk'))):
                    return
            keys.add(k)
            seen[n] = r[1]
            work_queue.append(n)

    _initial_names = [n.replace('/', '\\') for n in seeds] + list(GAME_NAMES) + list(TERRAIN_TEXTURES)
    _initial_matches = {}
    _validate_ahead(a, _initial_names, keys, _initial_matches)
    for n in seeds:
        c = n.replace('/', '\\')
        if c in _initial_matches:
            accept(c, r=_initial_matches[c])
        else:
            accept(c)
    for n in GAME_NAMES + TERRAIN_TEXTURES:
        if n in _initial_matches:
            accept(n, from_game=True, r=_initial_matches[n])
        else:
            accept(n, from_game=True)
    round_num = 0
    while work_queue:
        round_num += 1
        current, work_queue[:] = list(work_queue), []
        new_ones, datas, held, more = set(), [], 0, set()
        for n, d in read_in_batches(a, [(n, seen[n]) for n in current if mines is None or mines(n)]):
            if isinstance(d, Exception):
                continue
            if d:
                datas.append(d[:16 * 1048576])
                held += len(datas[-1])
                if held >= READ_BATCH_BYTES:
                    new_ones.update(cited_variants(datas, (), a))
                    datas, held = [], 0
                if n.lower().endswith('war3map.lua') and d[:5] == b'--W3P':
                    try:
                        from doctor.mpq import w3protect
                        more |= set(w3protect.paths(d))
                    except Exception:
                        pass
        new_ones.update(cited_variants(datas, more, a))
        new_ones = [c for c in sorted(new_ones) if c not in seen and c.upper() not in keys]
        new_matches = {}
        _validate_ahead(a, new_ones, keys, new_matches)
        for c in new_ones:
            if c in new_matches:
                accept(c, r=new_matches[c])
            else:
                accept(c)
        if log:
            log(
                'closure, round %d: %d candidates, +%d referenced (total %d)'
                % (round_num, len(new_ones), len(work_queue), len(seen))
            )
    return seen


SIGNATURES = {'.blp': (b'BLP1', b'BLP2', b'BLX1'), '.mdx': (b'MDLX',), '.w3x': (b'HM3W',), '.w3m': (b'HM3W',),
              '.w3n': (b'HM3W', b'MPQ\x1a'),
              '.wav': (b'RIFF',), '.mp3': (b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'), '.jpg': (b'\xff\xd8\xff',),
              '.dds': (b'DDS ',), '.exe': (b'MZ',), '.dll': (b'MZ',), '.asi': (b'MZ',), '.mix': (b'MZ',),
              '.m3d': (b'MZ',), '.flt': (b'MZ',), '.ogg': (b'OggS',), '.png': (b'\x89PNG',),
              '.flac': (b'fLaC', b'ID3'), '.aif': (b'FORM',), '.aiff': (b'FORM',), '.woff': (b'wOFF',),
              '.gif': (b'GIF87a', b'GIF89a'), '.zip': (b'PK\x03\x04',), '.rar': (b'Rar!',), '.7z': (b'7z\xbc\xaf',)}
EXT_TEXT = frozenset(('.ai', '.j', '.txt', '.fdf', '.toc', '.slk', '.html', '.pld', '.lua', '.ini', '.js', '.css',
                      '.wai', '.htm', '.xml', '.json', '.md', '.csv'))


def looks_random(data_bytes, n=4096):
    header = data_bytes[:n]
    if len(header) < 1024:
        return False
    expected_len = len(header) / 256.0
    tally = [0] * 256
    for c in header:
        tally[c] += 1
    return sum((x - expected_len) ** 2 for x in tally) / expected_len < 400


def content_matches(fname, data_bytes, raw_data=False):
    ext = os.path.splitext(fname)[1].lower()
    if ext in ('.blp', '.webp') and data_bytes[:4] == b'RIFF' and data_bytes[8:12] == b'WEBP':
        return True
    if ext == '.webp':
        return False
    if ext in SIGNATURES:
        return data_bytes.startswith(SIGNATURES[ext])
    if ext in EXT_TEXT:
        header = data_bytes[:4096]
        if any(header.startswith(s) for ss in SIGNATURES.values() for s in ss):
            return False
        return not any(c < 9 or 13 < c < 32 for c in header if c not in (27, 30, 31))
    return not (raw_data and looks_random(data_bytes))


def read_by_name(a, bi, fname):
    try:
        data_bytes = a.read(fname, bi=bi)
    except Exception:
        return False
    return data_bytes is not None and len(data_bytes) == a.blocks[bi][2] and content_matches(fname, data_bytes)


def is_valid_name(a, bi, fname):
    from doctor.mpq import mpqread
    v, detail = a.validate(bi, fname)
    if v != 'ok':
        return v == 'invalid' and read_by_name(a, bi, fname)
    if detail in mpqread.VALID_FOR_GAME:
        try:
            return content_matches(fname, a.read(fname, bi=bi) or b'')
        except Exception:
            return False
    return True


LEFTOVER_CATEGORIES = ('leftovers', 'invalid_decoy', 'alias_decoy', 'empty_decoy', 'wrong_type_decoy', 'no_block')


def dictionary_leftovers(a, closure, name_list):
    cat = dict.fromkeys(LEFTOVER_CATEGORIES, 0)
    accepted = {}
    intervals = sorted(a.interval(bi, n) for n, bi in closure.items())
    starts = [iv[0] for iv in intervals]
    max_end = []
    m = -1
    for iv in intervals:
        m = max(m, iv[1])
        max_end.append(m)
    closure_blocks = set(closure.values())
    keys = set(n.upper() for n in closure)
    name_list = list(dict.fromkeys(x.replace('/', '\\') for x in name_list))
    _validate_ahead(a, name_list, keys)
    to_read = []
    for n in name_list:
        k = n.upper()
        if k in keys or n in ('(listfile)', '(signature)', '(attributes)'):
            continue
        keys.add(k)
        r = _find_cached(a, n)
        if not r:
            cat['no_block'] += 1
            continue
        if a.validate(r[1], n)[0] != 'ok':
            cat['invalid_decoy'] += 1
            continue
        begin, end_pos = a.interval(r[1], n)
        j = bisect.bisect_right(starts, end_pos - 1) - 1
        if r[1] in closure_blocks or (j >= 0 and end_pos > begin and max_end[j] > begin):
            cat['alias_decoy'] += 1
            continue
        to_read.append((n, r[1]))
    for (n, bi), (_n, d) in zip(to_read, read_in_batches(a, to_read)):
        if isinstance(d, Exception):
            raise d
        if not d:
            cat['empty_decoy'] += 1
            continue
        if not content_matches(n, d):
            cat['wrong_type_decoy'] += 1
            continue
        accepted[n] = bi
        cat['leftovers'] += 1
    return accepted, cat


DISABLED_FOLDER = 'ReplaceableTextures\\CommandButtonsDisabled\\'
IMAGE_EXT = ('.blp', '.tga', '.dds')
MODEL_EXT = ('.mdx', '.mdl')
IMPORTED_FOLDERS = ('', 'war3mapImported\\')
ICON_FOLDERS = ('', 'ReplaceableTextures\\CommandButtons\\', DISABLED_FOLDER,
                'ReplaceableTextures\\PassiveButtons\\', 'war3mapImported\\')
ICON_PREFIXES = ('', 'BTN', 'DISBTN', 'PASBTN', 'PAS', 'ATC', 'DISPAS', 'DISATC')
_LONG_ICON_PREFIXES = ('DISBTN', 'DISPAS', 'DISATC', 'PASBTN', 'BTN', 'PAS', 'ATC')
TWINS_CAP = 2000000
DERIVED_LIMIT = 3000000
UNNAMED_TEXT_MAX = 8 << 20


def mdx_inner_name(data_bytes):
    if data_bytes[:4] != b'MDLX':
        return ''
    p = 4
    while p + 8 <= len(data_bytes):
        sz = int.from_bytes(data_bytes[p + 4:p + 8], 'little')
        if data_bytes[p:p + 4] == b'MODL':
            return data_bytes[p + 8:p + 88].split(b'\0')[0].decode('latin-1', 'replace').strip()
        p += 8 + sz
    return ''


def _icon_core(root):
    up = root.upper()
    for p in _LONG_ICON_PREFIXES:
        if up.startswith(p) and len(root) > len(p):
            return p, root[len(p):]
    return '', root


_TWINS_MEMO = {}
_TWINS_MEMO_CAP = 2048


def icon_twins(fname):
    seq = _TWINS_MEMO.get(fname)
    if seq is not None:
        return list(seq)
    if len(_TWINS_MEMO) >= _TWINS_MEMO_CAP:
        _TWINS_MEMO.clear()
    base = fname.replace('/', '\\').rsplit('\\', 1)[-1]
    root, ext = os.path.splitext(base)
    if len(root) < 2 or ext.lower() not in IMAGE_EXT:
        return []
    _p, core = _icon_core(root)
    cores = (root,) if core == root else (root, core)
    exts = (ext,) if ext.lower() == '.blp' else (ext, '.blp')
    seq = tuple(dict.fromkeys(folder + p + c + e for c in cores for p in ICON_PREFIXES
                              for folder in ICON_FOLDERS for e in exts))
    _TWINS_MEMO[fname] = seq
    return list(seq)


def _looks_like_icon(fname):
    n = fname.replace('/', '\\')
    folder, _s, base = n.rpartition('\\')
    return bool(_icon_core(os.path.splitext(base)[0])[0]) or 'BUTTONS' in folder.upper()


RX_LITERAL = re.compile(rb'"((?:[^"\\\n]|\\.){1,160})"')
RX_HAS_EXT = re.compile(r'\.[A-Za-z0-9]{2,4}$')
NUMBERED_CAP = 1000


RX_PREFIX_MATCH_B = re.compile(rb'^[A-Za-z0-9_\-.()\[\]]+(?:[\\/][A-Za-z0-9_\-. ()\[\]]*)+$')
RX_HAS_EXT_B = re.compile(rb'\.[A-Za-z0-9]{2,4}$')


def _prefix_from_bytes(b):
    if len(b) > 120:
        return None
    if not RX_PREFIX_MATCH_B.match(b) or RX_HAS_EXT_B.search(b):
        return None
    if not any(65 <= c <= 90 or 97 <= c <= 122 for c in b):
        return None
    return b.decode('latin-1').replace('/', '\\')


def path_prefixes(data_bytes):
    from doctor.mpq import w3protect
    try:
        from doctor.mpq import blood_native
        got = blood_native.path_prefixes_kernel(data_bytes)
    except Exception:
        got = None
    if got is not None:
        out = set(b.decode('latin-1').replace('/', '\\') for b in got)
        if w3protect.is_w3p(data_bytes):
            for b in w3protect.texts(data_bytes):
                s = _prefix_from_bytes(b)
                if s is not None:
                    out.add(s)
        return out
    lits = []
    for m in RX_LITERAL.finditer(data_bytes):
        b = m.group(1)
        if b'\\' in b or b'/' in b:
            lits.append(w3protect.lua_literal(b))
    if w3protect.is_w3p(data_bytes):
        lits.extend(w3protect.texts(data_bytes))
    out = set()
    for b in lits:
        s = _prefix_from_bytes(b)
        if s is not None:
            out.add(s)
    return out


def numbered(prefixes, extensions):
    nums = [str(i) for i in range(NUMBERED_CAP)] + ['%02d' % i for i in range(10)] + ['%03d' % i for i in range(100)]
    return [p + n + e for p in sorted(prefixes) for n in nums for e in extensions]


def unnamed_blocks(a, with_name):
    return [bi for bi in a.pointed_blocks() if bi not in with_name]


def read_unnamed(a, bi, whole=True):
    from doctor.mpq import mpqread
    try:
        if a.blocks[bi][3] & mpqread.FLAG_ENCRYPT:
            hash_key = a.unnamed_key(bi)
            return a.read(None, bi=bi, hash_key=hash_key) if hash_key is not None else None
        if whole:
            return a.read(None, bi=bi)
        v, begin_pos = a.validate_light(bi, None)
        return begin_pos if v == 'ok' else None
    except Exception:
        return None


CROSS_FOLDERS = ('', 'scripts', 'Fonts', 'war3mapImported', 'ReplaceableTextures\\CommandButtons',
                 'ReplaceableTextures\\CommandButtonsDisabled', 'ReplaceableTextures\\PassiveButtons')
CROSS_CAP = 2000000
CROSS_BATCH = 250000


def crossed_folders(name_list):
    visited = {}
    use_of = {}
    for n in CROSS_FOLDERS:
        visited.setdefault(n.upper(), n)
    for n in name_list:
        pieces = n.replace('/', '\\').strip('\\').split('\\')[:-1]
        for i in range(1, len(pieces) + 1):
            folder = '\\'.join(pieces[:i])
            k = folder.upper()
            if not folder:
                continue
            visited.setdefault(k, folder)
            use_of[k] = use_of.get(k, 0) + 1
    fixed_set = [visited[n.upper()] for n in CROSS_FOLDERS]
    rest = sorted((k for k in visited if k not in {f.upper() for f in fixed_set}), key=lambda k: (-use_of.get(k, 0), k))
    return fixed_set + [visited[k] for k in rest]


def crossed_bases(name_list):
    visited = {}
    for b in sorted(n.replace('/', '\\').rsplit('\\', 1)[-1].strip() for n in name_list):
        if b and RX_HAS_EXT.search(b):
            visited.setdefault(b.upper(), b)
    return [visited[k] for k in sorted(visited)]


def cross_scan(a, bases, folders, cap=CROSS_CAP, existing=None, log=None):
    ht = getattr(a, 'ht', None)
    n_ht = getattr(a, 'hash_n_read', None)
    if not bases or not folders or ht is None or n_ht is None:
        return []
    pairs = _pairs_of_hash(a, ht, n_ht)
    existing = existing or ()
    matches = []
    done = 0
    try:
        from doctor.mpq import blood_native
        if blood_native.has_library() and not isinstance(existing, (str, bytes)):
            bases_b = [b.encode('utf-8', 'surrogateescape') for b in bases]
            folders_b = [p.encode('utf-8', 'surrogateescape') for p in folders]
            done_b = sorted(set((j.encode('utf-8', 'surrogateescape') if isinstance(j, str) else bytes(j))
                                for j in existing))
            if all(b.isascii() for b in bases_b) and all(b.isascii() for b in folders_b) and \
                    all(b.isascii() for b in done_b):
                r = blood_native.names_scan(pairs, bases_b, folders_b, done_b, cap)
                if r is not None:
                    hits, done = r
                    matches = [(folders[pi] + '\\' if folders[pi] else '') + bases[bi] for pi, bi in hits]
                    if log and done >= cap:
                        log('cross scan: cut at %d pairs (%d folders x %d names)'
                            % (cap, len(folders), len(bases)))
                    return matches
    except Exception:
        matches = []
        done = 0
    from doctor.mpq import mpqlib as M
    batch = []

    def flush():
        enc = [n.encode('utf-8', 'surrogateescape') for n in batch]
        h1, h2 = M.hashstr_batch(enc, 1), M.hashstr_batch(enc, 2)
        matches.extend(n for n, x, y in zip(batch, h1, h2) if (int(x), int(y)) in pairs)
        del batch[:]

    for folder in folders:
        prefix = folder + '\\' if folder else ''
        for b in bases:
            if done >= cap:
                break
            n = prefix + b
            if n.upper() in existing:
                continue
            batch.append(n)
            done += 1
            if len(batch) >= CROSS_BATCH:
                flush()
        if done >= cap:
            break
    if batch:
        flush()
    if log and done >= cap:
        log('cross scan: cut at %d pairs (%d folders x %d names)' % (cap, len(folders), len(bases)))
    return matches


SPACE_SUFFIXES = (' ', '  ')


def with_trailing_space(a, name_list, suffixes=SPACE_SUFFIXES):
    cand = [n.rstrip(' ') + suf for n in name_list if RX_HAS_EXT.search(n.rstrip(' ')) for suf in suffixes]
    return _with_hash_entry(a, cand)


_NUMBERED_SUFFIXES_MEMO = {}
_TOP_CUT_MAX = 10000


def _numbered_suffixes(exts_b):
    hash_key = tuple(exts_b)
    out = _NUMBERED_SUFFIXES_MEMO.get(hash_key)
    if out is None:
        sufs = []
        for e in exts_b:
            sufs.extend(str(i).encode('ascii') + e for i in range(NUMBERED_CAP))
            sufs.extend(('%02d' % i).encode('ascii') + e for i in range(10))
            sufs.extend(('%03d' % i).encode('ascii') + e for i in range(100))
        out = tuple(sorted(set(sufs)))
        if len(_NUMBERED_SUFFIXES_MEMO) >= 8:
            _NUMBERED_SUFFIXES_MEMO.clear()
        _NUMBERED_SUFFIXES_MEMO[hash_key] = out
    return out


class _MaxCand(object):
    __slots__ = ('b', 'pref', 'idx', 'extra')

    def __init__(self, b, pref, idx, extra):
        self.b, self.pref, self.idx, self.extra = b, pref, idx, extra

    def __lt__(self, other):
        if self.b != other.b:
            return self.b > other.b
        return (self.extra, self.idx, self.pref or b'') > (other.extra, other.idx, other.pref or b'')


def _top_kept_candidates(pref_b, exts_b, extras_u, keys_set, k):
    import heapq
    pset = set(pref_b)
    for p in pref_b:
        for cut in (1, 2):
            if len(p) > cut and p[-cut:].isdigit() and p[:-cut] in pset:
                return None
    sufs = _numbered_suffixes(exts_b)
    heap = []
    for p in pref_b:
        heap.append(_MaxCand(p + sufs[-1], p, len(sufs) - 1, False))
    if extras_u:
        heap.append(_MaxCand(extras_u[-1], None, len(extras_u) - 1, True))
    heapq.heapify(heap)
    top, seen = [], set()
    while heap and len(top) < k:
        it = heapq.heappop(heap)
        b = it.b
        if it.extra:
            if it.idx > 0:
                ni = it.idx - 1
                heapq.heappush(heap, _MaxCand(extras_u[ni], None, ni, True))
        elif it.idx > 0:
            ni = it.idx - 1
            heapq.heappush(heap, _MaxCand(it.pref + sufs[ni], it.pref, ni, False))
        if b in seen:
            continue
        seen.add(b)
        if b.upper() in keys_set:
            continue
        top.append(b)
    return top


def _initial_hits_blood(a, pairs, keys_b, extras_b, pref_b, exts_b, cap):
    from doctor.mpq import blood_native
    pref_b = tuple(pref_b)
    exts_b = tuple(exts_b)

    def padded():
        return blood_native.names_initial(pairs, list(keys_b), list(extras_b), list(pref_b), list(exts_b), cap)

    if len(set(exts_b)) != len(exts_b) or any(b'/' in s for s in pref_b):
        return padded()
    pref_exts = tuple(e.encode('ascii') for e in (MODEL_EXT + IMAGE_EXT))
    if exts_b != pref_exts:
        return padded()
    if len(pref_b) * len(exts_b) * 1110 + len(extras_b) > cap + _TOP_CUT_MAX or len(extras_b) > 100000:
        return padded()
    if len(pref_b) * len(exts_b) * 1110 + len(extras_b) > cap:
        pset0 = set(pref_b)
        for p in pref_b:
            for cut in (1, 2):
                if len(p) > cut and p[-cut:].isdigit() and p[:-cut] in pset0:
                    return padded()
    extras_u = sorted(set(x for x in extras_b if x))
    if any(b'/' in x for x in extras_u):
        return padded()
    keys_set = set(keys_b)
    sufs = _numbered_suffixes(exts_b)
    pset = set(pref_b)
    upper_count = {}
    for p in pref_b:
        u = p.upper()
        upper_count[u] = upper_count.get(u, 0) + 1
    upper_exts = tuple(e.upper() for e in exts_b)
    overlap = overlap_skips = extras_skips = 0
    for x in extras_u:
        up = x.upper()
        skip = up in keys_set
        if skip:
            extras_skips += 1
        overlaps = False
        for e in exts_b:
            if x.endswith(e):
                stem = x[:-len(e)]
                n = 0
                while n < len(stem) and n < 3 and 48 <= stem[-1 - n] <= 57:
                    n += 1
                if n and stem[:-n] in pset:
                    overlaps = True
                break
        if overlaps:
            overlap += 1
            if skip:
                overlap_skips += 1
    name_skips = 0
    for c in keys_set:
        for e in upper_exts:
            if c.endswith(e):
                stem = c[:-len(e)]
                n = 0
                while n < len(stem) and n < 3 and 48 <= stem[-1 - n] <= 57:
                    n += 1
                if n:
                    name_skips += upper_count.get(stem[:-n], 0)
                break
    n_unique = len(extras_u) + len(pref_b) * len(sufs) - overlap
    kept = n_unique - (extras_skips + name_skips - overlap_skips)
    cache = getattr(a, '_initial_numeric_hits', None)
    key = (id(pairs), pref_b, exts_b)
    ent = cache.get(key) if isinstance(cache, dict) else None
    if ent is None or ent[0] is not pairs:
        numbered_hits = blood_native.numbered_names(pairs, list(pref_b), list(exts_b))
        if numbered_hits is None:
            return padded()
        ent = (pairs, tuple(numbered_hits))
        if not isinstance(cache, dict):
            cache = {}
        elif len(cache) >= 8:
            cache.clear()
        cache[key] = ent
        try:
            a._initial_numeric_hits = cache
        except (AttributeError, TypeError):
            pass
    numbered_hits = ent[1]
    extras_hits = blood_native.names_initial(pairs, [], extras_u, [], [], 0xFFFFFFFF) if extras_u else []
    if extras_hits is None:
        return None
    hits = set(numbered_hits) | set(extras_hits)
    hits = set(h for h in hits if h.upper() not in keys_set)
    if kept > cap:
        k = kept - cap
        if k > _TOP_CUT_MAX:
            return padded()
        top = _top_kept_candidates(pref_b, exts_b, extras_u, keys_set, k)
        if top is None:
            return padded()
        excluded = set(top)
        hits = set(h for h in hits if h not in excluded)
    return sorted(hits)


def _icons_blood(a, images):
    ht, n_ht = getattr(a, 'ht', None), getattr(a, 'hash_n_read', None)
    if not images or ht is None or n_ht is None:
        return None
    if len(images) * len(ICON_PREFIXES) * len(ICON_FOLDERS) * 2 * 2 > min(TWINS_CAP, DERIVED_LIMIT):
        return None
    for n in images:
        if not isinstance(n, str) or not n.isascii():
            return None
    try:
        from doctor.mpq import blood_native
        if not blood_native.has_library():
            return None
        got = blood_native.icon_names(_sorted_hash_pairs(a, ht, n_ht), [n.encode('ascii') for n in images])
        if got is None:
            return None
        total, hits = got
        return total, [b.decode('ascii') for b in hits]
    except Exception:
        return None


def _derived_memo_key(a, name_list):
    try:
        from doctor.data import memo
        if not getattr(memo, 'folder')():
            return None
        if getattr(type(a), '__module__', '') != 'mpqread' or getattr(a, 'w3xe', None) is not None or \
                getattr(a, 'bitmask', None) is not None:
            return None
        file_path = getattr(a, 'path', None)
        if not file_path or not os.path.isfile(file_path) or len(a.d) != os.path.getsize(file_path):
            return None
        ht, n_ht = getattr(a, 'ht', None), getattr(a, 'hash_n_read', None)
        if ht is None or n_ht is None or len(a.blocks) > 50000 or len(ht) > 200000:
            return None
        import array
        import hashlib
        import zlib
        dig = zlib.crc32(repr((a.h.offset, getattr(a.h, 'hash_pos', None), getattr(a.h, 'block_pos', None),
                               getattr(a, 'hash_n', None), a.hash_n_read, len(a.blocks),
                               getattr(a, 'is_malformed', False))).encode('ascii', 'replace'))
        try:
            htb = memoryview(ht).cast('B')
        except (TypeError, ValueError):
            htb = array.array('I', ht).tobytes()
        dig = zlib.crc32(htb, dig)
        dig = zlib.crc32(repr(a.blocks).encode('ascii', 'replace'), dig)
        h = hashlib.sha1()
        for n in name_list:
            if isinstance(n, bytes):
                h.update(b'b' + n + b'\0')
            else:
                h.update(b's' + n.encode('utf-8', 'surrogateescape') + b'\0')
        archive_key = memo.file_key(file_path, bytes(a.d[:65536]) + bytes(a.d[-65536:]))
        return memo.key('derived', archive_key, len(a.d), dig, h.hexdigest())
    except Exception:
        return None


def derived_names(a, name_list, log=None, crossed=True):
    from doctor.mpq import mpqread
    name_list = list(name_list)
    cache_k = _derived_memo_key(a, name_list) if log is None and crossed else None
    if cache_k is not None:
        try:
            from doctor.data import memo
            v = memo.load('derivados1', cache_k)
            if isinstance(v, dict) and all(isinstance(n, str) and isinstance(b, int) and 0 <= b < len(a.blocks)
                                           for n, b in v.items()):
                return v
        except Exception:
            pass
    _warm_hashes(name_list)
    known = {}
    for n in name_list:
        r = _find_cached(a, n)
        if r:
            known.setdefault(n.replace('/', '\\'), r[1])
    with_name = set(known.values())
    with_name.update(r[1] for r in (_find_cached(a, n) for n in ('(listfile)', '(attributes)', '(signature)')) if r)
    nameless = set(unnamed_blocks(a, with_name))
    if not nameless:
        return {}
    keys = set(n.upper() for n in known)
    models = {}
    from_texts = set()
    text_blocks, held = [], [0]

    def mine(bi, d):
        if d[:4] == b'MDLX':
            models[bi] = (mdx_inner_name(d), sorted(mdx_textures(d)))
        else:
            text_blocks.append(d)
            held[0] += len(d)
            if held[0] >= READ_BATCH_BYTES:
                mine_texts()

    def mine_texts():
        from_texts.update(cited_variants(text_blocks))
        text_blocks.clear()
        held[0] = 0

    nameless_memo = getattr(a, '_derived_without_memo', None)
    if not isinstance(nameless_memo, dict):
        nameless_memo = {}
    to_read = []
    for bi in sorted(nameless):
        bk = tuple(a.blocks[bi]) if bi < len(a.blocks) else None
        ent = nameless_memo.get(bi)
        if ent is not None and ent[0] == bk:
            if ent[1] == 'm':
                models[bi] = ent[2]
            continue
        d = read_unnamed(a, bi, whole=False)
        if not d or d[:4] != b'MDLX' and not (a.blocks[bi][2] <= UNNAMED_TEXT_MAX and
                                              content_matches('x.txt', d[:4096])):
            nameless_memo[bi] = (bk, 'x', None)
            continue
        if a.blocks[bi][3] & mpqread.FLAG_ENCRYPT:
            mine(bi, d)
            if bi in models:
                nameless_memo[bi] = (bk, 'm', models[bi])
        else:
            to_read.append((bi, bk))
    for (bi, bk), (_n, d) in zip(to_read, read_in_batches(a, [(None, bi) for bi, _bk in to_read])):
        if d and not isinstance(d, Exception):
            mine(bi, d)
            if bi in models:
                nameless_memo[bi] = (bk, 'm', models[bi])
    try:
        a._derived_without_memo = nameless_memo
    except (AttributeError, TypeError):
        pass
    mine_texts()
    matches = {}
    tested = set()
    ok_bases, ok_folders = [], []
    seen_bases, seen_folders = set(), set()

    def cross_pair(cited, log=log):
        if not crossed:
            return []
        new_b = [b for b in crossed_bases(cited) if b.upper() not in seen_bases]
        all_p = crossed_folders(list(known) + list(matches))
        new_p = [p for p in all_p if p.upper() not in seen_folders]
        if not new_b and not new_p:
            return []
        seen_bases.update(b.upper() for b in new_b)
        seen_folders.update(p.upper() for p in new_p)
        achou = cross_scan(a, ok_bases + new_b, new_p, existing=keys, log=log)
        achou += cross_scan(a, new_b, ok_folders, existing=keys, log=log)
        achou += with_trailing_space(a, [c for c in cited if c.upper() not in keys])
        ok_bases.extend(new_b)
        ok_folders.extend(new_p)
        return achou

    def try_names(candidates):
        new_c = set(candidates)
        new_c.difference_update(tested)
        cand = sorted(c for c in new_c if c and c.upper() not in keys)[:DERIVED_LIMIT]
        tested.update(cand)
        opens = [c for c in _with_hash_entry(a, cand) if (_find_cached(a, c) or (None, None))[1] in nameless]
        if not opens:
            return []
        accepted, _cat = dictionary_leftovers(a, dict(known, **matches), opens)
        for n in sorted(accepted):
            matches[n] = accepted[n]
            keys.add(n.upper())
            nameless.discard(accepted[n])
        return sorted(accepted)

    def folder(n):
        return n.rsplit('\\', 1)[0] + '\\' if '\\' in n else ''

    cand = []
    for n in known:
        root, ext = os.path.splitext(n.rsplit('\\', 1)[-1])
        if ext.lower() in IMAGE_EXT and not root.upper().startswith('DIS'):
            cand.extend(DISABLED_FOLDER + 'DIS' + root + e for e in IMAGE_EXT)
        if ext.lower() in ('.fdf', '.toc'):
            cand.append(n[:-4] + ('.toc' if ext.lower() == '.fdf' else '.fdf'))
    prefixes = set()
    memo_prefixes = getattr(a, '_prefixes_memo', None)
    if memo_prefixes is None:
        memo_prefixes = {}
        try:
            a._prefixes_memo = memo_prefixes
        except AttributeError:
            memo_prefixes = None
    for n in known:
        if n.lower().rsplit('\\', 1)[-1] in ('war3map.lua', 'war3map.j'):
            try:
                bi = known[n]
                if memo_prefixes is not None and bi in memo_prefixes:
                    prefixes |= memo_prefixes[bi]
                else:
                    p = path_prefixes(a.read(n, bi=bi) or b'')
                    if memo_prefixes is not None:
                        memo_prefixes[bi] = p
                    prefixes |= p
            except Exception:
                pass
    cited = set(from_texts)
    for _inner, textures in models.values():
        cited.update(textures)
    new_ones = None
    try:
        from doctor.mpq import blood_native
        if blood_native.has_library() and getattr(a, 'ht', None) is not None and \
                getattr(a, 'hash_n_read', None) is not None:
            _chaves_l = sorted(k.upper() for k in keys)
            _all_names = list(known) + _chaves_l + list(prefixes) + list(from_texts) + cand
            if all(_s.isascii() for _s in _all_names):
                _pairs_of = _sorted_hash_pairs(a, a.ht, a.hash_n_read)
                _extras = [s.encode('ascii') for s in cand] + [s.encode('ascii') for s in from_texts]
                _hits = _initial_hits_blood(
                    a, _pairs_of, [s.encode('ascii') for s in _chaves_l], _extras,
                    [s.encode('ascii') for s in prefixes],
                    [e.encode('ascii') for e in (MODEL_EXT + IMAGE_EXT)], DERIVED_LIMIT)
                if _hits is not None:
                    _hits = [b.decode('ascii') for b in _hits]
                    _open = [c for c in _hits if (_find_cached(a, c) or (None, None))[1] in nameless]
                    _aceitos, _cat = dictionary_leftovers(a, dict(known, **matches), _open)
                    for n in sorted(_aceitos):
                        matches[n] = _aceitos[n]
                        keys.add(n.upper())
                        nameless.discard(_aceitos[n])
                    new_ones = sorted(_aceitos)
    except Exception:
        new_ones = None
    if new_ones is None:
        cand.extend(numbered(prefixes, MODEL_EXT + IMAGE_EXT))
        cand.extend(from_texts)
        new_ones = try_names(cand)
    new_ones = new_ones + try_names(cross_pair(cited))
    model_folders = set(IMPORTED_FOLDERS) | set(folder(n) for n in known if n.lower().endswith(MODEL_EXT))
    round_num = 0
    new_cited = set()
    while True:
        round_num += 1
        cand = []
        for bi, (inner, textures) in sorted(models.items()):
            if bi not in nameless:
                continue
            folders = model_folders | set(folder(t) for t in textures)
            by_textures = {os.path.splitext(t.rsplit('\\', 1)[-1])[0] for t in textures}
            for base in sorted(({inner, inner.replace(' ', ''), inner.replace(' ', '_')} | by_textures) - {''}):
                for p in sorted(folders):
                    cand.append(p + base + '.mdx')
                    if not base.upper().endswith('_PORTRAIT'):
                        cand.append(p + base + '_Portrait.mdx')
        visited = set()
        for _inner, textures in models.values():
            for t in textures:
                if t in visited:
                    continue
                visited.add(t)
                cand.extend(variants(t))
                cand.extend(p + t.rsplit('\\', 1)[-1] for p in IMPORTED_FOLDERS)
        for n in new_ones:
            if os.path.splitext(n)[1].lower() not in EXT_TO_MINE:
                continue
            try:
                d = a.read(n, bi=matches[n])
            except Exception:
                continue
            for c in mine_bytes((d or b'')[:16 * 1048576]):
                cand.extend(variants(c))
                new_cited.add(c)
        new_ones = try_names(cand)
        new_ones = new_ones + try_names(cross_pair(new_cited))
        new_cited = set()
        if log:
            log('unnamed, round %d: %d candidates, +%d (total %d, %d left)' % (round_num, len(set(cand)), len(new_ones),
                                                                                  len(matches), len(nameless)))
        if not new_ones:
            break
    images = sorted(n for n in list(known) + list(matches) if n.lower().endswith(IMAGE_EXT))
    seen_g = set()
    while images and nameless:
        if len(images) * len(ICON_PREFIXES) * len(ICON_FOLDERS) * 2 > TWINS_CAP:
            images = [n for n in images if _looks_like_icon(n)]
        fast_path = _icons_blood(a, images)
        if fast_path is not None:
            n_gem, twin = fast_path
            total_gem = n_gem
            seen_g.update(images)
            gained = try_names(twin)
        else:
            twin = []
            for n in images:
                twin.extend(icon_twins(n))
            total_gem = len(twin)
            seen_g.update(images)
            gained = try_names(twin[:TWINS_CAP])
        if log:
            log('unnamed, icon twins: %d candidates, +%d (total %d, %d left)' % (total_gem, len(gained),
                                                                                       len(matches), len(nameless)))
        images = sorted(n for n in gained if n not in seen_g)
    if cache_k is not None:
        try:
            from doctor.data import memo
            memo.save('derivados1', cache_k, matches)
        except Exception:
            pass
    return matches


RX_TGA_TYPE = frozenset((1, 2, 3, 9, 10, 11))
DEEP_CEILING = 30000000
DEEP_CEILING_PY = 2000000
DEEP_STEM_MAX = 80
DEEP_MINE_MAX = 16 << 20


def extensions_of_content(d):
    if not d:
        return ()
    if d[:4] == b'MDLX':
        return ('.mdx',)
    if d[:4] in (b'BLP1', b'BLP2', b'BLX1'):
        return ('.blp',)
    if d[:4] == b'DDS ':
        return ('.dds',)
    if d[:4] == b'RIFF':
        return ('.wav',) if d[8:12] == b'WAVE' else (('.webp', '.blp') if d[8:12] == b'WEBP' else ())
    if d[:4] == b'OggS':
        return ('.ogg',)
    if d[:4] == b'fLaC':
        return ('.flac',)
    if d[:3] == b'ID3':
        return ('.mp3', '.flac', '.wav')
    if d[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2', b'\xff\xfa'):
        return ('.mp3',)
    if d[:4] == b'FORM':
        return ('.aif', '.aiff')
    if d[:4] == b'wOFF':
        return ('.woff',)
    if d[:3] == b'\xff\xd8\xff':
        return ('.jpg', '.jpeg')
    if d[:4] == b'\x89PNG':
        return ('.png',)
    if d[:6] in (b'GIF87a', b'GIF89a'):
        return ('.gif',)
    if d[:4] == b'HM3W':
        return ('.w3x', '.w3m')
    if d[:4] == b'W3do':
        return ('.doo',)
    if d[:4] == b'W3E!':
        return ('.w3e',)
    if d[:4] == b'MP3W':
        return ('.wpm',)
    if d[:2] == b'MZ':
        return ()
    body_text = content_matches('x.txt', d[:4096])
    if not body_text:
        if len(d) >= 18 and d[1] in (0, 1) and d[2] in RX_TGA_TYPE and d[16] in (8, 15, 16, 24, 32):
            w, h = struct.unpack_from('<HH', d, 12)
            if 0 < w <= 8192 and 0 < h <= 8192:
                return ('.tga',)
        return ()
    header = d[:4096]
    if header.startswith(b'ID;'):
        return ('.slk',)
    if re.search(rb'(?m)^\s*(?:Version\s*\{|Model\s+"|Textures\s+\d+\s*\{)', header):
        return ('.mdl',)
    if re.search(rb'(?m)^\s*(?:constant\s+)?function\s+\w+\s+takes\b|^\s*globals\s*$|^\s*endfunction\b', header):
        return ('.j', '.ai')
    if re.search(rb'(?m)^\s*(?:local\s+\w|require\s*[\(\'"]|return\s+\w|end\s*$)', header) or b'--[[' in header:
        return ('.lua',)
    if re.search(rb'(?m)^\s*(?:Frame|IncludeFile|StringList)\s', header):
        return ('.fdf',)
    if re.search(rb'(?mi)^[^\r\n]+\.fdf\s*$', header):
        return ('.toc',)
    if re.search(rb'(?m)^\s*\[[^\]\r\n]+\]\s*$', header):
        return ('.txt', '.ini')
    return ('.txt',)


def stems(name_list):
    seen = {}
    for n in name_list:
        b = n.replace('/', '\\').rsplit('\\', 1)[-1].strip()
        r = RX_HAS_EXT.sub('', b) if RX_HAS_EXT.search(b) else b
        if r and len(r) <= DEEP_STEM_MAX and not any(ord(c) < 32 for c in r):
            seen.setdefault(r.upper(), r)
    return [seen[k] for k in sorted(seen)]


def _unnamed_pairs(a, nameless):
    ht, n_ht = getattr(a, 'ht', None), getattr(a, 'hash_n_read', None)
    if ht is None or n_ht is None:
        return set()
    return set((ht[4 * i], ht[4 * i + 1]) for i in range(n_ht)
               if ht[4 * i + 3] < 0xFFFFFFFE and (ht[4 * i + 3] & 0x0FFFFFFF) in nameless)


def deep_scan(a, known, nameless, cited=(), log=None, native=True):
    nameless = set(nameless)
    if not nameless:
        return {}
    expected = {}
    for bi in sorted(nameless):
        e = extensions_of_content(read_unnamed(a, bi, whole=False) or b'')
        if e:
            expected[bi] = e
    if not expected:
        return {}
    exts = []
    for e in expected.values():
        exts.extend(x for x in e if x not in exts)
    pairs = _unnamed_pairs(a, set(expected))
    if not pairs:
        return {}
    sources = set(n.replace('/', '\\') for n in known) | set(cited)
    for n, d in read_in_batches(a, [(n, bi) for n, bi in sorted(known.items())
                                    if os.path.splitext(n)[1].lower() in EXT_TO_MINE]):
        if isinstance(d, Exception):
            continue
        d = (d or b'')[:DEEP_MINE_MAX]
        sources |= mine_bytes(d)
        if n.lower().rsplit('\\', 1)[-1] in ('war3map.j', 'war3map.lua'):
            sources |= path_prefixes(d)
    stems_n = stems(sources)
    folders = [p + '\\' if p else '' for p in crossed_folders(list(known))]
    product = len(folders) * len(stems_n) * len(exts)
    cand = []
    search_names = None
    native_done = False
    if native:
        try:
            from doctor.script import jass_native
            search_names = jass_native.load_names()
        except Exception:
            search_names = None
    if search_names is not None and product <= DEEP_CEILING:
        enc = [[s.encode('utf-8', 'surrogateescape') for s in lst] for lst in (folders, stems_n, exts)]
        r = search_names(enc[0], enc[1], enc[2], pairs)
        if r is not None:
            native_done = True
            cand = [folders[i] + stems_n[j] + exts[k] for i, j, k, _r in sorted(r)]
    if not native_done:
        from doctor.mpq import mpqlib as M
        done = 0
        batch = []

        def flush():
            enc = [n.encode('utf-8', 'surrogateescape') for n in batch]
            h1, h2 = M.hashstr_batch(enc, 1), M.hashstr_batch(enc, 2)
            cand.extend(n for n, x, y in zip(batch, h1, h2) if (int(x), int(y)) in pairs)
            del batch[:]

        for e in exts:
            for p in folders:
                for rr in stems_n:
                    if done >= DEEP_CEILING_PY:
                        break
                    batch.append(p + rr + e)
                    done += 1
                    if len(batch) >= CROSS_BATCH:
                        flush()
        if batch:
            flush()
        if log and done >= DEEP_CEILING_PY:
            log('deep scan: cut at %d names (%d folders x %d stems x %d extensions)'
                % (done, len(folders), len(stems_n), len(exts)))
    good = []
    for n in cand:
        r = _find_cached(a, n)
        if r and r[1] in expected and os.path.splitext(n)[1].lower() in expected[r[1]]:
            good.append(n)
    if not good:
        if log:
            log('deep scan: %d folders x %d stems x %d extensions, 0 names (%d left)'
                % (len(folders), len(stems_n), len(exts), len(nameless)))
        return {}
    accepted, _cat = dictionary_leftovers(a, dict(known), sorted(set(good)))
    matches = dict((n, bi) for n, bi in accepted.items() if bi in nameless)
    if log:
        log(
            'deep scan: %d folders x %d stems x %d extensions, +%d names (%d left)'
            % (len(folders), len(stems_n), len(exts), len(set(matches.values())), len(nameless - set(matches.values())))
        )
    return matches


def index_names_for_nameless(a, name_list, index_=None):
    comment = set()
    closure = {}
    _initial_names = list(name_list) + ['(listfile)', '(attributes)', '(signature)']
    _warm_hashes(_initial_names)
    for n in _initial_names:
        r = _find_cached(a, n)
        if r:
            comment.add(r[1])
            if not n.startswith('('):
                closure.setdefault(n, r[1])
    nameless = [bi for bi in unnamed_blocks(a, comment) if a.blocks[bi][2]]
    if len(nameless) >= 2 and hasattr(a, 'validate_batch'):
        a.validate_batch([(bi, None) for bi in nameless])
    nameless = set(bi for bi in nameless if a.validate(bi)[0] == 'ok')
    if not nameless:
        return {}
    if index_ is None:
        index_ = load_big()
    if index_ is None:
        return {}
    hash_entries = {}
    ht, n_ht = a.ht, a.hash_n_read
    for i in range(n_ht):
        b = ht[4 * i + 3]
        if b < 0xFFFFFFFE and (b & 0x0FFFFFFF) in nameless:
            hash_entries.setdefault(b & 0x0FFFFFFF, []).append((ht[4 * i], ht[4 * i + 1]))
    pairs = sorted((p[0], bi) for bi, p in hash_entries.items() if len(p) == 1)
    if not pairs:
        return {}
    idx = index_.lookup_batch([p[0][0] for p in pairs], [p[0][1] for p in pairs])
    cand = [index_.fname(int(i)).replace('/', '\\') for i in idx if int(i) >= 0]
    if not cand:
        return {}
    accepted, _cat = dictionary_leftovers(a, closure, sorted(cand))
    return dict((n, bi) for n, bi in accepted.items() if bi in nameless)


def full_closure(a, seeds=None, log=None, deep=True):
    closure = referenced_closure(a, seeds, log)
    for n, bi in sorted(derived_names(a, closure, log).items()):
        closure.setdefault(n, bi)
    if deep:
        with_name = set(closure.values())
        with_name.update(r[1] for r in (_find_cached(a, n) for n in ('(listfile)', '(attributes)', '(signature)')) if r)
        nameless = unnamed_blocks(a, with_name)
        if nameless:
            for n, bi in sorted(deep_scan(a, closure, nameless, log=log).items()):
                if bi not in with_name:
                    closure.setdefault(n, bi)
                    with_name.add(bi)
    return closure


BASE_NAMES = (
    'war3map.j', 'war3map.lua', 'war3map.w3i', 'war3map.wts', 'war3map.wtg',
    'war3map.wct', 'war3map.w3e', 'war3map.w3a', 'war3map.w3b', 'war3map.w3d',
    'war3map.w3h', 'war3map.w3q', 'war3map.w3t', 'war3map.w3u', 'war3map.w3c',
    'war3map.w3s', 'war3map.w3r', 'war3map.wpm', 'war3map.doo', 'war3map.shd',
    'war3map.mmp', 'war3map.imp', 'war3mapMisc.txt', 'war3mapSkin.txt',
    'war3mapExtra.txt', 'war3MapUnits.doo', 'war3mapMap.blp', 'war3mapPreview.tga',
    'war3mapSkin.w3u', 'war3mapSkin.w3t', 'war3mapSkin.w3a', 'war3mapSkin.w3b', 'war3mapSkin.w3d', 'war3mapSkin.w3h',
    'war3mapSkin.w3q',
    'conversation.json', 'war3map.w3l', 'war3mapPostProcessing.txt', 'war3map.w3grp', 'war3map.soundasset',
)

GAME_NAMES = tuple(
    [
        'Scripts\\Blizzard.j',
        'Scripts\\common.j',
        'Units\\MiscData.txt',
        'Units\\MiscGame.txt',
        'UI\\MiscData.txt',
        'Doodads\\Doodads.slk',
    ]
    + [
        'Units\\%s.slk' % n
        for n in (
            'UnitData',
            'UnitUI',
            'UnitBalance',
            'UnitAbilities',
            'UnitWeapons',
            'ItemData',
            'AbilityData',
            'AbilityBuffData',
            'UpgradeData',
            'DestructableData',
        )
    ]
    + [
        'Units\\%s%s%s.txt' % (r, t, s)
        for r in ('Campaign', 'Human', 'Orc', 'Undead', 'NightElf', 'Neutral')
        for t in ('Unit', 'Ability', 'Upgrade')
        for s in ('Func', 'Strings')
    ]
    + [
        'Units\\%s.txt' % n
        for n in (
            'ItemFunc',
            'ItemStrings',
            'ItemAbilityFunc',
            'ItemAbilityStrings',
            'CommonAbilityFunc',
            'CommonAbilityStrings',
            'CommandFunc',
            'CommandStrings',
        )
    ]
    + ['Units\\%sSkin.txt' % n for n in ('Unit', 'Item', 'Ability', 'Upgrade', 'Destructable')]
    + ['Doodads\\DoodadSkins.txt']
)

_TERRAIN = {
    'Ashenvale': 'Ashen_Cliff0 Ashen_Cliff1 Ashen_Dirt Ashen_DirtGrass Ashen_DirtRough Ashen_Grass Ashen_GrassLumpy  '
        'Ashen_leaves Ashen_Rock Ashen_Vines',
    'Barrens': 'Barrens_Cliff0 Barrens_Cliff1 Barrens_Desert Barrens_DesertDark Barrens_Dirt Barrens_DirtGrass  '
        'Barrens_DirtRough Barrens_Grass Barrens_Pebbles Barrens_Rock',
    'BlackCitadel': 'Citadel_Cliff0 Citadel_Cliff1 Citadel_DarkTiles Citadel_Dirt Citadel_DirtLight  '
        'Citadel_FlatStones Citadel_LargeBricks Citadel_RoughDirt Citadel_SmallBricks Citadel_SquareTiles',
    'Cityscape': 'City_BlackMarble City_BrickTiles City_Dirt City_DirtRough City_Grass City_GrassTrim  '
        'City_RoundTiles City_SquareTiles City_WhiteMarble',
    'CityScape': 'City_Cliff0 City_Cliff1',
    'CityscapeRuins': 'Cruins_BlackMarble Cruins_BrickTiles Cruins_Cliff0 Cruins_Cliff1 Cruins_Dirt  '
        'Cruins_DirtRough Cruins_Grass Cruins_GrassTrim Cruins_RoundTiles Cruins_SquareTiles Cruins_WhiteMarble',
    'Dalaran': 'Dalaran_BlackMarble Dalaran_BrickTiles Dalaran_Cliff0 Dalaran_Cliff1 Dalaran_Dirt Dalaran_DirtRough  '
        'Dalaran_Grass Dalaran_GrassTrim Dalaran_RoundTiles Dalaran_SquareTiles Dalaran_WhiteMarble',
    'DalaranRuins': 'DRuins_BlackMarble DRuins_BrickTiles DRuins_Cliff0 DRuins_Cliff1 DRuins_Dirt DRuins_DirtRough  '
        'DRuins_Grass DRuins_GrassTrim DRuins_RoundTiles DRuins_SquareTiles DRuins_WhiteMarble',
    'Dungeon2': 'GBrick GCliff0 GCliff1 GDarkRocks GDirt GGreyStones GLava GLavaCracks GRedStones GSquareTiles',
    'Dungeon': 'Cave_Brick Cave_Cliff0 Cave_Cliff1 Cave_DarkRocks Cave_Dirt Cave_GreyStones Cave_Lava  '
        'Cave_LavaCracks Cave_RedStones Cave_SquareTiles',
    'Felwood': 'Felwood_Cliff0 Felwood_Cliff1 Felwood_Dirt Felwood_DirtRough Felwood_Grass Felwood_Leaves  '
        'Felwood_Poison Felwood_Rock Felwood_Vines',
    'Icecrown': 'Ice_BlackBricks Ice_BlackSquares Ice_Cliff0 Ice_Cliff1 Ice_DarkIce Ice_Dirt Ice_DirtRough Ice_Ice  '
        'Ice_RuneBricks Ice_Snow Ice_TiledBricks',
    'LordaeronCapital': 'Lordc_BlueMarble Lordc_BrickTiles Lordc_Cliff0 Lordc_Cliff1 Lordc_CobbleTiles  '
        'Lordc_DiamondTiles Lordc_Dirt Lordc_DirtRough Lordc_Grass Lordc_GrassTrim Lordc_RedMarble Lordc_RoundTiles '
        'Lordc_SlabBricks Lordc_SquareTiles Lordc_WhiteMarble',
    'LordaeronCapitalRuins': 'LordCruins_BlueMarble LordCruins_BrickTiles LordCruins_Cliff0 LordCruins_Cliff1  '
        'LordCruins_CobbleTiles LordCruins_DiamondTiles LordCruins_Dirt LordCruins_DirtRough LordCruins_Grass '
        'LordCruins_GrassTrim LordCruins_RedMarble LordCruins_RoundTiles LordCruins_SlabBricks '
        'LordCruins_SquareTiles LordCruins_WhiteMarble',
    'LordaeronFall': 'Lordf_Cliff0 Lordf_Cliff1 Lordf_Dirt Lordf_DirtGrass Lordf_DirtRough Lordf_Grass  '
        'Lordf_GrassDark Lordf_Rock',
    'LordaeronSummer': 'Lords_Cliff0 Lords_Cliff1 Lords_Dirt Lords_DirtGrass Lords_DirtRough Lords_Grass  '
        'Lords_GrassDark Lords_Rock',
    'LordaeronWinter': 'Lordw_Cliff0 Lordw_Cliff1 Lordw_Dirt Lordw_DirtRough Lordw_Grass Lordw_Rock Lordw_Snow  '
        'Lordw_SnowGrass',
    'Misc': 'alpha Alpha_Cliff0 misc_CharredEarth misc_ScorchedEarth',
    'Northrend': 'North_Cliff0 North_Cliff1 North_dirt North_dirtdark North_Grass North_ice North_rock North_Snow  '
        'North_SnowRock',
    'Outland': 'Outland_Abyss Outland_Cliff0 Outland_Cliff1 Outland_Dirt Outland_DirtCracked Outland_DirtLight  '
        'Outland_FlatStones Outland_FlatStonesLight Outland_Rock Outland_RoughDirt',
    'Ruins': 'Ruins_Cliff0 Ruins_Cliff1 Ruins_Dirt Ruins_DirtGrass Ruins_DirtRough Ruins_Grass Ruins_GrassDark  '
        'Ruins_LargeBricks Ruins_RoundTiles Ruins_Sand Ruins_SmallBricks',
    'Undercity': 'UC_BrickTiles UC_BrokenMarble UC_CircularTiles UC_Cliff0 UC_Cliff1 UC_Dirt UC_Dirt_rough  '
        'UC_GlyphBricks UC_Naxx_BrickTiles UC_Naxx_MetalTiles UC_SewerBricks',
    'Village': 'Village_Cliff0 Village_Cliff1 Village_CobblePath Village_Crops Village_Dirt Village_DirtRough  '
        'Village_GrassShort Village_GrassThick Village_Rocks Village_StonePath',
    'VillageFall': 'VillageFall_CobblePath VillageFall_Crops VillageFall_Dirt VillageFall_DirtRough  '
        'VillageFall_GrassShort VillageFall_GrassThick VillageFall_Rocks VillageFall_StonePath VillagFall_Cliff0 '
        'VillagFall_Cliff1',
}
TERRAIN_TEXTURES = tuple('TerrainArt\\%s\\%s.blp' % (folder, fname) for folder, name_list in sorted(_TERRAIN.items())
                         for fname in name_list.split())

