# Writes a clean MPQ archive from a set of files.
import bz2
import hashlib
import os
import struct
import sys
import zlib

from doctor.mpq import mpqlib as M
from doctor.mpq import mpqread
from doctor.app import job_progress


FREE = 0xFFFFFFFF
DELETED = 0xFFFFFFFE
F_EXISTS = 0x80000000
F_COMPRESS = 0x00000200


class RebuildError(Exception):
    pass


def _norm(n):
    return n.replace('/', '\\')


def pair(fname):
    n = _norm(fname)
    return M.hashstr(n, 1), M.hashstr(n, 2)


def pack_file(data_bytes, sector_bytes, level, bzip2=False):
    if not data_bytes:
        return b'', 0
    return _join_sectors(_pack_sectors(data_bytes, 0, len(data_bytes), sector_bytes, level, bzip2))


def _pack_sectors(data_bytes, begin, end_pos, sector_bytes, level, bzip2=False):
    pieces = []
    for i in range(begin, end_pos, sector_bytes):
        s = data_bytes[i:min(i + sector_bytes, end_pos)]
        z = b'\x02' + zlib.compress(s, level)
        if bzip2:
            b = b'\x10' + bz2.compress(s, 9)
            if len(b) < len(z):
                z = b
        pieces.append(z if len(z) < len(s) else s)
    return pieces


def _join_sectors(pieces):
    n = len(pieces)
    offs = [4 * (n + 1)]
    for p in pieces:
        offs.append(offs[-1] + len(p))
    return struct.pack('<%dI' % (n + 1), *offs) + b''.join(pieces), F_EXISTS | F_COMPRESS


THREADS = None
THREADS_MAX = 8
IN_FLIGHT_BYTES = 64 << 20
IN_FLIGHT_FILES = 256
CHUNK_BYTES = 1 << 20


def _threads():
    if THREADS is not None:
        return max(0, int(THREADS))
    if sys.platform == 'emscripten':
        return 0
    try:
        import concurrent.futures
    except ImportError:
        return 0
    return max(0, min(THREADS_MAX, (os.cpu_count() or 1) - 1))


