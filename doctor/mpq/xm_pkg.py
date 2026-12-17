# The encrypted game.pkg of xmload maps: decrypted and unpacked with what the map ships.
import hashlib
import io
import os
import struct



SALT = b'XMP[G-lz4-sodium-key-2026-xmlap\0'
BLX_SEED = 0x24125689
_SIGMA = b'expand 32-byte k'
_P1305 = (1 << 130) - 5


LOADER_FILES = ('luahelper.tga', 'xm.key', 'xmload.lua', 'war3map.jx')


class PackError(Exception):
    pass


def _rotl(x, n):
    return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF


def hsalsa20(key, inp):
    x = list(struct.unpack('<16I', _SIGMA[:4] + key[:16] + _SIGMA[4:8] + inp + _SIGMA[8:12] + key[16:]
                           + _SIGMA[12:]))
    for _ in range(10):
        for group in (((0, 4, 8, 12), (5, 9, 13, 1), (10, 14, 2, 6), (15, 3, 7, 11)),
                      ((0, 1, 2, 3), (5, 6, 7, 4), (10, 11, 8, 9), (15, 12, 13, 14))):
            for a, b, c, d in group:
                x[b] ^= _rotl((x[a] + x[d]) & 0xFFFFFFFF, 7)
                x[c] ^= _rotl((x[b] + x[a]) & 0xFFFFFFFF, 9)
                x[d] ^= _rotl((x[c] + x[b]) & 0xFFFFFFFF, 13)
                x[a] ^= _rotl((x[d] + x[c]) & 0xFFFFFFFF, 18)
    return struct.pack('<8I', x[0], x[5], x[10], x[15], x[6], x[7], x[8], x[9])


def poly1305(key, msg):
    r = int.from_bytes(key[:16], 'little') & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:], 'little')
    h = 0
    for i in range(0, len(msg), 16):
        h = (h + int.from_bytes(msg[i:i + 16] + b'\x01', 'little')) * r % _P1305
    return ((h + s) & ((1 << 128) - 1)).to_bytes(16, 'little')


def open_secretbox(key, nonce, box):
    from Crypto.Cipher import Salsa20
    if len(box) < 16:
        raise PackError('box of %d B' % len(box))
    tag, cipher = box[:16], box[16:]
    stream = Salsa20.new(key=hsalsa20(key, nonce[:16]), nonce=nonce[16:24])
    mac_key = stream.encrypt(bytes(32))
    if poly1305(mac_key, cipher) != tag:
        raise PackError('wrong Poly1305 tag')
    return stream.decrypt(cipher)


