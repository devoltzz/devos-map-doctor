# The EHTA package of the KK platform container (the map's Lua game: XXTEA, a password 7z, RSA-OAEP + AES-256-GCM per module): the key from the plugin engine the map carries, the engine's opcode numbering restored, the modules decompiled to readable Lua.
import base64
import hashlib
import io
import json
import math
import os
import shutil
import struct
import tempfile


SIGNATURE = b'EHTA'
INDEX_KEY = b'e2abbc5893e096a1'
MAGIC_7Z = b'7z\xbc\xaf\x27\x1c'
MAGIC_WHLC = b'\x1bWHLC\r\n\x1a'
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


def _xxtea(data, key, decipher=True):
    if len(key) < 16 or len(data) % 4 or len(data) < 8:
        raise EhtaError('XXTEA needs 16 key bytes and a multiple of 4 (got %d and %d)' % (len(key), len(data)))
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
    except ImportError:
        raise EhtaError('py7zr is not installed: the EHTA 7z needs it')
    expected_names = [_safe_name(n) for n in name_list]
    if len(set(n.casefold() for n in expected_names)) != len(expected_names):
        raise EhtaError('the EHTA index repeats a member name (or only its case)')
    tmp = tempfile.mkdtemp(prefix='devos_ehta_')
    original = compressors.calculate_key
    keys = {}

    def _key_once(password, cycles, salt, digest):
        k = (bytes(password), int(cycles), bytes(salt), str(digest))
        if k not in keys:
            keys[k] = original(password, cycles, salt, digest)
        return keys[k]

    compressors.calculate_key = _key_once
    try:
        with py7zr.SevenZipFile(io.BytesIO(arch), 'r', password=archive_password) as z:
            inside = [n.replace('\\', '/') for n in z.getnames()]
            if len(inside) != len(expected_names) or set(inside) != set(expected_names):
                raise EhtaError('the 7z listing does not match the index (%d member(s) against %d)'
                                % (len(inside), len(expected_names)))
            for n in inside:
                _safe_name(n)
            z.extractall(path=tmp)
    except EhtaError:
        raise
    except Exception as e:
        raise EhtaError('the 7z does not open (wrong password or changed bytes): %s' % e)
    finally:
        compressors.calculate_key = original
    try:
        out = {}
        root = os.path.realpath(tmp)
        for n in expected_names:
            p = os.path.join(tmp, *n.split('/'))
            if not os.path.isfile(p):
                raise EhtaError('the 7z did not write %r' % n)
            if os.path.islink(p) or not os.path.realpath(p).startswith(root + os.sep):
                raise EhtaError('the 7z member %r points outside the temporary folder' % n)
            with open(p, 'rb') as fh:
                out[n] = fh.read()
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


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
        _name, vsize, rva, rawsize, raw = struct.unpack_from('<8sIIII', pe, off + 24 + opt + 40 * i)
        out.append((rva, min(vsize or rawsize, rawsize), raw))
    return base, out


def _at_va(pe, base, sections, current_val, n):
    for rva, size, raw in sections:
        if base + rva <= current_val and current_val + n <= base + rva + size:
            begin = raw + current_val - base - rva
            return pe[begin:begin + n]
    raise EhtaError('the engine address 0x%x+%d is not file-backed' % (current_val, n))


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


_NATIVE_KEYS = {}


