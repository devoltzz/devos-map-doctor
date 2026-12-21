# The KK platform's CAME container (the whole map encrypted with AES-256-GCM + zstd outside the MPQ): the key from the SDK inside the map, every file decrypted, named and written into a normal map.
import hashlib
import json
import mmap
import os
import struct
import zlib

from doctor.mpq import mpqlib as M
from doctor.mpq import mpqread
from doctor.mpq import kk_mpqpack
from doctor.mpq import mpq_rebuild

HERE = os.path.dirname(os.path.abspath(__file__))
KK = os.path.normpath(os.path.join(HERE, '..', 'kk'))

CAME = b'MPQ\x1aCAME'
MPQ_MAGIC = b'MPQ\x1a'
SCAN_LIMIT = 0x10000
SECTOR = 0x1000
KEY_BLOCK = 0x3C
KEY_SIZE = 32
PROFILES = {
    '9422dd88709e69456993c17a8f63b4df31c912b279ceda96309de51a784f94c0': ('TestMap0.099', 0x4056B2),
    '27a5c298f6d8547bc1d0dd2661a00e2bac412a0ef9c900e6f8219488e00ec7af': ('A0F79 CAME', 0x3C0220),
    '471a076048e14bce9e579118560a54c51d892723c545afb7527a9876a95ed12a': ('Online_J (Themida SDK)', 0x3821A4),
    '90c4c56bd5c5828df81c473f04cf68544fde662a6e6e117186706ae48c654522': ('CAME SDK (auto, .rdata)', 0x3C52A0),
}
CACHE = os.environ.get('KK_CAME_CACHE') or os.path.join(HERE, '..', 'cache', 'came_sdk.json')
KNOWN_KEKS = (bytes.fromhex('e00de31b4f3a2d0a1f9bbc004f56ceee1cb00ea67b658a42e278c5b6dae49920'),)


class CameError(Exception):
    pass


def _libs():
    try:
        from compression import zstd
    except ImportError:
        try:
            import zstandard as zstd
        except ImportError as e:
            raise CameError(
                'zstd is missing (the Python 3.14 stdlib has it): python -m pip install -r requirements.txt'
            ) from e
    try:
        from Crypto.Cipher import AES
    except ImportError as e:
        raise CameError('missing %s: python -m pip install -r requirements.txt' % e.name) from e
    return zstd, AES


def _zstd_decompress(zstd, data_bytes):
    if getattr(zstd, '__name__', '') == 'compression.zstd':
        return zstd.decompress(data_bytes)
    return zstd.ZstdDecompressor().decompress(data_bytes)


def is_came(d):
    return layout(d) is not None


def is_came_file(file_path):
    f = open(file_path, 'rb')
    try:
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    except (OSError, ValueError):
        f.close()
        return False
    try:
        return layout(d) is not None
    finally:
        d.close()
        f.close()


def _i32(d, off):
    return struct.unpack_from('<i', *M._slice_at(d, off, 4))[0]


def layout(d, base=None):
    if base is None:
        base = _find_header(d)
        if base is None or base < 0:
            return _layout_without_mark(d)
    if base is None or base < 0 or len(d) < base + 0x20:
        return None
    if bytes(d[base:base + 8]) != CAME:
        return None
    record_count = struct.unpack_from('<I', *M._slice_at(d, base + 8, 4))[0]
    hpos = _i32(d, base + 0x10)
    bpos = _i32(d, base + 0x14)
    hn, bn = struct.unpack_from('<II', *M._slice_at(d, base + 0x18, 8))
    hash_abs = (base + hpos) & 0xFFFFFFFF
    block_abs = (base + bpos) & 0xFFFFFFFF
    if not (0 < hn <= 0x10000 and 0 < bn <= 0x10000):
        return None
    if hash_abs < KEY_BLOCK or block_abs < 0 or record_count < 0x200:
        return None
    if hash_abs + hn * 16 > len(d) or block_abs + bn * 16 > len(d) or record_count >= len(d):
        return None
    return {'base': base, 'record_count': record_count, 'hash_abs': hash_abs, 'block_abs': block_abs,
            'hash_n': hn, 'block_n': bn, 'end_pos': _stream_end(d, record_count)}


def _stream_end(d, record_count):
    end_pos = len(d)
    if len(d) >= 0x74 and bytes(d[-0x74:-0x70]) == b'MHAU':
        n_trailer = struct.unpack_from('<I', *M._slice_at(d, len(d) - 0x74 + 8, 4))[0]
        candidate = len(d) - 0x74 - n_trailer * 4 - 28
        if record_count < candidate <= len(d):
            end_pos = candidate
    return end_pos


