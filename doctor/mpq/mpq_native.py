# Validates and reads the MPQ blocks in native code (native/mpq_blocks, Rust, on threads), including the light head validation in batch and the masked-asset scan without copying the block bytes, when its library is there; what it does not decide, and everything without it, runs in Python.
import ctypes
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import time


HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.normpath(os.path.join(HERE, '..', 'native', 'mpq_blocks'))
DLL = 'mpq_blocks.so' if sys.platform.startswith('linux') else 'mpq_blocks.dll'
VERSION = 3
MIN_VERSION = 2
_LOADED_DLL = [None]
_DLL_VERSION = [0]
_NATIVE_SOUND = [None]

REQUEST = struct.Struct('<IIIIIIQQ')
ANSWER = struct.Struct('<iiqqq8sIIQQQ')
UNDECIDED = object()

FLAG_ENCRYPT = 0x00010000
FLAG_EXISTS = 0x80000000


def _paths():
    out = [os.environ.get('MPQ_NATIVE') or '', os.path.join(HERE, DLL),
           os.path.normpath(os.path.join(HERE, '..', 'cache', 'mpq_blocks', DLL))]
    if getattr(sys, '_MEIPASS', None):
        out.append(os.path.join(sys._MEIPASS, DLL))
    return [p for p in out if p and p != '0']


def _dll():
    if _LOADED_DLL[0] is None:
        _LOADED_DLL[0] = False
        if os.name == 'nt' or sys.platform.startswith('linux'):
            for p in _paths():
                if not os.path.isfile(p):
                    continue
                try:
                    dll = ctypes.CDLL(p)
                    dll.mpqb_versao.restype = ctypes.c_uint32
                    version_num = dll.mpqb_versao()
                    if version_num < MIN_VERSION:
                        continue
                    dll.mpqb_lote.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint64,
                                              ctypes.c_uint64, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
                                              ctypes.c_uint32]
                    dll.mpqb_lote.restype = ctypes.c_int
                    dll.mpqb_solta.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64]
                    dll.mpqb_solta.restype = None
                    for f in (dll.mpqb_inflate, dll.mpqb_setor):
                        f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p,
                                      ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
                        f.restype = ctypes.c_int
                except (OSError, AttributeError):
                    continue
                _LOADED_DLL[0] = dll
                _DLL_VERSION[0] = version_num
                break
    return _LOADED_DLL[0]


def default_threads():
    v = os.environ.get('MPQ_NATIVE_THREADS')
    if v and v.isdigit() and int(v) > 0:
        return int(v)
    return max(1, min(os.cpu_count() or 1, 8))


def _texts():
    from doctor.mpq import mpqread as R
    return R


def validate_text(r):
    R = _texts()
    code_part, sub, a, b, c, pre = r
    if code_part == 1:
        return 'invalid', 'block without the exists flag'
    if code_part == 2:
        return 'invalid', 'data past the end of the file'
    if code_part == 3:
        return 'ok', R.VALID_FOR_GAME_ONLY
    if code_part == 4:
        return 'ok', 'empty'
    if code_part == 5:
        return 'invalid', 'the declared size (%d B) is above the limit of %d MB' % (a, b)
    if code_part == 6:
        return 'uncertain', 'encrypted, single unit, without a name'
    if code_part == 7:
        return 'invalid', 'encrypted without a name: no key makes the sector table start at its own size'
    if code_part == 8:
        return 'uncertain', 'encrypted, uncompressed, without a name and without the start of a known format'
    if code_part == 9:
        return 'ok', 'single unit'
    if code_part == 10:
        return 'invalid', 'single unit with %d B of %d' % (a, b)
    if code_part == 12:
        return 'ok', 'compressed single unit'
    if code_part == 13:
        return 'invalid', 'not compressed with %d B stored for %d' % (a, b)
    if code_part == 14:
        return 'ok', 'not compressed'
    if code_part == 15:
        return 'invalid', 'block smaller than the sector table'
    if code_part == 16:
        return 'invalid', 'the sector table does not start at its own size (%d, expected %d)' % (a, b)
    if code_part == 17:
        return 'invalid', 'sector table out of order'
    if code_part == 18:
        return 'invalid', 'the sector table ends at %d, the block has %d' % (a, b)
    if code_part == 19:
        if sub == 1:
            return 'invalid', 'sector %d has %d B, more than the %d of the file' % (a, b, c)
        if sub == 5:
            return 'invalid', 'sector %d decompresses to %d B, expected %d' % (a, b, c)
        return 'invalid', 'sector %d does not decompress (%s)' % (a, _sector_error(sub, b, pre)[:60])
    if code_part == 20:
        return 'ok', R.VALID_SLACK
    if code_part == 21:
        return 'ok', '%d sector(s)' % a
    return None


