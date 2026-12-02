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


def decode_archive(entry, output, log=print):
    from doctor.mpq import mpqreplace
    if os.path.abspath(output) == os.path.abspath(entry):
        raise XorError('the output is the input itself')
    a = mpqread.Archive(entry)
    bl = xor_blocks(a)
    del a
    if not bl:
        raise XorError('no block with this XOR')
    done = mpqreplace.swap_many(entry, [(bi, m, ck) for bi, m, _f, ck in bl], output)
    bad_ones = [f['bi'] for f in done if not f['ok']]
    if bad_ones:
        raise XorError('the blocks %s did not read back' % bad_ones[:10])
    h = hashlib.sha256()
    with open(output, 'rb') as f:
        for x in iter(lambda: f.read(1 << 20), b''):
            h.update(x)
    r = {'mdx': sum(1 for x in bl if x[2] == 'mdx'), 'blp': sum(1 for x in bl if x[2] == 'blp'),
         'bytes_before': os.path.getsize(entry), 'bytes_after': os.path.getsize(output), 'sha256': h.hexdigest()}
    log('XOR: %d models and %d images decoded' % (r['mdx'], r['blp']))
    return r
