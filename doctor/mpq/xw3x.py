# Opens the Moon Java AoS XW3X map and XMPQ art-pack containers (ChaCha20 and LZSS): the payload is unwrapped into an ordinary map or art package.
import atexit
import collections
import hashlib
import os
import shutil
import struct
import tempfile


MAGICS = {b'XW3X': 'XW3X', b'XMPQ': 'XMPQ'}
HEADER_SIZE = 0x80
CHUNK_PLAIN = 0x10000
K1_XOR = bytes.fromhex('f4a942a429ef479c857ff911ac339778daf1060974476044a9e8eef91c1662b1')
TEMP_MAX = 1 << 30

try:
    from Crypto.Cipher import ChaCha20 as _ChaCha20
except Exception:
    _ChaCha20 = None

_CACHE = collections.OrderedDict()
_TEMP = []
_M32 = 0xFFFFFFFF


class Xw3xError(Exception):
    pass


def _temp_dir():
    if not _TEMP:
        p = tempfile.mkdtemp(prefix='devos_map_doctor_xw3x_')
        _TEMP.append(p)
        atexit.register(shutil.rmtree, p, True)
    return _TEMP[0]


def _probe(cab, size):
    if size < HEADER_SIZE or len(cab) < HEADER_SIZE:
        return None
    magic = bytes(cab[:4])
    if magic not in MAGICS:
        return None
    version, hsize, h16 = struct.unpack_from('<III', cab, 4)
    if version != 1 or hsize != HEADER_SIZE or h16 != 16:
        return None
    total, payload_end, count, priority, asset = struct.unpack_from('<QQQQQ', cab, 0x10)
    if count <= 0 or payload_end < HEADER_SIZE or payload_end + count * 8 != size:
        return None
    if total <= 0 or total > TEMP_MAX:
        return None
    last = total - (count - 1) * CHUNK_PLAIN
    if last <= 0 or last > CHUNK_PLAIN:
        return None
    return {
        'format': MAGICS[magic], 'magic': magic.decode('ascii'), 'version_num': version,
        'total': total, 'payload_end': payload_end, 'chunks': count, 'priority': priority,
        'asset_id': '%016x' % asset, 'salt': bytes(cab[0x40:0x60]), 'tamanho_original': size,
        'table': payload_end, 'tabela_bytes': count * 8,
    }


def probe_bytes(data):
    try:
        cab = bytes(data[:HEADER_SIZE])
    except Exception:
        return None
    return _probe(cab, len(data))


def probe_file(path):
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            cab = f.read(HEADER_SIZE)
    except OSError:
        return None
    return _probe(cab, size)


def _rotl(x, n):
    return ((x << n) | (x >> (32 - n))) & _M32