def _sector_error(sub, b, pre):
    if sub == 2:
        return 'inflate: the stream gives more than the %d B of the sector' % b
    if sub == 3:
        return 'inflate failed: %s' % pre.hex()
    return 'index out of range'


def read_result(r, bi, data_bytes):
    code_part, sub, a, b, c, pre = r
    if code_part == 0:
        return data_bytes
    if code_part == 1:
        return None
    if code_part == 30:
        raise ValueError('block %d: smaller than the sector table (%d B)' % (bi, a))
    if code_part == 31:
        raise ValueError('block %d: sector table out of order at sector %d (%d > %d)' % (bi, a, b, c))
    if code_part == 32:
        raise ValueError('block %d: sector %d has %d B, more than the file sector (%d)' % (bi, a, b, c))
    if code_part == 33:
        return UNDECIDED
    if code_part == 34:
        raise ValueError('block %d: sector %d goes past the end of the file' % (bi, a))
    if code_part == 35:
        raise ValueError('inflate: the stream gives more than the %d B of the sector' % a)
    if code_part == 36:
        raise ValueError('inflate failed: %s' % pre.hex())
    if code_part == 37:
        raise IndexError('index out of range')
    if code_part == 38:
        raise ValueError('block %d: the uncompressed file (%d B) goes past the end of the MPQ' % (bi, a))
    if code_part == 39:
        raise ValueError('block %d: the declared size (%d B) is above the limit of %d MB' % (bi, a, b))
    return UNDECIDED


