# The models and textures of that engine masked one byte in four (the Qimp trailer): the key from the file name, or from the file, checked by the reader.
import collections
import os
import re
import struct
import sys



L_MAX = 64
TRAILER = b'Qimp\x02'
MDX_TAGS = (b'VERS', b'MODL', b'SEQS', b'GLBS', b'MTLS', b'TEXS', b'TXAN', b'GEOS', b'GEOA', b'BONE', b'LITE', b'HELP',
            b'ATCH', b'PIVT', b'PREM', b'PRE2', b'RIBB', b'EVTS', b'CAMS', b'CLID', b'BPOS', b'FAFX', b'CORN', b'SNDS')
_BY_SUFFIX = dict((t[1:], t) for t in MDX_TAGS)


SALT = b'375g4Oi3Z'


def is_masked(d):
    if len(d) < 16 or bytes(d[-5:-1]) != TRAILER[:4]:
        return None
    if d[1:4] == b'DLX' and d[:1] != b'M':
        return 'mdx'
    if d[1:4] == b'LP1' and d[:1] != b'B':
        return 'blp'
    return 'other'


def key_from_name(fname):
    b = fname.encode('utf-8', 'surrogateescape') if isinstance(fname, str) else bytes(fname)
    b = b.rsplit(b'\\', 1)[-1]
    return bytes(c + 32 if 65 <= c <= 90 else c for c in b) + SALT


def unmask(d, P):
    out = bytearray(d[:-5])
    m = len(P)
    for i in range(0, len(out), 4):
        out[i] ^= P[i % m]
    return bytes(out)


