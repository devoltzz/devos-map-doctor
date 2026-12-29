# The window: the HTML page in WebView2, and the worker process that runs each job.
import base64
import hashlib
import json
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import webbrowser


HERE = os.path.dirname(os.path.abspath(__file__))
APP = "Devo's Map Doctor"
MAP_TYPES = (
    'Warcraft III maps campaigns and art packages (*.w3x;*.w3m;*.w3n;*.xw3x;*.mix;*.asi;*.dll;*.mpq;*.w3mod;*.xmpq)',
    'Warcraft III maps and campaigns (*.w3x;*.w3m;*.w3n;*.xw3x)',
    'Art packages (*.mix;*.asi;*.dll;*.mpq;*.w3mod;*.xmpq)',
    'All files (*.*)',
)
NO_WINDOW = 0x08000000


def ui_folder():
    bases = [getattr(sys, '_MEIPASS', None), os.path.dirname(os.path.abspath(sys.argv[0])), HERE]
    for base in bases:
        for name in ('ui', 'doctor_ui'):
            if base and os.path.isfile(os.path.join(base, name, 'index.html')):
                return os.path.join(base, name)
    raise OSError('the interface files (ui/index.html) are missing')


def settings_path():
    if sys.platform.startswith('linux'):
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')
    else:
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'DevosMapDoctor', 'settings.json')


def load_settings():
    try:
        with open(settings_path(), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


_SETTINGS_LOCK = threading.Lock()


def save_settings(data):
    p = settings_path()
    tmp = '%s.%d.%d.new' % (p, os.getpid(), threading.get_ident())
    with _SETTINGS_LOCK:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=1)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def worker_command():
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--worker']
    return [sys.executable, os.path.abspath(sys.argv[0]), '--worker']


def cache_base():
    from doctor.data import memo
    return memo.default_folder()


_ENGINE = []


def _engine_identity():
    if not _ENGINE:
        if getattr(sys, 'frozen', False):
            _ENGINE.append(('exe',) + tuple(_stamp(sys.executable)))
        else:
            _ENGINE.append(('code', _engine_code_stamp()))
    return _ENGINE[0]


def _engine_code_stamp():
    here = os.path.dirname(os.path.abspath(__file__))
    roots = [here] + [os.path.normpath(os.path.join(here, '..', '..', 'common', d))
                      for d in ('scripts', 'kk', 'cheatpacks', 'app')]
    newest = 0
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for f in files:
                try:
                    newest = max(newest, os.stat(os.path.join(folder, f)).st_mtime_ns)
                except OSError:
                    pass
    return newest


def _cache_file(path):
    st = os.stat(path)
    key = hashlib.sha1(('%s|%d|%d|%d' % (os.path.abspath(path).lower(), st.st_size, st.st_mtime_ns,
                                         st.st_ctime_ns)).encode())
    key.update(repr(_engine_identity()).encode('utf-8', 'surrogateescape'))
    key = key.hexdigest()
    folder = os.environ.get('DOCTOR_CACHE') or cache_base()
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, 'diag_%s.pickle' % key)


def _cached(path):
    p = _cache_file(path)
    try:
        with open(p, 'rb') as f:
            d = pickle.load(f)
    except OSError:
        return None
    except Exception:
        try:
            os.remove(p)
        except OSError:
            pass
        return None
    if not isinstance(d, dict):
        return None
    try:
        os.utime(p)
    except OSError:
        pass
    return d


def plan_job(job):
    try:
        if job.get('task') == 'open' or not job.get('map'):
            return job
        d = _cached(job['map'])
        if d is None:
            return job
        from doctor.app import job_progress
        return dict(job, plan_feats=job_progress.content_features(d))
    except Exception:
        return job


def cached_diagnosis(D, path, progress):
    d = _cached(path)
    if d is not None:
        pk = d.get('is_pack') or {}
        if pk.get('mhec') and not pk.get('mhec_has_key'):
            pk['mhec_has_key'] = D.package_mhec(path)[1]
        return d
    d = D.diagnose(path, progress)
    p = _cache_file(path)
    tmp = '%s.%d.new' % (p, os.getpid())
    try:
        with open(tmp, 'wb') as f:
            pickle.dump(d, f)
        os.replace(tmp, p)
    except (OSError, pickle.PickleError, TypeError, AttributeError, RecursionError):
        try:
            os.remove(tmp)
        except OSError:
            pass
    return d


TAB_MEMO = False
TAB_MEMO_TASKS = ('card', 'files', 'cheatpacks', 'qol', 'triggers', 'models_list', 'translation_groups', 'reforged')
TAB_MEMO_BYTES = 32 << 20


def _stamp(path):
    try:
        st = os.stat(path)
        return path, st.st_size, st.st_mtime_ns
    except OSError:
        return path, None


def _tab_memo_key(job, task):
    from doctor.data import memo
    other = sorted((k, repr(v)) for k, v in job.items() if k not in ('task', 'map', 'quiet'))
    game, code = None, None
    try:
        from doctor.data import casc_wc3
        game = (_stamp(os.path.join(casc_wc3.DEFAULT_GAME, '.build.info')),
                _stamp(os.path.join(casc_wc3.DEFAULT_GAME, casc_wc3.PACK_MANIFEST)))
    except Exception:
        pass
    try:
        from doctor.mpq import mpqnames
        index = (_stamp(mpqnames.INDEX), _stamp(mpqnames.BIG_INDEX))
    except Exception:
        index = None
    if not getattr(sys, 'frozen', False):
        code = _engine_code_stamp()
    return memo.key(task, memo.file_key(job['map']), other, game, index, code)


def tab_memo(job, task, make):
    from doctor.data import memo
    if not (TAB_MEMO and task in TAB_MEMO_TASKS and job.get('map') and memo.folder()):
        return make()
    if task == 'reforged' and job.get('version'):
        return make()
    try:
        k = _tab_memo_key(job, task)
    except (OSError, ValueError):
        return make()
    r = memo.load('tab', k)
    if isinstance(r, dict):
        if task == 'reforged':
            r['versions'] = game_versions()
        return r
    r = make()
    if isinstance(r, dict) and not r.get('error'):
        try:
            size = len(pickle.dumps(r, protocol=pickle.HIGHEST_PROTOCOL))
        except Exception:
            size = TAB_MEMO_BYTES + 1
        if size <= TAB_MEMO_BYTES:
            memo.save('tab', k, r)
    return r


RESTORE_MEMO_TASKS = ('triggers', 'editor')
RESTORE_MEMO_BYTES = 256 << 20


def _restore_memo_on(task):
    from doctor.data import memo
    if not (TAB_MEMO and task in RESTORE_MEMO_TASKS and memo.folder()):
        return None
    from doctor.triggers import trigger_restore
    game = None
    try:
        from doctor.data import casc_wc3
        game = (_stamp(os.path.join(casc_wc3.DEFAULT_GAME, '.build.info')),
                _stamp(os.path.join(casc_wc3.DEFAULT_GAME, casc_wc3.PACK_MANIFEST)))
    except Exception:
        pass
    engine = _engine_identity()

    def key_of(k):
        return memo.key('restore', k, engine, game)

    def load(k):
        return memo.load('restore', key_of(k))

    def save(k, data):
        if len(data) <= RESTORE_MEMO_BYTES:
            memo.save('restore', key_of(k), data)
    trigger_restore.RESTORE_MEMO[0] = (load, save)

    def off():
        trigger_restore.RESTORE_MEMO[0] = None
    return off


def _jsonable(x):
    if isinstance(x, dict):
        return dict((str(k), _jsonable(v)) for k, v in x.items())
    if isinstance(x, (list, tuple, set, frozenset)):
        return [_jsonable(v) for v in x]
    if isinstance(x, bytes):
        return base64.b64encode(x).decode('ascii')
    if isinstance(x, float) and (x != x or x in (float('inf'), float('-inf'))):
        return None
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)


STYLE = {'heading': 'title', 'heading2': 'subtitle', 'ok': 'good', 'warning': 'warn', 'invalid': 'bad', 'info': 'info',
         'file_path': 'path'}
PAGE_STYLES = frozenset(STYLE.values())
OUTCOME = {'done': 'ok', 'partial': 'partial', 'nothing_to_do': 'nothing', 'nothing_selected': 'nothing',
           'is_pack': 'nothing'}
EDITOR_VERSIONS = ('1.29', '1.28', '1.27', '1.26', '1.25', '1.24', 'jn')
VERDICT = {'yes': 'v-yes', 'probably': 'v-probably', 'no': 'v-no', 'unknown': 'v-unknown'}
SCRIPT_LABEL = {'jass': 'JASS', 'lua': 'Lua', 'kkwe': 'KK compiled (KKWE)', 'j2b': 'KK compiled and encrypted (j2b)',
                'kk_encrypted': 'KK encrypted outside the map', 'none': 'none'}
STEP_TEXT = {
    'mpq': ('Remove the MPQ protection', 'Header, file tables and the read-only tricks.'),
    'platform': (
        'Turn off the platform integrity check',
        'The StarWE/MemHack plugin (MemHackLoader.dll) that verifies the map and closes the game.',
    ),
    'xor_art': (
        'Decode the art of the platform plugin',
        'The models and textures encrypted with the 16-byte XOR only the plugin reads, and the texture names '
        'the models use.',
    ),
    'webp_art': (
        'Convert the textures stored as WebP images',
        "The .blp and .tga textures that are WebP images only the map's own plugin draws become real BLP/TGA.",
    ),
    'fake_list': ('Remove the fake files', 'Junk the protector added.'),
    'listing': ('Write a real file list', 'A (listfile) with every real name.'),
    'ids': ('Restore the object ids', 'The ids scrambled in the map data.'),
    'xm_unpack': ('Unpack game.pkg into the map', 'Its models, textures and scripts become normal files.'),
    'xm_open': (
        'Open the encrypted xmload files',
        'Its Lua modules, models and textures become normal files in place.',
    ),
    'xm_keep_package': ('Also keep game.pkg', 'The map stays playable with its own loader, but gets much bigger.'),
    'xm_script': (
        'Put the real script back',
        'war3map.jx becomes the map script and the loader leaves. Not when game.pkg stays.',
    ),
    'lua_reforged': (
        'Make the Lua run on Reforged',
        'Replaces the DLL Reforged cannot load, as Port does. The script becomes Lua. Takes minutes.',
    ),
    'data:file_column': ('Move the unit and item models to the skin files', 'Crashes 3.0 on the first unit.'),
    'data:levels': ('Add ability levels 5 and 6', 'Copies of level 4.'),
    'data:unknown_columns': ('Remove columns 3.0 does not know', 'Crashes 3.0 on the loading screen.'),
    'data:buttonpos': ('Complete half-written button positions', 'Like Buttonpos=,2.'),
    'data:fdf_comment': ('Remove the stray */ in frame files', '3.0 closes on the loading screen.'),
    'data:id_lists': ('Remove the |n from ability lists', '3.0 reads a nonexistent ability.'),
    'data:quoted_numbers': ('Turn numbers stored as text back into numbers', 'Not a crash, cleaned up as well.'),
    'data:graphics_lock': (
        'Let every graphics mode into the lobby',
        'The map info refuses Classic or Reforged players.',
    ),
    'unprotection': ('Remove the protection first', 'The steps of "Fix map" the editor needs.'),
    'script_restore': ('Turn the compiled script back into JASS', 'The editor cannot read the KK bytecode.'),
    'editor_only_files': ('Add the files only the editor reads', 'Map info, triggers, import list and JassHelper.'),
    'inflated_counts': ('Fix the counters that hang the editor', 'Huge counts in the editor files.'),
    'invalid_doodads': ('Remove the doodads whose id does not exist', 'The editor 3.0 crashes on them.'),
    'gui_triggers': ('Restore the triggers as GUI', 'Off: the whole script goes to the custom script.'),
    'script_objects': (
        'Place what the script creates',
        'Units, items, regions, cameras and sounds the script creates.',
    ),
    'safe_units': ('Leave out the units that crash the editor', 'Off: every unit is placed, also the bad ones.'),
    'duplicate_textures': (
        'Make identical textures distinct',
        'Imported textures that are byte-for-byte copies of each other get a few bytes more each (the old '
        'workaround for a World Editor 3.0 crash; the copies themselves are harmless).',
    ),
    'readable_names': (
        'Give the obfuscated names readable ones',
        'Names like OoOo00oo become names by role and type, such as Trig_UnitDeath_3 or unit_12. The '
        'original names cannot come back.',
    ),
    'jrp_open': (
        'Open the platform-protected models and textures',
        'The JRP1 files become normal models and textures, with the key the platform SDK in the map carries.',
    ),
    'keep_platform_data': (
        'Keep the platform data',
        'The copy also keeps the platform loader and its encrypted container, so it still starts on '
        'the KK platform. About twice as big.',
    ),
    'ehta_lua': (
        'Open the Lua game of the platform package',
        'The Lua 5.3 modules of the EHTA package become readable .lua files under ehta\\ in the map, '
        'decompiled, with the engine\'s opcode numbering restored.',
    ),
}
REASON_TEXT = {
    'editor_requires': 'Required: the editor cannot open the map without it.',
    'editor_crashes': 'Required: the editor 3.0 crashes or hangs without it.',
    'editor_is_ready': 'Not needed: the map already opens.',
    'no_protection': 'Not needed: no MPQ protection.',
    'without_seal': 'Not needed: no platform signature after the archive.',
    'no_xor': 'Not needed: no art encrypted for the platform plugin.',
    'no_fakes': 'Not needed: no fake files.',
    'no_ids': 'Not needed: no scrambled ids.',
    'not_compiled': 'Not needed: the script is not compiled.',
    'not_needed': 'Not needed for this map.',
    'tables_ok': 'Not needed: the tables are fine.',
    'no_identical': 'Not needed: no imported texture is a copy of another.',
    'not_obfuscated': 'Not needed: the script names are not obfuscated.',
    'no_came': 'Not needed: no KK CAME container.',
    'no_webp': 'Not needed: no texture stored as a WebP image.',
    'no_ehta': 'Not needed: no EHTA Lua package in the container.',
    'jrp1_sealed': 'Not possible here: the game is inside the platform-sealed files and this copy has no key. Run Fix '
                     'map on the original map from the platform.',
}