class Native(object):
    UNDECIDED = UNDECIDED

    def __init__(self, dll, version_num=None):
        self.dll = dll
        self.version_num = _DLL_VERSION[0] if version_num is None else int(version_num)

    def validate_1(self, a, bi, fname=None, _key=None):
        if not self.serve(a):
            return None
        off, cs, fs, fl = a.blocks[bi]
        method, hash_key = 0, 0
        if fname is not None:
            method = 1
            if fl & FLAG_ENCRYPT:
                from doctor.mpq import mpqread as R
                hash_key, method = R.key_from_name(fname, off, fs, fl), 3
        elif _key is not None:
            hash_key, method = _key & 0xFFFFFFFF, 2
        resp = ctypes.create_string_buffer(ANSWER.size)
        if self.dll.mpqb_lote(0, a.d, len(a.d), a.h.offset, a.sector_size,
                              REQUEST.pack(off, cs, fs, fl, method, hash_key, 0, 0), resp, 1, 1) != 0:
            return None
        r = ANSWER.unpack_from(resp, 0)
        return validate_text((r[0], r[1], r[2], r[3], r[4], r[5][:r[6]]))

    @staticmethod
    def serve(a):
        return type(getattr(a, 'd', None)) is bytes and a.sector_size > 0

    def _call(self, op, a, requested_ones, search_threads):
        k = len(requested_ones)
        buf = b''.join(REQUEST.pack(*p) for p in requested_ones)
        resp = ctypes.create_string_buffer(ANSWER.size * k)
        if self.dll.mpqb_lote(op, a.d, len(a.d), a.h.offset, a.sector_size, buf, resp, k,
                              search_threads or default_threads()) != 0:
            return None
        return [ANSWER.unpack_from(resp, i * ANSWER.size) for i in range(k)]

    def validate_batch(self, a, pairs, search_threads=None, _key=None):
        if not pairs:
            return []
        if not self.serve(a):
            return [None] * len(pairs)
        from doctor.mpq import mpqread as R
        requested_ones = []
        for i, (bi, fname) in enumerate(pairs):
            off, cs, fs, fl = a.blocks[bi]
            method, hash_key = 0, 0
            if fname is not None:
                method = 1
                if fl & FLAG_ENCRYPT:
                    hash_key, method = R.key_from_name(fname, off, fs, fl), 3
            elif _key and i in _key:
                hash_key, method = _key[i] & 0xFFFFFFFF, 2
            requested_ones.append((off, cs, fs, fl, method, hash_key, 0, 0))
        rs = self._call(0, a, requested_ones, search_threads)
        if rs is None:
            return [None] * len(pairs)
        return [validate_text((r[0], r[1], r[2], r[3], r[4], r[5][:r[6]])) for r in rs]

    def read_batch(self, a, requested_ones, search_threads=None):
        if not requested_ones:
            return []
        if not self.serve(a):
            return [UNDECIDED] * len(requested_ones)
        from doctor.mpq import mpqread as R
        out = [UNDECIDED] * len(requested_ones)
        batch, idx = [], []
        for i, (fname, bi, hash_key) in enumerate(requested_ones):
            if bi >= len(a.blocks):
                out[i] = None
                continue
            off, cs, fs, fl = a.blocks[bi]
            if not (fl & FLAG_EXISTS) or bi >= 0xFFFFFFFE:
                out[i] = None
                continue
            if fs == 0:
                out[i] = b''
                continue
            method, k = 0, 0
            if fl & FLAG_ENCRYPT:
                if hash_key is not None:
                    k, method = hash_key & 0xFFFFFFFF, 2
                elif fname is not None:
                    k, method = R.key_from_name(fname, off, fs, fl), 3
                else:
                    continue
            if fs > R.FILE_SIZE_CAP:
                continue
            batch.append((off, cs, fs, fl, method, k, 0, 0))
            idx.append((i, bi))
        if batch:
            rs = self._call(1, a, batch, search_threads)
            if rs is not None:
                for (i, bi), r in zip(idx, rs):
                    data_bytes = b''
                    if r[9]:
                        try:
                            data_bytes = ctypes.string_at(r[9], r[8])
                        finally:
                            self.dll.mpqb_solta(r[9], r[8], r[10])
                    try:
                        out[i] = read_result((r[0], r[1], r[2], r[3], r[4], r[5][:r[6]]), bi, data_bytes)
                    except Exception as e:
                        out[i] = e
        return out

    def read_data(self, a, fname, bi, hash_key=None):
        r = self.read_batch(a, [(fname, bi, hash_key)], search_threads=1)[0]
        if isinstance(r, BaseException):
            raise r
        return r

    def validate_light_batch(self, a, pairs, search_threads=None):
        if self.version_num < 3 or not self.serve(a):
            return None
        if not pairs:
            return []
        out = [None] * len(pairs)
        requested_ones = []
        idx = []
        nb = len(a.blocks)
        for i, (bi, fname) in enumerate(pairs):
            if bi is None or bi >= nb:
                continue
            off, cs, fs, fl = a.blocks[bi]
            if not (fl & FLAG_EXISTS) or bi >= 0xFFFFFFFE:
                continue
            if getattr(a, 'is_malformed', False) and fs >= 0x80000000:
                continue
            if ((a.h.offset + off) & 0xFFFFFFFF) >= len(a.d):
                continue
            method, hash_key = 0, 0
            if fl & FLAG_ENCRYPT:
                if fname is None:
                    continue
                from doctor.mpq import mpqread as R
                try:
                    hash_key, method = R.key_from_name(fname, off, fs, fl), 2
                except Exception:
                    continue
            requested_ones.append((off, cs, fs, fl, method, hash_key, 0, 0))
            idx.append(i)
        if not requested_ones:
            return out
        rs = self._call(2, a, requested_ones, search_threads)
        if rs is None:
            return None
        for i, r in zip(idx, rs):
            code_part, _sub, aa, bb, cc, _pre, _npre, _pad, out_len, ptr, out_cap = r
            data_bytes = b''
            if ptr:
                try:
                    data_bytes = ctypes.string_at(ptr, out_len) if out_len else b''
                finally:
                    self.dll.mpqb_solta(ptr, out_len, out_cap)
            if code_part == -1:
                continue
            if code_part == 0:
                out[i] = ('ok', data_bytes)
            elif code_part == 1:
                out[i] = ('invalid', 'runs past the end of the file')
            elif code_part == 2:
                out[i] = ('invalid', 'smaller than the sector table')
            elif code_part == 3:
                out[i] = ('invalid', 'the sector table does not start at its own size')
            elif code_part == 4:
                out[i] = ('invalid', 'the 1st sector runs past the end of the file')
            elif code_part == 5:
                out[i] = ('invalid', 'the 1st sector does not decompress')
            elif code_part == 6:
                out[i] = ('invalid', 'single unit')
            elif code_part == 20:
                out[i] = ('invalid', 'sector table out of order at sector %d (%d > %d)' % (aa, bb, cc))
            elif code_part == 21:
                out[i] = ('invalid', 'sector %d has %d B, more than the sector size of the file (%d)' % (aa, bb, cc))
            elif code_part == 22:
                out[i] = ('invalid', 'the sector table starts at %d, more than 0x400 past its size (%d)' % (aa, bb))
        return out

    def xor4_batch(self, a, block_list, probe_scan=False, search_threads=None):
        if self.version_num < 3 or not self.serve(a):
            return None
        if not block_list:
            return []
        requested_ones = []
        nb = len(a.blocks)
        for bi in block_list:
            if bi >= nb:
                return None
            off, cs, fs, fl = a.blocks[bi]
            requested_ones.append((off, cs, fs, fl, 0, 0, 0, 0))
        rs = self._call(4 if probe_scan else 3, a, requested_ones, search_threads)
        if rs is None:
            return None
        out = []
        for r in rs:
            code_part, sub, _a, _b, _c, _pre, _npre, _pad, out_len, ptr, out_cap = r
            data_bytes = None
            if ptr:
                try:
                    data_bytes = ctypes.string_at(ptr, out_len) if out_len else b''
                finally:
                    self.dll.mpqb_solta(ptr, out_len, out_cap)
            if code_part == -1:
                out.append(UNDECIDED)
            elif probe_scan:
                out.append((code_part, data_bytes if sub & 1 else None))
            else:
                out.append(code_part)
        return out

    def inflate(self, body, expected):
        out = ctypes.create_string_buffer(expected + 1)
        n = ctypes.c_size_t()
        r = self.dll.mpqb_inflate(bytes(body), len(body), expected, out, expected + 1, ctypes.byref(n))
        if r == 0:
            return out.raw[:n.value]
        if r == 1:
            raise ValueError('inflate: the stream gives more than the %d B of the sector' % expected)
        raise ValueError('inflate failed: %s' % bytes(body[:8]).hex())

    def sector_bytes(self, sector, expected):
        out = ctypes.create_string_buffer(max(expected, len(sector)) + 1)
        n = ctypes.c_size_t()
        r = self.dll.mpqb_setor(bytes(sector), len(sector), expected, out, len(out), ctypes.byref(n))
        if r == 0:
            return out.raw[:n.value]
        if r == -1:
            return UNDECIDED
        if r == 4:
            raise IndexError('index out of range')
        if r == 2:
            raise ValueError('inflate: the stream gives more than the %d B of the sector' % expected)
        body = sector[1:]
        raise ValueError('inflate failed: %s' % bytes(body[:8]).hex())


