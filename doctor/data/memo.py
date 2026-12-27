# The disk cache of the Doctor: the file names of a map, the game file tree and the parsed game tables, kept while the files do not change.
import array
import collections.abc
import hashlib
import os
import pickle
import re
import struct
import time


PREFIX = 'devos_'
KEEP_DAYS = 30
SWEEP_ABOVE = 600
_SWEPT = []

_CASC_MAGIC = b'DCASC001'
_CASC_VERSION = 1
_CASC_SECTIONS = 18
_RX_LAYER = re.compile(r'\Awar3\.w3mod:(?:(?:_locales\\)?[^\\:]+\.w3mod:)*')


def default_folder():
    if os.name == 'nt':
        import tempfile
        return os.path.join(tempfile.gettempdir(), 'devos_map_doctor_ui')
    base = os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache')
    return os.path.join(base, 'DevosMapDoctor', 'ui')


def folder():
    p = os.environ.get('DOCTOR_CACHE')
    if not p:
        return None
    try:
        os.makedirs(p, exist_ok=True)
    except OSError:
        return None
    return p


def key(*parts):
    h = hashlib.sha1()
    for x in parts:
        if isinstance(x, bytes):
            h.update(b'b' + x)
        else:
            h.update(repr(x).encode('utf-8', 'surrogateescape'))
        h.update(b'\0')
    return h.hexdigest()[:24]


def file_key(path, sample=None):
    st = os.stat(path)
    return key(os.path.abspath(path).lower(), st.st_size, st.st_mtime_ns, st.st_ctime_ns, sample)


def _path(kind, k):
    base = folder()
    if base is None:
        return None
    return os.path.join(base, '%s%s_%s.pickle' % (PREFIX, kind, k))


class _CascTree(object):
    __slots__ = ('d', 'n_keys', 'n_spans', 'n_ind', 'n_ind_entries', 'n_shorts', 'flags', '_abs', '_arrs',
                 '_keys_list', '_shorts_list', '_shorts_set', '_shorts_dict', '_lookup', '_nlookup', 'file_',
                 'index_')

    def __init__(self, d, hdr, abs_secs):
        self.d = d
        self._abs = abs_secs
        self._arrs = [None] * _CASC_SECTIONS
        (self.n_keys, self.n_spans, self.n_ind, self.n_ind_entries, self.n_shorts, self.flags) = hdr
        self._keys_list = None
        self._shorts_list = None
        self._shorts_set = None
        self._shorts_dict = None
        self._lookup = None
        self._nlookup = 0
        self.arq = _CascArquivos(self)
        self.indice = _CascIndice(self)

    def blob(self, i):
        p, n = self._abs[i]
        return self.d[p:p + n]

    def sub(self, i, a, b):
        p, _n = self._abs[i]
        return self.d[p + a:p + b]

    def arr(self, i, typ):
        a = self._arrs[i]
        if a is None:
            a = array.array(typ)
            a.frombytes(self.blob(i))
            self._arrs[i] = a
        return a


