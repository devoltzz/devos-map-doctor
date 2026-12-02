# The models and textures of the .asi art packages encrypted with a 16-byte XOR (the key taken from a model of the package itself) back to plain MDX and BLP.
import hashlib
import os
import struct

from doctor.mpq import mpqread


KEY_NAMES = [bytes.fromhex('a1fdf7ecdab2cc384336824cf15e6d12')]
MDX_VERSIONS = (800, 900, 1000, 1100, 1200)
CLEAR_MAGICS = (
    b'MDLX',
    b'BLP1',
    b'BLP2',
    b'BLP0',
    b'DDS ',
    b'RIFF',
    b'ID3\x03',
    b'ID3\x04',
    b'glTF',
    b'MDXS',
    b'MPQ\x1a',
)


class XorError(Exception):
    pass


def decrypt(d, hash_key):
    n = len(d)
    k = (hash_key * (n // 16 + 1))[:n]
    return (int.from_bytes(d, 'little') ^ int.from_bytes(k, 'little')).to_bytes(n, 'little')


def mdx_whole(m):
    if m[:4] != b'MDLX':
        return False
    p, n = 4, len(m)
    while p + 8 <= n:
        tag = m[p:p + 4]
        if not all(65 <= c <= 90 or 48 <= c <= 57 for c in tag):
            return False
        p += 8 + struct.unpack_from('<I', m, p + 4)[0]
    return p == n


def format(d):
    if mdx_whole(d):
        return 'mdx'
    if d[:4] in (b'BLP1', b'BLP2') and len(d) >= 28:
        return 'blp'
    return None


def key_from_mdx(d):
    if len(d) < 32:
        return None
    for v in MDX_VERSIONS:
        plaintext = b'MDLXVERS' + struct.pack('<II', 4, v)
        k = bytes(x ^ y for x, y in zip(d[:16], plaintext))
        if mdx_whole(decrypt(d, k)):
            return k
    return None


def read_data(d, keys=None):
    if not d or len(d) < 16 or d[:4] in CLEAR_MAGICS:
        return d, None
    keys = KEY_NAMES if keys is None else keys
    for k in keys:
        if bytes(x ^ y for x, y in zip(d[:4], k)) in (b'MDLX', b'BLP1', b'BLP2'):
            m = decrypt(d, k)
            if format(m):
                return m, k
    k = key_from_mdx(d)
    if k is not None:
        if k not in keys:
            keys.append(k)
        return decrypt(d, k), k
    return d, None


def xor_blocks(a, keys=None):
    keys = list(KEY_NAMES) if keys is None else keys
    raw_blocks = []
    for bi, (_off, _cs, fs, fl) in enumerate(a.blocks):
        if not (fl & mpqread.FLAG_EXISTS) or fs < 32:
            continue
        ck = None
        try:
            if fl & mpqread.FLAG_ENCRYPT:
                ck = a.unnamed_key(bi)
            d = bytes(a.read('', bi=bi, hash_key=ck) or b'')
        except Exception:
            continue
        if len(d) < 32 or d[:4] in CLEAR_MAGICS:
            continue
        raw_blocks.append((bi, d, ck))
    out = []
    for pass_no in (0, 1):
        rest = []
        for bi, d, ck in raw_blocks:
            m, k = read_data(d, keys)
            f = format(m) if k is not None else None
            if f:
                out.append((bi, m, f, ck))
            else:
                rest.append((bi, d, ck))
        raw_blocks = rest
        if pass_no == 0 and not keys:
            break
    return sorted(out)


def pluralize(file_path):
    try:
        a = mpqread.Archive(file_path)
        keys = list(KEY_NAMES)
        n = {'mdx': 0, 'blp': 0}

        def singular(bi, fl):
            try:
                ck = a.unnamed_key(bi) if fl & mpqread.FLAG_ENCRYPT else None
                d = bytes(a.read('', bi=bi, hash_key=ck) or b'')
            except Exception:
                return False
            if len(d) < 32 or d[:4] in CLEAR_MAGICS:
                return True
            m, k = read_data(d, keys)
            f = format(m) if k is not None else None
            if f:
                n[f] += 1
                return True
            return False

        rest = []
        for bi, (_off, _cs, fs, fl) in enumerate(a.blocks):
            if (fl & mpqread.FLAG_EXISTS) and fs >= 32:
                before = len(keys)
                if not singular(bi, fl):
                    rest.append((bi, fl, before))
        for bi, fl, before in rest:
            if len(keys) > before:
                singular(bi, fl)
        return n if n['mdx'] or n['blp'] else {}
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return {}


def _start_ok(m, f, fs):
    if f == 'blp':
        if len(m) < 28 or m[:4] not in (b'BLP1', b'BLP2'):
            return False
        if m[:4] == b'BLP2':
            return True
        comp, _alpha, w, h = struct.unpack_from('<IIII', m, 4)
        return comp in (0, 1) and 0 < w <= 8192 and 0 < h <= 8192
    if m[:4] != b'MDLX':
        return False
    p, n, seen = 4, len(m), 0
    while p + 8 <= n:
        tag = m[p:p + 4]
        if not all(65 <= c <= 90 or 48 <= c <= 57 for c in tag):
            return False
        p += 8 + struct.unpack_from('<I', m, p + 4)[0]
        seen += 1
    if fs <= n:
        return p == fs
    return True if seen >= 3 else None


def probe_scan(a, sample_size=400):
    from doctor.mpq import mpqnames
    keys = list(KEY_NAMES)
    n = {'mdx': 0, 'blp': 0}
    for i, bi in enumerate(sorted(a.pointed_blocks())):
        if sample_size is not None and i >= sample_size and not (n['mdx'] or n['blp']):
            break
        fs = a.blocks[bi][2]
        if fs < 32:
            continue
        d = mpqnames.read_unnamed(a, bi, whole=False)
        if not d or len(d) < 32 or d[:4] in CLEAR_MAGICS:
            continue
        achou, doubtful = None, False
        for k in keys:
            header = bytes(x ^ y for x, y in zip(d[:4], k))
            f = 'mdx' if header == b'MDLX' else 'blp' if header in (b'BLP1', b'BLP2') else None
            ok = _start_ok(decrypt(d, k), f, fs) if f else False
            doubtful |= ok is None
            if ok:
                achou = f
                break
        if achou is None:
            for v in MDX_VERSIONS:
                k = bytes(x ^ y for x, y in zip(d[:16], b'MDLXVERS' + struct.pack('<II', 4, v)))
                ok = _start_ok(decrypt(d, k), 'mdx', fs)
                doubtful |= ok is not False
                if ok:
                    break
        if achou is None and doubtful:
            m, k = read_data(mpqnames.read_unnamed(a, bi) or b'', keys)
            achou = format(m) if k is not None else None
        if achou:
            n[achou] += 1
    return n if n['mdx'] or n['blp'] else None


def name_in_package(fname):
    b = fname if isinstance(fname, (bytes, bytearray)) else str(fname).encode('utf-8', 'surrogateescape')
    if b[:2] != b'MH' or len(b) <= 6:
        return None
    h = 0
    for c in b'IMG' + bytes(b[2:len(b) - 4]):
        h = (h * 31 + c) & 0xFFFFFFFF
    return str(h - (1 << 32) if h & 0x80000000 else h)


def mh_names(mdx):
    out = []
    p, n = 4, len(mdx)
    while p + 8 <= n:
        tag = mdx[p:p + 4]
        sz = struct.unpack_from('<I', mdx, p + 4)[0]
        if tag == b'TEXS':
            q = p + 8
            while q + 268 <= p + 8 + sz:
                nm = mdx[q + 4:q + 264].split(b'\0')[0].decode('latin-1')
                if name_in_package(nm) is not None and nm not in out:
                    out.append(nm)
                q += 268
        p += 8 + sz
    return out


def mh_aliases(a, bl):
    out, seen = [], set()
    for _bi, m, f, _ck in bl:
        if f != 'mdx':
            continue
        for nm in mh_names(m):
            if nm.upper() in seen:
                continue
            seen.add(nm.upper())
            if a.find(nm) is not None:
                continue
            achou = a.find(name_in_package(nm))
            if achou is not None:
                out.append((nm, achou[1]))
    return out


def _slot(ht, n, fname, bi):
    M = mpqread.M
    begin, h1, h2 = M.hashstr(fname, 0) % n, M.hashstr(fname, 1), M.hashstr(fname, 2)
    for k in range(n):
        s = (begin + k) % n
        if ht[4 * s + 3] == 0xFFFFFFFF:
            return None
        if ht[4 * s] == h1 and ht[4 * s + 1] == h2 and ht[4 * s + 3] == bi:
            return s
    return None


def write_aliases(file_path, pairs, log=print, swap=False):
    if not pairs:
        return 0
    a = mpqread.Archive(file_path)
    h = a.h
    n = a.hash_n
    if a.w3xe is not None or a.hash_n_read != n or n == 0 or (n & (n - 1)):
        log('MH names: the hash table of this archive is not a plain one; the names were not added')
        return 0
    pos = (getattr(h, 'offset', 0) + h.hash_pos) & 0xFFFFFFFF
    ht = list(a.ht)
    del a
    M = mpqread.M
    done = 0
    deleted = []
    for fname, bi in pairs:
        if swap:
            old = _slot(ht, n, name_in_package(fname), bi)
            if old is not None:
                ht[4 * old:4 * old + 4] = [0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFE]
                deleted.append(old)
        begin = M.hashstr(fname, 0) % n
        for k in range(n):
            s = (begin + k) % n
            if ht[4 * s + 3] in (0xFFFFFFFF, 0xFFFFFFFE):
                ht[4 * s:4 * s + 4] = [M.hashstr(fname, 1), M.hashstr(fname, 2), 0, bi]
                done += 1
                break
        else:
            log('MH names: the hash table is full; %s left out' % fname)
    changed = bool(deleted)
    while changed:
        changed = False
        for s in sorted(set(deleted), reverse=True):
            if ht[4 * s + 3] == 0xFFFFFFFE and ht[4 * ((s + 1) % n) + 3] == 0xFFFFFFFF:
                ht[4 * s:4 * s + 4] = [0xFFFFFFFF] * 4
                changed = True
    with open(file_path, 'r+b') as f:
        f.seek(pos)
        f.write(M.encrypt(ht, M.HASH_TABLE_KEY))
    mpqread.clear_cache()
    return done


def decode_archive(entry, output, log=print, swap_names=False):
    from doctor.mpq import mpqreplace
    if os.path.abspath(output) == os.path.abspath(entry):
        raise XorError('the output is the input itself')
    a = mpqread.Archive(entry)
    bl = xor_blocks(a)
    pairs = mh_aliases(a, bl)
    del a
    if not bl:
        raise XorError('no block with this XOR')
    done = mpqreplace.swap_many(entry, [(bi, m, ck) for bi, m, _f, ck in bl], output)
    bad_ones = [f['bi'] for f in done if not f['ok']]
    if bad_ones:
        raise XorError('the blocks %s did not read back' % bad_ones[:10])
    name_list = write_aliases(output, pairs, log=log, swap=swap_names)
    h = hashlib.sha256()
    with open(output, 'rb') as f:
        for x in iter(lambda: f.read(1 << 20), b''):
            h.update(x)
    r = {'mdx': sum(1 for x in bl if x[2] == 'mdx'), 'blp': sum(1 for x in bl if x[2] == 'blp'), 'name_list': name_list,
         'requested_names': len(pairs), 'block_list': [x[0] for x in bl],
         'bytes_before': os.path.getsize(entry), 'bytes_after': os.path.getsize(output), 'sha256': h.hexdigest()}
    log('XOR: %d models and %d images decoded; %d texture names of the models added' % (r['mdx'], r['blp'], name_list))
    return r


def prepare_map_copy(map_path, work, log=print):
    if not probe_scan(mpqread.Archive(map_path)):
        return None, None
    base = os.path.join(work, 'xor_base.w3x')
    r = decode_archive(map_path, base, log=lambda *_a: None, swap_names=True)
    log('0. the map art under the 16-byte XOR of the platform plugin decoded: %d models, %d textures, %d texture '
        'names of the models' % (r['mdx'], r['blp'], r['name_list']))
    return base, r
