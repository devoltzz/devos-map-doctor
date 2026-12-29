# Diagnoses a map, removes its protection and prepares it for the World Editor.
import collections
import contextlib
import io
import os
import re
import shutil
import struct
import sys
import tempfile

from doctor.mpq import mpqlib as M
from doctor.mpq import mpqread
from doctor.mpq import mpqdoctor
from doctor.mpq import mpqnames
from doctor.mpq import mpqadd
from doctor.app import job_progress
from doctor.mpq import mpq_rebuild
from doctor.fix import editor_prep
from doctor.fix import object_ids
from doctor.mpq import sprotect_fix
from doctor.fix import inflated_counts
from doctor.fix import doodads
from doctor.fix import duplicate_textures
from doctor.triggers import wtg_triggers
from doctor.mpq import ntfs_undo
from doctor.data import slk_patch
from doctor.mpq import kk_came
from doctor.mpq import kk_ehta
from doctor.mpq import kk_japiw
from doctor.mpq import w3xe
from doctor.mpq import xw3x
from doctor.fix import platform_seal

HERE = os.path.dirname(os.path.abspath(__file__))
KK = os.path.normpath(os.path.join(HERE, '..', 'kk'))

FREE, DELETED = 0xFFFFFFFF, 0xFFFFFFFE
MASK = mpqread.BLOCK_MASK
SPECIAL_FILES = ('(listfile)', '(attributes)', '(signature)')
EDITOR_FILES = ('war3map.wtg', 'war3map.wct', 'war3map.w3r', 'war3map.w3c', 'war3mapUnits.doo')
OBJECT_IDS_FILES = tuple('war3map.' + e for e, _n, _t in object_ids.TYPES) + ('war3map.j', 'scripts\\war3map.j')
HEADER_MARKS = {0x504F7856: 'vexorian', 0x00200102: 'w3p', 0x2E324750: 'pg2', 0x6F725053: 'sprotect'}
EDITOR_BLOCKERS = (
    'read_only',
    'fake_header',
    'missing_hm3w',
    'virtual_tables',
    'sprotect',
    'kk_encrypted',
    'w3xe',
    'xw3x',
    'scrambled_ids',
    'locale_decoy',
    'inflated_counts',
    'invalid_doodad',
    'unreadable_tables',
    'script_kkwe',
    'script_j2b',
)
BUTTON3_ONLY = ('inflated_counts', 'invalid_doodad', 'script_kkwe', 'script_j2b', 'lua_wc3fuscator', 'lua_layers')
LUA_ROUTE_ONLY = ('ydwe_qimp',)
LIMIT_ONLY = ('jrp1', 'came_kept')
ONLY_ART = ('xor_art', 'webp_art')
EDITOR_SCRIPTS = ('jass', 'lua', 'kkwe', 'j2b')
TEXTS_NOT_BACK = ('the texts the platform DLL fills in at startup did not come back into the script, so the '
                  'triggers show the table reads instead')
DATA_ONLY = ('slk_file_column', 'slk_levels', 'slk_coluna_desconhecida', 'slk_buttonpos', 'fdf_stray_comment',
             'slk_id_list', 'slk_quoted_numbers', 'w3i_graphics_mode')
SLK_CODE = {'file_column': 'slk_file_column', 'levels': 'slk_levels', 'unknown_columns': 'slk_coluna_desconhecida',
            'buttonpos': 'slk_buttonpos', 'fdf_comment': 'fdf_stray_comment', 'id_lists': 'slk_id_list',
            'quoted_numbers': 'slk_quoted_numbers', 'graphics_lock': 'w3i_graphics_mode'}


def _nothing(*_a, **_k):
    pass


def step_on(options, hash_key):
    if options is None:
        return True
    if hash_key.startswith('data:') and options.get('dados:' + hash_key[5:], True) is False:
        return False
    return options.get(hash_key, True) is not False


def steps(diag):
    code_part = set(x['code'] for x in diag.get('protections') or [])
    platform = 'platform_signature' in code_part
    mpq = (
        code_part
        - set(BUTTON3_ONLY)
        - set(DATA_ONLY)
        - set(LUA_ROUTE_ONLY)
        - set(LIMIT_ONLY)
        - set(['platform_signature'])
        - set(ONLY_ART)
    )
    ids = next((x for x in diag.get('protections') or [] if x['code'] == 'scrambled_ids'), None)
    ed = (diag.get('editor') or {}).get('status')
    out = []

    def place(action_code, hash_key, applies, locked=False, reason=None, default_on=True):
        out.append({'action_code': action_code, 'hash_key': hash_key, 'applies': bool(applies), 'locked': bool(locked),
                    'reason': reason if (locked or not applies) else None, 'default_on': bool(default_on and applies)})

    place('fix', 'mpq', mpq, reason=None if mpq else 'no_protection')
    came = 'kk_came' in code_part
    place('fix', 'jrp_open', came, reason=None if came else 'no_came')
    place('fix', 'keep_platform_data', came, reason=None if came else 'no_came', default_on=False)
    ehta = 'ehta' in code_part
    place('fix', 'ehta_lua', ehta, reason=None if ehta else 'no_ehta')
    place('fix', 'platform', platform, reason=None if platform else 'without_seal')
    xa = 'xor_art' in code_part
    place('fix', 'xor_art', xa, reason=None if xa else 'no_xor')
    use_webp = 'webp_art' in code_part or came
    place('fix', 'webp_art', use_webp, reason=None if use_webp else 'no_webp')
    place(
        'fix', 'fake_list', mpq and 'fake_files' in code_part, reason=None if 'fake_files' in code_part else 'no_fakes'
    )
    xm = 'xm_package' in code_part
    place('fix', 'xm_unpack', xm, reason=None if xm else 'no_package')
    place('fix', 'xm_keep_package', xm, reason=None if xm else 'no_package', default_on=False)
    xs = 'xm_loose' in code_part
    place('fix', 'xm_open', xs, reason=None if xs else 'no_package')
    place('fix', 'xm_script', xm or xs, reason=None if xm or xs else 'no_package')
    sealed_copy = 'jrp1' in code_part and 'kk_came' not in code_part
    place('fix', 'lua_reforged', diag.get('lua_engine') and not sealed_copy,
          reason='jrp1_sealed' if sealed_copy else (None if diag.get('lua_engine') else 'no_lua'),
          default_on='ydwe_qimp' in code_part)
    place('fix', 'listing', mpq and not has_virtual_tables(diag), reason=None if mpq else 'no_protection')
    place('fix', 'ids', ids and ids.get('fixable'), reason=None if ids else 'no_ids')
    for problem in slk_patch.PROBLEMS:
        present = SLK_CODE[problem] in code_part
        place('fix', 'data:' + problem, present, reason=None if present else 'tables_ok')
    needs_work = ed == 'needs_work' or bool(code_part & set(DATA_ONLY))
    blocks_editor = code_part & set(EDITOR_BLOCKERS)
    place(
        'editor',
        'unprotection',
        blocks_editor,
        locked=True,
        reason='editor_requires' if blocks_editor else 'no_protection',
    )
    script = diag.get('script')
    place('editor', 'script_restore', script in ('kkwe', 'j2b'), locked=True,
          reason='editor_requires' if script in ('kkwe', 'j2b') else 'not_compiled')
    place('editor', 'editor_only_files', ed == 'needs_work', locked=True, reason='editor_requires' if ed == 'needs_work'
          else 'editor_is_ready')
    for code, hash_key in (('inflated_counts', 'inflated_counts'), ('invalid_doodad', 'invalid_doodads')):
        place(
            'editor',
            hash_key,
            code in code_part,
            locked=True,
            reason='editor_crashes' if code in code_part else 'not_needed',
        )
    for hash_key in ('gui_triggers', 'script_objects', 'safe_units'):
        place('editor', hash_key, ed == 'needs_work', reason=None if ed == 'needs_work' else 'editor_is_ready')
    identical = bool((diag.get('editor') or {}).get('duplicate_textures'))
    place('editor', 'duplicate_textures', identical, reason=None if identical else 'no_identical', default_on=False)
    is_soup = bool(diag.get('names_obfuscated'))
    place('editor', 'readable_names', is_soup, reason=None if is_soup else 'not_obfuscated')
    for problem in slk_patch.PROBLEMS:
        present = SLK_CODE[problem] in code_part
        place('editor', 'data:' + problem, present and needs_work, reason=None if present else 'tables_ok')
    return out


EXTRAS = (
    'slk_objects',
    'attributes',
    'game_overrides',
    'graphics_modes',
    'models',
    'model_names',
    'portraits',
    'data_pointers',
    'kk_textures',
    'disabled_icons',
    'console_sides',
    'uabi',
    'preload',
    'single_player',
    'card',
    'translation',
    'requirements',
    'model_paths',
    'fdf',
    'null_handles',
    'minify',
    'strip_indent',
    'comment_blocks',
    'shrink_models',
    'shrink',
    'lobby_image',
)


def apply_extras(entry, output, extras, progress=None):
    p = progress or _nothing
    out = {'reports': {}, 'failures': {}, 'output': None}
    if _same_file(entry, output):
        out['failures']['output'] = 'the output is the input itself: the original is never written'
        return out
    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_extras_')
    src = entry
    try:
        for i, extra in enumerate(EXTRAS):
            param = (extras or {}).get(extra)
            if not param:
                continue
            p('extra_' + extra)
            t = os.path.join(tmp, '%d_%s%s' % (i, extra, os.path.splitext(entry)[1] or '.w3x'))
            try:
                with quiet(), job_progress.stage(extra):
                    if extra == 'attributes':
                        from doctor.fix import attributes_check
                        details = attributes_check.fix(src, t, p)
                    elif extra == 'game_overrides':
                        from doctor.port import game_files
                        details = game_files.fix(src, t, p, scope='identical' if param == 'identical' else 'all')
                    elif extra == 'graphics_modes':
                        from doctor.fix import gfx_modes
                        details = gfx_modes.fix(src, t, p, modes=param if isinstance(param, (list, tuple)) else None)
                    elif extra == 'requirements':
                        from doctor.fix import requirement_check
                        details = requirement_check.fix(src, t, p)
                    elif extra == 'model_paths':
                        from doctor.fix import model_paths
                        details = model_paths.fix(src, t, p)
                    elif extra == 'fdf':
                        from doctor.fix import fdf_lint
                        details = fdf_lint.fix(src, t, p)
                    elif extra == 'slk_objects':
                        from doctor.fix import slk_objects
                        if getattr(sys, 'frozen', False) and slk_objects.game_of(src)[0]:
                            from doctor.data import wc3_versions
                            wc3_versions.ensure(lambda s: None)
                        details = slk_objects.fix(src, t, p)
                    elif extra == 'lobby_image':
                        from doctor.fix import lobby_image
                        details = lobby_image.fix(src, t, p, image=param if isinstance(param, str) else None)
                    elif extra == 'shrink_models':
                        from doctor.fix import mdx_optimize
                        details = mdx_optimize.optimize_map(src, t, dict(param if isinstance(param, dict) else {},
                                                                         compact=not (extras or {}).get('shrink')), p)
                    elif extra == 'null_handles':
                        from doctor.fix import handle_nulls
                        details = handle_nulls.fix(src, t, p)
                    elif extra == 'minify':
                        from doctor.fix import jass_minify
                        details = jass_minify.fix(src, t, p)
                    elif extra == 'models':
                        from doctor.models import model_check
                        details = model_check.fix(src, t, None, p)
                    elif extra == 'model_names':
                        from doctor.fix import model_names
                        details = model_names.fix(src, t, p)
                    elif extra == 'portraits':
                        from doctor.models import model_check
                        details = model_check.fix(src, t, None, p, model_check.portrait_what(param))
                    elif extra == 'data_pointers':
                        from doctor.fix import data_pointers
                        details = data_pointers.fix(src, t, p)
                    elif extra == 'kk_textures':
                        from doctor.fix import kk_textures
                        details = kk_textures.fix(src, t, p)
                    elif extra == 'disabled_icons':
                        from doctor.fix import disabled_icons
                        details = disabled_icons.fix(src, t, p)
                    elif extra == 'console_sides':
                        from doctor.models import reforged_texture
                        details = reforged_texture.console_fix(src, t, p)
                    elif extra == 'uabi':
                        from doctor.fix import uabi_runtime
                        details = uabi_runtime.fix(src, t)
                    elif extra == 'preload':
                        from doctor.fix import early_preload
                        details = early_preload.fix(src, t, p)
                    elif extra == 'single_player':
                        from doctor.fix import single_player
                        details = single_player.unlock(src, t)
                    elif extra == 'card':
                        from doctor.viewers import map_card
                        details = map_card.write(src, t, param)
                    elif extra == 'translation':
                        from doctor.translation import translation_io

                        details = translation_io.import_(
                            src,
                            param,
                            t,
                            None,
                            bool((extras or {}).get('translation_keep')),
                            (extras or {}).get('translation_layers') or None,
                        )
                    elif extra == 'comment_blocks':
                        from doctor.fix import ai_notice
                        details = ai_notice.fix(src, t, p)
                    elif extra == 'strip_indent':
                        from doctor.fix import script_indent
                        details = script_indent.fix(src, t, compact=not (extras or {}).get('shrink'))
                    else:
                        from doctor.fix import shrink
                        details = shrink.shrink(src, t, dict({'encoder': 'fast'}, **(param if isinstance(param, dict)
                                                                                     else {})), p)
                if (details or {}).get('state') == 'nothing' and not os.path.isfile(t):
                    details = dict(details, state='nothing_to_do', lines=[details.get('reason')])
                if (details or {}).get('state') in ('nothing_to_do', 'nothing_to_apply') and not os.path.isfile(t):
                    out['reports'][extra] = details
                    continue
                if (details or {}).get('state') in ('failed', 'refused') or not os.path.isfile(t):
                    raise RuntimeError(
                        (details or {}).get('message')
                        or (details or {}).get('error')
                        or (details or {}).get('reason')
                        or 'nothing was written'
                    )
                out['reports'][extra] = details
                src = t
            except (Exception, SystemExit) as e:
                out['failures'][extra] = _error(e)
        if src != entry:
            shutil.copyfile(src, output)
            out['output'] = output
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def left_out_on_purpose(codes, options):
    out = set(SLK_CODE[x] for x in slk_patch.PROBLEMS if not step_on(options, 'data:' + x))
    if not step_on(options, 'mpq'):
        out |= set(codes) - set(BUTTON3_ONLY) - set(DATA_ONLY) - set(ONLY_ART)
    for arte in ONLY_ART:
        if not step_on(options, arte):
            out |= set(codes) & set([arte])
    if not step_on(options, 'ids'):
        out.add('scrambled_ids')
    if not step_on(options, 'fake_list'):
        out.add('fake_files')
    return out


