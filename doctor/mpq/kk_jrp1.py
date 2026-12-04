# The KK platform JRP1 resource protection (each file in its own AES-256-GCM envelope): the master key from the platform SDK the map carries, every envelope opened back into its model or texture.
import os
import struct


HERE = os.path.dirname(os.path.abspath(__file__))

MAGIC = b'JRP1'
HEADER_LINES = 0xA0
TYPES = (1, 2, 3)


def is_jrp1(d):
    if not d or len(d) < 16 or bytes(d[:4]) != MAGIC:
        return False
    version_num, sz = struct.unpack_from('<HH', d, 4)
    kind = struct.unpack_from('<I', d, 8)[0]
    return version_num == 1 and sz == HEADER_LINES and kind in TYPES


def type_of(d):
    if not is_jrp1(d):
        return None
    return struct.unpack_from('<I', d, 8)[0]


def header_text(d):
    if not is_jrp1(d):
        return None
    return {'kind': struct.unpack_from('<I', d, 8)[0], 'A': bytes(d[0x10:0x20]), 'B': bytes(d[0x20:0x30]),
            'nonce': bytes(d[0x30:0x3C]), 'wrapped_key': bytes(d[0x3C:0x5C]), 'tag': bytes(d[0x5C:0x6C])}


MASTER_SEEDS = (0x7598BD8210A40261, 0x40DE22D58B4423A2, 0x9752CDDAAE0DD1DC)
MASTER_FNV = 0x7AFEAEFBE5029B89
MASTER_PROFILES = {
    '231ccf80afdf8b8e4e8a90435f00f67b256780bf84c8a432bb2cee3d7c2a5d88': 0x5E1628,
}
MASTER_CACHE = os.environ.get('KK_JRP1_CACHE') or os.path.join(HERE, '..', 'cache', 'jrp1_sdk.json')
_M64 = (1 << 64) - 1


class JrpError(Exception):
    pass


def _lane_tables():
    out = []
    for v, seed in enumerate(MASTER_SEEDS):
        st = seed
        pos = []
        for i in range(32):
            st ^= st >> 12
            st ^= (st << 25) & _M64
            st ^= st >> 27
            n = (i + v) % 7 + 1
            m = (st * 29) & 0xFF
            pos.append(bytes((((c >> n) | (c << (8 - n))) & 0xFF) ^ m for c in range(256)))
        out.append(pos)
    return out


_TABLES = None


def _fnv64(data):
    h = 0xCBF29CE484222325
    for c in data:
        h = ((h ^ c) * 0x100000001B3) & _M64
    return h


def unmask_master(raw96):
    global _TABLES
    if _TABLES is None:
        _TABLES = _lane_tables()
    if len(raw96) != 96:
        return None
    t0, t1, t2 = _TABLES
    key = bytes(t0[i][raw96[i]] ^ t1[i][raw96[32 + i]] ^ t2[i][raw96[64 + i]] for i in range(32))
    return key if _fnv64(key) == MASTER_FNV else None


def _pe_sections(pe):
    if len(pe) < 0x40 or pe[:2] != b'MZ':
        return []
    e = struct.unpack_from('<I', pe, 0x3C)[0]
    if e + 0x18 > len(pe) or pe[e:e + 4] != b'PE\0\0':
        return []
    n = struct.unpack_from('<H', pe, e + 6)[0]
    first = e + 0x18 + struct.unpack_from('<H', pe, e + 0x14)[0]
    out = []
    for i in range(n):
        s = first + 40 * i
        if s + 40 > len(pe):
            break
        _vs, current_val, rsize, rptr = struct.unpack_from('<4I', pe, s + 8)
        out.append((current_val, rsize, rptr, struct.unpack_from('<I', pe, s + 0x24)[0]))
    return out


def _at_rva(pe, rva, size):
    for current_val, rsize, rptr, _ch in _pe_sections(pe):
        if current_val <= rva and rva + size <= current_val + rsize and rptr + (rva - current_val) + size <= len(pe):
            o = rptr + (rva - current_val)
            return pe[o:o + size]
    return None


