# Decrypts war3map.bin, the map script as encrypted bytecode (the j2b protection).
import bz2
import hashlib
import re
import struct

from doctor.script import kkwe


MAGIC = b'2SAJ'
HEADER = 12
HEADER_3RAW = 16
DELTA = 0x9E3779B9
_HIDDEN_CALL = b'\x00\x00\x00\x24'
TABLE = bytes.fromhex(
    '8e142799fdaac708d5e63e1ff6bb55da75a04a6ae8bd97ffde9bbc9f818aa146'
    '6e0be363767a6c5d88d369cac347b92583aba23fa6417cbae5ac95017ecf09c1'
    'd96270718ddb05022487ef54c6d43730d01bcb7bb8e4d8ec49ceaddc13a994c4'
    '8f39ae0d1852dd0e78faf58558d2af6da4b2533b51a550befc2df411489816f1'
    '86df3d665e442e2f36076b178b294cb6e2895fe7cda721e14dc965edfeee9c23'
    '337db7049e9a2a40b3105bf382771c92204e1e572272068c672c73fb59c20abf'
    '795cf90c281a126874341942b1c084f838f0159d60f23a6fb490eb911d7f3561'
    '5a320356a3c52b93800f4b43f7a8e03c96d16426d745cc4fc8b0e9b500d631ea'
    '000080')
WORDS = struct.unpack('<256I', b''.join(TABLE[i:i + 4] for i in range(256)))
STEPS = ((0x1C, 0xD8), (0x18, 0xD4), (0x0C, 0xC8), (0x04, 0xB8))
MASK = 0xFFFFFFFF


class J2bError(ValueError):
    pass


MAGIC_PLAIN = b'SSAJ'


def is_j2b(data):
    return data[:4] in (MAGIC, MAGIC_PLAIN) and len(data) >= HEADER


def _rol(value, bits):
    return ((value << bits) | (value >> (32 - bits))) & MASK


def _step(state1, state2):
    index = []
    for i, (back, gain) in enumerate(STEPS):
        b = (state2 >> (8 * i)) & 0xFF
        index.append(b - back if b >= back else b + gain)
    mixed = _rol(WORDS[index[1]], 3) ^ _rol(WORDS[index[2]], 2) ^ WORDS[index[0]] ^ _rol(WORDS[index[3]], 1)
    return (state1 + mixed) & MASK, index[3] << 24 | index[2] << 16 | index[1] << 8 | index[0]


def keystream(seed1, seed2, count):
    keys = []
    for _ in range(count):
        seed1, seed2 = _step(seed1, seed2)
        keys.append((seed1 + seed2) & MASK)
    return keys