def load_data():
    if os.environ.get('MPQ_NATIVE') == '0' or sys.platform == 'emscripten':
        return None
    if _NATIVE_SOUND[0] is None:
        dll = _dll()
        _NATIVE_SOUND[0] = Native(dll, _DLL_VERSION[0]) if dll else False
    return _NATIVE_SOUND[0] or None


def _cargo():
    c = shutil.which('cargo')
    if c:
        return c
    c = os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo' + ('.exe' if os.name == 'nt' else ''))
    if os.path.isfile(c):
        return c
    raise SystemExit('mpq_native: cargo not found (Rust: https://rustup.rs)')


def compiles(output, linux=False):
    from doctor.script import jass_native
    os.makedirs(output, exist_ok=True)
    target_dir = os.path.normpath(os.path.join(HERE, '..', 'cache', 'native_target'))
    env = dict(os.environ, CARGO_TARGET_DIR=target_dir)
    done = []
    targets = [(None, 'mpq_blocks.dll' if os.name == 'nt' else 'libmpq_blocks.so', DLL)]
    if linux and os.name == 'nt':
        targets.append(('x86_64-unknown-linux-gnu', 'libmpq_blocks.so', 'mpq_blocks.so'))
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER'] = jass_native._linux_linker(
            os.path.join(target_dir, 'linker'))
    for tgt, fname, dest in targets:
        cmd = [_cargo(), 'build', '--release', '--lib', '--manifest-path', os.path.join(CRATE, 'Cargo.toml')]
        if tgt:
            cmd += ['--target', tgt]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            raise SystemExit('mpq_native: cargo stopped (%s)\n%s%s' % (tgt or 'host', r.stdout, r.stderr))
        origin = os.path.join(target_dir, *([tgt] if tgt else []), 'release', fname)
        shutil.copyfile(origin, os.path.join(output, dest))
        done.append(os.path.join(output, dest))
    return done