def _layout_without_mark(d):
    n = min(len(d), SCAN_LIMIT)
    base = next((o for o in range(0, n - 0x20, 0x200) if bytes(d[o:o + 4]) == b'MPQ\x1a'), None)
    if base is None:
        return None
    hpos, bpos = _i32(d, base + 0x10), _i32(d, base + 0x14)
    hn, bn = struct.unpack_from('<II', *M._slice_at(d, base + 0x18, 8))
    if hpos >= 0 or bpos >= 0 or not (0 < hn <= 0x10000 and 0 < bn <= 0x10000):
        return None
    hash_abs, block_abs = base + hpos, base + bpos
    if hash_abs < KEY_BLOCK or block_abs < 0 or hash_abs + hn * 16 > base or block_abs + bn * 16 > base:
        return None
    lay = {'base': base, 'record_count': 0, 'hash_abs': hash_abs, 'block_abs': block_abs, 'hash_n': hn, 'block_n': bn,
           'end_pos': len(d)}
    try:
        blocks_end = max(base + off + csize for off, csize, _usize, _fl in block_list(d, lay))
    except (struct.error, ValueError):
        return None
    first_pos = blocks_end + 16 * (hn + bn)
    if not 0 < first_pos < len(d) - 12:
        return None
    lay['record_count'] = first_pos
    lay['end_pos'] = _stream_end(d, first_pos)
    pos, previous, pluralize, order = first_pos, -1, 0, None
    while pos + 12 <= lay['end_pos']:
        a, _b, size = struct.unpack_from('<3I', *M._slice_at(d, pos, 12))
        if size < 0x1C or pos + 12 + size > lay['end_pos']:
            return None
        if a < previous and order is None:
            order = pluralize
        previous = a
        pos += 12 + size
        pluralize += 1
    if order is not None and (order < 2 or order * 10 < pluralize * 9):
        return None
    return lay if pos == lay['end_pos'] and pluralize >= 2 else None


def _find_header(d):
    n = min(len(d), SCAN_LIMIT)
    b = bytes(d[:n])
    for off in range(0, n - 8, 0x200):
        if b[off:off + 8] == CAME:
            return off
    return b.find(CAME)


def block_list(d, lay):
    raw = bytes(d[lay['block_abs']:lay['block_abs'] + lay['block_n'] * 16])
    bt = M.decrypt_bytes(raw, M.hashstr('(block table)', 3))
    return [struct.unpack_from('<4I', bt, i * 16) for i in range(lay['block_n'])]


def _inflate(data_bytes):
    try:
        return zlib.decompress(data_bytes)
    except zlib.error:
        return zlib.decompress(data_bytes, -15)


def decompress_zstd(raw, size):
    if not raw:
        return b''
    nsec = (size + SECTOR - 1) // SECTOR
    if len(raw) < (nsec + 1) * 4:
        return None
    offs = struct.unpack_from('<%dI' % (nsec + 1), raw, 0)
    out = bytearray()
    for i in range(nsec):
        a, b = offs[i], offs[i + 1]
        if b < a or b > len(raw):
            return None
        ch = raw[a:b]
        want = min(SECTOR, size - i * SECTOR)
        if not ch:
            return None
        if len(ch) == want:
            out += ch
            continue
        mask = ch[0]
        try:
            if mask & 0x02:
                out += _inflate(ch[1:])
            elif mask & 0x08:
                import bz2
                out += bz2.decompress(ch[1:])
            elif mask == 0:
                out += ch[1:]
            else:
                return None
        except Exception:
            return None
    return bytes(out[:size])


def find_pe(d, lay, progress=None):
    cache = None
    larger = None
    for i, (off, csize, size, flags) in enumerate(block_list(d, lay)):
        if flags & 0x00010000 or not size or size > 0x20000000:
            continue
        a = lay['base'] + off
        if a + csize > len(d):
            continue
        pe = decompress_zstd(bytes(d[a:a + csize]), size)
        if not pe or len(pe) < 0x40 or pe[:2] != b'MZ':
            continue
        info = {'block_entry': i, 'pe': pe, 'sha256': hashlib.sha256(pe).hexdigest()}
        if info['sha256'] in PROFILES:
            return info
        if cache is None:
            cache = _cache_read()
        if info['sha256'] in cache:
            return info
        if larger is None or len(pe) > len(larger['pe']):
            larger = info
    return larger


def pe_sections(pe):
    if len(pe) < 0x40 or pe[:2] != b'MZ':
        return []
    e = struct.unpack_from('<I', pe, 0x3C)[0]
    if e + 0x18 > len(pe) or pe[e:e + 4] != b'PE\0\0':
        return []
    nsec = struct.unpack_from('<H', pe, e + 6)[0]
    optsz = struct.unpack_from('<H', pe, e + 0x14)[0]
    off = e + 0x18 + optsz
    out = []
    for i in range(nsec):
        s = off + i * 0x28
        if s + 0x28 > len(pe):
            break
        fname = pe[s:s + 8].rstrip(b'\0').decode('latin1', 'replace')
        vsize, va, rsize, rptr = struct.unpack_from('<4I', pe, s + 8)
        chars = struct.unpack_from('<I', pe, s + 0x24)[0]
        out.append({'fname': fname, 'va': va, 'vsize': vsize, 'rsize': rsize, 'rptr': rptr, 'chars': chars})
    return out