def applies(d, hash_key):
    out = bytearray(d)
    L = len(hash_key)
    for j in range(0, (len(out) + 3) // 4):
        out[4 * j] ^= hash_key[j % L]
    return bytes(out)


def _weak(d):
    return [(j, d[4 * j]) for j in range(1, len(d) // 4) if d[4 * j + 1:4 * j + 4] == b'\0\0\0']


def _strong_mdx(d):
    n = len(d)

    def tags_at(q):
        if q == n:
            return True
        if q + 8 > n:
            return False
        if q % 4 == 0:
            return bytes(d[q + 1:q + 4]) in _BY_SUFFIX
        return bytes(d[q:q + 4]) in MDX_TAGS

    def advance(p, max_depth):
        if p == n:
            return []
        if max_depth > 4000 or not tags_at(p):
            return None
        obs = []
        if p % 4 == 0:
            obs.append((p // 4, d[p] ^ _BY_SUFFIX[bytes(d[p + 1:p + 4])][0]))
        field_id = bytearray(d[p + 4:p + 8])
        k = (4 - (p + 4) % 4) % 4
        cands = []
        for v in range(256):
            field_id[k] = v
            q = p + 8 + struct.unpack('<I', bytes(field_id))[0]
            if tags_at(q):
                cands.append((v, q))
        for v, q in cands:
            remainder = advance(q, max_depth + 1)
            if remainder is not None:
                return obs + [((p + 4 + k) // 4, d[p + 4 + k] ^ v)] + remainder
        return None

    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    r = advance(4, 0)
    return [(0, d[0] ^ ord('M'))] + (r or [])


def _strong_blp(d):
    obs = [(0, d[0] ^ ord('B'))]
    if d[5:8] == b'\0\0\0':
        pass
    for j in range(40, len(d) // 4 - 1):
        if d[4 * j + 3] == 0xFF:
            obs.append((j + 1, d[4 * j + 4]))
    return obs


def _resolve(n4, strong, weak, Lmax=L_MAX):
    for L in range(1, Lmax + 1):
        votes = collections.defaultdict(collections.Counter)
        conflict = False
        fixed_ones = {}
        for j, v in strong:
            r = j % L
            if r in fixed_ones and fixed_ones[r] != v:
                conflict = True
                break
            fixed_ones[r] = v
        if conflict:
            continue
        for j, v in weak:
            votes[j % L][v] += 1
        hash_key = bytearray(L)
        ok = True
        for r in range(L):
            if r in fixed_ones:
                hash_key[r] = fixed_ones[r]
                continue
            c = votes.get(r)
            if not c:
                ok = False
                break
            (v, a), = c.most_common(1)
            if a < 2 or a < 0.6 * sum(c.values()):
                ok = False
                break
            hash_key[r] = v
        if ok and L <= n4:
            yield L, bytes(hash_key)


RX_LIGHT_TRACK = re.compile(rb'KL[A-Z0-9]{2}')


def _check_mdx(c, short_light=False):
    if c[:4] != b'MDLX':
        return False
    n, p = len(c), 4
    vers = None
    last_pos = None
    while p < n:
        if p + 8 > n or bytes(c[p:p + 4]) not in MDX_TAGS:
            return bool(short_light and last_pos == b'LITE' and vers in (800, 900, 1000, 1100)
                        and RX_LIGHT_TRACK.fullmatch(bytes(c[p:p + 4])))
        last_pos = bytes(c[p:p + 4])
        sz = struct.unpack_from('<I', c, p + 4)[0]
        if c[p:p + 4] == b'VERS' and sz == 4:
            vers = struct.unpack_from('<I', c, p + 8)[0]
        p += 8 + sz
    return p == n and vers in (800, 900, 1000, 1100)


def _check_blp(c):
    if c[:4] != b'BLP1':
        return False
    try:
        from doctor.models import blpread
        info = blpread.header_bytes(c)
        blpread._data_bytes(c, info, 0)
        return True
    except Exception:
        return False


POW2 = frozenset(1 << i for i in range(8))
JPEG_MARKERS = (0x00, 0xC0, 0xC2, 0xC4, 0xDA, 0xD9, 0xD8, 0xDB, 0xDD, 0xFE, 0xE0) + tuple(range(0xD0, 0xD8))
ASCII_LETTERS = frozenset(b'abcdefghijklmnopqrstuvwxyz0123456789_-. ()')
NAME_LETTERS = frozenset(b'abcdefghijklmnopqrstuvwxyz0123456789_-. ()[]#&+,=@~!$%^{}\'') | frozenset(range(0x80, 0x100))


HUFFMAN_DEFAULT = tuple(bytes.fromhex(x) for x in (
    '00010501010101010100000000000000000102030405060708090a0b',
    '0002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a1617'
    '18191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92'
    '939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3'
    'f4f5f6f7f8f9fa',
    '00030101010101010101010000000000000102030405060708090a0b',
    '00020102040403040705040400010277000102031104052131061241510761711322328108144291a1b1c109233352f0156272d10a162434e1'
    '25f11718191a262728292a35363738393a434445464748494a535455565758595a636465666768696a737475767778797a8283848586878889'
    '8a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3'
    'f4f5f6f7f8f9fa'))


def _note_huffman(d, begin, end_pos):
    obs = []
    for t in HUFFMAN_DEFAULT:
        n = len(t)
        for p in range(begin, max(begin, end_pos - n + 1)):
            if all(d[p + i] == t[i] for i in range(n) if (p + i) % 4):
                obs += [((p + i) // 4, d[p + i] ^ t[i]) for i in range(n) if (p + i) % 4 == 0]
                break
    return obs


def _restore_blp(d, cap=200000, with_prior=False, letters=None, extra=()):
    import itertools
    n = len(d)
    if n < 170 or d[161] != 0xD8:
        return None, None, 'not a JPEG BLP1 (paletted: not handled)'

    def hi(o):
        return struct.unpack_from('<I', d, o)[0] >> 8
    strong = [(0, d[0] ^ ord('B')), (40, d[160] ^ 0xFF)] + list(extra)
    if d[162:164] == b'\xff\xdb' and d[165] == 0x43:
        strong.append((41, d[164]))
    for o, v in ((n - 2, 0xFF), (n - 1, 0xD9)):
        if o % 4 == 0:
            strong.append((o // 4, d[o] ^ v))
    in_use = [i for i in range(16) if i == 0 or hi(28 + 4 * i) or hi(92 + 4 * i)]
    for i in range(16):
        if i not in in_use:
            strong += [(7 + i, d[28 + 4 * i]), (23 + i, d[92 + 4 * i])]
    begin = ((hi(28) + 1) << 8) + 3
    vote_obs = [(j + 1, d[4 * j + 4]) for j in range(begin // 4, n // 4 - 1) if d[4 * j + 3] == 0xFF]
    nameless = {1: frozenset((0,)), 2: frozenset((0, 1, 4, 8)), 6: frozenset((0, 1))}
    for j in (3, 4):
        if hi(4 * j) == 0:
            nameless[j] = POW2

    def chain_ok(c):
        offs = [struct.unpack_from('<I', c, 28 + 4 * i)[0] for i in in_use]
        sizes = [struct.unpack_from('<I', c, 92 + 4 * i)[0] for i in in_use]
        h = struct.unpack_from('<I', c, 156)[0]
        if offs[0] != 160 + h:
            return False
        pairs = sorted(set(zip(offs, sizes)))
        if len(set(o for o, _t in pairs)) != len(pairs):
            return False
        for a in range(len(pairs) - 1):
            if pairs[a][0] + pairs[a][1] != pairs[a + 1][0]:
                return False
        return pairs[0][0] == offs[0] and pairs[-1][0] + pairs[-1][1] == n
    import math
    tail = b'.blp' + SALT
    if with_prior:
        forms = []
        for m in range(len(tail) + 1, 120):
            Lm = m // math.gcd(4, m)
            s0 = m - len(tail)
            fx = {}
            for r in range(Lm):
                q = (4 * r) % m
                if q >= s0:
                    fx[r] = tail[q - s0]
            forms.append((Lm, fx))
    else:
        forms = [(L, {}) for L in range(1, L_MAX + 1)]
    for L, fixed0 in forms:
        fixed_ones = dict(fixed0)
        invalid = False
        for j, v in strong:
            if fixed_ones.setdefault(j % L, v) != v:
                invalid = True
                break
        if invalid:
            continue
        votes = collections.defaultdict(collections.Counter)
        nobs = collections.Counter()
        for j, v in vote_obs:
            nobs[j % L] += 1
            for m in JPEG_MARKERS:
                votes[j % L][v ^ m] += 1
        options = []
        for r in range(L):
            if r in fixed_ones:
                options.append((fixed_ones[r],))
                continue
            cand = set(letters or NAME_LETTERS) if with_prior else set(range(256))
            for j in range(1, 40):
                if j % L == r and j in nameless:
                    cand &= set(x ^ d[4 * j] for x in nameless[j])
            c = votes.get(r)
            if c:
                topo = max(c[v] for v in cand) if cand else 0
                if topo >= max(2, 0.8 * nobs[r]):
                    cand = set(v for v in cand if c[v] == topo)
            if not cand:
                invalid = True
                break
            options.append(tuple(sorted(cand)))
        if invalid:
            continue
        total = 1
        for o in options:
            total *= len(o)
        if total > cap:
            continue
        for hash_key in itertools.product(*options):
            hash_key = bytes(hash_key)
            header = applies(d[:160], hash_key)
            if not chain_ok(header + d[160:]):
                continue
            c = applies(d, hash_key)
            if _check_blp(c):
                return c, L, hash_key
    return None, None, 'no key the reader accepts (%d strong, %d stuffing votes)' % (len(strong), len(vote_obs))


PNG_CHUNK_TYPES = (b'IHDR', b'PLTE', b'IDAT', b'IEND', b'tRNS', b'gAMA', b'cHRM', b'sRGB', b'iCCP', b'sBIT', b'bKGD',
                   b'pHYs', b'tIME', b'tEXt', b'zTXt', b'iTXt', b'hIST', b'sPLT', b'eXIf', b'acTL', b'fcTL', b'fdAT')
PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'


def _png_chunks(d):
    n = len(d)

    def tag_at(q):
        if q + 12 > n:
            return None
        t = bytes(d[q + 4:q + 8])
        achou = [x for x in PNG_CHUNK_TYPES if all(x[i] == t[i] for i in range(4) if (q + 4 + i) % 4)]
        return achou[0] if len(achou) == 1 else None

    def advance(q, max_depth):
        if max_depth > 5000:
            return None
        kind = tag_at(q)
        if kind is None:
            return None
        k = (4 - q % 4) % 4
        field_id = bytearray(d[q:q + 4])
        for v in range(256):
            field_id[k] = v
            t = struct.unpack('>I', bytes(field_id))[0]
            end_pos = q + 12 + t
            if kind == b'IEND':
                if t == 0 and end_pos == n:
                    return [(q, t, kind)], [(q + k, v)]
                continue
            if end_pos > n:
                continue
            r = advance(end_pos, max_depth + 1)
            if r is not None:
                return [(q, t, kind)] + r[0], [(q + k, v)] + r[1]
        return None
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    r = advance(8, 0)
    if r is None:
        return None
    chunks, plain_ones = r
    for p, _t, kind in chunks:
        plain_ones += [(p + 4 + i, kind[i]) for i in range(4) if (p + 4 + i) % 4 == 0]
    plain_ones += [(i, PNG_SIGNATURE[i]) for i in (0, 4)]
    return chunks, plain_ones


def _resolve_gf2(line_list, nvar):
    piv = {}
    for m, b in line_list:
        while m:
            c = m.bit_length() - 1
            if c not in piv:
                break
            pm, pb = piv[c]
            m ^= pm
            b ^= pb
        if m == 0:
            if b:
                return None
            continue
        piv[m.bit_length() - 1] = (m, b)
    val = 0
    for c in sorted(piv):
        m, b = piv[c]
        rest = m & ~(1 << c) & val
        if (b ^ (bin(rest).count('1') & 1)) & 1:
            val |= 1 << c
    return val, nvar - len(piv)


def _restore_png(d):
    import math
    import zlib
    r = _png_chunks(d)
    if r is None:
        return None, None, 'PNG: the chunk walk does not close'
    chunks, plain_ones = r
    tail = b'.png' + SALT
    zero = {}
    for m in range(len(tail) + 1, 160):
        L = m // math.gcd(4, m)
        s0 = m - len(tail)
        line_list = []
        for rr in range(L):
            q = (4 * rr) % m
            if q >= s0:
                line_list += [(1 << (8 * rr + b), tail[q - s0] >> b & 1) for b in range(8)]
        for pos, v in plain_ones:
            kv = d[pos] ^ v
            rr = (pos // 4) % L
            line_list += [(1 << (8 * rr + b), kv >> b & 1) for b in range(8)]
        if _resolve_gf2(line_list, 8 * L) is None:
            continue
        for p, t, _kind in chunks:
            begin, end_pos = p + 4, p + 8 + t
            seg = bytes(d[begin:end_pos])
            base = zlib.crc32(seg) ^ int.from_bytes(d[end_pos:end_pos + 4], 'big')
            if len(seg) not in zero:
                zero[len(seg)] = zlib.crc32(bytes(len(seg)))
            cols = []
            for rr in range(L):
                pos = [i for i in range((begin + 3) // 4 * 4, end_pos, 4) if (i // 4) % L == rr]
                for b in range(8):
                    eff = 0
                    if pos:
                        e = bytearray(len(seg))
                        for i in pos:
                            e[i - begin] = 1 << b
                        eff = zlib.crc32(bytes(e)) ^ zero[len(seg)]
                    for i in range(end_pos, end_pos + 4):
                        if i % 4 == 0 and (i // 4) % L == rr:
                            eff ^= (1 << b) << (8 * (3 - (i - end_pos)))
                    cols.append(eff)
            for bit in range(32):
                mm = 0
                for c, eff in enumerate(cols):
                    if eff >> bit & 1:
                        mm |= 1 << c
                line_list.append((mm, base >> bit & 1))
        sol = _resolve_gf2(line_list, 8 * L)
        if sol is None or sol[1]:
            continue
        hash_key = bytes((sol[0] >> (8 * rr)) & 0xFF for rr in range(L))
        c = applies(d, hash_key)
        if c[:8] == PNG_SIGNATURE and _check_png(c):
            return c, L, hash_key
    return None, None, 'PNG: no key closes every CRC with nothing left free'


def _check_png(c):
    import zlib
    p, idat, ihdr = 8, b'', None
    while p + 12 <= len(c):
        t = struct.unpack_from('>I', c, p)[0]
        kind = c[p + 4:p + 8]
        if p + 12 + t > len(c) or zlib.crc32(c[p + 4:p + 8 + t]) != struct.unpack_from('>I', c, p + 8 + t)[0]:
            return False
        if kind == b'IHDR':
            ihdr = c[p + 8:p + 8 + t]
        elif kind == b'IDAT':
            idat += c[p + 8:p + 8 + t]
        elif kind == b'IEND':
            break
        p += 12 + t
    if ihdr is None or len(ihdr) != 13 or p + 12 != len(c):
        return False
    try:
        raw = zlib.decompress(idat)
    except zlib.error:
        return False
    w, h, max_depth, color, _c, _f, entry_rel = struct.unpack('>IIBBBBB', ihdr)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    if channels is None:
        return False
    if entry_rel == 0:
        return len(raw) == h * (1 + (w * channels * max_depth + 7) // 8)
    return len(raw) > 0


def _restore_paletted_blp(d, cap=200000, all_entries=False):
    import itertools
    import math
    n = len(d)
    if n < 1180 + 1 or d[1:4] != b'LP1':
        return None, None, 'not a BLP1'

    def hi(o):
        return struct.unpack_from('<I', d, o)[0] >> 8
    if hi(28) != 1180 >> 8:
        return None, None, 'not a paletted BLP1 (the first mip is not at 1180)'
    ws = [x for x in (1 << i for i in range(14)) if x >> 8 == hi(12)]
    hs = [x for x in (1 << i for i in range(14)) if x >> 8 == hi(16)]
    in_use = [i for i in range(16) if hi(28 + 4 * i) or hi(92 + 4 * i) or i == 0]
    headers = []
    for alfa in (0, 1, 4, 8):
        for w in ws:
            for h in hs:
                level_list = []
                for k in range(16):
                    a, b = max(1, w >> k), max(1, h >> k)
                    level_list.append(a * b + (a * b * alfa + 7) // 8)
                headers.append((alfa, w, h, level_list))
    tail = b'.blp' + SALT
    hits = []
    for m in range(len(tail) + 1, 160):
        L = m // math.gcd(4, m)
        if L > 39:
            continue
        s0 = m - len(tail)
        fixed_ones = {}
        for r in range(L):
            q = (4 * r) % m
            if q >= s0:
                fixed_ones[r] = tail[q - s0]
        for alfa, w, h, level_list in headers:
            known = {0: ord('B'), 1: 1, 2: alfa, 3: w & 0xFF, 4: h & 0xFF, 7: 1180 & 0xFF,
                     23: level_list[0] & 0xFF}
            for i in range(16):
                if i not in in_use:
                    known[7 + i] = 0
                    known[23 + i] = 0
            options_j = {5: (3, 4, 5), 6: (0, 1)}
            sums = sorted(set(1180 + sum(level_list[:k]) for k in range(1, 16)))
            for i in in_use:
                if i:
                    options_j[7 + i] = tuple(sorted(set(x & 0xFF for x in sums if x >> 8 == hi(28 + 4 * i))))
                    options_j[23 + i] = tuple(sorted(set(x & 0xFF for x in level_list if x >> 8 == hi(92 + 4 * i))))
            cand = {}
            invalid = False
            for r in range(L):
                c = set(range(256)) if r not in fixed_ones else {fixed_ones[r]}
                for j in range(r, 39, L):
                    if j in known:
                        c &= {d[4 * j] ^ known[j]}
                    elif j in options_j:
                        c &= set(d[4 * j] ^ v for v in options_j[j])
                if not c or len(c) == 256:
                    invalid = True
                    break
                cand[r] = sorted(c)
            if invalid:
                continue
            total = 1
            for r in range(L):
                total *= len(cand[r])
            if total > cap:
                continue
            for hash_key in itertools.product(*(cand[r] for r in range(L))):
                hash_key = bytes(hash_key)
                c = applies(d, hash_key)
                compr, alfa2, w2, h2, _t, mips = struct.unpack_from('<IIIIII', c, 4)
                if (compr, alfa2, w2, h2) != (1, alfa, w, h) or mips > 1:
                    continue
                offs = struct.unpack_from('<16I', c, 28)
                sizes = struct.unpack_from('<16I', c, 92)
                pairs = sorted(set((offs[i], sizes[i]) for i in in_use))
                if pairs[0] != (1180, level_list[0]) or any(t not in level_list for _o, t in pairs):
                    continue
                if any(pairs[a][0] + pairs[a][1] != pairs[a + 1][0] for a in range(len(pairs) - 1)):
                    continue
                if pairs[-1][0] + pairs[-1][1] != n or not _check_blp(c):
                    continue
                if all(x[0] != c for x in hits):
                    hits.append((c, L, hash_key))
            if len(hits) > 1 and not all_entries:
                return None, None, 'paletted BLP1: more than one key passes the header'
    if all_entries:
        return hits
    if len(hits) == 1:
        return hits[0]
    return None, None, 'paletted BLP1: no key gives a coherent header'


def jpeg_template(c):
    if len(c) < 170 or c[:4] != b'BLP1' or struct.unpack_from('<I', c, 4)[0] != 0:
        return None
    jh = struct.unpack_from('<I', c, 156)[0]
    return bytes(c[156:160 + jh]) if 4 <= jh <= 4096 and 160 + jh <= len(c) else None


def _note_templates(d, templates):
    for m in templates:
        n = len(m)
        if len(d) >= 156 + n and all(d[156 + i] == m[i] for i in range(n) if (156 + i) % 4):
            yield [((156 + i) // 4, d[156 + i] ^ m[i]) for i in range(0, n, 4)]


def restore(d, attempts=6, fname=None, templates=()):
    kind = is_masked(d)
    info = {'kind': kind, 'L': None, 'hash_key': None, 'reason': None, 'by_name': False}
    if kind is None:
        info['reason'] = 'not masked'
        return None, info
    if fname:
        P = key_from_name(fname)
        c = unmask(d, P)
        if kind == 'other' or (_check_mdx(c) if kind == 'mdx' else _check_blp(c)):
            info.update(hash_key=P.decode('latin-1'), L=len(P), by_name=True)
            return c, info
        if kind == 'mdx' and _check_mdx(c, short_light=True):
            info.update(hash_key=P.decode('latin-1'), L=len(P), by_name=True, short_light=True)
            return c, info
    if kind == 'other':
        body = bytes(d[:-len(TRAILER)])
        if (body[:4] == b'BLP1' and _check_blp(body)) or (body[:4] == b'MDLX' and _check_mdx(body)):
            info.update(reason=None, plaintext=True)
            return body, info
        if body[1:4] == b'PNG':
            c, L, hash_key = _restore_png(body)
            if c is not None:
                info.update(L=L, hash_key=hash_key.decode('latin-1'), png=True)
                return c, info
            info['reason'] = hash_key
            return None, info
        info['reason'] = 'masked file of another type: only its name gives the key'
        return None, info
    d = bytes(d[:-len(TRAILER)])
    if kind == 'blp' and len(d) > 1180 and d[161] != 0xD8:
        c, L, hash_key = _restore_paletted_blp(d)
        if c is None:
            info['reason'] = hash_key
            return None, info
        info.update(L=L, hash_key=hash_key.decode('latin-1'), given_palette=True)
        return c, info
    if kind == 'blp':
        c, L, hash_key = _restore_blp(d, cap=4096)
        if c is None:
            c, L, hash_key = _restore_blp(d, with_prior=True)
        if c is None:
            c, L, hash_key = _restore_blp(d, cap=3000000, with_prior=True, letters=ASCII_LETTERS)
            if c is not None:
                info['prior'] = True
        if c is None and len(d) > 170 and d[161] == 0xD8:
            extra = _note_huffman(d, 160, min(len(d), 160 + (struct.unpack_from('<I', d, 156)[0] >> 8 << 8) + 1024))
            if extra:
                for letters in (None, ASCII_LETTERS):
                    c, L, hash_key = _restore_blp(d, cap=3000000, with_prior=True, letters=letters, extra=extra)
                    if c is not None:
                        info['huffman'] = True
                        break
        if c is None and templates and len(d) > 170 and d[161] == 0xD8:
            for extra in _note_templates(d, templates):
                c, L, hash_key = _restore_blp(d, cap=3000000, with_prior=True, letters=ASCII_LETTERS, extra=extra)
                if c is not None:
                    info['mold'] = True
                    break
        if c is None:
            info['reason'] = hash_key
            return None, info
        info.update(L=L, hash_key=hash_key.decode('latin-1'))
        return c, info
    strong = _strong_mdx(d) if kind == 'mdx' else _strong_blp(d)
    weak = _weak(d)
    verify = _check_mdx if kind == 'mdx' else _check_blp
    n = 0
    for L, hash_key in _resolve(len(d) // 4, strong, weak):
        c = applies(d, hash_key)
        if verify(c):
            info.update(L=L, hash_key=hash_key.decode('latin-1'))
            return c, info
        n += 1
        if n >= attempts:
            break
    info['reason'] = 'no key the reader accepts (%d strong, %d weak observations)' % (len(strong), len(weak))
    return None, info


def _read_blocks_in_batches(a, block_list, whole=True, window=16 << 20, max_n=64):
    from doctor.mpq import mpqnames
    from doctor.mpq import mpqread

    def flush(batch):
        res = [None] * len(batch)
        pairs, idx = [], []
        for j, bi in enumerate(batch):
            fl = a.blocks[bi][3] if bi < len(a.blocks) else 0
            if whole and bi < len(a.blocks) and not (fl & mpqread.FLAG_ENCRYPT):
                pairs.append((None, bi))
                idx.append(j)
            else:
                res[j] = mpqnames.read_unnamed(a, bi, whole=whole)
        if pairs:
            got = a.read_batch(pairs)
            for j, x in zip(idx, got):
                res[j] = None if isinstance(x, BaseException) else x
        return list(zip(batch, res))

    batch, sz = [], 0
    for bi in block_list:
        fs = a.blocks[bi][2] if bi < len(a.blocks) else 0
        if batch and (sz + fs > window or len(batch) >= max_n):
            for x in flush(batch):
                yield x
            batch, sz = [], 0
        batch.append(bi)
        sz += fs
    if batch:
        for x in flush(batch):
            yield x


def _masked_native(a):
    try:
        from doctor.mpq import mpq_native
        from doctor.mpq import mpqread
        if mpqread._NATIVE_SOUND[0] is False:
            return None
        nat = mpqread._NATIVE_SOUND[0] if mpqread._NATIVE_SOUND[0] is not None else mpqread._native_sound()
        if nat and getattr(nat, 'version_num', 0) >= 3 and mpq_native.Native.serve(a) and type(a.d) is bytes:
            return nat
    except Exception:
        pass
    return None


def _code_kind(code_part):
    if code_part == 0:
        return None
    return 'mdx' if code_part == 1 else ('blp' if code_part == 2 else 'other')


def _classify_in_batches(a, block_list, probe_scan):
    from doctor.mpq import mpq_native
    from doctor.mpq import mpqread
    from doctor.script import ydwe_aes
    nat = _masked_native(a)
    window, max_n = 16 << 20, 64
    nb = len(a.blocks)

    def flush(batch):
        out = [None] * len(batch)
        plain, remainder = [], []
        for j, bi in enumerate(batch):
            if bi < nb and not (a.blocks[bi][3] & mpqread.FLAG_ENCRYPT):
                plain.append((j, bi))
            else:
                remainder.append((j, bi))
        missing_items = []
        if nat is not None and plain:
            try:
                rs = nat.xor4_batch(a, [bi for _j, bi in plain], probe_scan=probe_scan)
            except Exception:
                rs = None
            if rs is not None and len(rs) == len(plain):
                for (j, bi), r in zip(plain, rs):
                    if r is mpq_native.UNDECIDED:
                        missing_items.append((j, bi))
                    elif probe_scan:
                        code_part, data_bytes = r
                        t = _code_kind(code_part)
                        lua = False
                        if t is None and data_bytes:
                            lua = ydwe_aes.looks_ciphered(data_bytes)
                        out[j] = (bi, t, lua)
                    else:
                        out[j] = (bi, _code_kind(r), False)
            else:
                missing_items.extend(plain)
        else:
            missing_items.extend(plain)
        missing_items.extend(remainder)
        if missing_items:
            read_count = _read_blocks_in_batches(a, [bi for _j, bi in missing_items], whole=True)
            for (j, bi), (_b, d) in zip(missing_items, read_count):
                t = is_masked(d) if d else None
                lua = False
                if probe_scan and t is None and d and d[:1] != b'\x1b':
                    lua = ydwe_aes.looks_ciphered(d)
                out[j] = (bi, t, lua)
        return out

    batch, sz = [], 0
    for bi in block_list:
        fs = a.blocks[bi][2] if bi < nb else 0
        if batch and (sz + fs > window or len(batch) >= max_n):
            for x in flush(batch):
                yield x
            batch, sz = [], 0
        batch.append(bi)
        sz += fs
    if batch:
        for x in flush(batch):
            yield x


def probe_scan(a, sample_size=400):
    from doctor.script import ydwe_aes
    achou = {'assets': False, 'lua': False}
    block_list = sorted(a.pointed_blocks())[:sample_size]
    nat = _masked_native(a)
    if nat is not None and block_list:
        from doctor.mpq import mpq_native
        from doctor.mpq import mpqread
        try:
            nb = len(a.blocks)
            plain, remainder = [], []
            for bi in block_list:
                if bi < nb and not (a.blocks[bi][3] & mpqread.FLAG_ENCRYPT):
                    plain.append(bi)
                else:
                    remainder.append(bi)
            rs = nat.xor4_batch(a, plain, probe_scan=True) if plain else []
            if rs is not None and len(rs) == len(plain):
                missing_items = []
                for bi, r in zip(plain, rs):
                    if r is mpq_native.UNDECIDED:
                        missing_items.append(bi)
                        continue
                    code_part, data_bytes = r
                    if code_part:
                        achou['assets'] = True
                    elif data_bytes and ydwe_aes.looks_ciphered(data_bytes):
                        achou['lua'] = True
                    if all(achou.values()):
                        return achou
                remainder = missing_items + remainder
                for bi, d in _read_blocks_in_batches(a, remainder, whole=True):
                    if not d:
                        continue
                    if is_masked(d):
                        achou['assets'] = True
                    elif d[:1] != b'\x1b' and ydwe_aes.looks_ciphered(d):
                        achou['lua'] = True
                    if all(achou.values()):
                        break
                return achou if any(achou.values()) else None
        except Exception:
            pass
        achou = {'assets': False, 'lua': False}
    for bi, t, lua in _classify_in_batches(a, block_list, True):
        if t:
            achou['assets'] = True
        elif lua:
            achou['lua'] = True
        if all(achou.values()):
            break
    return achou if any(achou.values()) else None


def has_masked(a, sample_size=400):
    block_list = sorted(a.pointed_blocks())[:sample_size]
    for bi, t, lua in _classify_in_batches(a, block_list, False):
        if t:
            return True
    return False


def pluralize(a):
    c = collections.Counter()
    block_list = sorted(a.pointed_blocks())
    nat = _masked_native(a)
    if nat is not None:
        from doctor.mpq import mpq_native
        from doctor.mpq import mpqread
        nb = len(a.blocks)
        plain, remainder = [], []
        for bi in block_list:
            if bi < nb and not (a.blocks[bi][3] & mpqread.FLAG_ENCRYPT):
                plain.append(bi)
            else:
                remainder.append(bi)
        rs = []
        if plain:
            try:
                rs = nat.xor4_batch(a, plain, probe_scan=False)
            except Exception:
                rs = None
        if rs is not None and len(rs) == len(plain):
            missing_items = []
            for bi, r in zip(plain, rs):
                if r is mpq_native.UNDECIDED:
                    missing_items.append(bi)
                else:
                    t = _code_kind(r)
                    if t:
                        c[t] += 1
            remainder = missing_items + remainder
            if remainder:
                for bi, d in _read_blocks_in_batches(a, remainder, whole=True):
                    t = is_masked(d) if d else None
                    if t:
                        c[t] += 1
            return {'total': sum(c.values()), 'mdx': c['mdx'], 'blp': c['blp'], 'other': c['other']}
    for bi, d in _read_blocks_in_batches(a, block_list, whole=True):
        t = is_masked(d) if d else None
        if t:
            c[t] += 1
    return {'total': sum(c.values()), 'mdx': c['mdx'], 'blp': c['blp'], 'other': c['other']}


RX_W3P_PATH = re.compile(rb'[\x21-\x7e\x80-\xff ]{1,160}?\.(?:mdx|mdl|blp|tga|dds|wav|mp3|ogg|flac)', re.I)
_EXT_SWAP = {'.mdl': '.mdx', '.tga': '.blp', '.dds': '.blp'}


def _variants(t):
    t = t.replace('/', '\\').strip().strip('"\'')
    out = set()
    for x in (t, t.lstrip('\\'), t.split('"')[-1], t.split('\0')[-1], t.split('=')[-1]):
        x = x.strip()
        if '.' not in x[-6:]:
            continue
        b, e = x[:-4], x[-4:].lower()
        out |= {x, b + e, b + _EXT_SWAP.get(e, e)}
    return out


def harvest_names(a, known, texts):
    new_ones = {}
    seen = set()
    for t in texts:
        for m in RX_W3P_PATH.findall(bytes(t)):
            s = m.decode('utf-8', 'surrogateescape')
            if s in seen:
                continue
            seen.add(s)
            for v in _variants(s):
                try:
                    r = a.find(v)
                except Exception:
                    r = None
                if r and r[1] not in known and r[1] not in new_ones:
                    new_ones[r[1]] = v
    return new_ones


RX_NUMBER = re.compile(r'(\d+)(?!.*\d)')
_PATTERN_EXTS = ('.blp', '.mdx', '.tga', '.dds', '.png', '.mdl')


def names_by_pattern(a, known, targets, cap=4000000):
    targets = set(targets)
    cands = set()
    for n in known.values():
        d, _, base = n.replace('/', '\\').rpartition('\\')
        d = d + '\\' if d else ''
        stem, ext = (base[:-4], base[-4:]) if '.' in base[-5:] else (base, '')
        for e in set(_PATTERN_EXTS) | {ext}:
            cands.add(d + stem + e)
        for from_, new_value in (
            ('commandbuttons\\', 'commandbuttonsdisabled\\'),
            ('commandbuttonsdisabled\\', 'commandbuttons\\'),
        ):
            if d.lower().endswith(from_):
                dd = d[:len(d) - len(from_)] + new_value
                for st in (stem[3:] if stem.lower().startswith('btn') else stem,
                           stem[6:] if stem.lower().startswith(('disbtn', 'pasbtn')) else stem):
                    for pre in ('BTN', 'DISBTN', 'PASBTN'):
                        cands.add(dd + pre + st + ext)
        for st in ('DIS' + stem, stem[3:] if stem.upper().startswith('DIS') else None):
            if st:
                cands.add(d + st + ext)
        if d.lower().startswith('war3mapimported\\'):
            cands.add(d[16:] + base)
        else:
            cands.add('war3mapImported\\' + d + base)
    patterns = set()
    for n in list(known.values()):
        m = RX_NUMBER.search(n)
        if m and len(m.group(1)) <= 3:
            patterns.add((n[:m.start()], len(m.group(1)), n[m.end():]))
    for pre, w, suf in patterns:
        if len(cands) > cap:
            break
        for k in range(10 ** w):
            cands.add('%s%0*d%s' % (pre, w, k, suf))
            if w > 1 and k < 10 ** (w - 1):
                cands.add('%s%d%s' % (pre, k, suf))
    new_ones = {}
    for c in cands:
        try:
            r = a.find(c)
        except Exception:
            r = None
        if r and r[1] in targets and r[1] not in known and r[1] not in new_ones:
            new_ones[r[1]] = c
    return new_ones


DEFAULT_FOLDERS = ('', 'war3mapImported\\', 'ReplaceableTextures\\CommandButtons\\',
                   'ReplaceableTextures\\CommandButtonsDisabled\\', 'ReplaceableTextures\\PassiveButtons\\',
                   'ReplaceableTextures\\', 'Textures\\', 'UI\\', 'UI\\Widgets\\', 'UI\\Feedback\\', 'Abilities\\',
                   'Units\\', 'Doodads\\', 'Objects\\', 'Buildings\\', 'Sound\\')
_OTHER_EXTS = ('.png', '.tga', '.blp', '.mdx', '.dds', '.mdl')


def name_forms(L, hash_key, ext):
    import math
    tail = ext + SALT
    out = []
    for m in sorted({L, 2 * L, 4 * L}):
        if m <= len(tail) or m // math.gcd(4, m) != L:
            continue
        P = [None] * m
        ok = True
        for r in range(L):
            q = (4 * r) % m
            if P[q] is not None and P[q] != hash_key[r]:
                ok = False
                break
            P[q] = hash_key[r]
        s0 = m - len(tail)
        if ok and all(P[s0 + i] is None or P[s0 + i] == tail[i] for i in range(len(tail))):
            out.append((m, P[:s0]))
    return out


RX_NUMBER_END = re.compile(r'^(.*?)(\d+)(\.[^.\\]+)$')


def _sibling_folders(d):
    out = {d}
    for from_, new_value in (('commandbuttons\\', ('commandbuttonsdisabled\\', 'passivebuttons\\')),
                             ('commandbuttonsdisabled\\', ('commandbuttons\\', 'passivebuttons\\')),
                             ('passivebuttons\\', ('commandbuttons\\', 'commandbuttonsdisabled\\'))):
        if d.lower().endswith(from_):
            out |= {d[:len(d) - len(from_)] + p for p in new_value}
    return out


def names_from_key(a, matches, known, cited=(), turns_done=4):
    pending_ones = dict((bi, v) for bi, v in matches.items() if bi not in known and v[2])
    new_ones = {}

    def verify(fname, bi):
        try:
            r = a.find(fname)
        except Exception:
            return False
        return bool(r) and r[1] == bi

    cited_patterns = []
    for c in cited:
        c = c.replace('/', '\\').strip()
        if '%d' not in c and '%02d' not in c:
            continue
        for x in {c, c.lstrip(' %*"=;'), c[1:]}:
            for k in range(1000):
                cited_patterns.append(x.replace('%02d', '%02d' % k, 1).replace('%d', str(k), 1))
    for _goes_back in range(turns_done):
        if not pending_ones:
            break
        all_items = list(known.values()) + list(new_ones.values())
        folders = set(DEFAULT_FOLDERS)
        folders_of = collections.defaultdict(set)
        name_families = collections.defaultdict(set)
        for k, n in enumerate(all_items + cited_patterns):
            n = n.replace('/', '\\')
            d, _, b = n.rpartition('\\')
            d = d + '\\' if d else ''
            sibling_dirs = _sibling_folders(d)
            b = b.lower()
            folders_of[b] |= sibling_dirs
            m = RX_NUMBER_END.match(b)
            if m:
                name_families[(m.group(1), m.group(3))] |= sibling_dirs
                if any('buttons' in x.lower() for x in sibling_dirs):
                    st = m.group(1)
                    name_families[(st[3:] if st.startswith('dis') else 'dis' + st, m.group(3))] |= sibling_dirs
            if k < len(all_items):
                folders |= sibling_dirs
        folders = sorted(folders)
        by_size = collections.defaultdict(list)
        for b in folders_of:
            by_size[len(b)].append(b)
        more = {}
        for bi, (kind, L, hash_key) in pending_ones.items():
            exts = {'mdx': ('.mdx',), 'blp': ('.blp',)}.get(kind, _OTHER_EXTS)
            achou = None
            for ext in exts:
                for _m, p in name_forms(L, hash_key, ext.encode()):
                    if None not in p:
                        b = bytes(p).decode('utf-8', 'surrogateescape') + ext
                        achou = next((d + b for d in folders if verify(d + b, bi)), None)
                    else:
                        n = len(p) + len(ext)
                        seen = set()
                        for b in by_size.get(n, ()):
                            if not b.endswith(ext):
                                continue
                            c = ''.join(chr(p[i]) if i < len(p) and p[i] is not None else b[i] for i in range(n))
                            if c not in seen:
                                seen.add(c)
                                achou = next((d + c for d in sorted(folders_of[b]) if verify(d + c, bi)), None)
                                if achou:
                                    break
                        if not achou:
                            for (st, ex), family_dirs in name_families.items():
                                w = n - len(st) - len(ex)
                                if ex != ext or not 1 <= w <= 4:
                                    continue
                                if any(p[i] is not None and p[i] != ord(st[i]) for i in range(len(st))):
                                    continue
                                dig = [p[len(st) + i] for i in range(w)]
                                if any(x is not None and not 48 <= x <= 57 for x in dig):
                                    continue
                                for k in range(10 ** w):
                                    s = '%0*d' % (w, k)
                                    if any(x is not None and x != ord(s[i]) for i, x in enumerate(dig)):
                                        continue
                                    c = st + s + ex
                                    achou = next((d + c for d in sorted(family_dirs) if verify(d + c, bi)), None)
                                    if achou:
                                        break
                                if achou:
                                    break
                    if achou:
                        break
                if achou:
                    break
            if achou:
                more[bi] = achou
        if not more:
            break
        new_ones.update(more)
        for bi in more:
            pending_ones.pop(bi)
    return new_ones


BRUTE_MAX = 4
BRUTE_ALPHABET = 'abcdefghijklmnopqrstuvwxyz0123456789_'
BRUTE_CAP = 100000000
RX_NUMBER_INSIDE = re.compile(r'\d+')
_INDEX_FOLDERS = {}


def matches_key(fname, L, hash_key):
    P = key_from_name(fname)
    return all(P[(4 * r) % len(P)] == hash_key[r] for r in range(L))


def block_pairs(a, block_list):
    block_list = set(block_list)
    out = {}
    ht, n_ht = getattr(a, 'ht', None), getattr(a, 'hash_n_read', None) or 0
    for i in range(n_ht if ht is not None else 0):
        b = ht[4 * i + 3]
        if b < 0xFFFFFFFE and (b & 0x0FFFFFFF) in block_list:
            out[(ht[4 * i], ht[4 * i + 1])] = b & 0x0FFFFFFF
    return out


def names_from_index(a, block_list, index_):
    if index_ is None or not block_list:
        return {}
    import numpy as np
    pairs = sorted(block_pairs(a, block_list).items())
    if not pairs:
        return {}
    idx = index_.lookup_batch(np.array([p[0][0] for p in pairs], dtype=np.uint32),
                              np.array([p[0][1] for p in pairs], dtype=np.uint32))
    out = {}
    for (_pair, bi), i in zip(pairs, idx):
        if i >= 0 and bi not in out:
            out[bi] = index_.fname(int(i)).replace('/', '\\')
    return out


def index_folders(index_):
    k = id(index_)
    if k not in _INDEX_FOLDERS:
        visited = {}
        blob, offs = index_.blob, index_.offs
        for i in range(len(index_)):
            n = blob[offs[i]:offs[i + 1]]
            j = max(n.rfind(b'\\'), n.rfind(b'/'))
            if j > 0:
                p = n[:j + 1].replace(b'/', b'\\')
                visited.setdefault(p.upper(), p)
        _INDEX_FOLDERS.clear()
        _INDEX_FOLDERS[k] = [visited[x].decode('utf-8', 'surrogateescape') for x in sorted(visited)]
    return _INDEX_FOLDERS[k]


def _hash_batch_find(cands, pairs):
    from doctor.mpq import mpqlib
    out = {}
    cands = sorted(set(cands))
    for i in range(0, len(cands), 1000000):
        batch = [c.encode('utf-8', 'surrogateescape') for c in cands[i:i + 1000000]]
        h1, h2 = mpqlib.hashstr_batch(batch, 1), mpqlib.hashstr_batch(batch, 2)
        for n, x, y in zip(batch, h1, h2):
            bi = pairs.get((int(x), int(y)))
            if bi is not None and bi not in out:
                out[bi] = n.decode('utf-8', 'surrogateescape')
    return out


def brute_force_mask(folders, bitmask, targets_a, alphabet=BRUTE_ALPHABET):
    import numpy as np
    from doctor.mpq import mpqlib
    crypt = np.array(mpqlib.CRYPT, dtype=np.uint32)
    upper_of = mpqlib.MPQ_UPPERCASE
    base = 1 << 8
    alf = np.array([upper_of[ord(x)] for x in alphabet], dtype=np.uint32)
    tgt = np.array(sorted(targets_a), dtype=np.uint32)
    v1, v2 = [], []
    for p in folders:
        s1, s2 = 0x7FED7FED, 0xEEEEEEEE
        for ch in p.encode('utf-8', 'surrogateescape'):
            c = upper_of[ch]
            s1 = int(crypt[base + c]) ^ ((s1 + s2) & 0xFFFFFFFF)
            s2 = (c + s1 + s2 + (s2 << 5) + 3) & 0xFFFFFFFF
        v1.append(s1)
        v2.append(s2)
    out = []
    five, three = np.uint32(5), np.uint32(3)

    def step_size(s1, s2, c):
        s1n = crypt[base + c] ^ (s1 + s2)
        return s1n, c + s1n + s2 + (s2 << five) + three

    def advance(s1, s2, pos, letters):
        while pos < len(bitmask):
            if bitmask[pos] == '?':
                if s1.size * len(alf) > 8000000:
                    for k in range(len(alf)):
                        a1, a2 = step_size(s1, s2, np.full(s1.size, alf[k], dtype=np.uint32))
                        advance(a1, a2, pos + 1, letters + [('singular', k)])
                    return
                n = s1.size
                s1, s2 = step_size(np.repeat(s1, len(alf)), np.repeat(s2, len(alf)), np.tile(alf, n))
                letters = letters + [('col', len(alf))]
            else:
                s1, s2 = step_size(s1, s2, np.full(s1.size, upper_of[ord(bitmask[pos])], dtype=np.uint32))
            pos += 1
        for h in np.nonzero(np.isin(s1, tgt))[0]:
            h = int(h)
            ks = []
            for kind, v in reversed(letters):
                if kind == 'col':
                    ks.append(h % v)
                    h //= v
                else:
                    ks.append(v)
            it = iter(reversed(ks))
            out.append(folders[h] + ''.join(alphabet[next(it)] if x == '?' else x for x in bitmask))

    with np.errstate(over='ignore'):
        advance(np.array(v1, dtype=np.uint32), np.array(v2, dtype=np.uint32), 0, [])
    return out


def second_pass_names(a, pending_ones, known, index_=None, turns_done=3, brute_max=BRUTE_MAX):
    pending_ones = dict((bi, v) for bi, v in pending_ones.items() if bi not in known and v[2])
    new_ones = {}
    if not pending_ones:
        return new_ones
    pairs = block_pairs(a, pending_ones)

    def accept(matches):
        for bi, n in sorted(matches.items()):
            v = pending_ones.get(bi)
            if v and matches_key(n, v[1], v[2]):
                new_ones[bi] = n
                pending_ones.pop(bi)

    def forms(bi):
        kind, L, hash_key = pending_ones[bi]
        out = []
        for ext in {'mdx': ('.mdx',), 'blp': ('.blp',)}.get(kind, _OTHER_EXTS):
            for _m, p in name_forms(L, hash_key, ext.encode()):
                out.append(''.join('?' if x is None else chr(x) for x in p) + ext)
        return out

    accept(names_from_index(a, list(pending_ones), index_))
    done = {}
    integers = [f for bi in sorted(pending_ones) for f in forms(bi) if '?' not in f]
    if index_ is not None and integers and pending_ones:
        accept(_hash_batch_find([d + n for d in [''] + index_folders(index_) for n in integers],
                                dict((k, v) for k, v in pairs.items() if v in pending_ones)))
    for _goes_back in range(turns_done):
        if not pending_ones:
            break
        before = len(new_ones)
        all_items = list(known.values()) + list(new_ones.values())
        folders = {}
        for n in all_items:
            d = n.replace('/', '\\').rpartition('\\')[0]
            for x in _sibling_folders(d + '\\' if d else ''):
                folders.setdefault(x.upper(), x)
        for x in DEFAULT_FOLDERS:
            folders.setdefault(x.upper(), x)
        folders = [folders[k] for k in sorted(folders)]
        by_size = collections.defaultdict(list)
        for bi in sorted(pending_ones):
            for f in forms(bi):
                by_size[len(f)].append(f.lower())

        def button_slot(c, f):
            return all(y == '?' or x == y for x, y in zip(c, f))

        cands = set()
        for b in sorted(set(n.replace('/', '\\').rpartition('\\')[2] for n in all_items)):
            bl = b.lower()
            for mo in RX_NUMBER_INSIDE.finditer(bl):
                i, j = mo.span()
                for w in range(1, 5):
                    for f in by_size.get(len(bl) - (j - i) + w, ()):
                        if not (button_slot(bl[:i], f[:i]) and button_slot(bl[j:], f[i + w:])):
                            continue
                        for k in range(10 ** w):
                            s = '%0*d' % (w, k)
                            if button_slot(s, f[i:i + w]):
                                cands.add(b[:i] + s + b[j:])
        if cands:
            accept(_hash_batch_find([d + c for d in folders for c in sorted(cands)],
                                    dict((k, v) for k, v in pairs.items() if v in pending_ones)))
        for bi in sorted(pending_ones, key=lambda x: (min([f.count('?') for f in forms(x)] or [99]), x)):
            if bi not in pending_ones:
                continue
            targets = dict((k, v) for k, v in pairs.items() if v == bi)
            for f in forms(bi):
                q = f.count('?')
                if not 0 < q <= brute_max or len(folders) * len(BRUTE_ALPHABET) ** q > BRUTE_CAP:
                    continue
                if done.get((bi, f)) == folders:
                    continue
                done[(bi, f)] = folders
                achou = _hash_batch_find(brute_force_mask(folders, f, set(k[0] for k in targets)), targets)
                accept(achou)
                if bi not in pending_ones:
                    break
        if len(new_ones) == before:
            break
    return new_ones


TEMPLATES_MAX = 400


def to_map(entry, output, log=None):
    from doctor.mpq import mpq_rebuild
    from doctor.mpq import mpqnames
    from doctor.mpq import mpqread
    a = mpqread.Archive(entry)
    listing = mpqread.listfile_names(a)
    name_list = {}
    for n in listing:
        r = a.find(n)
        if r:
            name_list[r[1]] = n
    masked, texts = [], []
    for bi in sorted(a.pointed_blocks()):
        d = mpqnames.read_unnamed(a, bi, whole=True)
        if not d:
            continue
        if is_masked(d):
            masked.append(bi)
        elif len(d) < (32 << 20):
            texts.append(b'\0'.join(RX_W3P_PATH.findall(bytes(d))))
    try:
        from doctor.script import ydwe_aes
        texts += [b'\0'.join(RX_W3P_PATH.findall(bytes(m))) for m in ydwe_aes.map_own(a)['lua_modules'].values()]
    except Exception:
        pass
    name_list.update(harvest_names(a, name_list, texts))
    cited = [m.decode('utf-8', 'surrogateescape') for t in texts if b'%' in t
             for m in RX_W3P_PATH.findall(bytes(t)) if b'%' in m]
    del texts
    for _goes_back in range(3):
        unclosed = []
        for bi in masked:
            d = mpqnames.read_unnamed(a, bi, whole=True)
            if is_masked(d) != 'mdx':
                continue
            c, _i = restore(d, fname=name_list.get(bi))
            if c is not None:
                unclosed.append(c)
        more = harvest_names(a, name_list, unclosed)
        more.update(
            names_by_pattern(
                a, dict(list(name_list.items()) + list(more.items())), [bi for bi in masked if bi not in name_list]
            )
        )
        name_list.update(more)
        if not more:
            break
    templates = set()
    for bi in masked:
        if bi not in name_list or len(templates) >= TEMPLATES_MAX:
            continue
        d = mpqnames.read_unnamed(a, bi, whole=True)
        if is_masked(d) == 'blp':
            m = jpeg_template(unmask(d, key_from_name(name_list[bi])))
            if m is not None:
                templates.add(m)
    templates = sorted(templates)
    kept_plain, matches = {}, {}
    for bi in masked:
        if bi in name_list:
            continue
        c, info = restore(mpqnames.read_unnamed(a, bi, whole=True), templates=templates)
        kept_plain[bi] = (c, info)
        if c is not None and info.get('hash_key'):
            matches[bi] = (info['kind'], info['L'], info['hash_key'].encode('latin-1'))
    named_by_key = names_from_key(a, matches, name_list, cited) if matches else {}
    name_list.update(named_by_key)
    index_ = None
    if [bi for bi in matches if bi not in name_list] or [bi for bi in kept_plain if kept_plain[bi][0] is None]:
        try:
            index_ = mpqnames.load_big()
        except Exception:
            index_ = None
    pend = dict((bi, v) for bi, v in matches.items() if bi not in name_list)
    read_count = set()

    def by_name(bi, n):
        c, info = restore(mpqnames.read_unnamed(a, bi, whole=True), fname=n)
        if c is not None and (info['kind'] != 'other' or mpqnames.content_matches(n, c)):
            kept_plain[bi] = (c, info)
            name_list[bi] = n
            return True
        return False
    for _goes_back in range(3):
        before = len(name_list)
        second_pass = second_pass_names(
            a, dict((bi, v) for bi, v in pend.items() if bi not in name_list), name_list, index_
        )
        name_list.update(second_pass)
        named_by_key.update(second_pass)
        sealed = sorted(bi for bi in kept_plain if kept_plain[bi][0] is None and bi not in name_list)
        for bi, n in sorted(names_from_index(a, sealed, index_).items()):
            by_name(bi, n)
        for bi in sealed:
            d = mpqnames.read_unnamed(a, bi, whole=True)
            if bi in name_list or is_masked(d) != 'blp' or len(d) <= 1185 or d[161] == 0xD8:
                continue
            for _c, L, hash_key in _restore_paletted_blp(bytes(d[:-len(TRAILER)]), all_entries=True):
                n = second_pass_names(a, {bi: ('blp', L, hash_key)}, name_list, index_).get(bi)
                if n and by_name(bi, n):
                    break
        unclosed = [kept_plain[bi][0] for bi in sorted(kept_plain)
                    if bi not in read_count and kept_plain[bi][0] is not None and kept_plain[bi][0][:4] == b'MDLX']
        read_count.update(bi for bi in kept_plain if kept_plain[bi][0] is not None)
        for bi, n in sorted(harvest_names(a, name_list, unclosed).items()):
            if bi in pend and bi not in name_list and matches_key(n, pend[bi][1], pend[bi][2]):
                name_list[bi] = n
                named_by_key[bi] = n
            elif bi in kept_plain and kept_plain[bi][0] is None:
                by_name(bi, n)
        if len(name_list) == before:
            break
    tally = collections.Counter()

    def swap(bi, d):
        if not is_masked(d):
            return d
        c, info = kept_plain.pop(bi) if bi in kept_plain else restore(d, fname=name_list.get(bi), templates=templates)
        tally[(info['kind'], c is not None)] += 1
        tally['by_name'] += bool(info.get('by_name'))
        return c if c is not None else d
    mpq_rebuild.rebuild(entry, output, sorted(set(listing) | set(name_list.values())), log=lambda s: None,
                        transform=swap)
    out = dict((t, (tally[(t, True)], tally[(t, False)])) for t in ('mdx', 'blp', 'other'))
    out['by_name'] = tally['by_name']
    out['name_list'] = len(name_list)
    out['named_by_key'] = len(named_by_key)
    if log:
        log('0c. masked models/textures (Qimp): %d of %d MDX and %d of %d BLP restored in place (%d by their name)'
            % (out['mdx'][0], sum(out['mdx']), out['blp'][0], sum(out['blp']), out['by_name']))
    return out


def prepare_map_copy(map_path, work, log=print):
    from doctor.mpq import mpqread
    if not has_masked(mpqread.Archive(map_path)):
        return None, None
    base = os.path.join(work, 'xor4_base.w3x')
    return base, to_map(map_path, base, log)