class _CascArquivos(collections.abc.Mapping):
    __slots__ = ('t', '_c')

    def __init__(self, t):
        self.t = t
        self._c = None

    def _prep(self):
        t = self.t
        same = bool(t.flags & 1)
        c = (t.arr(5, 'I'), t.arr(6, 'I'), t.arr(7, 'I'), t._abs[8][0], t.d, same,
             None if same else t.arr(3, 'I'), t._abs[2][0])
        self._c = c
        return c

    def __len__(self):
        return self.t.n_keys

    def _keys(self):
        t = self.t
        ks = t._keys_list
        if ks is None:
            s = t.blob(0).decode('utf-8', 'surrogateescape')
            ks = s.split('\0')
            if ks and ks[-1] == '':
                ks.pop()
            t._keys_list = ks
        return ks

    def __iter__(self):
        return iter(self._keys())

    def key_at(self, i):
        t = self.t
        ks = t._keys_list
        if ks is not None:
            return ks[i]
        offs = t.arr(1, 'I')
        return t.sub(0, offs[i], offs[i + 1] - 1).decode('utf-8', 'surrogateescape')

    def _find(self, key):
        t = self.t
        if t._lookup is not None:
            return t._lookup.get(key, -1)
        kb = key.encode('utf-8', 'surrogateescape')
        offs = t.arr(1, 'I')
        arr = t.arr(4, 'I')
        d = t.d
        bp = t._abs[0][0]
        lo, hi = 0, t.n_keys - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            oi = arr[mid]
            a = bp + offs[oi]
            b = bp + offs[oi + 1] - 1
            if d[a:b] < kb:
                lo = mid + 1
            elif d[a:b] > kb:
                hi = mid - 1
            else:
                return oi
        return -1

    def _check_lookup(self):
        t = self.t
        t._nlookup += 1
        if t._nlookup == 64:
            ks = self._keys()
            t._lookup = {k: i for i, k in enumerate(ks)}

    def __contains__(self, key):
        if not isinstance(key, str):
            return False
        t = self.t
        if t._lookup is not None:
            return key in t._lookup
        i = self._find(key)
        self._check_lookup()
        return i >= 0

    def __getitem__(self, key):
        if not isinstance(key, str):
            raise KeyError(key)
        t = self.t
        if t._lookup is not None:
            i = t._lookup.get(key, -1)
        else:
            i = self._find(key)
            self._check_lookup()
        if i < 0:
            raise KeyError(key)
        return self._val(i, key)

    def get(self, key, default=None):
        if not isinstance(key, str):
            return default
        t = self.t
        if t._lookup is not None:
            i = t._lookup.get(key)
            return default if i is None else self._val(i, key)
        i = self._find(key)
        if i < 0:
            return default
        self._check_lookup()
        return self._val(i, key)

    def _val(self, i, orig=None):
        t = self.t
        c = self._c
        if c is None:
            c = self._prep()
        so, offa, tama, ebp, d, same, ooffs, obp = c
        if same:
            if orig is None:
                orig = self.key_at(i)
        else:
            orig = d[obp + ooffs[i]:obp + ooffs[i + 1] - 1].decode('utf-8', 'surrogateescape')
        s0, s1 = so[i], so[i + 1]
        if s1 - s0 == 1:
            return (orig, [(offa[s0], tama[s0], d[ebp + s0 * 9:ebp + s0 * 9 + 9])])
        if s1 == s0:
            return (orig, [])
        return (orig, [(offa[j], tama[j], d[ebp + j * 9:ebp + j * 9 + 9]) for j in range(s0, s1)])

    def _value_at(self, i):
        return self._val(i)

    def items(self):
        t = self.t
        ks = self._keys()
        c = self._c
        if c is None:
            c = self._prep()
        so, offa, tama, ebp, d, same, ooffs, obp = c
        if same:
            for i, k in enumerate(ks):
                s0, s1 = so[i], so[i + 1]
                if s1 - s0 == 1:
                    yield (k, (k, [(offa[s0], tama[s0], d[ebp + s0 * 9:ebp + s0 * 9 + 9])]))
                elif s1 == s0:
                    yield (k, (k, []))
                else:
                    yield (k, (k, [(offa[j], tama[j], d[ebp + j * 9:ebp + j * 9 + 9])
                                   for j in range(s0, s1)]))
        else:
            for i, k in enumerate(ks):
                orig = d[obp + ooffs[i]:obp + ooffs[i + 1] - 1].decode('utf-8', 'surrogateescape')
                yield (k, self._val(i, orig))

    def values(self):
        for i in range(self.t.n_keys):
            yield self._val(i)

    def game_view(self):
        return _CascGameView(self.t)


