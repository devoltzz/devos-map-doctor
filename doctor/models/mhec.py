# The MHEC models of the StarWE/MemHack platform (AES-256-CTR + zstd sections, the key wrapped in RSA-2048 with the private key taken from the plugin the map ships) back to plain MDX.
import base64
import hashlib
import os
import re
import struct
import sys

from doctor.mpq import mpqread
from doctor.mpq import mpqreplace


MAGIC = b'MHEC'
VERSION = 1
HEADER_LINES = 0x1C
KEY_BOX = 256
TAGS = {0: b'VERS', 1: b'MODL', 2: b'SEQS', 3: b'MTLS', 4: b'TEXS', 5: b'GEOS', 6: b'GEOA', 7: b'BONE', 8: b'HELP',
        9: b'ATCH', 10: b'PIVT', 11: b'CAMS', 12: b'EVTS', 13: b'CLID', 14: b'RIBB', 15: b'GLBS', 16: b'TXAN',
        17: b'LITE', 18: b'PREM', 19: b'PRE2'}
ZSTD = b'\x28\xb5\x2f\xfd'
PEM_BEGIN = b'-----BEGIN PRIVATE KEY-----'
PEM_END = b'-----END PRIVATE KEY-----'


class MhecError(ValueError):
    pass


def _nothing(*_a, **_k):
    pass


def _zstd():
    try:
        from compression import zstd
    except ImportError:
        try:
            import zstandard as zstd
        except ImportError as e:
            raise MhecError('zstd is missing (the Python 3.14 stdlib has it): %s' % e) from e
    return zstd


def _zstd_frame(data_bytes, window=None):
    zstd = _zstd()
    if getattr(zstd, '__name__', '') == 'compression.zstd':
        opts = {zstd.DecompressionParameter.window_log_max: window} if window else None
        return zstd.ZstdDecompressor(options=opts).decompress(data_bytes)
    dec = zstd.ZstdDecompressor(max_window_size=(1 << window) if window else 0).decompressobj()
    return dec.decompress(data_bytes)


def _aes():
    try:
        from Crypto.Cipher import AES
    except ImportError as e:
        raise MhecError('pycryptodome is missing: python -m pip install -r requirements.txt') from e
    return AES


def is_mhec(d):
    return len(d) >= HEADER_LINES and bytes(d[:4]) == MAGIC


def header_text(d):
    d = bytes(d)
    if not is_mhec(d):
        raise MhecError('nao e\' MHEC')
    version_num = struct.unpack_from('<I', d, 4)[0]
    if version_num != VERSION:
        raise MhecError('versao MHEC %d (so\' a %d e\' conhecida)' % (version_num, VERSION))
    bits = int.from_bytes(d[8:24], 'little')
    order = [(bits >> (5 + 5 * i)) & 31 for i in range(bits & 31)]
    bitmask = struct.unpack_from('<I', d, 24)[0]
    p = HEADER_LINES
    bbox = None
    if bitmask:
        bbox = d[p:p + KEY_BOX]
        if len(bbox) != KEY_BOX:
            raise MhecError('o bloco RSA esta\' truncado')
        p += KEY_BOX
    sections = []
    for t in order:
        if t not in TAGS:
            raise MhecError('unknown section type %d' % t)
        if p + 4 > len(d):
            raise MhecError('the size of section %s runs past the end' % TAGS[t].decode())
        n = struct.unpack_from('<I', d, p)[0]
        if p + 4 + n > len(d):
            raise MhecError('section %s (%d B) runs past the end' % (TAGS[t].decode(), n))
        sections.append((t, bool(bitmask >> t & 1), p + 4, n))
        p += 4 + n
    if p != len(d):
        raise MhecError('%d B left after the last section' % (len(d) - p))
    return {'version_num': version_num, 'order': order, 'bitmask': bitmask, 'bbox': bbox, 'sections': sections}