def has_virtual_tables(diag):
    return 'virtual_tables' in set(x['code'] for x in diag.get('protections') or [])


class _Record(io.TextIOBase):
    def __init__(self):
        super().__init__()
        self.pieces = []

    def write(self, s):
        self.pieces.append(s)
        return len(s)

    def reconfigure(self, **_k):
        pass

    def body_text(self):
        return ''.join(self.pieces)


@contextlib.contextmanager
def quiet(reg=None):
    reg = _Record() if reg is None else reg
    old_streams = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = reg
    try:
        yield reg
    finally:
        sys.stdout, sys.stderr = old_streams


def _read(a, fname):
    try:
        r = a.find_locale(fname) if mpqnames._find_cached(a, fname) else None
        return a.read(fname, bi=r[1]) if r else None
    except Exception:
        return None


READ_AHEAD = 32 << 20


def _le_many(a, names):
    names = list(names)
    found = []
    for n in names:
        try:
            found.append(mpqnames._find_cached(a, n))
        except Exception:
            found.append(None)
    try:
        a.validate_batch([(r[1], n) for n, r in zip(names, found) if r])
    except Exception:
        pass
    the_whole, size = [], 0

    def flush():
        pairs = [(n, bi) for n, bi in the_whole if bi is not None]
        got = iter(a.read_batch(pairs))
        for n, bi in the_whole:
            x = next(got) if bi is not None else None
            yield n, bi, None if isinstance(x, Exception) else x
    for n, r in zip(names, found):
        bi = None
        if r:
            try:
                bi = a.find_locale(n)[1]
            except Exception:
                bi = None
        the_whole.append((n, bi))
        if bi is not None and bi < len(a.blocks):
            size += a.blocks[bi][2]
        if size >= READ_AHEAD or len(the_whole) >= 512:
            yield from flush()
            the_whole, size = [], 0
    yield from flush()


def _valid_for_game(a, fname):
    f = mpqnames._find_cached(a, fname)
    if f and mpqnames.is_valid_name(a, f[1], fname):
        return f[1]
    if f:
        f2 = a.find_locale(fname)
        if f2 and f2[1] != f[1] and mpqnames.is_valid_name(a, f2[1], fname):
            return f2[1]
    return None


def _open(file_path):
    with quiet():
        return mpqread.Archive(file_path)


def map_name(d):
    if d[:4] != b'HM3W':
        return None
    end_pos = d.find(b'\0', 8, 8 + 512)
    n = d[8:end_pos if end_pos > 0 else 8 + 256].decode('utf-8', 'replace')
    return re.sub(r'\|[cC][0-9A-Fa-f]{8}|\|[rR]', '', n).strip() or None


def count_fake(a):
    n = 0
    for i in range(a.hash_n_read):
        bi = a.ht[i * 4 + 3]
        if bi != FREE and bi != DELETED and (bi & MASK) >= len(a.blocks):
            n += 1
    return n


def _live_blocks(a):
    live = set()
    for i in range(a.hash_n_read):
        bi = a.ht[i * 4 + 3]
        if bi == FREE or bi == DELETED:
            continue
        b = bi & MASK
        if b < len(a.blocks) and a.blocks[b][3] & 0x80000000:
            live.add(b)
    return live


def listfile_names(a):
    lf = _read(a, '(listfile)') or b''
    return [
        line.strip().replace('/', '\\') for line in lf.decode('utf-8', 'surrogateescape').splitlines() if line.strip()
    ]


def _listfile_status(a):
    live = _live_blocks(a)
    lf = _read(a, '(listfile)')
    named = set()
    for n in SPECIAL_FILES:
        f = a.find(n)
        if f:
            named.add(f[1])
    if lf:
        for line in lf.decode('utf-8', 'surrogateescape').splitlines():
            n = line.strip()
            if n:
                f = a.find(n)
                if f:
                    named.add(f[1])
    named &= live
    status = 'absent' if lf is None else ('ok' if len(named) >= len(live) else 'incomplete')
    return {'status': status, 'named': len(named), 'file_set': len(live)}


_RESTORED = {}
_RESTORED_FOLDER = []


def _restored_folder():
    if not _RESTORED_FOLDER:
        import atexit
        p = tempfile.mkdtemp(prefix='devos_map_doctor_ntfs_')
        _RESTORED_FOLDER.append(p)
        atexit.register(shutil.rmtree, p, True)
    return _RESTORED_FOLDER[0]


def restore_copy(file_path, d=None):
    try:
        hash_key = (os.path.abspath(file_path), os.path.getsize(file_path), os.path.getmtime(file_path))
    except OSError:
        hash_key = None
    if hash_key in _RESTORED and (_RESTORED[hash_key][0] is None or os.path.isfile(_RESTORED[hash_key][0])):
        return _RESTORED[hash_key]
    if d is None:
        with open(file_path, 'rb') as f:
            d = f.read()
    out, details = ntfs_undo.undo(d, file_path)
    res = (None, details)
    if out is not None:
        if details.get('lost'):
            from doctor.mpq import carver
            try:
                with quiet():
                    rep, rr = carver.repair_tables(out, len(out) - details['lost'], file_path)
            except Exception as e:
                rep, rr = None, {'err': _error(e)}
            details['tables'] = dict((k, v) for k, v in rr.items() if k not in ('name_list', 'inserted_names'))
            if rep is not None:
                out = rep
        ext = os.path.splitext(file_path)[1] or '.w3x'
        n = len(_RESTORED)
        t = os.path.join(_restored_folder(), 'restored_%d%s' % (n, ext))
        while os.path.exists(t):
            n += 1
            t = os.path.join(_restored_folder(), 'restored_%d%s' % (n, ext))
        with open(t, 'wb') as f:
            f.write(out)
        res = (t, details)
    if hash_key:
        _RESTORED[hash_key] = res
    return res


def _diagnose_ntfs_copy(file_path, d, progress, depth, extra_ids):
    t, details = restore_copy(file_path, d)
    if t is None:
        return None
    r = diagnose(t, progress, depth, extra_ids, _ntfs=False)
    r['file_name'] = os.path.abspath(file_path)
    r['byte_size'] = len(d)
    r['restored'] = t
    info = dict((k, details.get(k)) for k in ('lznt1', 'lost', 'grown') if details.get(k))
    tab = details.get('tables') or {}
    info.update(dict(('tables_' + k, tab[k]) for k in ('lost_blocks', 'lost_slots', 'rebuilt', 'inserted',
                                                           'unnamed', 'err') if tab.get(k)))
    info['code'] = 'ntfs_copy'
    r['protections'].insert(0, info)
    if r['fixable'] == 'nothing':
        r['fixable'] = 'yes'
    if (r.get('editor') or {}).get('status') == 'ready':
        r['editor']['status'] = 'needs_work'
    return r


def restore_w3xe(file_path, d=None):
    try:
        hash_key = ('w3xe', os.path.abspath(file_path), os.path.getsize(file_path), os.path.getmtime(file_path))
    except OSError:
        hash_key = None
    if hash_key in _RESTORED and (_RESTORED[hash_key][0] is None or os.path.isfile(_RESTORED[hash_key][0])):
        return _RESTORED[hash_key]
    if d is None:
        with open(file_path, 'rb') as f:
            d = f.read()
    details = w3xe.probe(d)
    if details is None:
        res = (None, {'err': 'not a W3XE map'})
    else:
        try:
            plain_name = w3xe.decrypt(d)
        except w3xe.W3xeError as e:
            plain_name, details = None, dict(details, err=str(e))
        res = (None, details)
        if plain_name is not None:
            n = len(_RESTORED)
            t = os.path.join(_restored_folder(), 'w3xe_%d.w3x' % n)
            while os.path.exists(t):
                n += 1
                t = os.path.join(_restored_folder(), 'w3xe_%d.w3x' % n)
            with open(t, 'wb') as f:
                f.write(plain_name)
            res = (t, details)
    if hash_key:
        _RESTORED[hash_key] = res
    return res


def _diagnose_w3xe(file_path, d, progress, depth, extra_ids, doodads_version):
    if w3xe.probe(d) is None:
        return None
    t, details = restore_w3xe(file_path, d)
    info = dict((k, details[k]) for k in ('header_size', 'payload_size', 'nonce_offset', 'err') if k in details)
    info['code'] = 'w3xe'
    if t is None:
        return {'file_name': os.path.abspath(file_path), 'byte_size': len(d), 'mpq': None, 'fname': None,
                'protections': [info], 'warnings': [], 'script': None, 'listfile': None,
                'editor': {'w3i': 'ok', 'missing_items': list(EDITOR_FILES), 'imp': False, 'status': 'impossible'},
                'err': details.get('err'), 'fixable': 'impossible', 'no_edit': None, 'jassnative': None,
                'repacker': None, 'without_jasshelper': False}
    r = diagnose(t, progress, depth, extra_ids, _ntfs=False, doodads_version=doodads_version)
    r['file_name'] = os.path.abspath(file_path)
    r['byte_size'] = len(d)
    r['restored'] = t
    r['protections'].insert(0, info)
    if r['fixable'] == 'nothing':
        r['fixable'] = 'yes'
    if (r.get('editor') or {}).get('status') == 'ready':
        r['editor']['status'] = 'needs_work'
    return r


def _diagnostica_xw3x(file_path, info, progress, depth, extra_ids, doodads_version):
    t, details = xw3x.restore(file_path)
    inf = dict((k, details.get(k)) for k in ('format', 'version_num', 'total', 'payload_end', 'chunks', 'priority',
                                             'asset_id', 'tamanho_original') if details.get(k) is not None)
    inf['code'] = 'xw3x'
    if t is None:
        inf['err'] = details.get('err')
        return {
            'file_name': os.path.abspath(file_path),
            'byte_size': os.path.getsize(file_path),
            'mpq': None,
            'fname': None,
            'protections': [inf],
            'warnings': [],
            'script': None,
            'listfile': None,
            'editor': {'w3i': 'ok', 'missing_items': list(EDITOR_FILES), 'imp': False, 'status': 'impossible'},
            'err': details.get('err'),
            'fixable': 'impossible',
            'no_edit': None,
            'jassnative': None,
            'repacker': None,
            'without_jasshelper': False,
        }
    r = diagnose(t, progress, depth, extra_ids, _ntfs=False, doodads_version=doodads_version)
    r['file_name'] = os.path.abspath(file_path)
    r['byte_size'] = os.path.getsize(file_path)
    r['restored'] = t
    r['protections'].insert(0, inf)
    if r['fixable'] == 'nothing':
        r['fixable'] = 'yes'
    if (r.get('editor') or {}).get('status') == 'ready':
        r['editor']['status'] = 'needs_work'
    return r

def _is_campaign(file_path):
    try:
        with quiet():
            a = mpqread.Archive(file_path)
            return bool(a.find('war3campaign.w3f')) and not a.find('war3map.w3i')
    except Exception:
        return False


PACKAGE_EXTENSIONS = ('.mix', '.asi', '.dll', '.mpq', '.w3mod', '.exe', '.cpg', '.xmpq')
MAP_FILE_NAMES = ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'war3map.w3i', 'war3campaign.w3f')


def package_of(file_path, a, begin_pos):
    try:
        if any(a.find(n) for n in MAP_FILE_NAMES):
            return None
    except Exception:
        return None
    pe = begin_pos[:2] == b'MZ'
    if pe or os.path.splitext(file_path)[1].lower() in PACKAGE_EXTENSIONS:
        return 'pe' if pe else 'mpq'
    if begin_pos[:4] == b'HM3W':
        return None
    try:
        if mpqdoctor.virtual_tables(a) or mpqdoctor.is_sprotect(a)[0]:
            return None
        x = mpqdoctor.analyze_tables(a)
    except Exception:
        return None
    if not x['valid_entries'] or not x['free_slots']:
        return None
    probe_scan = carver_probe(file_path)
    if probe_scan.get('w3i') or probe_scan.get('script'):
        return None
    return 'mpq'


def is_package(file_path):
    try:
        with open(file_path, 'rb') as f:
            begin_pos = f.read(0x40)
        if begin_pos[:2] != b'MZ' and os.path.splitext(file_path)[1].lower() not in PACKAGE_EXTENSIONS:
            return False
        with quiet():
            a = mpqread.Archive(file_path)
            return not any(a.find(n) for n in MAP_FILE_NAMES)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return False