class _CascGameView(object):
    __slots__ = ('t',)

    def __init__(self, t):
        self.t = t

    def _shorts(self):
        t = self.t
        if t._shorts_list is None:
            s = t.blob(9).decode('utf-8', 'surrogateescape')
            lst = s.split('\0')
            if lst and lst[-1] == '':
                lst.pop()
            t._shorts_list = lst
        return t._shorts_list

    def _short_set(self):
        t = self.t
        if t._shorts_set is None:
            t._shorts_set = set(self._shorts())
        return t._shorts_set

    def _short_dict(self):
        t = self.t
        if t._shorts_dict is None:
            t._shorts_dict = dict((s, i) for i, s in enumerate(self._shorts()))
        return t._shorts_dict

    def names(self):
        return set(self._short_set())

    def has(self, short):
        return short in self._short_set()

    def glob(self, ext):
        return sorted(s for s in self._shorts() if s.endswith(ext))

    def keys(self, short):
        pos = self._short_dict().get(short)
        if pos is None:
            return []
        t = self.t
        st = t.arr(10, 'I')
        ka = t.arr(11, 'I')
        ko = t.arr(1, 'I')
        s0, s1 = st[pos], st[pos + 1]
        bp = t._abs[0][0]
        d = t.d
        out = []
        for p in range(s0, s1):
            ki = ka[p]
            out.append(d[bp + ko[ki]:bp + ko[ki + 1] - 1].decode('utf-8', 'surrogateescape'))
        return out


class _CascIndice(collections.abc.Mapping):
    __slots__ = ('t',)

    def __init__(self, t):
        self.t = t

    def __len__(self):
        return self.t.n_ind

    def _keys(self):
        b = self.t.blob(12)
        return [b[i:i + 9] for i in range(0, len(b), 9)]

    def __iter__(self):
        return iter(self._keys())

    def _find(self, key):
        if not isinstance(key, bytes) or len(key) != 9:
            return -1
        t = self.t
        arr = t.arr(17, 'I')
        d = t.d
        bp = t._abs[12][0]
        lo, hi = 0, t.n_ind - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            oi = arr[mid]
            a = bp + oi * 9
            b = d[a:a + 9]
            if b < key:
                lo = mid + 1
            elif b > key:
                hi = mid - 1
            else:
                return oi
        return -1

    def __contains__(self, key):
        if isinstance(key, bytearray):
            key = bytes(key)
        return self._find(key) >= 0

    def __getitem__(self, key):
        if isinstance(key, bytearray):
            key = bytes(key)
        i = self._find(key)
        if i < 0:
            raise KeyError(key)
        return self._value_at(i)

    def get(self, key, default=None):
        if isinstance(key, bytearray):
            key = bytes(key)
        if not isinstance(key, bytes):
            return default
        i = self._find(key)
        return self._value_at(i) if i >= 0 else default

    def _value_at(self, i):
        t = self.t
        st = t.arr(13, 'I')
        s0, s1 = st[i], st[i + 1]
        if s1 == s0:
            return []
        aa = t.arr(14, 'I')
        oa = t.arr(15, 'Q')
        ta = t.arr(16, 'Q')
        if s1 - s0 == 1:
            return [(aa[s0], oa[s0], ta[s0])]
        return [(aa[j], oa[j], ta[j]) for j in range(s0, s1)]

    def items(self):
        b = self.t.blob(12)
        for i in range(self.t.n_ind):
            yield (b[i * 9:i * 9 + 9], self._value_at(i))

    def values(self):
        for i in range(self.t.n_ind):
            yield self._value_at(i)


