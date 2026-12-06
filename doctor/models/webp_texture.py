# Finds the textures stored as WebP images under a .blp or .tga name and converts them to real BLP or TGA.
import io
import os
import struct



TEXTURE_EXT = ('.blp', '.tga')


def is_webp(d):
    return len(d) >= 12 and bytes(d[:4]) == b'RIFF' and bytes(d[8:12]) == b'WEBP'


def byte_size(d):
    if not is_webp(d) or len(d) < 30:
        return None
    d = bytes(d[:32])
    tag = d[12:16]
    try:
        if tag == b'VP8X':
            return (1 + int.from_bytes(d[24:27], 'little'), 1 + int.from_bytes(d[27:30], 'little'))
        if tag == b'VP8 ' and d[23:26] == b'\x9d\x01\x2a':
            w, h = struct.unpack_from('<HH', d, 26)
            return (w & 0x3FFF, h & 0x3FFF)
        if tag == b'VP8L' and d[20] == 0x2F:
            b = struct.unpack_from('<I', d, 21)[0]
            return (1 + (b & 0x3FFF), 1 + ((b >> 14) & 0x3FFF))
    except struct.error:
        return None
    return None


def has_texture_name(fname):
    return os.path.splitext(fname)[1].lower() in TEXTURE_EXT


def webp_image(d):
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(bytes(d)), formats=['WEBP'])
        im.load()
        return im.convert('RGBA')
    except Exception as e:
        raise ValueError('WebP that does not decode: %s' % (str(e) or type(e).__name__))


def converte(d, fname):
    im = webp_image(d)
    if os.path.splitext(fname)[1].lower() == '.tga':
        buf = io.BytesIO()
        (im if im.getextrema()[3][0] < 255 else im.convert('RGB')).save(buf, format='TGA')
        return buf.getvalue()
    from doctor.models import blpwrite
    return blpwrite.blp_jpeg_bytes(im, 100, qtable=blpwrite.QTABLE_HIGH)[1]


def probe_scan(a, all_up_to=20000, sample_size=2000):
    from doctor.mpq import mpqnames
    block_list = [bi for bi in sorted(a.pointed_blocks()) if a.blocks[bi][2] >= 30]

    def webp(bi):
        d = mpqnames.read_unnamed(a, bi, whole=False)
        return bool(d) and is_webp(d)

    if len(block_list) > all_up_to:
        step_size = max(1, len(block_list) // sample_size)
        if not any(webp(bi) for bi in block_list[::step_size]):
            return None
    return set(bi for bi in block_list if webp(bi)) or None


def map_own(a, name_list):
    out = []
    seen = set()
    for n in name_list:
        if not has_texture_name(n) or n.lower() in seen:
            continue
        seen.add(n.lower())
        try:
            achou = a.find(n)
            if not achou:
                continue
            bi = achou[1]
            if a.blocks[bi][2] < 12:
                continue
            v, begin_pos = a.validate_light(bi, n)
            if v != 'ok' or begin_pos is None or len(begin_pos) < 12:
                begin_pos = a.read(n, bi=bi)
        except Exception:
            continue
        if begin_pos is not None and is_webp(begin_pos):
            out.append(n)
    return out


def convert_map(map_path, output, name_list, log=None):
    from doctor.mpq import mpqread
    from doctor.mpq import mpqreplace
    a = mpqread.Archive(map_path)
    hits = map_own(a, name_list)
    replacements, done_names, failures = [], [], []
    block_list = set()
    for i, n in enumerate(hits):
        try:
            bi = a.find(n)[1]
            if bi in block_list:
                done_names.append(n)
                continue
            off, _cs, fs, fl = a.blocks[bi]
            if fl & mpqread.FLAG_ENCRYPT and fl & mpqread.FLAG_FIXKEY:
                raise ValueError('FIX_KEY')
            hash_key = mpqread.key_from_name(n, off, fs, fl) if fl & mpqread.FLAG_ENCRYPT else None
            replacements.append((bi, converte(a.read(n, bi=bi), n), hash_key))
            block_list.add(bi)
            done_names.append(n)
        except Exception:
            failures.append(n)
        if log and i % 100 == 0:
            log('webp: %d of %d' % (i + 1, len(hits)))
    del a
    if replacements:
        bad_ones = [f['bi'] for f in mpqreplace.swap_many(map_path, replacements, output) if not f['ok']]
        if bad_ones:
            raise RuntimeError('%d converted textures do not read back from the copy' % len(bad_ones))
    return {
        'hits': len(block_list) + len(failures),
        'converted': len(block_list),
        'failures': failures,
        'name_list': done_names,
        'block_list': sorted(block_list),
    }