def _byte_indices(np, b, back, gain, count):
    sequence, seen = [], {}
    while b not in seen and len(sequence) < count:
        seen[b] = len(sequence)
        b = b - back if b >= back else b + gain
        sequence.append(b)
    if len(sequence) < count:
        start = seen[b]
        cycle = np.array(sequence[start:], dtype=np.uint32)
        lead = np.array(sequence[:start], dtype=np.uint32)
        sequence = np.concatenate([lead, np.tile(cycle, (count - start) // len(cycle) + 1)])
    return np.asarray(sequence[:count], dtype=np.uint32)


def _keys(seed1, seed2, count):
    try:
        import numpy as np
    except ImportError:
        return struct.pack('<%dI' % count, *keystream(seed1, seed2, count))
    words = np.array(WORDS, dtype=np.uint32)
    index = [_byte_indices(np, (seed2 >> (8 * i)) & 0xFF, STEPS[i][0], STEPS[i][1], count) for i in range(4)]
    value = [words[x] for x in index]

    def rol(a, bits):
        return (a << np.uint32(bits)) | (a >> np.uint32(32 - bits))

    mixed = rol(value[1], 3) ^ rol(value[2], 2) ^ value[0] ^ rol(value[3], 1)
    state1 = (np.cumsum(mixed, dtype=np.uint64) + np.uint64(seed1)).astype(np.uint32)
    state2 = (index[3] << np.uint32(24)) | (index[2] << np.uint32(16)) | (index[1] << np.uint32(8)) | index[0]
    return (state1 + state2).astype('<u4').tobytes()


def _xor(body, seed1, seed2):
    count = (len(body) + 3) // 4
    keys = _keys(seed1, seed2, count)
    padded = body + bytes(-len(body) % 4)
    return (int.from_bytes(padded, 'little') ^ int.from_bytes(keys, 'little')).to_bytes(len(padded),
                                                                                        'little')[:len(body)]


def is_3raw(data):
    return (data[:4] == MAGIC and len(data) >= HEADER_3RAW + 8 and (len(data) - HEADER_3RAW) % 4 == 0
            and struct.unpack_from('<I', data, 12)[0] == len(data) - HEADER_3RAW)


def _key_3raw(value):
    return struct.unpack('<4I', hashlib.md5(str(value).encode()).hexdigest()[:16].encode())


def _xxtea(v, k, decrypt):
    n = len(v)
    rounds = 6 + 52 // n
    keys = [[k[p ^ e] for p in range(4)] for e in range(4)]
    if decrypt:
        s = (rounds * DELTA) & MASK
        y = v[0]
        for _ in range(rounds):
            kp = keys[(s >> 2) & 3]
            for p in range(n - 1, 0, -1):
                z = v[p - 1]
                y = v[p] = (
                    v[p] - ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((s ^ y) + (kp[p & 3] ^ z)))
                ) & MASK
            z = v[n - 1]
            y = v[0] = (v[0] - ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((s ^ y) + (kp[0] ^ z)))) & MASK
            s = (s - DELTA) & MASK
    else:
        s = 0
        z = v[n - 1]
        for _ in range(rounds):
            s = (s + DELTA) & MASK
            kp = keys[(s >> 2) & 3]
            for p in range(n - 1):
                y = v[p + 1]
                z = v[p] = (
                    v[p] + ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((s ^ y) + (kp[p & 3] ^ z)))
                ) & MASK
            y = v[0]
            z = v[n - 1] = (v[n - 1] + ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4)))
                                        ^ ((s ^ y) + (kp[(n - 1) & 3] ^ z)))) & MASK
    return v