def _diagnose_package(r, file_path, format, p):
    from doctor.viewers import map_files
    p('name_list')
    lf = map_files.list_files(file_path)
    types = collections.Counter(f.get('kind') for f in (lf.get('files') or []) + (lf.get('unnamed') or []))
    r.update(protections=[], warnings=[], script=None, listfile=None, kind='is_pack', fixable='is_pack',
             editor={'status': 'is_pack'})
    r['is_pack'] = {'format': format, 'extension': os.path.splitext(file_path)[1].lower(),
                    'file_set': lf.get('total') or 0, 'named': len(lf.get('files') or []),
                    'unnamed': len(lf.get('unnamed') or []), 'models': types.get('model', 0),
                    'images': types.get('image', 0), 'sounds': types.get('sound', 0), 'err': lf.get('error')}
    try:
        from doctor.mpq import mpq_mask
        finding = mpq_mask.probe_scan(file_path) if M.file_header(file_path)[0] is None else None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        finding = None
    if finding:
        r['is_pack']['bitmask'] = finding[1]
    p('models')
    n, hash_key = package_mhec(file_path)
    if n:
        r['is_pack'].update(mhec=n, mhec_has_key=hash_key, models=max(r['is_pack']['models'], n))
    if not n:
        from doctor.models import xor_package
        x = xor_package.pluralize(file_path)
        if x:
            r['is_pack'].update(xor_mdx=x['mdx'], xor_blp=x['blp'], models=max(r['is_pack']['models'], x['mdx']),
                                images=max(r['is_pack']['images'], x['blp']))
    return r


def package_mhec(file_path):
    try:
        from doctor.models import mhec
        block_list = mhec.mhec_blocks(mpqread.Archive(file_path))
        if not block_list:
            return 0, False
        return len(block_list), mhec.key_for(block_list, mhec.stored_keys()) is not None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return 0, False


def _unprotect_mhec_package(file_path, output, p, res, options):
    from doctor.models import mhec
    key_candidates = []
    plugin = (options or {}).get('plugin')
    if plugin:
        k = mhec.key_of_map(plugin)
        if k is None:
            res['status'], res['err'] = 'failed', 'the file given for the key has no MemHack plugin: %s' % plugin
            return res
        mhec.store_key(k)
        key_candidates.append(k)
    key_candidates += mhec.stored_keys()
    p('models')
    block_list = mhec.mhec_blocks(mpqread.Archive(file_path))
    hash_key = mhec.key_for(block_list, key_candidates)
    if hash_key is None:
        res['status'], res['missing_key'] = 'failed', True
        res['err'] = 'no key for these models'
        return res
    part = _part(output)
    try:
        r = mhec.decode_archive(file_path, part, hash_key)
        os.replace(part, output)
    except Exception as e:
        _remove_quietly(part)
        res['status'], res['err'] = 'failed', str(e)
        return res
    res['steps']['mhec'] = dict((k, v) for k, v in r.items() if k != 'failures')
    res['steps']['mhec']['failures'] = len(r['failures'])
    res['status'] = 'partial' if r['failures'] else 'done'
    res['output'] = output
    return res


def _unprotect_masked_package(file_path, output, p, res):
    from doctor.mpq import mpq_mask
    p('models')
    part = _part(output)
    try:
        r = mpq_mask.save(file_path, part)
        with quiet():
            before, after_diag = mpqread.Archive(file_path), mpqread.Archive(part)
        if after_diag.bitmask or after_diag.blocks != before.blocks or after_diag.ht != before.ht:
            raise RuntimeError('the copy does not read back as the package')
        del before, after_diag
        os.replace(part, output)
    except (Exception, SystemExit) as e:
        _remove_quietly(part)
        res['status'], res['err'] = 'failed', str(e)
        return res
    res['steps']['bitmask'] = dict(r)
    res['status'] = 'done'
    res['output'] = output
    return res


def _fix_xor_package(file_path, output, p, res):
    from doctor.models import xor_package
    p('models')
    part = _part(output)
    try:
        r = xor_package.decode_archive(file_path, part, log=lambda *_a: None)
        os.replace(part, output)
    except Exception as e:
        _remove_quietly(part)
        res['status'], res['err'] = 'failed', str(e)
        return res
    res['steps']['xor'] = dict(r)
    res['status'] = 'done'
    res['output'] = output
    return res


THIRD_PARTY_SEALS = ((b'Map deprotected by WC3MapRepacker', 'WC3MapRepacker'),)


def count_script(script):
    if not script:
        return None
    if isinstance(script, str):
        script = script.encode('utf-8', 'surrogateescape')
    return {'bytes': len(script), 'creates': script.count(b'CreateTrigger('),
            'init_trigs': script.count(b'function InitTrig_')}


def repacker_seal(script):
    if not script:
        return None
    if isinstance(script, str):
        script = script.encode('utf-8', 'replace')
    first = script[:300].lstrip(b'\xef\xbb\xbf').split(b'\n', 1)[0].strip()
    if not (first.startswith(b'//') or first.startswith(b'--')):
        return None
    for seal, fname in THIRD_PARTY_SEALS:
        if seal in first:
            return fname
    return None


def diagnose(file_path, progress=None, depth=0, extra_ids=(), _ntfs=True, doodads_version=None):
    p = progress or _nothing
    r = {'file_name': os.path.abspath(file_path), 'byte_size': os.path.getsize(file_path), 'mpq': None, 'fname': None,
         'protections': [], 'warnings': [], 'script': None, 'listfile': None, 'editor': {}, 'err': None,
         'fixable': None, 'no_edit': None, 'jassnative': None, 'repacker': None, 'without_jasshelper': False}

    def prot(code, **info):
        info['code'] = code
        r['protections'].append(info)

    p('read_map')
    try:
        _xw = xw3x.probe_file(file_path)
    except Exception:
        _xw = None
    if _xw is not None:
        if _xw['format'] == 'XMPQ':
            return _diagnose_package(r, file_path, 'mpq', p)
        return _diagnostica_xw3x(file_path, _xw, progress, depth, extra_ids, doodads_version)
    d = mpqread.bytes_of_map(file_path)
    if _ntfs and ntfs_undo.detect_ntfs(d) is not None:
        rn = _diagnose_ntfs_copy(file_path, bytes(d), progress, depth, extra_ids)
        if rn is not None:
            return rn
    r['fname'] = map_name(d)
    came = None
    try:
        if kk_came.is_came(d) and not kk_came.kept_container(d):
            came = kk_came.info(bytes(d)) or {'err': 'CAME container without a readable header'}
        elif kk_came.is_came(d):
            r['came_kept'] = True
    except Exception as e:
        came = {'err': _error(e)}
    if came is not None:
        prot('kk_came', **came)
        ehta = None
        if not came.get('err'):
            try:
                ehta = kk_ehta.probe_scan(d, progress=p)
            except Exception:
                ehta = None
        if ehta:
            prot('ehta', **ehta)
        r['script'] = 'kk_encrypted'
        r['fixable'] = 'impossible' if came.get('err') else 'yes'
        r['editor'] = {'w3i': 'ok', 'missing_items': list(EDITOR_FILES), 'imp': False,
                       'status': 'impossible' if came.get('err') else 'needs_work'}
        return r
    with quiet():
        hdr, decoys = mpqdoctor.scan_header(d, file_path)
    if hdr is None:
        d = bytes(d)
        rw = _diagnose_w3xe(file_path, d, progress, depth, extra_ids, doodads_version)
        if rw is not None:
            return rw
        try:
            am = _open(file_path)
            format = package_of(file_path, am, d[:0x40]) if am.bitmask else None
            del am
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            format = None
        if format:
            del d
            return _diagnose_package(r, file_path, format, p)
        inc = incomplete_file(d, file_path)
        if inc:
            r['fixable'] = 'incomplete'
            r['incomplete'] = inc
        else:
            r['fixable'] = 'not_a_map'
        return r
    r['mpq'] = hdr
    fake_list = [o for o, why in decoys if o < hdr and why.startswith('FAKE header')]
    if fake_list:
        prot('fake_header', n=len(fake_list))
    if d[:4] != b'HM3W' and not _is_campaign(file_path):
        prot('missing_hm3w', first_pos='mpq_at_zero' if hdr == 0 else ('user_data' if d[:4] == b'MPQ\x1b' else 'other'))
    h = M._v1_fields(M.Header(), d, hdr, len(d))
    from doctor.fix import no_edit
    r['no_edit'] = no_edit.of_header(h)
    reasons = []
    if h.version != 0:
        reasons.append(('version_num', h.version))
    if h.header_size != 0x20:
        reasons.append(('bad_header_size', h.header_size))
    if h.block_n > 1 and (h.hash_pos <= 0x20 or h.hash_pos & 0x80000000):
        reasons.append(('hash_position', h.hash_pos))
    if h.block_n > 1 and (h.block_pos <= 0x20 or h.block_pos & 0x80000000):
        reasons.append(('block_position', h.block_pos))
    if h.block_shift & 0xFF00:
        reasons.append(('sector_bytes', h.block_shift))
    if reasons:
        prot('read_only', reasons=reasons, mark=HEADER_MARKS.get(h.header_size))
    if (h.block_shift & 0xFF) == 0:
        prot('sector512')
    if h.archive_size != len(d) - hdr:
        r['warnings'].append({'code': 'declared_size'})
    begin_pos = d[:0x40]
    del d
    p('tables')
    try:
        a = _open(file_path)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        r['err'] = str(e) or type(e).__name__
        r['fixable'] = 'cannot_read'
        return r
    format = package_of(file_path, a, begin_pos)
    if format:
        del a
        return _diagnose_package(r, file_path, format, p)
    r['no_edit'] = no_edit.of_archive(a) or r['no_edit']
    virtual = mpqdoctor.virtual_tables(a)
    if virtual:
        prot('virtual_tables', hash_entries=a.h.hash_n)
    sp, marked, used_entries = (False, 0, 0) if virtual else mpqdoctor.is_sprotect(a)
    if sp:
        prot('sprotect', marked=marked, used_entries=used_entries)
    if not virtual:
        decoys = mpqdoctor.locale_decoys(a, list(mpqdoctor.PROBES) + list(mpqnames.BASE_NAMES) +
                                         ['scripts\\war3map.j', 'war3map.lua'])
        if decoys:
            prot('locale_decoy', n=len(decoys), name_list=[x[0] for x in decoys])
    j = _read(a, 'war3map.j')
    if j is None:
        j = _read(a, 'scripts\\war3map.j')
    lua = a.find('war3map.lua')
    r['w3i_language'] = language = language_from_w3i(_read(a, 'war3map.w3i'))
    if lua and (language == 1 or not j):
        r['script'] = 'lua'
        try:
            from doctor.script import lua_fuscator
            _fz = lua_fuscator.detect(_read(a, 'war3map.lua') or b'')
        except Exception:
            _fz = None
        if _fz:
            prot('lua_wc3fuscator' if _fz['family'] == 'wc3fuscator' else 'lua_layers', mark=_fz.get('marker'))
    elif j and script_j2b(a, j):
        r['script'] = 'j2b'
        prot('script_j2b', byte_size=a.blocks[a.find(J2B_FILE)[1]][2])
    elif j is not None and len(j) < 450 and (a.find('kkmap.jc') or a.find('kkmap.jc1')):
        from doctor.script import kkwe
        jc_name = kkwe.file_in_map(a)
        try:
            loader = kkwe.is_loader(kkwe.bytecode(_read(a, jc_name)))[0]
        except Exception:
            loader = False
        if loader and r.get('came_kept'):
            outside, _t = mpqdoctor.outside_tables(a, r['byte_size'])
            prot('came_kept', outside=outside)
            r['script'] = 'kk_encrypted'
        elif loader:
            outside, _t = mpqdoctor.outside_tables(a, r['byte_size'])
            prot('kk_encrypted', outside=outside)
            r['script'] = 'kk_encrypted'
            try:
                from doctor.mpq import kk_mpqpack
                _lay = kk_mpqpack.probe_map(a.d)
                if _lay is not None:
                    _hs = list(kk_mpqpack.records(a.d, _lay, decode=False))
                    _map_mod = kk_mpqpack.holds_map(a.d, _lay)
                    prot(
                        'kk_virtual_mpq',
                        file_set=len(_hs),
                        byte_size=sum(h[2] for h in _hs),
                        **({'map_path': True} if _map_mod else {}),
                    )
                    r['kk_virtual_mpq'] = dict({'file_set': len(_hs), 'first_pos': _lay.stream},
                                               **({'map_path': True} if _map_mod else {}))
                    if _map_mod:
                        for _p in r['protections']:
                            if _p['code'] == 'kk_encrypted':
                                _p['map_path'] = True
            except Exception:
                pass
        else:
            r['script'] = 'kkwe'
            prot('script_kkwe', byte_size=a.blocks[a.find(jc_name)[1]][2])
    elif j:
        r['script'] = 'jass'
        from doctor.fix import editor_version
        r['jassnative'] = editor_version.jassnative_mark(j)
        r['without_jasshelper'] = editor_version.uncompiled_custom_script(j)
        try:
            from doctor.fix import readable_names
            r['names_obfuscated'] = readable_names.pluralize(j) >= readable_names.MINIMUM
        except Exception:
            r['names_obfuscated'] = False
    if r['script'] in ('jass', 'lua'):
        from doctor.data import map_formats
        r['locale_scripts'] = sorted(map_formats.locale_script_names(a.find))
    r['repacker'] = repacker_seal(
        j if r['script'] == 'jass' else _read(a, 'war3map.lua') if r['script'] == 'lua' else None
    )
    r['script_counts'] = count_script(j if r['script'] == 'jass' else
                                      _read(a, 'war3map.lua') if r['script'] == 'lua' else None)
    if not virtual and r['script'] != 'kk_encrypted':
        x = mpqdoctor.analyze_tables(a)
        if x['free_slots'] == 0 and x['deleted'] == 0 and a.hash_n_read:
            prot('full_hash_table', hash_entries=a.hash_n_read)
        if a.hash_n_read and r['script'] is None and not a.find('war3map.w3i') and not a.find('war3campaign.w3f'):
            probe_scan = carver_probe(file_path)
            prot(
                'unreadable_tables',
                hash_entries=a.hash_n_read,
                free_slots=x['free_slots'],
                live=x['live'],
                carver=probe_scan,
            )
        if x['alias']:
            prot('alias', block_list=x['alias'], maximum=x['alias_max'])
        fake_count = count_fake(a)
        if fake_count:
            prot('fake_entries', n=fake_count)
        if not sp:
            p('fake_files')
            with quiet():
                st, nb = mpqdoctor.classify_blocks(a, listfile_names(a))
            junk = sum(1 for e, _m in st.values() if e == 'junk')
            if junk:
                prot('fake_files', n=junk, real_blocks=sum(1 for e, _m in st.values() if e == 'real'),
                     uncertain_items=sum(1 for e, _m in st.values() if e == 'uncertain'))
            game = [b for b, (e, m) in st.items() if e == 'real' and (m.startswith(mpqdoctor.GAME_ONLY_READS) or
                    m == mpqread.VALID_SLACK and (mpqread.end_by_sector_table(a, b, nb[b]) or 0) > a.blocks[b][1])]
            if game:
                prot('game_only_reads', n=len(game))
        if a.find('war3map.j') and a.find('scripts\\war3map.j'):
            try:
                with quiet():
                    a.read('scripts\\war3map.j')
            except Exception:
                prot('script_decoy')
        r['listfile'] = _listfile_status(a)
    p('counts')
    for x in inflated_counts.analyze_map(a, editor_only=False):
        prot('inflated_counts', **x)
    try:
        _bd = _read(a, 'war3map.doo')
        _game = (doodads.game_ids(version_num=doodads_version) if doodads_version else doodads.game_ids()) \
            if _bd else set()
        if _bd and _game:
            _definidos = doodads.defined_ids(a) | set(extra_ids)
            _valid = _game | doodads.map_ids(a) | _definidos
            _valid = doodads.drop_legacy(_valid, _game | _definidos)
            if _valid:
                _bad = doodads.invalid_ids(_bd, _valid)
                if _bad:
                    prot('invalid_doodad', ids=[{'id': k, 'n': v} for k, v in _bad],
                         n=sum(v for _k, v in _bad), examples=[k for k, _v in _bad[:5]])
    except Exception:
        pass
    if r['script'] != 'kk_encrypted':
        scrambled, sums = scrambled_ids(a, j)
        if scrambled and sums:
            prot('scrambled_ids', n=scrambled, sums=sums, fixable=r['script'] == 'jass')
    if r['script'] != 'kk_encrypted':
        try:
            with quiet():
                file_set = slk_patch.table_files(listfile_names(a), lambda n: _read(a, n))
                r['slk'] = slk_patch.is_slk_map(file_set)
                _changed, slk_report = slk_patch.patch(file_set)
        except Exception:
            slk_report = {}
        for problem in slk_patch.PROBLEMS:
            per_file = slk_report.get(problem)
            if per_file:
                prot(SLK_CODE[problem], n=sum(per_file.values()), file_set=sorted(per_file))
    ed = r['editor']
    b3i = _read(a, 'war3map.w3i')
    if b3i is None:
        ed['w3i'] = 'missing'
    else:
        try:
            with quiet():
                new, w3i_report, _tail = editor_prep.fix_w3i(b3i)
            ed['w3i'] = 'new' if w3i_report.startswith('new_version') else ('ok' if new == b3i else 'truncated')
        except Exception:
            ed['w3i'] = 'unreadable'
    ed['missing_items'] = [n for n in EDITOR_FILES if not a.find(n)]
    ed['imp'] = bool(a.find('war3map.imp'))
    if a.find('war3map.wtg') and a.find('war3map.wct'):
        try:
            reason = wtg_triggers.needs_regeneration(_read(a, 'war3map.wtg'))
        except Exception:
            reason = None
        if reason:
            ed['trigger_list'] = reason
    if not virtual and r['script'] in EDITOR_SCRIPTS:
        try:
            lf = _read(a, '(listfile)') or b''
            lf_names = [line.strip() for line in lf.decode('utf-8', 'surrogateescape').splitlines() if line.strip()]
            with quiet():
                identical = duplicate_textures.clusters(a, lf_names)
        except Exception:
            identical = []
        if identical:
            ed['duplicate_textures'] = identical
    if a.find('war3campaign.w3f') and not a.find('war3map.w3i'):
        r['kind'] = 'campaign_info'
        try:
            r['campaign_info'] = diagnose_campaign_maps(a, depth=depth)
        except Exception as e:
            r['campaign_info'] = {'err': _error(e), 'map_list': []}
        if not r['no_edit']:
            r['no_edit'] = next((dict(m['no_edit'], map=m['fname']) for m in r['campaign_info'].get('map_list') or []
                                 if m.get('no_edit')), None)
    try:
        from doctor.mpq import xm_pkg
        if xm_pkg.opens(a):
            prot('xm_package')
        elif xm_pkg.opens_loose(a):
            prot('xm_loose')
    except Exception:
        pass
    try:
        jw = kk_japiw.info(file_path=file_path)
        if jw and jw.get('effective'):
            prot('kk_japiw', record_count=jw['effective'], bytes=jw['plaintext'])
    except Exception:
        pass
    try:
        from doctor.models import xor4
        qimp = xor4.probe_scan(a)
        if qimp:
            prot('ydwe_qimp', assets=qimp['assets'], lua=qimp['lua'])
    except Exception:
        pass
    try:
        seal = platform_seal.detect_ntfs(a)
    except Exception:
        seal = None
    if seal:
        prot('platform_signature', **seal)
    try:
        from doctor.models import xor_package
        xa = xor_package.probe_scan(a)
        if xa:
            prot('xor_art', mdx=xa['mdx'], blp=xa['blp'])
    except Exception:
        pass
    try:
        from doctor.models import webp_texture
        wb = webp_texture.probe_scan(a)
        if wb:
            webp_count = len(set(bi for bi in ((a.find(n) or (None, None))[1] for n in map_names(a)
                                       if webp_texture.has_texture_name(n)) if bi in wb))
            if webp_count:
                prot('webp_art', textures=webp_count)
    except Exception:
        pass
    r['lua_engine'] = _lua_engine(a, r)
    if r.get('lua_engine'):
        try:
            from doctor.mpq import kk_jrp1
            jrp = kk_jrp1.probe_scan(a)
            if jrp:
                prot('jrp1', **jrp)
        except Exception:
            pass
    codes = [x['code'] for x in r['protections']]
    carvable = is_carvable(r)
    pack_map = bool((r.get('kk_virtual_mpq') or {}).get('map_path'))
    if 'kk_encrypted' in codes:
        r['fixable'] = 'yes' if pack_map else 'impossible'
    elif 'unreadable_tables' in codes and not carvable:
        r['fixable'] = 'unreadable'
    elif [c for c in codes if c not in LIMIT_ONLY]:
        r['fixable'] = 'yes'
    else:
        r['fixable'] = 'nothing'
    if 'kk_encrypted' in codes:
        ed['status'] = 'needs_work' if pack_map else 'impossible'
    elif 'came_kept' in codes:
        ed['status'] = 'came_kept'
    elif 'unreadable_tables' in codes:
        ed['status'] = 'needs_work' if carvable else 'unreadable'
    elif r.get('kind') == 'campaign_info':
        c = r.get('campaign_info') or {}
        statuses = [m.get('editor') for m in c.get('map_list') or []]
        if set(codes) & set(EDITOR_BLOCKERS) or c.get('err') or any(e != 'ready' for e in statuses):
            ed['status'] = 'campaign_needs_work'
        else:
            ed['status'] = 'ready'
    elif r['script'] not in EDITOR_SCRIPTS:
        ed['status'] = 'script_' + (r['script'] or 'none')
    elif ed['w3i'] in ('unreadable', 'missing'):
        ed['status'] = 'w3i_' + ed['w3i']
    elif ed['w3i'] in ('ok', 'new') and not ed['missing_items'] and not set(codes) & set(EDITOR_BLOCKERS) and \
            not ed.get('trigger_list'):
        ed['status'] = 'ready'
    else:
        ed['status'] = 'needs_work'
    return r


