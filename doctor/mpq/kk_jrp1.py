# The KK platform JRP1 resource protection (each file in its own AES-256-GCM envelope, the key from the platform session): recognises and counts the envelopes.
import struct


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

