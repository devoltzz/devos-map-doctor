# The EHTA package of the KK platform container (the map's Lua game: XXTEA, a password 7z, RSA-OAEP + AES-256-GCM per module): the key from the plugin engine the map carries, the engine's opcode numbering restored, the modules decompiled to readable Lua.
import base64
import hashlib
import io
import json
import math
import os
import struct
import time


SIGNATURE = b'EHTA'
INDEX_KEY = b'e2abbc5893e096a1'
MAGIC_7Z = b'7z\xbc\xaf\x27\x1c'
_GROUP_7Z = 'folder'
MAGIC_WHLC =b'\x1bWHLC\r\n\x1a'
MIN_BLOCK = 1 << 20
ENGINES = {
    '2c24fcd1c552493dd89b3ef199ad264cb5debceece301017cbd0c0b87598cf34': {
        'fname': 'jass_engine.dll (the platform plugin resource 109)',
        'share': 0x10C689B3, 'share_n': 62,
        'static_part': 0x107E761E, 'static_n': 32,
        'aad_a': (0x107E7164, 3), 'aad_b': (0x107E7167, 384),
        'nonce': 0x107E7602, 'nonce_n': 12,
        'blob': 0x107E72E7, 'blob_n': 795,
        'tag': 0x107E760E, 'tag_n': 16,
    },
}
MIXED_OPCODES = (20, 21, 22, 23, 24, 13, 14, 15, 18, 19, 16, 17, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34,
                 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 0, 1, None, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
                 None)
OPCODES = dict((i, s) for i, s in enumerate(MIXED_OPCODES) if s is not None)
INVERSE = dict((s, i) for i, s in OPCODES.items())
assert len(MIXED_OPCODES) == 47 and len(OPCODES) == 45 and len(INVERSE) == 45


class EhtaError(Exception):
    pass


class NoEhta(EhtaError):
    pass


MASK = 0xFFFFFFFF
DELTA = 0x9E3779B9


_NATIVE_SOUND = []


def _xxtea_native():
    if not _NATIVE_SOUND:
        try:
            from doctor.script import jass_native
            _NATIVE_SOUND.append(jass_native.load_xxtea())
        except Exception:
            _NATIVE_SOUND.append(None)
    return _NATIVE_SOUND[0]


