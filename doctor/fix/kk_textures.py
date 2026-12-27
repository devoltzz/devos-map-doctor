# Writes the textures the KK platform encrypted (BLX1) back as the plain BLP the game reads.
import os
import shutil

from doctor.fix import unprotect


MAGIC = b'BLX1'


def _nothing(*_a, **_k):
    pass


def _encrypted(a, names):
    out, seen, once = [], set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            once.append(n)
    for n, _bi, d in unprotect._le_many(a, once):
        if d and d[:4] == MAGIC:
            out.append((n, d))
    return out


def _encrypted_names(a, names):
    out, seen, once = [], set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            once.append(n)
    found = []
    for n in once:
        try:
            found.append(a.find(n))
        except Exception:
            found.append(None)
    try:
        a.validate_batch([(r[1], n) for n, r in zip(once, found) if r])
    except Exception:
        pass
    resolvidos = []
    for n, f in zip(once, found):
        if not f:
            continue
        try:
            if a.validate(f[1], n)[0] != 'ok':
                f = a.find_locale(n)
                if not f:
                    continue
            resolvidos.append((n, f[1]))
        except Exception:
            continue
    heads = None
    ctx = getattr(a, '_map_ctx', None)
    usa_lote = False
    if resolvidos and hasattr(a, 'validate_light_batch'):
        if ctx is None:
            usa_lote = True
        else:
            try:
                falta = sum(1 for n, bi in resolvidos if (bi, n) not in ctx.validate_light)
                usa_lote = falta >= max(64, len(resolvidos) // 4)
            except Exception:
                usa_lote = False
    if usa_lote:
        try:
            heads = a.validate_light_batch([(bi, n) for n, bi in resolvidos])
        except Exception:
            heads = None
        if heads is not None and ctx is not None:
            try:
                from doctor.mpq import map_context
                with map_context._LOCK:
                    for (n, bi), res in zip(resolvidos, heads):
                        ctx.store_light_valid((bi, n), res)
            except Exception:
                pass
    for i, (n, bi) in enumerate(resolvidos):
        if heads is not None:
            try:
                st, head = heads[i]
            except Exception:
                st, head = 'invalid', b''
        else:
            try:
                st, head = a.validate_light(bi, n)
            except Exception:
                st, head = 'invalid', b''
        if st == 'ok':
            if len(head) >= 4:
                if head[:4] == MAGIC:
                    out.append(n)
                continue
            fs = a.blocks[bi][2] if bi < len(a.blocks) else 0
            if fs < 4:
                continue
        d = unprotect._read(a, n)
        if d and d[:4] == MAGIC:
            out.append(n)
    return out


def scan(path):
    out = {'files': [], 'count': 0, 'error': None}
    from doctor.models import model_check
    a, err = model_check._open(path)
    if a is None:
        out['error'] = err
        return out
    out['files'] = _encrypted_names(a, model_check._names(a))
    out['count'] = len(out['files'])
    return out


def fix(path_in, path_out, progress=None):
    p = progress or _nothing
    res = {'state': 'failed', 'written': [], 'failed': [], 'checked': 0}
    if os.path.normcase(os.path.abspath(path_in)) == os.path.normcase(os.path.abspath(path_out)):
        res['error'] = 'The output must be a new file.'
        return res
    from doctor.models import blpread
    from doctor.models import model_check
    from doctor.mpq import mpqadd
    p('Reading the map')
    a, err = model_check._open(path_in)
    if a is None:
        res['error'] = err
        return res
    names = model_check._names(a)
    found = _encrypted(a, names)
    if not found:
        res['state'] = 'nothing_to_do'
        return res
    p('Decrypting %d textures' % len(found))
    repl = []
    for name, data in found:
        try:
            plain = blpread.decrypt_blx(data)
            blpread.read_bytes(plain)
            repl.append((name, plain))
        except Exception as e:
            res['failed'].append([name, (str(e) or type(e).__name__)[:80]])
    if not repl:
        res['error'] = 'None of the %d encrypted textures decrypted (%s: %s).' % (
            len(res['failed']), res['failed'][0][0], res['failed'][0][1])
        return res
    part = model_check._part(path_out)
    try:
        p('Writing the new map')
        shutil.copyfile(path_in, part)
        no_room = []
        with unprotect.quiet():
            mpqadd.add_files(part, repl, log=_nothing, no_slot=no_room, grow=list(names))
        if no_room:
            raise RuntimeError('no room in the hash table for %s' % ', '.join(no_room[:5]))
        p('Checking the new map')
        b, err = model_check._open(part)
        if b is None:
            raise RuntimeError(err)
        for name, data in repl:
            if unprotect._read(b, name) != data:
                raise RuntimeError('%s was not read back' % name)
        res['checked'] += unprotect.check_untouched(a, b, names, [n for n, _d in repl])
        del a, b
        os.replace(part, path_out)
    except Exception as e:
        try:
            os.remove(part)
        except OSError:
            pass
        res.update(error='The check of the new map failed (%s).' % (str(e) or type(e).__name__), written=[])
        return res
    res['state'] = 'done'
    res['written'] = [n for n, _d in repl]
    res['lines'] = ['%d textures encrypted by the KK platform were written back as plain BLP, so the game shows them.'
                    % len(repl)]
    if res['failed']:
        res['lines'].append('%d encrypted textures were left as they are: they did not decrypt.' % len(res['failed']))
    return res