def symmetric_key(bbox, hash_key):
    n = hash_key['n']
    c = int.from_bytes(bbox, 'big')
    if c >= n:
        raise MhecError('o bloco RSA nao e\' desta chave')
    p, q = hash_key.get('p'), hash_key.get('q')
    if p and q:
        m1 = pow(c, hash_key['d'] % (p - 1), p)
        m2 = pow(c, hash_key['d'] % (q - 1), q)
        m = m2 + q * ((pow(q, -1, p) * (m1 - m2)) % p)
    else:
        m = pow(c, hash_key['d'], n)
    within = m.to_bytes(KEY_BOX, 'big')
    if within[:2] != b'\x00\x02' or b'\x00' not in within[2:]:
        raise MhecError('the RSA block does not open with the plugin key (another plugin version?)')
    body_text = within[within.index(b'\x00', 2) + 1:]
    try:
        kb = base64.b64decode(body_text, validate=True)
    except ValueError as e:
        raise MhecError('the RSA block holds no base64: %s' % e) from e
    if len(kb) < 48:
        raise MhecError('the RSA block holds %d B (48 expected)' % len(kb))
    return kb[:32], kb[32:48]


def decode_mhec(d, hash_key):
    d = bytes(d)
    h = header_text(d)
    k = iv = None
    if h['bbox'] is not None and any(c for _t, c, _o, _n in h['sections']):
        if hash_key is None:
            raise MhecError('encrypted model and no plugin key')
        k, iv = symmetric_key(h['bbox'], hash_key)
    AES = _aes() if k else None
    pieces = [b'MDLX']
    for t, encrypted_section, o, n in h['sections']:
        body = d[o:o + n]
        if encrypted_section and n:
            plaintext = AES.new(k, AES.MODE_CTR, nonce=b'', initial_value=iv).decrypt(body)
            if plaintext[:4] != ZSTD:
                raise MhecError('section %s did not decrypt to zstd' % TAGS[t].decode())
            try:
                body = _zstd_frame(plaintext)
            except Exception as e:
                raise MhecError('section %s does not decompress: %s' % (TAGS[t].decode(), e)) from e
        if not body:
            continue
        pieces.append(TAGS[t] + struct.pack('<I', len(body)) + body)
    return b''.join(pieces)


