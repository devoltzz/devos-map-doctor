# Reads the mpq-plus-tail-v2 archive a war3-map-framework map keeps after its MPQ (MPP1 blocks, zstd or raw, with the MPQPLUS2/MPQPLUS1 index), and extracts its files.
import collections
import os
import struct


MPP_BLOCK_MAGIC = b'MPP1'
MPP_INDEX_MAGIC = b'MPQPLUS2'
MPP_SIZES_MAGIC = b'MPQPLUS1'
MPP_INDEX_ENTRY_SIZE = 36
MPP_MAX_BLOCKS = 1 << 22
MPP_MAX_FILES = 1 << 22
MPP_BLOCK_CACHE = 8


class MppPlusError(Exception):
    pass


def _zstd(data_bytes):
    try:
        from compression import zstd
    except ImportError:
        try:
            import zstandard as zstd
        except ImportError as e:
            raise MppPlusError('the zstd is missing (the Python 3.14 stdlib has it)') from e
        return zstandard.ZstdDecompressor().decompress(data_bytes)
    return zstd.decompress(data_bytes)


class MppTailArchive(object):
    def __init__(self, path, start, byte_size, mtime, p2, record_lens, sizes, hash_entries):
        self.path = path
        self.start = start
        self.size = byte_size
        self.mtime = mtime
        self.p2 = p2
        self.record_lens = record_lens
        self.sizes = sizes
        self.entries_ = hash_entries
        self.offsets = [start]
        for n in record_lens:
            self.offsets.append(self.offsets[-1] + n)
        self.by_name = {}
        for e in hash_entries:
            self.by_name[e['name'].replace('/', '\\').upper()] = e
        self._chunk_cache = collections.OrderedDict()

    def hash_entries(self):
        return [dict(e) for e in self.entries_]

    def present(self, fname):
        return fname.replace('/', '\\').upper() in self.by_name

    def entry(self, fname):
        return self.by_name.get(fname.replace('/', '\\').upper())

    def _chunk_data(self, bi, f):
        if bi in self._chunk_cache:
            d = self._chunk_cache.pop(bi)
            self._chunk_cache[bi] = d
            return d
        if bi < 0 or bi >= len(self.record_lens):
            raise MppPlusError('block %d out of the index' % bi)
        f.seek(self.offsets[bi])
        header = f.read(12)
        if len(header) != 12:
            raise MppPlusError('block %d is truncated' % bi)
        magic_bytes, sz, flag = struct.unpack('<4sII', header)
        if magic_bytes != MPP_BLOCK_MAGIC or sz != self.sizes[bi]:
            raise MppPlusError('block %d is invalid' % bi)
        n = self.record_lens[bi] - 12
        if n < 0:
            raise MppPlusError('block %d has no data' % bi)
        body = f.read(n)
        if len(body) != n:
            raise MppPlusError('block %d is truncated' % bi)
        if flag == 1:
            plaintext = _zstd(body)
        elif flag == 0:
            plaintext = body
        else:
            raise MppPlusError('block %d: flag %d' % (bi, flag))
        if len(plaintext) != sz:
            raise MppPlusError('block %d: %d of %d bytes' % (bi, len(plaintext), sz))
        self._chunk_cache[bi] = plaintext
        while len(self._chunk_cache) > MPP_BLOCK_CACHE:
            self._chunk_cache.popitem(last=False)
        return plaintext

    def read_data(self, fname):
        k = fname.replace('/', '\\').upper()
        e = self.by_name.get(k)
        if e is None:
            raise LookupError('the tail has no file %s' % fname)
        with open(self.path, 'rb') as f:
            chunks = [self._chunk_data(bi, f) for bi in e['ids']]
        off = e['offset']
        byte_size = e['size']
        out = bytearray()
        for i, p in enumerate(chunks):
            begin = off if i == 0 else 0
            missing = byte_size - len(out)
            if missing <= 0:
                break
            out += p[begin:begin + missing]
        if len(out) != byte_size:
            raise MppPlusError('%s: %d of %d bytes' % (fname, len(out), byte_size))
        return bytes(out)