def page_lines(lines):
    return [[STYLE.get(style) or (style if style in PAGE_STYLES else 'info'), text] for style, text in lines]


def page_steps(D, d):
    out = []
    for x in D.steps(d):
        label, detail = STEP_TEXT.get(x['hash_key'], (x['hash_key'], ''))
        why = REASON_TEXT.get(x['reason']) if x['reason'] else None
        out.append(
            {
                'action': x['action_code'],
                'key': x['hash_key'],
                'label': label,
                'detail': detail,
                'on': x['default_on'],
                'locked': x['locked'],
                'applies': x['applies'],
                'why': why,
                'group': 'data' if x['hash_key'].startswith('data:') else 'main',
            }
        )
    return out


NOTICE_CODES = ('ntfs_copy', 'came_kept')
NO_MAP = ('not_a_map', 'incomplete', 'cannot_read')


def editor_version_guess(path, d=None, probes=None):
    out = {'guess': None, 'why': '', 'available': [], 'jassnative': bool((d or {}).get('jassnative'))}
    try:
        from doctor.fix import editor_version
        out['available'] = list(EDITOR_VERSIONS) if getattr(sys, 'frozen', False) else \
            [v for v in EDITOR_VERSIONS if editor_version.available(v)]
    except Exception as e:
        out['why'] = '%s: %s' % (type(e).__name__, e)
        return out
    found = (probes or {}).get('editor')
    if found is None:
        found = _editor_version_of_map(path)
    out.update(found)
    return out


def _editor_version_of_map(path):
    out = {}
    try:
        from doctor.fix import editor_version
        from doctor.mpq import mpqread
        a = mpqread.Archive(path)
        w3i_b = a.read('war3map.w3i') if a.find('war3map.w3i') else None
        out['guess'], out['why'] = editor_version.made_for(path, w3i_b)
        out['saved_by'] = editor_version.saved_by(w3i_b) if w3i_b else None
    except Exception as e:
        out['why'] = '%s: %s' % (type(e).__name__, e)
    return out


def open_probes(path, d):
    p = None
    try:
        p = _cache_file(path)[:-len('.pickle')] + '.open.pickle'
        with open(p, 'rb') as f:
            kept = pickle.load(f)
        if isinstance(kept, dict) and set(kept) == {'editor', 'b0', 'tmo'}:
            return kept
    except Exception:
        pass
    probes = {'editor': _editor_version_of_map(path), 'b0': page_b0(d.get('file_name')),
              'tmo': page_tmo(d.get('file_name'))}
    if p:
        tmp = '%s.%d.new' % (p, os.getpid())
        try:
            with open(tmp, 'wb') as f:
                pickle.dump(probes, f)
            os.replace(tmp, p)
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
    return probes


