# The assets of that engine stored as D7RSC001 (AES-256-GCM): the key from the engine plugin the map carries, checked by the tag; the path is part of what the tag checks.
import struct
import zlib



MAGIC = b'D7RSC001'
HEADER_LINES = 64
TAG = 16
PLUGINS = ('wenhao_plugin.tga',)


def _aes():
    from Crypto.Cipher import AES
    return AES


def is_d7rs(d):
    return bytes(d[:8]) == MAGIC and len(d) >= HEADER_LINES + TAG


def header_text(d):
    if not is_d7rs(d):
        raise ValueError('not a D7RSC001 file')
    version_num, byte_size, kind, plaintext, stored_value = struct.unpack_from('<HHIII', d, 8)
    if byte_size != HEADER_LINES:
        raise ValueError('D7RSC001 header of %d bytes (64 expected)' % byte_size)
    if len(d) != HEADER_LINES + stored_value + TAG:
        raise ValueError('D7RSC001 file of %d bytes, the header says %d' % (len(d), HEADER_LINES + stored_value + TAG))
    return {
        'version_num': version_num,
        'kind': kind,
        'plaintext': plaintext,
        'stored_value': stored_value,
        'build': bytes(d[24:40]),
        'nonce': bytes(d[40:52]),
    }


def _aad(d, file_path):
    c = file_path.replace('/', '\\').lower()
    try:
        fname = c.encode('utf-8')
    except UnicodeEncodeError:
        fname = c.encode('utf-8', 'surrogateescape')
    return bytes(d[:HEADER_LINES]) + fname


def decrypt(d, file_path, hash_key):
    h = header_text(d)
    c = _aes().new(hash_key, _aes().MODE_GCM, nonce=h['nonce'])
    c.update(_aad(d, file_path))
    try:
        plaintext = c.decrypt_and_verify(bytes(d[HEADER_LINES:HEADER_LINES + h['stored_value']]), bytes(d[-TAG:]))
    except ValueError:
        raise ValueError('D7RSC001: the key or the path does not open it (%s)' % file_path)
    if h['stored_value'] != h['plaintext']:
        plaintext = zlib.decompress(plaintext)
    if len(plaintext) != h['plaintext']:
        raise ValueError(
            'D7RSC001: %d bytes out, the header says %d (%s)' % (len(plaintext), h['plaintext'], file_path)
        )
    return plaintext


def verify(hash_key, d, file_path):
    try:
        decrypt(d, file_path, hash_key)
        return True
    except (ValueError, zlib.error):
        return False


def plugin_key(dll, build, sample_size=None):
    pos = dll.find(build)
    while pos >= 0:
        if pos >= 32:
            k = bytes(dll[pos - 32:pos])
            if sample_size is None or verify(k, sample_size[0], sample_size[1]):
                return k
        pos = dll.find(build, pos + 1)
    return None


def key_of_map(a, sample_size):
    build = header_text(sample_size[0])['build']
    for fname in PLUGINS:
        try:
            dll = a.read(fname)
        except Exception:
            dll = None
        if dll:
            k = plugin_key(dll, build, sample_size)
            if k is not None:
                return k
    return None


def encrypt(plaintext, file_path, hash_key, build=b'\x00' * 16, nonce=b'\x01' * 12, compress_scope=True):
    body = zlib.compress(plaintext) if compress_scope else plaintext
    header = MAGIC + struct.pack('<HHIII', 1, HEADER_LINES, 2, len(plaintext), len(body)) + build + nonce + b'\x00' * 12
    c = _aes().new(hash_key, _aes().MODE_GCM, nonce=nonce)
    c.update(header + file_path.lower().encode('utf-8'))
    ct, tag = c.encrypt_and_digest(body)
    return header + ct + tag