def _read_index(d, window_start, tail_begin):
    i = d.rfind(MPP_INDEX_MAGIC)
    while i >= 0:
        try:
            if len(d) - i < 12 + 8:
                raise ValueError
            n = struct.unpack_from('<I', d, i + 8)[0]
            if not 0 < n <= MPP_MAX_BLOCKS:
                raise ValueError
            p_sizes = i + 12 + n * MPP_INDEX_ENTRY_SIZE
            if p_sizes + 16 > len(d) or d[p_sizes:p_sizes + 8] != MPP_SIZES_MAGIC:
                raise ValueError
            n1, n_files = struct.unpack_from('<II', d, p_sizes + 8)
            if n1 != n or n_files > MPP_MAX_FILES:
                raise ValueError
            sizes_pos = p_sizes + 16
            pos = sizes_pos + n * 4
            if pos > len(d):
                raise ValueError
            record_lens = [struct.unpack_from('<I', d, i + 12 + k * MPP_INDEX_ENTRY_SIZE)[0] for k in range(n)]
            if window_start + i != tail_begin + sum(record_lens):
                raise ValueError
            sizes = list(struct.unpack_from('<%dI' % n, d, sizes_pos))
            hash_entries = []
            seen = set()
            p = pos
            while p < len(d):
                begin = p
                if p + 4 > len(d):
                    raise ValueError
                txt_ln = struct.unpack_from('<I', d, p)[0]
                p += 4
                if txt_ln == 0 or p + txt_ln + 8 > len(d):
                    raise ValueError
                fname = d[p:p + txt_ln].decode('utf-8')
                p += txt_ln
                if not fname or '\x00' in fname:
                    raise ValueError
                sz, off = struct.unpack_from('<II', d, p)
                p += 8
                ids = []
                covered = 0
                while covered < sz:
                    if p + 4 > len(d):
                        raise ValueError
                    bi = struct.unpack_from('<I', d, p)[0]
                    p += 4
                    if bi >= n:
                        raise ValueError
                    ids.append(bi)
                    available = sizes[bi] - (off if len(ids) == 1 else 0)
                    if available < 0:
                        raise ValueError
                    covered += available
                    if len(ids) > n:
                        raise ValueError
                if ids and off > sizes[ids[0]]:
                    raise ValueError
                hash_key = fname.replace('/', '\\').upper()
                if hash_key in seen:
                    raise ValueError
                seen.add(hash_key)
                hash_entries.append({'name': fname.replace('/', '\\'), 'size': sz, 'offset': off, 'ids': ids,
                                     'tail': True, '_start': begin})
            if len(hash_entries) != n_files:
                raise ValueError
            return window_start + i, record_lens, sizes, hash_entries
        except (ValueError, UnicodeDecodeError, struct.error, IndexError):
            i = d.rfind(MPP_INDEX_MAGIC, 0, i)
    return None


def _open_tail_file(a):
    path = getattr(a, 'path', None)
    if not path or not os.path.isfile(path):
        return None
    try:
        mpq_file_bytes = os.path.getsize(path)
        mtime = os.path.getmtime(path)
    except OSError:
        return None
    h = getattr(a, 'h', None)
    if h is None or getattr(h, 'offset', None) is None or getattr(h, 'archive_size', None) is None:
        return None
    first_pos = (h.offset + h.archive_size) & 0xFFFFFFFF
    if first_pos >= mpq_file_bytes - 12:
        return None
    with open(path, 'rb') as f:
        f.seek(first_pos)
        if f.read(4) != MPP_BLOCK_MAGIC:
            return None
        finding = None
        for window in (4 << 20, 16 << 20, 64 << 20):
            begin = max(first_pos, mpq_file_bytes - window)
            f.seek(begin)
            d = f.read()
            r = _read_index(d, begin, first_pos)
            if r is not None:
                finding = r
                break
    if finding is None:
        return None
    p2, record_lens, sizes, hash_entries = finding
    for e in hash_entries:
        e.pop('_start', None)
    return MppTailArchive(path, first_pos, mpq_file_bytes, mtime, p2, record_lens, sizes, hash_entries)


_CACHE = collections.OrderedDict()


def opens(a):
    path = getattr(a, 'path', None)
    if not path:
        return None
    try:
        hash_key = (os.path.abspath(path), os.path.getsize(path), os.path.getmtime(path))
    except OSError:
        return None
    if hash_key in _CACHE:
        _CACHE.move_to_end(hash_key)
        return _CACHE[hash_key]
    t = _open_tail_file(a)
    _CACHE[hash_key] = t
    while len(_CACHE) > 4:
        _CACHE.popitem(last=False)
    return t


def present(a, fname):
    t = opens(a)
    return bool(t and t.present(fname))


def read_data(a, fname):
    t = opens(a)
    if t is None:
        raise LookupError('the map has no framework tail')
    return t.read_data(fname)


def hash_entries(a):
    t = opens(a)
    return t.hash_entries() if t else []


def map_names(a):
    t = opens(a)
    return sorted((e['name'] for e in t.entries_), key=lambda n: (n.lower(), n)) if t else []