def page_b0(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        from doctor.port import b0_port
        det = b0_port.detect(path)
    except Exception:
        return None
    if not det.get('present'):
        return None
    return {'present': True, 'modules': len(det.get('modules') or [])}


def page_tmo(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        from doctor.port import tmo_port
        info = tmo_port.inspect_map(path)
    except Exception:
        return None
    if not info:
        return None
    d = info.get('decision') or {}
    return {'calls': info['calls'], 'mode': d.get('mode'), 'lua': info['lua'], 'alone': info['alone'],
            'switches': list(d.get('switches') or [])}


def page_summary(D, d, probes=None):
    if probes is None:
        probes = {'b0': page_b0(d.get('file_name')), 'tmo': page_tmo(d.get('file_name'))}
    codes = sorted(set(p['code'] for p in d.get('protections') or []))
    data = [c for c in codes if c in D.DATA_ONLY]
    return {
        'codes': codes,
        'data_problems': len(data),
        'slk': list(d.get('slk') or []),
        'protected': any(c not in D.BUTTON3_ONLY and c not in D.DATA_ONLY and c not in NOTICE_CODES for c in codes),
        'editor_ready': (d.get('editor') or {}).get('status') == 'ready',
        'script': d.get('script'),
        'script_label': (
            'KK loader (the whole map after the MPQ)'
            if d.get('script') == 'kk_encrypted' and (d.get('kk_virtual_mpq') or {}).get('map_path')
            else SCRIPT_LABEL.get(d.get('script')) or (d.get('script') and 'unknown')
        ),
        'can_fix': d.get('fixable') == 'yes' or (d.get('fixable') == 'nothing' and bool(d.get('lua_engine'))),
        'campaign': bool(d.get('campaign_info')),
        'package': d.get('kind') == 'is_pack',
        'package_info': page_package(d.get('is_pack')),
        'no_edit': bool(d.get('no_edit')),
        'b0': probes['b0'],
        'tmo': probes['tmo'],
        'no_map': d.get('fixable') in NO_MAP and not d.get('no_edit'),
    }


def page_package(pk):
    if not pk:
        return None
    return {'format': pk.get('format'), 'extension': pk.get('extension'), 'files': pk.get('file_set') or 0,
            'named': pk.get('named') or 0, 'models': pk.get('models') or 0, 'images': pk.get('images') or 0,
            'sounds': pk.get('sounds') or 0,
            'mhec': pk.get('mhec') or 0, 'mhec_key': bool(pk.get('mhec_has_key')),
            'xor': (pk.get('xor_mdx') or 0) + (pk.get('xor_blp') or 0),
            'masked': pk.get('bitmask') is not None}


PACKAGE_ONLY = ('This is an art package, not a map: only its files can be seen and extracted (the Files tab, '
                'Inspect).')
MAP_ONLY = (
    'port',
    'reforged',
    'card',
    'card_image',
    'gradient',
    'script',
    'script_checks',
    'script_export',
    'script_lua',
    'triggers',
    'cheatpacks',
    'cheatpack_inject',
    'qol',
    'qol_apply',
    'savecode',
    'savecode_read',
    'savecode_make',
    'translation_export',
    'translation_groups',
    'translation_check',
    'translation_machine',
    'translation_images',
    'translation_image_preview',
    'translation_update',
    'translation_override',
    'rawcodes',
    'recipes',
    'guide',
    'diag_make',
    'downgrade_w3i',
    'port_targets',
)
NO_EDIT_TASKS = ('open', 'card', 'card_image', 'gradient', 'reforged', 'diag_logs', 'diag_read', 'crash_list',
                 'crash_read', 'replay_list', 'replay_read', 'replay_compare', 'desync_compare', 'save_read')
NO_EDIT_REFUSED = 'Not allowed to edit'


def no_edit_of(path):
    try:
        d = _cached(path)
        if d is not None and 'no_edit' in d:
            return d['no_edit']
    except Exception:
        pass
    from doctor.fix import no_edit
    return no_edit.read(path)


def no_edit_refusal(job):
    if job.get('task') in NO_EDIT_TASKS:
        return None
    for key in ('map', 'other'):
        path = job.get(key)
        if path and os.path.isfile(path) and no_edit_of(path):
            return {'no_edit': True, 'error': NO_EDIT_REFUSED, 'outcome': 'failed',
                    'lines': page_lines([('heading', os.path.basename(path)), ('invalid', NO_EDIT_REFUSED)])}
    return None


def is_package(D, path):
    try:
        d = _cached(path)
        if d is not None:
            return d.get('fixable') == 'is_pack'
    except Exception:
        pass
    return D.is_package(path)


def page_changes(r, kind, extras=None):
    files, notes = [], []
    if kind == 'fix':
        steps = r.get('steps') or {}
        rep = steps.get('repair') or {}
        if 'repair' in steps or steps.get('sprotect') or steps.get('sector_bytes'):
            files.append({'file': 'MPQ header and file tables', 'how': 'rewritten', 'why': 'the protection removed'})
        if steps.get('blank_shadows'):
            files.append({'file': 'war3map.shd', 'how': 'changed', 'why': 'damaged in the original: now empty'})
        fakes = (rep.get('junk_blocks') or 0) + (rep.get('deleted_aliases') or 0)
        if fakes:
            files.append({'file': '%d fake files' % fakes, 'how': 'removed', 'why': 'junk a protector added'})
        data = steps.get('data_bytes') or {}
        for name in data.get('modified') or []:
            files.append({'file': name, 'how': 'added' if name in (data.get('new_ones') or []) else 'changed',
                          'why': '3.0 data fix'})
        if steps.get('ids'):
            files.append({'file': 'object data and script', 'how': 'changed', 'why': 'object ids restored'})
        if steps.get('listing'):
            files.append({'file': '(listfile)', 'how': 'added', 'why': 'the real file list'})
        same = (r.get('content') or {}).get('identical')
        if same is not None:
            by_extras = extra_files_changed(extras)
            if by_extras:
                notes.append('%d files identical to the original after the fix; then the extras changed %d of them.'
                             % (same, len(by_extras)))
            else:
                notes.append('%d files identical to the original.' % same)
    else:
        rep = r.get('editor') or {}
        for name in rep.get('replaced') or []:
            files.append({'file': name, 'how': 'changed', 'why': 'for the editor'})
        for name in rep.get('new_ones') or []:
            files.append({'file': name, 'how': 'added', 'why': 'editor-only'})
    for extra, rep in ((extras or {}).get('reports') or {}).items():
        if (rep or {}).get('state') in NOTHING_DONE:
            continue
        changed = (rep or {}).get('files_changed') or []
        if changed:
            for name in changed:
                files.append({'file': name, 'how': 'changed', 'why': EXTRA_NAME.get(extra, extra)})
        else:
            files.append({'file': EXTRA_NAME.get(extra, extra), 'how': 'applied', 'why': 'an extra'})
    return {'files': files, 'notes': notes}


def extra_files_changed(extras):
    out = []
    for rep in ((extras or {}).get('reports') or {}).values():
        if (rep or {}).get('state') in NOTHING_DONE:
            continue
        for name in (rep or {}).get('files_changed') or []:
            if name not in out:
                out.append(name)
    return out


EXTRA_DONE = {
    'models': 'Fixed the imported models that crash the game.',
    'model_names': 'Gave the models their name back.',
    'portraits': 'Removed the portrait cameras (check the portraits in game).',
    'data_pointers': 'Aligned the data pointers of the leveled fields.',
    'kk_textures': 'Decrypted the textures of the KK platform (BLX1).',
    'disabled_icons': 'Made the disabled art of the imported icons (no more green buttons).',
    'console_sides': 'Made the console pieces beside the map\'s own console transparent.',
    'uabi': 'Moved the unit ability lists to the script (test the map before sharing it).',
    'preload': 'Preloaded the models and abilities of the first seconds.',
    'single_player': 'The map no longer ends the game in single player.',
    'card': 'Wrote the map card changes.',
    'translation': 'Applied the translation.',
    'strip_indent': 'Removed the indentation of the script.',
    'shrink': 'Made the map smaller.',
    'attributes': 'Rewrote the file checksums that no longer matched.',
    'game_overrides': 'Removed the map files that replaced the game\'s own.',
    'requirements': 'Unlocked the abilities and items that required a tech the map lacks.',
    'model_paths': 'Pointed the model paths that named no file at the model of the map.',
    'graphics_modes': 'Imported the game files the other graphics modes lacked.',
    'fdf': 'Fixed the frame file lists.',
    'null_handles': 'Wrote the missing null lines of the handle locals.',
    'slk_objects': 'Made the editor object files from the SLK tables.',
    'shrink_models': 'Made the models smaller.',
    'lobby_image': 'Put your own picture in the lobby.',
    'minify': 'Minified the script.',
    'comment_blocks': 'Removed the comment blocks the tool recognizes from the scripts.',
}
EXTRA_NAME = {
    'models': 'the model fixes',
    'model_names': 'the model names',
    'portraits': 'the portrait cameras',
    'data_pointers': 'the data pointers',
    'kk_textures': 'the KK textures',
    'disabled_icons': 'the disabled icons',
    'console_sides': 'the console pieces',
    'uabi': 'the ability lists',
    'preload': 'the early preload',
    'single_player': 'single player',
    'card': 'the map card changes',
    'translation': 'the translation',
    'strip_indent': 'the script indentation',
    'shrink': 'the shrink',
    'attributes': 'the file checksums',
    'game_overrides': 'the game files',
    'graphics_modes': 'the graphics modes',
    'requirements': 'the requirements',
    'model_paths': 'the model paths',
    'fdf': 'the frame file lists',
    'null_handles': 'the null lines',
    'minify': 'the minified script',
    'slk_objects': 'the editor object files',
    'lobby_image': 'the lobby image',
    'shrink_models': 'the model shrink',
    'comment_blocks': 'the comment blocks',
}
BEFORE_EDITOR = ('models', 'single_player', 'card', 'translation', 'translation_keep', 'translation_layers')


NOTHING_DONE = ('nothing_to_do', 'nothing_to_apply')


def _extra_line(line):
    if isinstance(line, (tuple, list)) and len(line) == 2:
        style, text = line
        if style == 'title':
            return None
        return (style if style in ('bad', 'warn') else 'info', str(text))
    return ('info', str(line))


def extra_lines(x):
    out = []
    for extra, rep in (x or {}).get('reports', {}).items():
        lines = [y for y in (_extra_line(s) for s in (rep or {}).get('lines') or []) if y]
        if (rep or {}).get('state') in NOTHING_DONE:
            text = ' '.join(t for _s, t in lines) or rep.get('reason') or \
                'Nothing to change in %s.' % EXTRA_NAME.get(extra, extra)
            out.append(('info', '  - ' + str(text)))
            continue
        out.append(('warning' if any(s == 'bad' for s, _t in lines) else 'ok', '  - ' + EXTRA_DONE.get(extra, extra)))
        if not lines:
            lines = [('info', str(s)) for s in (rep or {}).get('summary_lines') or []]
        if not lines and (rep or {}).get('files_changed') and isinstance(rep.get('applied'), int):
            lines = [('info', '%d texts in %d files: %s.' % (rep['applied'], len(rep['files_changed']),
                                                            ', '.join(rep['files_changed'])))]
        for style, text in lines:
            out.append((style, '      ' + text))
    for extra, why in (x or {}).get('failures', {}).items():
        out.append(('warning', '  - Not applied, %s: %s' % (EXTRA_NAME.get(extra, extra), why)))
    return out


def strip_indent_step(out, progress):
    from doctor.fix import script_indent
    tmp = step_copy(out, 'strip_indent')
    try:
        try:
            rel = script_indent.fix(out, tmp, progress)
        except Exception as e:
            rel = {'state': 'failed', 'error': '%s: %s' % (type(e).__name__, e)}
        if rel.get('state') == 'done':
            os.replace(tmp, out)
            return [['subtitle', 'The script without its indentation:']] + [['good', x] for x in rel.get('lines') or []]
        if rel.get('state') == 'nothing_to_do':
            return [['info', x] for x in rel.get('lines') or []]
        return [['warn', 'The script indentation was not removed: %s' % (rel.get('error') or 'nothing was written')]]
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def game_files_step(out, progress, remove):
    from doctor.port import game_files
    try:
        progress('Looking for files that replace the game\'s own...')
        names = game_files.shadowed(out)
    except Exception as e:
        return [['info', 'The game\'s own files were not checked: %s: %s' % (type(e).__name__, e)]]
    if not names:
        return []
    folders = ', '.join('%s %d' % (f, n) for f, n in game_files.count_by_folder(names)[:4])
    if not remove:
        return [['warn', '%d file(s) of the map replace the game\'s own (%s). If the game crashes on this map, port it '
                         'again with "Remove map files that replace the game\'s own".' % (len(names), folders)]]
    kept = []
    try:
        from doctor.fix import game_paths
        from doctor.models import model_check
        progress('Comparing the pictures with the game\'s...')
        a, _err = model_check._open(out)
        g = game_paths.open_game()
        if a is not None and g is not None:
            kept = game_files.own_art(a, names, g)
        del a
    except Exception:
        kept = []
    if kept:
        fora = set(kept)
        names = [x for x in names if x not in fora]
        folders = ', '.join('%s %d' % (f, n) for f, n in game_files.count_by_folder(names)[:4])
    lines = [['info', game_files.kept_line(kept)]] if kept else []
    if not names:
        return lines
    try:
        n = game_files.remove(out, names)
    except Exception as e:
        return lines + [['warn', 'The game\'s own files were not removed: %s: %s' % (type(e).__name__, e)]]
    return [['good', 'Removed %d file(s) that replaced the game\'s own (%s).' % (n, folders)]] + lines


def run_action(D, G, job, path, task, progress, emit):
    d = cached_diagnosis(D, path, progress)
    options = job.get('options') or None
    extras = dict((k, v) for k, v in (job.get('extras') or {}).items() if v)
    out = D.free_output(path, '_fixed' if task == 'fix' else '_editor')
    version = job.get('editor_version') or None if task == 'editor' else None
    emit({'type': 'output', 'path': out})
    x = None
    if task == 'fix':
        r = D.unprotect(path, out, progress, diag=d, options=options)
        worked = r.get('status') in ('done', 'partial')
        if extras and (worked or r.get('status') in ('nothing_to_do', 'nothing_selected')):
            x = D.apply_extras(r['output'] if worked else path, part_of(out), extras, progress)
            if x['output']:
                os.replace(part_of(out), out)
                r['output'] = out
        lines = G.unprotection_text(r) if worked or not (x and x['output']) else \
            [('heading', 'Fix map: %s' % os.path.basename(path)), ('file_path', 'Saved as: %s' % out), ('', '')] + \
            G.lua_left_out(r)
        if x and x['output'] and not worked:
            r['status'] = 'done'
    else:
        before = dict((k, v) for k, v in extras.items() if k in BEFORE_EDITOR)
        if before:
            tmp = tempfile.mkdtemp(prefix='devos_map_doctor_editor_')
            try:
                base, r1 = path, None
                if (
                    set(p['code'] for p in d['protections'])
                    - set(D.BUTTON3_ONLY)
                    - set(D.DATA_ONLY)
                    - set(D.LUA_ROUTE_ONLY)
                ):
                    unprotect = options
                    try:
                        if D.target_version(path, version) is not None:
                            unprotect = dict(options or {}, **dict(('data:' + k, False) for k in D.slk_patch.PROBLEMS))
                    except ValueError:
                        pass
                    r1 = D.unprotect(path, os.path.join(tmp, 'unprotected.w3x'), progress, diag=d, options=unprotect)
                    if r1.get('status') in ('done', 'partial'):
                        base = r1['output']
                x = D.apply_extras(base, os.path.join(tmp, 'extras.w3x'), before, progress)
                if x['output']:
                    base = x['output']
                known = (
                    d if base == path else (r1 or {}).get('after_diag') if base == (r1 or {}).get('output') else None
                )
                if known is not None and os.path.normcase(str(known.get('file_name'))) != \
                        os.path.normcase(os.path.abspath(base)):
                    known = None
                r = D.prepare_for_editor(base, out, progress, known, True, None, (), options, version, base != path)
                r['before'] = d
                if r1 is not None:
                    r['unprotection'] = r1
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            r = D.prepare_for_editor(path, out, progress, diag=d, options=options, version_num=version)
        lines = G.editor_text(r)
        if extras.get('strip_indent') and r.get('status') in ('done', 'partial') and r.get('output') and \
                os.path.isfile(r['output']):
            lines = list(lines) + [('', '')] + [tuple(x) for x in strip_indent_step(r['output'], progress)]
    if x:
        lines = lines + [('', ''), ('heading2', 'Extras:')] + extra_lines(x)
    return {'lines': page_lines(lines), 'file': r.get('output'), 'outcome': OUTCOME.get(r.get('status'), 'failed'),
            'changes': page_changes(r, task, x)}


def write_port_failure(report, message, trace=''):
    text = 'Port to Reforged 3.0 - report\n' + '=' * 30 + '\n\nResult: stopped\n\nThe port stopped: %s\n' % message
    if trace:
        text += '\nWhat the program saw last:\n' + trace.rstrip() + '\n'
    try:
        write_atomic(report, text, '\r\n')
    except OSError:
        pass


def page_stub(s):
    return {'native': s.get('native'), 'calls': s.get('calls') or 0, 'functions': list(s.get('functions') or []),
            'triggers': list(s.get('trigger_list') or [])}


def run_port(D, G, path, progress, emit, packages=(), memory=True, icons=False, textures=False, balance=False,
             strip_indent=False, game_files=False, lossy=False, classic=False, to='', on_load=False, b0=True,
             editor_copy=False, tmo='auto'):
    if to:
        from doctor.data import wc3_versions
        if wc3_versions.normalize(to) != wc3_versions.REFORGED:
            return run_port_version(D, G, path, to, progress, emit)
    from doctor.port import tmo_port
    tmo_info = tmo_port.inspect_map(path)
    if tmo_info and tmo_info['alone'] and tmo != 'off':
        return tmo_alone_port(D, G, path, tmo, progress, emit, editor_copy)
    from doctor.port import map_port
    from doctor.app import job_progress
    out = D.free_output(path, '_reforged')
    emit({'type': 'output', 'path': out})

    def port_log(msg):
        job_progress.legacy(str(msg), is_stage=False, fase=False)

    report = os.path.splitext(out)[0] + '.report.txt'
    work = tempfile.mkdtemp(prefix='devos_map_doctor_port_')
    b0_lines, source = [], path
    try:
        try:
            source, b0_lines = b0_step(path, work, b0, progress)
            if tmo_info:
                source, tmo_lines = tmo_step(source, work, tmo)
                b0_lines = b0_lines + tmo_lines
            r = map_port.map_port(
                source,
                os.path.join(work, 'port'),
                out,
                report,
                log=port_log,
                packages=list(packages),
                memory_hacks='neutralize' if memory else 'equivalents',
                balance_numbers=bool(balance),
                shrink_with_loss=bool(lossy),
                sd_models=bool(classic),
                main_on_load=bool(on_load),
            )
        except BaseException as e:
            write_port_failure(report, '%s: %s' % (type(e).__name__, e), traceback.format_exc()[-3000:])
            raise
        if r.get('err'):
            chain = os.path.join(work, 'port', 'port', 'out', 'cadeia.log')
            if os.path.isfile(chain):
                log = os.path.splitext(out)[0] + '.chain.log'
                try:
                    shutil.copyfile(chain, log)
                    r['log'] = log
                except OSError:
                    pass
    finally:
        shutil.rmtree(work, ignore_errors=True)
    ported = r.get('result', '').startswith('ported')
    if b0_lines and source != path:
        r['map_path'] = path
        try:
            with open(report, encoding='utf-8') as f:
                text = f.read()
            write_atomic(report, text.replace(source, path), None)
        except OSError:
            pass
    lines = page_lines(G.port_text(r))
    if b0_lines:
        lines += [['info', t] for t in b0_lines]
        append_report(report, b0_lines)
    layer = locale_script_line(path, r.get('output') if ported else None)
    if layer:
        lines.append(['info', layer])
        append_report(report, [layer])
    if ported and textures:
        lines += port_step(r['output'], progress, 'kk_textures', None)
    if ported and icons:
        lines += port_step(r['output'], progress, 'disabled_icons', 'Every imported icon already has its disabled art.')
    if ported:
        lines += game_files_step(r['output'], progress, game_files)
    if ported and strip_indent:
        lines += strip_indent_step(r['output'], progress)
    pair = None
    if ported and editor_copy:
        pair = editor_pair_step(D, G, r['output'], progress, emit)
        lines += pair['lines']
        append_report(report, pair['report'])
    elif ported:
        editor = editor_hint(r['output'])
        if editor:
            lines.append(['info', editor])
            append_report(report, [editor])
    return {'lines': lines, 'file': r.get('output') if ported else None, 'report': report,
            'outcome': 'ok' if ported else 'failed',
            'editor': {'file': pair['file'], 'outcome': pair['outcome']} if pair else None,
            'port': {'g1': r.get('g1'), 'g2': r.get('g2'), 'stubs': [page_stub(s) for s in r.get('stubs') or []],
                     'warnings': r.get('warnings') or [], 'error': r.get('err'), 'log': r.get('log'),
                     'removed': (r.get('dead_type') or {}).get('types') or [], 'form': r.get('forma'),
                     'jn': bool((r.get('diagnostico') or {}).get('jn')),
                     'implemented': len((r.get('diagnostico') or {}).get('implemented_count') or []),
                     'declared': len((r.get('diagnostico') or {}).get('platform') or []),
                     'size': r.get('bytes'), 'seconds': r.get('seconds')}}


def b0_step(path, work, on, progress):
    from doctor.port import b0_port
    det = b0_port.detect(path)
    if not det.get('present'):
        return path, []
    if not on:
        return path, ['B0 loader: present and left in place (the option was off): the ported map waits for the '
                      'author\'s server it cannot reach, and its Lua modules stay encrypted.']
    folder = os.path.join(work, 'b0')
    os.makedirs(folder, exist_ok=True)
    prepared = os.path.join(folder, os.path.basename(path))
    r = b0_port.run(path, prepared, progress=progress)
    done = (r.get('prepare') or {}).get('state') == 'done'
    return (prepared if done else path), r['report']['lines']


TMO_MODES = ('auto', 'local', 'server', 'off')
TMO_OFF_LINE = ('TMO launcher: left as it is (the option was off): without the launcher the map locks what asks it '
                '(login, server time, the server save).')


def tmo_step(path, work, mode):
    if mode == 'off':
        return path, [TMO_OFF_LINE]
    from doctor.port import tmo_port
    source, lines, _res = tmo_port.prepare_copy(path, work, mode)
    return source, lines


def tmo_alone_port(D, G, path, mode, progress, emit, editor_copy=False):
    from doctor.app import job_progress
    from doctor.port import tmo_port
    out = D.free_output(path, '_reforged')
    emit({'type': 'output', 'path': out})
    report = os.path.splitext(out)[0] + '.report.txt'
    job_progress.topo('tmo', 'Emulating the TMO launcher')
    try:
        r = tmo_port.port_map(path, out, mode, report=report)
    except BaseException as e:
        write_port_failure(report, '%s: %s' % (type(e).__name__, e), traceback.format_exc()[-3000:])
        raise
    done = r['state'] == 'done'
    if not done:
        D.release_reserved(out)
    lines = [['title', 'Port to Reforged 3.0: %s' % os.path.basename(path)],
             ['good', 'Result: ported (the map already runs on Reforged; only the TMO launcher was missing)'] if done
             else ['bad', 'The port stopped: %s' % r['error']]]
    lines += [['info', ('  ' if t.startswith('- ') else '') + t] for t in r['lines']]
    pair = editor_pair_step(D, G, out, progress, emit) if done and editor_copy else None
    if pair:
        lines += pair['lines']
        append_report(report, pair['report'])
    return {'lines': lines, 'file': out if done else None, 'report': report, 'outcome': 'ok' if done else 'failed',
            'editor': {'file': pair['file'], 'outcome': pair['outcome']} if pair else None,
            'port': {'g1': None, 'g2': (r['gate'] in ('pass', 'same')) if r['gate'] else None, 'stubs': [],
                     'warnings': [], 'error': r['error'], 'log': None, 'removed': [], 'form': 'tmo', 'jn': False,
                     'implemented': 0, 'declared': 0, 'size': os.path.getsize(out) if done else None, 'seconds': None,
                     'tmo': {'mode': r['mode'], 'calls': r['calls']}}}


EDITOR_FILES = ('war3map.wtg', 'war3mapUnits.doo')


def editor_pair_step(D, G, ported, progress, emit):
    def emit_more(ev):
        emit(dict(ev, more=True) if isinstance(ev, dict) and ev.get('type') == 'output' else ev)

    try:
        d = cached_diagnosis(D, ported, progress)
        options = {}
        for s in page_steps(D, d):
            if s['action'] == 'editor':
                options[s['key']] = s['applies'] if s['locked'] else s['applies'] and s['on']
        r = run_action(D, G, {'task': 'editor', 'options': options, 'extras': {}}, ported, 'editor', progress,
                       emit_more)
    except Exception as e:
        text = 'World Editor copy: not made (%s: %s). The ported map is saved; run Open in World Editor on it.' % (
            type(e).__name__, e)
        return {'lines': [['bad', text]], 'report': [text], 'file': None, 'outcome': 'failed'}
    made = r.get('outcome') == 'ok' and r.get('file') and os.path.isfile(r['file'])
    if made:
        text = 'World Editor copy: saved as %s (open this one in the World Editor; play the ported map).' % r['file']
    elif r.get('outcome') == 'nothing':
        text = 'World Editor copy: not needed, the ported map already opens in the World Editor.'
    else:
        text = 'World Editor copy: not made. The ported map is saved; run Open in World Editor on it.'
    return {'lines': [['', ''], ['good' if made else 'info' if r.get('outcome') == 'nothing' else 'bad', text]] +
            list(r.get('lines') or []),
            'report': [text], 'file': r.get('file') if made else None, 'outcome': r.get('outcome')}


def editor_hint(out):
    try:
        from doctor.fix import unprotect
        from doctor.models import model_check
        a, _err = model_check._open(out)
        if a is None:
            return None
        missing = [n for n in EDITOR_FILES if unprotect._read(a, n) is None]
        del a
    except Exception:
        return None
    if not missing:
        return None
    return ('World Editor: the ported map does not open in the World Editor as it is (no %s). To edit it, run Open '
            'in World Editor on the ported map, then open the copy it saves (_editor) in the World Editor.'
            % ', '.join(missing))


def locale_script_line(path, ported=None):
    from doctor.fix import unprotect
    from doctor.data import map_formats
    try:
        have = map_formats.locale_script_names(unprotect._open(path).find)
    except (Exception, SystemExit):
        return None
    if not have:
        return None
    kept = {}
    if ported:
        try:
            kept = map_formats.locale_script_names(unprotect._open(ported).find)
        except (Exception, SystemExit):
            kept = {}
    text = ('The map already carries a script of its own for Reforged in its language layers (%s): Reforged runs it in '
            'place of the root war3map.j, which is the script this port converts, so the original map may already run '
            'on Reforged in those languages.' % ', '.join(sorted(have)))
    if kept:
        text += (' The ported map keeps those layers, so a game in those languages still runs the map\'s own script, '
                 'not the ported one.')
    return text


def append_report(report, lines):
    try:
        if os.path.isfile(report):
            with open(report, 'a', encoding='utf-8') as f:
                f.write('\n' + '\n'.join(lines) + '\n')
    except OSError:
        pass


def run_port_version(D, G, path, to, progress, emit):
    from doctor.app import job_progress
    from doctor.port import version_port
    from doctor.data import wc3_versions
    version = wc3_versions.normalize(to)
    out = D.free_output(path, '_' + version)
    emit({'type': 'output', 'path': out})
    report = os.path.splitext(out)[0] + '.report.txt'
    job_progress.topo('port', 'Porting the map to %s' % version)
    r = version_port.map_port(path, version, out, report, log=lambda s: None)
    ok = r.get('result') in ('ported', 'already runs')
    lines = []
    for i, text in enumerate(version_port.report_text(r).split('\n')):
        if not text.strip() or set(text.strip()) == {'='}:
            continue
        style = 'heading' if i == 0 else 'invalid' if text.startswith(('NOT PORTED', 'FAILED')) else \
            'warning' if text.startswith('Note:') else 'ok' if text.startswith(('Ported:', 'The map')) else 'info'
        lines.append((style, text))
    return {'lines': page_lines(lines), 'file': out if ok else None, 'report': report,
            'outcome': 'ok' if ok else 'failed',
            'port': {'target': version, 'result': r.get('result'), 'refusal': r.get('refusal'),
                     'warnings': r.get('warnings') or [], 'size': r.get('bytes'), 'seconds': r.get('seconds')}}


def _port_targets(job, progress):
    from doctor.fix import unprotect as D
    out = {'targets': [{'value': '', 'label': 'Reforged (3.0)', 'reason': None}], 'made_for': None, 'floor': None}
    d = cached_diagnosis(D, job['map'], progress)
    kk = d.get('script') in ('kkwe', 'j2b', 'kk_encrypted')
    try:
        from doctor.port import version_port
        an = version_port.analyze(job['map'])
    except Exception as e:
        an, why = None, 'the map could not be read for this (%s)' % e
    if an:
        out['made_for'], out['floor'] = an['origin'].get('label'), an['floor_version']
    from doctor.data import wc3_versions
    for v in (version_port.targets()[1:] if an else []):
        reason = 'a map of the KK platform: Reforged only' if kk else an['targets'].get(v)
        label = 'Reforged %s' % v if v in wc3_versions.REFORGED_OLD else v
        out['targets'].append({'value': v, 'label': label, 'reason': reason})
    if not an:
        out['error'] = why
    return out


def port_step(out, progress, module, nothing):
    tmp = step_copy(out, module)
    try:
        try:
            if module == 'kk_textures':
                from doctor.fix import kk_textures as extra
            else:
                from doctor.fix import disabled_icons as extra
            rel = extra.fix(out, tmp, progress)
        except Exception as e:
            rel = {'state': 'failed', 'error': '%s: %s' % (type(e).__name__, e)}
        if rel.get('state') == 'done':
            os.replace(tmp, out)
            return [['good', x] for x in rel.get('lines') or []]
        if rel.get('state') == 'nothing_to_do':
            return [['good', nothing]] if nothing else []
        return [['warn', '%s were not made: %s' % (EXTRA_NAME.get(module, module).capitalize(),
                                                    rel.get('error') or 'nothing was written')]]
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


MARK = False
MARK_VERBS = {'fix': 'Fixed', 'editor': 'Prepared', 'port': 'Ported', 'cheatpack_inject': 'Saved',
              'qol_apply': 'Saved', 'script_lua': 'Saved', 'diag_make': 'Saved', 'downgrade_w3i': 'Saved'}
MARK_TEXT = 'Comment added at the top of the script: %s'


def mark_lines(path, verb, version):
    try:
        from doctor.fix import doctor_mark
        r = doctor_mark.mark_map(path, verb, version)
    except Exception:
        return []
    return [('info', MARK_TEXT % r['text'])] if r.get('state') == 'marked' else []


def mark_saved_map(path, task, version):
    verb = MARK_VERBS.get(task)
    return mark_lines(path, verb, version) if verb and _filled(path) else []


def mark_outputs(G, job, task, result):
    verb = MARK_VERBS.get(task)
    if not verb or not isinstance(result, dict):
        return
    if (job.get('extras') or {}).get('translation'):
        verb = 'Translated'
    targets = [(result.get('file'), verb)]
    if isinstance(result.get('editor'), dict):
        targets.append((result['editor'].get('file'), 'Prepared'))
    version = getattr(G, 'VERSION', None) or getattr(G, 'VERSION', None) or ''
    for path, v in targets:
        if not isinstance(path, str) or os.path.splitext(path)[1].lower() not in ('.w3x', '.w3m') or not _filled(path):
            continue
        new = mark_lines(path, v, version)
        if new:
            result['lines'] = list(result.get('lines') or []) + page_lines(new)
            if result.get('report'):
                append_report(result['report'], [t for _s, t in new])


def run_job(job, emit, G):
    from doctor.fix import unprotect as D

    from doctor.app import job_progress
    task, path = job['task'], job.get('map')

    job_progress.step_on(emit, plan_job(job))

    def progress(code, total=None):
        if isinstance(code, int) and isinstance(total, int):
            job_progress.avanca(code, total)
        elif isinstance(code, str) and code in G.STAGES:
            job_progress.topo(code, G.STAGES[code])
        else:
            job_progress.legacy(str(code))

    named = []

    def emit_named(ev):
        if isinstance(ev, dict) and ev.get('type') == 'output':
            ev = dict(ev, reserved=D.is_reserved(ev.get('path')))
            named.append(ev.get('path'))
        emit(ev)

    keep_restore = _restore_memo_on(task)
    try:
        result = _run_job(job, emit_named, G, D, task, path, progress)
        if MARK and named:
            mark_outputs(G, job, task, result)
        return result
    finally:
        job_progress.unbind()
        for p in named:
            D.release_reserved(p)
        if keep_restore:
            keep_restore()


def _run_job(job, emit, G, D, task, path, progress):
    if task == 'open':
        d = cached_diagnosis(D, path, progress)
        probes = open_probes(path, d)
        return {'map': os.path.abspath(path), 'name': os.path.basename(path), 'size': os.path.getsize(path),
                'lines': page_lines(G.diagnosis_text(d)), 'steps': page_steps(D, d),
                'summary': page_summary(D, d, probes), 'editor_version': editor_version_guess(path, d, probes),
                'state': d.get('fixable')}
    refused = no_edit_refusal(job)
    if refused:
        return refused
    if task == 'new_names':
        from doctor.mpq import new_names
        return new_names.new_to_list(path)
    if task in ('fix', 'editor'):
        return run_action(D, G, job, path, task, progress, emit)
    if task in MAP_ONLY and path and is_package(D, path):
        return {'package': True, 'error': PACKAGE_ONLY, 'outcome': 'nothing',
                'lines': page_lines([('heading', os.path.basename(path)), ('invalid', PACKAGE_ONLY)])}
    if task == 'port':
        return run_port(D, G, path, progress, emit, job.get('packages') or [], job.get('memory', True),
                        job.get('icons', False), job.get('textures', False), job.get('balance', False),
                        job.get('strip_indent', False), job.get('game_files', False), job.get('lossy', False),
                        job.get('classic', False), job.get('to') or '', job.get('on_load', False),
                        job.get('b0', True) is not False, job.get('editor_copy') is True,
                        job.get('tmo') if job.get('tmo') in TMO_MODES else 'auto')
    if task == 'cheatpack_inject':
        return _cheatpack_inject(job, progress, emit)
    if task == 'qol_apply':
        return _qol_apply(job, progress, emit)
    if task == 'script_lua':
        return _script_lua(job, progress, emit)
    if task == 'diag_make':
        return _diag_make(job, progress, emit, G)
    if task == 'models_export':
        return _models_export(job, progress, emit)
    if task == 'downgrade_w3i':
        return _downgrade_w3i(job, progress, emit)
    if task == 'translation_override':
        return _translation_override(job, progress, emit)
    if task == 'translation_machine':
        return _translation_machine(job, progress, emit)
    if task == 'report_upload':
        return _report_upload(job)
    tool = TOOLS.get(task)
    if tool is None:
        raise ValueError('unknown task %r' % task)
    if task in ('extract', 'extract_all', 'script_export'):
        from doctor.viewers import map_files
        map_files.writing_hook = lambda p: emit({'type': 'writing', 'path': p})
    if task == 'translation_export':
        from doctor.translation import translation_io
        translation_io.writing_hook = lambda p: emit({'type': 'writing', 'path': p})
    return tab_memo(job, task, lambda: tool(job, progress))


def _card(job, progress):
    from doctor.viewers import map_card
    return map_card.read(job['map'], progress)


def _card_image(job, progress):
    from doctor.viewers import map_card
    return map_card.image(job['map'], job.get('which') or 'minimap')


def _gradient(job, progress):
    from doctor.viewers import map_card
    return map_card.gradient(job['text'], job['colors'])


def game_versions():
    out = [{'value': '', 'label': 'Reforged (3.0)', 'range': '3.0'}]
    try:
        from doctor.data import wc3_versions
    except ImportError:
        return out
    for v in reversed(wc3_versions.versions()):
        if wc3_versions.scripts_dir(v):
            out.append({'value': v, 'label': v, 'range': wc3_versions.range_of(v)})
    return out


def _reforged(job, progress):
    from doctor.fix import unprotect as D
    from doctor.fix import reforged_check
    if job.get('version'):
        r = reforged_check.check(job['map'], progress, diag=cached_diagnosis(D, job['map'], progress),
                                 version=job['version'])
        r['verdict_code'] = VERDICT.get(r.get('verdict'), 'v-unknown')
        r['versions'] = game_versions()
        return r
    r = reforged_check.check(job['map'], progress, diag=cached_diagnosis(D, job['map'], progress))
    r['versions'] = game_versions()
    items = dict((x['code'], x) for x in r.get('items') or [])
    lock, groups = items.get('single_player_lock'), items.get('model_matrix_groups')
    r['verdict_code'] = VERDICT.get(r.get('verdict'), 'v-unknown')
    r['single_player'] = {'found': bool(lock and lock.get('fix') == 'doctor')}
    r['models'] = {'fixable': len((groups.get('data') or {}).get('models') or []) if groups and
                   groups.get('fix') == 'doctor' else 0}
    portraits, pointers, uabi = items.get('portrait_camera'), items.get('data_pointers'), items.get('uabi_distinct')
    runs = r.get('verdict') != 'no'
    from doctor.mpq import mpqadd
    writable = mpqadd.format(job['map']) == 0 or 'protected_archive' in items
    if not writable:
        r['models'] = {'fixable': 0}
        portraits = pointers = None
        runs = False
    r['portraits'] = {'fixable': len((portraits.get('data') or {}).get('models') or []) if portraits else 0}
    _mn = items.get('model_names')
    r['model_names'] = {'fixable': len(((_mn.get('data') or {}).get('names') or [])) if _mn else 0}
    r['data_pointers'] = {'fixable': len((pointers.get('data') or {}).get('fields') or []) if pointers else 0}
    textures = items.get('kk_textures')
    r['kk_textures'] = {'fixable': (textures.get('data') or {}).get('count', 0) if textures and writable else 0}
    icons = items.get('disabled_icons')
    r['disabled_icons'] = {'fixable': (icons.get('data') or {}).get('count', 0) if icons and writable else 0}
    sides = items.get('console_sides')
    r['console_sides'] = {'fixable': (sides.get('data') or {}).get('count', 0) if sides and writable else 0}
    r['uabi'] = {'distinct': (uabi.get('data') or {}).get('distinct', 0) if uabi and uabi.get('fix') == 'doctor' and
                 runs else 0}
    def _n(code, key):
        x = items.get(code)
        return ((x.get('data') or {}).get(key) or 0) if x and x.get('fix') == 'doctor' and writable else 0
    r['attributes'] = {'fixable': _n('attributes_stale', 'fixable')}
    r['game_overrides'] = {
        'count': _n('game_file_override', 'count'),
        'identical': _n('game_file_override', 'identical'),
    }
    r['requirements'] = {
        'fixable': _n('inherited_requirement', 'fixable') + _n('inherited_item_requirement', 'fixable')
    }
    r['model_paths'] = {'fixable': _n('model_path_fixable', 'fixable')}
    r['graphics_modes'] = {'fixable': _n('graphics_mode_only', 'fixable')}
    _fdf = items.get('fdf_lint')
    r['fdf'] = {'fixable': 1 if _fdf and _fdf.get('fix') == 'doctor' and writable else 0}
    r['slk_objects'] = {'fixable': 0}
    r['lobby_image'] = {'ready': False}
    if writable:
        try:
            from doctor.mpq import mpqread
            a = mpqread.Archive(job['map'])
            has = lambda n: a.find(n) is not None
            if (has('Units\\UnitData.slk') or has('Units\\ItemData.slk')) and not (has('war3map.w3u') or
                                                                                     has('war3map.w3t')):
                r['slk_objects'] = {'fixable': 1}
        except Exception:
            pass
        try:
            from doctor.fix import lobby_image
            r['lobby_image'] = {'ready': lobby_image.scan(job['map']).get('state') == 'ready'}
        except Exception:
            pass
    r['comment_blocks'] = {'fixable': 0, 'files': 0}
    if writable:
        try:
            from doctor.fix import ai_notice
            found = ai_notice.detect(job['map'])
            r['comment_blocks'] = {'fixable': found['total'], 'files': len(found['files'])}
        except Exception:
            pass
    r['preload'] = {'units': 0, 'abilities': 0}
    if r.get('script') == 'jass' and runs:
        from doctor.fix import early_preload
        try:
            pr = early_preload.scan(job['map'])
            r['preload'] = {'units': len(pr.get('units') or []), 'abilities': len(pr.get('abilities') or [])}
        except Exception:
            pass
    return r


def _files(job, progress):
    from doctor.mpq import import_lint
    from doctor.viewers import map_files
    r = map_files.list_files(job['map'], progress)
    if not r.get('error'):
        lint = import_lint.lint(job['map'], progress)
        r['lint'] = lint.get('files') or {}
        r['lint_counts'] = lint.get('counts') or {}
    return r


def _preview(job, progress):
    from doctor.viewers import map_files
    return map_files.preview(job['map'], job['name'])


def _rawcodes(job, progress):
    from doctor.data import rawcodes
    progress('Reading the raw codes')
    return rawcodes.extract(job['map'])


def _recipes(job, progress):
    from doctor.data import recipes
    r = recipes.find(job['map'], progress, all_kinds=bool(job.get('all')))
    r['text'] = recipes.text(r)
    r['csv'] = recipes.csv_text(r)
    r['json'] = recipes.json_text(r)
    return r


def _guide(job, progress):
    from doctor.data import player_guide
    sections = job.get('sections') or list(player_guide.SECTIONS)
    if not isinstance(sections, list) or not set(sections) <= set(player_guide.SECTIONS):
        raise ValueError('the guide sections are %s' % ', '.join(player_guide.SECTIONS))
    d = player_guide.build(job['map'], sections, progress)
    return {'map': d['map'], 'name': d['title'], 'language': d['language'], 'sections': d['sections'],
            'coverage': player_guide.coverage(d), 'warnings': d['warnings'], 'error': d['error'],
            'html': None if d['error'] else player_guide.render(d), 'review': player_guide.review(d)}


def _extract(job, progress):
    from doctor.viewers import map_files
    return map_files.extract(job['map'], job['names'], job['folder'], progress)


def _extract_all(job, progress):
    from doctor.viewers import map_files
    return map_files.extract_all(job['map'], job['folder'], progress, kind=job.get('kind'), game_dir=job.get('game'))


def _script(job, progress):
    from doctor.viewers import map_files
    return map_files.script(job['map'])


def _script_export(job, progress):
    from doctor.viewers import map_files
    progress('Saving the script')
    return map_files.save_script(job['map'], job['file'])


def _script_checks(job, progress):
    from doctor.script import script_checks
    progress('Checking the script')
    return script_checks.check(job['map'])


def _triggers(job, progress):
    from doctor.viewers import map_files
    return map_files.triggers(job['map'], progress)


def _cheatpacks(job, progress):
    from doctor.fix import cheatpacks
    progress('Reading the cheat packs')
    return cheatpacks.list_packs(job['map'])


def _cheatpack_inject(job, progress, emit=lambda event: None):
    from doctor.fix import cheatpacks
    from doctor.fix import unprotect as D
    out = D.free_output(job['map'], '_' + str(job.get('pack') or 'cheat'))
    emit({'type': 'output', 'path': out})
    r = cheatpacks.inject(job['map'], out, job.get('pack'), job.get('options') or {}, progress,
                          durable=bool(job.get('durable')))
    if job.get('strip_indent') and r.get('file') and os.path.isfile(r['file']):
        r['lines'] = list(r.get('lines') or []) + strip_indent_step(r['file'], progress)
    return {'lines': page_lines(r.get('lines') or []), 'file': r.get('file'), 'pack': r.get('pack'),
            'outcome': 'ok' if r.get('file') else 'failed', 'syntax': r.get('syntax'),
            'script': r.get('script'), 'options': r.get('options')}


def _qol(job, progress):
    from doctor.fix import qol
    progress('Reading the script')
    return qol.scan(job['map'])


SAVECODE_ON = False


def _save_code():
    import importlib
    return importlib.import_module('save_code')


def _savecode(job, progress):
    save_code = _save_code()
    r = save_code.describe(job['map'], job.get('name') or save_code.DEFAULT_NAME, progress)
    r['lines'] = page_lines(r.get('lines') or [])
    return r


def _savecode_read(job, progress):
    save_code = _save_code()
    r = save_code.read_map_code(job['map'], job.get('code') or None, job.get('file_text') or None,
                                job.get('name') or save_code.DEFAULT_NAME, progress)
    r['lines'] = page_lines(r.get('lines') or [])
    return r


def _savecode_make(job, progress):
    save_code = _save_code()
    r = save_code.make_map_code(job['map'], job.get('state') or {}, job.get('name') or save_code.DEFAULT_NAME,
                                progress)
    lines = list(r.get('lines') or [])
    if r.get('took') and job.get('to'):
        text = r.get('code') or next(iter((r.get('files') or {}).values()), None)
        if text:
            to = os.path.abspath(job['to'])
            with open(to, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(text)
            r['written'] = to
            lines.append(('good', 'Saved as: %s' % to))
    r['lines'] = page_lines(lines)
    r['outcome'] = 'ok' if r.get('took') else 'failed'
    return r


def _qol_apply(job, progress, emit=lambda event: None):
    from doctor.fix import qol
    from doctor.fix import unprotect as D
    out = D.free_output(job['map'], '_qol')
    emit({'type': 'output', 'path': out})
    r = qol.fix(job['map'], out, job.get('options') or {}, progress)
    if job.get('strip_indent') and r.get('file') and os.path.isfile(r['file']):
        r['lines'] = list(r.get('lines') or []) + strip_indent_step(r['file'], progress)
    done = r.get('state') == 'done'
    return {'lines': page_lines(r.get('lines') or []), 'file': r.get('file') if done else None,
            'outcome': 'ok' if done else ('nothing' if r.get('state') == 'nothing_to_do' else 'failed'),
            'state': r.get('state'), 'options': r.get('options')}


def _script_lua(job, progress, emit=lambda event: None):
    from doctor.script import jass_to_lua
    from doctor.fix import unprotect as D
    out = D.free_output(job['map'], '_lua')
    emit({'type': 'output', 'path': out})
    r = jass_to_lua.to_lua_map(job['map'], out, progress)
    done = r.get('state') == 'done'
    return {'lines': page_lines(r.get('lines') or []), 'file': r.get('file') if done else None,
            'outcome': 'ok' if done else 'failed' if r.get('state') == 'failed' else 'nothing',
            'state': r.get('state'), 'game_cases': [{'text': t, 'count': n} for t, n in r.get('game_cases') or []]}


def _translation_memo_key(path):
    from doctor.data import memo
    if not (TAB_MEMO and memo.folder()):
        return None
    return _tab_memo_key({'map': path}, 'translation_text')


def _translation_io():
    from doctor.translation import translation_io
    translation_io.collect_memo = _translation_memo_key
    return translation_io


def _translation_export(job, progress):
    translation_io = _translation_io()
    only = job.get('only')
    if job['file'].lower().endswith(('.html', '.htm')):
        return translation_io.export_html(job['map'], job['file'], progress, only)
    return translation_io.export(job['map'], job['file'], progress, only, images=bool(job.get('images')))


def _translation_groups(job, progress):
    translation_io = _translation_io()
    return translation_io.groups(job['map'], progress)


def _translation_check(job, progress):
    translation_io = _translation_io()
    return translation_io.check(job['map'], job['file'], progress)


def _translation_machine(job, progress, emit=lambda event: None):
    from doctor.translation import machine_translate
    translation_io = _translation_io()
    r = machine_translate.translate_map(job['map'], job['file'], progress, job.get('only'),
                                        job.get('quality') or 'best', images=bool(job.get('images')),
                                        keep=job.get('keep'), log=emit)
    if r.get('state') == 'done':
        r['check'] = translation_io.check(job['map'], job['file'], progress)
    if r.get('log'):
        r['log_file'] = machine_translate.write_log(job['map'], r['log'], os.path.dirname(os.path.abspath(job['file'])))
    return r


def _translation_override(job, progress, emit=lambda event: None):
    from doctor.fix import unprotect as D
    translation_io = _translation_io()
    out = D.free_output(job['map'], '_translation', '.mpq')
    emit({'type': 'output', 'path': out})
    r = translation_io.override(job['map'], job['file'], out, progress)
    r['rejected'] = r['rejected'][:500]
    return r


def _translation_images(job, progress):
    from doctor.translation import translation_io
    return translation_io.images_review(job['map'], job['file'], progress)


def _translation_image_preview(job, progress):
    from doctor.translation import translation_io
    return translation_io.image_preview(job['map'], job['entries'])


def _translation_update(job, progress):
    translation_io = _translation_io()
    r = translation_io.update(job['file'], job.get('changes') or {})
    r['check'] = translation_io.check(job['map'], job['file'], progress)
    return r


def _compare(job, progress):
    from doctor.viewers import map_compare
    return map_compare.compare(job['map'], job['other'], progress)


REPORT_MAP_URL = 'https://doctor.devoltz.party/api/report-map'
REPORT_MAP_MAX = 1 << 30
REPORT_MAP_PIECE = 48 << 20
REPORT_MAP_HEAD = 1 << 20
REPORT_MAP_TYPES = ('.w3x', '.w3m', '.w3n', '.xw3x', '.mix', '.asi', '.dll', '.mpq', '.w3mod', '.xmpq')
REPORT_MAP_LABEL = 'Sending the map to the author...'


class ReportMapError(Exception):
    pass


def report_map_send(url, path, progress=None, piece=None, timeout=60):
    import http.client
    from doctor.mpq import mpqlib
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != 'https' and not (parts.scheme == 'http' and parts.hostname in ('127.0.0.1', 'localhost')):
        raise ReportMapError('the address of the receiver is not https')
    total = os.path.getsize(path)
    if total > REPORT_MAP_MAX:
        raise ReportMapError('the map is larger than %d MB' % (REPORT_MAP_MAX >> 20))
    kind = os.path.splitext(path)[1].lower()
    kind = kind if kind in REPORT_MAP_TYPES else ''
    with open(path, 'rb') as f:
        head = f.read(REPORT_MAP_HEAD)
        found = None
        if kind in ('.xw3x', '.xmpq'):
            try:
                from doctor.mpq import xw3x
                found = xw3x.probe_file(path)
            except Exception:
                found = None
        elif total >= 32:
            try:
                found, _skipped = mpqlib.find_header(head, 'map' + kind if kind else None, total)
            except Exception:
                found = None
        if found is None:
            raise ReportMapError('this file is not a map the Doctor can open')
        piece = max(int(piece or REPORT_MAP_PIECE), REPORT_MAP_HEAD)
        sent, ident, key = 0, None, None
        while ident is None or sent < total:
            count = min(piece, total - sent)
            headers = {'Content-Type': 'application/octet-stream', 'Content-Length': str(count)}
            target = parts.path or '/'
            if ident is None:
                headers['X-Map-Size'] = str(total)
                if kind:
                    headers['X-Map-Extension'] = kind
            else:
                target = target.rstrip('/') + '/' + ident
                headers['X-Upload-Key'] = key
                headers['X-Offset'] = str(sent)
            link = (http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection)(
                parts.hostname, parts.port, timeout=timeout)
            try:
                try:
                    link.putrequest('POST', target, skip_accept_encoding=True)
                    for k, v in headers.items():
                        link.putheader(k, v)
                    link.endheaders()
                except OSError as e:
                    raise ReportMapError('the receiver could not be reached (%s)' % (e.strerror or type(e).__name__))
                f.seek(sent)
                gone = 0
                broken = None
                try:
                    while gone < count:
                        b = f.read(min(1 << 20, count - gone))
                        if not b:
                            raise ReportMapError('the map changed while it was being sent')
                        link.send(b)
                        gone += len(b)
                        if progress:
                            progress(sent + gone, total)
                except OSError as e:
                    broken = e
                try:
                    answer = link.getresponse()
                    raw = answer.read(65536)
                except (OSError, http.client.HTTPException) as e:
                    raise ReportMapError('the connection to the receiver broke (%s)'
                                         % ((broken or e).strerror if isinstance(broken or e, OSError) and
                                            (broken or e).strerror else type(broken or e).__name__))
            finally:
                link.close()
            try:
                data = json.loads(raw.decode('utf-8')) if raw else {}
            except ValueError:
                data = {}
            if not isinstance(data, dict):
                data = {}
            if answer.status != 200:
                raise ReportMapError(str(data.get('error') or 'the receiver answered %d' % answer.status)[:200])
            got = data.get('received')
            if not isinstance(got, int) or not sent < got <= total or (ident and data.get('id') != ident):
                raise ReportMapError('the receiver gave an answer that does not fit')
            if ident is None:
                ident, key = str(data.get('id') or ''), str(data.get('key') or '')
                if not ident or not key:
                    raise ReportMapError('the receiver gave an answer that does not fit')
            sent = got
    return ident


def _report_upload(job):
    from doctor.app import job_progress
    path = job.get('map')
    job_progress.topo('report_upload', REPORT_MAP_LABEL)
    mb = lambda n: (n + (1 << 20) - 1) >> 20
    try:
        if not path or not os.path.isfile(path):
            raise ReportMapError('there is no map to send')
        ident = report_map_send(REPORT_MAP_URL, path, lambda a, b: job_progress.avanca(mb(a), max(1, mb(b))))
    except ReportMapError as e:
        return {'outcome': 'failed', 'error': str(e), 'lines': [['bad', 'The map was not sent: %s' % e]]}
    except OSError as e:
        return {'outcome': 'failed', 'error': e.strerror or type(e).__name__,
                'lines': [['bad', 'The map was not sent: %s' % (e.strerror or type(e).__name__)]]}
    return {'outcome': 'ok', 'id': ident, 'lines': [['good', 'The map was sent to the author: %s' % ident]]}


def _downgrade_w3i(job, progress, emit=lambda event: None):
    from doctor.fix import downgrade
    from doctor.fix import unprotect as D
    version = str(job.get('version') or '1.29.2')
    out = D.free_output(job['map'], '_' + version.replace('.', '_'))
    emit({'type': 'output', 'path': out})
    r = downgrade.fix_w3i(job['map'], out, version, progress)
    done = r.get('state') == 'done'
    return {'lines': page_lines(r.get('lines') or []), 'file': out if done and os.path.isfile(out) else None,
            'outcome': 'ok' if done else ('nothing' if r.get('state') == 'nothing_to_do' else 'failed')}


def _model3d(job, progress):
    from doctor.fix import model_3d
    return model_3d.payload(job['map'], job['name'])


def _models_maps(job):
    out = [job['map']]
    for p in job.get('maps') or []:
        if p and p not in out:
            out.append(p)
    return out


def _models_list(job, progress):
    from doctor.models import model_export
    return model_export.listing(_models_maps(job), progress)


def _models_preview(job, progress):
    from doctor.models import model_export
    source = job.get('source') or job['map']
    if os.path.abspath(source) != os.path.abspath(job['map']) and no_edit_of(source):
        return {'name': job.get('name'), 'error': NO_EDIT_REFUSED, 'record': None, 'files': [],
                'drawable': False, 'textures': {}, 'outside': []}
    return model_export.preview(source, job['name'], job.get('target') or model_export.DEFAULT_TARGET,
                                 bool(job.get('original')))


def _models_export(job, progress, emit):
    from doctor.models import model_export
    out = job['zip']
    emit({'type': 'output', 'path': out})
    target = job.get('target') or model_export.DEFAULT_TARGET
    r = model_export.export(_models_maps(job), target, out, job.get('selection'), progress)
    if r['error']:
        return {'lines': [['bad', 'The models were not exported: %s' % r['error']]], 'file': None,
                'outcome': 'failed', 'counts': r['counts']}
    c = r['counts']
    total = sum(c.values()) - c.get('not_model', 0) - c.get('unreadable', 0)
    lines = [['good', '%d models exported for %s, in %d folders.' % (total - c.get('failed', 0),
                                                                      model_export.TARGETS[target]['label'],
                                                                      r['folders'])]]
    if c.get('fixed'):
        lines.append(['info', '%d had a protection undone or a fix applied.' % c['fixed']])
    if c.get('warning'):
        lines.append(['warn', '%d have a warning: MANIFEST.json in the zip says which and why.' % c['warning']])
    if c.get('failed'):
        lines.append(['bad', '%d could not be exported: MANIFEST.json in the zip says why.' % c['failed']])
    if r['duplicates']:
        lines.append(['info', '%d were the same model found again and went once.' % r['duplicates']])
    if c.get('not_model'):
        lines.append(['info', '%d files named like models are something else (a sound, an image, text) and were left '
                              'out.' % c['not_model']])
    unnamed_sealed = sum(
        1 for m in r['models'] if m.get('state') == 'unreadable' and str(m.get('name')).startswith('#')
    )
    if unnamed_sealed:
        lines.append(['info', '%d unnamed files the map encrypts with their names could not be read and were left '
                              'out.' % unnamed_sealed])
    if c.get('unreadable', 0) - unnamed_sealed:
        lines.append(['warn', '%d models are encrypted in a way the Doctor cannot open and were left out: '
                              'MANIFEST.json in the zip says why.' % (c['unreadable'] - unnamed_sealed)])
    for m in r['maps']:
        if m.get('error'):
            lines.append(['bad', '%s: %s' % (os.path.basename(m['path']), m['error'])])
    lines.append(['info', 'Each folder is one model with its textures, and the model looks for them in war3mapImported '
                          'under a folder of the same name: import them with that path. Textures the game already has '
                          'are not included.'])
    return {'lines': lines, 'file': out, 'outcome': 'ok' if total - c.get('failed', 0) else 'nothing', 'counts': c,
            'duplicates': r['duplicates']}


def _diag_make(job, progress, emit, G):
    from doctor.fix import diagnose
    from doctor.fix import unprotect as D
    out = D.free_output(job['map'], '_diag')
    emit({'type': 'output', 'path': out})
    version = getattr(G, 'VERSION', None) or getattr(G, 'VERSION', None) or ''
    mode = job.get('mode') if job.get('mode') in ('all', 'init') else 'entry'
    r = diagnose.make(job['map'], out, mode, doctor=version, progress=progress)
    if r['state'] != 'done':
        return {'lines': [['bad', r['error'] or 'The diagnostic copy was not made.']], 'file': None,
                'outcome': 'failed'}
    log = os.path.join(diagnose.game_folder(), 'CustomMapData', r['log'])
    if r['language'] == 'jass':
        what = ('%d function(s) marked (%s), of %d in the script.' % (
            r['marked'], 'every function' if r['mode'] == 'all' else 'the ones the game starts', r['functions']))
        if r.get('init_folder'):
            what += (' The load is marked too: one file per step, written at once, in %s (a load that hangs still '
                     'leaves them).' % os.path.join(diagnose.game_folder(), 'CustomMapData', r['init_folder']))
            ini = r.get('init') or {}
            if ini.get('skipped_functions') or ini.get('skipped_calls'):
                what += (' The load has more than the markers cover: %d function(s) and %d call(s) carry no marker, '
                         'so a stop may be reported in the function that called them.'
                         % (ini.get('skipped_functions') or 0, ini.get('skipped_calls') or 0))
    else:
        what = 'The callbacks the game runs, and main and config, run inside pcall: each Lua error is logged.'
    lines = [['good', 'The diagnostic copy is written. ' + what],
             ['info', 'Play this copy until the problem happens (or until the game closes). While it runs it writes '
                      'its log once a second to:'],
             ['info', log],
             ['info', 'Then read it here: Read a diagnostic log. Attach the log to a problem report as well.']]
    return {'lines': lines, 'file': out, 'outcome': 'ok', 'log': log, 'language': r['language'],
            'marked': r['marked']}


def _diag_logs(job, progress):
    from doctor.fix import diagnose
    return {'folder': diagnose.log_folder(), 'logs': diagnose.logs()}


def _diag_read(job, progress):
    from doctor.fix import diagnose
    r = diagnose.read_log(job['file'])
    r['text'] = diagnose.text(r)
    r['findings'] = page_lines(r.get('findings') or [])
    return r


def _crash_list(job, progress):
    from doctor.fix import crash_report
    log = crash_report.current_log()
    return {'folder': crash_report.errors_folder(), 'reports': crash_report.folders(),
            'log': log if os.path.isfile(log) else None}


def _crash_read(job, progress):
    from doctor.fix import crash_report
    progress('Reading the report')
    r = crash_report.read(job['file'], job.get('map') if job.get('check_map') else None)
    r['text'] = crash_report.text(r)
    r['findings'] = page_lines(r.get('findings') or [])
    if isinstance(r.get('replay'), dict):
        rp = r['replay']
        r['replay'] = dict((k, rp.get(k)) for k in ('path', 'turns', 'stats', 'source_kind', 'truncated'))
    return r


def _replay_list(job, progress):
    from doctor.fix import replay_read
    return {'replays': replay_read.folders()}


def _replay_read(job, progress):
    from doctor.fix import replay_read
    progress('Reading the replay')
    r = replay_read.read(job['file'])
    out = dict((k, r.get(k)) for k in ('path', 'error', 'header', 'game', 'players', 'chat', 'leaves', 'syncs',
                                       'format', 'turns', 'stats', 'truncated', 'source_kind'))
    out['frames'] = (r.get('frames') or [])[-50:]
    out['text'] = replay_read.text(r)
    out['findings'] = page_lines(r.get('findings') or [])
    return out


def _save_read(job, progress):
    from doctor.fix import save_files
    progress('Reading the save')
    out = save_files.diag(job['file'])
    out['written'] = save_files.extract(job['file'], job['folder']) if job.get('folder') else []
    return out


def _replay_compare(job, progress):
    from doctor.fix import replay_read
    a, b = replay_read.read(job['a']), replay_read.read(job['b'])
    r = replay_read.compare(a, b)
    bad = a.get('error') or b.get('error')
    if bad:
        r['error'] = bad
    return r


def _desync_compare(job, progress):
    from doctor.fix import crash_report
    return crash_report.compare_desync(job['a'], job['b'])


TOOLS = {
    'card': _card,
    'card_image': _card_image,
    'gradient': _gradient,
    'reforged': _reforged,
    'files': _files,
    'preview': _preview,
    'extract': _extract,
    'extract_all': _extract_all,
    'script': _script,
    'script_checks': _script_checks,
    'script_export': _script_export,
    'script_lua': _script_lua,
    'triggers': _triggers,
    'cheatpacks': _cheatpacks,
    'cheatpack_inject': _cheatpack_inject,
    'rawcodes': _rawcodes,
    'recipes': _recipes,
    'guide': _guide,
    'qol': _qol,
    'qol_apply': _qol_apply,
    'translation_export': _translation_export,
    'translation_groups': _translation_groups,
    'translation_check': _translation_check,
    'translation_machine': _translation_machine,
    'translation_images': _translation_images,
    'translation_image_preview': _translation_image_preview,
    'translation_update': _translation_update,
    'compare': _compare,
    'diag_logs': _diag_logs,
    'diag_read': _diag_read,
    'crash_list': _crash_list,
    'crash_read': _crash_read,
    'model3d': _model3d,
    'models_list': _models_list,
    'models_preview': _models_preview,
    'replay_list': _replay_list,
    'replay_read': _replay_read,
    'save_read': _save_read,
    'replay_compare': _replay_compare,
    'desync_compare': _desync_compare,
    'port_targets': _port_targets,
}

if SAVECODE_ON:
    TOOLS.update({'savecode': _savecode, 'savecode_read': _savecode_read, 'savecode_make': _savecode_make})


def _warm_up():
    try:
        from doctor.fix import unprotect
        from doctor.viewers import map_files
        from doctor.app import job_progress
    except Exception:
        pass


def _warm_imports():
    yield
    yield
    yield
    yield
    yield
    from doctor.data import casc_wc3
    yield
    from doctor.fix import editor_version
    yield
    from doctor.fix import reforged_check
    yield
    from doctor.translation import translation_io
    yield
    from doctor.triggers import trigger_restore
    yield
    yield
    from doctor.fix import qol
    yield
    yield
    yield
    from doctor.fix import game_paths
    yield
    from doctor.mpq import import_lint
    yield
    from doctor.script import script_checks
    yield
    yield
    yield
    yield
    yield
    yield
    yield
    yield
    yield
    yield
    yield
    from doctor.fix import early_preload
    yield
    yield
    yield
    yield


def _job_waits():
    try:
        if os.name == 'nt':
            import _winapi
            import msvcrt
            return _winapi.PeekNamedPipe(msvcrt.get_osfhandle(0), 0)[0] > 0
        import select
        return bool(select.select([0], [], [], 0)[0])
    except Exception:
        return True


def _warm_more():
    try:
        for _step in _warm_imports():
            if _job_waits():
                return
    except Exception:
        pass


class _Path(list):
    def insert(self, index, item):
        if index == 0 and item in self:
            self.remove(item)
        list.insert(self, index, item)


def _stdout_to_stderr():
    try:
        sys.stderr.flush()
        os.dup2(2, 1)
        if os.name == 'nt':
            import ctypes
            import msvcrt
            k32 = ctypes.WinDLL('kernel32')
            k32.SetStdHandle.argtypes = (ctypes.c_ulong, ctypes.c_void_p)
            k32.SetStdHandle(ctypes.c_ulong(-11).value, msvcrt.get_osfhandle(1))
    except (OSError, AttributeError, ValueError):
        pass


def worker_main(window=None):
    window = window or sys.modules['__main__']
    global MARK, TAB_MEMO
    MARK = True
    TAB_MEMO = True
    from doctor.app import windows_rules
    windows_rules.apply()
    import gc
    gc.set_threshold(200000, 20, 20)
    from doctor.script import jass_ast
    jass_ast.FREEZE_TREES[0] = True
    out = os.fdopen(os.dup(1), 'w', encoding='utf-8', newline='\n')
    sys.stdout = sys.stderr
    _stdout_to_stderr()
    lock = threading.Lock()

    def emit(event):
        with lock:
            out.write(json.dumps(_jsonable(event)) + '\n')
            out.flush()

    sys.path = _Path(sys.path)
    try:
        _warm_up()
        _warm_more()
        job = json.loads(sys.stdin.buffer.read().decode('utf-8'))
        t0 = time.time()
        result = run_job(job, emit, window)
        emit({'type': 'result', 'data': result, 'seconds': round(time.time() - t0, 1)})
        return 0
    except BaseException as e:
        emit({'type': 'error', 'message': '%s: %s' % (type(e).__name__, e) if str(e) else type(e).__name__,
              'trace': traceback.format_exc(limit=8)})
        return 1
    finally:
        out.flush()


def end_worker(code):
    import atexit
    try:
        threading._shutdown()
        atexit._run_exitfuncs()
    except Exception:
        pass
    for f in (sys.stdout, sys.stderr):
        try:
            f.flush()
        except (AttributeError, OSError, ValueError):
            pass
    os._exit(code or 0)


CACHE = cache_base()


def cache_folder(version):
    keep = 'v%s' % version
    folder = os.path.join(CACHE, keep)
    try:
        os.makedirs(folder, exist_ok=True)
        for name in os.listdir(CACHE):
            p = os.path.join(CACHE, name)
            if name == keep:
                continue
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                try:
                    os.remove(p)
                except OSError:
                    pass
    except OSError:
        pass
    prune_diagnoses(folder)
    return folder


DIAG_DAYS = 30
DIAG_BYTES = 1 << 30


def prune_diagnoses(folder, now=None):
    now = time.time() if now is None else now
    found, gone = [], 0
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    for name in names:
        if not name.startswith('diag_') or not name.endswith(('.pickle', '.new')):
            continue
        p = os.path.join(folder, name)
        try:
            st = os.stat(p)
        except OSError:
            continue
        if (name.endswith('.new') and now - st.st_mtime > 3600) or now - st.st_mtime > DIAG_DAYS * 86400:
            try:
                os.remove(p)
                gone += 1
            except OSError:
                pass
        elif name.endswith('.pickle'):
            found.append((st.st_mtime, st.st_size, p))
    total = sum(s for _t, s, _p in found)
    for _t, size, p in sorted(found):
        if total <= DIAG_BYTES:
            break
        try:
            os.remove(p)
            gone += 1
            total -= size
        except OSError:
            pass
    return gone


JOB_PREFIX = 'devos_map_doctor_job_'


def sweep_job_folders(base=None, age=86400, now=None):
    if os.name != 'nt':
        return 0
    base = base or tempfile.gettempdir()
    now = time.time() if now is None else now
    gone = 0
    try:
        names = [n for n in os.listdir(base) if n.startswith(JOB_PREFIX)]
    except OSError:
        return 0
    for name in names:
        p = os.path.join(base, name)
        try:
            if not os.path.isdir(p) or now - os.stat(p).st_mtime < age:
                continue
            log = os.path.join(p, 'worker.log')
            if os.path.exists(log):
                os.remove(log)
        except OSError:
            continue
        shutil.rmtree(p, ignore_errors=True)
        gone += not os.path.isdir(p)
    return gone


def part_of(output):
    base, ext = os.path.splitext(output)
    return base + '.part' + (ext or '.w3x')


def step_copy(out, step):
    base, ext = os.path.splitext(out)
    return base + '.' + step + ext


LEFTOVER_STEPS = ('strip_indent', 'kk_textures', 'disabled_icons', 'small')


def _leftovers_writing(target):
    p = part_of(target)
    return [p, p + '.v1', p + '.lossy.w3x', part_of(p + '.lossy.w3x'), target + '.attributes.part',
            part_of(target + '.attributes.part')]


def _filled(path):
    try:
        return os.path.isfile(path) and os.path.getsize(path) > 0
    except (OSError, TypeError, ValueError):
        return False


def leftovers_of(output):
    out = _leftovers_writing(output) + _leftovers_writing(part_of(output))
    for s in LEFTOVER_STEPS:
        out += [step_copy(output, s)] + _leftovers_writing(step_copy(output, s))
    return [p for k, p in enumerate(out) if p not in out[:k] and p != output]


class _Tree:
    def __init__(self, proc):
        self.proc = proc
        self.handle = None
        self.lock = threading.Lock()
        if os.name == 'nt':
            try:
                self.handle = _job_object(proc)
            except (OSError, AttributeError, ValueError):
                self.handle = None

    def kill(self):
        proc = self.proc
        with self.lock:
            if os.name == 'nt':
                if self.handle:
                    _k32().TerminateJobObject(self.handle, 1)
                elif proc.returncode is None and proc.poll() is None:
                    try:
                        subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=10)
                    except (OSError, subprocess.SubprocessError):
                        pass
            elif proc.returncode is None:
                try:
                    import signal
                    os.killpg(proc.pid, signal.SIGKILL)
                except (OSError, AttributeError):
                    pass
        try:
            proc.kill()
        except OSError:
            pass

    def wait(self, until):
        while True:
            with self.lock:
                left = _job_processes(self.handle) if self.handle else 0
            if not left:
                return True
            if time.time() >= until:
                return False
            time.sleep(0.05)

    def close(self):
        with self.lock:
            if self.handle:
                _k32().CloseHandle(self.handle)
                self.handle = None


def _k32():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k32.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                              ctypes.c_void_p)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    return k32


def _job_structs():
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                    ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                    ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD),
                    ('SchedulingClass', wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('BasicLimitInformation', Basic), ('IoInfo', ctypes.c_uint64 * 6),
                    ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                    ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]

    class Accounting(ctypes.Structure):
        _fields_ = [('Times', ctypes.c_int64 * 4), ('TotalPageFaultCount', wintypes.DWORD),
                    ('TotalProcesses', wintypes.DWORD), ('ActiveProcesses', wintypes.DWORD),
                    ('TotalTerminatedProcesses', wintypes.DWORD)]
    return Extended, Accounting