def _casc_encode(value):
    if not (isinstance(value, tuple) and len(value) == 2):
        return None
    indice, arquivos = value
    if not isinstance(indice, dict) or not isinstance(arquivos, dict):
        return None
    n_keys = len(arquivos)
    n_ind = len(indice)
    keys = list(arquivos.keys())
    kbs = []
    koffs = array.array('I', [0])
    s = 0
    origs = []
    same = True
    span_starts = array.array('I', [0])
    span_off = array.array('I')
    span_tam = array.array('I')
    ek = bytearray()
    ns = 0
    all_single = True
    for k in keys:
        if not isinstance(k, str):
            return None
        b = k.encode('utf-8', 'surrogateescape')
        if b'\0' in b:
            return None
        kbs.append(b)
        s += len(b) + 1
        koffs.append(s)
        if s > 0xffffffff:
            return None
        v = arquivos[k]
        if not (isinstance(v, tuple) and len(v) == 2):
            return None
        orig, spans = v
        if not isinstance(orig, str):
            return None
        origs.append(orig)
        if orig != k:
            same = False
        if not isinstance(spans, (list, tuple)):
            return None
        if len(spans) != 1:
            all_single = False
        for sp in spans:
            if not (isinstance(sp, tuple) and len(sp) == 3):
                return None
            off, tam, e = sp
            if type(off) is not int or type(tam) is not int:
                return None
            if not (isinstance(e, bytes) and len(e) == 9):
                return None
            if off < 0 or tam < 0 or off > 0xffffffff or tam > 0xffffffff:
                return None
            span_off.append(off)
            span_tam.append(tam)
            ek += e
            ns += 1
        span_starts.append(ns)
    keys_blob = b'\0'.join(kbs)
    if same:
        orig_blob = b''
        ooffs = array.array('I', [0])
    else:
        obbs = []
        ooffs = array.array('I', [0])
        so = 0
        for orig in origs:
            b = orig.encode('utf-8', 'surrogateescape')
            if b'\0' in b:
                return None
            obbs.append(b)
            so += len(b) + 1
            ooffs.append(so)
            if so > 0xffffffff:
                return None
        orig_blob = b'\0'.join(obbs)
    sorted_to_orig = array.array('I', sorted(range(n_keys), key=kbs.__getitem__))
    shorts = []
    seen = {}
    ends = {}
    sidx = array.array('I')
    for k in keys:
        head = k[:k.rfind('.w3mod:') + 7]
        end = ends.get(head)
        if end is None:
            m = _RX_LAYER.match(head)
            end = ends[head] = m.end() if m else 0
        sh = k[end:]
        i = seen.get(sh)
        if i is None:
            i = len(shorts)
            seen[sh] = i
            shorts.append(sh)
        sidx.append(i)
    n_shorts = len(shorts)
    for sh in shorts:
        if '\0' in sh:
            return None
    shorts_blob = '\0'.join(shorts).encode('utf-8', 'surrogateescape')
    scounts = [0] * n_shorts
    for i in sidx:
        scounts[i] += 1
    shorts_starts = array.array('I', [0])
    tot = 0
    for c in scounts:
        tot += c
        shorts_starts.append(tot)
    pos = list(shorts_starts[:-1])
    shorts_keys = array.array('I', [0]) * n_keys
    for ki, si in enumerate(sidx):
        shorts_keys[pos[si]] = ki
        pos[si] += 1
    ikeys = list(indice.keys())
    for k in ikeys:
        if not (isinstance(k, bytes) and len(k) == 9):
            return None
    ind_keys = b''.join(ikeys)
    ind_starts = array.array('I', [0])
    ind_arq = array.array('I')
    ind_off = array.array('Q')
    ind_tam = array.array('Q')
    ne = 0
    for k in ikeys:
        vals = indice[k]
        if not isinstance(vals, (list, tuple)):
            return None
        for it in vals:
            if not (isinstance(it, tuple) and len(it) == 3):
                return None
            a, o, tam = it
            if type(a) is not int or type(o) is not int or type(tam) is not int:
                return None
            if a < 0 or o < 0 or tam < 0 or a > 0xffffffff:
                return None
            ind_arq.append(a)
            ind_off.append(o)
            ind_tam.append(tam)
            ne += 1
        ind_starts.append(ne)
    ind_sorted = array.array('I', sorted(range(n_ind), key=ikeys.__getitem__))
    secs = [keys_blob, koffs.tobytes(), orig_blob, ooffs.tobytes(), sorted_to_orig.tobytes(),
            span_starts.tobytes(), span_off.tobytes(), span_tam.tobytes(), bytes(ek),
            shorts_blob, shorts_starts.tobytes(), shorts_keys.tobytes(),
            ind_keys, ind_starts.tobytes(), ind_arq.tobytes(), ind_off.tobytes(), ind_tam.tobytes(),
            ind_sorted.tobytes()]
    flags = (1 if same else 0) | (2 if all_single else 0)
    hdr = bytearray(_CASC_MAGIC)
    hdr += struct.pack('<IIIIIII', _CASC_VERSION, flags, n_keys, ns, n_ind, ne, n_shorts)
    hdr += struct.pack('<I', len(secs))
    off = len(hdr) + len(secs) * 16
    table = bytearray()
    for b in secs:
        table += struct.pack('<QQ', off, len(b))
        off += len(b)
    return bytes(hdr) + bytes(table) + b''.join(secs)


