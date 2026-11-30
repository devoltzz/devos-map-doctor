# Reads the MDX2 models of a protected War3JS release with what the map ships: the release index, the key the renderer of the map carries, XChaCha20-Poly1305 and zstd.
import hashlib
import hmac
import os
import re
import struct


MAGIC = b'MDX2'
HEADER_LINES = 0xA0
DIRECTORY = 0x60
BODY = 0x100
DECODED_SIZE = 0x88
TOTAL_SIZE = 0x10
ID = 0x30
SALT = 0x50
NONCE = 0x70
DOMAIN = b'War3-MDX2-v1\x01\x00\x00\x00'
INDEX = 'war3-release.index'
RSA2 = 0x32415352
KEY_BOX = 0x180
RX_DLL = re.compile(r'[A-Za-z0-9_\-\. ]{1,60}\.dll', re.I)
_MASK = 0xffffffff
_P1305 = (1 << 130) - 5


class Mdx2Error(Exception):
    pass


def index_name():
    return INDEX


def dlls_of_script(body_text):
    if isinstance(body_text, bytes):
        body_text = body_text.decode('latin-1', 'replace')
    name_list = []
    for m in RX_DLL.finditer(body_text):
        fname = m.group(0).strip()
        if fname.lower() not in [n.lower() for n in name_list]:
            name_list.append(fname)
    return name_list


def _rotl(x, n):
    return ((x << n) & _MASK) | (x >> (32 - n))