EXTENSIONS = ('.w3x', '.w3m', '.w3n', '.mpq')


def _maps(paths):
    for c in paths:
        if os.path.isdir(c):
            for d, family_dirs, fs in os.walk(c):
                family_dirs.sort()
                for f in sorted(fs):
                    if f.lower().endswith(EXTENSIONS):
                        yield os.path.join(d, f)
        else:
            yield c


class python_only(object):
    def __enter__(self):
        from doctor.mpq import mpqread as R
        self.listing = getattr(R, '_NATIVE_SOUND', None)
        if self.listing is not None:
            self.before, self.listing[0] = self.listing[0], False
        return self

    def __exit__(self, *_x):
        if self.listing is not None:
            self.listing[0] = self.before
        return False


def _py_validate(a, bi, fname):
    from doctor.mpq import mpqread as R
    with python_only():
        try:
            return R._validate_block(a, bi, fname)
        except Exception as e:
            return ('EXC', '%s: %s' % (type(e).__name__, e))


def _py_read(a, fname, bi, hash_key):
    with python_only():
        try:
            x = a._read_uncached(fname, bi, hash_key)
        except Exception as e:
            return ('err', type(e).__name__, str(e))
    return ('ok', None if x is None else (len(x), hashlib.sha256(x).hexdigest()))


def _native_read(x):
    if x is UNDECIDED:
        return None
    if isinstance(x, BaseException):
        return ('err', type(x).__name__, str(x))
    return ('ok', None if x is None else (len(x), hashlib.sha256(x).hexdigest()))


_INDEX = [None]


def _names(a):
    from doctor.mpq import mpqread as R
    from doctor.mpq import mpqdoctor
    name_list = set(R.listfile_names(a)) | set(mpqdoctor.PROBES) | {'(listfile)', '(attributes)', '(signature)'}
    if _INDEX[0] is None:
        try:
            from doctor.mpq import mpqnames
            _INDEX[0] = mpqnames.load_big() or False
        except Exception:
            _INDEX[0] = False
    ix = _INDEX[0]
    if ix:
        n = a.hash_n_read
        ha, hb = a.ht[0:4 * n:4], a.ht[1:4 * n:4]
        if ha:
            for i in set(int(x) for x in ix.lookup_batch(ha, hb) if x >= 0):
                name_list.add(ix.fname(i))
    return sorted(name_list)