def _qr(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & _M32
    s[d] ^= s[a]
    s[d] = _rotl(s[d], 16)
    s[c] = (s[c] + s[d]) & _M32
    s[b] ^= s[c]
    s[b] = _rotl(s[b], 12)
    s[a] = (s[a] + s[b]) & _M32
    s[d] ^= s[a]
    s[d] = _rotl(s[d], 8)
    s[c] = (s[c] + s[d]) & _M32
    s[b] ^= s[c]
    s[b] = _rotl(s[b], 7)


def _chacha_py(key, data, words):
    const = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]
    st = const + list(struct.unpack('<8I', key)) + list(words)
    out = bytearray(len(data))
    for off in range(0, len(data), 64):
        block = st[:]
        block[12] = (block[12] + off // 64) & _M32
        x = block[:]
        for _ in range(10):
            _qr(x, 0, 4, 8, 12)
            _qr(x, 1, 5, 9, 13)
            _qr(x, 2, 6, 10, 14)
            _qr(x, 3, 7, 11, 15)
            _qr(x, 0, 5, 10, 15)
            _qr(x, 1, 6, 11, 12)
            _qr(x, 2, 7, 8, 13)
            _qr(x, 3, 4, 9, 14)
        ks = struct.pack('<16I', *[(x[i] + block[i]) & _M32 for i in range(16)])
        chunk = data[off:off + 64]
        out[off:off + len(chunk)] = bytes(a ^ b for a, b in zip(chunk, ks))
    return bytes(out)


def chacha20(key, data, words):
    data = bytes(data)
    if not data:
        return b''
    if _ChaCha20 is not None and words[0] == 0:
        nonce = struct.pack('<III', words[1], words[2], words[3])
        return _ChaCha20.new(key=key, nonce=nonce).decrypt(data)
    return _chacha_py(key, data, words)


def derive_key(salt):
    return hashlib.sha512(b'XASSET-K1' + K1_XOR + bytes(salt)).digest()[:32]


def lzss_decompress(src, expected):
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        ctrl = src[i]
        i += 1
        lit = ctrl >> 4
        if lit == 15:
            while True:
                if i >= n:
                    raise Xw3xError('LZSS: literal length runs past the chunk')
                b = src[i]
                i += 1
                lit += b
                if b != 0xFF:
                    break
        if i + lit > n:
            raise Xw3xError('LZSS: literals run past the chunk')
        if lit:
            out += src[i:i + lit]
            i += lit
        if i >= n:
            break
        if i + 2 > n:
            raise Xw3xError('LZSS: missing match offset')
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = ctrl & 0x0F
        if ml == 15:
            while True:
                if i >= n:
                    raise Xw3xError('LZSS: match length runs past the chunk')
                b = src[i]
                i += 1
                ml += b
                if b != 0xFF:
                    break
        ml += 4
        if off == 0 or off > len(out):
            raise Xw3xError('LZSS: bad match offset %d at output %d' % (off, len(out)))
        if len(out) + ml > expected:
            raise Xw3xError('LZSS: output passes the expected %d bytes' % expected)
        if off >= ml:
            st = len(out) - off
            out += out[st:st + ml]
        else:
            pat = bytes(out[-off:])
            out += (pat * (ml // off + 1))[:ml]
    if len(out) != expected:
        raise Xw3xError('LZSS: output %d != expected %d' % (len(out), expected))
    return bytes(out)


def _tabela(f, info, key):
    f.seek(info['table'])
    raw = f.read(info['tabela_bytes'])
    if len(raw) != info['tabela_bytes']:
        raise Xw3xError('chunk table is truncated')
    plana = chacha20(key, raw, (0, 0, 0, 1))
    ents = struct.unpack('<%dQ' % info['chunks'], plana)
    offs, cur = [], HEADER_SIZE
    for v in ents:
        sz = v & 0x7FFFFFFF
        if sz <= 0:
            raise Xw3xError('empty stored chunk')
        offs.append((cur, sz, (v & 0xFFFFFFFF) >> 31))
        cur += sz
    if cur != info['payload_end']:
        raise Xw3xError('chunk sizes add up to %d, expected payload end %d' % (cur, info['payload_end']))
    return offs


def _chunks(f, info, key, offsets, write, progress=None):
    total, count = info['total'], info['chunks']
    for idx, (off, sz, raw) in enumerate(offsets):
        expected = CHUNK_PLAIN if idx < count - 1 else total - (count - 1) * CHUNK_PLAIN
        f.seek(off)
        enc = f.read(sz)
        if len(enc) != sz:
            raise Xw3xError('chunk %d is truncated' % idx)
        pt = chacha20(key, enc, (0, 0, idx, 0))
        if raw:
            if sz != expected:
                raise Xw3xError('raw chunk %d has size %d, expected %d' % (idx, sz, expected))
            blob = pt
        else:
            blob = lzss_decompress(pt, expected)
        write(blob)
        if progress is not None and ((idx + 1) % 64 == 0 or idx + 1 == count):
            try:
                progress(min((idx + 1) * CHUNK_PLAIN, total), total)
            except Exception:
                pass


def decrypt_bytes(data, progress=None):
    import io
    info = probe_bytes(data)
    if info is None:
        raise Xw3xError('not an XW3X/XMPQ container')
    key = derive_key(info['salt'])
    f = io.BytesIO(bytes(data))
    offsets = _tabela(f, info, key)
    out = bytearray()

    def write(b):
        out.extend(b)
    _chunks(f, info, key, offsets, write, progress)
    if len(out) != info['total']:
        raise Xw3xError('payload %d != expected %d' % (len(out), info['total']))
    return bytes(out), info


def restore(path, progress=None):
    try:
        st = os.stat(path)
        chave_cache = (os.path.abspath(path), st.st_size, st.st_mtime_ns)
    except OSError as e:
        return None, {'err': str(e)}
    if chave_cache in _CACHE:
        t, info = _CACHE[chave_cache]
        if t is None or os.path.isfile(t):
            _CACHE.move_to_end(chave_cache)
            return t, info
    info = probe_file(path)
    if info is None:
        return None, {'err': 'not an XW3X/XMPQ container'}
    ext = '.w3x' if info['format'] == 'XW3X' else '.mpq'
    tag = hashlib.sha1(repr(chave_cache).encode('utf-8', 'replace')).hexdigest()[:16]
    out = os.path.join(_temp_dir(), 'xw3x_%s%s' % (tag, ext))
    tmp = '%s.%d.part' % (out, os.getpid())
    try:
        key = derive_key(info['salt'])
        with open(path, 'rb') as f:
            offsets = _tabela(f, info, key)
            with open(tmp, 'wb') as g:
                _chunks(f, info, key, offsets, g.write, progress)
        if os.path.getsize(tmp) != info['total']:
            raise Xw3xError('payload %d != expected %d' % (os.path.getsize(tmp), info['total']))
        os.replace(tmp, out)
    except (OSError, Xw3xError, struct.error) as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        res = (None, dict(info, err=str(e)))
        _CACHE[chave_cache] = res
        while len(_CACHE) > 4:
            _CACHE.popitem(last=False)
        return res
    info = dict(info)
    info.pop('salt', None)
    info['restored'] = out
    res = (out, info)
    _CACHE[chave_cache] = res
    while len(_CACHE) > 4:
        _CACHE.popitem(last=False)
    return res
