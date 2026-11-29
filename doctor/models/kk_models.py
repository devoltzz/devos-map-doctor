# Writes the models the KK platform encrypted (EMAM, and the EBAM textures) back as the plain MDX and BLP the game reads.
import collections
import os
import struct

from doctor.fix import mdx_struct


MAGIC_MODEL = b'EMAM'
MAGIC_TEXTURE = b'EBAM'
MAGIC_MDLX = b'MDLX'
MAGIC_BLP1 = b'BLP1'
TEXS_ENTRY = 268
PREFIX = b'war3mapImported\\'
TAGS = tuple(t.encode('latin-1') for t in mdx_struct.TRACKS)
TAGSET = set(TAGS)
NODE_SIZE = mdx_struct.NODE_SIZE
CHUNKS = {b'VERS', b'MODL', b'SEQS', b'GLBS', b'MTLS', b'TEXS', b'TXAN', b'GEOS', b'GEOA', b'BONE', b'LITE',
          b'HELP', b'ATCH', b'PIVT', b'PREM', b'PRE2', b'RIBB', b'EVTS', b'CAMS', b'CLID', b'BPOS', b'FAFX',
          b'CORN', b'LAYS', b'FAXS', b'SNBI', b'SNBS', b'SNBV', b'DILG'}


def _u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def _u32k(k, o):
    return k[o] | k[o + 1] << 8 | k[o + 2] << 16 | k[o + 3] << 24


def chunks(d):
    out, off = [], 4
    while off + 8 <= len(d):
        tag = d[off:off + 4]
        if tag not in CHUNKS:
            break
        size = _u32(d, off + 4)
        if off + 8 + size > len(d):
            break
        out.append((tag, off + 8, size))
        off += 8 + size
    return out


class Corpus(object):
    def __init__(self, map_path, max_bytes=8 << 20):
        from doctor.mpq import mpqread
        self.map_path = map_path
        self.a = mpqread.Archive(map_path)
        self.models, self.textures = [], []
        for bi in range(len(self.a.blocks)):
            _off, _cs, fs, fl = self.a.blocks[bi]
            if not fl & 0x80000000 or not (800 < fs <= max_bytes):
                continue
            try:
                d = self.a.read(None, bi=bi)
            except Exception:
                continue
            if d[:4] == MAGIC_MODEL:
                self.models.append((bi, d))
            elif d[:4] == MAGIC_TEXTURE:
                self.textures.append((bi, d))
        self.siblings = [d[o:o + s] for _bi, d in self.models for t, o, s in chunks(d) if t == b'BONE']
        self.hash_key = self._key()

    def _key(self):
        texs = [d[o:o + s] for _bi, d in self.models for t, o, s in chunks(d) if t == b'TEXS']
        samples = texs + self.siblings
        n = max([len(b) for b in samples] or [0])
        if not n:
            return b''
        key = bytearray(n)
        for i in range(n):
            key[i] = collections.Counter(b[i] for b in samples if i < len(b)).most_common(1)[0][0]
        votes = collections.defaultdict(collections.Counter)
        for t in texs:
            for base in range(0, len(t) - TEXS_ENTRY + 1, TEXS_ENTRY):
                for j in range(4):
                    votes[base + j][t[base + j]] += 1
                for j in range(16):
                    votes[base + 4 + j][t[base + 4 + j] ^ PREFIX[j]] += 1
        for pos, c in votes.items():
            key[pos] = c.most_common(1)[0][0]
        return bytes(key)


def _stride(tag, interp):
    return 4 * (1 + mdx_struct.TRACKS[tag.decode('latin-1')][0] * (3 if interp > 1 else 1))


def _score_tag(siblings, pos, cand):
    return sum(1 for j in siblings if pos + 4 <= len(j)
               and bytes(x ^ y for x, y in zip(j[pos:pos + 4], cand)) in TAGSET)


def _vote_tag(siblings, pos):
    c = collections.Counter()
    for j in siblings:
        if pos + 4 > len(j):
            continue
        cj = j[pos:pos + 4]
        for t in TAGS:
            c[bytes(x ^ y for x, y in zip(cj, t))] += 1
    res = []
    for cand, _n in c.most_common(24):
        s = sum(1 for j in siblings if bytes(x ^ y for x, y in zip(j[pos:pos + 4], cand)) in TAGSET)
        if s >= 2:
            res.append((s, cand))
    res.sort(key=lambda r: (-r[0], r[1]))
    return [cand for _s, cand in res]