def check_map(a, nat, search_threads, block_cap=60000, log=print):
    from doctor.mpq import mpqread as R
    nb = len(a.blocks)
    in_use = set()
    for i in range(a.hash_n_read):
        bi = a.ht[4 * i + 3]
        if bi < 0xFFFFFFFE and (bi & R.BLOCK_MASK) < nb:
            in_use.add(bi & R.BLOCK_MASK)
        if bi < nb:
            in_use.add(bi)
    block_list = list(range(nb)) if nb <= block_cap else sorted(in_use)
    pairs = [(bi, None) for bi in block_list]
    name_list = _names(a)
    for n in name_list:
        try:
            es = a.hash_entries(n)
        except Exception:
            continue
        for e in es:
            pairs.append((e[3], n))
    pairs = list(dict.fromkeys(pairs))
    res = {'block_list': nb, 'pairs': len(pairs), 'name_list': len(name_list), 'diff': [], 'undecided': 0}
    R.clear_cache()
    t = time.perf_counter()
    python_result = [_py_validate(a, bi, fname) for bi, fname in pairs]
    res['t_py_validate'] = time.perf_counter() - t
    t = time.perf_counter()
    native_result = nat.validate_batch(a, pairs, search_threads=1)
    res['t_native_validate_1'] = time.perf_counter() - t
    t = time.perf_counter()
    native_valid_n = nat.validate_batch(a, pairs, search_threads=search_threads)
    res['t_native_validate_n'] = time.perf_counter() - t
    for (bi, fname), p, n, n2 in zip(pairs, python_result, native_result, native_valid_n):
        if n != n2:
            res['diff'].append(('validate-threads', bi, fname, repr(n), repr(n2)))
        if n is None:
            res['undecided'] += 1
            continue
        if n != p:
            res['diff'].append(('validate', bi, fname, repr(p), repr(n)))
    res['validate_decided'] = len(pairs) - res['undecided']
    read_count = []
    others = 0
    for (bi, fname), p in zip(pairs, python_result):
        off, cs, fs, fl = a.blocks[bi]
        if fname is None and fl & FLAG_ENCRYPT:
            if not fl & (R.FLAG_IMPLODE | R.FLAG_COMPRESS) or fl & R.FLAG_SINGLE or not fs:
                continue
            nsec = (fs + a.sector_size - 1) // a.sector_size
            ntab = nsec + 1 + (1 if fl & 0x04000000 else 0)
            param_parts = (a.h.offset + off) & 0xFFFFFFFF
            ks = R.detect_sector_keys(a.d[param_parts:param_parts + 8], a.sector_size, ntab * 4)
            if not ks:
                continue
            item = (None, bi, ks[0])
        else:
            item = (fname, bi, None)
        if fname is None and p[0] != 'ok':
            if others >= 2000:
                continue
            others += 1
        read_count.append(item)
    R.clear_cache()
    t = time.perf_counter()
    py_reads = [_py_read(a, *it) for it in read_count]
    res['t_py_read'] = time.perf_counter() - t
    native_reads_n = []
    t = time.perf_counter()
    native_reads_1 = []
    for k in range(0, len(read_count), 256):
        native_reads_1 += [_native_read(x) for x in nat.read_batch(a, read_count[k:k + 256], search_threads=1)]
    res['t_native_read_1'] = time.perf_counter() - t
    t = time.perf_counter()
    for k in range(0, len(read_count), 256):
        native_reads_n += [
            _native_read(x) for x in nat.read_batch(a, read_count[k : k + 256], search_threads=search_threads)
        ]
    res['t_native_read_n'] = time.perf_counter() - t
    bytes_ok = 0
    nd = 0
    for it, p, n, n1 in zip(read_count, py_reads, native_reads_n, native_reads_1):
        if n != n1:
            res['diff'].append(('read-threads', it[1], it[0], repr(n1), repr(n)))
        if n is None:
            nd += 1
            continue
        if n != p:
            res['diff'].append(('read_data', it[1], it[0], repr(p), repr(n)))
        elif p[0] == 'ok' and p[1]:
            bytes_ok += p[1][0]
    res['readings'] = len(read_count)
    res['read_undecided'] = nd
    res['read_bytes'] = bytes_ok
    return res