def pack_in_order(item_entries, sector_bytes, level, bzip2=False):
    n = _threads()
    if n < 2:
        for hash_key, d in item_entries:
            body, fl = pack_file(d, sector_bytes, level, bzip2)
            yield hash_key, d, body, fl
        return
    import collections
    from concurrent.futures import ThreadPoolExecutor
    step_size = max(1, CHUNK_BYTES // sector_bytes) * sector_bytes
    work_queue = collections.deque()
    in_flight = [0]

    def out_path():
        hash_key, d, pieces = work_queue.popleft()
        in_flight[0] -= len(d)
        if not d:
            return hash_key, d, b'', 0
        all_entries = []
        for f in pieces:
            all_entries.extend(f.result())
        body, fl = _join_sectors(all_entries)
        return hash_key, d, body, fl
    pool = ThreadPoolExecutor(max_workers=n, thread_name_prefix='pack_file')
    try:
        for hash_key, d in item_entries:
            pieces = [pool.submit(_pack_sectors, d, i, min(i + step_size, len(d)), sector_bytes, level, bzip2)
                      for i in range(0, len(d), step_size)] if d else []
            work_queue.append((hash_key, d, pieces))
            in_flight[0] += len(d)
            while work_queue and (in_flight[0] > IN_FLIGHT_BYTES or len(work_queue) > IN_FLIGHT_FILES):
                yield out_path()
        while work_queue:
            yield out_path()
    finally:
        for _c, _d, pieces in work_queue:
            for f in pieces:
                f.cancel()
        pool.shutdown(wait=True)


class _BlockWriter:
    def __init__(self, output, map_header):
        self.output, self.tmp = output, output + '.tmp'
        self.fh = open(self.tmp, 'wb')
        self.base = len(map_header)
        self.n = 0
        self.fh.write(map_header)
        self.fh.write(bytes(32))

    def place(self, body):
        pos = 32 + self.n
        self.fh.write(body)
        self.n += len(body)
        return pos

    def on_close(self, sector_shift, hash_vals, block_vals, hm, nblocks):
        hash_pos = 32 + self.n
        block_pos = hash_pos + 16 * hm
        total = block_pos + 16 * nblocks
        self.fh.write(M.encrypt(hash_vals, M.HASH_TABLE_KEY))
        self.fh.write(M.encrypt(block_vals, M.BLOCK_TABLE_KEY))
        self.fh.seek(self.base)
        self.fh.write(struct.pack('<4sIIHHIIII', b'MPQ\x1a', 32, total, 0, sector_shift, hash_pos, block_pos, hm,
                                  nblocks))
        self.fh.close()
        os.replace(self.tmp, self.output)

    def abandon(self):
        self.fh.close()
        try:
            os.remove(self.tmp)
        except OSError:
            pass


def rebuild(
    entry,
    output,
    name_list,
    replacements=None,
    new_ones=None,
    to_remove=(),
    sector_shift=3,
    level=6,
    listfile=True,
    log=print,
    hash_factor=1,
    transform=None,
):
    replacements ={_norm(k): v for k, v in (replacements or {}).items()}
    new_ones = {_norm(k): v for k, v in (new_ones or {}).items()}
    to_remove = {_norm(n) for n in to_remove}
    remover_baixo = {n.lower() for n in to_remove}
    a = mpqread.Archive(entry)
    hn = a.hash_n
    hn_read = a.hash_n_read
    known = {}
    for n in list(name_list) + list(replacements) + list(new_ones) + list(to_remove) + ['(listfile)', '(attributes)',
                                                                              '(signature)']:
        n = _norm(n)
        known.setdefault(pair(n), n)
    ht = [tuple(a.ht[i * 4:i * 4 + 4]) for i in range(hn_read)]
    live = [i for i in range(hn_read) if a.exists(ht[i][3] & mpqread.BLOCK_MASK)]
    live_set = set(live)
    dead = sum(1 for i in range(hn_read) if ht[i][3] not in (0xFFFFFFFF, 0xFFFFFFFE) and i not in live_set)
    if dead:
        log('warning: %d hash entries point to a block that does not exist (the game does not read them): out' % dead)
    clusters = {}
    for i in live:
        clusters.setdefault((ht[i][0], ht[i][1]), []).append(i)
    keep = {}
    dropped = set()
    decoys = []
    for hash_key, slots in clusters.items():
        fname = known.get(hash_key)
        if fname is not None and fname.lower() in remover_baixo:
            dropped.update(slots)
            continue
        if len(slots) == 1:
            keep[slots[0]] = fname
            continue
        if fname is not None:
            r = a.find_locale(fname)
            if r is None:
                live_ones = [s for s in slots if a.exists(ht[s][3] & mpqread.BLOCK_MASK)]
                neutrals = [s for s in live_ones if (ht[s][2] & 0xFFFFFF) == 0]
                if not live_ones:
                    raise RebuildError('%s: none of the %d entries of the name points to a block that exists'
                                       % (fname, len(slots)))
                r = ((neutrals or live_ones)[-1],)
            chosen = r[0]
        else:
            neutrals = [s for s in slots if (ht[s][2] & 0xFFFFFF) == 0]
            if len(neutrals) > 1:
                flags0_only = [s for s in neutrals if (ht[s][2] >> 24) == 0]
                neutrals = flags0_only if len(flags0_only) == 1 else neutrals
            if len(neutrals) != 1:
                raise RebuildError(
                    'hash pair %08x/%08x without a name, %d entries and %d neutral: cannot tell which one the game '
                    'opens' % (hash_key[0], hash_key[1], len(slots), len(neutrals))
                )
            chosen = neutrals[0]
        keep[chosen] = fname
        for s in slots:
            if s != chosen:
                dropped.add(s)
                decoys.append((fname or '%08x/%08x' % hash_key, s))
    pair_slot = dict(((ht[s][0], ht[s][1]), s) for s in keep)
    for origin in (new_ones, replacements):
        for n in sorted(origin):
            s = pair_slot.get(pair(n))
            if s is None or keep[s] == n:
                continue
            if keep[s] is None:
                keep[s] = n
            replacements[keep[s]] = origin.pop(n)
    missing_items = [n for n in to_remove if not any((known.get((ht[i][0], ht[i][1])) or '').lower() == n.lower()
                                                     for i in live)]
    if missing_items:
        log('warning: names to remove that the map does not have: %s' % missing_items)
    def content_of(slot, fname):
        if fname is not None and fname in replacements:
            return replacements[fname]
        bi = ht[slot][3] & mpqread.BLOCK_MASK
        fl = a.blocks[bi][3]
        hash_key = None
        if fl & mpqread.FLAG_ENCRYPT and fname is None:
            hash_key = a.unnamed_key(bi)
            if hash_key is None:
                raise RebuildError(
                    'slot %d: block %d is ENCRYPTED and has no known name (the key is the hash of the name)'
                    % (slot, bi)
                )
        try:
            d = a.read(fname if fname is not None else '__unnamed__', bi=bi, hash_key=hash_key)
        except (ValueError, struct.error) as e:
            raise RebuildError('slot %d (%s): block %d did not read (%s)' % (slot, fname, bi, e))
        if d is None:
            raise RebuildError('slot %d (%s): block %d could not be read' % (slot, fname, bi))
        return transform(bi, d) if transform else d

    already_present = sorted(n for n in new_ones if n in keep.values())
    if already_present:
        raise RebuildError('new file(s) that the map already has (use trocar): %s' % already_present)
    replacements_without_target = [n for n in replacements if n not in keep.values()]
    for n in replacements_without_target:
        new_ones[n] = replacements[n]
    k = hash_factor
    if k < 1 or k & (k - 1):
        raise RebuildError('fator_hash must be a power of 2: %r' % (k,))
    needs_work = len(new_ones) + (1 if listfile and '(listfile)' not in keep.values() else 0)
    if hn * k - k * len(keep) < needs_work:
        free_slots = sum(
            1 for s in range(hn) if s < hn_read and ht[s][3] == FREE and s not in dropped and s not in keep
        )
        reaches = (hn - len(keep)) * 4 > hn
        if not reaches and not free_slots:
            raise RebuildError('hash table: no free entry in the original for the %d new files' % needs_work)
        while ((hn * k - k * len(keep) - needs_work < hn * k // 4) if reaches else (k * free_slots < 2 * needs_work)):
            k *= 2
        log('hash table: factor %d -> %d (%d new files, %d kept, %d entries in the original)'
            % (hash_factor, k, needs_work, len(keep), hn))
    hm = hn * k

    def status(s):
        if s in keep:
            return ('alive', s)
        if s < hn_read and ht[s][3] == FREE and s not in dropped:
            return 'free'
        return 'deleted'

    tab = [status(j % hn) for j in range(hm)]
    live_pairs = {(ht[s][0], ht[s][1]) for s in keep}
    new_slots = {}

    def place(fname):
        hA, hB = pair(fname)
        if (hA, hB) in live_pairs:
            raise RebuildError('new %s already exists in the map (use trocar)' % fname)
        i0 = M.hashstr(fname, 0) & (hm - 1)
        for p in range(hm):
            i = (i0 + p) & (hm - 1)
            if tab[i] in ('free', 'deleted'):
                tab[i] = ('new', fname)
                new_slots[fname] = i
                live_pairs.add((hA, hB))
                return
        raise RebuildError('hash table full for %s (larger fator_hash needed)' % fname)

    for fname in new_ones:
        place(fname)
    new_content = dict(new_ones)
    if listfile:
        lst = sorted(set(n for n in list(keep.values()) + list(new_ones) if n and n not in
                         ('(listfile)', '(attributes)', '(signature)')))
        lst_data = ('\r\n'.join(lst) + '\r\n').encode('utf-8', 'surrogateescape')
        slot_lst = next((s for s, n in keep.items() if n == '(listfile)'), None)
        if slot_lst is None:
            place('(listfile)')
            new_content['(listfile)'] = lst_data
    else:
        slot_lst = lst_data = None
    sector_bytes = 512 << sector_shift
    off = a.h.offset
    map_header = a.d[:off]
    block_list = []
    order = sorted([(s, ('v', s)) for s in keep] + [(j, ('n', n)) for n, j in new_slots.items()])
    new_bi = {}

    def size_of_entry(hash_key):
        if hash_key[0] == 'n':
            return len(new_content[hash_key[1]])
        fname = keep[hash_key[1]]
        if hash_key[1] == slot_lst:
            return len(lst_data)
        if fname is not None and fname in replacements:
            return len(replacements[fname])
        return a.blocks[ht[hash_key[1]][3] & mpqread.BLOCK_MASK][2]
    weight = sum(size_of_entry(c) for _s, c in order) // 1024 or 1
    done = 0
    summary = {}
    g = _BlockWriter(output, map_header)

    def read_count():
        for _slot, hash_key in order:
            if hash_key[0] == 'v':
                d = content_of(hash_key[1], keep[hash_key[1]])
                if hash_key[1] == slot_lst:
                    d = lst_data
            else:
                d = new_content[hash_key[1]]
            yield hash_key, d
    try:
        with job_progress.stage('compress_scope'):
            for hash_key, d, body, fl in pack_in_order(read_count(), sector_bytes, level):
                new_bi[hash_key] = len(block_list)
                block_list.append((g.place(body), len(body), len(d), fl if body else F_EXISTS))
                summary[hash_key] = (hashlib.sha256(d).digest(), len(d))
                done += len(d)
                del d, body
                job_progress.avanca(done // 1024, weight)
    except BaseException:
        g.abandon()
        raise
    hash_vals = []
    for t in tab:
        if t == 'free':
            hash_vals += [FREE, FREE, 0xFFFFFFFF, FREE]
        elif t == 'deleted':
            hash_vals += [FREE, FREE, 0xFFFFFFFF, DELETED]
        elif t[0] == 'alive':
            hash_vals += [ht[t[1]][0], ht[t[1]][1], 0, new_bi[('v', t[1])]]
        else:
            hA, hB = pair(t[1])
            hash_vals += [hA, hB, 0, new_bi[('n', t[1])]]
    block_vals = []
    for b in block_list:
        block_vals += list(b)
    g.on_close(sector_shift, hash_vals, block_vals, hm, len(block_list))
    details = {
        'entry': entry,
        'output': output,
        'file_set': len(block_list),
        'deleted_slots': len(dropped),
        'decoys': decoys,
        'removed': sorted(n for n in to_remove if n.lower() not in {f.lower() for f in missing_items}),
        'replaced': sorted(n for n in replacements if n in keep.values()),
        'new_ones': sorted(new_ones),
        'bytes': os.path.getsize(output),
        'sector_bytes': sector_bytes,
        'hash_n': hm,
    }
    b = mpqread.Archive(output)
    error_list = []
    done = 0
    with job_progress.stage('reread_scope'):
        for _slot, hash_key in order:
            fname = keep[hash_key[1]] if hash_key[0] == 'v' else hash_key[1]
            expected_len, n_expected = summary[hash_key]
            bi = new_bi[hash_key]
            d = b.read(fname if fname else '__unnamed__', bi=bi)
            if d is None or hashlib.sha256(d).digest() != expected_len:
                error_list.append('%s (%s): differs when read back' % (fname, hash_key))
            if fname:
                r = b.find(fname)
                if r is None or r[1] != bi:
                    error_list.append('%s: the probe does not find block %d' % (fname, bi))
            done += n_expected
            job_progress.avanca(done // 1024, weight)
    for i in range(b.h.hash_n):
        hA, hB, bl, bi = b.ht[i * 4:i * 4 + 4]
        if bi < len(b.blocks) and bl != 0:
            error_list.append('slot %d: locale/platform %08x' % (i, bl))
    for n in to_remove:
        if b.find(n) is not None:
            error_list.append('%s: still in the map' % n)
    details['error_list'] = error_list
    log('rebuilt: %s -> %s: %d files (%d replaced, %d new), %d entries deleted (%d decoys, %d requested); '
        'hash table %d (%dx); %d B; check: %s' % (
            os.path.basename(entry), os.path.basename(output), len(block_list), len(details['replaced']), len(new_ones),
            len(dropped), len(decoys), len(details['removed']), hm, k, details['bytes'],
            'all read back identical' if not error_list else '%d ERRORS' % len(error_list)))
    for e in error_list[:10]:
        log('   ERROR: %s' % e)
    return details


def write_mpq(output, file_set, map_header=b'', sector_shift=3, level=6, listfile=True, bzip2=False, dedup=False):
    file_set = dict((_norm(n), d) for n, d in file_set.items())
    if listfile:
        lst = sorted((n for n in file_set if n not in ('(listfile)', '(attributes)', '(signature)')),
                     key=lambda n: (n.lower(), n))
        file_set['(listfile)'] = ('\r\n'.join(lst) + '\r\n').encode('utf-8', 'surrogateescape')
    file_set.pop('(attributes)', None)
    sector_bytes = 512 << sector_shift
    hm = 16
    while hm < 2 * len(file_set):
        hm <<= 1
    tab = [None] * hm
    for fname in sorted(file_set, key=lambda n: (n.lower(), n)):
        i0 = M.hashstr(fname, 0) & (hm - 1)
        for p in range(hm):
            i = (i0 + p) & (hm - 1)
            if tab[i] is None:
                tab[i] = fname
                break
    block_list = []
    bi = {}
    by_content = {}
    map_header = bytes(map_header)
    if map_header and len(map_header) % 0x200:
        map_header += b'\0' * (0x200 - len(map_header) % 0x200)
    g = _BlockWriter(output, map_header)

    def to_write():
        nb = 0
        for fname in sorted(file_set, key=lambda n: (n.lower(), n)):
            d = file_set[fname]
            if dedup and d:
                hash_key = hashlib.sha256(d).digest()
                if hash_key in by_content:
                    bi[fname] = by_content[hash_key]
                    continue
                by_content[hash_key] = nb
            bi[fname] = nb
            nb += 1
            yield fname, d
    try:
        for _name, d, body, fl in pack_in_order(to_write(), sector_bytes, level, bzip2):
            block_list.append((g.place(body), len(body), len(d), fl if body else F_EXISTS))
    except BaseException:
        g.abandon()
        raise
    hash_vals = []
    for fname in tab:
        if fname is None:
            hash_vals += [FREE, FREE, 0xFFFFFFFF, FREE]
        else:
            hA, hB = pair(fname)
            hash_vals += [hA, hB, 0, bi[fname]]
    block_vals = [v for b in block_list for v in b]
    g.on_close(sector_shift, hash_vals, block_vals, hm, len(block_list))
    b = mpqread.Archive(output)
    error_list = [n for n, d in file_set.items() if b.read(n) != d]
    return {'file_set': len(file_set), 'bytes': os.path.getsize(output), 'error_list': error_list, 'hash_n': hm,
            'block_list': len(block_list)}


def report_leftovers(cat, included):
    return (
        'from the dictionary (%d names outside the closure): %d decoys the game does not read, %d over the data of a map file, %d '
        'empty, %d with content of another type (the `.w3x` that is a model), %d without a block; %d art leftovers %s'
        % (
            sum(
                cat[k]
                for k in ('invalid_decoy', 'alias_decoy', 'empty_decoy', 'wrong_type_decoy', 'no_block', 'leftovers')
            ),
            cat['invalid_decoy'],
            cat['alias_decoy'],
            cat['empty_decoy'],
            cat['wrong_type_decoy'],
            cat['no_block'],
            cat['leftovers'],
            '(included: --leftovers)' if included else '(left out; --leftovers adds them)',
        )
    )