def private_key(engine, sha=None, editor_profile=None):
    sha = sha or hashlib.sha256(engine).hexdigest()
    if sha in _NATIVE_KEYS:
        return _NATIVE_KEYS[sha]
    editor_profile = editor_profile or ENGINES.get(sha)
    if not editor_profile:
        raise EhtaError('the Lua engine of this map is not one this reads (sha256 %s)' % sha[:16])
    base, sections = _sections(engine)
    share = _unmix_key(_at_va(engine, base, sections, editor_profile['share'], editor_profile['share_n']))
    static_part = _at_va(engine, base, sections, editor_profile['static_part'], editor_profile['static_n'])
    hash_key = bytes(a ^ b for a, b in zip(share, static_part))
    aad = (b'WHLC-RSA-PRIVATE-AES-V1' + struct.pack('<I', 2) +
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


def unmix(bytecode, check_back=True):
    from doctor.script import lua_bytecode
    main, whole = lua_bytecode.load(bytecode)
    if not whole:
        raise EhtaError('the Lua chunk has bytes after its main function')
    out = bytearray(bytecode)
    n = 0
    for g in lua_bytecode.walk(main):
        for pc, word in enumerate(g['code']):
            enc = word & 0x3F
            std = OPCODES.get(enc)
            if std is None:
                raise EhtaError('opcode %d is not in the engine table (%s, instruction %d)'
                                % (enc, g.get('source') or 'chunk', pc))
            struct.pack_into('<I', out, g['code_offset'] + 4 * pc, (word & ~0x3F) | std)
            n += 1
    out = bytes(out)
    if check_back and mix(out) != bytecode:
        raise EhtaError('the opcode round-trip does not give the original chunk')
    return out, n


def mix(bytecode):
    from doctor.script import lua_bytecode
    main, whole = lua_bytecode.load(bytecode)
    if not whole:
        raise EhtaError('the Lua chunk has bytes after its main function')
    out = bytearray(bytecode)
    for g in lua_bytecode.walk(main):
        for pc, word in enumerate(g['code']):
            std = word & 0x3F
            enc = INVERSE.get(std)
            if enc is None:
                raise EhtaError('standard opcode %d is not in the engine table' % std)
            struct.pack_into('<I', out, g['code_offset'] + 4 * pc, (word & ~0x3F) | enc)
    return bytes(out)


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
    rsa, engine_receipt = private_key(engine)
    res = {'index': idx, 'lua_modules': {}, 'instructions': 0, 'functions': 0, 'structured_count': 0, 'listed_parts': 0,
           'same_count': None, 'compiled_count': None, 'engine': engine_receipt,
           '7z': {'sha256': hashlib.sha256(file_).hexdigest(), 'members': len(members)}, 'error_list': []}
    for k, fname in enumerate(name_list, 1):
        try:
            raw_data = members.pop(_safe_name(fname))
            raw_bytes, proof = whlc(raw_data, rsa)
            normal, ninst = unmix(raw_bytes)
            del raw_bytes
            m = {'bytecode': normal, 'sha256': hashlib.sha256(normal).hexdigest(), 'instructions': ninst,
                 'whlc': proof['sha256']}
            if do_decompile:
                body_text, st = lua53_decompile.decompile(normal, fname)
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
                eng = plugin_engine(plugin[0])
                info['engine'] = hashlib.sha256(eng).hexdigest()
                info['known_engine'] = info['engine'] in ENGINES
            except EhtaError:
                pass
        return info
    except Exception:
        return None


def plugin_engine(plugin):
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
                    if len(body) >= 2 and body[:2] == b'MZ' and (109 in path or getattr(e, 'id', None) == 109):
                        found.append(body)
        walk(pe.DIRECTORY_ENTRY_RESOURCE.entries, [])
    except Exception as e:
        raise EhtaError('the plugin resources do not read: %s' % e)
    if not found:
        raise EhtaError('the plugin has no engine resource (109)')
    return max(found, key=len)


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
            if plugin is None:
                raise EhtaError('the EHTA block is there, but the plugin PE that carries the engine is not')
            engine = plugin_engine(plugin[0])
            del plugin
        finally:
            d.close()
    finally:
        f.close()
    res = opens(block_entry[0], engine, do_decompile=do_decompile, do_verify=do_verify, progress=progress, log=log)
    del block_entry, engine
    res['origin'] = info
    return res


def _writes(file_path, data_bytes):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    method = 'wb' if isinstance(data_bytes, bytes) else 'w'
    with open(file_path, method, **({} if method == 'wb' else {'encoding': 'utf-8', 'newline': '\n'})) as fh:
        fh.write(data_bytes)


def source(file_path, folder, do_verify=False, progress=None, log=print):
    r = map_own(file_path, do_decompile=True, do_verify=do_verify, progress=progress, log=log)
    s = {'map': file_path, 'out': folder, 'written': [], 'modules': len(r['lua_modules']),
         'functions': r['functions'], 'structured': r['structured_count'], 'listing': r['listed_parts'],
         'instructions': r['instructions'], 'identical': r['same_count'], 'compiled': r['compiled_count'],
         'errors': r['error_list']}
    base = os.path.join(folder, 'ehta')
    idx = {'index': r['index'], 'engine': r['engine'], 'archive': r['7z'],
           'modules': len(r['lua_modules']), 'instructions': r['instructions'],
           'functions': r['functions'], 'structured': r['structured_count'], 'listing': r['listed_parts']}
    p = os.path.join(base, 'index.json')
    _writes(p, json.dumps(idx, ensure_ascii=False, indent=2))
    s['written'].append(os.path.relpath(p, folder))
    receipts = []
    for k, (fname, m) in enumerate(r['lua_modules'].items(), 1):
        details = _safe_name(fname)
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
        rec = {'name': fname, 'sha256': m['sha256'], 'instructions': m['instructions'], 'functions': m.get('functions'),
               'structured': m.get('structured_count'), 'listing': m.get('listed_parts')}
        if 'compiled_ok' in m:
            rec.update(compiled=m['compiled_ok'], same=m['same_count'], verify_error=m.get('reason'))
        receipts.append(rec)
        if progress and k % 50 == 0:
            progress('fonte: %d/%d' % (k, len(r['lua_modules'])))
    rec = {'modules': len(receipts), 'instructions': r['instructions'], 'functions': r['functions'],
           'structured': r['structured_count'], 'listing': r['listed_parts'], 'source_executed': False,
           'engine': r['engine'], 'archive': r['7z'], 'records': receipts}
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
    if s.get('identical') is not None:
        L.append('  compiled again by Lua 5.3: %d of %d functions give the same instructions and constants as the map '
                 '(%d of %d modules compile)' % (s['identical'], s['functions'], s['compiled'], s['modules']))
    if s.get('errors'):
        L.append('  %d module(s) did not open: %s' % (len(s['errors']), s['errors'][0]['err']))
    L.append('The engine is read as bytes and the Lua is only parsed and decompiled: no map code was run.')
    return '\n'.join(L) + '\n'