def kek_at_rva(pe, rva):
    for s in pe_sections(pe):
        if s['rsize'] >= KEY_SIZE and s['va'] <= rva < s['va'] + s['rsize']:
            fo = s['rptr'] + (rva - s['va'])
            if fo + KEY_SIZE <= len(pe):
                return pe[fo:fo + KEY_SIZE], fo
    return None, None


def _cache_read():
    try:
        with open(CACHE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _cache_write(sha, fname, rva, kek):
    c = _cache_read()
    c[sha] = {'fname': fname, 'rva': rva, 'kek': kek.hex() if kek else None}
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, 'w', encoding='utf-8') as f:
            json.dump(c, f, indent=1, sort_keys=True)
    except OSError:
        pass


def unwrap(blob, kek):
    if len(blob) != KEY_BLOCK:
        return None
    _z, AES = _libs()
    nonce, ct, tag = blob[:12], blob[12:44], blob[44:60]
    try:
        c = AES.new(kek, AES.MODE_GCM, nonce=nonce)
        return c.decrypt_and_verify(ct, tag)
    except ValueError:
        return None


def search_kek(pe, blob, progress=None, out_limit=None):
    _, AES = _libs()

    def tries(kek):
        nonce, ct, tag = blob[:12], blob[12:44], blob[44:60]
        try:
            c = AES.new(kek, AES.MODE_GCM, nonce=nonce)
            return c.decrypt_and_verify(ct, tag)
        except ValueError:
            return None

    secs = [s for s in pe_sections(pe) if (s['chars'] & 0x40000000) and s['rsize'] >= KEY_SIZE]
    order = ([s for s in secs if not (s['chars'] & 0x80000000) and not (s['chars'] & 0x20000000)],
             [s for s in secs if not (s['chars'] & 0x80000000) and (s['chars'] & 0x20000000)],
             [s for s in secs if s['chars'] & 0x80000000])
    seen = 0
    for deviations in ((0,), (1, 2, 3)):
        for cluster in order:
            for s in cluster:
                begin = s['rptr']
                end_pos = min(s['rptr'] + s['rsize'], len(pe)) - KEY_SIZE
                if end_pos <= begin:
                    continue
                for dv in deviations:
                    for fo in range(begin + dv, end_pos + 1, 4):
                        seen += 1
                        if out_limit and seen > out_limit:
                            return None, None
                        window = pe[fo:fo + KEY_SIZE]
                        if tries(window):
                            return window, s['va'] + (fo - s['rptr'])
                if progress and seen % 20000 == 0:
                    progress('key search: %d windows' % seen)
    return None, None


def _blobs(d, lay, out_limit=0x10000):
    fixed_kek = lay['hash_abs'] - KEY_BLOCK
    if 0 <= fixed_kek <= len(d) - KEY_BLOCK:
        yield fixed_kek
    begin = max(0, lay['base'] - out_limit)
    for o in range(begin, max(0, lay['base'] - KEY_BLOCK + 1)):
        if o != fixed_kek:
            yield o
    if lay['hash_abs'] > lay['base']:
        begin = max(lay['base'], lay['hash_abs'] - out_limit, KEY_BLOCK)
        for o in range(begin, lay['hash_abs'] - KEY_BLOCK):
            if o != fixed_kek:
                yield o


def hash_key(d, lay, progress=None, pe_info=None):
    blobs = list(_blobs(d, lay))
    if not blobs:
        raise CameError('no blob window before the header/hash table')
    info = pe_info or find_pe(d, lay)
    if not info:
        raise CameError('no SDK PE among the blocks of the container: nowhere to take the key from')
    pe, sha = info['pe'], info['sha256']
    editor_profile = PROFILES.get(sha)
    cache = _cache_read().get(sha)

    def open_blob(kek):
        for o in blobs:
            k = unwrap(bytes(d[o:o + KEY_BLOCK]), kek)
            if k:
                return k, o
        return None, None

    if editor_profile:
        kek, _fo = kek_at_rva(pe, editor_profile[1])
        if kek:
            k, o = open_blob(kek)
            if k:
                return {
                    'key': k,
                    'kek': kek,
                    'kek_rva': editor_profile[1],
                    'sdk': editor_profile[0],
                    'origin': 'editor_profile',
                    'blob': o,
                }
    if cache:
        try:
            kek = bytes.fromhex(cache['kek']) if cache.get('kek') else None
        except ValueError:
            kek = None
        if kek:
            k, o = open_blob(kek)
            if k:
                return {'key': k, 'kek': kek, 'kek_rva': cache.get('rva'), 'sdk': cache.get('fname'),
                        'origin': 'cache', 'blob': o}
    for kek in KNOWN_KEKS:
        k, o = open_blob(kek)
        if k:
            fo = pe.find(kek)
            rva = None
            for s in pe_sections(pe) if fo >= 0 else ():
                if s['rptr'] <= fo < s['rptr'] + s['rsize']:
                    rva = s['va'] + fo - s['rptr']
            fname = 'auto (RVA 0x%X)' % rva if rva is not None else 'known key'
            _cache_write(sha, fname, rva, kek)
            return {'key': k, 'kek': kek, 'kek_rva': rva, 'sdk': fname, 'origin': 'known_key_hit', 'blob': o}
    if progress:
        progress('CAME: the SDK %s is not in the table; searching for the key' % sha[:12])
    blob = bytes(d[blobs[0]:blobs[0] + KEY_BLOCK])
    kek, rva = search_kek(pe, blob, progress)
    if not kek:
        raise CameError('the KEK is not in the readable sections of the SDK (sha256 %s)' % sha)
    k = unwrap(blob, kek)
    if not k:
        raise CameError('the KEK found at RVA 0x%X does not open the blob' % rva)
    _cache_write(sha, 'auto (RVA 0x%X)' % rva, rva, kek)
    return {'key': k, 'kek': kek, 'kek_rva': rva, 'sdk': 'auto (RVA 0x%X)' % rva, 'origin': 'lookup',
            'blob': blobs[0]}