_PROBES = {}


def carver_probe(file_path):
    try:
        hash_key = (os.path.abspath(file_path), os.path.getsize(file_path), os.path.getmtime(file_path))
    except OSError:
        hash_key = None
    if hash_key in _PROBES:
        return _PROBES[hash_key]
    try:
        from doctor.mpq import carver
        with quiet():
            rc = carver.carve(file_path, None)
        out = {
            'members': rc.get('members'),
            'encrypted_count': rc.get('encrypted_count'),
            'file_set': rc.get('file_set'),
            'w3i': not rc.get('missing_w3i'),
            'script': not rc.get('missing_script'),
            'unnamed': (rc.get('name_list') or {}).get('unnamed', 0),
            'holes': len(rc.get('holes') or []),
            'err': rc.get('err'),
        }
    except Exception as e:
        out = {'members': 0, 'w3i': False, 'script': False, 'err': _error(e)}
    if hash_key:
        _PROBES[hash_key] = out
    return out


def is_carvable(diag):
    p = next((x for x in diag.get('protections') or [] if x['code'] == 'unreadable_tables'), None)
    c = (p or {}).get('carver') or {}
    return bool(c.get('w3i') and c.get('script'))


def diagnose_campaign_maps(a, depth=0):
    lf = _read(a, '(listfile)') or b''
    name_list = [line.strip() for line in lf.decode('utf-8', 'surrogateescape').splitlines() if line.strip()]
    w3f = _read(a, 'war3campaign.w3f') or b''
    name_list += sorted(mpqnames.mine_bytes(w3f))
    map_list = []
    seen = set()
    for n in name_list:
        if n.lower().endswith(('.w3x', '.w3m')) and n.upper() not in seen and a.find(n):
            seen.add(n.upper())
            map_list.append(n)
    out = {'map_list': []}
    if depth:
        return out
    campaign_ids = doodads.map_ids(a, ('war3campaign.w3d', 'war3campaign.w3b'))
    tmp = tempfile.mkdtemp(prefix='devos_campaign_')
    try:
        for i, n in enumerate(map_list):
            item = {'fname': n}
            b = _read(a, n)
            item['bytes'] = len(b) if b else 0
            if not b:
                item['editor'] = 'unreadable'
                out['map_list'].append(item)
                continue
            t = os.path.join(tmp, '%03d%s' % (i, os.path.splitext(n)[1].lower()))
            with open(t, 'wb') as f:
                f.write(b)
            try:
                d = diagnose(t, depth=depth + 1, extra_ids=campaign_ids)
                item.update(fixable=d.get('fixable'), editor=(d.get('editor') or {}).get('status'),
                            protections=sorted(set(x['code'] for x in d.get('protections') or [])),
                            no_edit=d.get('no_edit'))
            except Exception as e:
                item.update(editor='err', err=_error(e))
            os.remove(t)
            out['map_list'].append(item)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def incomplete_file(d, fname=None):
    h, skipped = M.find_header(d, fname)
    if h is not None:
        return None
    for o, reason in skipped:
        if not reason.startswith('FAKE header'):
            continue
        c = M._v1_fields(M.Header(), d, o, len(d))
        end_pos = max(c.hash_abs + 16 * c.hash_n, c.block_abs + 16 * c.block_n)
        if end_pos <= len(d):
            continue
        return {'offset': o, 'end_of_tables': end_pos, 'declared_size': o + c.archive_size, 'byte_size': len(d),
                'missing_items': end_pos - len(d)}
    return None


def language_from_w3i(b):
    if not b:
        return None
    try:
        from doctor.data import w3i
        m = w3i.parse(b)
    except Exception:
        return None
    return m.get('script_language')


J2B_FILE = 'war3map.bin'
RX_J2B = re.compile(rb'"war3map\.bin"')


def script_j2b(a, j):
    if not RX_J2B.search(j):
        return False
    r = a.find(J2B_FILE)
    if not r:
        return False
    try:
        v, begin_pos = a.validate_light(r[1], J2B_FILE)
    except Exception:
        return False
    return v == 'ok' and begin_pos[:4] in (b'2SAJ', b'SSAJ')


def scrambled_ids(a, j):
    try:
        with quiet():
            try:
                from doctor.mpq import blood_native
                if blood_native.has_library():
                    _blood_arqs = []
                    for _ext, _level, _t in object_ids.TYPES:
                        try:
                            _d = a.read('war3map.' + _ext)
                        except Exception:
                            _d = None
                        if _d:
                            _blood_arqs.append((_level, _d))
                    _blood_r = blood_native.scrambled_ids(_blood_arqs, j)
                    if _blood_r is not None:
                        return _blood_r
            except Exception:
                pass
            files_ = object_ids.load_data(a)
    except Exception:
        return 0, 0
    outside = set()
    for _e, (_v, objs, _n, _d, _p) in files_.items():
        for o in objs:
            idb = o[2].encode('latin-1')
            if o[0] == 1 and object_ids.is_scrambled(idb):
                outside.add(object_ids.id_value(idb))
    if not outside or not j:
        return len(outside), 0
    sums = 0
    for m in object_ids.RX_SCRIPT.finditer(j):
        if m.group('sum_expr'):
            v = (object_ids.rawcode_value(object_ids.unescape(m.group('a'))) +
                 object_ids.rawcode_value(object_ids.unescape(m.group('b')))) & 0xFFFFFFFF
            if v in outside:
                sums += 1
    return len(outside), sums