def _casc_decode(data):
    if len(data) < 8 + 28 + 4 or data[:8] != _CASC_MAGIC:
        raise ValueError('magic')
    p = 8
    ver, flags, n_keys, n_spans, n_ind, n_entries, n_shorts = struct.unpack_from('<IIIIIII', data, p)
    p += 28
    if ver != _CASC_VERSION:
        raise ValueError('version')
    nsec, = struct.unpack_from('<I', data, p)
    p += 4
    if nsec != _CASC_SECTIONS:
        raise ValueError('sections')
    abs_secs = []
    for _ in range(nsec):
        off, n = struct.unpack_from('<QQ', data, p)
        p += 16
        if off + n > len(data):
            raise ValueError('short')
        abs_secs.append((off, n))
    same = bool(flags & 1)
    esperado = {1: 4 * (n_keys + 1), 3: 4 if same else 4 * (n_keys + 1), 4: 4 * n_keys,
                5: 4 * (n_keys + 1), 6: 4 * n_spans, 7: 4 * n_spans, 8: 9 * n_spans,
                10: 4 * (n_shorts + 1), 11: 4 * n_keys, 12: 9 * n_ind, 13: 4 * (n_ind + 1),
                14: 4 * n_entries, 15: 8 * n_entries, 16: 8 * n_entries, 17: 4 * n_ind}
    for i, n in esperado.items():
        if abs_secs[i][1] != n:
            raise ValueError('section')
    t = _CascTree(data, (n_keys, n_spans, n_ind, n_entries, n_shorts, flags), abs_secs)
    return (t.indice, t.arq)


def _casc_indice_so(packed):
    if len(packed) < 8:
        raise ValueError('short')
    n_ind, ne = struct.unpack_from('<II', packed, 0)
    p, secs = 8, []
    for _ in range(6):
        if p + 4 > len(packed):
            raise ValueError('short')
        n, = struct.unpack_from('<I', packed, p)
        p += 4
        if p + n > len(packed):
            raise ValueError('short')
        secs.append(packed[p:p + n])
        p += n
    if p != len(packed):
        raise ValueError('trailing')
    empty = [b'', struct.pack('<I', 0), b'', struct.pack('<I', 0), b'',
             struct.pack('<I', 0), b'', b'', b'', b'', struct.pack('<I', 0), b'']
    all_secs = empty + secs
    hdr = bytearray(_CASC_MAGIC)
    hdr += struct.pack('<IIIIIII', _CASC_VERSION, 3, 0, 0, n_ind, ne, 0)
    hdr += struct.pack('<I', _CASC_SECTIONS)
    off = len(hdr) + _CASC_SECTIONS * 16
    table = bytearray()
    for b in all_secs:
        table += struct.pack('<QQ', off, len(b))
        off += len(b)
    data = bytes(hdr) + bytes(table) + b''.join(all_secs)
    return _casc_decode(data)[0]