def record_count(d, lay, out_limit=None):
    pos = lay['record_count']
    end_pos = lay.get('end_pos', len(d))
    n = 0
    previous = -1
    while pos + 12 <= end_pos:
        a, b, size = struct.unpack_from('<3I', d, pos)
        if size < 0x1C or pos + 12 + size > end_pos or a < previous:
            return
        previous = a
        yield a, b, size, pos + 12
        pos += 12 + size
        n += 1
        if out_limit and n >= out_limit:
            return


def records_out_of_order(d, lay):
    pos = lay['record_count']
    for _a, _b, size, p in record_count(d, lay):
        pos = p + size
    end_pos = lay.get('end_pos', len(d))
    out = []
    while pos + 12 <= end_pos:
        a, b, size = struct.unpack_from('<3I', d, pos)
        if size < 0x1C or pos + 12 + size > end_pos:
            return []
        out.append((a, b, size, pos + 12))
        pos += 12 + size
    return out if pos == end_pos else []


def read_record(d, a, b, size, pos, key):
    zstd, AES = _libs()
    nonce = bytes(d[pos:pos + 12])
    ct = bytes(d[pos + 12:pos + size - 16])
    tag = bytes(d[pos + size - 16:pos + size])
    try:
        c = AES.new(key, AES.MODE_GCM, nonce=nonce)
        c.update(struct.pack('<II', a, b))
        plain = c.decrypt_and_verify(ct, tag)
    except ValueError:
        return None
    try:
        return _zstd_decompress(zstd, plain)
    except zstd.ZstdError:
        return None


def info(d=None, file_path=None):
    closed = False
    if d is None:
        f = open(file_path, 'rb')
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        closed = True
    try:
        lay = layout(d)
        if lay is None:
            return None
        n = total = 0
        for _a, _b, size, _pos in record_count(d, lay):
            n += 1
            total += size
        pe = find_pe(d, lay)
        sdk = None
        key_state = 'lookup'
        if pe:
            editor_profile = PROFILES.get(pe['sha256'])
            sdk = {
                'sha256': pe['sha256'],
                'fname': editor_profile[0] if editor_profile else 'unknown',
                'rva': editor_profile[1] if editor_profile else None,
                'byte_size': len(pe['pe']),
                'block_entry': pe['block_entry'],
            }
            if editor_profile or _cache_read().get(pe['sha256']):
                key_state = 'editor_profile' if editor_profile else 'cache'
        mk = None
        try:
            mk = jrp_master(d, lay, pe_info=pe, search=False) if pe else None
        except Exception:
            mk = None
        return {'base': lay['base'], 'record_count': n, 'bytes': total, 'sdk': sdk, 'hash_key': key_state,
                'hash_n': lay['hash_n'], 'block_n': lay['block_n'], 'first_pos': lay['record_count'],
                'jrp_key': mk['how'] if mk else None}
    finally:
        if closed:
            d.close()


def _pairs_of(file_path):
    f = open(file_path, 'rb')
    d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    lay = layout(d)
    if lay is None:
        d.close()
        f.close()
        raise CameError('not a CAME container')
    return d, f, lay


def jrp_master(d, lay, pe_info=None, search=True, progress_cb=None):
    from doctor.mpq import kk_jrp1
    pe = pe_info or find_pe(d, lay)
    if not pe:
        return None
    return kk_jrp1.master_key(pe['pe'], pe['sha256'], search=search, progress_cb=progress_cb)


MEMORY_LIMIT = 256 << 20