def _memo_key(a):
    try:
        file_path = getattr(a, 'path', None)
        if not file_path or not os.path.isfile(file_path) or len(a.d) != os.path.getsize(file_path):
            return None
        from doctor.data import memo
        return memo.file_key(file_path, a.d[:65536] + a.d[-65536:])
    except (OSError, TypeError, ValueError):
        return None


def map_names(a):
    hash_key = _memo_key(a)
    if not hash_key:
        return _map_names(a)
    from doctor.data import memo
    return memo.once('names3', hash_key, lambda: _map_names(a), lambda v: isinstance(v, list))


def _unnamed_left(a, name_list):
    live = set()
    for i in range(a.hash_n_read):
        bi = a.ht[i * 4 + 3]
        if bi < len(a.blocks):
            live.add(bi)
    matches = set()
    for n in name_list:
        r = mpqnames._find_cached(a, n)
        if r is not None:
            matches.add(r[1])
    return bool(live - matches)


def _running_names(a):
    from doctor.fix import runtime_names
    body_text = None
    for n in ('war3map.j', 'scripts\\war3map.j'):
        d = _read(a, n)
        if d:
            body_text = d.decode('latin-1')
            break
    if not body_text:
        return []
    return runtime_names.names_of(runtime_names.file_names(body_text))


def _map_names(a):
    with quiet(), job_progress.stage('closure', 'Following the file references'):
        closure = mpqnames.referenced_closure(a)
    canon = dict((n.upper(), n) for n in tuple(mpqnames.BASE_NAMES) + EDITOR_FILES)
    name_list = {}
    for n in sorted(closure):
        name_list.setdefault(n.upper(), canon.get(n.upper(), n))
    lf = _read(a, '(listfile)')
    if lf:
        listfile_lines = lf.decode('utf-8', 'surrogateescape').splitlines()
        with job_progress.stage('listfile', 'Checking the file list'):
            for k, line in enumerate(listfile_lines):
                job_progress.avanca(k + 1, len(listfile_lines))
                n = line.strip().replace('/', '\\')
                if not n or n.upper() in name_list:
                    continue
                try:
                    with quiet():
                        if _valid_for_game(a, n) is not None:
                            name_list[n.upper()] = n
                except Exception:
                    pass
    try:
        with quiet(), job_progress.stage('w3lc', 'Reading the framework file list'):
            from doctor.mpq import w3lc
            for n in w3lc.map_names(a):
                name_list.setdefault(n.upper(), n)
    except Exception:
        pass
    try:
        with quiet(), job_progress.stage('derived', 'Finding names by rule'):
            derived = mpqnames.derived_names(a, sorted(name_list.values()))
    except Exception:
        derived = {}
    for n in sorted(derived):
        name_list.setdefault(n.upper(), n)
    try:
        if _unnamed_left(a, name_list.values()):
            with quiet(), job_progress.stage('running_scope', 'Running the script for the names it builds'):
                for n in _running_names(a):
                    if n.upper() not in name_list and _valid_for_game(a, n) is not None:
                        name_list[n.upper()] = n
    except Exception:
        pass
    try:
        if _unnamed_left(a, name_list.values()):
            with quiet(), job_progress.stage('index_names', 'Finding names in the shared name list'):
                for n in sorted(mpqnames.index_names_for_nameless(a, list(name_list.values()))):
                    name_list.setdefault(n.upper(), n)
    except Exception:
        pass
    return sorted((n.replace('/', '\\') for n in name_list.values() if n.lower() not in SPECIAL_FILES),
                  key=lambda n: (n.lower(), n))


def game_only_reads(a, name_list):
    name_list = list(name_list)
    mpqnames._validate_ahead(a, name_list)
    out = []
    for n in name_list:
        f = a.find(n)
        if not f or f[1] >= len(a.blocks):
            continue
        cs, fs = a.blocks[f[1]][1:3]
        v, m = a.validate(f[1], n)
        if v == 'ok':
            end_pos = mpqread.end_by_sector_table(a, f[1], n) if m == mpqread.VALID_SLACK else None
            if not end_pos or end_pos <= cs:
                continue
        elif v != 'invalid':
            continue
        data_bytes = _read(a, n)
        if data_bytes is not None and len(data_bytes) == fs and mpqnames.content_matches(n, data_bytes):
            out.append((n, data_bytes))
    return out


def _listfile_and_fake(file_path, name_list):
    a = _open(file_path)
    current_names = {}
    lf = _read(a, '(listfile)')
    if lf:
        for line in lf.decode('utf-8', 'surrogateescape').splitlines():
            n = line.strip().replace('/', '\\')
            if n and a.find(n):
                current_names.setdefault(n.upper(), n)
    all_items = dict(current_names)
    for n in name_list:
        if a.find(n):
            all_items.setdefault(n.upper(), n)
    for k in [k for k, n in all_items.items() if n.lower() in SPECIAL_FILES]:
        del all_items[k]
    fake_count = count_fake(a)
    repl = []
    _originals = [
        line.strip() for line in (lf.decode('utf-8', 'surrogateescape').splitlines() if lf else []) if line.strip()
    ]
    if set(all_items) - set(current_names) or any('/' in line for line in _originals) or \
            set(line.replace('/', '\\').upper() for line in _originals) != set(all_items):
        listing = sorted(all_items.values(), key=lambda n: (n.lower(), n))
        repl.append(('(listfile)', ('\r\n'.join(listing) + '\r\n').encode('utf-8', 'surrogateescape')))
    rewritten = game_only_reads(a, sorted(all_items.values(), key=lambda n: (n.lower(), n)))
    repl += rewritten
    to_delete = ['(attributes)'] if (repl or fake_count) and a.find('(attributes)') else []
    full = bool(a.hash_n_read) and not any(a.ht[4 * i + 3] in (FREE, DELETED) for i in range(a.hash_n_read))
    no_slot = []
    if repl or fake_count or to_delete or full:
        with quiet():
            mpqadd.add_files(file_path, repl, to_delete=to_delete, fake_count=True, log=_nothing, no_slot=no_slot,
                             grow=sorted(all_items.values(), key=lambda n: (n.lower(), n)), slack=1 if full else 0)
    return {
        'listfile': len(all_items) if any(n == '(listfile)' for n, _d in repl) and '(listfile)' not in no_slot else 0,
        'fake_count': fake_count,
        'attributes': bool(to_delete),
        'no_slot': no_slot,
        'rewritten': [n for n, _d in rewritten if n not in no_slot],
    }


def check_untouched(a, b, name_list, done=()):
    done = set(n.lower() for n in done)
    n = 0
    name_list = list(name_list)
    with job_progress.stage('untouched_files'):
        remaining = [fname for fname in name_list if fname.lower() not in done]
        for k, ((fname, _bi, x), (_n, _bj, y)) in enumerate(zip(_le_many(a, remaining), _le_many(b, remaining))):
            job_progress.avanca(k + 1, len(remaining))
            if x is not None:
                if y != x:
                    raise RuntimeError('%s changed' % fname)
                n += 1
    return n


def check_content(original, output, exclude=(), extra_names=(), exclude_blocks=()):
    a = _open(original)
    b = _open(output)
    lf = _read(b, '(listfile)') or b''
    name_list = [line.strip() for line in lf.decode('utf-8', 'surrogateescape').splitlines() if line.strip()]
    name_list += list(mpqdoctor.PROBES) + list(mpqnames.BASE_NAMES) + list(extra_names)

    def _key(n):
        return n.replace('/', '\\').lower()

    outside = set(_key(x) for x in exclude) | set(SPECIAL_FILES)
    excluded_blocks = set(exclude_blocks) if exclude_blocks else ()
    out = {'identical': 0, 'different': [], 'missing_items': [], 'empty_files': [], 'unreadable_items': 0}
    unique_names = list(dict.fromkeys(name_list))
    the_whole, size = [], 0

    def flush():
        pairs = []
        for (n, r), x in zip(the_whole, a.read_batch([(n, r[1]) for n, r in the_whole])):
            if isinstance(x, Exception):
                out['unreadable_items'] += 1
            elif x is not None:
                try:
                    rb = b.find(n)
                    same = bool(rb) and a.same_data(b, n, bi=r[1], other_bi=rb[1])
                except Exception:
                    rb, same = None, False
                pairs.append((n, x, rb, same))
        got = iter(b.read_batch([(n, rb[1]) for n, _x, rb, same in pairs if rb and not same]))
        for n, x, rb, same in pairs:
            y = x if same else next(got) if rb else None
            if y is None or isinstance(y, Exception):
                (out['empty_files'] if not x else out['missing_items']).append(n)
            elif x != y:
                out['different'].append(n)
            else:
                out['identical'] += 1
    with quiet(), job_progress.stage('compare', 'Comparing the files'):
        for k, n in enumerate(unique_names):
            job_progress.avanca(k + 1, len(unique_names))
            if _key(n) in outside:
                continue
            try:
                r = a.find_locale(n) if a.find(n) else None
                if r and excluded_blocks and r[1] in excluded_blocks and b.find(n):
                    continue
                try:
                    rb = b.find(n) if r and a.already_read(n, r[1]) else None
                    equal = bool(rb) and a.same_data(b, n, bi=r[1], other_bi=rb[1])
                except Exception:
                    equal = False
                if equal:
                    out['identical'] += 1
                    continue
            except Exception:
                out['unreadable_items'] += 1
                continue
            if not r:
                continue
            the_whole.append((n, r))
            size += a.blocks[r[1]][2] if r[1] < len(a.blocks) else 0
            if size >= READ_AHEAD or len(the_whole) >= 512:
                flush()
                the_whole[:], size = [], 0
        flush()
    return out


def _map_tables(file_path):
    a = _open(file_path)
    name_list = listfile_names(a)
    return name_list, slk_patch.table_files(name_list, lambda n: _read(a, n)), _read(a, '(listfile)')


def data_fixes(entry, output, only_problems=None):
    name_list, file_set, lf = _map_tables(entry)
    modified, report = slk_patch.patch(file_set, only_problems)
    out = {'report': report, 'modified': sorted(modified), 'new_ones': sorted(n for n in modified if n not in file_set)}
    if not modified:
        return out
    repl = sorted(modified.items())
    if out['new_ones'] and lf is not None:
        body_text = lf.decode('utf-8', 'surrogateescape')
        line_list = [x for x in body_text.replace('\r\n', '\n').split('\n') if x.strip()]
        existing = set(x.strip().lower() for x in line_list)
        line_list += [n for n in out['new_ones'] if n.lower() not in existing]
        end_pos = '\r\n' if '\r\n' in body_text or not body_text else '\n'
        repl.append(('(listfile)', (end_pos.join(line_list) + end_pos).encode('utf-8', 'surrogateescape')))
    shutil.copyfile(entry, output)
    no_slot = []
    with quiet():
        mpqadd.add_files(output, repl, log=_nothing, no_slot=no_slot, grow=name_list + out['new_ones'])
    if no_slot:
        raise RuntimeError('data fixes: no table entry for %s' % ', '.join(no_slot))
    b = _open(output)
    for n, data_bytes in modified.items():
        if _read(b, n) != data_bytes:
            raise RuntimeError('data fixes: %s did not read back the same' % n)
    return out


def _error(e):
    return '%s: %s' % (type(e).__name__, e) if str(e) else type(e).__name__


def _part(output):
    base, ext = os.path.splitext(output)
    return base + '.part' + (ext or '.w3x')