def _write_bytes(p, data):
    novo = '%s.new%d' % (p, os.getpid())
    try:
        with open(novo, 'wb') as f:
            f.write(data)
        os.replace(novo, p)
        return True
    except OSError:
        try:
            os.remove(novo)
        except OSError:
            pass
        return False


def load(kind, k):
    p = _path(kind, k)
    if p is None:
        return None
    try:
        if kind == 'casc':
            with open(p, 'rb') as f:
                data = f.read()
            if data[:8] == _CASC_MAGIC:
                value = _casc_decode(data)
            else:
                value = pickle.loads(data)
                try:
                    blob = _casc_encode(value)
                    if blob is not None and _write_bytes(p, blob):
                        value = _casc_decode(blob)
                except Exception:
                    pass
        else:
            with open(p, 'rb') as f:
                value = pickle.load(f)
        try:
            os.utime(p, None)
        except OSError:
            pass
        return value
    except Exception:
        return None


def save_bytes(kind, k, data):
    p = _path(kind, k)
    if p is None:
        return False
    novo = '%s.new%d' % (p, os.getpid())
    try:
        with open(novo, 'wb') as f:
            f.write(data)
        os.replace(novo, p)
    except OSError:
        try:
            os.remove(novo)
        except OSError:
            pass
        return False
    if not _SWEPT:
        _SWEPT.append(True)
        _sweep()
    return True


def save(kind, k, value):
    p = _path(kind, k)
    if p is None:
        return False
    if kind == 'casc':
        try:
            blob = _casc_encode(value)
        except Exception:
            blob = None
        if blob is not None:
            ok = _write_bytes(p, blob)
            if not ok:
                return False
            if not _SWEPT:
                _SWEPT.append(True)
                _sweep()
            return True
    novo = '%s.new%d' % (p, os.getpid())
    try:
        with open(novo, 'wb') as f:
            pickle.dump(value, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(novo, p)
    except (OSError, pickle.PickleError, TypeError, AttributeError):
        try:
            os.remove(novo)
        except OSError:
            pass
        return False
    if not _SWEPT:
        _SWEPT.append(True)
        _sweep()
    return True


LOCK_STALE = 10.0
LOCK_WAIT = 900.0


def once(kind, k, make, valid=None):
    valid = valid or (lambda v: v is not None)
    value = load(kind, k)
    if valid(value):
        return value
    p = _path(kind, k)
    if p is None:
        return make()
    lock = p + '.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        fd = None
    except OSError:
        return make()
    if fd is None:
        end = time.time() + LOCK_WAIT
        while time.time() < end:
            try:
                if time.time() - os.stat(lock).st_mtime > LOCK_STALE:
                    os.remove(lock)
                    break
            except OSError:
                break
            time.sleep(0.1)
        value = load(kind, k)
        if valid(value):
            return value
        value = make()
        save(kind, k, value)
        return value
    stop = _heartbeat(lock)
    try:
        value = make()
        save(kind, k, value)
        return value
    finally:
        stop()
        os.close(fd)
        try:
            os.remove(lock)
        except OSError:
            pass


def _heartbeat(lock):
    try:
        import threading
        done = threading.Event()

        def beat():
            while not done.wait(1.0):
                try:
                    os.utime(lock, None)
                except OSError:
                    return
        threading.Thread(target=beat, daemon=True).start()
        return done.set
    except Exception:
        return lambda: None


def _sweep():
    base = folder()
    if base is None:
        return
    try:
        names = [n for n in os.listdir(base) if n.startswith(PREFIX) and n.endswith('.pickle')]
        if len(names) <= SWEEP_ABOVE:
            return
        limit = time.time() - KEEP_DAYS * 86400
        for n in names:
            p = os.path.join(base, n)
            try:
                if os.stat(p).st_mtime < limit:
                    os.remove(p)
            except OSError:
                pass
    except OSError:
        pass