class _Deposit:
    def __init__(self, out_limit=None):
        import tempfile
        self._f = tempfile.SpooledTemporaryFile(max_size=MEMORY_LIMIT if out_limit is None else out_limit,
                                                prefix='devos_came_')
        self._where = []
        self._stop = 0

    def place(self, data_bytes):
        self._f.seek(self._stop)
        self._f.write(data_bytes)
        self._where.append((self._stop, len(data_bytes)))
        self._stop += len(data_bytes)
        return len(self._where) - 1

    def swap(self, i, data_bytes):
        self._f.seek(self._stop)
        self._f.write(data_bytes)
        self._where[i] = (self._stop, len(data_bytes))
        self._stop += len(data_bytes)

    def read_data(self, i):
        off, n = self._where[i]
        self._f.seek(off)
        return self._f.read(n)

    def head_text(self, i, n=16):
        off, sz = self._where[i]
        self._f.seek(off)
        return self._f.read(min(n, sz))

    def byte_size(self, i):
        return self._where[i][1]

    def on_close(self):
        self._f.close()


def _decrypt_records(file_path, folder, name_list, index, progress, jrp, deposit):
    _z, _AES = _libs()
    d, f, lay = _pairs_of(file_path)
    try:
        tmp = os.path.join(folder, '_came_raw')
        ch = hash_key(d, lay, progress)
        pairs = []
        jrp_rel = {'envelopes': 0, 'opened': 0, 'not_opened': 0, 'key': None}
        jrp_key = False
        for i, (a, b, size, pos) in enumerate(record_count(d, lay)):
            plain = read_record(d, a, b, size, pos, ch['key'])
            if plain is None:
                raise CameError('record %d (hash %08X %08X) does not decrypt: the key is wrong' % (i, a, b))
            if jrp and plain[:4] == b'JRP1':
                from doctor.mpq import kk_jrp1
                if kk_jrp1.is_jrp1(plain):
                    jrp_rel['envelopes'] += 1
                    if jrp_key is False:
                        mk = jrp_master(d, lay, progress_cb=progress)
                        jrp_key = mk['key'] if mk else None
                        jrp_rel['key'] = mk['how'] if mk else None
                    try:
                        if jrp_key is None:
                            raise kk_jrp1.JrpError('no master key')
                        plain = kk_jrp1.open_envelope(plain, jrp_key)
                        jrp_rel['opened'] += 1
                    except kk_jrp1.JrpError:
                        jrp_rel['not_opened'] += 1
            deposit.place(plain)
            pairs.append((a, b, len(plain)))
            if progress and i % 500 == 0:
                progress('decrypt: %d records' % (i + 1))
        outside = 0
        for a, b, size, pos in records_out_of_order(d, lay):
            plain = read_record(d, a, b, size, pos, ch['key'])
            if plain is None:
                continue
            deposit.place(plain)
            pairs.append((a, b, len(plain)))
            outside += 1
    finally:
        d.close()
        f.close()
    hash_pairs = [(a, b) for a, b, _s in pairs]
    named = kk_mpqpack.name_records(hash_pairs, name_list, index)
    mined = set()
    for _run_once in range(6):
        new_ones = set()
        for i, (a, b, _s) in enumerate(pairs):
            n = named.get((a, b))
            if n and (a, b) not in mined and os.path.splitext(n)[1].lower() in kk_mpqpack._MINE_EXT:
                mined.add((a, b))
                new_ones |= kk_mpqpack._mine(n, deposit.read_data(i))
        new_ones -= mined
        if not new_ones:
            break
        more = kk_mpqpack.name_records([h for h in hash_pairs if h not in named], (), False, new_ones)
        if not more:
            break
        named.update(more)
    written = set()
    file_set = []
    item_entries = []
    unnamed = 0
    unres = []
    for i, (a, b, size) in enumerate(pairs):
        n = named.get((a, b))
        if n is None:
            unnamed += 1
            n = os.path.join('unknown_files', '%08X_%08X.%s' % (a, b, _ext_from_content(deposit.head_text(i))))
            unres.append((a, b, size))
        dst = kk_mpqpack._destination(folder, tmp, n, written)
        file_set.append((os.path.relpath(dst, folder).replace(os.sep, '\\'), size))
        item_entries.append((dst, i))
    return {
        'record_count': len(pairs),
        'named': len(pairs) - unnamed,
        'bytes': sum(s for _a, _b, s in pairs),
        'file_set': file_set,
        'unnamed': unnamed,
        'pairs': hash_pairs,
        'hash_key': {'sdk': ch['sdk'], 'origin': ch['origin'], 'kek_rva': ch['kek_rva'], 'blob': ch.get('blob')},
        'jrp': jrp_rel if jrp else None,
        'out_of_order': outside,
        '_record_items': item_entries,
        '_unresolved_pairs': unres,
    }


def extract(file_path, folder, name_list=(), index=True, progress=None, jrp=False):
    deposit = _Deposit()
    try:
        r = _decrypt_records(file_path, folder, name_list, index, progress, jrp, deposit)
        folders = set()
        for dst, i in r.pop('_record_items'):
            p = os.path.dirname(dst)
            if p not in folders:
                os.makedirs(p, exist_ok=True)
                folders.add(p)
            with open(dst, 'wb') as fh:
                fh.write(deposit.read_data(i))
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, '_unresolved.txt'), 'w', encoding='utf-8') as fh:
            fh.write('# records whose names are not stored anywhere in the map\n')
            fh.write('# hashA hashB  (use these to match against a listfile later)\n')
            for a, b, size in r.pop('_unresolved_pairs'):
                fh.write('%08X %08X %d\n' % (a, b, size))
        return r
    finally:
        deposit.on_close()