def _rounds(x):
    for _ in range(10):
        for a, b, c, d in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
                           (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
            x[a] = (x[a] + x[b]) & _MASK
            x[d] = _rotl(x[d] ^ x[a], 16)
            x[c] = (x[c] + x[d]) & _MASK
            x[b] = _rotl(x[b] ^ x[c], 12)
            x[a] = (x[a] + x[b]) & _MASK
            x[d] = _rotl(x[d] ^ x[a], 8)
            x[c] = (x[c] + x[d]) & _MASK
            x[b] = _rotl(x[b] ^ x[c], 7)


_SIGMA = (0x61707865, 0x3320646e, 0x79622d32, 0x6b206574)


def _state(hash_key, nonce16, counter_key):
    return (
        list(_SIGMA)
        + list(struct.unpack('<8I', hash_key))
        + [counter_key & _MASK]
        + list(struct.unpack('<3I', nonce16))
    )


def _chacha_block(hash_key, nonce12, counter_key):
    s = _state(hash_key, nonce12, counter_key)
    x = s[:]
    _rounds(x)
    return struct.pack('<16I', *[(x[i] + s[i]) & _MASK for i in range(16)])


def _hchacha(hash_key, nonce16):
    s = list(_SIGMA) + list(struct.unpack('<8I', hash_key)) + list(struct.unpack('<4I', nonce16))
    x = s[:]
    _rounds(x)
    return struct.pack('<8I', *((x[0:4] + x[12:16])))


def _stream(hash_key, nonce12, n):
    output = b''
    c = 0
    while len(output) < n:
        output += _chacha_block(hash_key, nonce12, c)
        c += 1
    return output[:n]


def _poly1305(hash_key, msg):
    r = int.from_bytes(hash_key[:16], 'little') & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s = int.from_bytes(hash_key[16:32], 'little')
    acc = 0
    for i in range(0, len(msg), 16):
        acc = ((acc + int.from_bytes(msg[i:i + 16] + b'\x01', 'little')) * r) % _P1305
    return ((acc + s) % (1 << 128)).to_bytes(16, 'little')


def xchacha_open(hash_key, nonce24, aad, encrypt, tag=None):
    if len(hash_key) != 32 or len(nonce24) != 24:
        raise Mdx2Error('a 32 B key and a 24 B nonce')
    sub = _hchacha(hash_key, nonce24[:16])
    nonce12 = b'\x00' * 4 + nonce24[16:24]
    script_flow = _stream(sub, nonce12, 64 + len(encrypt))
    plaintext = bytes(a ^ b for a, b in zip(encrypt, script_flow[64:]))
    if tag is not None:
        msg = (aad + b'\x00' * (-len(aad) % 16) + encrypt + b'\x00' * (-len(encrypt) % 16)
               + struct.pack('<QQ', len(aad), len(encrypt)))
        if not hmac.compare_digest(_poly1305(script_flow[:32], msg), tag):
            raise Mdx2Error('XChaCha20-Poly1305: the tag does not match')
    return plaintext


def hkdf(ikm, salt, info, n=32):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    output, t, i = b'', b'', 1
    while len(output) < n:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        output += t
        i += 1
    return output[:n]


def _mgf1(seed, n, h=hashlib.sha256):
    output, c = b'', 0
    while len(output) < n:
        output += h(seed + c.to_bytes(4, 'big')).digest()
        c += 1
    return output[:n]


def oaep_open(bbox, n, d, h=hashlib.sha256):
    k = (n.bit_length() + 7) // 8
    m = pow(int.from_bytes(bbox, 'big'), d, n).to_bytes(k, 'big')
    if k < 2 * h().digest_size + 2 or m[0] != 0:
        return None
    hl = h().digest_size
    seed = bytes(a ^ b for a, b in zip(m[1:1 + hl], _mgf1(m[1 + hl:], hl, h)))
    db = bytes(a ^ b for a, b in zip(m[1 + hl:], _mgf1(seed, k - hl - 1, h)))
    if db[:hl] != h(b'').digest():
        return None
    try:
        i = db.index(1, hl)
    except ValueError:
        return None
    return db[i + 1:]


def pe_key(pe):
    import math
    magic_bytes = struct.pack('<II', RSA2, 0xc00)
    i = pe.find(magic_bytes)
    while i >= 0:
        try:
            m, bits, cbe, cbn, cbp1, cbp2 = struct.unpack_from('<6I', pe, i)
        except struct.error:
            return None
        if (m, bits, cbe, cbn, cbp1, cbp2) == (RSA2, 0xc00, 3, 0x180, 0xc0, 0xc0):
            p = i + 0x18
            e = int.from_bytes(pe[p:p + cbe], 'big')
            n = int.from_bytes(pe[p + cbe:p + cbe + cbn], 'big')
            prime1 = int.from_bytes(pe[p + cbe + cbn:p + cbe + cbn + cbp1], 'big')
            prime2 = int.from_bytes(pe[p + cbe + cbn + cbp1:p + cbe + cbn + cbp1 + cbp2], 'big')
            if n.bit_length() >= 3000 and prime1 * prime2 == n:
                lam = (prime1 - 1) * (prime2 - 1) // math.gcd(prime1 - 1, prime2 - 1)
                return n, e, pow(e, -1, lam)
        i = pe.find(magic_bytes, i + 1)
    return None


def index_key_box(index_):
    if index_[:8] != b'W3RI0003':
        raise Mdx2Error('not a war3-release.index (magic %r)' % index_[:8])
    p = 40
    for _ in range(4):
        if p + 4 > len(index_):
            raise Mdx2Error('index cut short')
        txt_ln = struct.unpack_from('<I', index_, p)[0]
        p += 4 + txt_ln
    if p + 4 > len(index_) or p + 4 + KEY_BOX > len(index_):
        raise Mdx2Error('index cut short in a module record')
    txt_ln = struct.unpack_from('<I', index_, p)[0]
    p += 4 + txt_ln
    return p, index_[p:p + KEY_BOX]


def release_key(index_, dlls):
    first_pos, bbox = index_key_box(index_)
    error_list = []
    for pe in dlls or ():
        hash_key = pe_key(pe) if pe[:2] == b'MZ' else None
        if not hash_key:
            continue
        plaintext = oaep_open(bbox, hash_key[0], hash_key[2])
        if plaintext and len(plaintext) == 32:
            return plaintext
        error_list.append('the box at +0x%x does not open with the PE key' % first_pos)
    if error_list:
        raise Mdx2Error(error_list[0])
    raise Mdx2Error('no DLL of the map has the RSA-3072 key `RSA2`')


def is_mdx2(d):
    return bytes(d[:4]) == MAGIC


def model_key(d, hash_key):
    hdr = bytes(d[:HEADER_LINES])
    return hkdf(hash_key, hdr[SALT:SALT + 32], DOMAIN + hdr[ID:ID + 16])


def decompress_zstd(data_bytes):
    try:
        from compression import zstd
    except ImportError:
        try:
            import zstandard as zstd
        except ImportError as e:
            raise Mdx2Error('zstd is missing (the Python 3.14 stdlib has it): %s' % e) from e
        return zstd.ZstdDecompressor().decompress(data_bytes)
    return zstd.decompress(data_bytes)


def unprotect(d, hash_key):
    d = bytes(d)
    if not is_mdx2(d):
        raise Mdx2Error('not MDX2')
    hdr = d[:HEADER_LINES]
    total = struct.unpack_from('<I', hdr, TOTAL_SIZE)[0]
    decoded = struct.unpack_from('<I', hdr, DECODED_SIZE)[0]
    if total != len(d) or total < BODY + 16:
        raise Mdx2Error('MDX2 size (%d in the header, %d in the file)' % (total, len(d)))
    k = model_key(hdr, hash_key)
    nonce = hdr[NONCE:NONCE + 16]
    xchacha_open(k, nonce + bytes(8), hdr, d[HEADER_LINES:HEADER_LINES + DIRECTORY - 16],
                 d[HEADER_LINES + DIRECTORY - 16:HEADER_LINES + DIRECTORY])
    encrypt = d[BODY:]
    plaintext = xchacha_open(k, nonce + struct.pack('<Q', 1), b'', encrypt[:-16])
    mdx = decompress_zstd(plaintext)
    if len(mdx) != decoded:
        raise Mdx2Error('decoded size %d, the header says %d' % (len(mdx), decoded))
    if mdx[:4] != b'MDLX':
        raise Mdx2Error('the body did not decrypt to MDLX')
    return mdx, ['mdx2']


def _diag(file_path, output=None):
    from doctor.viewers import map_files
    ab, notes = map_files._open(file_path)
    listing = map_files.list_files(file_path)
    name_list = [f['name'] for f in listing.get('files') or []]
    details = {}
    try:
        index_ = bytes(map_files._read(ab, INDEX)[0])
    except Exception as e:
        details['index_'] = 'missing: %s' % e
        index_ = None
    script = None
    for cand in ('war3map.j', 'scripts\\war3map.j'):
        try:
            script = bytes(map_files._read(ab, cand)[0])
            break
        except Exception:
            continue
    dlls = []
    if script:
        for fname in dlls_of_script(script):
            try:
                dlls.append((fname, bytes(map_files._read(ab, fname)[0])))
            except Exception:
                continue
    details['dlls'] = ['%s (%d B)' % (n, len(b)) for n, b in dlls]
    hash_key = None
    if index_:
        try:
            hash_key = release_key(index_, [b for _n, b in dlls])
            details['hash_key'] = hash_key.hex()
        except Mdx2Error as e:
            details['hash_key'] = 'no: %s' % e
    models = [n for n in name_list if n.lower().endswith('.mdx')]
    mdx2 = 0
    done = []
    for fname in models:
        d = bytes(map_files._read(ab, fname)[0])
        if not is_mdx2(d):
            continue
        mdx2 += 1
        if hash_key and output:
            try:
                mdx, _ = unprotect(d, hash_key)
            except Mdx2Error as e:
                details.setdefault('error_list', []).append('%s: %s' % (fname, e))
                continue
            dest = os.path.join(output, fname.replace('\\', os.sep).replace('/', os.sep))
            os.makedirs(os.path.dirname(dest) or output, exist_ok=True)
            with open(dest, 'wb') as fh:
                fh.write(mdx)
            done.append('%s -> %d B MDX' % (fname, len(mdx)))
    details['models'] = len(models)
    details['mdx2'] = mdx2
    details['decrypted'] = len(done)
    if done:
        details['first_pieces'] = done[:5]
    return details
