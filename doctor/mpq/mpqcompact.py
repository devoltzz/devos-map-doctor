# Compacts an MPQ archive, dropping the space left by replaced files.
import os
import struct

from doctor.mpq import mpqpatch as m
from doctor.mpq import mpqlib as _ML


MPQ_HASH_FILE_KEY = 3


def compact(src, dst):
    m._crypt = m._init_crypt()
    f = open(src, 'rb')
    head = f.read(4096)
    off = _ML.header_offset(src)
    if off + 32 > len(head):
        f.seek(0)
        head = f.read(off + 32)
    magic, hsize, asize, ver, bshift, hoff, boff, hcount, bcount = struct.unpack_from('<4sIIHHIIII', head, off)
    assert ver == 0, 'MPQ v1 only'
    f.seek((off + hoff) & 0xFFFFFFFF)
    htab_enc = f.read(hcount * 16)
    f.seek((off + boff) & 0xFFFFFFFF)
    btab = bytearray(m.decrypt(f.read(bcount * 16), m.hash_string('(block table)', MPQ_HASH_FILE_KEY)))
    live = None
    blocks = []
    for bi in range(bcount):
        pos, psize, usize, fl = struct.unpack_from('<IIII', btab, bi * 16)
        if fl & 0x10000:
            if live is None:
                htab = m.decrypt(htab_enc, m.hash_string('(hash table)', MPQ_HASH_FILE_KEY))
                live = set(struct.unpack_from('<I', htab, k * 16 + 12)[0] for k in range(hcount))
            if bi in live:
                raise SystemExit('block %d encrypted (flags %08x): compaction not supported' % (bi, fl))
            struct.pack_into('<IIII', btab, bi * 16, 0, 0, 0, 0)
            continue
        blocks.append((pos, psize, usize, fl, bi))
    blocks.sort()
    part = dst + '.part'
    out = open(part, 'wb')
    try:
        return _compacta(f, out, off, magic, hsize, ver, bshift, hcount, bcount, htab_enc, btab, blocks, dst, part)
    except BaseException:
        out.close()
        if os.path.isfile(part):
            os.remove(part)
        raise
    finally:
        f.close()


def _compacta(f, out, off, magic, hsize, ver, bshift, hcount, bcount, htab_enc, btab, blocks, dst, part):
    f.seek(0)
    out.write(f.read(off))
    out.write(b'\0' * 0x20)
    cur = 0x20
    total_in = 0
    for pos, psize, usize, fl, bi in blocks:
        if psize == 0 or not (fl & 0x80000000):
            struct.pack_into('<IIII', btab, bi * 16, cur, psize, usize, fl)
            continue
        f.seek(off + pos)
        data = f.read(psize)
        if len(data) != psize:
            raise SystemExit('block %d truncated (pos %d, %d bytes)' % (bi, pos, psize))
        out.write(data)
        struct.pack_into('<IIII', btab, bi * 16, cur, psize, usize, fl)
        cur += psize
        total_in += psize
    new_hoff = cur
    out.write(htab_enc)
    cur += hcount * 16
    new_boff = cur
    out.write(m.encrypt(bytes(btab), m.hash_string('(block table)', MPQ_HASH_FILE_KEY)))
    cur += bcount * 16
    out.seek(off)
    out.write(struct.pack('<4sIIHHIIII', magic, hsize, cur, ver, bshift, new_hoff, new_boff, hcount, bcount))
    out.close()
    os.replace(part, dst)
    return len(blocks), total_in, cur + off