def pem_key(pem):
    try:
        from Crypto.PublicKey import RSA
    except ImportError as e:
        raise MhecError('pycryptodome is missing: python -m pip install -r requirements.txt') from e
    k = RSA.import_key(pem)
    return {'n': k.n, 'd': k.d, 'p': k.p, 'q': k.q, 'bits': k.size_in_bits(),
            'sha256': hashlib.sha256(k.n.to_bytes((k.n.bit_length() + 7) // 8, 'big')).hexdigest()}


def plugin_runtime(dll):
    dll = bytes(dll)
    i = dll.find(ZSTD)
    while i >= 0:
        try:
            pe = _zstd_frame(dll[i:], window=31)
        except Exception:
            pe = None
        if pe and pe[:2] == b'MZ' and len(pe) > (1 << 20):
            return pe
        i = dll.find(ZSTD, i + 4)
    return None


def _text_section(pe):
    e = struct.unpack_from('<I', pe, 0x3c)[0]
    nsec = struct.unpack_from('<H', pe, e + 6)[0]
    only_problems = e + 24 + struct.unpack_from('<H', pe, e + 20)[0]
    for i in range(nsec):
        s = pe[only_problems + i * 40:only_problems + (i + 1) * 40]
        _vs, _current_val, rs, ro = struct.unpack_from('<IIII', s, 8)
        if struct.unpack_from('<I', s, 36)[0] & 0x20000000:
            return ro, ro + rs
    raise MhecError('the runtime has no code section')


def _modrm(pe, p, dsp=0):
    m = pe[p]
    mod, reg, rm = m >> 6, (m >> 3) & 7, m & 7
    if mod not in (1, 2):
        return None
    if rm == 4:
        if pe[p + 1] != 0x24:
            return None
        base, q = 's', p + 2
    elif rm == 5:
        base, q = 'b', p + 1
    else:
        return None
    extra = dsp if base == 's' else 0
    if mod == 1:
        return base, struct.unpack_from('<b', pe, q)[0] + extra, reg, q + 1 - p
    return base, struct.unpack_from('<i', pe, q)[0] + extra, reg, q + 4 - p


def _xorstr(pe, begin, end_pos):
    mem, regs, xmm = {}, {}, {}
    dsp = 0

    def read_data(k, n):
        b = bytearray()
        for i in range(n):
            v = mem.get((k[0], k[1] + i))
            if v is None:
                return None
            b.append(v)
        return bytes(b)

    def save(k, b):
        for i, x in enumerate(b):
            mem[(k[0], k[1] + i)] = x
    p = begin
    while p < end_pos:
        op = pe[p]
        if 0x50 <= op <= 0x57 or op in (0x6A, 0x68):
            dsp -= 4
            p += {0x6A: 2, 0x68: 5}.get(op, 1)
            continue
        if 0x58 <= op <= 0x5F:
            dsp += 4
            p += 1
            continue
        if op in (0x83, 0x81) and pe[p + 1] in (0xEC, 0xC4):
            n = pe[p + 2] if op == 0x83 else struct.unpack_from('<I', pe, p + 2)[0]
            dsp += -n if pe[p + 1] == 0xEC else n
            p += 3 if op == 0x83 else 6
            continue
        if op == 0xC7:
            r = _modrm(pe, p + 1, dsp)
            if r and r[2] == 0:
                save((r[0], r[1]), pe[p + 1 + r[3]:p + 5 + r[3]])
                p += 5 + r[3]
                continue
        elif op in (0x8B, 0x89, 0x8D):
            r = _modrm(pe, p + 1, dsp)
            if r:
                if op == 0x8B:
                    v = read_data((r[0], r[1]), 4)
                    if v is None:
                        regs.pop(r[2], None)
                    else:
                        regs[r[2]] = v
                elif op == 0x89 and r[2] in regs:
                    save((r[0], r[1]), regs[r[2]])
                p += 1 + r[3]
                continue
        elif op == 0x0F and pe[p + 1] in (0x28, 0x29, 0x57):
            r = _modrm(pe, p + 2, dsp)
            if r:
                k = (r[0], r[1])
                if pe[p + 1] == 0x28:
                    v = read_data(k, 16)
                    if v is None:
                        xmm.pop(r[2], None)
                    else:
                        xmm[r[2]] = v
                elif pe[p + 1] == 0x29:
                    if r[2] in xmm:
                        save(k, xmm[r[2]])
                elif r[2] in xmm:
                    v = read_data(k, 16)
                    if v is None:
                        xmm.pop(r[2], None)
                    else:
                        xmm[r[2]] = bytes(a ^ b for a, b in zip(xmm[r[2]], v))
                p += 2 + r[3]
                continue
        p += 1
    return mem


RX_XORPS = re.compile(rb'\x0f\x57[\x44\x4c\x54\x5c\x64\x6c\x74\x7c\x84\x8c\x94\x9c\xa4\xac\xb4\xbc]\x24')


def runtime_key(pe):
    pe = bytes(pe)
    begin, end_pos = _text_section(pe)
    pos = [m.start() for m in RX_XORPS.finditer(pe, begin, end_pos)]
    clusters, g = [], []
    for x in pos:
        if g and x - g[-1] > 0x200:
            clusters.append(g)
            g = []
        g.append(x)
    if g:
        clusters.append(g)
    for g in clusters:
        if len(g) < 90:
            continue
        prologue = pe.rfind(b'\x55\x8b\xec', max(begin, g[0] - 0x10000), g[0])
        if prologue < 0:
            continue
        mem = _xorstr(pe, prologue, g[-1] + 0x40)
        for base in ('s', 'b'):
            keys = sorted(k[1] for k in mem if k[0] == base)
            if not keys:
                continue
            buf = bytearray(keys[-1] - keys[0] + 1)
            for k, v in mem.items():
                if k[0] == base:
                    buf[k[1] - keys[0]] = v
            i = buf.find(PEM_BEGIN)
            j = buf.find(PEM_END, i)
            if i >= 0 and j > i:
                try:
                    return pem_key(bytes(buf[i:j + len(PEM_END)]))
                except Exception:
                    continue
    return None


_CACHE = {}


def plugin_key(dll):
    sha = hashlib.sha256(bytes(dll)).hexdigest()
    if sha not in _CACHE:
        pe = plugin_runtime(dll)
        _CACHE[sha] = runtime_key(pe) if pe else None
    return _CACHE[sha]


def keys_folder():
    x = os.environ.get('MHEC_KEYS')
    if x:
        return x
    if sys.platform.startswith('linux'):
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')
    else:
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'DevosMapDoctor', 'model_keys')


def store_key(hash_key):
    if not hash_key or not hash_key.get('sha256'):
        return None
    import json
    folder = keys_folder()
    tgt = os.path.join(folder, hash_key['sha256'][:32] + '.json')
    if os.path.isfile(tgt):
        return tgt
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = tgt + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(dict((k, '%x' % hash_key[k]) for k in ('n', 'd', 'p', 'q') if hash_key.get(k)), f)
        os.replace(tmp, tgt)
    except OSError:
        return None
    return tgt


def stored_keys():
    import json
    out = []
    folder = keys_folder()
    try:
        name_list = sorted(os.listdir(folder))
    except OSError:
        return out
    for fname in name_list:
        if not fname.endswith('.json'):
            continue
        try:
            with open(os.path.join(folder, fname), encoding='utf-8') as f:
                x = json.load(f)
            k = dict((c, int(x[c], 16)) for c in ('n', 'd', 'p', 'q') if x.get(c))
            k['bits'] = k['n'].bit_length()
            k['sha256'] = hashlib.sha256(k['n'].to_bytes((k['n'].bit_length() + 7) // 8, 'big')).hexdigest()
            out.append(k)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def opens(d, hash_key):
    try:
        h = header_text(d)
        if h['bbox'] is None or not any(c for _t, c, _o, _n in h['sections']):
            return True
        if hash_key is None:
            return False
        symmetric_key(h['bbox'], hash_key)
        return True
    except MhecError:
        return False


def key_for(block_list, key_candidates):
    sample_size = next((d for _bi, d in block_list if not opens(d, None)), None)
    if sample_size is None:
        return next(iter(key_candidates), None)
    return next((k for k in key_candidates if k and opens(sample_size, k)), None)


def key_of_map(file_path):
    with open(file_path, 'rb') as f:
        header = f.read(2)
    if header == b'MZ' and file_path.lower().endswith('.dll'):
        return plugin_key(open(file_path, 'rb').read())
    from doctor.fix import platform_seal
    p = platform_seal.find_plugin(mpqread.Archive(file_path))
    return plugin_key(p['dll']) if p else None


def mhec_blocks(a):
    out = []
    for bi, (_off, _cs, fs, fl) in enumerate(a.blocks):
        if not (fl & 0x80000000) or fs < HEADER_LINES:
            continue
        try:
            d = bytes(a._read_uncached('', bi))
        except Exception:
            continue
        if is_mhec(d):
            out.append((bi, d))
    return out


def decode_mhec_blocks(a, hash_key, log=_nothing):
    replacements, failures = [], []
    for bi, d in mhec_blocks(a):
        try:
            m = decode_mhec(d, hash_key)
        except MhecError as e:
            failures.append((bi, str(e)))
            continue
        fl = a.blocks[bi][3]
        replacements.append((bi, m, a.unnamed_key(bi) if fl & mpqread.FLAG_ENCRYPT else None))
    log('MHEC: %d decoded, %d failed' % (len(replacements), len(failures)))
    return replacements, failures


def decode_archive(entry, output, hash_key, log=_nothing):
    if os.path.abspath(output) == os.path.abspath(entry):
        raise MhecError('the output is the input itself')
    a = mpqread.Archive(entry)
    replacements, failures = decode_mhec_blocks(a, hash_key, log)
    del a
    if not replacements:
        raise MhecError('no MHEC model decoded (%d failures)' % len(failures))
    done = mpqreplace.swap_many(entry, replacements, output)
    bad_ones = [f['bi'] for f in done if not f['ok']]
    if bad_ones:
        raise MhecError('the blocks %s did not read back' % bad_ones[:10])
    h = hashlib.sha256()
    with open(output, 'rb') as f:
        for block_entry in iter(lambda: f.read(1 << 20), b''):
            h.update(block_entry)
    return {'total': len(replacements) + len(failures), 'decoded_count': len(replacements), 'failures': failures,
            'bytes_before': os.path.getsize(entry), 'bytes_after': os.path.getsize(output), 'sha256': h.hexdigest()}