def lz4_block(src, size):
    out = bytearray()
    i, n = 0, len(src)
    try:
        while i < n:
            token = src[i]
            i += 1
            lit = token >> 4
            if lit == 15:
                while True:
                    b = src[i]
                    i += 1
                    lit += b
                    if b != 255:
                        break
            out += src[i:i + lit]
            i += lit
            if i >= n:
                break
            dist = src[i] | src[i + 1] << 8
            i += 2
            match = token & 15
            if match == 15:
                while True:
                    b = src[i]
                    i += 1
                    match += b
                    if b != 255:
                        break
            match += 4
            if dist == 0 or dist > len(out) or len(out) + match > size:
                raise PackError('LZ4: copy outside the block')
            start = len(out) - dist
            if dist >= match:
                out += out[start:start + match]
            else:
                piece = bytes(out[start:])
                out += (piece * (match // dist + 1))[:match]
    except IndexError:
        raise PackError('LZ4: truncated block')
    if len(out) != size:
        raise PackError('LZ4: %d B instead of %d' % (len(out), size))
    return bytes(out)


def undo_blx(data):
    return b'BLP1' + _unchain(data[4:], (len(data) ^ BLX_SEED) & 0xFFFFFFFF)


def _unchain(body, seed):
    import numpy as np
    n = len(body) >> 2
    cipher = np.frombuffer(body, dtype='<u4', count=n)
    turns = np.arange(n, dtype=np.uint32) * 2 % 32
    seed = np.uint32(seed)
    keys_ = np.where(turns == 0, seed, (seed << turns) | (seed >> ((32 - turns) % 32)))
    plain = np.bitwise_xor.accumulate(cipher ^ keys_)
    out = plain.astype('<u4').tobytes()
    tail = body[n * 4:]
    if tail:
        last = int(plain[-1]) if n else 0
        key = _rotl_n(int(seed), 2 * n % 32)
        word = int.from_bytes(tail + bytes(4 - len(tail)), 'little') ^ last ^ key
        out += word.to_bytes(4, 'little')[:len(tail)]
    return out


def undo_luab(data):
    if len(data) < 9 or data[:4] != b'LuaB':
        raise PackError('not LuaB')
    out = _unchain(data[8:], struct.unpack_from('<I', data, 4)[0])
    if out[:4] != b'\x1bLua':
        raise PackError('LuaB: not bytecode after the chain')
    return out


def _rotl_n(x, n):
    return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF if n else x


PEM_NAME = 'game.pem'


def _der(buf, p):
    if p + 2 > len(buf):
        raise PackError('game.pem: the key ends early')
    tag, size, p = buf[p], buf[p + 1], p + 2
    if size & 0x80:
        n = size & 0x7F
        if not 0 < n <= 4 or p + n > len(buf):
            raise PackError('game.pem: a bad DER length')
        size, p = int.from_bytes(buf[p:p + n], 'big'), p + n
    if p + size > len(buf):
        raise PackError('game.pem: the key ends early')
    return tag, buf[p:p + size], p + size


def rsa_public_key(der):
    tag, body, _e = _der(der, 0)
    if tag != 0x30:
        raise PackError('game.pem: the key is not a DER sequence')
    t1, b1, p = _der(body, 0)
    if t1 == 0x30:
        t2, b2, _p = _der(body, p)
        if t2 != 0x03 or not b2 or b2[0]:
            raise PackError('game.pem: no key bit string')
        tag, body, _e = _der(b2[1:], 0)
        t1, b1, p = _der(body, 0)
    t2, b2, _p = _der(body, p)
    if t1 != 0x02 or t2 != 0x02:
        raise PackError('game.pem: the key has no modulus and exponent')
    return int.from_bytes(b1, 'big'), int.from_bytes(b2, 'big')


def _public_open(block, n, e):
    size = (n.bit_length() + 7) // 8
    if len(block) != size or int.from_bytes(block, 'big') >= n:
        return None
    m = pow(int.from_bytes(block, 'big'), e, n).to_bytes(size, 'big')
    end = m.find(b'\0', 2)
    if m[:2] != b'\x00\x01' or end < 10 or m[2:end].strip(b'\xff'):
        return None
    return m[end + 1:]


def _dll_va(dll, va, size):
    try:
        pe = struct.unpack_from('<I', dll, 0x3C)[0]
        if dll[pe:pe + 4] != b'PE\0\0':
            return None
        nsec, opt = struct.unpack_from('<H', dll, pe + 6)[0], struct.unpack_from('<H', dll, pe + 20)[0]
        base = struct.unpack_from('<I', dll, pe + 24 + 28)[0]
        for k in range(nsec):
            s = pe + 24 + opt + 40 * k
            vsize, rva, rsize, raw = struct.unpack_from('<4I', dll, s + 8)
            if rva <= va - base and va - base + size <= rva + max(vsize, rsize) and va - base + size <= rva + rsize:
                o = raw + va - base - rva
                return dll[o:o + size]
    except struct.error:
        pass
    return None


_PEM_KEY_CODE = (rb'\x6a\x20\x68(.{4})\xba\x20\x00\x00\x00.{0,96}?\x6a\x0c\x68(.{4})\xba\x0c\x00\x00\x00.{0,48}?'
                 rb'\xba(.{4})\x50\xb9(.{4})')


def dll_pem_key(dll):
    import base64
    import re
    from Crypto.Cipher import AES
    if not dll or dll[:2] != b'MZ':
        return None
    for m in re.finditer(_PEM_KEY_CODE, dll, re.S):
        kva, nva, size, bva = (struct.unpack('<I', g)[0] for g in m.groups())
        if not 32 < size <= 0x4000:
            continue
        key, nonce, box = _dll_va(dll, kva, 32), _dll_va(dll, nva, 12), _dll_va(dll, bva, size)
        if not (key and nonce and box):
            continue
        try:
            text = AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(box[:-16], box[-16:])
            der = base64.b64decode(b''.join(text.split()), validate=True)
            rsa_public_key(der)
            return der
        except (ValueError, PackError):
            continue
    return None


def pem_text(pem_box, k0, dll=None):
    from Crypto.Cipher import AES
    if len(pem_box) < 12 + 16 + 64:
        raise PackError('game.pem is too short')
    try:
        return AES.new(k0, AES.MODE_GCM, nonce=pem_box[:12]).decrypt_and_verify(pem_box[12:-16], pem_box[-16:])
    except ValueError:
        pass
    if callable(dll):
        dll = dll()
    der = dll_pem_key(dll) if dll else None
    if der is None:
        raise PackError('game.pem does not open with the key of war3map.jx' +
                        (' nor with a key of luahelper.tga' if dll else ''))
    n, e = rsa_public_key(der)
    size = (n.bit_length() + 7) // 8
    if len(pem_box) % size:
        raise PackError('game.pem is not whole RSA blocks of %d B' % size)
    out = []
    for i in range(0, len(pem_box), size):
        m = _public_open(pem_box[i:i + size], n, e)
        if m is None:
            raise PackError('game.pem: block %d does not open with the key of luahelper.tga' % (i // size))
        out.append(m)
    return b''.join(out)


def pem_seed(pem_box, k0, dll=None):
    import base64
    import re
    text = pem_text(pem_box, k0, dll)

    def block(label):
        m = re.search(rb'-----BEGIN ' + label + rb'-----(.*?)-----END ' + label + rb'-----', text, re.S)
        if not m:
            raise PackError('game.pem has no %s block' % label.decode('ascii'))
        try:
            return base64.b64decode(b''.join(m.group(1).split()), validate=True)
        except ValueError:
            raise PackError('game.pem: the %s block is not base64' % label.decode('ascii'))
    try:
        der = block(b'PUBLIC KEY')
    except PackError:
        der = block(b'RSA PUBLIC KEY')
    n, e = rsa_public_key(der)
    size = (n.bit_length() + 7) // 8
    c = block(b'CIPHERTEXT')
    if len(c) != size or int.from_bytes(c, 'big') >= n:
        raise PackError('game.pem: the CIPHERTEXT block is not of the key size')
    m = pow(int.from_bytes(c, 'big'), e, n).to_bytes(size, 'big')
    end = m.find(b'\0', 2)
    if m[:2] != b'\x00\x01' or end < 10 or m[2:end].strip(b'\xff') or len(m) - end - 1 != 32:
        raise PackError('game.pem: the CIPHERTEXT block does not open with its key')
    return m[end + 1:]


def seed(script_jx, pem_box=None, dll=None):
    k0 = hashlib.sha256(script_jx).digest()
    if pem_box:
        k0 = pem_seed(pem_box, k0, dll)
    return k0


def keys(script_jx, pem_box=None, dll=None):
    k0 = seed(script_jx, pem_box, dll)
    return hashlib.sha256(SALT + k0 + b'idx').digest()[:16], hashlib.sha256(SALT + k0 + b'dat').digest()


def archive_seed(archive):
    pem_box = archive.read(PEM_NAME) if archive.find(PEM_NAME) else None
    dll = (lambda: archive.read('luahelper.tga')) if pem_box and archive.find('luahelper.tga') else None
    return seed(archive.read('war3map.jx'), pem_box, dll)


def archive_keys(archive):
    k0 = archive_seed(archive)
    return hashlib.sha256(SALT + k0 + b'idx').digest()[:16], hashlib.sha256(SALT + k0 + b'dat').digest()


def read_index(head, index_key):
    from Crypto.Cipher import AES
    if len(head) < 36:
        raise PackError('game.pkg is too short')
    nonce, length = head[:12], struct.unpack_from('<Q', head, 12)[0]
    if length < 24 or 20 + length > len(head):
        raise PackError('the index size (%d) does not fit in the file' % length)
    block = head[20:20 + length]
    try:
        plain = AES.new(index_key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(block[:-16], block[-16:])
    except ValueError:
        raise PackError('the index tag does not verify: another salt, another war3map.jx or a game.pem in the map')
    if plain[:4] == b'GPMX':
        size = struct.unpack_from('<I', plain, 4)[0] if len(plain) >= 8 else 0
        if not 0 < size <= 0x1000 or 8 + size > len(plain):
            raise PackError('the GPMX index has a signature of %d B' % size)
        plain = plain[8 + size:]
    if len(plain) < 8:
        raise PackError('the index has no entry count')
    count = struct.unpack_from('<Q', plain, 0)[0]
    for wide in (False, True):
        items = _index_rows(plain, count, wide)
        if items is not None:
            return items
    raise PackError('the index (%d B) does not close with its %d entries in either entry layout' % (len(plain), count))


def _index_rows(plain, count, wide):
    fields, size = ('<4Q', 32) if wide else ('<5I', 20)
    if count > (len(plain) - 8) // (4 + size + 24):
        return None
    p, items = 8, []
    try:
        for _ in range(count):
            n = struct.unpack_from('<I', plain, p)[0]
            name = plain[p + 4:p + 4 + n]
            p += 4 + n
            row = struct.unpack_from(fields, plain, p)
            item_nonce = plain[p + size:p + size + 24]
            p += size + 24
            items.append((name,) + row[:4] + (1 if wide else row[4], item_nonce))
    except struct.error:
        return None
    return items if p == len(plain) else None


def open_item(stream_in, entry, data_key):
    name, usize, _csize, disk, offset, flags, nonce = entry
    stream_in.seek(offset)
    box = stream_in.read(disk)
    if len(box) != disk:
        raise PackError('%r: truncated' % name)
    plain = open_secretbox(data_key, nonce, box)
    data = lz4_block(plain, usize) if flags & 1 else plain
    if len(data) != usize:
        raise PackError('%r: %d B instead of %d' % (name, len(data), usize))
    if data[:4] == b'LuaC':
        return open_luac(data)
    if data[:4] == b'BLX1':
        return undo_blx(data)
    if data[:4] == b'MDB3':
        from doctor.mpq import xm_mdb3
        try:
            return xm_mdb3.convert(data)
        except (xm_mdb3.Mdb3Error, struct.error):
            return data
    return data


_NATIVO = []


def _xxtea_nativo():
    if not _NATIVO:
        try:
            from doctor.script import jass_native
            _NATIVO.append(jass_native.load_xxtea())
        except Exception:
            _NATIVO.append(None)
    return _NATIVO[0]


def xxtea_decrypt(data, key, nativo=True):
    k16 = key.ljust(16, b'\0')[:16]
    k = struct.unpack('<4I', k16)
    n = len(data) // 4
    if n < 2:
        raise PackError('XXTEA: too short')
    rodadas = _xxtea_nativo() if nativo else None
    if rodadas is not None:
        plain = rodadas(data[:n * 4], k16, True)
        size = struct.unpack_from('<I', plain, n * 4 - 4)[0]
        if not 0 <= size <= (n - 1) * 4:
            raise PackError('XXTEA: wrong key')
        return plain[:size]
    v = list(struct.unpack('<%dI' % n, data[:n * 4]))
    last, mask, delta = n - 1, 0xFFFFFFFF, 0x9E3779B9
    total = ((6 + 52 // n) * delta) & mask
    y = v[0]
    while total:
        e = (total >> 2) & 3
        for x in range(last, 0, -1):
            z = v[x - 1]
            y = v[x] = (
                v[x] - ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((total ^ y) + (k[(x & 3) ^ e] ^ z)))
            ) & mask
        z = v[last]
        y = v[0] = (v[0] - ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((total ^ y) + (k[e] ^ z)))) & mask
        total = (total - delta) & mask
    plain = struct.pack('<%dI' % n, *v)
    size = v[last]
    if not 0 <= size <= last * 4:
        raise PackError('XXTEA: wrong key')
    return plain[:size]


def xxtea_keys(dll):
    import re

    marks = [
        (m.group(1) or m.group(2))[0] if m.group(1) or m.group(2) else 0
        for m in re.finditer(rb'\x34(.)|\x80\xf3(.)', dll, re.S)
    ]
    first = [m.group(2) is not None for m in re.finditer(rb'\x34(.)|\x80\xf3(.)', dll, re.S)]
    values = bytes(marks)
    out = []
    for at in [m.start() for m in re.finditer(b'XMPKG', values)]:
        for i in range(at + 5, min(at + 405, len(values) - 16)):
            word = values[i:i + 16]
            if first[i] and not any(first[i + 1:i + 16]) and word.isalnum() and word not in out:
                out.append(word)
    return out


def xmpkg_zip(package, dll):
    import zipfile
    for key in xxtea_keys(dll or b''):
        try:
            plain = xxtea_decrypt(package[5:], key)
        except PackError:
            continue
        if plain[:4] == b'PK\x03\x04':
            return zipfile.ZipFile(io.BytesIO(plain))
    raise PackError('XMPKG: no key of the DLL opens it')


def entries(archive):
    package = archive.read('game.pkg')
    if package[:5] == b'XMPKG':
        z = xmpkg_zip(package, archive.read('luahelper.tga') if archive.find('luahelper.tga') else None)
        return [(i.filename.replace('/', chr(92)), z.read(i)) for i in z.infolist() if not i.is_dir()]
    index_key, data_key = archive_keys(archive)
    stream = io.BytesIO(package)
    return [(item[0].decode('utf-8', 'surrogateescape').replace('/', chr(92)), open_item(stream, item, data_key))
            for item in read_index(package, index_key)]


def open_luac(data):
    from Crypto.Cipher import ChaCha20_Poly1305
    inner = hashlib.blake2b(b'XMLua', digest_size=32).digest()
    key = hashlib.blake2b(b'XMData', digest_size=32, key=inner).digest()
    try:
        return ChaCha20_Poly1305.new(key=key, nonce=data[4:16]).decrypt_and_verify(data[16:-16], data[-16:])
    except ValueError:
        raise PackError('LuaC: wrong tag')


def safe_path(folder, name):
    text = name.decode('utf-8', 'replace').replace('\\', '/')
    parts = [p for p in text.split('/') if p not in ('', '.')]
    if not parts or '..' in parts or any(':' in p or any(ord(c) < 32 or c in '<>"|?*' for c in p) for p in parts):
        raise PackError('unsafe name in the package: %r' % name)
    return os.path.join(folder, *parts)


def extract(map_path, folder=None, log=print):
    import collections
    from doctor.mpq import mpqread
    a = mpqread.Archive(map_path)
    if not opens(a):
        raise PackError('the map has no war3map.jx and game.pkg this reads')
    items = entries(a)
    r = {'files': len(items), 'bytes': sum(len(d) for _n, d in items), 'by_signature': collections.Counter(),
         'by_type': collections.Counter(os.path.splitext(n)[1].lower() for n, _d in items)}
    if folder is None:
        return r
    for k, (name, data) in enumerate(items):
        dest = safe_path(folder, name.encode('utf-8', 'surrogateescape'))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as s:
            s.write(data)
        r['by_signature'][data[:4]] += 1
        if k and k % 500 == 0:
            log('   %d/%d' % (k, len(items)))
    return r


def opens(archive):
    try:
        if not archive.find('war3map.jx') or not archive.find('game.pkg'):
            return False
        package = archive.read('game.pkg')
        if package[:5] == b'XMPKG':
            return bool(archive.find('luahelper.tga')) and xmpkg_zip(package, archive.read('luahelper.tga')) is not None
        read_index(package, archive_keys(archive)[0])
        return True
    except (PackError, struct.error):
        return False


def opens_loose(archive):
    try:
        return (not archive.find('game.pkg') and all(archive.find(n) for n in LOADER_FILES))
    except (PackError, struct.error):
        return False


def open_loose(data):
    if data[:4] == b'LuaB':
        return undo_luab(data)
    if data[:4] == b'BLX1':
        return undo_blx(data)
    if data[:4] == b'MDB3':
        from doctor.mpq import xm_mdb3
        try:
            return xm_mdb3.convert(data)
        except (xm_mdb3.Mdb3Error, struct.error):
            return None
    return None


def lua_source(code):
    if code[:5] != b'\x1bLuaS' or len(code) < 35:
        return ''
    size_t = code[13]
    p = 34
    n = code[p]
    p += 1
    if n == 0xFF:
        n = int.from_bytes(code[p:p + size_t], 'little')
        p += size_t
    return code[p:p + n - 1].decode('utf-8', 'surrogateescape') if n else ''


def module_name(source):
    s = source.lstrip('@=').replace('/', chr(92))
    low = s.lower()
    for mark in (r'\map\map' + chr(92), r'\map' + chr(92)):
        k = low.rfind(mark)
        if k >= 0:
            s = s[k + len(mark):]
            break
    else:
        return ''
    return s[8:] if s.lower().startswith('scripts' + chr(92)) else s


def loose_to_map(map_path, out, log=print, real_script=True):
    import collections
    from doctor.mpq import mpq_rebuild
    from doctor.mpq import mpqread
    a = mpqread.Archive(map_path)
    if not opens_loose(a):
        raise PackError('the map has not the loose form of the xmload pack')
    lua, by_type, unnamed = {}, collections.Counter(), []

    def opened(bi, data):
        try:
            plain = open_loose(data)
        except PackError:
            return data
        if plain is None:
            return data
        by_type[data[:4].decode('latin-1')] += 1
        if data[:4] == b'LuaB':
            name = module_name(lua_source(plain))
            if name:
                lua[name] = plain
            else:
                unnamed.append(bi)
        return plain

    mpq_rebuild.rebuild(map_path, out, list(LOADER_FILES) + ['war3map.j'], log=lambda s: None, transform=opened)
    if not lua:
        raise PackError('no LuaB module opens: the game is not in the loose pack')
    script = None
    if real_script:
        from doctor.mpq import mpqadd
        from doctor.mpq import xm_jx
        b = mpqread.Archive(out)
        script = xm_jx.map_script(a.read('war3map.jx'), a.read('war3map.j'), xm_jx.archive_key(a))
        mpqadd.add_files(out, [('war3map.j', script)], to_delete=[n for n in LOADER_FILES + (PEM_NAME,) if b.find(n)],
                         log=lambda s: None)
    return {'files': sum(by_type.values()), 'lua': lua, 'unnamed': unnamed, 'by_type': dict(by_type),
            'bytes': os.path.getsize(out), 'real_script': len(script) if script else 0}


def unpack_to_map(map_path, out, keep_package=False, log=print, real_script=False):
    import io
    from doctor.mpq import mpq_rebuild
    from doctor.mpq import mpqread
    a = mpqread.Archive(map_path)
    if not opens(a):
        raise PackError('the map has no war3map.jx and game.pkg this reads')
    items = entries(a)
    added, replaced = {}, {}
    for name, data in items:
        (replaced if a.find(name) else added)[name] = data
    removed = () if keep_package else ('game.pkg',)
    slots = a.hash_n
    factor = 1
    while slots * factor < 2 * (len(added) + len(replaced) + a.block_n):
        factor *= 2
    mpq_rebuild.rebuild(map_path, out, [], replaced, added, removed, log=lambda s: None, hash_factor=factor)
    b = mpqread.Archive(out)
    for name, data in list(replaced.items()) + list(added.items()):
        if b.read(name) != data:
            raise PackError('%s did not read back equal' % name)
    if bool(b.find('game.pkg')) != bool(keep_package):
        raise PackError('game.pkg is not as requested')
    script = None
    if real_script and not keep_package:
        from doctor.mpq import mpqadd
        from doctor.mpq import xm_jx
        script = xm_jx.map_script(a.read('war3map.jx'), a.read('war3map.j'), xm_jx.archive_key(a))
        mpqadd.add_files(out, [('war3map.j', script)], to_delete=[n for n in LOADER_FILES + (PEM_NAME,) if b.find(n)],
                         log=lambda s: None)
    return {'files': len(items), 'replaced': len(replaced), 'added': len(added), 'package_kept': bool(keep_package),
            'bytes': os.path.getsize(out), 'real_script': len(script) if script else 0}