def _xxtea(data, key, decipher=True, native=True):
    if len(key) < 16 or len(data) % 4 or len(data) < 8:
        raise EhtaError('XXTEA needs 16 key bytes and a multiple of 4 (got %d and %d)' % (len(key), len(data)))
    rounds = _xxtea_native() if native else None
    if rounds is not None:
        out = rounds(data, key, decipher)
        if not decipher:
            return out
        end_pos = struct.unpack_from('<I', out, len(out) - 4)[0]
        if not len(data) - 7 <= end_pos <= len(data) - 4:
            raise EhtaError('the XXTEA length word is not plausible (%d of %d)' % (end_pos, len(data)))
        return out[:end_pos]
    v = list(struct.unpack('<%dI' % (len(data) // 4), data))
    n = len(v)
    k = struct.unpack('<4I', key[:16])
    if decipher:
        total = ((6 + 52 // n) * DELTA) & MASK
        y = v[0]
        while total:
            e = (total >> 2) & 3
            for p in range(n - 1, -1, -1):
                z = v[p - 1] if p else v[-1]
                mx = (((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((total ^ y) + (k[(p & 3) ^ e] ^ z))) & MASK
                y = v[p] = (v[p] - mx) & MASK
            total = (total - DELTA) & MASK
        end_pos = v[-1]
        if not len(data) - 7 <= end_pos <= len(data) - 4:
            raise EhtaError('the XXTEA length word is not plausible (%d of %d)' % (end_pos, len(data)))
        return struct.pack('<%dI' % n, *v)[:end_pos]
    z = v[-1]
    total = 0
    for _ in range(6 + 52 // n):
        total = (total + DELTA) & MASK
        e = (total >> 2) & 3
        for p in range(n):
            y = v[(p + 1) % n]
            mx = (((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((total ^ y) + (k[(p & 3) ^ e] ^ z))) & MASK
            z = v[p] = (v[p] + mx) & MASK
    return struct.pack('<%dI' % n, *v)


def is_ehta(data):
    return bool(data) and data[:4] == SIGNATURE


def fields(data):
    if not is_ehta(data):
        raise NoEhta('not an EHTA block')
    pos, out = 4, []
    for _ in range(2):
        if pos + 4 > len(data):
            raise EhtaError('the EHTA block ends before a field length')
        n = struct.unpack_from('<I', data, pos)[0]
        pos += 4
        if n > len(data) - pos:
            raise EhtaError('the EHTA field %d passes the end of the block' % (len(out) + 1))
        try:
            out.append(base64.b64decode(data[pos:pos + n], validate=True))
        except Exception as e:
            raise EhtaError('the EHTA field %d is not base64: %s' % (len(out) + 1, e))
        pos += n
    if pos != len(data):
        raise EhtaError('the EHTA block has %d trailing byte(s)' % (len(data) - pos))
    return out


def index_(data):
    a, _b = fields(data)
    try:
        idx = json.loads(_xxtea(a, INDEX_KEY))
    except EhtaError:
        raise
    except Exception as e:
        raise EhtaError('the EHTA index is not JSON after XXTEA: %s' % e)
    if not isinstance(idx, dict) or not isinstance(idx.get('file_list'), list) or \
            not isinstance(idx.get('data1'), str) or not isinstance(idx.get('data2'), str):
        raise EhtaError('the EHTA index has no data1/data2/file_list')
    return idx


def data_key(idx):
    try:
        return hashlib.md5(idx['data1'].encode('ascii')).hexdigest()[:16].encode('ascii')
    except UnicodeEncodeError:
        raise EhtaError('the EHTA data1 is not ASCII')


def seven_z(data, idx=None):
    idx = idx or index_(data)
    key = data_key(idx)
    _a, b = fields(data)
    try:
        x = _xxtea(b, key)
        if not x:
            raise EhtaError('the second EHTA field is empty after XXTEA')
        file_ = _xxtea(base64.b64decode(x, validate=True), key)
    except EhtaError:
        raise
    except Exception as e:
        raise EhtaError('the second EHTA field does not open: %s' % e)
    if not file_.startswith(MAGIC_7Z):
        raise EhtaError('the second EHTA field is not a 7z archive')
    return file_


def _safe_name(name):
    name = name.replace('\\', '/')
    parts = name.split('/')
    if name.startswith('/') or ':' in parts[0] or any(p in ('', '.', '..') for p in parts):
        raise EhtaError('unsafe EHTA member name: %r' % name)
    if not name.lower().endswith('.lua'):
        raise EhtaError('EHTA member is not a .lua: %r' % name)
    return name


def _extract_7z(arch, archive_password, name_list):
    try:
        import py7zr
        import py7zr.compressor as compressors
        import py7zr.io as py7zr_io
    except ImportError:
        raise EhtaError('py7zr is not installed: the EHTA 7z needs it')
    expected_names = [_safe_name(n) for n in name_list]
    if len(set(n.casefold() for n in expected_names)) != len(expected_names):
        raise EhtaError('the EHTA index repeats a member name (or only its case)')

    class _Memory7z(py7zr_io.WriterFactory):
        def __init__(self, groups_7z):
            self.products_7z = {}
            self.groups_7z = groups_7z
            self.previous = None

        def create(self, filename):
            group_7z = self.groups_7z.get(filename.replace('\\', '/').lstrip('/')) if self.groups_7z else None
            if group_7z is not None and group_7z is not self.previous:
                if self.previous is not None:
                    self.previous.decompressor = None
                self.previous = group_7z
            m = _Member7z()
            self.products_7z[filename] = m
            return m

    class _Member7z(py7zr_io.Py7zIO):
        def __init__(self):
            self.buf = io.BytesIO()

        def write(self, s):
            return self.buf.write(s)

        def read(self, size=None):
            return self.buf.read(size)

        def seek(self, offset, whence=0):
            return self.buf.seek(offset, whence)

        def flush(self):
            return None

        def size(self):
            return self.buf.getbuffer().nbytes

    original = compressors.calculate_key
    keys = {}

    def _key_once(password, cycles, salt, digest):
        k = (bytes(password), int(cycles), bytes(salt), str(digest))
        if k not in keys:
            keys[k] = original(password, cycles, salt, digest)
        return keys[k]

    compressors.calculate_key = _key_once
    memory_hacks = None
    try:
        with py7zr.SevenZipFile(io.BytesIO(arch), 'r', password=archive_password) as z:
            inside = [n.replace('\\', '/') for n in z.getnames()]
            if len(inside) != len(expected_names) or set(inside) != set(expected_names):
                raise EhtaError('the 7z listing does not match the index (%d member(s) against %d)'
                                % (len(inside), len(expected_names)))
            for n in inside:
                _safe_name(n)
            for fi in z.files:
                if fi.is_symlink or fi.is_junction or fi.is_directory or fi.is_socket:
                    raise EhtaError('the 7z member %r is not a plain file' % fi.filename)
            memory_hacks = _Memory7z(
                {fi.filename.replace('\\', '/').lstrip('/'): getattr(fi, _GROUP_7Z) for fi in z.files}
                if z.password_protected
                else None
            )
            z.extractall(factory=memory_hacks)
    except EhtaError:
        raise
    except Exception as e:
        raise EhtaError('the 7z does not open (wrong password or changed bytes): %s' % e)
    finally:
        compressors.calculate_key = original
    by_name = {}
    for k, m in memory_hacks.products_7z.items():
        by_name[k.replace('\\', '/').lstrip('/')] = m
    out = {}
    for n in expected_names:
        m = by_name.pop(n, None)
        if m is None:
            raise EhtaError('the 7z did not write %r' % n)
        out[n] = m.buf.getvalue()
    return out


AAD_PREFIX = b'WHLC-RSA-PRIVATE-AES-V1'
RSA_MAGIC = b'RSA2\x00\x0c\x00\x00'
RECORD_SIZE = 1242
_EXECUTABLE = 0x20000000
_WRITABLE = 0x80000000
_NO_PROFILE = {}


def _sections(pe):
    if len(pe) < 0x40 or pe[:2] != b'MZ':
        raise EhtaError('the engine is not a PE file')
    off = struct.unpack_from('<I', pe, 0x3C)[0]
    if pe[off:off + 4] != b'PE\0\0':
        raise EhtaError('the engine has no PE header')
    nsec = struct.unpack_from('<H', pe, off + 6)[0]
    opt = struct.unpack_from('<H', pe, off + 20)[0]
    magic = struct.unpack_from('<H', pe, off + 24)[0]
    if magic == 0x20B:
        base = struct.unpack_from('<Q', pe, off + 24 + 24)[0]
    elif magic == 0x10B:
        base = struct.unpack_from('<I', pe, off + 24 + 28)[0]
    else:
        raise EhtaError('the engine is a PE with an unknown magic 0x%x' % magic)
    out = []
    for i in range(nsec):
        fname, vsize, rva, rawsize, raw = struct.unpack_from('<8sIIII', pe, off + 24 + opt + 40 * i)
        chars = struct.unpack_from('<I', pe, off + 24 + opt + 40 * i + 36)[0]
        out.append({'fname': fname.rstrip(b'\x00').decode('latin-1'), 'va_reg': base + rva,
                    'sz': min(vsize or rawsize, rawsize), 'raw': raw, 'chars': chars})
    return base, out


def _offset_of(sections, va_reg):
    for s in sections:
        if s['va_reg'] <= va_reg < s['va_reg'] + s['sz']:
            return s['raw'] + va_reg - s['va_reg']
    return None


def _va_of(sections, off):
    for s in sections:
        if s['raw'] <= off < s['raw'] + s['sz']:
            return s['va_reg'] + off - s['raw']
    return None


def _route_data(sections, va_reg):
    for s in sections:
        if s['va_reg'] <= va_reg < s['va_reg'] + s['sz']:
            return not (s['chars'] & _EXECUTABLE)
    return False


def _bytes_at(pe, sections, va_reg, n):
    begin = _offset_of(sections, va_reg)
    if begin is None or _offset_of(sections, va_reg + n - 1) != begin + n - 1:
        raise EhtaError('the engine address 0x%x+%d is not file-backed' % (va_reg, n))
    return pe[begin:begin + n]


def _at_va(pe, base, sections, va_reg, n):
    return _bytes_at(pe, sections, va_reg, n)


def _unmix_key(src):
    if len(src) < 62:
        raise EhtaError('the engine key share is short (%d)' % len(src))
    out = bytearray()
    previous = 0
    for i in range(32):
        j = i % 30
        k = src[j]
        c = src[30 + i]
        if (j * k) & 1:
            v = (-((((c - previous) & 0xFF) ^ k))) & 0xFF
        else:
            v = (~((((c + previous) & 0xFF) ^ k))) & 0xFF
        v ^= k
        out.append(v)
        previous = v
    return bytes(out)


def _record_at(pe, sections, va_reg):
    o = _offset_of(sections, va_reg)
    if o is None or o + RECORD_SIZE > len(pe) or _offset_of(sections, va_reg + RECORD_SIZE - 1) != o + RECORD_SIZE - 1:
        return None
    if pe[o:o + 3] != b'\x01\x00\x01':
        return None
    module = int.from_bytes(pe[o + 3:o + 387], 'big')
    if not (module & 1) or module.bit_length() != 3072:
        return None
    return {
        'va_reg': va_reg,
        'e': va_reg,
        'n': va_reg + 3,
        'blob': va_reg + 387,
        'nonce': va_reg + 1182,
        'tag': va_reg + 1194,
        'static_part': va_reg + 1210,
        'module': module,
    }


def _record_by_literal(pe, sections):
    literais = []
    for s in sections:
        if (s['chars'] & _EXECUTABLE) or not s['sz']:
            continue
        i = pe.find(AAD_PREFIX, s['raw'], s['raw'] + s['sz'])
        while i >= 0:
            literais.append(_va_of(sections, i))
            i = pe.find(AAD_PREFIX, i + 1, s['raw'] + s['sz'])
    for s in sections:
        if not (s['chars'] & _EXECUTABLE) or not s['sz']:
            continue
        body_text = pe[s['raw']:s['raw'] + s['sz']]
        for vp in literais:
            tgt = struct.pack('<I', vp)
            i = body_text.find(tgt)
            while i >= 0:
                begin, end_pos = max(0, i - 0x180), min(len(body_text), i + 0x180)
                window = set()
                for p in range(begin, end_pos - 3):
                    v = struct.unpack_from('<I', body_text, p)[0]
                    if _route_data(sections, v):
                        window.add(v)
                for a in sorted(window):
                    for x in (a, a - 3):
                        rec = _record_at(pe, sections, x)
                        if rec:
                            return rec, {'found_by': 'the AAD literal and the pointers the routine around it '
                                                    'loads', 'literal_va': vp,
                                         'xref_va': s['va_reg'] + i, 'pointers': len(window)}
                i = body_text.find(tgt, i + 1)
    return None, None


def _referenced(pe, sections):
    import numpy as np
    data_bytes = [s for s in sections if not (s['chars'] & _EXECUTABLE) and s['sz']]
    refs = set()
    for s in sections:
        if not (s['chars'] & _EXECUTABLE) or not s['sz']:
            continue
        a = np.frombuffer(pe[s['raw']:s['raw'] + s['sz']], dtype=np.uint8)
        if len(a) < 4:
            continue
        w = np.lib.stride_tricks.sliding_window_view(a, 4).astype(np.uint32)
        v = w[:, 0] | (w[:, 1] << 8) | (w[:, 2] << 16) | (w[:, 3] << 24)
        for d in data_bytes:
            m = (v >= d['va_reg']) & (v < d['va_reg'] + d['sz'])
            refs.update(int(x) for x in v[m])
    return refs


def _structural_record(pe, sections, referenced):
    out = []
    for s in sections:
        if (s['chars'] & _EXECUTABLE) or not s['sz']:
            continue
        i = pe.find(b'\x01\x00\x01', s['raw'], s['raw'] + s['sz'])
        while i >= 0:
            va_reg = _va_of(sections, i)
            rec = _record_at(pe, sections, va_reg) if va_reg is not None else None
            if rec and (rec['va_reg'] in referenced or rec['n'] in referenced):
                out.append(rec)
            i = pe.find(b'\x01\x00\x01', i + 1, s['raw'] + s['sz'])
    return out


def _decode_many(data_bytes, n):
    import numpy as np
    a = np.frombuffer(data_bytes, dtype=np.uint8).astype(np.int32)
    previous = np.zeros(n, dtype=np.int32)
    out = np.empty((n, 32), dtype=np.uint8)
    for i in range(32):
        j = i % 30
        k = a[j:j + n]
        c = a[30 + i:30 + i + n]
        odd = ((j * k) & 1).astype(bool)
        sum_expr = np.where(odd, (c - previous) & 0xFF, (c + previous) & 0xFF)
        v = np.where(odd, (-(sum_expr ^ k)) & 0xFF, (~(sum_expr ^ k)) & 0xFF) ^ k
        out[:, i] = v
        previous = v
    return out


def _blob_valid(blob, e, n):
    if len(blob) < 24:
        return False
    magic, bits, elen, nlen, plen, qlen = struct.unpack_from('<6I', blob)
    if magic != 0x32415352 or bits != 3072 or len(blob) != 24 + elen + nlen + plen + qlen:
        return False
    off, vals = 24, []
    for size in (elen, nlen, plen, qlen):
        vals.append(int.from_bytes(blob[off:off + size], 'big'))
        off += size
    exp, mod, p, q = vals
    if exp != int.from_bytes(e, 'big') or mod.bit_length() > 8 * len(n) or mod.to_bytes(len(n), 'big') != n:
        return False
    return p * q == mod


def _find_share(pe, sections, rec):
    from Crypto.Cipher import AES
    import numpy as np
    static_part = np.frombuffer(_bytes_at(pe, sections, rec['static_part'], 32), dtype=np.uint8)
    blob = _bytes_at(pe, sections, rec['blob'], 795)
    nonce = _bytes_at(pe, sections, rec['nonce'], 12)
    tag = _bytes_at(pe, sections, rec['tag'], 16)
    e = _bytes_at(pe, sections, rec['e'], 3)
    n = _bytes_at(pe, sections, rec['n'], 384)
    aad = AAD_PREFIX + struct.pack('<I', 2) + e + n
    counter_key = nonce + b'\x00\x00\x00\x02'
    order = [s for s in sections if not (s['chars'] & _EXECUTABLE) and s['sz'] and (s['chars'] & _WRITABLE)]
    order += [s for s in sections if not (s['chars'] & _EXECUTABLE) and s['sz'] and not (s['chars'] & _WRITABLE)]
    attempts = 0
    for s in order:
        data_bytes = pe[s['raw']:s['raw'] + s['sz']]
        total = len(data_bytes) - 61
        begin = 0
        while begin < total:
            n_windows = min(total - begin, 1 << 20)
            keys = _decode_many(data_bytes[begin:begin + n_windows + 61], n_windows)
            keys ^= static_part
            raw_data = keys.tobytes()
            for i in range(n_windows):
                attempts += 1
                hash_key = raw_data[32 * i:32 * i + 32]
                script_flow = AES.new(hash_key, AES.MODE_ECB).encrypt(counter_key)
                if bytes(a ^ b for a, b in zip(blob[:8], script_flow[:8])) != RSA_MAGIC:
                    continue
                c = AES.new(hash_key, AES.MODE_GCM, nonce=nonce)
                c.update(aad)
                try:
                    plain = c.decrypt_and_verify(blob, tag)
                except ValueError:
                    continue
                if _blob_valid(plain, e, n):
                    return s['va_reg'] + begin + i, s['fname'], attempts, plain
            begin += n_windows
    return None, None, attempts, None


def engine_profile(engine, resource=None):
    t0 = time.time()
    if len(engine) < 0x1000 or engine[:2] != b'MZ':
        raise EhtaError('the engine is not a PE file')
    base, sections = _sections(engine)
    rec, how = _record_by_literal(engine, sections)
    va_reg = secao = None
    attempts = 0
    plain = None
    if rec is not None:
        va_reg, secao, attempts, plain = _find_share(engine, sections, rec)
    if rec is None or va_reg is None:
        referenced = _referenced(engine, sections)
        cands = _structural_record(engine, sections, referenced)
        if not cands:
            raise EhtaError('no WHLC v3 private-key record in the engine (%d data address(es) pointed at by the '
                            'code)' % len(referenced))
        rec = None
        for c in cands:
            va_reg, secao, t, p = _find_share(engine, sections, c)
            attempts += t
            if va_reg is not None:
                rec, plain = c, p
                how = {'found_by': 'the %d record-shaped candidate(s) the code points at, whose key share '
                                   'authenticates' % len(cands)}
                break
        if rec is None:
            raise EhtaError('%d record-shaped candidate(s) in the engine, no key share authenticates any'
                            % len(cands))
    editor_profile = {
        'fname': 'jass_engine.dll (the platform plugin resource%s)' % ('' if resource is None else ' %d' % resource),
        'share': va_reg,
        'share_n': 62,
        'static_part': rec['static_part'],
        'static_n': 32,
        'aad_a': (rec['e'], 3),
        'aad_b': (rec['n'], 384),
        'nonce': rec['nonce'],
        'nonce_n': 12,
        'blob': rec['blob'],
        'blob_n': 795,
        'tag': rec['tag'],
        'tag_n': 16,
    }
    if plain is None:
        plain = b''
    receipt = {'derived': True, 'profile': editor_profile, 'found_by': how.get('found_by'),
               'record_va': rec['va_reg'], 'share_va': va_reg, 'share_section': secao, 'keys_tried': attempts,
               'prefix_va': how.get('prefix_va'), 'aad_literal_va': how.get('literal_va'),
               'aad_xref_va': how.get('xref_va'), 'private_blob_size': len(plain),
               'private_blob_sha256': hashlib.sha256(plain).hexdigest(), 'rsa_bits': 3072,
               'engine_sha256': hashlib.sha256(engine).hexdigest(), 'seconds': round(time.time() - t0, 1)}
    return editor_profile, receipt


_NATIVE_KEYS = {}


def private_key(engine, sha=None, editor_profile=None):
    sha = sha or hashlib.sha256(engine).hexdigest()
    if sha in _NATIVE_KEYS:
        return _NATIVE_KEYS[sha]
    origin = None
    if editor_profile is None:
        if sha in _NO_PROFILE:
            raise EhtaError('the Lua engine of this map is not one this reads (sha256 %s); the profile search '
                            'failed: %s' % (sha[:16], _NO_PROFILE[sha]))
        editor_profile = ENGINES.get(sha)
        if editor_profile is not None:
            origin = {'derived': False, 'found_by': 'the hand profile for this build (MOTORES)'}
        else:
            try:
                editor_profile, origin = engine_profile(engine)
            except EhtaError as e:
                _NO_PROFILE[sha] = str(e)
                raise EhtaError('the Lua engine of this map is not one this reads (sha256 %s); the profile search '
                                'failed: %s' % (sha[:16], e))
    base, sections = _sections(engine)
    share = _unmix_key(_at_va(engine, base, sections, editor_profile['share'], editor_profile['share_n']))
    static_part = _at_va(engine, base, sections, editor_profile['static_part'], editor_profile['static_n'])
    hash_key = bytes(a ^ b for a, b in zip(share, static_part))
    aad = (AAD_PREFIX + struct.pack('<I', 2) +
           _at_va(engine, base, sections, editor_profile['aad_a'][0], editor_profile['aad_a'][1]) +
           _at_va(engine, base, sections, editor_profile['aad_b'][0], editor_profile['aad_b'][1]))
    try:
        from Crypto.Cipher import AES
    except ImportError:
        raise EhtaError('pycryptodome is not installed: the EHTA RSA key needs it')
    c = AES.new(
        hash_key, AES.MODE_GCM, nonce=_at_va(engine, base, sections, editor_profile['nonce'], editor_profile['nonce_n'])
    )
    c.update(aad)
    try:
        blob = c.decrypt_and_verify(_at_va(engine, base, sections, editor_profile['blob'], editor_profile['blob_n']),
                                    _at_va(engine, base, sections, editor_profile['tag'], editor_profile['tag_n']))
    except ValueError as e:
        raise EhtaError('the engine private-key blob does not authenticate: %s' % e)
    if len(blob) < 24:
        raise EhtaError('the engine private-key blob is short')
    magic, bits, elen, nlen, plen, qlen = struct.unpack_from('<6I', blob)
    if magic != 0x32415352 or bits != 3072 or len(blob) != 24 + elen + nlen + plen + qlen:
        raise EhtaError('the engine private-key blob is not the expected RSA-3072 one')
    off, vals = 24, []
    for size in (elen, nlen, plen, qlen):
        vals.append(int.from_bytes(blob[off:off + size], 'big'))
        off += size
    e, n, p, q = vals
    if p * q != n:
        raise EhtaError('the engine private-key factors do not match the modulus')
    from Crypto.PublicKey import RSA
    try:
        rsa = RSA.construct((n, e, pow(e, -1, math.lcm(p - 1, q - 1)), p, q))
    except ValueError as ex:
        raise EhtaError('the engine private key does not build: %s' % ex)
    rec = {'sha256': sha, 'private_blob_authenticated': True, 'private_blob_size': len(blob),
           'private_blob_sha256': hashlib.sha256(blob).hexdigest(), 'rsa_bits': rsa.size_in_bits(),
           'rsa_exponent': e, 'rsa_factors_match': True}
    if origin is not None:
        rec['profile'] = origin
    _NATIVE_KEYS[sha] = (rsa, rec)
    return rsa, rec


def whlc(data, rsa, max_output=64 << 20):
    if len(data) < 496 or data[:8] != MAGIC_WHLC:
        raise EhtaError('not a WHLC v3 packet')
    version, header_size, flags, size1, size2, algorithm, wrapped = struct.unpack_from('<HH5I', data, 8)
    if (version, header_size, flags, algorithm, wrapped) != (3, 496, 3, 2, 384):
        raise EhtaError('unsupported WHLC header (%d/%d/%d/%d/%d)'
                        % (version, header_size, flags, algorithm, wrapped))
    if size1 != size2 or size1 != len(data) - 496 or not 0 < size1 <= max_output:
        raise EhtaError('WHLC lengths out of bounds')
    if any(data[44:64]) or any(data[448:480]):
        raise EhtaError('WHLC reserved fields are not zero')
    try:
        from Crypto.Cipher import AES, PKCS1_OAEP
        from Crypto.Hash import SHA256
    except ImportError:
        raise EhtaError('pycryptodome is not installed: WHLC needs it')
    try:
        dek = PKCS1_OAEP.new(rsa, hashAlgo=SHA256, label=b'WHLC-DEK-V3').decrypt(data[64:448])
    except ValueError as e:
        raise EhtaError('the WHLC data key does not open: %s' % e)
    if len(dek) != 32:
        raise EhtaError('the WHLC data key is not 32 bytes')
    c = AES.new(dek, AES.MODE_GCM, nonce=data[32:44])
    c.update(data[:480])
    try:
        plain = c.decrypt_and_verify(data[496:], data[480:496])
    except ValueError:
        raise EhtaError('the WHLC packet does not authenticate (wrong key or changed bytes)')
    if not plain.startswith(b'\x1bLua'):
        raise EhtaError('the authenticated WHLC content is not Lua 5.3 bytecode')
    return plain, {'authenticated': True, 'sha256': hashlib.sha256(plain).hexdigest(), 'bytes': len(plain)}


def _unscramble_loaded(bytecode, check_back=True):
    from doctor.script import lua_bytecode
    main, whole = lua_bytecode.load(bytecode)
    if not whole:
        raise EhtaError('the Lua chunk has bytes after its main function')
    out = bytearray(bytecode)
    goes_back = bytearray(bytecode) if check_back else None
    n = 0
    for g in lua_bytecode.walk(main):
        new_ones = []
        for pc, word in enumerate(g['code']):
            enc = word & 0x3F
            std = OPCODES.get(enc)
            if std is None:
                raise EhtaError('opcode %d is not in the engine table (%s, instruction %d)'
                                % (enc, g.get('source') or 'chunk', pc))
            w = (word & ~0x3F) | std
            struct.pack_into('<I', out, g['code_offset'] + 4 * pc, w)
            if check_back:
                back_again = INVERSE.get(std)
                if back_again is None:
                    raise EhtaError('standard opcode %d is not in the engine table' % std)
                struct.pack_into('<I', goes_back, g['code_offset'] + 4 * pc, (w & ~0x3F) | back_again)
            new_ones.append(w)
            n += 1
        g['code'] = new_ones
    out = bytes(out)
    if check_back and goes_back != bytecode:
        raise EhtaError('the opcode round-trip does not give the original chunk')
    return out, n, main


def _decompile_loaded(main, fname):
    from doctor.script import lua53_decompile
    from doctor.script import lua53_translate
    if lua53_translate.opcode_table(main) == 'kk_ydwe':
        lua53_translate.renumber(main, lua53_translate.KK_YDWE_OPCODES)
    return lua53_decompile.decompile_proto(main, fname)


def _engines(engine):
    if engine is None:
        return []
    if isinstance(engine, (bytes, bytearray)):
        return [{'bytes': bytes(engine), 'resource': None}]
    out = []
    for m in engine:
        out.append(dict(m) if isinstance(m, dict) else {'bytes': m, 'resource': None})
    return out


def _engine_key(engines):
    err = None
    for m in engines:
        try:
            rsa, rec = private_key(m['bytes'])
            rec = dict(rec)
            rec['resource'] = m.get('resource')
            return rsa, rec
        except EhtaError as e:
            err = e
    raise EhtaError(str(err) if err is not None else 'the map carries no engine to read the WHLC packets with')


def _is_source(raw_data):
    if not raw_data or raw_data[:1] == b'\x1b':
        return False
    try:
        body_text = raw_data.decode('utf-8-sig' if raw_data.startswith(b'\xef\xbb\xbf') else 'utf-8')
    except UnicodeDecodeError:
        return False
    return all(c in '\t\r\n' or ord(c) >= 0x20 for c in body_text[:2048])


def _source_text(raw_data):
    return raw_data.decode('utf-8-sig' if raw_data.startswith(b'\xef\xbb\xbf') else 'utf-8')


def _verify_source(fname, body_text, m, res):
    from doctor.script import lua53_decompile
    from doctor.script import lua_bytecode
    code, err = lua53_decompile.compile_text(body_text.encode('utf-8', 'surrogateescape'))
    m['compiled_ok'] = bool(code)
    if code is None:
        m['reason'] = err
        return
    main, _integer_of = lua_bytecode.load(code)
    ninst = n_functions = 0
    for g in lua_bytecode.walk(main):
        ninst += len(g['code'])
        n_functions += 1
    text2, st = lua53_decompile.decompile(code, fname)
    v = lua53_decompile.verify(code, text2)
    m.update(instructions=ninst, functions=n_functions, same_count=v['same'], reason=v['error'])
    res['instructions'] += ninst
    res['functions'] += n_functions
    res['structured_count'] += st['structured']
    res['listed_parts'] += st['failed']
    if res['same_count'] is None:
        res['same_count'] = 0
        res['compiled_count'] = 0
    res['same_count'] += v['same']
    res['compiled_count'] += 1 if v['compiled'] else 0


def opens(data, engine, do_decompile=True, do_verify=False, progress=None, log=None):
    from doctor.script import lua53_decompile
    p = progress or (lambda *_a, **_k: None)
    log = log or (lambda *_a, **_k: None)
    idx = index_(data)
    name_list = idx['file_list']
    file_ = seven_z(data, idx)
    log('EHTA: %d module(s), 7z %d bytes' % (len(name_list), len(file_)))
    members = _extract_7z(file_, idx['data2'], name_list)
    log('EHTA: 7z opened, %d member(s)' % len(members))
    engines = _engines(engine)
    rsa = None
    res = {'index': idx, 'lua_modules': {}, 'instructions': 0, 'functions': 0, 'structured_count': 0, 'listed_parts': 0,
           'same_count': None, 'compiled_count': None, 'sources': 0, 'engine': None,
           '7z': {'sha256': hashlib.sha256(file_).hexdigest(), 'members': len(members)}, 'error_list': []}
    for k, fname in enumerate(name_list, 1):
        try:
            raw_data = members.pop(_safe_name(fname))
            if raw_data[:len(MAGIC_WHLC)] == MAGIC_WHLC:
                if rsa is None:
                    rsa, engine_receipt = _engine_key(engines)
                    res['engine'] = engine_receipt
                raw_bytes, proof = whlc(raw_data, rsa)
                normal, ninst, read_value = _unscramble_loaded(raw_bytes)
                del raw_bytes
                m = {'bytecode': normal, 'sha256': hashlib.sha256(normal).hexdigest(), 'instructions': ninst,
                     'whlc': proof['sha256']}
                if do_decompile:
                    body_text, st = _decompile_loaded(read_value, fname)
                    m.update(body_text=body_text, functions=st['functions'], structured_count=st['structured'],
                             listed_parts=st['failed'])
                    res['functions'] += st['functions']
                    res['structured_count'] += st['structured']
                    res['listed_parts'] += st['failed']
                    if do_verify:
                        v = lua53_decompile.verify(normal, body_text)
                        m.update(compiled_ok=bool(v['compiled']), same_count=v['same'], reason=v['error'])
                        if res['same_count'] is None:
                            res['same_count'] = 0
                            res['compiled_count'] = 0
                        res['same_count'] += v['same']
                        res['compiled_count'] += 1 if v['compiled'] else 0
                res['lua_modules'][fname] = m
                res['instructions'] += ninst
            elif _is_source(raw_data):
                body_text = _source_text(raw_data)
                m = {
                    'body_text': body_text,
                    'sha256': hashlib.sha256(body_text.encode('utf-8', 'surrogateescape')).hexdigest(),
                    'bytes': len(raw_data),
                    'source': True,
                }
                if do_verify:
                    _verify_source(fname, body_text, m, res)
                res['lua_modules'][fname] = m
                res['sources'] += 1
            else:
                raise EhtaError('the EHTA member is neither a WHLC v3 packet nor Lua source')
        except Exception as e:
            res['error_list'].append({'fname': fname, 'err': '%s: %s' % (type(e).__name__, e)})
        if k % 25 == 0 or k == len(name_list):
            p('lua: %d/%d' % (k, len(name_list)))
    return res


def _find(d, lay, progress=None, minimum=MIN_BLOCK):
    from doctor.mpq import kk_came
    p = progress or (lambda *_a, **_k: None)
    recs = list(kk_came.record_count(d, lay))
    large_blocks = sorted((r for r in recs if r[2] >= minimum), key=lambda r: -r[2])
    ch = kk_came.hash_key(d, lay, p)
    block_entry = plugin = None
    for a, b, size, pos in large_blocks:
        plain = kk_came.read_record(d, a, b, size, pos, ch['key'])
        if plain is None:
            continue
        if block_entry is None and plain[:4] == SIGNATURE:
            block_entry = (plain, a, b, size)
        elif plugin is None and plain[:2] == b'MZ':
            plugin = (plain, a, b, size)
        if block_entry and plugin:
            break
    if block_entry is None:
        return None, plugin, None
    try:
        idx = index_(block_entry[0])
    except EhtaError:
        return None, plugin, None
    info = {'hashes': '%08X_%08X' % (block_entry[1], block_entry[2]), 'byte_size': len(block_entry[0]),
            'is_compressed': block_entry[3], 'lua_modules': len(idx['file_list']),
            'plugin': ('%08X_%08X' % (plugin[1], plugin[2])) if plugin else None,
            'plugin_tamanho': len(plugin[0]) if plugin else None, 'hash_key': ch.get('origin')}
    return block_entry, plugin, info


def probe_scan(d, progress=None, minimum=MIN_BLOCK):
    from doctor.mpq import kk_came
    try:
        if not kk_came.is_came(d) or kk_came.kept_container(d):
            return None
        lay = kk_came.layout(d)
        if lay is None:
            return None
        _b, plugin, info = _find(d, lay, progress, minimum)
        if info and plugin:
            try:
                engines = plugin_engines(plugin[0])
                chosen = next((m for m in engines if m['sha256'] in ENGINES), engines[0] if engines else None)
                if chosen:
                    info['engine'] = chosen['sha256']
                    info['known_engine'] = chosen['sha256'] in ENGINES
                    info['motor_resource'] = chosen['resource']
                    info['engines'] = [{'resource': m['resource'], 'sha256': m['sha256'], 'byte_size': m['byte_size'],
                                        'known': m['sha256'] in ENGINES} for m in engines]
            except EhtaError:
                pass
        return info
    except Exception:
        return None


def plugin_engines(plugin):
    try:
        import pefile
    except ImportError:
        raise EhtaError('pefile is not installed: the EHTA engine needs it')
    try:
        pe = pefile.PE(data=plugin, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']])
    except Exception as e:
        raise EhtaError('the plugin PE does not read: %s' % e)
    found = []
    try:
        def walk(entries, path):
            for e in entries:
                if hasattr(e, 'directory'):
                    walk(e.directory.entries, path + [e.id if e.name is None else str(e.name)])
                else:
                    dd = e.data.struct
                    off = pe.get_offset_from_rva(dd.OffsetToData)
                    body = plugin[off:off + dd.Size]
                    if len(body) >= 2 and body[:2] == b'MZ':
                        resource = next((x for x in path if isinstance(x, int) and x != 2052), None)
                        found.append({'resource': resource, 'bytes': body, 'byte_size': len(body),
                                      'sha256': hashlib.sha256(body).hexdigest()})
        walk(pe.DIRECTORY_ENTRY_RESOURCE.entries, [])
    except Exception as e:
        raise EhtaError('the plugin resources do not read: %s' % e)
    found.sort(key=lambda m: -m['byte_size'])
    return found


def is_map(file_path):
    import mmap
    from doctor.mpq import kk_came
    try:
        f = open(file_path, 'rb')
    except OSError:
        return False
    try:
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            if not kk_came.is_came(d) or kk_came.kept_container(d):
                return False
            lay = kk_came.layout(d)
            if lay is None:
                return False
            return probe_scan(d, minimum=MIN_BLOCK) is not None
        finally:
            d.close()
    except (OSError, ValueError, EhtaError):
        return False
    finally:
        f.close()


def map_own(file_path, do_decompile=True, do_verify=False, progress=None, log=None, minimum=MIN_BLOCK):
    import mmap
    from doctor.mpq import kk_came
    f = open(file_path, 'rb')
    try:
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            lay = kk_came.layout(d)
            if lay is None:
                raise NoEhta('not a CAME container')
            block_entry, plugin, info = _find(d, lay, progress, minimum)
            if block_entry is None:
                raise NoEhta('no EHTA block in this container')
            engines = plugin_engines(plugin[0]) if plugin is not None else []
            del plugin
        finally:
            d.close()
    finally:
        f.close()
    res = opens(block_entry[0], engines, do_decompile=do_decompile, do_verify=do_verify, progress=progress, log=log)
    del block_entry, engines
    res['origin'] = info
    return res


def _writes(file_path, data_bytes):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    method = 'wb' if isinstance(data_bytes, bytes) else 'w'
    with open(file_path, method, **({} if method == 'wb' else {'encoding': 'utf-8', 'newline': '\n'})) as fh:
        fh.write(data_bytes)


def source(file_path, folder, do_verify=False, progress=None, log=print):
    r = map_own(file_path, do_decompile=True, do_verify=do_verify, progress=progress, log=log)
    s = {
        'map': file_path,
        'out': folder,
        'written': [],
        'modules': len(r['lua_modules']),
        'sources': r.get('sources', 0),
        'functions': r['functions'],
        'structured': r['structured_count'],
        'listing': r['listed_parts'],
        'instructions': r['instructions'],
        'identical': r['same_count'],
        'compiled': r['compiled_count'],
        'errors': r['error_list'],
    }
    base = os.path.join(folder, 'ehta')
    idx = {'index': r['index'], 'engine': r['engine'], 'archive': r['7z'],
           'modules': len(r['lua_modules']), 'sources': r.get('sources', 0), 'instructions': r['instructions'],
           'functions': r['functions'], 'structured': r['structured_count'], 'listing': r['listed_parts']}
    p = os.path.join(base, 'index.json')
    _writes(p, json.dumps(idx, ensure_ascii=False, indent=2))
    s['written'].append(os.path.relpath(p, folder))
    receipts = []
    for k, (fname, m) in enumerate(r['lua_modules'].items(), 1):
        details = _safe_name(fname)
        if m.get('source'):
            p = os.path.join(base, 'lua', details)
            _writes(p, m['body_text'])
            s['written'].append(os.path.relpath(p, folder))
            rec = {'name': fname, 'sha256': m['sha256'], 'source': True, 'bytes': m.get('bytes')}
            if 'compiled_ok' in m:
                rec.update(compiled=m['compiled_ok'], same=m['same_count'], verify_error=m.get('reason'))
            receipts.append(rec)
        else:
            b = os.path.join(base, 'bytecode', details[:-4] + '.luac')
            _writes(b, m['bytecode'])
            s['written'].append(os.path.relpath(b, folder))
            if 'body_text' in m:
                p = os.path.join(base, 'lua', details)
                source_header = (
                    '-- %s: decompiled from the Lua 5.3 bytecode of the EHTA package of the KK platform map\n'
                    '-- (the engine opcode numbering is restored; the operands are the standard ones)\n' % details
                )
                _writes(p, source_header + m['body_text'])
                s['written'].append(os.path.relpath(p, folder))
            rec = {
                'name': fname,
                'sha256': m['sha256'],
                'instructions': m['instructions'],
                'functions': m.get('functions'),
                'structured': m.get('structured_count'),
                'listing': m.get('listed_parts'),
            }
            if 'compiled_ok' in m:
                rec.update(compiled=m['compiled_ok'], same=m['same_count'], verify_error=m.get('reason'))
            receipts.append(rec)
        if progress and k % 50 == 0:
            progress('fonte: %d/%d' % (k, len(r['lua_modules'])))
    rec = {'modules': len(receipts), 'sources': r.get('sources', 0), 'instructions': r['instructions'],
           'functions': r['functions'], 'structured': r['structured_count'], 'listing': r['listed_parts'],
           'source_executed': False, 'engine': r['engine'], 'archive': r['7z'], 'records': receipts}
    if do_verify:
        rec.update(identical=r['same_count'], compiled=r['compiled_count'])
    p = os.path.join(base, 'receipt.json')
    _writes(p, json.dumps(rec, ensure_ascii=False, indent=2))
    s['written'].append(os.path.relpath(p, folder))
    p = os.path.join(folder, 'README.txt')
    _writes(p, readme(s))
    s['written'].append(os.path.relpath(p, folder))
    return s


def readme(s):
    L = ['The readable source of %s' % os.path.basename(s['map']), '']
    L.append('Where the game is:')
    L.append('  ehta/lua/     %d Lua module(s) from the EHTA package of the KK platform container, decompiled: '
             '%d functions, %d rebuilt as Lua, %d as an instruction listing'
             % (s['modules'], s['functions'], s['structured'], s['listing']))
    L.append('  ehta/bytecode/  the same modules as standard Lua 5.3 bytecode (the engine opcode numbering restored)')
    L.append('  ehta/index.json  the index of the package and the counts; ehta/receipt.json the per module proof')
    if s.get('sources'):
        L.append('  %d of the %d module(s) come as plain Lua source in the package (the older EHTA format): written '
                 'as they came, copies carry no ehta/bytecode/ for them' % (s['sources'], s['modules']))
    if s.get('identical') is not None:
        L.append('  compiled again by Lua 5.3: %d of %d functions give the same instructions and constants as the map '
                 '(%d of %d modules compile)' % (s['identical'], s['functions'], s['compiled'], s['modules']))
    if s.get('errors'):
        L.append('  %d module(s) did not open: %s' % (len(s['errors']), s['errors'][0]['err']))
    L.append('The engine is read as bytes and the Lua is only parsed and decompiled: no map code was run.')
    return '\n'.join(L) + '\n'