def _same_file(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _remove_quietly(file_path):
    try:
        if file_path and os.path.isfile(file_path):
            os.remove(file_path)
    except OSError:
        pass


_LUA_TEXT = re.compile(r'"((?:[^"\\\n]|\\.){3,200})"')
_BESIDE_THE_MODULE = ('.xml', '.ini', '.txt', '.json', '.csv')
_LUA_TABLE = re.compile(r'\.(ini|xml)(?:\.([A-Za-z_]\w*)|\[\s*"([^"\n]{1,80})"\s*\])')
_LUA_CONFIG = re.compile(r'"((?:[^"\\\n]|\\\\)*?(?:\\\\|/))\.(?:ini|xml)Config"')


def _ehta_names(lua_modules):
    name_list = set()
    tables = set()
    folders = set()
    for fname, m in lua_modules.items():
        body_text = m.get('body_text')
        if not body_text:
            continue
        for ext, field_id, hash_key in _LUA_TABLE.findall(body_text):
            tables.add((ext, (field_id or hash_key).replace('/', '\\')))
        for folder in _LUA_CONFIG.findall(body_text):
            folders.add(folder.replace('\\\\', '\\').replace('/', '\\'))
        base = fname.replace('/', '\\')
        if base.lower().endswith('.lua'):
            base = base[:-4]
        name_list.update(base + e for e in _BESIDE_THE_MODULE)
        name_list |= mpqnames.mine_bytes(body_text.replace('\\\\', '\\').encode('utf-8'))
        for t in _LUA_TEXT.findall(body_text):
            t = t.replace('\\\\', '\\').replace('/', '\\')
            name_list.add(t)
            if t.lower().endswith('.mdl'):
                name_list.add(t[:-4] + '.mdx')
    for folder in folders:
        for ext, table in tables:
            name_list.add('%s%s\\%s.%s' % (folder, ext, table, ext))
    return name_list


def _unprotect_came(file_path, output, p, diag, res, all_items=True, jrp=True, keep=False, ehta=True, webp=True):
    part = _part(output)
    try:
        extras = []
        ehta_names = ()
        ehta_info = next((x for x in (diag.get('protections') or []) if x.get('code') == 'ehta'), None)
        if ehta and ehta_info:
            p('ehta')
            try:
                re = kk_ehta.map_own(file_path, do_decompile=True, progress=p)
                for fname, m in re['lua_modules'].items():
                    if 'body_text' not in m:
                        continue
                    details = kk_ehta._safe_name(fname)
                    extras.append(('ehta\\' + details.replace('/', '\\'), m['body_text'].encode('utf-8')))
                ehta_names = _ehta_names(re['lua_modules'])
                res['steps']['ehta'] = {'lua_modules': len(re['lua_modules']), 'written': len(extras),
                                        'instructions': re['instructions'], 'functions': re['functions'],
                                        'structured_count': re['structured_count'], 'listed_parts': re['listed_parts'],
                                        'error_list': re['error_list']}
            except kk_ehta.NoEhta:
                pass
            except (Exception, SystemExit) as e:
                res['steps']['ehta'] = {'err': _error(e)}
        p('name_list')
        r = kk_came.to_map(
            file_path,
            part,
            name_list=ehta_names,
            progress=p,
            all_items=all_items,
            jrp=jrp,
            keep_platform=keep,
            extras=extras,
            webp=webp,
        )
        if (r.get('webp') or {}).get('found'):
            res['steps']['webp_art'] = dict(r['webp'])
        res['steps']['came'] = {
            'record_count': r['record_count'],
            'named': r['named'],
            'unnamed': r['unnamed'],
            'hash_key': r['hash_key'],
            'files_in_map': r['files_in_map'],
            'all_items': r['all_items'],
            'jrp': r.get('jrp'),
            'platform': r.get('platform'),
        }
        if r['error_list']:
            raise RuntimeError('check: %d output file(s) not read back the same (%s)'
                               % (len(r['error_list']), ', '.join(r['error_list'][:5])))
        p('verify')
        res['output'] = part
        res['after_diag'] = diagnose(part)
        if webp and any(x['code'] == 'webp_art' for x in res['after_diag'].get('protections') or []):
            from doctor.models import webp_texture
            p('webp')
            t = part + '.webp'
            try:
                a = _open(part)
                webp_names = list(listfile_names(a)) + list(map_names(a))
                del a
                rw = webp_texture.convert_map(part, t, webp_names, log=_nothing)
                if rw['converted']:
                    os.replace(t, part)
                    w = res['steps'].setdefault('webp_art', {'found': 0, 'converted': 0, 'failed': 0})
                    w['found'] += rw['hits']
                    w['converted'] += rw['converted']
                    w['failed'] += len(rw['failures'])
                    res['after_diag'] = diagnose(part)
            finally:
                _remove_quietly(t)
        res['content'] = {'identical': r['files_in_map'], 'different': [], 'missing_items': [], 'empty_files': [],
                          'unnamed': r['unnamed']}
        os.replace(part, output)
        res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
        res['status'] = 'done' if (r['all_items'] or not r['unnamed']) else 'partial'
        res['left_out'] = [] if r['all_items'] else (['came_unnamed'] if r['unnamed'] else [])
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
        _remove_quietly(part)
    return res


def _unprotect_pack(file_path, output, p, res, all_items=True):
    from doctor.mpq import kk_mpqpack
    part = _part(output)
    try:
        p('name_list')
        r = kk_mpqpack.pack_to_map(file_path, part, (), True, p, all_items)
        res['steps']['kk_virtual_mpq'] = {'record_count': r['records'], 'named': r['records'] - r['unnamed'],
                                          'unnamed': r['unnamed'], 'files_in_map': r['map_file_count'],
                                          'all_items': all_items}
        if r['errors']:
            raise RuntimeError('check: %d output file(s) not read back the same (%s)'
                               % (len(r['errors']), ', '.join(r['errors'][:5])))
        p('verify')
        res['output'] = part
        res['after_diag'] = diagnose(part)
        res['content'] = {'identical': r['map_file_count'], 'different': [], 'missing_items': [], 'empty_files': [],
                          'unnamed': r['unnamed']}
        os.replace(part, output)
        res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
        res['status'] = 'done' if (all_items or not r['unnamed']) else 'partial'
        res['left_out'] = [] if all_items else (['came_unnamed'] if r['unnamed'] else [])
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
        _remove_quietly(part)
    return res


def _unprotect_japiw(file_path, output, p, res, options):
    part = _part(output)
    try:
        p('japiw')
        r = kk_japiw.to_map(file_path, part)
        step_size = {'file_set': r['japiw'], 'replaced': r['replaced'], 'new_ones': r['new_ones']}
        after_diag = diagnose(part)
        rest = set(x['code'] for x in after_diag['protections']) - set(BUTTON3_ONLY) - {'kk_japiw'}
        if rest and after_diag.get('fixable') == 'yes':
            r2 = unprotect(part, output, p, after_diag, options)
            if r2['status'] != 'nothing_selected':
                _remove_quietly(part)
                r2['before'] = res['before']
                r2.setdefault('steps', {})['japiw'] = step_size
                return r2
        os.replace(part, output)
        res['steps']['japiw'] = step_size
        res['output'] = os.path.abspath(output)
        res['after_diag'] = after_diag
        res['after_diag']['file_name'] = res['output']
        res['status'] = 'done'
        res['left_out'] = []
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
        _remove_quietly(part)
    return res


def _lua_engine(a, r):
    try:
        if r.get('script') in ('kkwe', 'j2b') or any(x['code'] in ('xm_package', 'xm_loose') for x in r['protections']):
            return True
        from doctor.script import ydwe_lua
        for fname in ('war3map.j', 'scripts\\war3map.j'):
            if a.find(fname):
                return bool(ydwe_lua.detect(a.read(fname).decode('latin-1')))
    except Exception:
        pass
    return False


def _rewrite_lua(file_path, output, res):
    from doctor.port import map_port
    part = _part(output)
    folder = tempfile.mkdtemp(prefix='devos_map_doctor_lua_')
    stats = os.path.splitext(output)[0] + '.report.txt'
    try:
        r = map_port.map_port(file_path, os.path.join(folder, 'port'), part, stats, log=_nothing, only_lua=True)
        if r.get('no_lua'):
            _remove_quietly(stats)
            return None
        if r.get('no_game'):
            _remove_quietly(stats)
            _remove_quietly(part)
            return {'no_game': r['no_game']}
        if r.get('err') or not str(r.get('result')).startswith('ported'):
            raise RuntimeError(r.get('err') or r.get('result'))
        os.replace(part, output)
        res.update(status='done', output=os.path.abspath(output), after_diag=diagnose(output))
        res['steps']['lua_reforged'] = {'stats': stats, 'result': r['result'], 'warnings': r.get('warnings')}
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
        _remove_quietly(part)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return res


def _unpack_xm_package(file_path, output, p, res, options, loose=False):
    from doctor.mpq import xm_pkg
    part = _part(output)
    aberto = part + '.xm.w3x'
    try:
        p('is_pack')
        if loose:
            rx = xm_pkg.loose_to_map(file_path, aberto, log=_nothing, real_script=step_on(options, 'xm_script'))
            rx = {'files': rx['files'], 'by_type': rx['by_type'], 'loose': True, 'real_script': rx['real_script'],
                  'bytes': rx['bytes']}
        else:
            rx = xm_pkg.unpack_to_map(file_path, aberto, bool(options and options.get('xm_keep_package') is True),
                                      log=_nothing, real_script=step_on(options, 'xm_script'))
        r2 = unprotect(aberto, part, p, None, dict(options or {}, xm_unpack=False, xm_open=False))
        if r2['status'] in ('nothing_to_do', 'nothing_selected'):
            os.replace(aberto, part)
            r2 = dict(r2, status='done', output=part, after_diag=diagnose(part))
        elif r2['status'] not in ('done', 'partial'):
            raise RuntimeError(r2.get('err') or r2['status'])
        if r2['status'] == 'partial' and all(x['code'] in ('xm_package', 'xm_loose') or x['code'] in BUTTON3_ONLY
                                          for x in (r2.get('after_diag') or {}).get('protections') or []):
            r2 = dict(r2, status='done')
        os.replace(part, output)
        res.update((k, v) for k, v in r2.items() if k not in ('before', 'steps'))
        res['steps'].update(r2.get('steps') or {})
        res['steps']['xm'] = rx
        res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
        _remove_quietly(part)
    finally:
        _remove_quietly(aberto)
    return res


def blank_shadows(a):
    name = 'war3map.shd'
    found = a.find(name)
    if not found:
        return {}
    try:
        if a.read(name, bi=found[1]) is not None:
            return {}
    except (ValueError, struct.error):
        pass
    from doctor.data import map_formats
    try:
        grid = map_formats.read_w3e(_read(a, 'war3map.w3e') or b'')
    except map_formats.Unreadable:
        return {}
    return {name: bytes((grid.info['width'] - 1) * (grid.info['height'] - 1) * 16)}


def unprotect(file_path, output, progress=None, diag=None, options=None):
    p = progress or _nothing
    diag = diag or diagnose(file_path, p)
    res = {
        'status': None,
        'output': None,
        'before': diag,
        'steps': {},
        'after_diag': None,
        'content': None,
        'err': None,
    }
    if _same_file(file_path, output) or _same_file(file_path, _part(output)):
        res['status'], res['err'] = 'failed', 'the output is the input map itself: the original is never written'
        return res
    sealed_codes = set(x['code'] for x in diag['protections'])
    if (
        options
        and options.get('lua_reforged') is True
        and diag.get('lua_engine')
        and diag['fixable'] in ('yes', 'nothing')
        and not ('jrp1' in sealed_codes and 'kk_came' not in sealed_codes)
    ):
        r = _rewrite_lua(file_path, output, res)
        if r is not None and 'no_game' in r:
            other = unprotect(file_path, output, p, diag, dict(options, lua_reforged=False))
            other['lua_no_game'] = r['no_game']
            return other
        if r is not None:
            return r
    if diag['fixable'] == 'is_pack' and (diag.get('is_pack') or {}).get('bitmask'):
        return _unprotect_masked_package(file_path, output, p, res)
    if diag['fixable'] == 'is_pack' and (diag.get('is_pack') or {}).get('mhec'):
        return _unprotect_mhec_package(file_path, output, p, res, options)
    if diag['fixable'] == 'is_pack' and ((diag.get('is_pack') or {}).get('xor_mdx') or
                                         (diag.get('is_pack') or {}).get('xor_blp')):
        return _fix_xor_package(file_path, output, p, res)
    if diag['fixable'] != 'yes':
        res['status'] = {'nothing': 'nothing_to_do'}.get(diag['fixable'], diag['fixable'])
        return res
    codes = set(x['code'] for x in diag['protections'])
    seal = next((x for x in diag['protections'] if x['code'] == 'platform_signature'), None)
    make_platform = bool(seal and seal.get('plugin')) and step_on(options, 'platform')
    res['for_button3'] = sorted(codes & set(BUTTON3_ONLY))
    if 'xm_package' in codes and step_on(options, 'xm_unpack'):
        return _unpack_xm_package(file_path, output, p, res, options)
    if 'xm_loose' in codes and step_on(options, 'xm_open'):
        return _unpack_xm_package(file_path, output, p, res, options, loose=True)
    if 'kk_came' in codes:
        if not step_on(options, 'mpq'):
            res['status'] = 'nothing_selected'
            return res
        return _unprotect_came(file_path, output, p, diag, res, all_items=step_on(options, 'came_todos'),
                               jrp=step_on(options, 'jrp_open'),
                               keep=bool(options and options.get('keep_platform_data') is True),
                               ehta=step_on(options, 'ehta_lua'), webp=step_on(options, 'webp_art'))
    if 'kk_virtual_mpq' in codes and (diag.get('kk_virtual_mpq') or {}).get('map_path'):
        if not step_on(options, 'mpq'):
            res['status'] = 'nothing_selected'
            return res
        return _unprotect_pack(file_path, output, p, res, all_items=step_on(options, 'came_todos'))
    if 'kk_japiw' in codes and step_on(options, 'mpq'):
        return _unprotect_japiw(file_path, output, p, res, options)
    if 'ntfs_copy' in codes:
        return _unprotect_ntfs_copy(file_path, output, p, diag, res, options)
    if 'xw3x' in codes:
        return _desprotege_xw3x(file_path, output, p, diag, res, options)
    if 'w3xe' in codes:
        return _unprotect_w3xe(file_path, output, p, diag, res, options)
    do_xor = 'xor_art' in codes and step_on(options, 'xor_art')
    do_webp = 'webp_art' in codes and step_on(options, 'webp_art')
    if (
        not codes
        - set(BUTTON3_ONLY)
        - set(LUA_ROUTE_ONLY)
        - set(LIMIT_ONLY)
        - set(['platform_signature'])
        - set(ONLY_ART)
        and not make_platform
        and not do_xor
        and not do_webp
    ):
        res['status'] = 'nothing_to_do'
        return res
    if 'unreadable_tables' in codes:
        return _unprotect_by_carving(file_path, output, p, diag, res)
    remove_mpq = bool(codes - set(BUTTON3_ONLY) - set(DATA_ONLY) - set(LUA_ROUTE_ONLY) - set(LIMIT_ONLY)
                      - set(['platform_signature']) - set(ONLY_ART)) \
        and step_on(options, 'mpq')
    data_only = [x for x in slk_patch.PROBLEMS if SLK_CODE[x] in codes and step_on(options, 'data:' + x)]
    prot_ids = next((x for x in diag['protections'] if x['code'] == 'scrambled_ids'), None)
    do_ids = bool(prot_ids and prot_ids.get('fixable')) and step_on(options, 'ids')
    if not (remove_mpq or data_only or do_ids or make_platform or do_xor or do_webp):
        res['status'] = 'nothing_selected'
        return res
    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_')
    try:
        src = file_path
        platform_blocks = set()
        if make_platform:
            p('platform')
            t = os.path.join(tmp, '0_plataforma.w3x')
            platform_report = platform_seal.unbind(src, t, seal)
            platform_blocks = set(platform_report.get('block_list') or (platform_report['bi'],))
            res['steps']['platform'] = dict((k, v) for k, v in platform_report.items() if k != 'block_list')
            src = t
        if 'sector512' in codes and remove_mpq:
            p('sector_bytes')
            t = os.path.join(tmp, '0_sector.w3x')
            a = _open(src)
            sector_names = map_names(a)
            blank = blank_shadows(a)
            del a
            reg = _Record()
            try:
                with quiet(reg):
                    rs = mpq_rebuild.rebuild(src, t, sector_names, replacements=blank, sector_shift=3, level=6,
                                             log=_nothing)
            except SystemExit as e:
                raise RuntimeError('mpq_rebuild: %s' % e)
            if (rs or {}).get('error_list') or not os.path.isfile(t):
                raise RuntimeError('mpq_rebuild: %s' % ((rs or {}).get('error_list') or reg.body_text().strip()[-200:]))
            src = t
            res['steps']['sector_bytes'] = True
            if blank:
                res['steps']['blank_shadows'] = True
        if 'sprotect' in codes and remove_mpq:
            p('sprotect')
            t = os.path.join(tmp, '1_sprotect.w3x')
            reg = _Record()
            try:
                with quiet(reg):
                    sprotect_fix.CRYPT = sprotect_fix.init_crypt()
                    sprotect_fix.fix(src, t)
            except SystemExit as e:
                raise RuntimeError('sprotect_fix: %s' % e)
            if not os.path.isfile(t):
                raise RuntimeError('sprotect_fix: %s' % ''.join(reg.body_text().strip().splitlines()[-1:]))
            src = t
            res['steps']['sprotect'] = True
        modified, name_list, virtual = [], [], False
        if remove_mpq or do_ids:
            a = _open(src)
            virtual = mpqdoctor.virtual_tables(a)
            name_list = []
            if not virtual:
                p('name_list')
                name_list = map_names(a)
            del a
        if remove_mpq:
            p('repair')
            t = os.path.join(tmp, '2_fix.w3x')
            details = {}
            reg = _Record()
            fake_list = step_on(options, 'fake_list')
            with quiet(reg):
                out = mpqdoctor.fix(
                    src,
                    t,
                    name_list=name_list,
                    clean_alias=True,
                    prefix_hm3w=True,
                    hide_junk=fake_list,
                    hide_copies=fake_list,
                    report=details,
                )
            if out is None or not os.path.isfile(t):
                raise RuntimeError('mpqdoctor.fix: %s' % ''.join(reg.body_text().strip().splitlines()[-1:]))
            res['steps']['repair'] = details
            src = t
            if not virtual and step_on(options, 'listing'):
                p('listing')
                res['steps']['listing'] = _listfile_and_fake(src, name_list)
        if do_ids:
            p('ids')
            t = os.path.join(tmp, '3_ids.w3x')
            reg = _Record()
            try:
                with quiet(reg):
                    rc = object_ids.main(['object_ids.py', src, t])
            except SystemExit as e:
                raise RuntimeError('object_ids: %s' % e)
            if rc or not os.path.isfile(t):
                raise RuntimeError('object_ids: %s' % ''.join(reg.body_text().strip().splitlines()[-1:]))
            res['steps']['ids'] = prot_ids['n']
            modified += list(OBJECT_IDS_FILES)
            src = t
        if remove_mpq:
            data_only = [x for x in slk_patch.PROBLEMS if step_on(options, 'data:' + x)]
        if data_only:
            p('data_bytes')
            t = os.path.join(tmp, '4_data.w3x')
            res['steps']['data_bytes'] = data_fixes(src, t, None if len(data_only) == len(slk_patch.PROBLEMS)
                                                         else data_only)
            if res['steps']['data_bytes']['modified']:
                modified += res['steps']['data_bytes']['modified']
                src = t
        if do_xor:
            from doctor.models import xor_package
            p('xor')
            t = os.path.join(tmp, '5_xor.w3x')
            rx = xor_package.decode_archive(src, t, log=_nothing, swap_names=True)
            replaced = set(rx['block_list'])
            a = _open(src)
            for n in list(listfile_names(a)) + list(name_list):
                achou = a.find(n)
                if achou and achou[1] in replaced:
                    modified.append(n)
            del a
            res['steps']['xor_art'] = dict((k, v) for k, v in rx.items() if k not in ('sha256', 'block_list'))
            src = t
        if do_webp:
            from doctor.models import webp_texture
            p('webp')
            t = os.path.join(tmp, '6_webp.w3x')
            a = _open(src)
            webp_names = list(listfile_names(a)) + list(name_list) + list(map_names(a))
            del a
            rw = webp_texture.convert_map(src, t, webp_names, log=_nothing)
            res['steps']['webp_art'] = {'found': rw['hits'], 'converted': rw['converted'],
                                        'failed': len(rw['failures'])}
            if rw['converted']:
                modified += rw['name_list']
                src = t
        p('save')
        part = _part(output)
        res['output'] = part
        shutil.copyfile(src, part)
        p('verify')
        res['after_diag'] = diagnose(part)
        res['content'] = c = check_content(file_path, part, exclude=modified, extra_names=name_list,
                                           exclude_blocks=platform_blocks)
        if c['different'] or c['missing_items']:
            raise RuntimeError('check: %d different file(s), %d missing'
                               % (len(c['different']), len(c['missing_items'])))
        os.replace(part, output)
        res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
        left_out = left_out_on_purpose(codes, options)
        if remove_mpq and not virtual and not step_on(options, 'listing'):
            left_out |= {'fake_entries', 'full_hash_table'}
        res['left_out'] = sorted(set(x['code'] for x in res['after_diag']['protections']) & left_out)
        res['status'] = 'partial' if [x for x in res['after_diag']['protections'] if x['code'] not in BUTTON3_ONLY and
                                      x['code'] not in left_out] else 'done'
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
    finally:
        if res['err'] is not None:
            _remove_quietly(res['output'])
            res['output'] = None
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def _unprotect_ntfs_copy(file_path, output, p, diag, res, options=None):
    p('ntfs')
    t, details = restore_copy(file_path)
    if t is None:
        res['status'] = 'failed'
        res['err'] = 'ntfs_desfaz: %s' % details.get('err')
        return res
    res['steps']['ntfs'] = dict((k, v) for k, v in details.items() if k in ('lznt1', 'lost', 'grown', 'tables'))
    return _unprotect_restored(t, output, p, res, options)


def _unprotect_w3xe(file_path, output, p, diag, res, options=None):
    p('w3xe')
    t, details = restore_w3xe(file_path)
    if t is None:
        res['status'] = 'failed'
        res['err'] = 'w3xe: %s' % details.get('err')
        return res
    res['steps']['w3xe'] = dict((k, v) for k, v in details.items() if k in ('header_size', 'payload_size'))
    return _unprotect_restored(t, output, p, res, options)


def _desprotege_xw3x(file_path, output, p, diag, res, options=None):
    p('xw3x')
    t, details = xw3x.restore(file_path)
    if t is None:
        res['status'] = 'failed'
        res['err'] = 'xw3x: %s' % details.get('err')
        return res
    res['steps']['xw3x'] = dict((k, v) for k, v in details.items()
                                if k in ('format', 'total', 'payload_end', 'chunks', 'tamanho_original'))
    return _unprotect_restored(t, output, p, res, options)


def _unprotect_restored(t, output, p, res, options=None):
    r2 = unprotect(t, output, p, diagnose(t, _ntfs=False), options)
    if r2['status'] in ('nothing_to_do', 'nothing_selected'):
        try:
            p('save')
            part = _part(output)
            res['output'] = part
            shutil.copyfile(t, part)
            p('verify')
            res['after_diag'] = diagnose(part, _ntfs=False)
            os.replace(part, output)
            res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
            res['status'] = (
                'partial' if [x for x in res['after_diag']['protections'] if x['code'] not in BUTTON3_ONLY] else 'done'
            )
        except (Exception, SystemExit) as e:
            res['status'] = 'failed'
            res['err'] = _error(e)
        finally:
            if res['err'] is not None:
                _remove_quietly(res['output'])
                res['output'] = None
        return res
    if r2.get('status') == 'partial' and any(x['code'] == 'unreadable_tables'
                                             for x in (r2.get('after_diag') or {}).get('protections') or []):
        r3 = _unprotect_by_carving(t, output, p, None, {'steps': {}, 'output': None, 'err': None})
        if r3.get('status') in ('done', 'partial'):
            r2 = dict(r2, **dict((k, r3.get(k)) for k in ('status', 'output', 'after_diag', 'content', 'err')))
            r2['steps'] = dict(r2.get('steps') or {}, carver=r3['steps'].get('carver'))
    for k in ('status', 'output', 'after_diag', 'content', 'err'):
        res[k] = r2.get(k)
    if 'left_out' in r2:
        res['left_out'] = r2['left_out']
    res['steps'].update(r2.get('steps') or {})
    return res


def _unprotect_by_carving(file_path, output, p, diag, res):
    from doctor.mpq import carver
    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_')
    try:
        p('carver')
        t = os.path.join(tmp, '0_carved' + (os.path.splitext(output)[1] or '.w3x'))
        with quiet():
            rc = carver.carve(file_path, t)
        if rc.get('err') or rc.get('write_errors') or not os.path.isfile(t):
            raise RuntimeError('carver: %s' % (rc.get('err') or rc.get('write_errors')))
        if rc.get('missing_w3i') or rc.get('missing_script'):
            raise RuntimeError('carver: the %s was not found by content'
                               % ('war3map.w3i' if rc.get('missing_w3i') else 'script'))
        res['steps']['carver'] = dict(
            (k, rc.get(k))
            for k in (
                'members',
                'encrypted_count',
                'uncompressed',
                'name_list',
                'file_set',
                'holes',
                'unreadable_items',
                'default_value',
            )
        )
        p('save')
        part = _part(output)
        res['output'] = part
        shutil.copyfile(t, part)
        p('verify')
        res['after_diag'] = diagnose(part)
        res['content'] = {'identical': rc['file_set'], 'different': [], 'missing_items': [], 'empty_files': [],
                          'unreadable_items': rc.get('unreadable_items', 0), 'carved': True}
        os.replace(part, output)
        res['output'] = res['after_diag']['file_name'] = os.path.abspath(output)
        leftover = (rc.get('name_list') or {}).get('unnamed') or rc.get('holes') or rc.get('unreadable_items') or \
            [x for x in res['after_diag']['protections'] if x['code'] not in BUTTON3_ONLY]
        res['status'] = 'partial' if leftover else 'done'
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
    finally:
        if res.get('err') is not None:
            _remove_quietly(res.get('output'))
            res['output'] = None
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def target_version(file_path, version_num, open_archive=None):
    from doctor.fix import editor_version
    v = editor_version.normalize(version_num)
    if v != 'auto':
        return v
    try:
        a = (open_archive or _open)(file_path)
        return editor_version.made_for(file_path, _read(a, 'war3map.w3i'))[0]
    except Exception:
        return None


def opens_in_editor(d, version_num=None, open_archive=None):
    ed = d.get('editor') or {}
    if ed.get('status') == 'ready':
        return True
    if version_num is None or ed.get('status') != 'needs_work' or not ed.get('trigger_list'):
        return False
    codes = set(x['code'] for x in d.get('protections') or [])
    if ed.get('w3i') not in ('ok', 'new') or ed.get('missing_items') or codes & set(EDITOR_BLOCKERS) or \
            d.get('script') not in EDITOR_SCRIPTS or d.get('kind') == 'campaign_info':
        return False
    try:
        from doctor.fix import editor_version
        a = (open_archive or _open)(d['file_name'])
        return not wtg_triggers.needs_regeneration(_read(a, 'war3map.wtg'), wtg_triggers.arities(
            editor_version.trigger_data_text(version_num)))
    except Exception:
        return False


def version_block(file_path, version_num, open_archive=None):
    from doctor.fix import editor_version
    try:
        a = (open_archive or _open)(file_path)
        c = editor_version.check_map(version_num, lambda n: _read(a, n))
    except Exception:
        return None
    return '; '.join(t for _c, t in c['blocks']) or None


NO_EFFECT_ON_VERSION = ('fake_header', 'missing_hm3w', 'read_only', 'sector512', 'full_hash_table', 'declared_size',
                        'alias', 'fake_files', 'script_decoy', 'inflated_counts', 'invalid_doodad',
                        'script_kkwe', 'script_j2b', 'lua_wc3fuscator', 'lua_layers', 'platform_signature', 'xor_art',
                        'webp_art') + DATA_ONLY


def _block_before(file_path, version_num, diag, open_archive=None):
    if any(x['code'] not in NO_EFFECT_ON_VERSION for x in diag.get('protections') or ()):
        return None
    return version_block(file_path, version_num, open_archive)


def _opener():
    aberto = {}

    def open_archive(file_path):
        hash_key = os.path.normcase(os.path.abspath(file_path))
        if hash_key not in aberto:
            aberto.clear()
            aberto[hash_key] = _open(file_path)
        return aberto[hash_key]
    return open_archive, aberto


def prepare_for_editor(file_path, output, progress=None, diag=None, safe_units=True, unprotection=None, extra_ids=(),
                       options=None, version_num=None, write_ready=False):
    p = progress or _nothing
    diag = diag or diagnose(file_path, p, extra_ids=extra_ids)
    if options is not None and 'safe_units' in options:
        safe_units = step_on(options, 'safe_units')
    res = {'status': None, 'output': None, 'before': diag, 'unprotection': None, 'editor': None, 'after_diag': None,
           'err': None}
    open_archive, aberto = _opener()
    version_num = target_version(file_path, version_num, open_archive)
    res['editor_version_used'] = version_num
    if _same_file(file_path, output) or _same_file(file_path, _part(output)):
        res['status'], res['err'] = 'failed', 'the output is the input map itself: the original is never written'
        return res
    if diag['fixable'] in ('not_a_map', 'cannot_read', 'impossible', 'unreadable', 'incomplete', 'is_pack'):
        res['status'] = diag['fixable']
        return res
    if version_num is not None:
        from doctor.fix import editor_version
        from doctor.data import wc3_versions
        if getattr(sys, 'frozen', False):
            p('download')
            wc3_versions.ensure(lambda s: None)
        if not editor_version.available(version_num):
            res['status'] = 'no_version_files'
            reason = getattr(wc3_versions, '_DOWNLOAD', {}).get('failed')
            if getattr(sys, 'frozen', False):
                res['err'] = ('the program downloads them once, %d MB from its own site%s; check the connection and '
                              'try again, or choose the Reforged World Editor'
                              % (wc3_versions.DATA_ZIP['size'] >> 20,
                                 (', and the download failed: %s' % reason) if reason else ''))
            else:
                res['err'] = ('the data pack of that version is not here (WC3_VERSIONS_DATA, or the Doctor data folder '
                              'built by wc3_versoes.py); choose the Reforged World Editor')
            if version_num == editor_version.JN and not editor_version.jn_trigger_data_bytes():
                res['err'] = (
                    'the TriggerData of the JassNative Editor is missing or changed (ref/jn/TriggerData.txt); '
                    'choose another World Editor'
                )
            return res
        options = dict(options or {}, **dict(('data:' + x, False) for x in slk_patch.PROBLEMS))
        if unprotection is not None and ((unprotection.get('steps') or {}).get('data_bytes') or {}).get('modified'):
            unprotection = None
    status = diag['editor'].get('status')
    if status == 'campaign_needs_work':
        if version_num is not None:
            res['status'], res['err'] = 'wrong_editor_version', 'a campaign: only the Reforged route opens it'
            return res
        return _prepare_campaign_for_editor(file_path, output, p, diag, res, safe_units, unprotection, options)
    data_bytes = set(SLK_CODE[x] for x in slk_patch.PROBLEMS if step_on(options, 'data:' + x)) & \
        set(x['code'] for x in diag['protections'])
    if version_num is not None and opens_in_editor(diag, version_num, open_archive):
        status = 'ready'
    if version_num is not None and status == 'ready':
        block_reason = version_block(file_path, version_num, open_archive)
        if block_reason:
            res['status'], res['err'] = 'wrong_editor_version', block_reason
            return res
    if status == 'ready' and not data_bytes and write_ready:
        return _write_ready(file_path, output, p, res, extra_ids, version_num)
    if status != 'needs_work' and not (status == 'ready' and data_bytes):
        res['status'] = 'nothing_to_do' if status == 'ready' else status
        return res
    if version_num is not None and status == 'needs_work':
        block_reason = _block_before(file_path, version_num, diag, open_archive)
        if block_reason:
            res['status'], res['err'] = 'wrong_editor_version', block_reason
            return res
    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_')
    try:
        src = file_path
        name_list = None
        if set(x['code'] for x in diag['protections']):
            if unprotection is not None and any(((unprotection.get('steps') or {}).get(k) or {}).get('all_items')
                                                for k in ('came', 'kk_virtual_mpq')):
                unprotection = None
            if unprotection is not None:
                r1 = unprotection
                t = r1.get('output')
                if r1.get('status') in ('done', 'partial') and not (t and os.path.isfile(t)):
                    raise RuntimeError('unprotect: the output %r of button 2 no longer exists' % t)
            else:
                t = os.path.join(tmp, '1_unprotected.w3x')
                options_d = options
                if any(x['code'] == 'kk_came' or (x['code'] == 'kk_virtual_mpq' and x.get('map_path'))
                       for x in diag['protections']) and \
                        (options is None or 'came_todos' not in options):
                    options_d = dict(options or {}, came_todos=False, keep_platform_data=False)
                aberto.clear()
                r1 = unprotect(file_path, t, p, diag, options_d)
            res['unprotection'] = r1
            if r1['status'] in ('done', 'partial'):
                src = t
            elif r1['status'] not in ('nothing_to_do', 'nothing_selected'):
                raise RuntimeError('unprotect: %s' % (r1['err'] or r1['status']))
            if src != file_path:
                b = open_archive(src)
                lf = _read(b, '(listfile)') or b''
                name_list = [
                    line.strip() for line in lf.decode('utf-8', 'surrogateescape').splitlines() if line.strip()
                ] or None
                del b
        script_kind = diag.get('script')
        if src != file_path and (res.get('unprotection') or {}).get('after_diag'):
            script_kind = res['unprotection']['after_diag'].get('script') or script_kind
        if script_kind in editor_prep.COMPILED_SCRIPT:
            p('script')
            t = os.path.join(tmp, '2_script.w3x')
            with quiet():
                res['script'] = editor_prep.script_restore(src, t, script_kind, log=_nothing,
                                                           classic=bool(version_num), aberto=open_archive(src))
            src = t
            name_list = None
        t = os.path.join(tmp, '2b_texts.w3x')
        try:
            with quiet():
                r_texts = editor_prep.texts_back(src, t, log=_nothing, aberto=open_archive(src))
        except (Exception, SystemExit) as e:
            r_texts = None
            res['texts_back'] = {'err': _error(e)}
        if r_texts:
            res['texts_back'] = r_texts
            src = t
        if name_list is None:
            p('name_list')
            name_list = map_names(open_archive(src))
        if step_on(options, 'slk_objects'):
            _b = open_archive(src)
            _slk = any(_b.find(_t) for _t in ('Units\\UnitData.slk', 'Units\\ItemData.slk',
                                              'Units\\AbilityData.slk'))
            del _b
            if _slk:
                p('slk_objects')
                aberto.clear()
                from doctor.fix import slk_objects
                t = os.path.join(tmp, '3_slk_objects.w3x')
                with quiet():
                    slk_rep = slk_objects.fix(
                        src,
                        t,
                        job_progress.call_expr(),
                        version=editor_version.base_version(version_num) if version_num else '3.0',
                    )
                res['slk_objects'] = dict((k, v) for k, v in slk_rep.items()
                                          if k in ('state', 'lines', 'written', 'reason', 'error'))
                if slk_rep.get('state') == 'done' and os.path.isfile(t):
                    src = t
                    name_list = list(name_list or []) + [
                        n for n in slk_rep.get('written') or [] if n not in (name_list or [])
                    ]
        p('editor')
        part = _part(output)
        res['output'] = part
        _warnings = []
        with quiet():
            details, _assembled = editor_prep.prepare(src, part, name_list, log=lambda s: _warnings.append(str(s)),
                                                   safe_units=safe_units, extra_ids=extra_ids,
                                                   options=options, version_num=version_num, aberto=open_archive(src))
        aberto.clear()
        details['warnings'] = list(dict.fromkeys(([TEXTS_NOT_BACK] if (res.get('texts_back') or {}).get('err')
                                                   else []) + list(details.get('warnings') or []) + [
            x for x in _warnings if ': ' in x and ('Error' in x or 'error' in x or 'failed' in x or 'not ' in x)]))[:12]
        if res.get('script'):
            details['script_restore'] = res['script']
        res['editor'] = details
        if details['failures']:
            raise RuntimeError('editor_prep: %s' % '; '.join(details['failures']))
        p('verify')
        res['after_diag'] = after_diag = diagnose(
            part, extra_ids=extra_ids, doodads_version=editor_version.base_version(version_num) if version_num else None
        )
        os.replace(part, output)
        res['output'] = after_diag['file_name'] = os.path.abspath(output)
        res['status'] = 'done' if opens_in_editor(after_diag, version_num) else 'partial'
    except (Exception, SystemExit) as e:
        res['status'] = 'script_cut_off' if isinstance(e, editor_prep.ScriptCutOff) else \
            'script_not_restored' if isinstance(e, editor_prep.ScriptNotRestored) else \
            'wrong_editor_version' if isinstance(e, editor_prep.EditorVersionMismatch) else 'failed'
        res['err'] = str(e) if isinstance(e, (editor_prep.ScriptNotRestored, editor_prep.EditorVersionMismatch)) else \
            _error(e)
    finally:
        aberto.clear()
        if res['err'] is not None:
            _remove_quietly(res['output'])
            res['output'] = None
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def _write_ready(file_path, output, p, res, extra_ids, version_num):
    try:
        p('save')
        part = _part(output)
        res['output'] = part
        shutil.copyfile(file_path, part)
        p('verify')
        if version_num:
            from doctor.fix import editor_version
        res['after_diag'] = after_diag = diagnose(
            part, extra_ids=extra_ids, doodads_version=editor_version.base_version(version_num) if version_num else None
        )
        os.replace(part, output)
        res['output'] = after_diag['file_name'] = os.path.abspath(output)
        res['status'] = 'done' if opens_in_editor(after_diag, version_num) else 'partial'
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
    finally:
        if res['err'] is not None:
            _remove_quietly(res['output'])
            res['output'] = None
    return res


def _prepare_campaign_for_editor(file_path, output, p, diag, res, safe_units, unprotection, options=None):
    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_')
    try:
        src = file_path
        if [x for x in diag['protections'] if x['code'] not in BUTTON3_ONLY]:
            r1 = unprotection
            if r1 is None:
                r1 = unprotect(file_path, os.path.join(tmp, '1_unprotected.w3n'), p, diag, options)
            res['unprotection'] = r1
            if r1['status'] in ('done', 'partial'):
                src = r1['output']
            elif r1['status'] != 'nothing_to_do':
                raise RuntimeError('unprotect: %s' % (r1['err'] or r1['status']))
        a = _open(src)
        campaign_ids = doodads.map_ids(a, ('war3campaign.w3d', 'war3campaign.w3b'))
        replacements = []
        map_list = []
        for i, m in enumerate((diag.get('campaign_info') or {}).get('map_list') or []):
            if m.get('editor') == 'ready':
                continue
            p('editor')
            ext = os.path.splitext(m['fname'])[1].lower()
            ent = os.path.join(tmp, 'map%03d%s' % (i, ext))
            out_path = os.path.join(tmp, 'map%03d_editor%s' % (i, ext))
            b = _read(a, m['fname'])
            if not b:
                map_list.append({'fname': m['fname'], 'status': 'unreadable'})
                continue
            with open(ent, 'wb') as f:
                f.write(b)
            r = prepare_for_editor(ent, out_path, safe_units=safe_units, extra_ids=campaign_ids)
            map_list.append({'fname': m['fname'], 'status': r['status'], 'err': r.get('err')})
            if r['status'] in ('done', 'partial') and os.path.isfile(out_path):
                with open(out_path, 'rb') as f:
                    replacements.append((m['fname'], f.read()))
        campaign_names = map_names(a)
        del a
        res['editor'] = {'map_list': map_list, 'failures': [], 'new_ones': [], 'campaign_info': True}
        if not replacements and (src == file_path or [x for x in map_list if x['status'] != 'nothing_to_do']):
            raise RuntimeError('no campaign map could be prepared: %s'
                               % ', '.join('%s (%s)' % (x['fname'], x['status']) for x in map_list))
        part = _part(output)
        res['output'] = part
        shutil.copyfile(src, part)
        if replacements:
            with quiet():
                mpqadd.add_files(part, replacements, log=_nothing, no_slot=[], fake_count=True, grow=campaign_names)
        p('verify')
        res['after_diag'] = after_diag = diagnose(part)
        b2 = _open(part)
        for fname, data_bytes in replacements:
            if _read(b2, fname) != data_bytes:
                res['content'] = {'different': [fname], 'missing_items': []}
                raise RuntimeError('check: %s read back differently in the campaign' % fname)
        del b2
        os.replace(part, output)
        res['output'] = after_diag['file_name'] = os.path.abspath(output)
        res['status'] = 'done' if after_diag['editor'].get('status') == 'ready' else 'partial'
    except (Exception, SystemExit) as e:
        res['status'] = 'failed'
        res['err'] = _error(e)
    finally:
        if res['err'] is not None:
            _remove_quietly(res['output'])
            res['output'] = None
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def free_output(file_path, suffix, ext=None):
    base, ext0 = os.path.splitext(file_path)
    if ext is None:
        ext = ext0 if ext0.lower() in ('.w3x', '.w3m', '.w3n') + PACKAGE_EXTENSIONS else '.w3x'
    cand = base + suffix + ext
    k = 2
    while True:
        if not os.path.exists(cand):
            try:
                fd = os.open(cand, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0))
            except FileExistsError:
                pass
            except OSError:
                return cand
            else:
                os.close(fd)
                _RESERVED_OUTPUTS.add(os.path.normcase(os.path.abspath(cand)))
                return cand
        cand = '%s%s (%d)%s' % (base, suffix, k, ext)
        k += 1


_RESERVED_OUTPUTS = set()


def is_reserved(file_path):
    return bool(file_path) and os.path.normcase(os.path.abspath(file_path)) in _RESERVED_OUTPUTS


def release_reserved(file_path):
    if not file_path:
        return False
    hash_key = os.path.normcase(os.path.abspath(file_path))
    if hash_key not in _RESERVED_OUTPUTS:
        return False
    _RESERVED_OUTPUTS.discard(hash_key)
    try:
        if os.path.isfile(file_path) and os.path.getsize(file_path) == 0:
            os.remove(file_path)
            return True
    except OSError:
        pass
    return False