def _ext_from_content(file_path):
    if isinstance(file_path, (bytes, bytearray, memoryview)):
        h = bytes(file_path[:16])
    else:
        with open(file_path, 'rb') as fh:
            h = fh.read(16)
    if h[:4] == b'RIFF' and h[8:12] == b'WEBP':
        return 'webp'
    for sig, ext in ((b'MDLX', 'mdx'), (b'BLP1', 'blp'), (b'BLP2', 'blp'), (b'RIFF', 'wav'), (b'PNG', 'png'),
                     (b'\xff\xd8\xff', 'jpg'), (b'ID3', 'mp3'), (b'OggS', 'ogg'), (b'fLaC', 'flac'),
                     (b'W3E!', 'w3e'), (b'HM3W', 'w3x'), (b'PK\x03\x04', 'zip'), (b'7z\xbc\xaf', '7z'),
                     (b'\x1f\x8b', 'gz'), (b'BZh', 'bz2'), (b'\x28\xb5\x2f\xfd', 'zst'), (b'DDS ', 'dds'),
                     (b'\x89PNG', 'png')):
        if h.startswith(sig):
            return ext
    return 'bin'


def _map_header(file_path):
    with open(file_path, 'rb') as fh:
        header = fh.read(0x200)
    if len(header) < 0x200 or header[:4] != b'HM3W':
        return b'HM3W' + bytes(508)
    return header


PLATFORM_NAMES = ('kkmap.jc', 'war3map.w3i', 'war3mapPreview.tga', 'war3map.mmp', 'jass_loader.dll',
                  'jass_loader.dll.sign', 'new_callback', 'war3map.j', 'war3map.lua', '(listfile)')
PLATFORM_FIRST = ('kkmap.jc',)


def platform_files(d, lay):
    raw = bytes(d[lay['hash_abs']:lay['hash_abs'] + lay['hash_n'] * 16])
    ht = M.decrypt_bytes(raw, M.HASH_TABLE_KEY)
    names = {(M.hashstr(n, 1), M.hashstr(n, 2)): n for n in PLATFORM_NAMES}
    bt = block_list(d, lay)
    out = []
    for i in range(lay['hash_n']):
        ha, hb, _loc, bi = struct.unpack_from('<IIII', ht, i * 16)
        if bi >= len(bt):
            continue
        off, csize, size, flags = bt[bi]
        if not flags & 0x80000000 or flags & 0x00010000:
            continue
        a = lay['base'] + off
        if a + csize > len(d):
            continue
        record_body = decompress_zstd(bytes(d[a:a + csize]), size) if csize else b''
        if record_body is None or len(record_body) != size:
            continue
        out.append((names.get((ha, hb)), (ha, hb), record_body))
    return out


def _plaintext(source):
    if isinstance(source, str):
        with open(source, 'rb') as fh:
            return fh.read()
    if callable(source):
        return source()
    return bytes(source)