def _decrypt_3raw(data):
    value = struct.unpack_from('<Q', data, 4)[0]
    body = data[HEADER_3RAW:]
    words = _xxtea(list(struct.unpack('<%dI' % (len(body) // 4), body)), _key_3raw(value), True)
    size = words[-1]
    room = 4 * (len(words) - 1)
    if not room - 3 <= size <= room:
        raise J2bError('"2SAJ3raw": the XXTEA data does not end in its own length (another key?)')
    plain = struct.pack('<%dI' % (len(words) - 1), *words[:-1])[:size]
    if plain[:3] == b'BZh':
        try:
            dec = bz2.BZ2Decompressor()
            out = dec.decompress(plain, max_length=TETO_BZ2)
            if not dec.eof:
                raise J2bError('"2SAJ3raw": the bzip2 stream inflates past %d MB' % (TETO_BZ2 >> 20))
            plain = out
        except (OSError, ValueError) as e:
            raise J2bError('"2SAJ3raw": the bzip2 stream does not decompress (%s)' % e)
    return plain


TETO_BZ2 = 512 << 20

_HC1, _HC2, _HC3, _HM = 0xcc9e2d51, 0x1b873593, 0x3361d2af, 0xFFFFFFFF


def _hr(x, n):
    x &= _HM
    return ((x >> n) | (x << (32 - n))) & _HM


def _hu32(b, i):
    return b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)


def _hfim(h):
    h &= _HM
    h ^= h >> 16
    h = (h * 0x85ebca6b) & _HM
    h ^= h >> 13
    h = (h * 0xc2b2ae35) & _HM
    h ^= h >> 16
    return h & _HM


def hash_nome(b):
    n = len(b)
    if n > 24:
        eax = (_hu32(b, n - 4) * _HC1) & _HM
        edx = (n * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        eax ^= n
        eax = _hr(eax, 19)
        eax = (eax + 0xfaddaf14) & _HM
        ecx = (eax * 5) & _HM
        eax = (_hu32(b, n - 0x10) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        ecx ^= eax
        ecx = _hr(ecx, 19)
        ecx = (ecx + 0xfaddaf14) & _HM
        b_ = (ecx * 5) & _HM
        eax = (_hu32(b, n - 8) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        eax ^= edx
        eax = _hr(eax, 19)
        eax = (eax + 0xfaddaf14) & _HM
        ecx = (eax * 5) & _HM
        eax = (_hu32(b, n - 0xc) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        ecx ^= eax
        ecx = _hr(ecx, 19)
        ecx = (ecx + 0xfaddaf14) & _HM
        c_ = (ecx * 5) & _HM
        eax = (_hu32(b, n - 0x14) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        eax = (eax + edx) & _HM
        eax = _hr(eax, 19)
        eax = (eax * 5) & _HM
        eax = (eax + 0xe6546b64) & _HM
        d_ = eax
        p = 0x10
        for _ in range((n - 1) // 20):
            eax = (_hu32(b, p - 0x10) * _HC1) & _HM
            ecx = _hu32(b, p - 0xc)
            edi = _hu32(b, p)
            eax = _hr(eax, 17)
            esi = (eax * _HC2) & _HM
            eax = (d_ + ecx) & _HM
            eax = _hr(eax, 19)
            eax = (eax * _HC3) & _HM
            ebx = esi
            esi ^= b_
            esi = _hr(esi, 18)
            esi = (esi + 0xfaddaf14) & _HM
            ebx = (ebx - eax) & _HM
            eax = (_hu32(b, p - 4) * _HC1) & _HM
            b_ = ebx
            eax = _hr(eax, 17)
            edx = (eax * _HC2) & _HM
            eax = (esi * 5) & _HM
            edx = (edx + ecx) & _HM
            edx ^= eax
            edx = _hr(edx, 19)
            edx = (edx + 0xfaddaf14) & _HM
            edx = (edx + edi) & _HM
            ecx = (edx * 5) & _HM
            ecx = int.from_bytes(ecx.to_bytes(4, 'little'), 'big')
            eax = (_hu32(b, p - 8) * _HC1) & _HM
            p += 0x14
            eax = _hr(eax, 17)
            eax = (eax * _HC2) & _HM
            eax = (eax + c_) & _HM
            eax = _hr(eax, 18)
            c_ = ecx
            eax = (eax * 5) & _HM
            eax = (eax + 0xe6546b64) & _HM
            eax ^= edi
            eax = int.from_bytes(eax.to_bytes(4, 'little'), 'big')
            esi = (eax * 5) & _HM
            d_ = esi
        ecx = _hr(ecx, 11)
        eax = (ecx * _HC1) & _HM
        esi = _hr(esi, 11)
        eax = _hr(eax, 17)
        eax = (eax * _HC3) & _HM
        ebx = (ebx - eax) & _HM
        eax = (esi * _HC1) & _HM
        ebx = _hr(ebx, 19)
        eax = _hr(eax, 17)
        ecx = (ebx - 0x52250ec) & _HM
        ecx = (ecx * 5) & _HM
        ecx = _hr(ecx, 17)
        ecx = (ecx + eax) & _HM
        eax = (ecx * _HC1) & _HM
        eax = _hr(eax, 19)
        eax = (eax * 5) & _HM
        eax = (eax + 0xe6546b64) & _HM
        eax = _hr(eax, 17)
        return (eax * _HC1) & _HM
    if n > 12:
        edx = n >> 1
        eax = (_hu32(b, edx - 4) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        eax ^= n
        eax = _hr(eax, 19)
        eax = (eax + 0xfaddaf14) & _HM
        ecx = (eax * 5) & _HM
        eax = (_hu32(b, 4) * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        ecx ^= eax
        eax = (_hu32(b, n - 8) * _HC1) & _HM
        ecx = _hr(ecx, 19)
        eax = _hr(eax, 17)
        ecx = (ecx * 5) & _HM
        eax = (eax * _HC2) & _HM
        ecx = (ecx + 0xe6546b64) & _HM
        ecx ^= eax
        eax = (_hu32(b, edx) * _HC1) & _HM
        ecx = _hr(ecx, 19)
        eax = _hr(eax, 17)
        ecx = (ecx * 5) & _HM
        eax = (eax * _HC2) & _HM
        ecx = (ecx + 0xe6546b64) & _HM
        ecx ^= eax
        eax = (_hu32(b, 0) * _HC1) & _HM
        ecx = _hr(ecx, 19)
        eax = _hr(eax, 17)
        ecx = (ecx * 5) & _HM
        eax = (eax * _HC2) & _HM
        ecx = (ecx + 0xe6546b64) & _HM
        ecx ^= eax
        eax = (_hu32(b, n - 4) * _HC1) & _HM
        ecx = _hr(ecx, 19)
        eax = _hr(eax, 17)
        ecx = (ecx * 5) & _HM
        eax = (eax * _HC2) & _HM
        ecx = (ecx + 0xe6546b64) & _HM
        ecx ^= eax
        ecx = _hr(ecx, 19)
        ecx = (ecx * 5) & _HM
        ecx = (ecx + 0xe6546b64) & _HM
        return _hfim(ecx)
    if n > 4:
        d = (n * 5) & _HM
        eax = (_hu32(b, 0) + n) & _HM
        eax = (eax * _HC1) & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        eax ^= d
        eax = _hr(eax, 19)
        eax = (eax + 0xfaddaf14) & _HM
        ecx = (eax * 5) & _HM
        eax = ((_hu32(b, n - 4) + d) & _HM) * _HC1 & _HM
        eax = _hr(eax, 17)
        eax = (eax * _HC2) & _HM
        ecx ^= eax
        eax = (_hu32(b, (n >> 1) & 4) * _HC3) & _HM
        ecx = _hr(ecx, 19)
        ecx = (ecx + 0xfaddaf14) & _HM
        edx = (ecx * 5) & _HM
        ecx = (0x318f97d9 - eax) & _HM
        ecx = _hr(ecx, 17)
        eax = (ecx * _HC2) & _HM
        edx ^= eax
        edx = _hr(edx, 19)
        edx = (edx + 0xfaddaf14) & _HM
        return _hfim((edx * 5) & _HM)
    edi = 0
    ebx = 9
    for i in range(n):
        c = b[i]
        if c >= 0x80:
            c -= 0x100
        edi = (c - ((edi * _HC3) & _HM)) & _HM
        ebx ^= edi
    eax = (n * _HC1) & _HM
    eax = _hr(eax, 17)
    eax = (eax * _HC2) & _HM
    eax ^= ebx
    eax = _hr(eax, 19)
    eax = (eax + 0xfaddaf14) & _HM
    ecx = (eax * 5) & _HM
    eax = (edi * _HC1) & _HM
    eax = _hr(eax, 17)
    eax = (eax * _HC2) & _HM
    ecx ^= eax
    ecx = _hr(ecx, 19)
    ecx = (ecx * 5) & _HM
    ecx = (ecx + 0xe6546b64) & _HM
    return _hfim(ecx)


def token_do_nome(nome, valor):
    return (hash_nome(nome) ^ (valor & _HM)) & _HM


def tokens_por_nome(names, valor):
    out = {}
    for nome in names.split(b'\x00')[:names.count(b'\x00')]:
        if nome:
            out[token_do_nome(nome, valor)] = nome
    return out


RX_PRIMEIRO_NOME = re.compile(rb'[A-Za-z_][A-Za-z0-9_]{0,80}\x00')


def is_plain(data):
    if not is_j2b(data) or len(data) < 16:
        return False
    if data[:4] == MAGIC_PLAIN:
        return True
    count = struct.unpack_from('<I', data, 4)[0]
    return 0 < count < len(data) // 2 and RX_PRIMEIRO_NOME.match(data, 8) is not None


FLOAT_TOP = range(0x3F, 0x4D)
FM_SCALE = struct.unpack('<f', struct.pack('<I', 0x412F2ED2))[0]
FM_ADD = struct.unpack('<f', struct.pack('<f', 1.512306))[0]
FM_TWO23 = float(1 << 23)


def _state1(seed1, seed2, count):
    try:
        import numpy as np
    except ImportError:
        out = []
        for _ in range(count):
            seed1, seed2 = _step(seed1, seed2)
            out.append(seed1)
        return out
    words = np.array(WORDS, dtype=np.uint32)
    index = [_byte_indices(np, (seed2 >> (8 * i)) & 0xFF, STEPS[i][0], STEPS[i][1], count) for i in range(4)]
    value = [words[x] for x in index]

    def rol(a, bits):
        return (a << np.uint32(bits)) | (a >> np.uint32(32 - bits))

    mixed = rol(value[1], 3) ^ rol(value[2], 2) ^ value[0] ^ rol(value[3], 1)
    return (np.cumsum(mixed, dtype=np.uint64) + np.uint64(seed1)).astype(np.uint32)


def _chop32(x):
    b = struct.unpack('<I', struct.pack('<f', x))[0]
    return b - 1 if struct.unpack('<f', struct.pack('<I', b))[0] > x else b


def _float_keys(seed1, seed2, count):
    s1 = _state1(seed1 & MASK, seed2 & MASK, count)
    try:
        import numpy as np
    except ImportError:
        out = []
        for v in s1:
            xb = _chop32((v & 0x7FFFFF) * FM_SCALE)
            xv = struct.unpack('<f', struct.pack('<I', xb))[0]
            out.append(_chop32(xv + FM_ADD) if xv < FM_TWO23 else xb)
        return struct.pack('<%dI' % count, *out)

    def chop(x):
        y = x.astype(np.float32)
        return np.where(y.astype(np.float64) > x, np.nextafter(y, np.float32(0)), y)

    x = chop((np.asarray(s1, dtype=np.uint32) & np.uint32(0x7FFFFF)).astype(np.float64) * FM_SCALE)
    y = chop(x.astype(np.float64) + FM_ADD)
    return np.where(x < np.float32(FM_TWO23), y, x).astype('<f4').tobytes()


def _bunzip_capped(packed, what):
    try:
        dec = bz2.BZ2Decompressor()
        out = dec.decompress(packed, max_length=TETO_BZ2)
    except (OSError, ValueError) as e:
        raise J2bError('%s: the bzip2 stream does not decompress (%s)' % (what, e))
    if not dec.eof:
        raise J2bError('%s: the bzip2 stream inflates past %d MB or ends early' % (what, TETO_BZ2 >> 20))
    return out


def _mask(body, keys):
    return (int.from_bytes(body, 'little') ^ int.from_bytes(keys, 'little')).to_bytes(len(body), 'little')


def is_float_mask(data):
    if data[:4] != MAGIC or len(data) < HEADER_3RAW + 8 or (len(data) - HEADER_3RAW) % 4:
        return False
    size = struct.unpack_from('<I', data, 12)[0]
    if not 0 < size < len(data) - HEADER_3RAW:
        return False
    w0, w1 = struct.unpack_from('<II', data, HEADER_3RAW)
    if not any((w0 >> 24) ^ digit in FLOAT_TOP for digit in b'123456789') or (w1 >> 24) ^ ord('&') not in FLOAT_TOP:
        return False
    tail = data[HEADER_3RAW + (size + 3) // 4 * 4:]
    tops = tail[3::4]
    return not tops or sum(t in FLOAT_TOP for t in tops) * 20 >= len(tops) * 19


def decrypt(data):
    if not is_j2b(data):
        raise J2bError('not a j2b file (no "2SAJ" at the start)')
    if is_3raw(data):
        return _decrypt_3raw(data)
    if is_float_mask(data):
        return _decrypt_float_mask(data)
    if is_plain(data):
        return data[4:]
    seed1, seed2 = struct.unpack_from('<II', data, 4)
    return _xor(data[HEADER:], seed1, seed2)


def _decrypt_float_mask(data):
    value, size = struct.unpack_from('<QI', data, 4)
    body = data[HEADER_3RAW:]
    body = body[:len(body) // 4 * 4]
    packed = _mask(body, _float_keys(value & MASK, value >> 32, len(body) // 4))[:size]
    if packed[:3] != b'BZh':
        raise J2bError('"2SAJ" float mask: the keystream measured on issue 162 does not turn this file into bzip2 '
                       '(another generator or other constants)')
    return _bunzip_capped(packed, '"2SAJ" float mask')


def encrypt(plain, seed1, seed2):
    return MAGIC + struct.pack('<II', seed1 & MASK, seed2 & MASK) + _xor(plain, seed1 & MASK, seed2 & MASK)


def split(plain):
    if len(plain) < 4:
        raise J2bError('the plain data is empty')
    count = struct.unpack_from('<I', plain, 0)[0]
    at = 4
    for _ in range(count):
        at = plain.find(b'\0', at) + 1
        if at <= 0:
            raise J2bError('the name table says %d names and ends before that' % count)
    if (len(plain) - at) % 8:
        raise J2bError('%d bytes after the names: not a whole number of 8-byte instructions' % (len(plain) - at))
    return plain[4:at], count, plain[at:]


def join(names, count, code):
    return struct.pack('<I', count) + names + code


def hidden_calls(code):
    return sum(1 for m in re.finditer(b'(?=' + re.escape(_HIDDEN_CALL) + b')', code) if m.start() % 8 == 0)


def _make(code, count, names):
    body = struct.pack('<I', len(code) // 4) + code + struct.pack('<I', count) + names
    return kkwe.Bytecode(struct.pack('<I', len(body)) + body, kkwe.REVERSE_ORDER)


def bytecode(data, allow_hidden=False, reference=None, scripts=(), log=None):
    names, count, code = split(decrypt(data) if is_j2b(data) else data)
    hidden = 0 if allow_hidden else hidden_calls(code)
    if hidden:
        study = _make(code, count, names)
        functions = set(f[1] for f in study.functions())
        from doctor.script import j2b_calls
        mapping = {}
        if is_3raw(data) or is_float_mask(data):
            valor = struct.unpack_from('<Q', data, 4)[0]
            if len(names.split(b'\x00')) == count + 1:
                alvo = set(struct.unpack_from('<I', code, k + 4)[0] for k in range(0, len(code) - 7, 8)
                           if code[k:k + 4] == _HIDDEN_CALL)
                mapping = {t: nome.decode('utf-8', 'surrogateescape')
                           for t, nome in tokens_por_nome(names, valor).items() if t in alvo}
            if mapping:
                code = j2b_calls.restore(code, study.name_list, mapping, functions)
                hidden = hidden_calls(code)
                if log:
                    log('hash: %d tokens from the name table, %d calls still hidden' % (len(mapping), hidden))
        if hidden and reference:
            mapping2, report = j2b_calls.resolve(study, list(reference), log=log, scripts=scripts)
            if report['open'] and not mapping:
                raise J2bError(
                    'war3map.bin decrypts, but %d of its %d calls are hidden behind tokens; %d of the %d '
                    'tokens were resolved from the evidence, %d (%d calls) stay open (kk-plataforma.md 15.2.1)'
                    % (
                        report['calls'],
                        report['calls'],
                        report['resolved'],
                        report['tokens'],
                        report['open'],
                        report['open_calls'],
                    )
                )
            merged = dict(mapping2)
            merged.update(mapping)
            code = j2b_calls.restore(code, study.name_list, merged, functions)
            hidden = hidden_calls(code)
            if hidden and report['open']:
                raise J2bError(
                    'war3map.bin decrypts, but %d of its %d calls are hidden behind tokens; %d of the %d '
                    'tokens were resolved from the evidence, %d (%d calls) stay open (kk-plataforma.md 15.2.1)'
                    % (
                        report['calls'],
                        report['calls'],
                        report['resolved'],
                        report['tokens'],
                        report['open'],
                        report['open_calls'],
                    )
                )

    if hidden:
        raise J2bError('war3map.bin decrypts, but %d of its calls are hidden: opcode 36 with no register and a 32-bit '
                       'token in place of the function, which this tool cannot resolve yet (kk-plataforma.md 15.2)'
                       % hidden)
    return _make(code, count, names)