def _job_object(proc):
    import ctypes
    k32 = _k32()
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    Extended, _Accounting = _job_structs()
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000
    if not (k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) and
            k32.AssignProcessToJobObject(job, int(proc._handle))):
        k32.CloseHandle(job)
        return None
    return job


def _job_processes(job):
    import ctypes
    _Extended, Accounting = _job_structs()
    acc = Accounting()
    if not _k32().QueryInformationJobObject(job, 1, ctypes.byref(acc), ctypes.sizeof(acc), None):
        return 0
    return acc.ActiveProcesses


def _kill_tree(proc):
    tree = getattr(proc, 'doctor_tree', None)
    if tree is not None:
        tree.kill()
        return
    try:
        proc.kill()
    except OSError:
        pass


def _wait_tree(proc, until):
    tree = getattr(proc, 'doctor_tree', None)
    return tree.wait(until) if tree is not None else True


def _remove_folder(path, wait=2.0):
    end = time.time() + wait
    while True:
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.isdir(path) or time.time() >= end:
            return
        time.sleep(0.05)


def _close_tree(proc):
    tree = getattr(proc, 'doctor_tree', None)
    if tree is not None:
        tree.close()


READ_FILE_MAX = 32 << 20


def write_atomic(path, text, newline):
    part = path + '.part'
    try:
        with open(part, 'w', encoding='utf-8', newline=newline) as f:
            f.write(text)
        os.replace(part, path)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise


def fit_query(key, text, limit):
    if len(urllib.parse.urlencode({key: text})) <= limit:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if len(urllib.parse.urlencode({key: text[:mid]})) <= limit:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo]


WARM = 2
WARM_OPEN, WARM_TABS, WARM_SECONDS = 6, 3, 20
WARM_CORES, WARM_MEMORY = 8, 4 << 30


def free_memory():
    try:
        if os.name != 'nt':
            return os.sysconf('SC_AVPHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')
        import ctypes
        st = (ctypes.c_uint64 * 8)()
        ctypes.cast(st, ctypes.POINTER(ctypes.c_uint32))[0] = ctypes.sizeof(st)
        return st[2] if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)) else 0
    except (AttributeError, OSError, ValueError):
        return 0


class Job:
    def __init__(self, ident, task, tmp=None):
        self.ident, self.task = ident, task
        self.proc = None
        self.tmp = tmp or tempfile.mkdtemp(prefix='devos_map_doctor_job_')
        self.output = None
        self.reserved = False
        self.more = []
        self.cancelled = False
        self.started = time.time()
        self.log = None
        self.writing = None


class Api:
    def __init__(self, version, initial_map=None, updater=None):
        self._window = None
        self._version = version
        self._initial = initial_map
        self._updater = updater
        self._cache = cache_folder(version)
        sweep_job_folders()
        self._jobs = {}
        self._next = 0
        self._lock = threading.Lock()
        self._warm = []
        self._opened = 0
        self._warm_lock = threading.Lock()
        self._closed = False
        self._granted = set()
        self._release = None
        self._installing = threading.Lock()

    def hello(self):
        repo = getattr(self._updater, 'REPOSITORY', None)
        return {'version': self._version, 'app': APP, 'map': self._initial, 'settings': load_settings(),
                'repository': None if not repo or repo.startswith('OWNER/') else repo}

    def save_settings(self, data):
        save_settings(data)
        return True

    def _dialog(self, kind, **kw):
        r = self._window.create_file_dialog(kind, **kw)
        if not r:
            return None
        path = os.path.normpath(r if isinstance(r, str) else r[0])
        self._granted.add(os.path.normcase(os.path.abspath(path)))
        return path

    def _picked(self, path):
        if not isinstance(path, str) or os.path.normcase(os.path.abspath(path)) not in self._granted:
            raise PermissionError('not a file picked in this window')
        return path

    def pick_map(self):
        import webview
        return self._dialog(webview.FileDialog.OPEN, file_types=MAP_TYPES)

    def pick_file(self, kind):
        import webview
        types = {'translation': ('Translation files (*.json;*.html;*.htm)', 'All files (*.*)'),
                 'package': ('Art packages (*.mix;*.asi;*.dll;*.mpq;*.w3mod;*.xmpq;*.zip)', 'All files (*.*)'),
                 'image': ('Images (*.png;*.jpg;*.jpeg;*.bmp;*.tga;*.blp)', 'All files (*.*)'),
                 'log': ('Diagnostic logs (*.pld)', 'All files (*.*)'),
                 'crash': ('Crash reports and game logs (*.txt)', 'All files (*.*)'),
                 'replay': ('Warcraft III replays (*.w3g)', 'All files (*.*)'),
                 'map': MAP_TYPES}.get(kind, ('All files (*.*)',))
        kw = {}
        if kind in ('log', 'crash'):
            from doctor.fix import diagnose
            from doctor.fix import crash_report
            start = diagnose.log_folder() if kind == 'log' else crash_report.errors_folder()
            if os.path.isdir(start):
                kw['directory'] = start
        return self._dialog(webview.FileDialog.OPEN, file_types=types, **kw)

    def pick_save(self, suggested, kind):
        import webview
        types = {'translation': ('Translation files (*.json)',),
                 'translation_html': ('Web page for machine translation (*.html)',),
                 'script': ('Scripts (*.j;*.lua)', 'All files (*.*)'),
                 'recipes': ('Text (*.txt)', 'JSON (*.json)', 'CSV (*.csv)'),
                 'zip': ('Zip files (*.zip)',),
                 'guide': ('Web page (*.html)',)}.get(kind, ('All files (*.*)',))
        return self._dialog(webview.FileDialog.SAVE, save_filename=suggested or '', file_types=types)

    def pick_folder(self):
        import webview
        return self._dialog(webview.FileDialog.FOLDER)

    def read_file(self, path):
        path = self._picked(path)
        if os.path.getsize(path) > READ_FILE_MAX:
            raise ValueError('the file is larger than %d MB' % (READ_FILE_MAX >> 20))
        with open(path, 'rb') as f:
            return base64.b64encode(f.read()).decode('ascii')

    def write_text(self, path, text):
        write_atomic(self._picked(path), text, '')
        return True

    def open_folder(self, path):
        if not path or not os.path.exists(path):
            return False
        if os.name == 'nt':
            subprocess.Popen(['explorer', '/select,', os.path.normpath(path)])
            return True
        folder = path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
        try:
            subprocess.Popen(['xdg-open', folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return False
        return True

    def open_url(self, url):
        if isinstance(url, str) and url.startswith('https://'):
            webbrowser.open(url)
            return True
        return False

    def report_problem(self, title, body):
        repo = self.hello()['repository']
        if not repo:
            return False
        from doctor.mpq import new_names
        title = fit_query('title', str(title)[:200], 1000)
        body = str(body)
        short = fit_query('body', body, new_names.URL_CAP - len(urllib.parse.urlencode({'title': title})))
        query = urllib.parse.urlencode({'title': title, 'body': short})
        webbrowser.open('https://github.com/%s/issues/new?%s' % (repo, query))
        return {'opened': True, 'cut': len(short) < len(body)}

    def report_names(self, names, map_path=None):
        from doctor.mpq import new_names
        repo = self.hello()['repository']
        names = [n for n in (names or []) if isinstance(n, str) and n.strip()]
        if not repo or not names:
            return {'opened': False, 'file': None, 'count': len(names)}
        title = 'New file names (%d)' % len(names)
        body = new_names.body(names, self._version)
        list_file = None
        if len(urllib.parse.urlencode({'body': body})) > new_names.URL_CAP:
            if map_path:
                list_file = os.path.splitext(map_path)[0] + '_new_names.txt'
            else:
                fd, list_file = tempfile.mkstemp(prefix='devos_map_doctor_', suffix='_new_names.txt')
                os.close(fd)
            write_atomic(list_file, '\n'.join(names) + '\n', '\n')
            body = new_names.body(names, self._version, os.path.basename(list_file))
        query = urllib.parse.urlencode({'title': title, 'body': body, 'labels': 'names'})
        webbrowser.open('https://github.com/%s/issues/new?%s' % (repo, query))
        return {'opened': True, 'file': list_file, 'count': len(names)}

    def start(self, task, params=None):
        with self._lock:
            self._next += 1
            ident = 'job%d' % self._next
        warm = self._take_warm()
        if warm:
            proc, log, tmp = warm
            job = Job(ident, task, tmp)
            job.proc = proc
        else:
            job = Job(ident, task)
            try:
                job.proc, log = self._spawn(job.tmp)
            except BaseException:
                shutil.rmtree(job.tmp, ignore_errors=True)
                raise
        job.log = log
        self._jobs[ident] = job
        try:
            job.proc.stdin.write(json.dumps(dict(params or {}, task=task)).encode('utf-8'))
            job.proc.stdin.close()
        except OSError:
            pass
        threading.Thread(target=self._read, args=(job, log), daemon=True).start()
        if task == 'open':
            self._opened = time.time()
        self._refill(self._ahead(task))
        return ident

    def _ahead(self, task):
        if time.time() - self._opened > WARM_SECONDS or WARM < 2:
            return WARM
        if (os.cpu_count() or 1) < WARM_CORES or free_memory() < WARM_MEMORY:
            return WARM
        return WARM_OPEN if task == 'open' else WARM_TABS

    def _spawn(self, tmp):
        env = dict(os.environ, TEMP=tmp, TMP=tmp, DOCTOR_CACHE=self._cache, PYTHONIOENCODING='utf-8',
                   PYTHONUTF8='1')
        log = open(os.path.join(tmp, 'worker.log'), 'wb')
        try:
            proc = subprocess.Popen(worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                    env=env, creationflags=NO_WINDOW if os.name == 'nt' else 0,
                                    start_new_session=os.name != 'nt')
        except BaseException:
            log.close()
            raise
        proc.doctor_tree = _Tree(proc)
        return proc, log

    def _take_warm(self):
        with self._warm_lock:
            while self._warm:
                proc, log, tmp = self._warm.pop(0)
                if proc.poll() is None:
                    return proc, log, tmp
                _kill_tree(proc)
                _close_tree(proc)
                log.close()
                _remove_folder(tmp)
        return None

    def _refill(self, want=None):
        def work():
            with self._warm_lock:
                while not self._closed and len(self._warm) < (WARM if want is None else want):
                    tmp = tempfile.mkdtemp(prefix='devos_map_doctor_job_')
                    try:
                        proc, log = self._spawn(tmp)
                    except Exception:
                        shutil.rmtree(tmp, ignore_errors=True)
                        return
                    self._warm.append((proc, log, tmp))
        threading.Thread(target=work, daemon=True).start()

    def _close_warm(self):
        self._closed = True
        with self._warm_lock:
            for proc, log, tmp in self._warm:
                _kill_tree(proc)
                try:
                    proc.wait(5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                _wait_tree(proc, time.time() + 5)
                _close_tree(proc)
                log.close()
                _remove_folder(tmp)
            del self._warm[:]

    def _read(self, job, log):
        final = None
        try:
            for line in job.proc.stdout:
                try:
                    ev = json.loads(line.decode('utf-8'))
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                if ev.get('type') == 'output' and ev.get('more'):
                    job.more.append((ev.get('path'), bool(ev.get('reserved'))))
                    continue
                if ev.get('type') == 'output':
                    job.output = ev.get('path')
                    job.reserved = bool(ev.get('reserved'))
                    continue
                if ev.get('type') == 'writing':
                    job.writing = ev.get('path')
                    continue
                ev['job'] = job.ident
                if ev.get('type') in ('result', 'error'):
                    final = ev
                else:
                    self._push(ev)
            code = job.proc.wait()
            _wait_tree(job.proc, time.time() + 5)
            log.close()
            if job.cancelled and final is None:
                final = {'type': 'cancelled', 'job': job.ident}
                if job.output:
                    self._drop_part(job)
                    final['kept'] = _filled(job.output)
                    final['output'] = job.output
                self._drop_writing(job)
            elif final is None:
                try:
                    with open(os.path.join(job.tmp, 'worker.log'), 'rb') as f:
                        tail = f.read()[-1500:].decode('utf-8', 'replace')
                except OSError:
                    tail = ''
                final = {'type': 'error', 'job': job.ident, 'message': 'The worker stopped (exit code %s).' % code,
                         'trace': tail}
                if job.output:
                    self._drop_part(job)
                self._drop_writing(job)
                if job.task == 'port' and job.output:
                    write_port_failure(os.path.splitext(job.output)[0] + '.report.txt', final['message'], tail)
            elif final.get('type') == 'error' and job.output:
                self._drop_part(job)
        except Exception as e:
            _kill_tree(job.proc)
            try:
                job.proc.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                pass
            _wait_tree(job.proc, time.time() + 5)
            if job.output:
                self._drop_part(job)
            self._drop_writing(job)
            final = {'type': 'error', 'job': job.ident, 'trace': traceback.format_exc(limit=8),
                     'message': 'The window could not read the worker (%s: %s).' % (type(e).__name__, e)}
        finally:
            try:
                log.close()
            except OSError:
                pass
            if final is None:
                final = {'type': 'error', 'job': job.ident, 'message': 'The worker stopped without a result.'}
            final['elapsed'] = round(time.time() - job.started, 1)
            _close_tree(job.proc)
            _remove_folder(job.tmp)
            self._jobs.pop(job.ident, None)
            self._push(final)

    @staticmethod
    def _drop_part(job):
        for p in leftovers_of(job.output):
            try:
                os.remove(p)
            except OSError:
                pass
        if getattr(job, 'reserved', False) and not _filled(job.output):
            try:
                os.remove(job.output)
            except OSError:
                pass
        for more, reserved in getattr(job, 'more', ()):
            for p in leftovers_of(more) + ([more] if reserved and not _filled(more) else []):
                try:
                    os.remove(p)
                except OSError:
                    pass

    @staticmethod
    def _drop_writing(job):
        if job.writing and job.writing.endswith('.part'):
            try:
                os.remove(job.writing)
            except OSError:
                pass

    def _push(self, ev):
        if self._window is None or self._closed:
            return
        try:
            self._window.evaluate_js('window.doctor && window.doctor.onEvent(%s)' % json.dumps(ev))
        except Exception as e:
            if ev.get('type') in ('result', 'error') and ev.get('job'):
                try:
                    self._window.evaluate_js('window.doctor && window.doctor.onEvent(%s)' % json.dumps(
                        {'type': 'error', 'job': ev['job'], 'elapsed': ev.get('elapsed'),
                         'message': 'The result could not reach the page (%s: %s).' % (type(e).__name__,
                                                                                        str(e)[:120])}))
                except Exception:
                    pass

    def cancel(self, ident):
        job = self._jobs.get(ident)
        if job is None or job.proc is None:
            return False
        job.cancelled = True
        _kill_tree(job.proc)
        return True

    def busy(self):
        return sorted(self._jobs)

    def _close(self, wait=2.0):
        self._close_warm()
        jobs = list(self._jobs.values())
        for job in jobs:
            self.cancel(job.ident)
        end = time.time() + wait
        for job in jobs:
            try:
                job.proc.wait(max(0.05, end - time.time()))
            except (OSError, subprocess.TimeoutExpired):
                continue
            if not _wait_tree(job.proc, end):
                continue
            if job.log is not None:
                job.log.close()
            if job.output:
                self._drop_part(job)
            self._drop_writing(job)
            _remove_folder(job.tmp)

    def check_update(self):
        u = self._updater
        if u is None or not u.enabled(sys.argv):
            return False

        def found(r, event):
            self._release = r
            self._push(event)
        u.check(self._version, lambda r: found(r, {'type': 'update', 'release': r}),
                lambda r: found(r, {'type': 'index', 'release': r, 'missing': not os.path.isfile(u.index_path())}))
        return True

    def _found_release(self, release):
        r = self._release
        if r is None or (isinstance(release, dict) and release.get('version') not in (None, r.get('version'))):
            raise ValueError('no release found by this window')
        return r

    def install_update(self, release):
        try:
            release = self._found_release(release)
        except ValueError as e:
            return str(e)
        if not self._installing.acquire(False):
            return True
        try:
            if self._updater.install(release):
                self._window.destroy()
            return True
        except Exception as e:
            self._updater.open_page(release)
            return str(e)
        finally:
            self._installing.release()

    def download_index(self, release):
        try:
            release = self._found_release(release)
        except ValueError as e:
            self._push({'type': 'index_failed', 'message': str(e)})
            return False

        def work():
            try:
                self._updater.download_index(release)
                self._push({'type': 'index_done'})
            except Exception as e:
                self._push({'type': 'index_failed', 'message': str(e)})
        threading.Thread(target=work, daemon=True).start()
        return True


def run(version, initial_map=None, updater=None, icon=None):
    import webview
    from webview.dom import DOMEventHandler

    api = Api(version, initial_map, updater)
    window = webview.create_window(APP, url=os.path.join(ui_folder(), 'index.html'), js_api=api, width=1200,
                                   height=840, min_size=(940, 620), background_color='#121418', text_select=True)
    api._window = window
    api._refill()

    def closing():
        api._close()

    def dropped(e):
        files = (e.get('dataTransfer') or {}).get('files') or []
        path = files[0].get('pywebviewFullPath') if files else None
        if path:
            api._push({'type': 'dropped', 'path': path})

    def loaded():
        try:
            window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True)
            window.dom.document.events.drop += DOMEventHandler(dropped, True, True)
        except Exception:
            pass

    window.events.closing += closing
    window.events.loaded += loaded
    if os.name == 'nt':
        webview.start(gui='edgechromium', icon=icon)
    else:
        try:
            import gi
            gi.require_version('Gtk', '3.0')
        except (ImportError, ValueError) as e:
            raise SystemExit(LINUX_WINDOW_MISSING % e)
        if getattr(sys, 'frozen', False):
            if os.environ.get('LD_LIBRARY_PATH_ORIG') is not None:
                os.environ['LD_LIBRARY_PATH'] = os.environ['LD_LIBRARY_PATH_ORIG']
            else:
                os.environ.pop('LD_LIBRARY_PATH', None)
        webview.start(gui='gtk', icon=icon)


LINUX_WINDOW_MISSING = '''The window needs GTK and WebKitGTK, which this system does not have (%s).

  Debian, Ubuntu, Mint:  sudo apt install libgirepository-1.0-1 gir1.2-gtk-3.0 gir1.2-webkit2-4.1
  Fedora:                sudo dnf install gobject-introspection gtk3 webkit2gtk4.1
  Arch:                  sudo pacman -S gobject-introspection gtk3 webkit2gtk-4.1

Without the window, the command line does everything the window does: DevosMapDoctor --help'''