def verify(paths, search_threads=4, log_path=None, json_path=None, block_cap=60000):
    import json
    from doctor.mpq import mpqread as R
    nat = load_data()
    if nat is None:
        raise SystemExit('mpq_native: no library (build it first)')
    logf = open(log_path, 'a', encoding='utf-8') if log_path else None

    def log(s):
        print(s, flush=True)
        if logf:
            logf.write(s + '\n')
            logf.flush()
    tot = dict(map_list=0, rejected=0, block_list=0, pairs=0, validate_decided=0, undecided=0, readings=0,
               read_undecided=0, read_bytes=0, diff=0)
    sample_times = dict(
        t_py_validate=0.0,
        t_native_validate_1=0.0,
        t_native_validate_n=0.0,
        t_py_read=0.0,
        t_native_read_1=0.0,
        t_native_read_n=0.0,
    )
    per_map = []
    for p in _maps(paths):
        try:
            a = R.Archive(p)
        except Exception as e:
            tot['rejected'] += 1
            log('REFUSED %s: %s' % (p, str(e)[:100]))
            continue
        if not Native.serve(a):
            tot['rejected'] += 1
            log('OUT %s (bytes on disk)' % p)
            continue
        t0 = time.perf_counter()
        r = check_map(a, nat, search_threads, block_cap=block_cap)
        tot['map_list'] += 1
        for k in ('block_list', 'pairs', 'validate_decided', 'undecided', 'readings', 'read_undecided',
                  'read_bytes'):
            tot[k] += r[k]
        for k in sample_times:
            sample_times[k] += r[k]
        tot['diff'] += len(r['diff'])
        log(
            '%s: %d blocks, %d pairs (%d undecided), %d reads (%d undecided, %.1f MB); validate py %.2f s / '
            'native 1 %.2f s / native %d %.2f s; read py %.2f s / native 1 %.2f s / native %d %.2f s; %d DIFF; %.1f s'
            % (
                os.path.relpath(p),
                r['block_list'],
                r['pairs'],
                r['undecided'],
                r['readings'],
                r['read_undecided'],
                r['read_bytes'] / 1e6,
                r['t_py_validate'],
                r['t_native_validate_1'],
                search_threads,
                r['t_native_validate_n'],
                r['t_py_read'],
                r['t_native_read_1'],
                search_threads,
                r['t_native_read_n'],
                len(r['diff']),
                time.perf_counter() - t0,
            )
        )
        for d in r['diff'][:20]:
            log('  DIFF %r' % (d,))
        r['map_path'] = os.path.relpath(p)
        r['diff'] = r['diff'][:50]
        per_map.append(r)
        del a
        R.clear_cache()
    log('TOTAL %s; times %s' % (tot, dict((k, round(v, 2)) for k, v in sample_times.items())))
    if json_path:
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump({'total': tot, 'sample_times': sample_times, 'map_list': per_map}, f, indent=1)
    if logf:
        logf.close()
    return tot['diff']


def measure(paths, thread_list=(1, 4, 8), log=print):
    from doctor.mpq import mpqread as R
    nat = load_data()
    for p in _maps(paths):
        a = R.Archive(p)
        nb = len(a.blocks)
        in_use = sorted(set(a.ht[i * 4 + 3] for i in range(a.hash_n_read)) - {0xFFFFFFFF, 0xFFFFFFFE})
        pairs = [(bi, None) for bi in in_use if bi < nb]
        R.clear_cache()
        t = time.perf_counter()
        with python_only():
            for bi, fname in pairs:
                R._validate_block(a, bi, fname)
        python_time = time.perf_counter() - t
        ln = ['%s: %d blocks; validate py %.2f s' % (os.path.basename(p), len(pairs), python_time)]
        for f in thread_list:
            t = time.perf_counter()
            nat.validate_batch(a, pairs, search_threads=f)
            ln.append('na/%d %.2f s' % (f, time.perf_counter() - t))
        name_list = [n for n in R.listfile_names(a) if a.find(n)]
        read_count = [(n, a.find(n)[1], None) for n in name_list]
        R.clear_cache()
        t = time.perf_counter()
        with python_only():
            for n, bi, _c in read_count:
                try:
                    a._read_uncached(n, bi)
                except Exception:
                    pass
        ln.append('| le %d py %.2f s' % (len(read_count), time.perf_counter() - t))
        for f in thread_list:
            t = time.perf_counter()
            for k in range(0, len(read_count), 512):
                nat.read_batch(a, read_count[k:k + 512], search_threads=f)
            ln.append('na/%d %.2f s' % (f, time.perf_counter() - t))
        log(', '.join(ln))