def _cache_read():
    try:
        import json
        with open(MASTER_CACHE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _cache_write(sha, rva):
    import json
    c = _cache_read()
    c[sha] = {'rva': rva}
    try:
        os.makedirs(os.path.dirname(MASTER_CACHE), exist_ok=True)
        with open(MASTER_CACHE, 'w', encoding='utf-8') as f:
            json.dump(c, f, indent=1, sort_keys=True)
    except OSError:
        pass


def master_key(pe, sha=None, search=True, progress_cb=None):
    if not pe:
        return None
    if sha is None:
        import hashlib
        sha = hashlib.sha256(pe).hexdigest()
    for how, rva in (('profile', MASTER_PROFILES.get(sha)), ('cache', (_cache_read().get(sha) or {}).get('rva'))):
        if rva is None:
            continue
        raw = _at_rva(pe, rva, 96)
        key = unmask_master(raw) if raw else None
        if key:
            return {'key': key, 'how': how, 'rva': rva}
    if not search:
        return None
    seen = 0
    secs = [s for s in _pe_sections(pe) if (s[3] & 0x40000000) and s[1] >= 96]
    secs.sort(key=lambda s: bool(s[3] & 0x20000000))
    for current_val, rsize, rptr, _ch in secs:
        end = min(rptr + rsize, len(pe)) - 96
        for o in range(rptr, end + 1, 4):
            seen += 1
            key = unmask_master(pe[o:o + 96])
            if key:
                rva = current_val + (o - rptr)
                _cache_write(sha, rva)
                return {'key': key, 'how': 'search', 'rva': rva}
            if progress_cb and seen % 100000 == 0:
                progress_cb('JRP1: searching the master key, %d windows' % seen)
    return None


def _hkdf32(ikm, salt, info):
    import hashlib
    import hmac
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    return hmac.new(prk, info + b'\x01', hashlib.sha256).digest()


def _derive(key, d, label, extra=b''):
    return _hkdf32(key, bytes(d[0x20:0x30]), label + bytes(d[0x10:0x20]) + bytes(d[0x08:0x0C]) + extra)


def _gcm_open(key, nonce, ct, tag, aad):
    try:
        from Crypto.Cipher import AES
    except ImportError as e:
        raise JrpError('pycryptodome is missing: python -m pip install -r requirements.txt') from e
    c = AES.new(key, AES.MODE_GCM, nonce=nonce)
    c.update(aad)
    try:
        return c.decrypt_and_verify(ct, tag)
    except ValueError:
        raise JrpError('authentication failed') from None


def _zstd():
    try:
        from compression import zstd
        return zstd.decompress, lambda b: zstd.compress(b, level=3)
    except ImportError:
        try:
            import zstandard
        except ImportError as e:
            raise JrpError('zstd is missing (Python 3.14 has it)') from e
        return (lambda b: zstandard.ZstdDecompressor().decompress(b, max_output_size=1 << 30),
                lambda b: zstandard.ZstdCompressor(level=3).compress(b))


def _lane_order(seg_key, sid):
    import hashlib
    import hmac
    base = b'JRP1/byteweave/v1' + struct.pack('<I', sid)
    return sorted(range(8), key=lambda f: (hmac.new(seg_key, base + struct.pack('<I', f), hashlib.sha256).digest(), f))


def _unweave(buf, seg_key, sid):
    out = bytearray(len(buf))
    p = 0
    for lane in _lane_order(seg_key, sid):
        n = len(buf) // 8 + (1 if lane < len(buf) % 8 else 0)
        out[lane::8] = buf[p:p + n]
        p += n
    if p != len(buf):
        raise JrpError('byteweave length')
    return bytes(out)


_ENTRY = struct.Struct('<IIIHHIIIQI12s16sI')


def open_envelope(d, key, limit=256 * 1024 * 1024):
    d = bytes(d)
    if not is_jrp1(d) or len(d) < HEADER_LINES:
        raise JrpError('not a JRP1 envelope')
    envelope_kind = struct.unpack_from('<I', d, 8)[0]
    isize = struct.unpack_from('<I', d, 0x78)[0]
    start, total, zero = struct.unpack_from('<QQI', d, 0x8C)
    if struct.unpack_from('<I', d, 0x0C)[0] or zero or start != HEADER_LINES + isize or total != len(d):
        raise JrpError('header bounds')
    ckey = _gcm_open(_derive(key, d, b'JRP1/key-envelope/v1'), d[0x30:0x3C], d[0x3C:0x5C], d[0x5C:0x6C], d[:0x30])
    idx = _gcm_open(_derive(ckey, d, b'JRP1/index/v1'), d[0x6C:0x78], d[HEADER_LINES:start], d[0x7C:0x8C],
                    d[:0x7C] + d[0x8C:0xA0])
    if len(idx) < 30:
        raise JrpError('index too short')
    ver, ikind, _magic, size, mlen, count, esize, res = struct.unpack_from('<HIIQIIHH', idx, 0)
    if ver != 1 or ikind != envelope_kind or esize != _ENTRY.size or res or size > limit or \
            len(idx) != 30 + mlen + count * _ENTRY.size:
        raise JrpError('index header')
    meta = idx[30:30 + mlen]
    unzstd, _z = _zstd()
    segs = []
    used = []
    for i in range(count):
        raw = idx[30 + mlen + i * _ENTRY.size:30 + mlen + (i + 1) * _ENTRY.size]
        sid, stype, dst, codec, tr, dsize, isz, csize, off, esz, nonce, tag, z = _ENTRY.unpack(raw)
        if z or esz != csize or dsize != isz or dsize > limit:
            raise JrpError('segment %d sizes' % sid)
        a, b = start + off, start + off + esz
        if a < start or b > len(d):
            raise JrpError('segment %d outside the file' % sid)
        used.append((a, b))
        skey = _derive(ckey, d, b'JRP1/segment/v1', struct.pack('<II', sid, stype))
        body = _gcm_open(skey, nonce, d[a:b], tag, d[:0x30] + d[0x8C:0x9C] + raw[:52])
        if (codec, tr) == (1, 1):
            body = _unweave(unzstd(body), skey, sid)
        elif (codec, tr) != (0, 0) or envelope_kind != 2 or stype != 0x3FF:
            raise JrpError('segment %d codec %d/%d' % (sid, codec, tr))
        if len(body) != dsize:
            raise JrpError('segment %d decoded size' % sid)
        segs.append((sid, stype, dst, body))
    used.sort()
    if any(x[1] > y[0] for x, y in zip(used, used[1:])):
        raise JrpError('segments overlap in the file')
    if envelope_kind == 1:
        out = _mdx_from(segs)
    elif envelope_kind == 3:
        if len(segs) != 1 or segs[0][:3] != (0, 0, 0):
            raise JrpError('TGA segments')
        out = segs[0][3]
    else:
        out = _blp_from(segs, meta, size)
    if len(out) != size:
        raise JrpError('rebuilt %d bytes, the index says %d' % (len(out), size))
    return out


def _mdx_from(segs):
    segs = sorted(segs)
    if [s[0] for s in segs] != list(range(len(segs))):
        raise JrpError('MDX segment ids')
    parts = [b'MDLX']
    for n, (_sid, stype, dst, body) in enumerate(segs):
        if stype == 0xFFFFFFFE:
            if n != len(segs) - 1:
                raise JrpError('MDX raw tail not last')
            parts.append(body)
        else:
            if stype != dst:
                raise JrpError('MDX chunk tag')
            parts.append(struct.pack('<II', stype, len(body)) + body)
    return b''.join(parts)


def _blp_from(segs, meta, size):
    if len(meta) != 236 or meta[80:84] != b'BLP1':
        raise JrpError('BLP metadata')
    ver, _mode, osize, nmips, words = struct.unpack_from('<HHIII', meta, 0)
    mips = [m for m in struct.unpack_from('<16I', meta, 16) if m != 0xFFFFFFFF]
    if ver != 1 or osize != size or len(mips) != nmips or size < 156:
        raise JrpError('BLP metadata fields')
    refs = set(mips) | ({words} if words != 0xFFFFFFFF else set())
    out = bytearray(size)
    out[:156] = meta[80:236]
    spans = [(0, 156)]
    for sid, stype, dst, body in segs:
        if stype == 0x3FF:
            if sid in refs:
                raise JrpError('BLP auxiliary segment used as image data')
            continue
        if stype < 0x400 and sid not in refs:
            raise JrpError('BLP segment %d not referenced' % sid)
        a, b = dst, dst + len(body)
        if a < 156 or b > size:
            raise JrpError('BLP segment %d outside the file' % sid)
        for x, y in spans:
            lo, hi = max(a, x), min(b, y)
            if hi > lo and out[lo:hi] != body[lo - a:hi - a]:
                raise JrpError('BLP segments disagree')
        out[a:b] = body
        spans.append((a, b))
    reach = 0
    for x, y in sorted(spans):
        if x > reach:
            raise JrpError('BLP gap at %d' % reach)
        reach = max(reach, y)
    if reach != size:
        raise JrpError('BLP not covered to its end')
    return bytes(out)


def probe_scan(a, cap=None, progress=None):
    from doctor.mpq import mpqnames
    types = {}
    n = 0
    for bi in a.pointed_blocks():
        if cap is not None and bi >= cap:
            break
        try:
            d = mpqnames.read_unnamed(a, bi, whole=False)
        except Exception:
            continue
        if d and is_jrp1(d):
            n += 1
            t = type_of(d)
            types[t] = types.get(t, 0) + 1
        if progress and n and n % 500 == 0:
            progress('JRP1: %d files' % n)
    return {'file_set': n, 'types': types} if n else None