def _band(d, k, p, end_pos, siblings):
    tag0 = bytes(d[p + j] ^ k[p + j] for j in range(4))
    int0 = _u32(d, p + 8) ^ _u32k(k, p + 8)
    cnt0 = _u32(d, p + 4) ^ _u32k(k, p + 4)
    votes = {}
    if tag0 in TAGSET:
        votes[tag0] = _score_tag(siblings, p, bytes(d[p + j] ^ tag0[j] for j in range(4)))
    for cand in _vote_tag(siblings, p)[:6]:
        t = bytes(d[p + j] ^ cand[j] for j in range(4))
        if t in TAGSET:
            votes.setdefault(t, _score_tag(siblings, p, cand))
    for t in (b'KGTR', b'KGRT', b'KGSC'):
        votes.setdefault(t, 0)
    best, hash_key = None, None
    for t, weight in votes.items():
        interps = [int0] if 0 <= int0 <= 4 else []
        interps += [i for i in (0, 1, 2, 3, 4) if i not in interps]
        for interp in interps:
            stride = _stride(t, interp)
            rest = end_pos - p - 16
            if rest < 0:
                continue
            counts = [cnt0] if 0 <= cnt0 < 65536 else []
            if rest % stride == 0:
                counts.append(rest // stride)
            for cnt in counts:
                nxt = p + 16 + cnt * stride
                if nxt == end_pos or (nxt < end_pos and bytes(d[nxt + j] ^ k[nxt + j] for j in range(4)) in TAGSET):
                    ch = (weight, -cnt, -interp)
                    if hash_key is None or ch > hash_key:
                        hash_key, best = ch, (t, cnt, interp)
            if hash_key is not None and hash_key[0] > 0:
                continue
            for cnt in range(0, 256):
                nxt = p + 16 + cnt * stride
                if nxt > end_pos:
                    break
                if nxt == end_pos or bytes(d[nxt + j] ^ k[nxt + j] for j in range(4)) in TAGSET:
                    ch = (weight, -cnt, -interp)
                    if hash_key is None or ch > hash_key:
                        hash_key, best = ch, (t, cnt, interp)
                    break
    return best


def _size_from_chain(d, k, q, n, siblings):
    p = q + NODE_SIZE
    while p + 16 <= n:
        tag = bytes(d[p + j] ^ k[p + j] for j in range(4))
        if tag not in TAGSET:
            fix = _band(d, k, p, n, siblings)
            if fix is None:
                break
            tag, _cnt, _interp = fix
        cnt = _u32(d, p + 4) ^ _u32k(k, p + 4)
        interp = _u32(d, p + 8) ^ _u32k(k, p + 8)
        if interp > 4 or cnt > 100000:
            fix = _band(d, k, p, n, siblings)
            if fix is None:
                break
            tag, cnt, interp = fix
        p += 16 + cnt * _stride(tag, interp)
    return p - q


def walk(d, key, siblings, repair_models=True, stats=None):
    stats = {} if stats is None else stats
    n = len(d)
    if not key or len(key) < n:
        stats['stopped'] = 'keystream short'
        return None
    k = bytearray(key[:n])
    plain_name = bytearray(d[i] ^ k[i] for i in range(n))
    q, nodes, ranges, fixes = 0, 0, 0, 0
    while q + 8 <= n:
        size = _u32(plain_name, q)
        if size < NODE_SIZE or q + size + 8 > n:
            if not repair_models:
                stats['stopped'] = 'node at %d' % q
                return None
            size = _size_from_chain(d, k, q, n, siblings)
            if size < NODE_SIZE or q + size + 8 > n:
                stats['stopped'] = 'node at %d' % q
                return None
            for j in range(4):
                plain_name[q + j] = size >> (8 * j) & 0xFF
            fixes += 1
        nodes += 1
        p, end_pos = q + NODE_SIZE, q + size
        while p + 16 <= end_pos:
            tag = bytes(plain_name[p:p + 4])
            cnt = _u32(plain_name, p + 4)
            interp = _u32(plain_name, p + 8)
            if tag not in TAGSET or interp > 4 or p + 16 + cnt * _stride(tag, interp) > end_pos:
                if not repair_models:
                    stats['stopped'] = 'track at %d' % p
                    return None
                fix = _band(d, k, p, end_pos, siblings)
                if fix is None:
                    stats['stopped'] = 'track at %d' % p
                    return None
                tag, cnt, interp = fix
                for j in range(4):
                    k[p + j] = d[p + j] ^ tag[j]
                    plain_name[p + j] = tag[j]
                for j in range(4):
                    v = (cnt >> (8 * j)) & 0xFF
                    k[p + 4 + j] = d[p + 4 + j] ^ v
                    plain_name[p + 4 + j] = v
                for j in range(4):
                    v = (interp >> (8 * j)) & 0xFF
                    k[p + 8 + j] = d[p + 8 + j] ^ v
                    plain_name[p + 8 + j] = v
                fixes += 1
            ranges += 1
            p += 16 + cnt * _stride(tag, interp)
        if p != end_pos:
            stats['stopped'] = 'track chain at %d (%d left)' % (p, end_pos - p)
            return None
        q = end_pos + 8
    stats.update(nodes=nodes, ranges=ranges, fixes=fixes)
    return plain_name


def decrypt(d, corpus):
    out = bytearray(d)
    out[0:4] = MAGIC_MDLX
    stats = {}
    for tag, o, s in chunks(d):
        if tag == b'TEXS':
            out[o:o + s] = bytes(d[o + j] ^ corpus.hash_key[j] for j in range(s))
        elif tag == b'BONE':
            plain_name = walk(d[o:o + s], corpus.hash_key[:s], corpus.siblings, stats=stats)
            out[o : o + s] = (
                plain_name if plain_name is not None else bytes(d[o + j] ^ corpus.hash_key[j] for j in range(s))
            )
    return bytes(out), stats


def encrypted_head(sz):
    if sz < 10240:
        return sz
    if sz < 51200:
        return 10240
    if sz < 102400:
        return 51200
    return 102400


def decrypt_texture(d, corpus):
    body = d[4:]
    n = min(encrypted_head(len(d)), len(body))
    hash_key = corpus.hash_key
    head = bytes(body[j] ^ (hash_key[j] if j < len(hash_key) else 0) for j in range(n))
    return MAGIC_BLP1 + head + body[n:]


def _name(d):
    for tag, o, s in chunks(d):
        if tag == b'MODL':
            return d[o:o + 80].split(b'\x00')[0].decode('latin-1')
    return ''


def extract(map_path, output, textures=False, textures_only=False, log=print):
    os.makedirs(output, exist_ok=True)
    c = Corpus(map_path)
    log('EMAM: %d   EBAM: %d   keystream: %d bytes' % (len(c.models), len(c.textures), len(c.hash_key)))
    done = []
    for bi, d in ([] if textures_only else c.models):
        fname = _name(d) or 'bi%d' % bi
        fname = ''.join(ch for ch in fname if ch.isalnum() or ch in ' _-.') or 'model'
        good, stats = decrypt(d, c)
        fn = os.path.join(output, '%s_%05d.mdx' % (fname.strip(), bi))
        with open(fn, 'wb') as f:
            f.write(good)
        done.append((bi, fn, stats))
        log('  %-5d %-24s %9d -> %-32s %s' % (bi, fname, len(good), os.path.basename(fn),
                                              'ok' if not stats.get('stopped')
                                              else 'STOPPED: ' + stats['stopped']))
    if textures:
        for bi, d in c.textures:
            good = decrypt_texture(d, c)
            fn = os.path.join(output, 'texture_%05d.blp' % bi)
            with open(fn, 'wb') as f:
                f.write(good)
            done.append((bi, fn, {}))
        log('  %d textures (encrypted head: %s)' % (len(c.textures),
                                                    ', '.join(str(encrypted_head(len(d))) for _b, d in c.textures[:1])))
    return done


def info(map_path, log=print):
    c = Corpus(map_path)
    log('EMAM: %d   EBAM: %d' % (len(c.models), len(c.textures)))
    log('keystream: %d bytes, %d BONE bodies' % (len(c.hash_key), len(c.siblings)))
    for bi, d in c.models:
        stats = {}
        for tag, o, s in chunks(d):
            if tag == b'BONE':
                walk(d[o:o + s], c.hash_key[:s], c.siblings, stats=stats)
        log('  %-5d %-26s %9d  %s' % (bi, _name(d), len(d),
                                      'ok' if not stats.get('stopped') else 'STOPPED: ' + stats['stopped']))
    return c
