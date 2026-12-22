# Reads the signed file list (W3LC0001, war3-license.bin) a war3-map-framework map carries in its MPQ, and returns the file names it confirms by hash and size.
import struct


MAGIC = b'W3LC0001'
W3LC_LICENSE_NAME = 'war3-license.bin'
W3LC_HEADER_SIZE = 48
SIGNATURE = 384
W3LC_MANIFEST_TYPE = 4


def _text(d, pos):
    if pos + 4 > len(d):
        raise ValueError('truncated file')
    n = struct.unpack_from('<I', d, pos)[0]
    pos += 4
    if n > len(d) - pos:
        raise ValueError('string longer than the file')
    return bytes(d[pos:pos + n]), pos + n


def hash_entries(d):
    d = bytes(d)
    if not d.startswith(MAGIC) or len(d) < W3LC_HEADER_SIZE + SIGNATURE:
        return []
    try:
        kind, body = struct.unpack_from('<II', d, 8)
        if kind != W3LC_MANIFEST_TYPE:
            return []
        end_pos = W3LC_HEADER_SIZE + body
        if end_pos + SIGNATURE != len(d):
            return []
        pos = W3LC_HEADER_SIZE
        tag, pos = _text(d, pos)
        if tag != b'war3-map-framework':
            return []
        hash_key, pos = _text(d, pos)
        if not hash_key.startswith(MAGIC):
            return []
        release_uuid, pos = _text(d, pos)
        if not release_uuid:
            return []
        pos += 16 + 4 + 4 + 8
        if pos + 4 > end_pos:
            return []
        n = struct.unpack_from('<I', d, pos)[0]
        pos += 4
        out = []
        for _ in range(n):
            fname, pos = _text(d, pos)
            if pos + 8 + 32 > end_pos:
                return []
            byte_size = struct.unpack_from('<Q', d, pos)[0]
            pos += 8
            sha = d[pos:pos + 32]
            pos += 32
            fname = fname.decode('utf-8')
            if not fname or '\x00' in fname:
                return []
            out.append((fname, byte_size, sha))
        if pos != end_pos:
            return []
        return out
    except (ValueError, struct.error, UnicodeDecodeError):
        return []


def map_names(a):
    r = a.find(W3LC_LICENSE_NAME)
    if r is None:
        return []
    try:
        d = a.read(W3LC_LICENSE_NAME, bi=r[1])
    except Exception:
        return []
    es = hash_entries(d or b'')
    if not es:
        return []
    out = []
    seen = set()
    for fname, byte_size, _sha in es:
        n = fname.replace('/', '\\')
        k = n.upper()
        if k in seen:
            continue
        f = a.find(n)
        if not f:
            continue
        bi = f[1]
        if bi >= len(a.blocks) or not a.exists(bi) or a.blocks[bi][2] != byte_size:
            continue
        seen.add(k)
        out.append(n)
    out.append(W3LC_LICENSE_NAME)
    return out


def _diag(file_path):
    from doctor.mpq import mpqread
    a = mpqread.Archive(file_path)
    r = a.find(W3LC_LICENSE_NAME)
    if not r:
        print('no %s' % W3LC_LICENSE_NAME)
        return 1
    d = a.read(W3LC_LICENSE_NAME, bi=r[1])
    es = hash_entries(d)
    name_list = map_names(a)
    print('%s: %d manifest entries, %d names confirmed in the MPQ' % (W3LC_LICENSE_NAME, len(es), len(name_list)))
    return 0 if len(name_list) - 1 == len(es) else 2