def _write_map(output, item_entries, map_header, sector_shift=3, level=6, all_items=False, kept=None):
    sector_bytes = 512 << sector_shift
    special_names = ('(listfile)', '(attributes)', '(signature)')
    name_list = sorted(
        {n for n, _h, _p in item_entries if n not in special_names and not n.lower().startswith('unknown_files\\')},
        key=lambda n: (n.lower(), n),
    )
    if '(listfile)' not in {n for n, _h, _p in item_entries}:
        item_entries = list(item_entries) + [('(listfile)', None, None)]
    hm = 16
    tgt = (len(item_entries) + max(64, len(item_entries) // 16)) if all_items else 2 * len(item_entries)
    while hm < tgt:
        hm <<= 1
    map_header = bytes(map_header)
    if len(map_header) % 0x200:
        map_header += b'\0' * (0x200 - len(map_header) % 0x200)
    with open(output, 'wb') as out:
        out.write(map_header)
        out.write(bytes(32))
        rel0 = 32
        if kept:
            out.write(bytes(len(map_header) + kept['shift'] - out.tell()))
            _copy_span(kept['src'], kept['prefix'][0], kept['prefix'][1], out)
            rel0 = out.tell() - len(map_header)
        data_bytes = 0
        blocks_v = []
        hash_entries = []
        def _plain_items():
            for name_c, hashes_c, path_c in sorted(item_entries, key=lambda x: (x[0].lower(), x[0])):
                if name_c == '(listfile)':
                    yield (name_c, hashes_c), ('\r\n'.join(name_list) + '\r\n').encode('utf-8', 'surrogateescape')
                else:
                    yield (name_c, hashes_c), _plaintext(path_c)

        for (fname, hashes), data_f, body, fl in mpq_rebuild.pack_in_order(_plain_items(), sector_bytes, level):
            raw_bytes = len(data_f)
            if fname == '(listfile)':
                hashes = (M.hashstr('(listfile)', 1), M.hashstr('(listfile)', 2))
            elif hashes is None:
                hashes = (M.hashstr(fname, 1), M.hashstr(fname, 2))
            blocks_v.append((rel0 + data_bytes, len(body), raw_bytes, fl or mpq_rebuild.F_EXISTS))
            out.write(body)
            data_bytes += len(body)
            hash_entries.append((fname, hashes, len(blocks_v) - 1))
        if all_items:
            tab = [None] * hm
            pending_ones = []
            for fname, (h1, h2), bi in hash_entries:
                if fname.startswith('unknown_files\\'):
                    pending_ones.append((h1, h2, bi))
                    continue
                i0 = M.hashstr(fname, 0) & (hm - 1)
                for k in range(hm):
                    i = (i0 + k) & (hm - 1)
                    if tab[i] is None:
                        tab[i] = (h1, h2, bi)
                        break
            pos = 0
            for h1, h2, bi in pending_ones:
                while pos < hm and tab[pos] is not None:
                    pos += 1
                if pos >= hm:
                    break
                tab[pos] = (h1, h2, bi)
                pos += 1
            hv = []
            for t in tab:
                hv += [0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFE] if t is None else [t[0], t[1], 0, t[2]]
        else:
            tab = [None] * hm
            for _name, (h1, h2), bi in hash_entries:
                i0 = M.hashstr(_name, 0) & (hm - 1)
                for k in range(hm):
                    i = (i0 + k) & (hm - 1)
                    if tab[i] is None:
                        tab[i] = (h1, h2, bi)
                        break
            hv = []
            for t in tab:
                hv += [0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF] if t is None else [t[0], t[1], 0, t[2]]
        bv = [v for b in blocks_v for v in b]
        hash_pos = rel0 + data_bytes
        block_pos = hash_pos + 16 * hm
        total = block_pos + 16 * len(blocks_v)
        out.write(M.encrypt(hv, M.HASH_TABLE_KEY))
        out.write(M.encrypt(bv, M.BLOCK_TABLE_KEY))
        stream = None
        if kept:
            stream = out.tell()
            _copy_span(kept['src'], kept['stream'][0], kept['stream'][1], out)
            out.seek(kept['base'] + kept['shift'])
            out.write(CAME + struct.pack('<IHH', stream, 2, kept['sector']))
        out.seek(len(map_header))
        out.write(struct.pack('<4sIIHHIIII', MPQ_MAGIC, 32, total, 0, sector_shift, hash_pos, block_pos, hm,
                              len(blocks_v)))
    return {'file_set': len(item_entries), 'bytes': os.path.getsize(output), 'all_items': all_items,
            'index_': {n: bi for n, _h, bi in hash_entries}, 'stream': stream}


def _copy_span(src, begin, end_pos, out, step_size=1 << 22):
    with open(src, 'rb') as fh:
        fh.seek(begin)
        missing = end_pos - begin
        while missing > 0:
            b = fh.read(min(step_size, missing))
            if not b:
                raise CameError('the original ended earlier than expected')
            out.write(b)
            missing -= len(b)


def kept_container(d):
    lay = layout(d)
    if lay is None:
        return False
    n = min(len(d), lay['base'])
    for o in range(0, n, 0x200):
        if bytes(d[o:o + 4]) != MPQ_MAGIC:
            continue
        hsize, _asize, ver = struct.unpack_from('<IIH', *M._slice_at(d, o + 4, 10))
        hpos, bpos = struct.unpack_from('<II', *M._slice_at(d, o + 0x10, 8))
        return hsize == 0x20 and ver == 0 and 0x20 <= hpos < len(d) - o and 0x20 <= bpos < len(d) - o
    return False


def _webp_to_texture(deposit, hash_entries, progress=None):
    from doctor.models import webp_texture
    details = {'found': 0, 'converted': 0, 'failed': 0}
    for fname, i in hash_entries:
        if fname.lower().startswith('unknown_files\\') or not webp_texture.has_texture_name(fname):
            continue
        if not webp_texture.is_webp(deposit.head_text(i, 12)):
            continue
        details['found'] += 1
        try:
            d = webp_texture.converte(deposit.read_data(i), fname)
        except Exception:
            details['failed'] += 1
            continue
        deposit.swap(i, d)
        details['converted'] += 1
        if progress and details['converted'] % 100 == 0:
            progress('webp: %d textures' % details['converted'])
    return details


def to_map(file_path, output, name_list=(), index=True, progress=None, all_items=False, jrp=False, keep_platform=False,
           extras=(), webp=False):
    import functools
    import tempfile
    deposit = _Deposit()
    try:
        root = os.path.join(tempfile.gettempdir(), 'devos_came_')
        r = _decrypt_records(file_path, root, name_list, index, progress, jrp, deposit)
        deposit_positions = [i for _dst, i in r.pop('_record_items')]
        r.pop('_unresolved_pairs')
        r['webp'] = _webp_to_texture(deposit, [(n, i) for (n, _t), i in zip(r['file_set'], deposit_positions)],
                                     progress) if webp else None
        item_entries = []
        for (fname, _size), (a, b), i in zip(r['file_set'], r['pairs'], deposit_positions):
            if fname.lower().startswith('unknown_files\\') and not all_items:
                continue
            item_entries.append((fname, (a, b), functools.partial(deposit.read_data, i)))
        if extras:
            existing_ones = set(n.lower() for n, _h, _p in item_entries)
            for fname, extra_path in extras:
                if fname.lower() in existing_ones:
                    raise CameError('the extra file %r already exists in the map' % fname)
                if isinstance(extra_path, (bytes, bytearray)):
                    item_entries.append((fname, None, functools.partial(deposit.read_data, deposit.place(extra_path))))
                    existing_ones.add(fname.lower())
                    continue
                if not os.path.isfile(extra_path):
                    raise CameError('the extra file %r is missing' % fname)
                with open(extra_path, 'rb') as fh:
                    item_entries.append((fname, None, functools.partial(deposit.read_data, deposit.place(fh.read()))))
                existing_ones.add(fname.lower())
        kept = None
        if keep_platform:
            kept, plat = _kept_plan(file_path, deposit, item_entries)
            item_entries = plat
        if progress:
            progress('writes the map: %d files (%s)' % (
                len(item_entries), ('%d unnamed go in by hash' % r['unnamed']) if all_items
                else ('%d unnamed are left out' % r['unnamed'])))
        w = _write_map(output, item_entries, _map_header(file_path), all_items=all_items, kept=kept)
        b = mpqread.Archive(output)
        error_list = []
        for fname, _h, p in item_entries:
            plaintext = _plaintext(p)
            if b.read('', bi=w['index_'][fname]) != plaintext:
                error_list.append(fname)
            elif not fname.lower().startswith('unknown_files\\') and b.read(fname) != plaintext:
                error_list.append(fname + ' (by name)')
        del b
        r.update(
            {
                'output': os.path.abspath(output),
                'files_in_map': len(item_entries),
                'all_items': all_items,
                'error_list': error_list,
            }
        )
        if kept:
            r['platform'] = dict(kept['report'], stream=w['stream'], base=kept['base'] + kept['shift'],
                                 records_equal=check_kept(file_path, output))
            if not r['platform']['records_equal']:
                error_list.append('the kept container does not read back as the original')
        return r
    finally:
        deposit.on_close()


def _kept_plan(file_path, deposit, item_entries):
    d, f, lay = _pairs_of(file_path)
    try:
        if lay['base'] + 0x200 + 8 > SCAN_LIMIT:
            raise CameError('the container header would leave the first 64 KB')
        sector = struct.unpack_from('<H', *M._slice_at(d, lay['base'] + 0x0E, 2))[0]
        plat = platform_files(d, lay)
        header = len(_map_header(file_path))
        kept = {'src': file_path, 'shift': 0x200, 'base': lay['base'], 'sector': sector,
                'prefix': (header, lay['record_count']), 'stream': (lay['record_count'], len(d))}
    finally:
        d.close()
        f.close()
    import functools
    by_hash = {h: i for i, (_n, h, _p) in enumerate(item_entries)}
    item_entries = list(item_entries)
    added, replaced = [], []
    for _k, (fname, hashes, record_body) in enumerate(plat):
        if fname in ('(listfile)', 'war3map.j', 'war3map.lua'):
            continue
        if hashes in by_hash and fname not in PLATFORM_FIRST:
            continue
        p = functools.partial(deposit.read_data, deposit.place(record_body))
        label = fname or 'unknown_files\\platform_%08X_%08X.bin' % hashes
        if hashes in by_hash:
            i = by_hash[hashes]
            item_entries[i] = (item_entries[i][0], hashes, p)
            replaced.append(label)
        else:
            item_entries.append((label, hashes, p))
            added.append(label)
    kept['report'] = {'added': added, 'replaced': replaced}
    return kept, item_entries


def check_kept(original, kept_map):
    fa = open(original, 'rb')
    fb = open(kept_map, 'rb')
    try:
        da = mmap.mmap(fa.fileno(), 0, access=mmap.ACCESS_READ)
        db = mmap.mmap(fb.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            la, lb = layout(da), layout(db)
            if la is None or lb is None or not kept_container(db) or kept_container(da):
                return False
            if hash_key(da, la)['key'] != hash_key(db, lb)['key']:
                return False
            ra, rb = list(record_count(da, la)), list(record_count(db, lb))
            if [x[:3] for x in ra] != [x[:3] for x in rb] or lb['end_pos'] != len(db):
                return False
            ia, ib = la['record_count'], lb['record_count']
            return hashlib.sha256(da[ia:la['end_pos']]).digest() == hashlib.sha256(db[ib:lb['end_pos']]).digest()
        finally:
            da.close()
            db.close()
    finally:
        fa.close()
        fb.close()

