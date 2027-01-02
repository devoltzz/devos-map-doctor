# Ports a KK or M16 platform map to Warcraft III 3.0 in one run, with a report of what is left.
import bisect
import collections
import contextlib
import io
import itertools
import json
import os
import hashlib
import shutil
import time

from doctor.port import fast_rx as re
from doctor.mpq import mpqread
from doctor.app import job_progress
from doctor.port import new
from doctor.port import layer
from doctor.port import dead_type
from doctor.port import fdf_larga

HERE = os.path.dirname(os.path.abspath(__file__))

TETO = 512 << 20
WARNINGS = []


NO_GAME = (
    'this map can only be ported with Warcraft III Reforged installed on this computer, and it was not found (no '
    'Data folder in %s). Install it from Battle.net and try again.'
)


class Aborts(Exception):
    pass


class Recipe(object):
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _utf8(body_text):
    return body_text.encode('latin-1', 'replace').decode('utf-8', 'replace')


def _muted(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            v = f(*a, **k)
        except SystemExit as e:
            v = SystemExit(e.code)
        except Exception as e:
            e.quiet_output = buf.getvalue()
            raise
    return v, buf.getvalue()


NO_RETAG = {}


def _writes(file_path, data_bytes):
    try:
        f = open(file_path, 'wb')
    except FileNotFoundError:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        f = open(file_path, 'wb')
    with f:
        f.write(data_bytes)


def _write_extracted(file_path, data_bytes):
    _writes(file_path, data_bytes)
    if not file_path.lower().endswith('.mdx'):
        return
    try:
        from doctor.models import model_check

        if (
            not model_check.retag_800_layout(data_bytes)[0]
            and not _groups_above(data_bytes)
            and not _box_defect(data_bytes)
        ):
            st = os.stat(file_path)
            NO_RETAG[os.path.normcase(file_path)] = (st.st_size, st.st_mtime_ns)
    except Exception:
        pass


def _box_defect(data_bytes):
    try:
        from doctor.models import model_check
        v = model_check.model_version(data_bytes)
        if v is None or v > 800:
            return False
        from doctor.models import mdx_boxes
        _unused, info = mdx_boxes.fix(data_bytes)
        return bool(info.get('mats') or info.get('geo_ext'))
    except Exception:
        return False


def _groups_above(data_bytes):
    try:
        from doctor.models import mdxgroups
        return max(mdxgroups.group_stats(data_bytes), default=0) > mdxgroups.LIMIT
    except Exception:
        return False


def _fix_mdx_groups(data_bytes):
    if not _groups_above(data_bytes):
        return None, None
    from doctor.models import model_check
    try:
        new, detail = model_check.fix_model(data_bytes)
    except Exception as e:
        return None, '%s: %s' % (type(e).__name__, e)
    if not new:
        return None, detail.get('error') or 'no fix'
    return new, (detail.get('method'), max(detail.get('groups_before') or [0]), max(detail.get('groups_after') or [0]))


def binary_mdl_models(extract, map_has_it):
    output = []
    if not os.path.isdir(extract):
        return output
    for base, _d, fs in os.walk(extract):
        for f in sorted(fs):
            if not f.lower().endswith('.mdl'):
                continue
            p = os.path.join(base, f)
            try:
                with open(p, 'rb') as h:
                    data_bytes = h.read()
            except OSError:
                continue
            if data_bytes[:4] != b'MDLX':
                continue
            fname = os.path.relpath(p, extract).replace(os.sep, '\\')
            mdx = fname[:-4] + '.mdx'
            if map_has_it(mdx) or os.path.exists(os.path.join(extract, *mdx.split('\\'))):
                output.append((fname, None, data_bytes))
            else:
                output.append((fname, mdx, data_bytes))
    return output


def _no_retag(file_path):
    noted = NO_RETAG.get(os.path.normcase(file_path))
    if noted is None:
        return False
    try:
        st = os.stat(file_path)
    except OSError:
        return False
    return (st.st_size, st.st_mtime_ns) == noted


def _destination(root, fname):
    pieces = [p for p in fname.replace('/', '\\').split('\\') if p not in ('', '.', '..')]
    return os.path.join(root, *pieces)


HARMLESS_PROTECTIONS = ('fake_entries', 'scrambled_ids', 'fake_files')
HEADER_ONLY_PROTECTIONS = ('read_only',)


def unprotected_result(map_path, root, log, force_override=False):
    from doctor.fix import unprotect
    p = job_progress.call_expr()
    d, _s = _muted(unprotect.diagnose, map_path, p)
    if isinstance(d, SystemExit) or not isinstance(d, dict):
        return map_path
    code_part = set(p['code'] for p in d.get('protections') or [])
    if 'kk_encrypted' in code_part and not (d.get('kk_virtual_mpq') or {}).get('map_path'):
        raise Aborts(
            'the map is ENCRYPTED by the KK platform: kkmap.jc is only the loader, the real map is outside the '
            'MPQ and only the KK client decrypts it, so it cannot be ported'
        )
    mpq = (
        code_part
        - set(unprotect.BUTTON3_ONLY)
        - set(unprotect.DATA_ONLY)
        - set(getattr(unprotect, 'LUA_ROUTE_ONLY', ()))
    )
    mpq -= set(getattr(unprotect, 'LIMIT_ONLY', ()))
    if not force_override and not mpq - set(HARMLESS_PROTECTIONS):
        return map_path
    output = os.path.join(root, 'unprotected.w3x')
    options = dict((x['hash_key'], False) for x in unprotect.steps(d) if x['action_code'] == 'fix' and
                   x['hash_key'].startswith('data:'))
    if not mpq - set(HARMLESS_PROTECTIONS) - set(HEADER_ONLY_PROTECTIONS):
        keep_names = {'mpq'}
        if code_part & set(['fake_entries', 'fake_files']):
            keep_names |= set(['fake_list', 'listing'])
        options = dict(
            (x['hash_key'], x['hash_key'] in keep_names) for x in unprotect.steps(d) if x['action_code'] == 'fix'
        )
    r, _s = _muted(unprotect.unprotect, map_path, output, p, diag=d, options=options)
    if isinstance(r, dict) and r.get('status') in ('done', 'partial') and os.path.isfile(output):
        log('0. the map protection removed first (%s)' % ', '.join(sorted(mpq)))
        WARNINGS.append(
            'the map was protected (%s): the port started from the unprotected copy' % ', '.join(sorted(mpq))
        )
        return output
    raise Aborts('the map is protected (%s) and the protection could not be removed: %s'
                 % (', '.join(sorted(mpq)), (r.get('err') if isinstance(r, dict) else r)))


REF_FILES = ('common.j', 'blizzard.j', 'common.ai')


def game_reference(root, log):
    if all(os.path.isfile(os.path.join(new.REF, f)) for f in REF_FILES):
        return new.REF
    from doctor.triggers import triggerdata
    ref = os.path.join(root, 'ref')
    for f in REF_FILES:
        t = triggerdata.game_script(f)
        if not t:
            raise Aborts('the game script %s could not be read: the port needs Warcraft III 3.0 installed' % f)
        _writes(os.path.join(ref, f), t.encode('utf-8', 'surrogateescape'))
    from doctor.port import blizzard_map
    from doctor.port import layer
    from doctor.port import lbkkapi
    from doctor.script import pjass
    new.REF = layer.REF_30 = pjass.REF_30 = blizzard_map.REF_30 = lbkkapi.REF_30 = ref
    log('0. the game scripts read from the installed Warcraft III')
    return ref


def lua_route(a, raw_data, body_text, scripts_dir, log):
    from doctor.script import ydwe_lua
    from doctor.port import ydwe_modules
    from doctor.port import ydwe_port
    finding = ydwe_lua.detect(body_text)
    if not finding:
        return None, raw_data, body_text
    col = ydwe_modules.collect(a, finding['entries'], log=log)
    from doctor.mpq import xm_porta
    if xm_porta.apply_modules(col, finding['entries']):
        WARNINGS.extend(xm_porta.ENGINE_NOTES)
    if not col['lua_modules']:
        finding['modules'] = []
        msg = ('the map calls the YDWE Lua engine (%s) but its Lua modules are not in the archive, so there is nothing '
               'to port' % ', '.join(finding['entries'][:6]))
        try:
            from doctor.mpq import kk_jrp1
            jrp = kk_jrp1.probe_scan(a)
        except Exception:
            jrp = None
        if jrp:
            msg = ('the map\'s files are wrapped by the platform\'s resource protection (JRP1): %d files, '
                   'AES-256-GCM with a key that comes from the platform session and is not in the map. The map\'s Lua '
                   'game is not readable either (it sits in a separate encrypted container of its Lua engine, the '
                   'EHTA block), and neither key is in this copy; run Fix map on the original map from the platform '
                   '(its CAME container carries both keys: Fix map opens them), not on a copy an older Fix map made' %
                   jrp['file_set'])
        if finding['all_lua']:
            raise Aborts(msg)
        WARNINGS.append(msg + '; the rest of the map (its JASS) runs')
        return None, raw_data, body_text
    largest_dll = max([len(d) for _b, d in col['dll']] or [0])
    lua_bytes = sum(len(m.get('data_bytes') or b'') for m in col['lua_modules'].values())
    if finding['all_lua'] and largest_dll >= (1 << 20) and lua_bytes < (256 << 10):
        raise Aborts('the game of this map is native code in a DLL the map ships (%.1f MB), loaded by its Lua (%s): '
                     'Reforged cannot load a DLL, so the ported map would start and nothing would happen'
                     % (largest_dll / 1048576.0, ', '.join(sorted(col['lua_modules'])[:3])))
    body_text, added = ydwe_port.declare_natives(body_text, col['lua_modules'], log)
    col['originals'] = ydwe_modules.originals(a, body_text, col)
    if col['originals']:
        log('   %d file(s) of the original the script hashes by name (its tamper check): %s'
            % (len(col['originals']), ', '.join(sorted(col['originals'])[:6])))
    new_raw = os.path.join(scripts_dir, 'war3map.j')
    if added or os.path.normcase(os.path.abspath(raw_data)) != os.path.normcase(os.path.abspath(new_raw)):
        _writes(new_raw, body_text.encode('latin-1'))
        raw_data = new_raw
    log('2b. the YDWE Lua engine: entries %s; %d Lua module(s) found, %d without a name; the map is ported as a Lua '
        'map' % (', '.join(finding['entries'][:6]), len(col['lua_modules']), len(col['unnamed'])))
    if col['unnamed']:
        WARNINGS.append('%d Lua block(s) of the map could not be named (no debug name, no name the Lua cites): if a '
                        'module loads one of them by a name built at run time, that part does not run'
                        % len(col['unnamed']))
    return {'finding': finding, 'collect': col, 'natives': added}, raw_data, body_text


def own_scripts(extract, name_list=('blizzard.j',)):
    out = []
    for d in os.listdir(extract) if os.path.isdir(extract) else ():
        folder = os.path.join(extract, d)
        if d.lower() != 'scripts' or not os.path.isdir(folder):
            continue
        for f in os.listdir(folder):
            if f.lower() in name_list:
                out.append(open(os.path.join(folder, f), 'rb').read().decode('latin-1'))
    return out


def ujapi_route(extract, raw_data, body_text, scripts_dir, log):
    from doctor.port import ujapi
    new_text, info = ujapi.prepare(body_text, extras=own_scripts(extract))
    if not info:
        return None, raw_data, body_text
    new_raw = os.path.join(scripts_dir, 'war3map.j')
    _writes(new_raw, new_text.encode('latin-1'))
    log(
        '2c. UjAPI map (the Unryze JASS API %s): %d native(s) declared for the layer, %d constant(s) and %d type(s) '
        'mapped to Reforged'
        % (info['version_num'], len(info['natives']), len(info['w3p_constants']), len(info['types']))
    )
    WARNINGS.extend(ujapi.warnings(info, new_text))
    return info, new_raw, new_text


def wenhao_route(raw_data, body_text, scripts_dir, log):
    from doctor.port import wenhao_japi
    new_text, info = wenhao_japi.prepare(body_text)
    if not info:
        return None, raw_data, body_text
    new_raw = os.path.join(scripts_dir, 'war3map.j')
    _writes(new_raw, new_text.encode('latin-1'))
    log('2e. the japi of the YDWE engine DLL through wrappers in the script (hashtable %s): %d wrapper(s) given to the '
        'layer, %d kept (no layer body with that signature); %d damage-event call(s) and %d function-address call(s) '
        'of the AI natives rewritten' % (info['hashtable'], len(info['natives']), len(info['kept']),
                                         info['gold'] + info['teleport'], info['sethero']))
    if info['kept']:
        WARNINGS.append(
            '%d japi function(s) of the map call the YDWE engine DLL, which Reforged does not load, and the '
            'port layer has no body for them: they answer 0 (%s)' % (len(info['kept']), ', '.join(info['kept'][:8]))
        )
    return info, new_raw, new_text


def route_text_table(original, extract, raw_data, body_text, scripts_dir, log):
    from doctor.port import text_table
    try:
        new_text, info = text_table.prepare(body_text, original)
    except text_table.TableError as e:
        raise Aborts(
            'the map reads its texts from a table the platform DLL fills, and it could not be read back: %s' % e
        )
    if not info:
        return None, raw_data, body_text
    new_raw = os.path.join(scripts_dir, 'war3map.j')
    _writes(new_raw, new_text.encode('latin-1'))
    from doctor.mpq import mpqread
    file_ = mpqread.Archive(original)
    info['dlls'] = [n for n in text_table.DLLS if file_.find(n) and (file_.read(n) or b'')[:2] == b'MZ']
    log(
        '2d. the script had no texts: %d text(s) and %d number(s) the platform DLL filled in at startup put back into the '
        'script (from the hidden Lua table, MPQ blocks %s)' % (info['str_swaps'], info['int_swaps'], info['chunks'])
    )
    return info, new_raw, new_text


def mend_lua_modules(lua, log):
    f = lua.get('mend')
    if not f:
        return
    from doctor.port import ydwe_port
    mods = lua['collect']['lua_modules']
    by_key = dict((ydwe_port.hash_key(n), n) for n, m in mods.items() if m.get('forma') != 'bytecode')
    texts = dict((k, mods[n]['data_bytes'].decode('utf-8', 'surrogateescape')) for k, n in by_key.items())
    new_ones = f(texts) or {}
    for k, t in sorted(new_ones.items()):
        if k not in by_key:
            raise Aborts('the recipe changed a Lua module the map does not have: %s' % k)
        mods[by_key[k]]['data_bytes'] = t.encode('utf-8', 'surrogateescape')
    log('5b. the recipe changed %d Lua module(s)' % len(new_ones))


def build_lua_route(r, lua, original, extract, log, details):
    from doctor.port import ydwe_port
    from doctor.port import slk_tables
    final = open(os.path.join(r.OUT, 'war3map.j'), 'rb').read().decode('utf-8', 'surrogateescape')
    slk_lua = ''
    try:
        _mode_of, u, ab, it = slk_tables.build_auto_tables(extract, units_w3u=extract, every_level=True)
        if _mode_of == 'slk':
            only_these = slk_tables.ability_ids(extract)
            if only_these:
                outside = [k for k in ab if k not in only_these and 'name' not in ab[k]]
                for k in outside:
                    del ab[k]
                if outside:
                    log('   jass.slk: %d effect/buff section(s) left out of slk.ability' % len(outside))
        file_path = os.path.join(r.OUT, 'slk_data.lua')
        _muted(slk_tables.write_lua, file_path, u, ab, it)
        slk_lua = open(file_path, 'rb').read().decode('utf-8', 'surrogateescape')
    except Exception as e:
        WARNINGS.append('the object data tables of jass.slk could not be built (%s: %s): the Lua reads empty tables'
                        % (type(e).__name__, e))
    lado = os.path.join(r.OUT, 'layer_stubs.json')
    stubs = json.load(open(lado, encoding='utf-8')) if os.path.isfile(lado) else []
    mend_lua_modules(lua, log)
    body_text, info = ydwe_port.build_lua(
        final,
        lua['collect'],
        slk_lua,
        log=log,
        extract=extract,
        scale_factors=lua.get('scale_factors'),
        translation=lua.get('translation'),
        stubs=stubs,
        options=lua.get('engine'),
        multi_screen=lua.get('multi_screen'),
    )
    if info['translation_errors']:
        WARNINGS.append('%d Lua module(s) could not be translated from bytecode: %s'
                        % (len(info['translation_errors']), '; '.join(info['translation_errors'][:4])))
    if not ydwe_port.has_lua():
        WARNINGS.append(
            'the Lua script of the port was not checked (no Lua 5.3 here: pip install lupa), and Lua modules '
            'with Chinese identifiers stay as they are, which Reforged does not load'
        )
    err = ydwe_port.verify(body_text)
    if err:
        _writes(os.path.join(r.OUT, '_war3map_falha.lua'), body_text.encode('utf-8', 'surrogateescape'))
        raise Aborts('the Lua script of the port %s' % err)
    lua_p = os.path.join(r.OUT, 'war3map.lua')
    _writes(lua_p, body_text.encode('utf-8', 'surrogateescape'))
    w3i = mpqread.Archive(original).read('war3map.w3i')
    if not w3i:
        raise Aborts('the map has no war3map.w3i to switch the script language to Lua')
    w3i_p = os.path.join(r.OUT, 'war3map.w3i')
    _writes(w3i_p, ydwe_port.w3i_lua(w3i))
    details['lua'] = {'lua_modules': info['lua_modules'], 'functions': info['functions'], 'bytes': info['bytes'],
                      'unnamed': len(lua['collect']['unnamed']), 'declared_natives': len(lua['natives']),
                      'hash_entries': lua['finding']['entries']}
    log('5b. war3map.lua: %d JASS function(s), %d Lua module(s), %.1f MB; checked (compiles, the main chunk loads)'
        % (info['functions'], info['lua_modules'], info['bytes'] / 1048576.0))
    output = [('war3map.lua', lua_p), ('war3map.w3i', w3i_p)]
    textures, frame_model_names = [], []
    try:
        generated = ydwe_port.generated_files(lua_p, log=log, extract=extract, textures=textures,
                                              frame_model_names=frame_model_names)
    except Exception as e:
        generated = {}
        WARNINGS.append('the frame definitions the map writes at run time could not be collected (%s: %s): its custom '
                        'interface may not show' % (type(e).__name__, e))
    map_only = body_text
    for d in (('simulator', 'rt_core.lua'), ('ydwe', 'bignum.lua'), ('ydwe', 'motor.lua')):
        map_only = map_only.replace(ydwe_port._read(ydwe_port._route_data(*d)), '')
    if lua.get('multi_screen'):
        map_only = map_only.replace(
            ydwe_port.attach_multi_screen(
                ydwe_port._read(ydwe_port._route_data('ydwe', 'motor.lua')), lua['multi_screen'], lua.get('translation')
            ),
            '',
        )
    literais = [
        re.sub(r'\\\\+', r'\\', c)
        for c in re.findall(r'''(?:\[\[|["'])([^'"\[\]\r\n%]{3,200}?\.(?:blp|tga|dds))(?:\]\]|["'])''', map_only, re.I)
        if '\\' in c or '/' in c
    ]
    textures = list(textures) + sorted(set(literais) - set(textures))
    missing_ones = (
        ydwe_port.missing_textures(textures, extract, generated, log=log, map_path=mpqread.Archive(original))
        if textures
        else []
    )
    if missing_ones:
        generated[ydwe_port.TRANSPARENT] = ydwe_port.transparent_tga()
        body_text += ydwe_port.missing_table(missing_ones)
        _writes(lua_p, body_text.encode('utf-8', 'surrogateescape'))
        log('   %d texture path(s) the map puts on its frames exist neither in the map nor in the game: drawn '
            'transparent (%s)' % (len(missing_ones), ', '.join(missing_ones[:8])))
        details['lua']['missing_textures'] = missing_ones
    if 'FrameSetModel2' in body_text:
        try:
            from doctor.port import model_carriers
            models = list(frame_model_names) + model_carriers.lua_unit_models(
                [
                    m['data_bytes'].decode('utf-8', 'surrogateescape')
                    for m in lua.get('collect', {}).get('lua_modules', {}).values()
                    if m.get('forma') != 'bytecode' and m.get('data_bytes')
                ]
            )
            cited = set(re.findall(r'''['"]([A-Z][A-Za-z0-9]{3})['"]''', body_text))
            models += [x for x in model_carriers.hero_unit_models(os.path.join(extract, 'Units'), cited)
                       if x not in models]
            map_file = mpqread.Archive(original)
            try:
                from doctor.data import casc_wc3
                game = casc_wc3.CascWC3()
            except Exception:
                game = None

            def ler(file_path):
                d = map_file.read(file_path)
                if d is None and game is not None:
                    try:
                        d = game.read_wc3(file_path)
                    except Exception:
                        d = None
                return d
            copies, segment = ydwe_port.interface_copies(models, ler, log=log)
            if copies:
                generated.update(copies)
                body_text += segment
                _writes(lua_p, body_text.encode('utf-8', 'surrogateescape'))
                details['lua']['frame_models'] = len(copies)
        except Exception as e:
            WARNINGS.append('the models of the model frames could not be turned to face the screen (%s: %s): they show '
                            'seen from above' % (type(e).__name__, e))
    try:
        from doctor.models import reforged_texture
        cited_names_2 = list(textures) + re.findall(r'''[\['"]([^'"\[\]\r\n]{3,200}?\.tga)''', body_text, re.I)
        cited_names_2 = [re.sub(r'\\\\+', r'\\', c) for c in cited_names_2]
        generated.update(reforged_texture.map_own(cited_names_2, mpqread.Archive(original).read, log=log))
    except Exception as e:
        WARNINGS.append(
            'the large RLE textures could not be checked (%s: %s): one may show white' % (type(e).__name__, e)
        )
    if generated:
        folder = os.path.join(r.OUT, 'generated')
        os.makedirs(folder, exist_ok=True)
        in_use = set()
        for fname, data_bytes in sorted(generated.items()):
            f = re.sub(r'[:*?"<>|\x00-\x1f]', '_', fname.replace('\\', '__').replace('/', '__'))
            if f in ('', '.', '..'):
                f = '_' + f
            p = os.path.join(folder, f)
            k = 1
            while p.lower() in in_use:
                k += 1
                p = os.path.join(folder, '%d_%s' % (k, f))
            in_use.add(p.lower())
            if os.path.dirname(os.path.abspath(p)) != os.path.abspath(folder):
                raise Aborts('a file the map writes at run time has a name that leaves its folder: %r' % fname)
            _writes(p, data_bytes)
            output.append((fname, p))
        log('   %d file(s) the map writes at run time (frame definitions) or the port derives put in the map: %s'
            % (len(generated), ', '.join(sorted(generated))))
        details['lua']['generated'] = sorted(generated)
    return output


def names_and_extraction(map_path, extract, log):
    from doctor.fix import unprotect
    from doctor.port import new_port
    a = mpqread.Archive(map_path)
    with job_progress.stage('name_list', 'Recovering file names'):
        name_list = set(unprotect.map_names(a))
    for n in list(new.ALWAYS_NAMES) + list(new_port.KNOWN_NAMES):
        if a.find(n):
            name_list.add(n)
    done, unreadable_items = [], []
    order = sorted(name_list, key=str.lower)
    for k, n in enumerate(order):
        job_progress.avanca(k + 1, len(order))
        try:
            d = a.read(n)
            if d is None:
                raise ValueError('no data')
            _write_extracted(_destination(extract, n), d)
        except Exception as e:
            unreadable_items.append('%s (%s)' % (n, str(e)[:60]))
            continue
        done.append(n)
    if unreadable_items:
        WARNINGS.append('%d file(s) of the map could not be extracted (a block that does not read, a name the file '
                        'system refuses): %s' % (len(unreadable_items), '; '.join(unreadable_items[:5])))
    log(
        '1. names and extraction: %d files%s'
        % (len(done), '' if not unreadable_items else ', %d not extracted' % len(unreadable_items))
    )
    return a, done


def map_script(a, extract, scripts_dir, log):
    ext_j = os.path.join(extract, 'war3map.j')
    if not os.path.isfile(ext_j) and os.path.isfile(os.path.join(extract, 'scripts', 'war3map.j')):
        ext_j = os.path.join(extract, 'scripts', 'war3map.j')
    if not os.path.isfile(ext_j):
        if os.path.isfile(os.path.join(extract, 'war3map.lua')):
            raise Aborts('the map is Lua (war3map.lua): the KK/M16 port is for JASS maps')
        raise Aborts('the map has no war3map.j')
    raw_bytes = open(ext_j, 'rb').read()
    j2b = b'"war3map.bin"' in raw_bytes and b'do_script' in raw_bytes
    kkmap = os.path.join(extract, 'kkmap.jc')
    if not os.path.isfile(kkmap) and os.path.isfile(kkmap + '1'):
        kkmap += '1'
    kkwe = not j2b and len(raw_bytes) < 4096 and (b'KKWE' in raw_bytes or os.path.isfile(kkmap))
    if not j2b and not kkwe:
        from doctor.fix import editor_version
        if editor_version.uncompiled_custom_script(raw_bytes):
            from doctor.triggers import editor_render
            body_text, info = editor_render.compile_custom_script(raw_bytes.decode('utf-8', 'surrogateescape'))
            if body_text is None:
                raise Aborts('war3map.j was saved by the World Editor without JassHelper compiling its custom script, '
                             'and the port cannot compile it: %s. Open the map in the editor that saved it and save it '
                             'again with JassHelper on' % info)
            raw_data = os.path.join(scripts_dir, 'war3map.j')
            _writes(raw_data, body_text.encode('utf-8', 'surrogateescape'))
            WARNINGS.append(
                'war3map.j was saved by the World Editor without JassHelper compiling its custom script (the '
                'game cannot load a script like that): the port compiled it as JassHelper does'
            )
            log('2. script: the custom script JassHelper did not compile, compiled')
            return raw_data, 'jass'
        return ext_j, 'jass'
    from doctor.script import kkwe as _kkwe
    from doctor.script import kkwe_decompile
    from doctor.triggers import triggerdata
    common, blizzard = triggerdata.game_script('common.j'), triggerdata.game_script('blizzard.j')
    if not common or not blizzard:
        raise Aborts('the map script is compiled bytecode and the game scripts (common.j, Blizzard.j) could not be '
                     'read: Warcraft III has to be installed to decompile it')
    if j2b:
        from doctor.script import j2b as _j2b
        data_bytes = a.read('war3map.bin')
        if not data_bytes:
            raise Aborts('the war3map.j loads war3map.bin, which is missing')
        try:
            from doctor.script import j2b_calls as _j2b_calls
            bc = _j2b.bytecode(data_bytes, reference=_j2b_calls.reference_texts(common, blizzard, raw_bytes))
        except _j2b.J2bError as e:
            raise Aborts('war3map.bin: %s' % e)
        map_own = raw_bytes.decode('utf-8', 'surrogateescape')
        forma = 'j2b'
    else:
        if not os.path.isfile(kkmap):
            raise Aborts('the war3map.j is the KKWE stub and kkmap.jc is missing')
        bc = _kkwe.load_data(kkmap)
        loader, hook = _kkwe.is_loader(bc)
        if loader:
            raise Aborts('the map is ENCRYPTED by the KK platform: kkmap.jc is only the loader (Preloader(%r)); the '
                         'real map is outside the MPQ and cannot be ported' % hook)
        map_own = ''
        forma = 'kkwe'
    try:
        (body_text, details), _output = _muted(
            kkwe_decompile.recover, bc, common, blizzard, None, map_own, no_clash=True
        )
    except kkwe_decompile.DecompileError as e:
        raise Aborts('the compiled script did not come back to JASS: %s' % e)
    grafts = details.get('grafts_of') or []
    if grafts:
        WARNINGS.append(
            '%d function(s) of the compiled script were made by another compiler and pasted in later (%s): '
            'they came back to JASS checked statement by statement, not instruction by instruction. Check '
            'what they do: on one map they were chat commands that give gold' % (len(grafts), ', '.join(grafts[:6]))
        )
    constant_calls = details.get('constant_calls') or {}
    if constant_calls:
        WARNINGS.append(
            '%d call(s) in %d function(s) had been replaced by constants inside the compiled script (%s): the '
            'map evaluates their arguments and uses a fixed value instead of calling. They came back to JASS '
            'as that constant, checked statement by statement'
            % (sum(constant_calls.values()), len(constant_calls), ', '.join(sorted(constant_calls)[:6]))
        )
    compared = details.get('constant_comparisons') or {}
    if compared:
        WARNINGS.append('%d comparison(s) in %d function(s) had been replaced by a constant inside the compiled script '
                        '(%s): they came back to JASS as that constant, checked statement by statement'
                        % (sum(compared.values()), len(compared), ', '.join(sorted(compared)[:6])))
    removed = details.get('removed_conditions') or {}
    if removed:
        WARNINGS.append('%d if(s) in %d function(s) had their condition removed from the compiled script (%s): their '
                        'block always runs. They came back to JASS that way, checked statement by statement'
                        % (sum(removed.values()), len(removed), ', '.join(sorted(removed)[:6])))
    from doctor.fix import editor_prep
    body_text, _real_ones = editor_prep.real_literal_return(body_text)
    raw_data = os.path.join(scripts_dir, 'war3map.j')
    _writes(raw_data, body_text.encode('utf-8', 'surrogateescape'))
    log(
        '2. script: %s bytecode back to JASS (%d functions, proved by recompiling)'
        % (forma, details.get('functions', 0))
    )
    return raw_data, forma


def diagnostico(body_text, extract):
    ref = new.REF
    ref_common = new.natives_of(open(os.path.join(ref, 'common.j'), encoding='utf-8', errors='replace').read())
    ai_ref = new.natives_of(open(os.path.join(ref, 'common.ai'), encoding='utf-8', errors='replace').read())
    map_own = new.natives_of(body_text)
    platform = sorted(n for n in map_own if n not in ref_common and n not in ai_ref)
    layer = new.layer_functions()
    jn_funcs = set(new.RX_FUNCTION.findall(open(os.path.join(HERE, 'compat', 'kk_jn.j'), encoding='utf-8').read()))
    units = os.path.join(extract, 'Units')
    slk = new.slk_mode(units)
    from doctor.port import field_table
    from doctor.port import slk_dynamic
    map_fields, sitios, _f = field_table.script_fields(body_text)
    fields_list = sorted('%s.%s' % (t, c) for t, cs in map_fields.items() for c in cs)
    dynamic_map, embrulhos = slk_dynamic.dynamic_fields(body_text)
    for tab, cs in sorted(dynamic_map.items()):
        fields_list += sorted('%s.%s' % (tab, c) for c in cs if '%s.%s' % (tab, c) not in fields_list)
    return {
        'engine_outside': sorted(n for n in map_own if n in ai_ref and n not in ref_common),
        'platform': platform,
        'implemented_count': [n for n in platform if n in layer],
        'jn': sorted(n for n in platform if n in jn_funcs),
        'slk': slk,
        'fields': fields_list + [c for c in new.LAYER_FIELDS if c.lower() not in set(x.lower() for x in fields_list)],
        'exec_sites': sum(sitios.values()),
        'slk_wrappers': embrulhos,
    }


RX_SHOP_QUERY = re.compile(r'HasMallItem\s*\(')
RX_SHOP_KEY = re.compile(r'''\s*["']([^"'\\\r\n]{1,40})["']\s*\)''')
RX_PUNISHMENT = re.compile(r'set_cheater|\bEndGame\s*\(|CustomDefeat|RemovePlayer\s*\(|作弊|外挂|[Cc]heat')


def _close_paren(s, j):
    max_depth, quote_char = 1, None
    while j < len(s):
        c = s[j]
        if quote_char:
            if c == '\\':
                j += 1
            elif c == quote_char:
                quote_char = None
        elif c in '"\'':
            quote_char = c
        elif c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
            if not max_depth:
                return j + 1
        j += 1
    return len(s)


def shop_questions(ln):
    for m in RX_SHOP_QUERY.finditer(ln):
        j = m.end()
        while j < len(ln):
            c = ln[j]
            if c in '"\'),':
                break
            j = _close_paren(ln, j + 1) if c == '(' else j + 1
        if j < len(ln) and ln[j] == ',':
            k = RX_SHOP_KEY.match(ln, j + 1)
            if k:
                yield k.group(1), m.start(), k.end()


RX_SHOP_NEGATED = re.compile(r'^\s*\)*\s*(?:!=\s*true|==\s*false|~=\s*true)\b')
RX_SHOP_NOT = re.compile(r'\bnot\s*\(*\s*[\w.:]*$')
RX_MARK = re.compile(r'^\s*(?:call\s+(?:Save\w+|DzAPI_Map_Store\w+|DzAPI_Map_SaveServerValue)\s*\(|set\s+\w+)')
RX_MARK_OUT = re.compile(r'\bYDLOC\b|\bydl_\w+|\bydul_\w+|\bbj_\w+')
_PLAYER_EXPR = ('GetHandleId', 'LoadPlayerHandle', 'ConvertedPlayer', 'Player', 'GetOwningPlayer')


def _shape(ln):
    s = ln.strip()
    for fname in _PLAYER_EXPR:
        i = 0
        while True:
            m = re.compile(r'\b%s\s*\(' % fname).search(s, i)
            if not m:
                break
            s = s[:m.start()] + fname + '(*)' + s[_close_paren(s, m.end()):]
            i = m.start() + len(fname) + 3
    s = re.sub(r'\b(?:GetEnumPlayer|GetTriggerPlayer|GetLocalPlayer)\s*\(\s*\)', 'P', s)
    return re.sub(r'\s*([(),=*+\-\[\]<>!~/])\s*', r'\1', re.sub(r'\s+', ' ', s))


def _indent_of(ln):
    return len(ln.expandtabs(4)) - len(ln.expandtabs(4).lstrip())


def shop_baits(texts, line_list=4):
    out = set()
    for t in texts:
        if not t or 'HasMallItem' not in t:
            continue
        ls = t.split('\n')
        marks = None
        for i, line in enumerate(ls):
            for hash_key, a, b in shop_questions(line):
                if RX_SHOP_NEGATED.match(line[b:]) or RX_SHOP_NOT.search(line[:a]):
                    continue
                d = _indent_of(line)
                window = ls[i + 1:i + 1 + line_list]
                if window and window[0].strip() and _indent_of(window[0]) > d:
                    branch = []
                    for x in window:
                        if x.strip() and _indent_of(x) <= d:
                            break
                        branch.append(x)
                    window = branch
                if RX_PUNISHMENT.search('\n'.join([line] + window)):
                    out.add(hash_key)
                    continue
                if marks is None:
                    marks = _punishment_marks(ls)
                if not marks:
                    continue
                for x in ls[i + 1:i + 13]:
                    if x.strip() and _indent_of(x) <= d:
                        break
                    if RX_MARK.match(x) and _shape(x) in marks:
                        out.add(hash_key)
                        break
    return sorted(out)


def _punishment_marks(ls, acquire_range=6):
    out = set()
    starts = list(itertools.accumulate((len(line) + 1 for line in ls), initial=0))
    near = sorted(set(bisect.bisect_right(starts, m.start()) - 1 for m in RX_PUNISHMENT.finditer('\n'.join(ls))))
    for j in near:
        line = ls[j]
        s = line.strip()
        if not s or s.startswith(('//', '--')) or not RX_PUNISHMENT.search(line):
            continue
        d = _indent_of(line)
        for step_size in (-1, 1):
            k = j + step_size
            while 0 <= k < len(ls) and abs(k - j) <= acquire_range:
                x = ls[k]
                if x.strip() and _indent_of(x) != d:
                    break
                if RX_MARK.match(x) and not RX_PUNISHMENT.search(x):
                    f = _shape(x)
                    if not RX_MARK_OUT.search(f):
                        out.add(f)
                k += step_size
    return out


def map_part(
    root,
    compat,
    extract,
    raw_data,
    body_text,
    diag,
    heading,
    log,
    memory_hacks=None,
    lua_modules=None,
    wide_screen=False,
    parameters=None,
):
    for p in new.inclusion_points():
        _writes(os.path.join(compat, 'kk_%s.j' % p), b'')
    value_list = {'NOME': heading, 'DATA': time.strftime('%d/%m/%Y'),
                  'N_SEQ': len(re.findall(r'\b(?:DzSetEffectAnimation|EXSetEffectAnimation)\s*\(', body_text)),
                  'N_ANIM': len(re.findall(r'\bSetUnitAnimationByIndex\s*\(', body_text))}
    new.save(os.path.join(compat, 'out_seqs.j'), new.model('out_seqs.j', value_list))
    new.save(os.path.join(compat, 'out_anim_names.j'), new.model('out_anim_names.j', value_list))
    blz = False
    own = dict((f.lower(), os.path.join(extract, d, f)) for d in os.listdir(extract)
               if d.lower() == 'scripts' and os.path.isdir(os.path.join(extract, d))
               for f in os.listdir(os.path.join(extract, d)))
    from doctor.port import blizzard_map
    if 'blizzard.j' in own:
        without_127 = not os.path.isfile(blizzard_map.VANILLA)
        base = os.path.join(new.REF, 'blizzard.j') if without_127 else None
        blz_part, blz_info = blizzard_map.extract_parts(own['blizzard.j'], raw_data, vanilla=base)
        failures = [] if without_127 else blizzard_map.failures_of(blz_info)
        if failures:
            WARNINGS.append(
                "the map's own Scripts\\Blizzard.j changes functions of the game, and Reforged uses its own: "
                + ' | '.join(failures)[:400]
            )
        if blz_part and memory_hacks:
            from doctor.port import lbkkapi
            from doctor.port import memory_hacks as _memhacks
            blz_part, info_mem = _memhacks.applies(blz_part, lbkkapi.read_reference(), equivalents=True,
                                                   neutralize=(memory_hacks == 'neutralize'), suffix='_b')
            memory_warnings(info_mem)
        if blz_part:
            from doctor.fix import editor_prep
            blz_part, _n = editor_prep.real_literal_return(blz_part)
            new.save(os.path.join(compat, 'out_blizzard_mapa.j'), blz_part)
            blz = True
    engine_lines = [
        m.group(0).strip() for m in new.RX_NATIVE.finditer(body_text) if m.group(1) in diag['engine_outside']
    ]
    new.save(os.path.join(compat, 'part_0_map_natives.j'),
             '// the engine natives the map declares\n' + ''.join(line + '\n' for line in engine_lines))
    from doctor.port import channel_table
    _v, output = _muted(channel_table.gera, extract, os.path.join(compat, 'out_profile_slots.j'), 'auto')
    if (_v.code if isinstance(_v, SystemExit) else _v):
        raise Aborts('the save channel table: %s' % re.sub(r'\s*\n\s*', ' | ', output.strip()[-300:]))
    base_save = re.sub(r'[^A-Za-z0-9]', '', heading) or 'Map'
    pre = base_save[:2].lower()
    jpeg_seed = hashlib.sha256(('devo-port|' + base_save).encode('utf-8')).hexdigest()
    pair = {
        'KK_SAVE_RAIZ': base_save + '\\\\',
        'KK_SAVE_SEGREDO': '%s|%s.blob.v1|%s|opaque-profile|port' % (base_save, pre, jpeg_seed[:24]),
        'KK_SAVE_ENV': jpeg_seed[24:32],
        'KK_SAVE_CH_BLOB': pre + '.blob.v1', 'KK_SAVE_CH_ENV': pre + '.env.v1', 'KK_SAVE_CH_IV': pre + '.iv.v1',
        'KK_SAVE_CH_LEN': pre + '.len.v1', 'KK_SAVE_CH_N': pre + '.n.v1', 'KK_SAVE_CH_SIG': pre + '.sig.v1',
        'KK_SAVE_CH_GEN': pre + '.gen.v1',
        'KK_CAR_LIGADO': 'false',
        'KK_UI_ANCORA': 'true',
        'KK_UI_MSG': 'true',
        'KK_Z_4': 'true',
        'KK_EST_14': new.reads_state_14(body_text),
        'KK_UI_ALFA': new.ui_alpha(body_text),
        'KK_SYNC_VAZIO': new.empty_sync(body_text),
    }
    if pair['KK_EST_14'] == 'true':
        pair['KK_EST_14_PRIM'] = new.primary_bonus(extract)
    from doctor.port import model_carriers
    units_folder = next((os.path.join(extract, d) for d in os.listdir(extract) if d.lower() == 'units'
                         and os.path.isdir(os.path.join(extract, d))), None)
    no_carrier = (
        model_carriers.effect_carrier_check(units_folder, body_text, extract) if units_folder else 'no Units folder'
    )
    no_carrier = (no_carrier
                  if diag.get('slk') else 'the map keeps its objects in war3map.w3u (no SLK tables)')
    pair['KK_CAR_LIGADO'] = 'false' if no_carrier else 'true'
    if no_carrier:
        log('4. effects turned around Z stay on the game (Reforged does not turn many models): %s' % no_carrier)
    else:
        log('4. effects turned around Z are drawn on a carrier unit (%s), which Reforged turns'
            % model_carriers.EFFECT_CARRIER)
    pair['KK_Z_8'] = 'false'
    from doctor.port import desync
    try:
        if desync.terrain_spans(extract) > 131072:
            pair['KK_Z_8'] = 'true'
    except (OSError, ValueError, desync.struct.error):
        pass
    lua_texts = [m['data_bytes'].decode('utf-8', 'surrogateescape') for m in (lua_modules or {}).values()
                 if m.get('forma') != 'bytecode' and m.get('data_bytes')]
    text_u = _utf8(body_text)
    pair['KK_UI_TEXTO'] = 'true' if writes_ideographs('\n'.join([text_u] + lua_texts), extract) else 'false'
    pair['KK_UI_PAINEL'] = 'true'
    decoys = shop_baits([text_u] + lua_texts)
    pair['KK_LOJA_ISCAS'] = 'true' if decoys else 'false'
    if decoys:
        pair['KK_LOJA_ISCAS_LISTA'] = ('|' + '|'.join(decoys) + '|')[:1000]
        log('4. the shop keys the map asks only to catch a cheat client (answered "not owned"): %s' % ', '.join(decoys))
    pair['KK_RELOGIO'] = 'true'
    pair['KK_UI_SISTEMA'] = 'true'
    pair['KK_UI_CICLO'] = 'true'
    pair['KK_UI_MOUSE_POS'] = new.ui_mouse_pos(body_text)
    pair['KK_UI_LARGA'] = new.wide_ui(body_text)
    if wide_screen:
        pair['KK_UI_LARGA'] = 'true'
    if pair['KK_UI_LARGA'] == 'true':
        pair['KK_UI_MOUSE_POS'] = 'true'
    pair['KK_UI_BORDAS'] = new.ui_borders(body_text)
    pair['KK_UI_RETRATO'] = new.ui_portrait(body_text)
    pair['KK_UI_MINI'] = new.ui_mini(body_text)
    pair['KK_UI_PAI'] = new.ui_parent(body_text)
    pair['KK_UI_NOMES'] = new.ui_names(body_text)
    pair['KK_UI_NOMES_CTX'] = new.ui_names_ctx(body_text)
    pair.update(new.ui_hud(body_text))
    from doctor.mpq import xm_porta
    pair.update(xm_porta.ui_flags())
    pair.update(new.ui_requests(body_text, with_lua=bool(lua_modules) or xm_porta.ACTIVE, wide=pair.get('KK_UI_LARGA')))
    atk = new.covered_attack(extract)
    pair['KK_CMD_ATAQUE'] = 'true' if atk else 'false'
    if atk:
        pair['KK_CMD_ATAQUE_LISTA'] = atk[:1000].rsplit(',', 1)[0] if len(atk) > 1000 else atk
    pair['KK_EST_VIDA_GRANDE'] = new.big_life(extract)
    pair['KK_DZ_REAL'] = 'true'
    pair['KK_SRV_BACKEND'] = 'true'
    pair['KK_SRV_RANK'] = 'true'
    pair['KK_SRV_CONTA'] = 'true'
    pair.update(new.hero_xp(extract, body_text))
    key_codes = new.queried_keys(body_text)
    pair['KK_TECLAS'] = 'true' if key_codes else 'false'
    if key_codes:
        pair['KK_TECLAS_LISTA'] = key_codes
    pair['KK_EX_CD'] = new.ex_cooldown_gate(body_text)
    buttons = new.fdf_buttons(extract, body_text)
    pair['KK_UI_BOTOES'] = 'true' if buttons else 'false'
    if buttons:
        pair.update((k, new._jass_text(v)) for k, v in new.buttons_in_chunks(buttons).items())
    checkboxes = new.fdf_checkboxes(extract, body_text)
    pair['KK_UI_CAIXA'] = 'true' if checkboxes else 'false'
    pair['KK_UI_CAIXA_NOMES'] = 'true' if checkboxes and pair.get('KK_UI_NOMES') == 'true' else 'false'
    if checkboxes:
        pair.update((k, new._jass_text(v)) for k, v in
                    new.buttons_in_chunks(checkboxes, chunks=4, hash_key='KK_UI_CAIXA_%d').items())
    hotkeys = new.fdf_hotkeys(extract, body_text)
    pair['KK_UI_ATALHOS'] = 'true' if hotkeys else 'false'
    if hotkeys:
        pair['KK_UI_ATALHOS_LISTA'] = new._jass_text(hotkeys)
    if diag['jn']:
        found_key = channel_table.jn_ability(extract)
        if not found_key:
            raise Aborts('M16 save: no ability A??? with Tip and Ubertip to carry the save channel')
        ability_id, _fields = found_key
        saved = new.return_literal(body_text, ('JNObjectCharacterSave', 'JNObjectUserSave'))
        diario = new.return_literal(body_text, ('JNDailyCheckToday',))
        pair.update({
            'KK_JN_PASTA': base_save + '\\\\',
            'KK_JN_HABILIDADE': "'%s'" % ability_id,
            'KK_JN_SALVO': saved if saved is not None else '|cff00ff00Save OK|r',
            'KK_JN_DIARIO': diario if diario is not None else 'Checked',
            'KK_JN_DIARIO_LIVRE': new.free_daily(body_text, diario),
            'KK_JN_USE': new.jnuse_gate(body_text), 'KK_JN_CONEXAO': "'BNET'", 'KK_JN_HOST': 'false',
            'KK_JN_INIT_ZERO': new.jninit_gate(body_text),
            'KK_JN_PLUGIN': 'true' if new.jnplugin_gate(body_text) is not None else 'false',
            'KK_JN_INIT2': 'true' if re.search(r'\bnative\s+JNObjectUserInit2\b', body_text) else 'false',
            'KK_JN_REGEX': new.jnregex_gate(body_text),
            'KK_JN_CARTAO': new.card_gate(body_text),
            'KK_JN_QUADRO': new.frame_gate(body_text),
            'KK_JN_INFO': new.info_bar_gate(body_text),
            'KK_JN_SAVECODE': new.savecode_gate(body_text),
        })
        pair.update(new.clock_gate(body_text))
        pair.update(new.mix_gate(body_text))
        pair.update(dict((k, v) for k, v in new.JN_PARAMETERS.items() if not k.startswith('_')))
        pair['KK_SYNC_RITMO'] = new.sync_burst(body_text)[0]
        if new.jnplugin_gate(body_text) is not None:
            pair['KK_JN_PLUGIN_VER'] = str(new.jnplugin_gate(body_text))
        new.save(os.path.join(compat, 'kk_sv_prepara_tde.j'), '    call KKJN_init()\n')
    if parameters:
        pair.update((k, str(v)) for k, v in parameters.items())
        log(
            '4. the recipe sets the layer parameter(s): %s'
            % ', '.join('%s=%s' % kv for kv in sorted(parameters.items()))
        )
    new.save(os.path.join(root, 'port', 'kk_parametros.json'), json.dumps(pair, ensure_ascii=False, indent=1) + '\n')
    log('4. the map part of the layer: %d natives of the engine, save folder %r%s'
        % (len(engine_lines), pair['KK_SAVE_RAIZ'], ' (M16 route)' if diag['jn'] else ''))
    return blz, pair


RX_MODEL_SWAP = re.compile(r'\bDzSetUnitModel\s*\(')


def w3u_model_carriers(r, extract, data_bytes, raw_data, added_models=()):
    from doctor.port import model_carriers
    from doctor.port import w3u_carrier
    info = {'model_carriers': [], 'without_model': []}
    body_text = open(raw_data, 'rb').read().decode('utf-8', 'surrogateescape')
    if not (RX_MODEL_SWAP.search(body_text) or added_models):
        return info
    tgt = os.path.join(data_bytes, 'war3map.w3u')
    source = tgt if os.path.isfile(tgt) else os.path.join(extract, 'war3map.w3u')
    if os.path.isfile(tgt) and model_carriers.w3u_carriers(tgt):
        os.remove(tgt)
        source = os.path.join(extract, 'war3map.w3u')
    if not os.path.isfile(source):
        return info
    if RX_MODEL_SWAP.search(body_text):
        new_w3u, ids = w3u_carrier.applies(open(source, 'rb').read())
        if ids:
            _writes(tgt, new_w3u)
            w3u_carrier.copy_mdx(data_bytes)
            source = tgt
            info['without_model'] = list(ids)
    mc = model_carriers.add_w3u(data_bytes, source, body_text, extract=extract, extra_models=added_models)
    info['model_carriers'] = list(mc['carriers'])
    if info['model_carriers'] or info['without_model']:
        r.W3U_CARRIERS = tgt
    return info


def recipe(root, raw_data, diag, blz, no_dot_name_list, heading, added_models=(), carrier=False):
    extract = os.path.join(root, 'port', 'extract')
    out = os.path.join(root, 'port', 'out', 'kk')
    data_bytes = os.path.join(out, 'data_bytes')
    r = Recipe(ROOT=root, CRU=raw_data, EXTRACT=extract, COMPAT=os.path.join(root, 'port', 'kk', 'compat'), OUT=out,
               DATA=data_bytes, TABLE_SOURCE=data_bytes if diag['slk'] else extract, DESYNC_EXT=extract,
               TR_DIR=os.path.join(root, 'port', 'tools', 'tr'), GENERATOR='porta.py (%s)' % heading,
               NO_DOT=no_dot_name_list, LEVEL_FIELDS=diag['fields'],
               PARTS=new.layer_parts(bool(diag['jn']), blz, bool(diag.get('ujapi'))),
               EXPECTED=dict(new.EMPTY_EXPECTED),
               UI_FIXED=True, UI_TOLERANT=True, CLASS1_TOLERANT=True, SAVE_WIRING=not diag['jn'],
               MAIN_LOCALS=True,
               BJ_AVISO=True,
               LAYER_GLOBALS_ON_TOP=blz,
               SLK_BY_NAME='EXExecuteScript' in diag['platform'] and 'EXExecuteScript' not in diag['implemented_count'])
    if os.path.normcase(raw_data) != os.path.normcase(os.path.join(extract, 'war3map.j')):
        r.NATIVES_SOURCE = raw_data
    from doctor.port import classic_data
    regras = tuple((file_, entry, obj_kind, dict((c, None) for c in locks))
                   for file_, entry, obj_kind, locks in
                   classic_data.regras_padrao(extract, os.path.join(root, 'port', 'out', 'extract_en')))

    def _classic_rules():
        if not regras:
            return [], {}
        return classic_data.applies(regras, root, data_bytes, expected_count=None, write_out=True)

    if diag['slk']:
        from doctor.port import slk_data

        def _pixel_data():
            f, info = _slk_data()
            WARNINGS.extend(info.get('warnings') or [])
            fc, ic = _classic_rules()
            if fc:
                f = list(f) + list(fc)
            if ic and ic.get('regras'):
                info['classic_rules'] = ic
                medidas = dict(info.get('medidas') or {})
                medidas.update(ic.get('medidas') or {})
                info['medidas'] = medidas
            return f, info

        def _slk_data():
            return slk_data.applies(
                extract,
                data_bytes,
                raw_data,
                os.path.join(r.COMPAT, 'kk_morph_chaos.j'),
                tr_dir=r.TR_DIR,
                expected_count={'slk': None, 'fake_b': None, 'models': None, 'chaos': None},
                no_dot=no_dot_name_list,
                tolerant_mode=True,
                added_models=added_models,
                carrier=carrier,
            )

        def _custom_report_data(info):
            slk_data.report_data(info)
            if info.get('classic_rules'):
                classic_data.report_data(info['classic_rules'])

        r.data_report = _custom_report_data
    else:
        def _pixel_data():
            f, info = classic_data.applies(regras, root, data_bytes, expected_count=None, write_out=True)
            if not f:
                try:
                    r.W3U_INFO = w3u_model_carriers(r, extract, data_bytes, raw_data, added_models)
                except Exception as e:
                    r.W3U_INFO = None
                    WARNINGS.append('the unit types that carry the models the script sets at run time (DzSetUnitModel) '
                                    'could not be added to war3map.w3u (%s: %s): those units keep their own model'
                                    % (type(e).__name__, e))
            return f, info
        r.data_report = classic_data.report_data
    r.data_bytes = _pixel_data
    return r


BLOCK_REFUSED = {
    'KK_UI_HOVER_SONDA': "the mouse-over of the buttons the map draws itself stays on interface events, as before (the "
    "cursor may flicker over them): the port layer's hover probe was left off, because code of this "
    "map that can run destroys an interface frame or sets a tooltip on one",
}


def turn_off_refused(r):
    from doctor.port import layer
    from doctor.port import inject
    rejected = [b for b in sorted(layer.BLOCK_VETO) if any(v.startswith(b) for v in inject.REFUSED_BLOCKS)]
    if not rejected:
        return []
    file_ = os.path.join(r.ROOT, 'port', 'kk_parametros.json')
    with open(file_, encoding='utf-8') as f:
        pair = json.load(f)
    done = [b for b in rejected if pair.get(b) == 'true']
    if done:
        for b in done:
            pair[b] = 'false'
        new.save(file_, json.dumps(pair, ensure_ascii=False, indent=1) + '\n')
    return done


def run_chain(r):
    from doctor.port import chain
    from doctor.port import inject
    for goes_back in (1, 2):
        inject.REFUSED_BLOCKS = []
        try:
            v, output = _muted(chain.assemble, r, [])
        except Exception as e:
            with open(os.path.join(r.ROOT, 'port', 'out', 'cadeia.log'), 'w', encoding='utf-8', errors='replace') as f:
                f.write(getattr(e, 'quiet_output', '') + '\n%s: %s\n' % (type(e).__name__, e))
            raise
        disabled_triggers = turn_off_refused(r) if goes_back == 1 and isinstance(v, SystemExit) else []
        if not disabled_triggers:
            break
        with open(
            os.path.join(r.ROOT, 'port', 'out', 'cadeia_recusada.log'), 'w', encoding='utf-8', errors='replace'
        ) as f:
            f.write(output)
        for b in disabled_triggers:
            WARNINGS.append(BLOCK_REFUSED.get(b, 'an optional block of the port layer was left off: %s' % b))
    with open(os.path.join(r.ROOT, 'port', 'out', 'cadeia.log'), 'w', encoding='utf-8', errors='replace') as f:
        f.write(output)
    g = re.search(r'G1 (PASS|FAIL) \| G2 (PASS|FAIL)', output)
    abort_match = re.search(r'ABORT at ([^\n]*)\n((?:  [^\n]*\n)*)', output)
    g1 = g.group(1) == 'PASS' if g else False
    g2 = g.group(2) == 'PASS' if g else False
    ok = g1 and g2 and not isinstance(v, SystemExit)
    if abort_match:
        raise Aborts(
            'the script chain stopped at %s: %s' % (abort_match.group(1).strip(), abort_match.group(2).strip()[:400])
        )
    if isinstance(v, SystemExit) and not g:
        code_part = v.code
        raise Aborts(
            'the script chain stopped: %s'
            % (
                code_part
                if isinstance(code_part, str) and code_part.strip()
                else 'exit %s: %s' % (code_part, re.sub(r'\s*\n\s*', ' | ', output.strip()[-300:]))
            )
        )
    return ok, g1, g2, output


PJASS_RUNTIME_ONLY = ('is uninitialized', 'String literals over 1023 chars')
RX_PJASS_LINE = re.compile(r'(?m)^(?:.*?[\\/\s])?(?:war3map|blizzard)\.j:\d+(?: \(de \d+\))?: (.+)$')
RX_PJASS_TOTAL = re.compile(r'Parse failed: (\d+) errors? total')


def pjass_errors(chain_log):
    seen, data_set = [], set()
    for m in RX_PJASS_LINE.finditer(chain_log):
        x = m.group(1).strip()
        if x not in data_set:
            data_set.add(x)
            seen.append(x)
    return seen


def only_execution_errors(chain_log):
    line_list = [m.group(1).strip() for m in RX_PJASS_LINE.finditer(chain_log)]
    total = sum(int(x) for x in RX_PJASS_TOTAL.findall(chain_log))
    return bool(line_list) and total == len(line_list) and 'IGNORED by the pragma' not in chain_log and \
        all(any(x in e for x in PJASS_RUNTIME_ONLY) for e in line_list)


SCRIPTS_FOLDER_FILES = ('Scripts\\war3map.j', 'Scripts\\Blizzard.j', 'Scripts\\common.j', 'Scripts\\common.ai')


def scripts_folder_files(original, name_list=()):
    a = mpqread.Archive(original)
    out, seen = [], set()
    for n in list(name_list) + list(SCRIPTS_FOLDER_FILES):
        n = n.replace('/', '\\')
        if n.lower().startswith('scripts\\') and n.lower() not in seen and a.find(n):
            seen.add(n.lower())
            out.append(n)
    return sorted(out, key=str.lower)


OBJECTS = ('war3map.w3u', 'war3map.w3t', 'war3map.w3b', 'war3map.w3d', 'war3map.w3a', 'war3map.w3h', 'war3map.w3q',
           'war3mapskin.w3u', 'war3mapskin.w3t', 'war3mapskin.w3b', 'war3mapskin.w3d', 'war3mapskin.w3a',
           'war3mapskin.w3h', 'war3mapskin.w3q')


def object_models_without_dot(original, item_entries, listing, log):
    from doctor.port import map_path
    from doctor.port import name_without_dot
    if not listing:
        return item_entries
    a = mpqread.Archive(original)
    by = dict((n.lower(), k) for k, (n, _v) in enumerate(item_entries))
    total = 0
    item_entries = list(item_entries)
    for fname in OBJECTS:
        k = by.get(fname)
        try:
            d = map_path.content(item_entries[k][1]) if k is not None else (a.read(fname) if a.find(fname) else None)
        except Exception:
            d = None
        if not d:
            continue
        try:
            new, tally = name_without_dot.swap_objects(d, fname, listing)
        except Exception as e:
            WARNINGS.append(
                'the model paths with dots in %s were not changed (the file does not read: %s)' % (fname, e)
            )
            continue
        n = sum(tally.values())
        if not n or new == d:
            continue
        total += n
        real = item_entries[k][0] if k is not None else fname
        if k is not None:
            item_entries[k] = (real, new)
        else:
            item_entries.append((real, new))
    if total:
        log('6. object data: %d model path(s) with dots in the name now ask for the copy Reforged loads' % total)
    return item_entries


def build_w3x(original, output, r, to_remove, no_dot_list, log, name_list=(), script=None):
    from doctor.port import map_path
    from doctor.port import name_without_dot
    item_entries = list(script) if script else [('war3map.j', os.path.join(r.OUT, 'war3map.j'))]
    by_name = {}
    for folder in (os.path.join(r.OUT, 'arte'), r.DATA):
        if os.path.isdir(folder):
            for base, _d, fs in os.walk(folder):
                for f in sorted(fs):
                    p = os.path.join(base, f)
                    n = os.path.relpath(p, folder).replace(os.sep, '\\')
                    if n.lower() not in ('war3map.j', 'war3map.w3i', 'war3map_src.j', 'war3map.lua'):
                        by_name[n.lower()] = (n, p)
    item_entries.extend(by_name[k] for k in sorted(by_name))
    copies, gaps = name_without_dot.copies(mpqread.Archive(original), no_dot_list)
    from doctor.models import model_check as _mc
    _fixed_ones = []
    for _n, _d in copies:
        try:
            _new_doo, _v = _mc.retag_800_layout(_d)
        except Exception:
            _new_doo = None
        _fixed_ones.append((_n, _new_doo or _d))
    copies = _fixed_ones
    if gaps:
        WARNINGS.append('%d model(s) with dots in the name could not be copied under a name Reforged loads: %s'
                        % (len(gaps), '; '.join(gaps)[:300]))
    item_entries.extend(copies)
    item_entries = object_models_without_dot(original, item_entries, no_dot_list, log)
    _rem = {n.replace('/', '\\').lstrip('\\').lower() for n in (to_remove or ())}
    if _rem:
        item_entries = [(n, v) for n, v in item_entries if n.replace('/', '\\').lstrip('\\').lower() not in _rem]
    entra = [
        (n, v) for n, v, status_kind, _t in map_path.classify_items(item_entries, original) if status_kind != 'equal'
    ]
    part = os.path.splitext(output)[0] + '.part' + os.path.splitext(output)[1]
    if os.path.exists(part):
        os.remove(part)
    try:
        try:
            with job_progress.stage('attach'):
                v, _s = _muted(map_path.attach, original, part, entra, to_delete=to_remove, log=lambda s: None)
            with job_progress.stage('verify'):
                failures = ['the appender stopped: %s' % v] if isinstance(v, SystemExit) else \
                    map_path.verify(part, entra, missing_ones=to_remove)
        except Exception as e:
            failures = ['the appender stopped: %s: %s' % (type(e).__name__, e)]
        if failures:
            if os.path.exists(part):
                os.remove(part)
            a = mpqread.Archive(original)
            data_bytes = dict((n, map_path.content(v)) for n, v in entra)
            replacements = dict((n, d) for n, d in data_bytes.items() if a.find(n))
            new_ones = dict((n, d) for n, d in data_bytes.items() if not a.find(n))
            with job_progress.stage('rebuild'):
                details, _s = _muted(
                    map_path.rebuild,
                    original,
                    part,
                    list(name_list) + list(data_bytes),
                    replacements=replacements,
                    new_ones=new_ones,
                    to_remove=to_remove,
                    hash_factor=2,
                    log=lambda s: None,
                )
            if isinstance(details, SystemExit) or details.get('error_list'):
                raise Aborts('the ported map does not read back: %s' % '; '.join(
                    (failures + (details.get('error_list') or []) if isinstance(details, dict) else failures)[:5]))
            log('6. the archive was rewritten (the original could not take the new files in place: %s)' % failures[0])
        sz, slack = map_path.cap(part)
        os.replace(part, output)
        log('6. the map: %d file(s) replaced or added, %.1f MiB' % (len(entra), sz / 1048576.0))
    except BaseException:
        if os.path.exists(part):
            try:
                os.remove(part)
            except OSError:
                pass
        raise
    return sz, slack, [n for n, _v in entra]


def lobby_opened(original, r, script, log):
    from doctor.fix import gfx_modes
    item_entries = list(script) if script else [('war3map.j', os.path.join(r.OUT, 'war3map.j'))]
    file_path = next((v for n, v in item_entries if n.lower() == 'war3map.w3i'), None)
    data_bytes = open(file_path, 'rb').read() if file_path else mpqread.Archive(original).read('war3map.w3i')
    new = gfx_modes.lobby_unlock(data_bytes) if data_bytes else None
    if not new:
        return script, None
    if file_path is None:
        file_path = os.path.join(r.OUT, 'war3map.w3i')
        item_entries.append(('war3map.w3i', file_path))
    _writes(file_path, new)
    before = gfx_modes.lobby_lock(data_bytes)
    log('6. the map info let only %s graphics into the lobby: opened to every graphics mode'
        % gfx_modes.lobby_modes(before))
    return item_entries, before


def apply_lobby_image(original, r, script, log):
    from doctor.fix import lobby_image
    from doctor.fix import unprotect
    try:
        a = mpqread.Archive(original)
    except Exception:
        return script, None
    mini_image = unprotect._read(a, lobby_image.MINIMAP)
    if not mini_image:
        return script, None
    raw, src = None, None
    for fname in (lobby_image.PREVIEW, 'war3mapPreview.tga'):
        data_bytes = unprotect._read(a, fname)
        if data_bytes:
            try:
                blp, size = lobby_image._blp_from_bytes(data_bytes, fname)
            except Exception:
                continue
            raw, src = blp, fname
            break
    if raw is None:
        return script, None
    item_entries = list(script) if script else [('war3map.j', os.path.join(r.OUT, 'war3map.j'))]
    script_path = next((v for n, v in item_entries if n.lower() == 'war3map.j'), None)
    if not script_path or not os.path.isfile(script_path):
        return script, None
    try:
        old = open(script_path, 'rb').read()
        body_text = old.decode('utf-8', 'surrogateescape')
        if lobby_image.RX_CALL.search(body_text):
            return script, None
        new = lobby_image._jass_edit(body_text).encode('utf-8', 'surrogateescape')
        _writes(script_path, new)
    except Exception as e:
        WARNINGS.append('the lobby/preview picture could not take the minimap call (%s: %s): the preview stays the '
                        'minimap' % (type(e).__name__, e))
        return script, None
    arte = os.path.join(r.OUT, 'arte')
    os.makedirs(arte, exist_ok=True)
    _writes(os.path.join(arte, lobby_image.INGAME), mini_image)
    _writes(os.path.join(arte, lobby_image.MINIMAP), raw)
    log('6. lobby preview image from the map\'s own %s (%dx%d): it is now %s, the minimap moved to %s and the '
        'script calls %s' % (src, size[0], size[1], lobby_image.MINIMAP, lobby_image.INGAME, lobby_image.NATIVE))
    return item_entries, {'source': src, 'size': list(size)}


def shrinks(output, sz, log, with_loss=False):
    from doctor.fix import shrink
    smaller = os.path.splitext(output)[0] + '.small' + os.path.splitext(output)[1]
    log('6. the map is above 512 MiB: making it smaller, losing nothing (this is slow)')
    try:
        r, _s = _muted(shrink.shrink, output, smaller, {'lossy': bool(with_loss)})
    except BaseException:
        if os.path.exists(smaller):
            os.remove(smaller)
        raise
    if isinstance(r, dict) and r.get('state') == 'done' and os.path.isfile(smaller):
        os.replace(smaller, output)
        sz = os.path.getsize(output)
        lo = r.get('lossy') or {}
        if lo.get('state') == 'done' and not lo.get('error'):
            WARNINGS.append('the map was above 512 MiB and was made smaller WITH LOSS: %d texture(s) at half size, %d '
                            'sound(s) mono at 22 kHz; %.1f MiB' % (lo.get('textures') or 0, lo.get('sounds') or 0,
                                                                sz / 1048576.0))
        else:
            WARNINGS.append('the map was above 512 MiB and was made smaller without loss: %.1f MiB' % (sz / 1048576.0))
    elif os.path.exists(smaller):
        os.remove(smaller)
    return sz, TETO - sz


RX_TRIG = re.compile(r'^Trig_(.+?)_?(?:Actions|Conditions|Func\d+\w*)$')


def stubs_and_dependents(r, decl_order):
    lado = os.path.join(r.OUT, 'layer_stubs.json')
    if os.path.isfile(lado):
        stubs = set(json.load(open(lado, encoding='utf-8')))
    else:
        layer_text = open(os.path.join(r.OUT, 'camada.j'), 'rb').read().decode('latin-1')
        i = layer_text.find('STUBS:')
        stubs = set(re.findall(r'(?m)^function\s+(\w+)\s+takes', layer_text[i:])) if i >= 0 else set()
    stubs &= set(decl_order)
    if not stubs:
        return []
    pre = open(os.path.join(r.OUT, 'war3map_pre_injecao.j'), 'rb').read().decode('latin-1')
    fs = dead_type.functions(pre)
    alive = dead_type.live_ones(pre, fs)
    rx = re.compile(r'\b(%s)\s*\(' % '|'.join(map(re.escape, sorted(stubs))))
    who = {}
    for f, a, b in fs:
        if f in alive:
            for n, k in collections.Counter(rx.findall(pre[a:b])).items():
                who.setdefault(n, {})[f] = k
    out = []
    for n in sorted(who):
        trigger_list = sorted(set(m.group(1).rstrip('_') for f in who[n] for m in [RX_TRIG.match(f)] if m))
        out.append(
            {'native': n, 'calls': sum(who[n].values()), 'functions': sorted(who[n]), 'trigger_list': trigger_list}
        )
    out.sort(key=lambda x: (-x['calls'], x['native']))
    return out


def speed_cap(r, extract, body_text, log):
    requested = new.speed_cap(body_text)
    if not requested:
        return None
    from doctor.port import int32_balance
    raw, origin = None, None
    for folder in (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract):
        p = int32_balance._find_ci(folder, ['war3mapMisc.txt']) if os.path.isdir(folder) else None
        if p and os.path.getsize(p):
            raw, origin = open(p, 'rb').read(), p
            break
    txt = raw.decode('utf-8', 'surrogateescape') if raw else ''
    before, sec = 522.0, None
    for ln in txt.split('\n'):
        s = ln.strip()
        m = re.match(r'^\[(.+)\]$', s)
        if m:
            sec = m.group(1).strip().lower()
        elif sec == 'misc' and s.split('=', 1)[0].strip() == 'MaxUnitSpeed' and '=' in s:
            try:
                before = float(s.split('=', 1)[1].strip())
            except ValueError:
                pass
    info = {'requested': requested, 'before': before, 'saved': requested > before}
    if info['saved']:
        dest = origin if origin and os.path.dirname(origin) == r.DATA else os.path.join(r.DATA, 'war3mapMisc.txt')
        _writes(dest, int32_balance._misc_text(txt, {'MaxUnitSpeed': requested}).encode('utf-8', 'surrogateescape'))
        log('5. the movement speed cap: MaxUnitSpeed %g -> %g (the map raised it through the memory of patch 1.28)'
            % (before, requested))
    return info


def level_cap(r, extract, log):
    from doctor.port import int32_balance
    from doctor.data import slk as _slk
    p = None
    for folder in (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract):
        p = int32_balance._find_ci(folder, ['Units', 'UnitBalance.slk']) if os.path.isdir(folder) else None
        if p:
            break
    if not p:
        return None
    _cols, line_list = _slk.parse_slk_bytes(open(p, 'rb').read())
    above_cap = {}
    for uid, row in line_list.items():
        if not uid or uid[0].isupper():
            continue
        try:
            level = int(float(row.get('level') or 0))
        except (ValueError, OverflowError):
            continue
        above_cap[uid] = level
    larger = max(above_cap.values()) if above_cap else 0
    txt, origin = _current_misc(r, extract)
    before = 20
    sec = None
    for ln in txt.split('\n'):
        s = ln.strip()
        m = re.match(r'^\[(.+)\]$', s)
        if m:
            sec = m.group(1).strip().lower()
        elif sec == 'misc' and s.split('=', 1)[0].strip() == 'MaxUnitLevel' and '=' in s:
            try:
                before = int(float(s.split('=', 1)[1].strip()))
            except ValueError:
                pass
    if larger <= before:
        return None
    info = {'larger': larger, 'before': before, 'saved': True,
            'units': sorted(u for u, n in above_cap.items() if n > before)}
    dest = origin if origin and os.path.dirname(origin) == r.DATA else os.path.join(r.DATA, 'war3mapMisc.txt')
    _writes(dest, int32_balance._misc_text(txt, {'MaxUnitLevel': larger}).encode('utf-8', 'surrogateescape'))
    log('5. the unit level cap: MaxUnitLevel %d -> %d (%d unit type(s) above it: %s)'
        % (before, larger, len(info['units']), ', '.join(info['units'][:8])))
    return info


def _current_misc(r, extract):
    from doctor.port import int32_balance
    for folder in (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract):
        p = int32_balance._find_ci(folder, ['war3mapMisc.txt']) if os.path.isdir(folder) else None
        if p and os.path.getsize(p):
            return open(p, 'rb').read().decode('utf-8', 'surrogateescape'), p
    return '', None


def close_toc(r, extract, log):
    out = []
    for base, _d, fs in os.walk(extract):
        for f in sorted(fs):
            if not f.lower().endswith('.toc'):
                continue
            p = os.path.join(base, f)
            data_bytes = open(p, 'rb').read()
            if not data_bytes.strip():
                continue
            if b'\r\n' in data_bytes:
                if data_bytes.endswith(b'\r\n'):
                    continue
                new_t = data_bytes.rstrip(b'\r\n') + b'\r\n'
            elif b'\n' in data_bytes:
                if data_bytes.endswith(b'\n\n'):
                    continue
                new_t = data_bytes.rstrip(b'\r\n') + b'\n\n'
            else:
                new_t = data_bytes + b'\r\n\r\n'
            rel_name = os.path.relpath(p, extract)
            _writes(os.path.join(r.DATA, rel_name), new_t)
            out.append(rel_name.replace(os.sep, '\\'))
    if out:
        log('5. the TOC file(s) end their last line the way Reforged needs (without it the last FDF is skipped): %s'
            % ', '.join(out))
    return out


FDF_TEXT = 'devos\\kk_texto.fdf'
TOC_TEXT = 'devos\\kk_texto.toc'
TEXT_FONT = 'Fonts\\\\blizzardglobal-v5_4.ttf'


RX_MAP_FONT = re.compile(r'\bDzFrameSetFont\s*\([^,()]+,\s*"((?:[^"\\\n]|\\.)+)"')


def map_font(body_text, extract):
    if not body_text or not extract or not os.path.isdir(extract):
        return None
    count = collections.Counter(m.group(1).replace('\\\\', '\\') for m in RX_MAP_FONT.finditer(body_text))
    if not count:
        return None
    existing_names = {}
    for base, _d, fs in os.walk(extract):
        for f in fs:
            details = os.path.relpath(os.path.join(base, f), extract).replace(os.sep, '\\')
            existing_names[details.lower()] = details
    for fname, _n in count.most_common():
        if fname.lower() in existing_names and fname.lower().endswith(('.ttf', '.otf', '.ttc')):
            return existing_names[fname.lower()]
    return None


RX_IDEOGRAPH = re.compile('[぀-ヿ㐀-䶿一-鿿豈-﫿]')


def writes_ideographs(body_text, extract=None):
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', body_text or ''):
        if RX_IDEOGRAPH.search(m.group(1)):
            return True
    if extract:
        p = os.path.join(extract, 'war3map.wts')
        if os.path.isfile(p):
            if RX_IDEOGRAPH.search(open(p, 'rb').read().decode('utf-8', 'replace')):
                return True
    return False


RX_HANGUL = re.compile('[ᄀ-ᇿ㄰-㆏가-힣]')


def writes_hangul(body_text, extract=None):
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', body_text or ''):
        if RX_HANGUL.search(m.group(1)):
            return True
    if extract:
        p = os.path.join(extract, 'war3map.wts')
        if os.path.isfile(p):
            if RX_HANGUL.search(open(p, 'rb').read().decode('utf-8', 'replace')):
                return True
    return False


def text_template(r, log, body_text='', extract=None):
    own_font = map_font(_utf8(body_text), extract)
    source = own_font.replace('\\', '\\\\') if own_font else TEXT_FONT
    _writes(os.path.join(r.DATA, *FDF_TEXT.split('\\')),
            ('Frame "TEXT" "DevoKKTexto" {\r\n    FrameFont "%s", 0.010, "",\r\n}\r\n' % source)
            .encode('utf-8', 'surrogateescape'))
    _writes(os.path.join(r.DATA, *TOC_TEXT.split('\\')), (FDF_TEXT + '\r\n\r\n').encode('ascii'))
    log('5. the TEXT frame template (%s), with the font %s' % (FDF_TEXT, own_font or "of the game that has the Chinese "
                                                                "and Korean characters"))
    return own_font or TEXT_FONT.replace('\\\\', '\\')


FONT_PROPERTIES = ('MasterFont', 'MasterFontBold', 'MessageFont', 'ChatFont', 'EscMenuTextFont', 'InfoPanelTextFont',
                   'TextTagFont')
GAME_LANGUAGES = (
    'csCZ',
    'deDE',
    'enUS',
    'esES',
    'esMX',
    'frFR',
    'itIT',
    'jaJP',
    'koKR',
    'plPL',
    'ptBR',
    'ruRU',
    'zhCN',
    'zhTW',
)


def skin_with_font(body_text, source):
    nl = '\r\n'
    keys = set(p.lower() for p in FONT_PROPERTIES)
    added_lines = ['%s=%s' % (p, source) for p in FONT_PROPERTIES]
    added_lines += ['%s:%s=%s' % (p, i, source) for i in GAME_LANGUAGES for p in FONT_PROPERTIES]
    line_list = body_text.splitlines() if body_text else []
    out, sec, placed_at = [], None, False
    for line in line_list:
        m = re.match(r'^\s*\[([^\]]+)\]', line)
        if m:
            sec = m.group(1).strip().lower()
            out.append(line)
            if sec == 'customskin':
                out.extend(added_lines)
                placed_at = True
            continue
        if sec == 'customskin' and line.split('=', 1)[0].split(':', 1)[0].strip().lower() in keys:
            continue
        out.append(line)
    if not placed_at:
        out += ['[CustomSkin]'] + added_lines
    return nl.join(out) + nl


def skin_font(body_text):
    sec = None
    for line in (body_text or '').splitlines():
        m = re.match(r'^\s*\[([^\]]+)\]', line)
        if m:
            sec = m.group(1).strip().lower()
        elif sec == 'customskin' and '=' in line and line.split('=', 1)[0].strip().lower() == 'masterfont':
            return line.split('=', 1)[1].strip() or None
    return None


def interface_font(r, extract, source, log):
    p = next((c for c in (os.path.join(r.DATA, 'war3mapSkin.txt'), extract and os.path.join(extract, 'war3mapSkin.txt'))
              if c and os.path.isfile(c)), None)
    original = open(p, 'rb').read().decode('utf-8', 'surrogateescape').lstrip('\ufeff') if p else ''
    own_font = skin_font(original)
    if own_font:
        log("5. the game interface fonts: the map's own (%s)" % own_font)
        return
    _writes(os.path.join(r.DATA, 'war3mapSkin.txt'),
            skin_with_font(original, source).encode('utf-8', 'surrogateescape'))
    log('5. the game interface fonts (war3mapSkin.txt) set to %s' % source)


HUD_NAMES = {'KK_UI_FORA': 'a game frame pushed off the screen is hidden',
             'KK_UI_COMANDO_ESCALA': 'the size of a command button became its scale',
             'KK_UI_MINI_TAMANHO': 'the two corners of the minimap became its size',
             'KK_UI_CAIXA': 'the check boxes read through the game memory keep their state'}
RX_RESOURCE_CAP = re.compile(
    r'\bPLAYER_STATE_RESOURCE_(?:GOLD|LUMBER)[ \t]*,[ \t]*EQUAL[ \t]*,[ \t]*1000000(?:\.0*)?[ \t]*\)'
)


def report_text(details):
    L = ['Port to Reforged 3.0 - report', '=' * 30, '',
         'Map: %s' % details['map_path'], 'Result: %s' % details['result'], '']
    if details.get('output'):
        L.append('Ported map: %s (%.1f MiB)' % (details['output'], details.get('bytes', 0) / 1048576.0))
    if details.get('err'):
        L += ['', 'The port stopped: %s' % details['err']]
    d = details.get('diagnostico')
    if d:
        L += ['', 'What the map is', '-' * 15,
              '- script: %s' % {'jass': 'JASS (war3map.j)', 'kkwe': 'KKWE bytecode (kkmap.jc) decompiled and proved',
                                'j2b': 'j2b bytecode (war3map.bin) decompiled and proved'}[details['forma']],
              '- platform: %s' % ('M16 (JN): the platform save is ported to a local save' if d['jn'] else
                                  'UjAPI (the Unryze JASS API %s): %d native(s), %d constant(s) and %d type(s) of it '
                                  'mapped to Reforged' % (d['ujapi']['version_num'], d['ujapi']['natives'],
                                                          d['ujapi']['w3p_constants'], len(d['ujapi']['types']))
                                  if d.get('ujapi') else
                                  'KK (DzAPI/japi)' if d['platform'] else 'none'),
              '- object data: %s' % ('SLK tables' if d['slk'] else 'w3u/w3t/w3a over the game data'),
              '- platform natives declared: %d; implemented by the port layer: %d'
              % (len(d['platform']), len(d['implemented_count'])),
              '- EXExecuteScript sites: %d' % d['exec_sites']]
        fp = details.get('made_for')
        if fp and fp.get('label'):
            L.append('- made for: %s (%s)' % (fp['label'], (fp.get('reasons') or ['-'])[0]))
    if 'g1' in details:
        L += ['', 'Compiler gates (pjass of Reforged 3.0)', '-' * 38,
              '- G1 (the layer with the map script): %s' % ('PASS' if details['g1'] else 'FAIL'),
              '- G2 (the final script with the game Blizzard.j): %s' % ('PASS' if details['g2'] else 'FAIL')]
    ar = details.get('arte')
    if ar:
        L += ['', 'Art from the packages', '-' * 21,
              '- %d file(s) imported (%.1f MB) from %s; %d asked for and found nowhere (the map, the game or the '
              'packages)' % (ar['imported'], ar['bytes'] / 1e6, ', '.join('%s: %d' % kv for kv in
                                                                           sorted(ar['by_pack'].items())) or '-',
                              ar['missing_items'])]
        mh = ar.get('mhec') or {}
        if mh.get('decoded_count'):
            L.append('- %d of them were StarWE/MemHack platform models (MHEC), decoded to MDX with the key '
                     'of the map plugin' % mh['decoded_count'])
        ig = ar.get('identical') or {}
        if any(ig.values()):
            L.append(
                '- byte-for-byte copies among them: %d of a file the map already has, %d of another imported file, '
                '%d of a file of the game (the column same_as of %s says which: those can go)'
                % (
                    ig.get('map_path', 0),
                    ig.get('is_pack', 0),
                    ig.get('game', 0),
                    os.path.basename(ar.get('manifest') or 'arte_manifesto.tsv'),
                )
            )
        mo = ar.get('built_names') or {}
        if mo.get('file_set') or mo.get('dynamic_map') or ar.get('portrait_paths'):
            L.append(
                '- %d of them are named by a file name the script builds (start and end written in it), %d are '
                'unit portraits (_portrait); %d name(s) the script builds from no written start: no package file '
                'can be chosen for them'
                % (mo.get('file_set', 0), ar.get('portrait_paths', 0), mo.get('dynamic_map', 0))
            )
        outside = [(t, x) for by in (ar.get('left_out') or {}).values() for t, x in by.items()]
        if outside or ar.get('no_list'):
            sum_expr = {}
            for t, x in outside:
                s = sum_expr.setdefault(t, [0, 0])
                s[0] += x[0]
                s[1] += x[1]
            L.append(
                '- left out of the map: %d file(s) of the packages (%.1f MB) that nothing of the map asks for (%s)%s'
                % (
                    sum(x[0] for x in sum_expr.values()),
                    sum(x[1] for x in sum_expr.values()) / 1e6,
                    ', '.join('%s %d' % (t, x[0]) for t, x in sorted(sum_expr.items(), key=lambda kv: -kv[1][1]))
                    or '-',
                    (
                        '; %s list no files, so only the files the map names were looked up there'
                        % ', '.join(ar['no_list'])
                    )
                    if ar.get('no_list')
                    else '',
                )
            )
        if ar.get('local_vars'):
            L.append(
                '- %d file(s) (%.1f MB) from a folder of loose files stay OUT of the map, as the map used them: '
                'they are in %s. Copy its war3mapImported folder into the game folder ("Warcraft III\\_retail_") '
                'and turn on "Allow Local Files" (see the README.txt there; every player needs the same files)'
                % (
                    ar['local_vars'],
                    ar.get('local_bytes', 0) / 1e6,
                    ar.get('local_folder') or 'the folder next to the ported map',
                )
            )
    sd = details.get('sd_models')
    if sd and sd.get('status') == 'done':
        rf = sd['references']
        L += ['', 'Classic look of the game effects', '-' * 32,
              '- %d model(s) of the game that Reforged shows in their HD variant (another effect, for many spells) '
              'copied in their classic (SD) version as war3mapImported\\KKSD\\... (%.1f MB); %d reference(s) '
              'rewritten to them: %d in the script, %d in the data, %d in the object files'
              % (len(sd['models']), sd['bytes'] / 1e6, sum(rf.values()), rf['script'], rf['data_bytes'], rf['objects'])]
        L += ['  %s -> %s' % (p, n) for p, n, _b in sd['models'][:12]]
        if len(sd['models']) > 12:
            L.append('  ... and %d more (the report of the port lists them all)' % (len(sd['models']) - 12))
    elif sd and sd.get('status') == 'nothing':
        L += ['', 'Classic look of the game effects', '-' * 32,
              '- no model of the game the map cites has a different HD variant: nothing to copy']
    ip = details.get('item_pick')
    if ip and ip.get('state') == 'done':
        types = set((k, i) for k, _s, i, _p in ip['items'])
        n_units = sum(1 for k, _i in types if k == 'unit')
        L += [
            '',
            'Items and units in Reforged graphics',
            '-' * 36,
            '- %d item type(s) and %d unit type(s) used as their model an effect or a doodad of the game whose Reforged '
            'graphics file has nothing a click can hit (no collision shape, no geoset box: only a drag box selected '
            'them there). Their model is now a copy of the classic file, which the click hits in both graphics:'
            % (len(types) - n_units, n_units),
        ]
        L += ['  %s -> %s' % (p, n) for p, n in sorted(ip['paths'].items())]
    li = details.get('object_id_list_fixes')
    if li:
        L += ['', 'Object ID lists', '-' * 15,
              '- %d list(s) of IDs in the object data had junk after an ID (Reforged may not read such an ID as the '
              'old game did). Each ID is now its 4 letters:' % len(li)]
        L += [
            '  %s %s %s: %s -> %s' % (file_, obj, field_id, before, after_diag)
            for file_, obj, field_id, _n, before, after_diag in li[:12]
        ]
        if len(li) > 12:
            L.append('  ... and %d more' % (len(li) - 12))
    uj = details.get('single_player_lock')
    if uj and uj.get('state') == 'done':
        L += ['', 'Single player', '-' * 13,
              '- the map ended the game (or defeated the player, or turned its save off) when played alone. Since '
              'Reforged 3.0 there is no LAN, so playing alone is the single player mode: each check now gives the '
              'answer of a multiplayer game (%d change(s)); with two or more players nothing changes:'
              % len(uj.get('changes') or [])]
        for c in (uj.get('changes') or [])[:12]:
            L.append('  %s, line %s: %s' % (c.get('function') or '(top level)', c.get('line'),
                                           ('%s -> %s' % (c.get('before'), c.get('after')))[:300]))
        if len(uj.get('changes') or []) > 12:
            L.append('  ... and %d more' % (len(uj['changes']) - 12))
    bj = details.get('bj_local')
    if bj:
        L += [
            '',
            'Multiplayer: code left as the map has it',
            '-' * 40,
            '- %d function(s) the map runs for one player only (an interface click, a key) call a game function that '
            'creates something (a trigger, a dialog) on that computer only. In multiplayer that desyncs the player, on '
            '1.28 too, so the port leaves it as the map has it. Often this is an anti-cheat that throws a cheater out: '
            'then it only runs for a cheater. Otherwise, avoid that feature in multiplayer: %s'
            % (len(bj), '; '.join('%s calls %s' % (f, c.split('>')[0].lstrip('+')) for f, c in bj)),
        ]
    th = details.get('thread_fix')
    if th and th.get('replacements'):
        L += [
            '',
            'Code that runs on one machine only',
            '-' * 34,
            '- %d function(s) the map runs for one player only (an interface click, a key) started a trigger from '
            'there, which makes the game drop players in multiplayer. Each now calls a copy of the trigger\'s function '
            'directly (%d copies); the synced code keeps the original.' % (th['replacements'], th['copies']),
        ]
    ops_oc = details.get('ops_chunks')
    if ops_oc and ops_oc.get('functions'):
        L += ['', 'Interface builders split across threads', '-' * 41,
              '- %d function(s) that assemble interface frames in one call did more work than the game lets one JASS '
              'thread run (the port layer calls cost more operations than the original natives); each was split into '
              'sequential chunks and its loops into one helper per iteration, so no chunk passes the limit: %s'
              % (len(ops_oc['functions']), ', '.join(f['fname'] for f in ops_oc['functions'][:12]))]
    action_match = details.get('art_copies')
    if isinstance(action_match, dict) and action_match.get('copies'):
        L += [
            '',
            'Art found under another path',
            '-' * 28,
            '- %d file(s) the map asks for and does not carry (a model, a texture, an icon: green or white squares in '
            'game) exist under another path, in the map or in the game installed on this PC. Each was copied into the '
            'ported map under the path the map asks:' % len(action_match['copies']),
        ]
        L += ['  %s <- %s' % (c, o[:120]) for c, o in action_match['copies'][:20]]
        if len(action_match['copies']) > 20:
            L.append('  ... and %d more' % (len(action_match['copies']) - 20))
        if action_match.get('missing_items'):
            L.append('- %d other path(s) the map asks for were found nowhere (an art pack of the platform the map came '
                     'from, given to the port, may have them)' % action_match['missing_items'])
    pw = details.get('w3u_model_carriers')
    if pw:
        L += ['', 'Unit models set at run time', '-' * 27,
              '- the map swaps unit models at run time (DzSetUnitModel), which Reforged cannot do: the port layer '
              'borrows the skin of a unit type that has the model. %d unit type(s) were added to war3map.w3u for the '
              'model(s) no type had%s' % (len(pw['model_carriers']), (': ' + ', '.join(
                  '%s (%s)' % (i, m) for i, m in pw['model_carriers'][:8])) if pw['model_carriers'] else '')]
        if pw['without_model']:
            L.append('- %d unit type(s) with an empty model (%s) now use an invisible model with an origin point, so '
                     'the model the script sets on them has where to hang'
                     % (len(pw['without_model']), ', '.join(pw['without_model'][:8])))
    hud = details.get('hud_1_28')
    if isinstance(hud, dict) and hud.get('block_list'):
        L += ['', 'Interface tricks of patch 1.28', '-' * 30,
              '- the map arranges the game interface the way patch 1.28 allowed, and Reforged does not repeat it. The '
              'port layer redoes each trick the map uses (only what happens in game can confirm the result):']
        for k in hud['block_list']:
            L.append(
                '  %s'
                % {
                    'KK_UI_FORA': 'a game frame (the portrait, a minimap button, the unit details%s) that the map pushes off '
                    'the screen with one point is hidden for real'
                    % (
                        '; the first hero button moved or pushed out moves or hides the hero bar'
                        if hud.get('hero')
                        else ''
                    ),
                    'KK_UI_COMANDO_ESCALA': 'the size the map gives a command button becomes its scale (in Reforged the '
                    'icon and the cooldown follow only the scale)',
                    'KK_UI_MINI_TAMANHO': 'the two corners the map gives the minimap become its size (Reforged obeys one '
                    'point and a size)',
                    'KK_UI_CAIXA': 'the check boxes the map reads and sets through the game memory (a window that acts on '
                    'the boxes the player checked, a "check all" button) now use the state the game '
                    'reports for each box',
                }[k]
            )
    if details.get('sync_pace'):
        L += ['', 'Multiplayer sync', '-' * 16,
              '- the map sends its save data to the other players in one burst (%s). The M16 platform paced those '
              'messages and Reforged sends them all in the same frame, which drops or desyncs players. The port layer '
              'sends them a few at a time, in the same order.' % ', '.join(details['sync_pace'])]
    if details.get('mix'):
        L += ['', 'Client plugin', '-' * 13,
              '- the map checks that a plugin of the M16 client (a .mix file) is loaded before it lets the player save '
              'or load. The port layer answers that it is, like every service of the platform.']
    tm = details.get('dead_type')
    if tm and tm.get('types'):
        L += ['', 'Removed (dead platform code)', '-' * 28,
              '- the type(s) %s, used only by code nothing calls: %d function(s), %d global(s), %d native(s)'
              % (', '.join(tm['types']), len(tm['functions']), len(tm['globals_block']), len(tm['natives']))]
    if tm and tm.get('declare_types'):
        L += [
            '',
            'Platform types declared by the port layer',
            '-' * 41,
            '- %s: the map uses it but does not declare it; its natives are stubs (in the stub list when the map calls them)'
            % ', '.join('%s (extends %s)' % kv for kv in sorted(tm['declare_types'].items())),
        ]
    lvl = details.get('level')
    if lvl and lvl.get('saved'):
        L += ['', 'Unit level cap', '-' * 14,
              '- %d unit type(s) have a level above the MaxUnitLevel of the gameplay constants (%d): MaxUnitLevel is '
              'now %d in war3mapMisc.txt (%s%s)' % (len(lvl.get('units') or []), lvl['before'], lvl['larger'],
                                                   ', '.join((lvl.get('units') or [])[:6]),
                                                   '' if len(lvl.get('units') or []) <= 6 else ', ...')]
    vel = details.get('speed')
    if vel:
        L += ['', 'Movement speed cap', '-' * 18,
              ('- the map raised it to %g at run time through the memory of patch 1.28, which Reforged does not allow: '
               'MaxUnitSpeed is now %g in the gameplay constants (war3mapMisc.txt; it was %g)'
               % (vel['requested'], vel['requested'], vel['before'])) if vel['saved'] else
              ('- the map raises it to %g at run time; the gameplay constants already have MaxUnitSpeed %g'
               % (vel['requested'], vel['before']))]
    if details.get('lobby_mode_bits'):
        from doctor.fix import gfx_modes
        L += ['', 'Graphics modes', '-' * 14,
              '- the map info let only %s graphics into the lobby ("the map author has restricted play"): every '
              'graphics mode can now create and join it' % gfx_modes.lobby_modes(details['lobby_mode_bits'])]
    if details.get('numbers'):
        from doctor.port import int32_balance
        L += [''] + int32_balance.report_lines(details['numbers'])
    if details.get('warnings'):
        L += ['', 'Warnings', '-' * 8] + ['- ' + a for a in details['warnings']]
    if details.get('checks'):
        L += ['', 'Script checks of the ported script (handle leaks, start-up, globals never set)', '-' * 30] + [
            '- ' + a for a in details['checks']
        ]
    st = details.get('stubs')
    if st is not None:
        L += ['', 'Natives left as STUBS that the map CALLS (%d)' % len(st), '-' * 44]
        if not st:
            L.append('- none: every platform native the map calls has a body in the port layer')
        for s in st:
            L.append('- %s: %d call(s) in %s%s' % (
                s['native'], s['calls'], ', '.join(s['functions'][:6]) + (' ...' if len(s['functions']) > 6 else ''),
                ('; trigger(s): ' + ', '.join(s['trigger_list'][:6])) if s['trigger_list'] else ''))
        if st:
            L.append('A stub compiles and returns the neutral value (0, false, "", null): implement the native, or '
                     'change what depends on it, if that part of the map matters.')
    if not details.get('output'):
        return '\n'.join(L) + '\n'
    L += ['', 'Check in game', '-' * 13,
          '- the save and the load (the platform save became a local save in CustomMapData); two players, to see that '
          'loading does not desync',
          '- the menus and panels the platform drew (shop, lobby, F-keys) and the map frames (DzFrame -> BlzFrame)',
          '- every feature listed under the stubs above']
    if details.get('deferred_main'):
        L += ['- the first seconds: if the game freezes right after it starts and then time runs too fast (or the '
              'character selection is skipped), port again with "Run the map\'s start on the loading screen" '
              '(--start-on-loading-screen)']
    if d and d.get('ujapi'):
        L += ['- the UjAPI parts: the frames, the damage and key events, and the objects Reforged has no type for '
              '(sprites, doodads, projectiles, handle lists) -- those natives are stubs and do nothing']
    return '\n'.join(L) + '\n'


RX_VERSION = re.compile(r'(?i)[\s_.-]+(?:v?\d[\w.]*|fix\w*|beta\w*|test\w*|event|ver\w*|final|kr\w*|cn|en|e\d\w*|'
                        r'\[[^\]]*\]|\([^)]*\))$')
RX_GLUED = re.compile(r'(?<![\s_.-][vV])(?<=[A-Za-z])\d+(?:\.\d+)+\w*$')


def port_checks(original, output, details):
    try:
        from doctor.fix import uabi_runtime
        u = uabi_runtime.scan(original)
        if u.get('risky'):
            WARNINGS.append('the unit types carry %d distinct abilities in their normal ability lists (uabi): players '
                            'report that about 2,000 drop games on Reforged; "Fix map" can move the lists to the script'
                            % u['distinct'])
    except Exception:
        pass
    try:
        from doctor.script import script_checks
        sc = script_checks.check(output)
        if sc.get('language') == 'jass' and not sc.get('error'):
            details['checks'] = sc['lines']
    except Exception:
        pass


def made_for(extract, body_text):
    try:
        from doctor.data import wc3_versions
        w3i = os.path.join(extract, 'war3map.w3i')
        data_bytes = open(w3i, 'rb').read() if os.path.isfile(w3i) else None
        return wc3_versions.detect_parts(data_bytes, body_text, 'jass')
    except Exception:
        return None


def name_warnings(info):
    if not info:
        return
    born_at = dict((n, (p, d)) for n, _e, p, d in info.get('born') or [])

    def label(n):
        p, d = born_at.get(n, (None, False))
        return '%s (Reforged has it since %s)' % (n, p) if p and d else n
    name_list = [n for n in info.get('functions') or [] if not n.endswith('(reserved by pjass)')]
    name_list += [n for n, _t, _r in info.get('renamed_list') or []]
    if name_list:
        WARNINGS.append(
            '%d name(s) of the map are also names of the newer game (a native, function or global Reforged '
            'created after the map was made): the map\'s own were renamed to kkm_<name> everywhere, '
            'ExecuteFunc("...") included: %s' % (len(name_list), ', '.join(label(n) for n in name_list[:12]))
        )
    if info.get('removed_ones'):
        WARNINGS.append('%d global(s) the map declares with the same name and type as a Reforged constant were removed '
                        '(the map now uses the Reforged value): %s'
                        % (len(info['removed_ones']), ', '.join('%s (map %s, Reforged %s)' % (n, v or '-', r or '-')
                                                                for n, _t, v, r in info['removed_ones'][:8])))


def memory_warnings(info):
    if not info:
        return
    bridge = info.get('bridge') or {}
    if bridge.get('retyped_vars') or bridge.get('i2h_returns') or bridge.get('agents') or bridge.get('kept_calls') or \
            bridge.get('agent_vars') or bridge.get('expressions'):
        pieces = []
        if bridge.get('retyped_vars'):
            pieces.append('%d variable(s), parameter(s) or return(s) that carried a handle disguised as another type '
                          'now have the real type (%s)' % (len(bridge['retyped_vars']), ', '.join(
                              '%s %s: %s -> %s' % x for x in bridge['retyped_vars'][:6])))
        if bridge.get('i2h_returns'):
            pieces.append('%d function(s) that returned a stored integer as a handle now return the type their callers '
                          'use (%s)' % (len(bridge['i2h_returns']), ', '.join('%s: %s' % x for x in
                                                                              bridge['i2h_returns'][:6])))
        if bridge.get('agents'):
            pieces.append('%d handle parameter(s) became agent so the handle table keeps the real handle for the '
                          'integer-to-handle casts (%s)' % (len(bridge['agents']), ', '.join(
                              '%s.%s' % x for x in bridge['agents'][:6])))
        if bridge.get('kept_calls'):
            pieces.append('%d handle value(s) passed to integer casts are kept in the handle table where they are '
                          'given (%s)' % (sum(n for _f, n in bridge['kept_calls']), ', '.join(
                              '%s: %d call(s)' % x for x in bridge['kept_calls'][:6])))
        if bridge.get('agent_vars'):
            pieces.append('%d handle variable(s) that hand back a narrower handle became agent (%s)' % (
                len(bridge['agent_vars']), ', '.join(bridge['agent_vars'][:6])))
        if bridge.get('expressions'):
            pieces.append('%d return(s) of another type go through the handle table (%s)' % (
                len(bridge['expressions']), ', '.join(sorted(set(n for n, _d, _p in bridge['expressions']))[:8])))
        WARNINGS.append('the return bug of patch 1.23 and older was adapted: ' + '; '.join(pieces))
    if info.get('no_use'):
        WARNINGS.append('%d typecast function(s) of the return bug have no use left after that and only compile now: %s'
                        % (len(info['no_use']), ', '.join(info['no_use'][:12])))
    mh = info.get('memhack') or {}
    if mh.get('translated'):
        WARNINGS.append(
            '%d function(s) of the MemHackAPI (the patch 1.24-1.28 memory hack) now use the Reforged natives '
            'by what they do (frames, special effects, unit and ability fields): %s'
            % (len(mh['translated']), ', '.join(mh['translated'][:16]))
        )
    mu = info.get('memui') or {}
    if mu.get('translated') or mu.get('readings'):
        WARNINGS.append(
            'the memory UI library of the M16 maps (MemUI) now works through the DzAPI of the port layer and '
            'the Reforged natives: %d function(s) (%s) and %d direct read(s) of the mouse/window address; the '
            'game console, the buff bar, the textures and the game message frames stay where the game puts '
            'them (check the custom interface in game)'
            % (len(mu.get('translated') or []), ', '.join((mu.get('translated') or [])[:12]), mu.get('readings') or 0)
        )
    if info['conversions']:
        WARNINGS.append(
            '%d typecast function(s) of the patch 1.2x memory hacks (the return bug) now use the Reforged '
            'equivalent: %s' % (len(info['conversions']), ', '.join(n for n, _p, _r in info['conversions'][:12]))
        )
    if info.get('approximate'):
        WARNINGS.append(
            '%d of them convert between real and integer: Reforged has no way to copy the bits as the return '
            'bug did, so they convert the VALUE (a real kept in an integer comes back without its fraction): %s'
            % (len(info['approximate']), ', '.join(info['approximate'][:12]))
        )
    if info['effects']:
        WARNINGS.append(
            '%d special effect function(s) the map wrote over the game memory now use the Reforged natives: %s'
            % (len(info['effects']), ', '.join(info['effects'][:12]))
        )
    lost_blocks = sorted(set(re.sub(r'^l__(\w+?)__MemoryBlock.*$', r'\1', n) for n in info['arrays']))
    neutral_expr = bridge.get('neutral_expr') or []
    if info['arrays'] or info['codes'] or info['neutrals'] or neutral_expr:
        WARNINGS.append(
            'the map reads and writes the memory of the patch 1.28 game (memory hacks), which Reforged does '
            'not have: %d memory address read(s), %d code reference(s) and %d typecast function(s) were '
            'neutralized, so what depended on that memory does not work%s; check those features in game'
            % (
                sum(info['arrays'].values()),
                len(info['codes']),
                len(info['neutrals']) + len(set(n for n, _d, _p in neutral_expr)),
                (' (' + ', '.join(lost_blocks[:10]) + ')')
                if lost_blocks
                else (' (' + ', '.join((info['neutrals'] + [n for n, _d, _p in neutral_expr])[:10]) + ')')
                if info['neutrals'] or neutral_expr
                else '',
            )
        )


def stable_title(fname):
    n = RX_GLUED.sub('', fname)
    while True:
        m = RX_VERSION.search(n)
        if not m or m.start() == 0:
            break
        n = RX_GLUED.sub('', n[:m.start()])
    without_version = re.sub(r'\s+', ' ', n.replace('_', ' ')).strip()
    n = re.sub(r'[^A-Za-z0-9 ]+', ' ', n.replace('_', ' ')).strip()
    n = re.sub(r'\s+', ' ', n) or re.sub(r'[^A-Za-z0-9]+', ' ', fname).strip()
    has_letter = bool(re.search(r'[A-Za-z]', n))
    if not has_letter or any(c.isalpha() and ord(c) > 127 for c in without_version):
        return (n if has_letter else 'Map') + hashlib.sha256(
            without_version.encode('utf-8', 'surrogateescape')
        ).hexdigest()[:8]
    return n


LOCAL_ART_README = '''These are the art files the ported map reads from the game folder, outside the map (the map is
too big to carry them: the game opens maps up to 512 MiB).

1. Copy what is in this folder (the war3mapImported folder) into the folder of the game, "Warcraft III\\_retail_".
2. Turn on "Allow Local Files": the DWORD value "Allow Local Files" = 1 in the registry key
   HKEY_CURRENT_USER\\Software\\Blizzard Entertainment\\Warcraft III (the .reg file of the map's art pack does this).

Every player of the map needs the same files.
'''


def clickable_items(r, extract, original, casc=None):
    from doctor.port import int32_balance
    from doctor.fix import item_pick
    folders = (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract)
    arte = os.path.join(r.OUT, 'arte')
    read_count = {}

    def read_data(fname):
        for folder in folders:
            p = int32_balance._find_ci(folder, fname.split('\\')) if folder and os.path.isdir(folder) else None
            if p:
                read_count[fname] = p
                with open(p, 'rb') as f:
                    return f.read()
        return None
    a = mpqread.Archive(original)

    def present(file_path):
        pieces = file_path.replace('/', '\\').lstrip('\\').split('\\')
        return a.find(file_path) is not None or any(int32_balance._find_ci(x, pieces) for x in (arte, r.DATA)
                                                    if os.path.isdir(x))
    details = item_pick.fix(read_data, present, casc)
    inside = os.path.normcase(os.path.abspath(r.DATA)) + os.sep
    for fname, data_bytes in details['files'].items():
        p = read_count.get(fname)
        _writes(
            p if p and os.path.normcase(os.path.abspath(p)).startswith(inside) else _destination(r.DATA, fname),
            data_bytes,
        )
    for fname, data_bytes in details['models'].items():
        _writes(_destination(arte, fname), data_bytes)
    return details


def object_id_lists(r, extract):
    from doctor.port import int32_balance
    from doctor.data import objects
    folders = (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract)
    replacements = []
    for ext in ('w3u', 'w3t', 'w3a', 'w3b', 'w3d', 'w3h', 'w3q'):
        fname = 'war3map.' + ext
        for folder in folders:
            p = int32_balance._find_ci(folder, [fname]) if folder and os.path.isdir(folder) else None
            if p:
                break
        if not p:
            continue
        with open(p, 'rb') as f:
            d = f.read()
        try:
            d2, tr = objects.fix_id_lists(d, ext in ('w3a', 'w3d', 'w3q'), fname=fname)
        except objects.ObjectError:
            continue
        if tr:
            inside = os.path.normcase(os.path.abspath(r.DATA)) + os.sep
            _writes(p if os.path.normcase(os.path.abspath(p)).startswith(inside) else _destination(r.DATA, fname), d2)
            replacements += [(fname,) + t for t in tr]
    return replacements


def doodads_30(r, original):
    from doctor.fix import doodads
    a = mpqread.Archive(original)
    game = doodads.game_ids()
    defined = game | doodads.defined_ids(a)
    valid_ids = doodads.drop_legacy(game | doodads.map_ids(a) | defined, defined)
    doo = a.read('war3map.doo')
    if not doo:
        return []
    new, done = doodads.rename_ids(doo, valid_ids)
    if not done:
        return []
    d = doodads.read_data(doo)
    placed = set(x['id'] for x in d.get('regs', ())) if d.get('on_close') else set()
    file_set = {}
    for fname in doodads.DOODAD_OBJECT_FILES:
        b = a.read(fname)
        if b:
            file_set[fname] = b
    pais, _feitos_p, _stayed = doodads.rename_parents(file_set, valid_ids, placed)
    _writes(_destination(r.DATA, 'war3map.doo'), new)
    for fname, data_bytes in pais.items():
        _writes(_destination(r.DATA, fname), data_bytes)
    return [(k.decode('latin-1') if isinstance(k, bytes) else k,
             n.decode('latin-1') if isinstance(n, bytes) else n, q) for k, n, q in done]


def doodads_invalidos_30(r, original):
    from doctor.fix import doodads
    a = mpqread.Archive(original)
    game = doodads.game_ids()
    if not game:
        return []
    defined = game | doodads.defined_ids(a)
    valid_ids = doodads.drop_legacy(game | doodads.map_ids(a) | defined, defined)
    if not valid_ids:
        return []
    p = _destination(r.DATA, 'war3map.doo')
    doo = a.read('war3map.doo')
    if os.path.isfile(p):
        doo = open(p, 'rb').read()
    if not doo:
        return []
    new, bad_ones = doodads.without_invalid_ids(doo, valid_ids)
    if not bad_ones:
        return []
    _writes(p, new)
    return [(k.decode('latin-1') if isinstance(k, bytes) else k, v) for k, v in bad_ones]


def loading_screen_models(a):
    from doctor.data import w3i
    try:
        raw = mpqread.Archive(a).read('war3map.w3i') if isinstance(a, str) else a.read('war3map.w3i')
    except Exception:
        return []
    if not raw:
        return []
    try:
        m = w3i.parse_or_tolerant(raw)
    except Exception:
        return []
    out = []
    for k in ('loading_model', 'prologue_model'):
        v = m.get(k)
        if isinstance(v, bytes):
            v = v.decode('utf-8', 'replace')
        if isinstance(v, str) and v.strip('\x00 '):
            out.append(v.replace('/', '\\').strip().lower())
    return out


def ui_game_files(a):
    from doctor.port import game_files
    keep = set(loading_screen_models(a))
    return [n for n in game_files.shadowed(a) if game_files.classe(n) == 'ui'
            and n.replace('/', '\\').lstrip('\\').lower() not in keep]


def _args_create_unit(body_text, opens):
    max_depth = 0
    args = []
    begin = opens + 1
    i = opens
    while i < len(body_text):
        c = body_text[i]
        if c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
            if max_depth == 0:
                args.append(body_text[begin:i])
                return args
        elif c == ',' and max_depth == 1:
            args.append(body_text[begin:i])
            begin = i + 1
        i += 1
    return args


def without_avul_uabi(r, extract):
    from doctor.port import int32_balance
    from doctor.data import objects
    try:
        body_text = open(r.CRU, 'rb').read().decode('latin-1')
    except OSError:
        return []
    body_text = body_text.replace('\r\n', '\n').replace('\r', '\n')
    ids = set()
    for body in re.findall(r'(?ms)^function\s+\w+.*?^endfunction', body_text):
        if "'Avul'" not in body and 'KK_tira_avul' not in body:
            continue
        if 'CreateUnit' not in body:
            continue
        removed_ones = set(re.findall(r"UnitRemoveAbility\s*\(\s*([A-Za-z_]\w*)\s*,\s*'Avul'\s*\)", body))
        removed_ones |= set(re.findall(r"KK_tira_avul\s*\(\s*([A-Za-z_]\w*)\s*\)", body))
        if not removed_ones:
            continue
        for m in re.finditer(r'(?m)^[ \t]*(?:set\s+|local\s+(?:unit\s+)?)([A-Za-z_]\w*)\s*=\s*CreateUnit\s*\(', body):
            pair = body.find('(', m.start())
            args = _args_create_unit(body, pair)
            if len(args) < 2 or m.group(1) not in removed_ones:
                continue
            lit = re.fullmatch(r"\s*'([A-Za-z0-9_]{4})'\s*", args[1])
            if lit:
                ids.add(lit.group(1))
    if not ids:
        return []
    folders = (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract)
    p = next((int32_balance._find_ci(f, ['war3map.w3u']) for f in folders
              if f and os.path.isdir(f) and int32_balance._find_ci(f, ['war3map.w3u'])), None)
    if not p:
        return []
    d = open(p, 'rb').read()
    try:
        ver, objs, _n = objects.read_objects_bytes(d, False, fname='war3map.w3u', with_end=True)
    except objects.ObjectError:
        return []
    replacements = []
    new_ones = []
    for table, orig, new_object_id, mods in objs:
        oid = (new_object_id.strip('\0') if new_object_id.strip('\0') else orig)
        ms = []
        for m in mods:
            if m[1] == 3 and m[0] == 'uabi' and oid in ids:
                pieces = m[4].split(b',')
                if b'Avul' in pieces:
                    fixed_tokens = [x for x in pieces if x != b'Avul']
                    v = b','.join(fixed_tokens)
                    replacements.append((oid, m[4].decode('latin-1'), v.decode('latin-1')))
                    m = m[:4] + (v,) + m[5:]
            ms.append(m)
        new_ones.append((table, orig, new_object_id, objects.with_item_sets(ms, mods)))
    if not replacements:
        return []
    output = objects.write_objects_bytes(ver, new_ones, False)
    inside = os.path.normcase(os.path.abspath(r.DATA)) + os.sep
    _writes(
        p if os.path.normcase(os.path.abspath(p)).startswith(inside) else _destination(r.DATA, 'war3map.w3u'), output
    )
    return replacements


def negative_selection(r, extract):
    from doctor.port import int32_balance
    from doctor.data import objects
    folders = (r.DATA, os.path.join(r.ROOT, 'port', 'out', 'extract_en'), extract)
    p = next((int32_balance._find_ci(f, ['war3map.w3u']) for f in folders
              if f and os.path.isdir(f) and int32_balance._find_ci(f, ['war3map.w3u'])), None)
    if not p:
        return []
    d = open(p, 'rb').read()
    try:
        ver, objs, _n = objects.read_objects_bytes(d, False, fname='war3map.w3u', with_end=True)
    except objects.ObjectError:
        return []
    replacements = []
    new_ones = []
    for table, orig, new_object_id, mods in objs:
        oid = (new_object_id.strip('\0') if new_object_id.strip('\0') else orig)
        ms = []
        for m in mods:
            if m[1] in (1, 2) and m[0] == 'ussc' and m[4] < 0:
                replacements.append((oid, m[4]))
                m = m[:4] + (0.0,) + m[5:]
            ms.append(m)
        new_ones.append((table, orig, new_object_id, objects.with_item_sets(ms, mods)))
    if not replacements:
        return []
    output = objects.write_objects_bytes(ver, new_ones, False)
    inside = os.path.normcase(os.path.abspath(r.DATA)) + os.sep
    _writes(
        p if os.path.normcase(os.path.abspath(p)).startswith(inside) else _destination(r.DATA, 'war3map.w3u'), output
    )
    return replacements


def art_from_another_path(r, original):
    from doctor.models import art_audit
    script = os.path.join(r.OUT, 'war3map_pre_injecao.j')
    table = os.path.join(r.OUT, 'slk_campos_tabela.j')
    entry = script
    if os.path.isfile(script) and os.path.isfile(table):
        entry = os.path.join(r.OUT, 'arte_audita_entrada.j')
        with open(entry, 'wb') as _h:
            _h.write(open(script, 'rb').read() + b'\n' + open(table, 'rb').read())
            ext = getattr(r, 'EXTRACT', None)
            if ext and os.path.isdir(ext):
                for raiz_f, _d, fs in os.walk(ext):
                    for fn in sorted(fs):
                        if fn.lower().endswith('.fdf'):
                            try:
                                _h.write(b'\n' + open(os.path.join(raiz_f, fn), 'rb').read())
                            except OSError:
                                pass
    arte = os.path.join(r.OUT, 'arte')
    tmp = os.path.join(r.OUT, 'art_copies')
    shutil.rmtree(tmp, ignore_errors=True)
    folders = [d for d in (r.DATA, arte) if os.path.isdir(d)]
    try:
        try:
            line_list, _res = art_audit.audit(original, script=entry if os.path.isfile(entry) else None,
                                              folders=folders, copies=tmp, log=lambda *a, **k: None,
                                              copiar_jogo_alt=True)
        except (Exception, SystemExit):
            shutil.rmtree(tmp, ignore_errors=True)
            line_list, _res = art_audit.audit(original, script=entry if os.path.isfile(entry) else None,
                                              folders=folders, copies=tmp, with_game=False, log=lambda *a, **k: None)
    finally:
        if entry != script and os.path.exists(entry):
            os.remove(entry)
    copies, missing_items = [], 0
    for file_path, where, height, _warnings, _who in line_list:
        copiada = '[copied]' in height and ':' not in file_path
        if where == 'MISSING':
            if not copiada:
                missing_items += 1
                continue
        elif where == 'game' and copiada:
            pass
        else:
            continue
        fname = file_path[:-4] + '.mdx' if file_path.lower().endswith('.mdl') else file_path
        pieces = [x for x in fname.split(chr(92)) if x and x not in ('.', '..')]
        origin = os.path.join(tmp, *pieces)
        tgt = os.path.join(arte, *pieces)
        if not os.path.isfile(origin) or os.path.exists(tgt) or os.path.exists(os.path.join(r.DATA, *pieces)):
            continue
        os.makedirs(os.path.dirname(tgt), exist_ok=True)
        shutil.copyfile(origin, tgt)
        copies.append((file_path, height.replace(' [copied]', '')))
    shutil.rmtree(tmp, ignore_errors=True)
    return {'copies': copies, 'missing_items': missing_items}


def write_local_art(folder, output, log=print):
    import shutil
    base = os.path.splitext(output)[0]
    if base.endswith('.part'):
        base = base[:-5]
    tgt = base + '_local_files'
    if os.path.isdir(tgt):
        shutil.rmtree(tgt)
    shutil.copytree(folder, tgt)
    with open(os.path.join(tgt, 'README.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(LOCAL_ART_README)
    log('6. the art left out of the map: %s' % tgt)
    return tgt


def map_port(map_path, work, output=None, stats=None, heading=None, log=print, packages=(), shrink_large=True,
             memory_hacks='neutralize', balance_numbers=False, lua_translation=None, shrink_with_loss=False,
             sd_models=False, main_on_load=False, only_lua=False, wide_screen=False, mend_modules=None,
             parameters=None, engine=None, multi_screen=None, single_player_lock=True):
    t0 = time.time()
    map_path = os.path.abspath(map_path)
    base = os.path.splitext(map_path)[0]
    output = os.path.abspath(output or base + '_reforged.w3x')
    stats = stats or os.path.splitext(output)[0] + '.report.txt'
    heading = heading or stable_title(os.path.splitext(os.path.basename(map_path))[0])
    del WARNINGS[:]
    details = {'map_path': map_path, 'result': 'stopped', 'work': work, 'warnings': []}
    root = os.path.abspath(work)
    extract = os.path.join(root, 'port', 'extract')
    compat = os.path.join(root, 'port', 'kk', 'compat')
    try:
        if os.path.isdir(work) and os.listdir(work):
            raise Aborts('the work folder is not empty: %s' % work)
        for p in ('port/extract', 'port/tools/tr', 'port/kk/compat', 'port/analysis', 'port/out/kk', 'scripts'):
            os.makedirs(os.path.join(root, *p.split('/')), exist_ok=True)
        from doctor.script import pjass
        if not os.path.isfile(pjass.exe()):
            raise Aborts('pjass.exe was not found (%s): the port checks the script with it '
                         '(https://github.com/lep/pjass)' % pjass.exe())
        job_progress.topo('prepare_stage', 'Preparing the port')
        game_reference(root, log)
        original = map_path
        from doctor.mpq import xm_porta
        original = xm_porta.prepare_map_copy(original, root, log) or original
        from doctor.models import xor4
        _x4, _c4 = xor4.prepare_map_copy(original, root, log)
        if _x4:
            original = _x4
            _missing4 = _c4['mdx'][1] + _c4['blp'][1]
            if _missing4:
                WARNINGS.append(
                    '%d masked model(s)/texture(s) (the Qimp trailer of the map\'s Lua engine) could not be '
                    'restored: in Reforged they do not load' % _missing4
                )
        from doctor.models import xor_package
        _px, _rx = xor_package.prepare_map_copy(original, root, log)
        if _px:
            original = _px
            details['xor_art'] = dict((k, v) for k, v in _rx.items() if k != 'sha256')
        job_progress.topo('protection', 'Removing the map protection')
        from doctor.mpq import mpqdoctor
        _a0 = mpqread.Archive(original)
        sp, _m, _u = mpqdoctor.is_sprotect(_a0)
        _h0 = getattr(_a0, 'h', None)
        sprotect_header = _h0 is not None and getattr(_h0, 'header_size', None) == 0x6F725053
        if sp or sprotect_header:
            from doctor.mpq import sprotect_fix
            sprotect_fix.CRYPT = sprotect_fix.init_crypt()
            original = os.path.join(root, 'sprotect_fix.w3x')
            v, _s = _muted(sprotect_fix.fix, map_path, original)
            if isinstance(v, SystemExit):
                raise Aborts('SProtect: %s' % v.code)
            log('0. SProtect undone')
            if sprotect_header and not sp:
                original = unprotected_result(original, root, log, force_override=True)
        else:
            original = unprotected_result(original, root, log)
        if os.path.normcase(output) == os.path.normcase(map_path):
            raise Aborts('the output is the map itself: name another file')
        if packages:
            from doctor.port import art_packs as _ap
            _msgs = []
            _opened = _ap.open_packs([p for p in packages], _msgs.append)
            WARNINGS.extend(_msgs)
            if not _opened:
                raise Aborts('none of the art packages could be read: %s' % ('; '.join(_msgs)[:300] or 'no package'))
        job_progress.topo('extraction', 'Extracting the files')
        a, name_list = names_and_extraction(original, extract, log)
        job_progress.topo('script', 'Reading the script')
        raw_data, forma = map_script(a, extract, os.path.join(root, 'scripts'), log)
        details['forma'] = forma
        body_text = re.sub(r'\r(?!\n)', '\n', open(raw_data, 'rb').read().decode('latin-1'))
        body_text, previous_layer = layer.previous_layer_blocks(body_text)
        if previous_layer is not None:
            _writes(raw_data, body_text.encode('latin-1'))
            log('2. script: previous port layer found in the map; it is replaced by the new one (%d global line(s), '
                '%d function line(s) from the old layer)' %
                (len((previous_layer.get('globals_block') or '').split('\n')),
                 len((previous_layer.get('functions') or '').split('\n'))))
        lua, raw_data, body_text = lua_route(a, raw_data, body_text, os.path.join(root, 'scripts'), log)
        if only_lua and not lua:
            details['no_lua'] = True
            raise Aborts('this map does not run Lua through the YDWE engine')
        uj, raw_data, body_text = ujapi_route(extract, raw_data, body_text, os.path.join(root, 'scripts'), log)
        wh, raw_data, body_text = wenhao_route(raw_data, body_text, os.path.join(root, 'scripts'), log)
        if wh:
            details['wenhao'] = {k: wh[k] for k in ('hashtable', 'natives', 'kept')}
        ht, raw_data, body_text = route_text_table(
            original, extract, raw_data, body_text, os.path.join(root, 'scripts'), log
        )
        if ht:
            details['text_table'] = {
                k: ht[k] for k in ('hashtable', 'str_swaps', 'int_swaps', 'cut_texts', 'chunks', 'dlls')
            }
        job_progress.topo('diagnostico', 'Reading what the map uses')
        diag = diagnostico(body_text, extract)
        if uj:
            diag['ujapi'] = {
                'version_num': uj['version_num'],
                'natives': len(uj['natives']),
                'w3p_constants': len(uj['w3p_constants']),
                'types': sorted(uj['types']),
            }
        details['diagnostico'] = diag
        details['made_for'] = made_for(extract, body_text)
        from doctor.port import memhack_ui
        details['memhack'] = memhack_ui.detect_memhack(body_text)
        mh_warning = memhack_ui.warning(details['memhack'])
        if mh_warning:
            WARNINGS.append(mh_warning)
        log('3. diagnosis: %d platform natives (%d with a body in the layer), %s, %s data'
            % (len(diag['platform']), len(diag['implemented_count']), 'M16/JN' if diag['jn'] else
               'UjAPI' if diag.get('ujapi') else 'KK',
               'SLK' if diag['slk'] else 'w3u'))
        job_progress.topo('layer', 'Writing the map\'s part of the port layer')
        blz, _pair = map_part(root, compat, extract, raw_data, body_text, diag, heading, log, memory_hacks=memory_hacks,
                              lua_modules=(lua or {}).get('collect', {}).get('lua_modules'), wide_screen=wide_screen,
                              parameters=parameters)
        from doctor.port import name_without_dot
        listing = name_without_dot.map_models(set(name_list))
        from doctor.port import model_carriers
        lua_models = model_carriers.lua_unit_models(
            [
                m['data_bytes'].decode('utf-8', 'surrogateescape')
                for m in (lua or {}).get('collect', {}).get('lua_modules', {}).values()
                if m.get('forma') != 'bytecode' and m.get('data_bytes')
            ]
        )
        if lua_models:
            log('4. %d unit model(s) the Lua tables set at run time get a carrier unit type' % len(lua_models))
        r = recipe(root, raw_data, diag, blz, listing, heading, added_models=lua_models,
                   carrier=_pair.get('KK_CAR_LIGADO') == 'true')
        r.PREVIOUS_LAYER = previous_layer
        if _pair.get('KK_UI_LARGA') == 'true':
            r.FDF_INFO = fdf_larga.collect(extract)
        else:
            r.FDF_INFO = {'layout': {}, 'ancoras': []}
        r.FDF_LARGA = _pair.get('KK_UI_LARGA') == 'true' and bool(r.FDF_INFO.get('layout'))
        if r.FDF_LARGA:
            log('4. FDF wide screen: %d template(s) use the fixed 16:9 layout centred in the window'
                % len(r.FDF_INFO['layout']))
            r.UI_NATIVE_AUTO = True
        r.MEMORY_LEVEL = memory_hacks
        if main_on_load:
            r.DEFERRED_MAIN = False
        r.COMMAND_CARD = _pair.get('KK_JN_CARTAO') == 'true'
        r.FRAME_READS = _pair.get('KK_JN_QUADRO') == 'true'
        r.INFO_BAR_OFF = _pair.get('KK_JN_INFO') == 'true'
        r.KEY_BOX = _pair.get('KK_UI_CAIXA') == 'true'
        r.HUD_LOL = new.ui_hud_lol(body_text) == 'true'
        sc_on, sc_summary = new.smartcast_enabled(body_text)
        if sc_on:
            r.SMARTCAST = True
            r.PARTS = list(r.PARTS) + ['KK:kk_smartcast.j']
        if sc_summary:
            log('4. SmartCastSystem (quick cast): %s' % sc_summary)
        r.SINGLE_PLAYER = bool(single_player_lock)
        r.OPS_CHUNKS = True
        r.THREAD_FIX = True
        r.END_HOOK = True
        from doctor.port import shadowed
        r.MAP_VERSION = shadowed.RANGE_CAP.get((details.get('made_for') or {}).get('range'))
        log('5. the script chain (this is the long step)')
        job_progress.topo('chain', 'Building the script')
        ok, g1, g2, chain_log = run_chain(r)
        if not ok:
            error_list = pjass_errors(chain_log)
            if error_list and only_execution_errors(chain_log) and os.path.isfile(os.path.join(r.OUT, 'war3map.j')):
                WARNINGS.append("pjass found only run-time problems of the map's own code, which the old game had too "
                                "(the script loads): %s" % '; '.join(error_list[:4]))
                ok = g1 = g2 = True
        details.update(g1=g1, g2=g2)
        if r.FDF_LARGA:
            try:
                modified = fdf_larga.rewrite(extract, r.DATA)
                if modified:
                    for relativ, dados_fdf in modified:
                        _writes(_destination(r.DATA, relativ), dados_fdf)
                    log('5. FDF wide screen: %d interface file(s) had their X scaled for the 16:9 design'
                        % len(modified))
                    details['fdf_larga'] = [x[0].replace(os.sep, '\\') for x in modified]
            except Exception as e:
                WARNINGS.append('the FDF templates could not be prepared for the wide screen (%s: %s): the panels stay '
                                'in the 4:3 horizontal scale' % (type(e).__name__, e))
        m = re.search(r'(?m)^WARNING 3n: (\d+) interface event record', chain_log)
        if m:
            WARNINGS.append('%s interface event registration(s) get the handler through a variable: they run on every '
                            'machine, without the local-only wrapper (check those menus in game)' % m.group(1))
        m = re.search(
            r'(?m)^WARNING: (\d+) function\(s\) of the layer with the name of a function of the map[^:]*: (.*)$',
            chain_log,
        )
        if m:
            WARNINGS.append(
                "%s function(s) of the map have the name of a port layer function; the map's own are kept: %s"
                % (m.group(1), m.group(2).split(': ', 1)[-1])
            )
        details['deferred_main'] = bool(re.search(r'(?m)^9c main adiado: (?:ja aplicado|\d)', chain_log))
        m = re.search(r'(?m)^9c deferred main: NOT applied[^:]*: (.*)$', chain_log)
        if m:
            reason = m.group(1).strip()
            reason = (re.sub(r'^a local in main: ', 'a local variable in main: ', reason)
                      .replace('main does not exist', 'the main function was not found')
                      .replace('no globals block before main', 'no globals block before main')
                      .replace('the if/loop blocks of main do not close', 'the if/loop blocks of main do not close'))
            WARNINGS.append("the map's start-up (its main function) still runs during the loading screen, as before: "
                            "it could not be moved past it (%s)" % reason[:200])
        ops_info = getattr(r, 'OPS_INFO', None)
        if ops_info and ops_info.get('functions'):
            details['ops_chunks'] = ops_info
            log('5. functions that assemble frames split across sequential threads (per-thread operation limit): %d '
                '(%s)' % (len(ops_info['functions']), ', '.join('%s: %d chunk(s), %d loop helper(s)' % (
                    f['fname'], len(f['chunks']), len(f['helpers'])) for f in ops_info['functions'][:6])))
        th_info = getattr(r, 'THREAD_INFO', None)
        if th_info:
            details['thread_fix'] = th_info
            if th_info['replacements']:
                log(
                    '5. code that runs on one machine only: %d function(s) now call a copy directly instead of starting '
                    'a trigger there (%d copies)' % (th_info['replacements'], th_info['copies'])
                )
        bj_info = getattr(r, 'BJ_INFO', None)
        if bj_info and bj_info.get('warnings'):
            details['bj_local'] = bj_info['warnings'][:8]
            log('5. code that runs on one machine only calls a game function that creates something: %d call(s), '
                'left as the map has them' % len(bj_info['warnings']))
        sp_info = getattr(r, 'SINGLE_PLAYER_INFO', None)
        if sp_info:
            details['single_player_lock'] = dict((k, sp_info.get(k)) for k in ('state', 'reason', 'changes', 'files'))
            if sp_info['state'] == 'refused':
                WARNINGS.append('the map seems to end the game in single player (in Reforged, playing alone is single '
                                'player), and the lock could not be opened safely: %s' % sp_info['reason'])
            elif sp_info['state'] == 'done':
                if sp_info.get('folder'):
                    for base_u, _d, fs_u in os.walk(sp_info['folder']):
                        for f_u in fs_u:
                            source_u = os.path.join(base_u, f_u)
                            target_u = os.path.join(r.OUT, 'arte', os.path.relpath(source_u, sp_info['folder']))
                            os.makedirs(os.path.dirname(target_u), exist_ok=True)
                            shutil.copyfile(source_u, target_u)
                log('5. single player: %d lock(s) of the map opened (it ended the game when played alone)'
                    % len(sp_info['changes']))
        w3u_info = getattr(r, 'W3U_INFO', None)
        if w3u_info and (w3u_info['model_carriers'] or w3u_info['without_model']):
            details['w3u_model_carriers'] = w3u_info
            log('5. units reskinned at run time (DzSetUnitModel): %d unit type(s) added to war3map.w3u to carry the '
                'model(s), %d unit type(s) with an empty model given the invisible carrier model'
                % (len(w3u_info['model_carriers']), len(w3u_info['without_model'])))
        hud = [k for k in ('KK_UI_FORA', 'KK_UI_COMANDO_ESCALA', 'KK_UI_MINI_TAMANHO', 'KK_UI_CAIXA')
               if _pair.get(k) == 'true']
        if hud:
            details['hud_1_28'] = {'block_list': hud, 'hero': _pair.get('KK_UI_FORA_HEROI') == 'true'}
            log('5. interface tricks of patch 1.28 redone for Reforged: %s' % ', '.join(HUD_NAMES[k] for k in hud))
        if _pair.get('KK_JN_MIX') == 'true':
            details['mix'] = True
            log('5. the client plugin (.mix) the map requires answers as loaded')
        if _pair.get('KK_SYNC_RITMO') == 'true':
            details['sync_pace'] = [fname for fname, _n, _l in new.sync_burst(body_text)[1][:6]]
            log('5. the syncs the map sends in one burst go out paced: %s' % ', '.join(details['sync_pace']))
        n_cap = len(RX_RESOURCE_CAP.findall(body_text))
        if n_cap:
            WARNINGS.append(
                '%d event(s) wait for gold or lumber to be EQUAL to 1000000, the cap of patch 1.2x. Reforged '
                'lets the value go past it, so the event may never fire (an automatic gold exchange that '
                'stops working)' % n_cap
            )
        m0f = re.search(r'0f dead type: (\d+) type', chain_log)
        decl, order = __import__('doctor.port.layer', fromlist=['layer']).map_native_declarations(raw_data)
        details['dead_type'] = dead_type.applies(body_text, dead_type.engine_types(
            open(os.path.join(new.REF, 'common.j'), 'rb').read().decode('latin-1')),
            pais=dead_type.platform_parents())[1] if m0f else {}
        details['stubs'] = stubs_and_dependents(r, order)
        lado = os.path.join(r.OUT, 'layer_stubs.json')
        if os.path.isfile(lado):
            layer_stubs = set(json.load(open(lado, encoding='utf-8')))
            diag['implemented_count'] = [n for n in diag['implemented_count'] if n not in layer_stubs]
        memory_warnings(getattr(r, 'MEMORY_INFO', None))
        name_warnings(getattr(r, 'SHADOWED_INFO', None))
        log('   G1 %s | G2 %s; %d stub(s) called by the map' % ('PASS' if g1 else 'FAIL', 'PASS' if g2 else 'FAIL',
                                                              len(details['stubs'])))
        if not ok:
            error_list = pjass_errors(chain_log)
            details['pjass'] = error_list
            if any('Index missing for array variable' in e for e in error_list):
                raise Aborts('the map uses a JASS memory exploit (an array read as a value: the typecast of the '
                             'patch 1.2x memory hacks), which Reforged blocks: %s' % error_list[0])
            if error_list and all(e.startswith('Cannot convert returned value from') for e in error_list):
                raise Aborts('the map uses the JASS return bug (a function that returns a value of another type: the '
                             'typecast of patch 1.2x), which Reforged blocks: %s' % '; '.join(error_list[:3]))
            raise Aborts('the compiler gates did not pass (G1 %s, G2 %s): %s'
                         % ('PASS' if g1 else 'FAIL', 'PASS' if g2 else 'FAIL', '; '.join(error_list[:3]) or
                            os.path.join(root, 'port', 'out', 'cadeia.log')))
        job_progress.topo('adjustments', 'Finishing the data')
        details['speed'] = speed_cap(r, extract, body_text, log)
        details['level'] = level_cap(r, extract, log)
        details['toc'] = close_toc(r, extract, log)
        if _pair.get('KK_UI_TEXTO') == 'true':
            interface_font(r, extract, text_template(r, log, body_text, extract), log)
        elif writes_hangul(_utf8(body_text), extract):
            interface_font(r, extract, TEXT_FONT.replace('\\\\', '\\'), log)
        if details['toc']:
            WARNINGS.append('%d TOC file(s) got the line ending Reforged needs to load the last FDF of the list: %s'
                            % (len(details['toc']), ', '.join(details['toc'][:6])))
        if balance_numbers:
            from doctor.port import int32_balance
            details['numbers'] = int32_balance.port_step(r, extract, log)
            WARNINGS.extend(details['numbers'].get('warnings') or [])
            if lua and details['numbers'].get('state') == 'scaled':
                lua['scale_factors'] = dict(details['numbers'].get('factors') or {})
        if packages:
            job_progress.topo('arte', 'Importing the art of the packages')
            from doctor.port import art_packs
            script = open(os.path.join(r.OUT, 'war3map_pre_injecao.j'), 'rb').read().decode('utf-8', 'surrogateescape')
            local_art = os.path.join(r.OUT, 'local_art')
            _art_warnings = []
            arte, _s = _muted(art_packs.import_it, original, list(packages), script, os.path.join(r.OUT, 'arte'),
                              data_bytes=os.path.join(r.DATA, 'Units'), extract=extract, log=_art_warnings.append,
                              local=local_art, map_data=r.DATA)
            WARNINGS.extend(m for m in _art_warnings if m.startswith('the game files'))
            if isinstance(arte, SystemExit):
                WARNINGS.append('the art packages could not be read: %s' % arte)
            else:
                art_packs.write_manifest(arte, os.path.join(root, 'port', 'out', 'arte_manifesto.tsv'))
                manifest = os.path.splitext(output)[0] + '.art.tsv'
                try:
                    art_packs.write_manifest(arte, manifest)
                except OSError:
                    manifest = os.path.join(root, 'port', 'out', 'arte_manifesto.tsv')
                details['arte'] = {
                    'imported': arte['imported'],
                    'bytes': arte['bytes'],
                    'missing_items': len(arte['missing_items']),
                    'by_pack': arte['by_pack'],
                    'local_vars': arte['local_vars'],
                    'local_bytes': arte['local_bytes'],
                    'identical': arte.get('identical') or {},
                    'mhec': arte.get('mhec') or {},
                    'left_out': arte.get('left_out') or {},
                    'no_list': arte.get('no_list') or [],
                    'built_names': arte.get('built_names') or {},
                    'portrait_paths': arte.get('portrait_paths', 0),
                    'manifest': manifest,
                }
                WARNINGS.extend(arte['warnings'][:20])
                log('6. art from %d package(s): %d file(s) imported, %d left out of the map as loose files, %d still '
                    'missing' % (len(packages), arte['imported'], arte['local_vars'], len(arte['missing_items'])))
        else:
            try:
                action_match, _s = _muted(art_from_another_path, r, original)
            except Exception as e:
                action_match = e
            if not isinstance(action_match, dict):
                WARNINGS.append('the art the map asks for and does not carry could not be looked up under another path '
                                '(%s)' % (action_match,))
            else:
                details['art_copies'] = action_match
                if action_match['copies']:
                    log('6. %d file(s) of art the map asks for and does not carry, found under another path (the map '
                        'or the game): copied under the path the map asks' % len(action_match['copies']))
        binary_mdls = binary_mdl_models(extract, lambda n: a.find(n) is not None)
        for mdl_name, mdx_name, mdl_data in binary_mdls:
            if mdx_name:
                mdl_target = _destination(os.path.join(r.OUT, 'arte'), mdx_name)
                if not os.path.exists(mdl_target):
                    os.makedirs(os.path.dirname(mdl_target), exist_ok=True)
                    with open(mdl_target, 'wb') as h:
                        h.write(mdl_data)
        if binary_mdls:
            details['binary_mdl_models'] = [n for n, _x, _d in binary_mdls]
            WARNINGS.append(
                '%d binary model(s) stored under a .mdl name (Reforged reads a .mdl as a text model and fails, '
                'e.g. the mouse cursor disappears) now go under the .mdx name: %s'
                % (len(binary_mdls), ', '.join(n for n, _x, _d in binary_mdls[:6]))
            )
            log('6. %d binary model(s) under a .mdl name moved to .mdx: %s'
                % (len(binary_mdls), ', '.join(n for n, _x, _d in binary_mdls[:6])))
        from doctor.models import model_check
        from doctor.models import mdx_boxes
        retagged = []
        mdx_groups, failed_groups = [], []
        box_models = []
        for mdx_root in (extract, os.path.join(r.OUT, 'arte')):
          if not os.path.isdir(mdx_root):
            continue
          for base_dir, _d, fs in os.walk(mdx_root):
            for f in fs:
                if not f.lower().endswith('.mdx'):
                    continue
                mdx_path = os.path.join(base_dir, f)
                if _no_retag(mdx_path):
                    continue
                try:
                    with open(mdx_path, 'rb') as h:
                        mdx_data = h.read()
                    version_orig = model_check.model_version(mdx_data)
                    new_mdx, mdx_version = model_check.retag_800_layout(mdx_data)
                except Exception:
                    continue
                mdx_rel = os.path.relpath(mdx_path, mdx_root)
                if new_mdx:
                    retagged.append((mdx_rel.replace(os.sep, '\\'), mdx_version))
                fixed_mdx_bytes, mdx_groups_info = _fix_mdx_groups(new_mdx or mdx_data)
                if fixed_mdx_bytes:
                    new_mdx = fixed_mdx_bytes
                    mdx_groups.append((mdx_rel.replace(os.sep, '\\'),) + mdx_groups_info)
                elif mdx_groups_info:
                    failed_groups.append('%s (%s)' % (mdx_rel.replace(os.sep, '\\'), mdx_groups_info))
                if version_orig is not None and version_orig <= 800:
                    try:
                        fixed_box, box_info = mdx_boxes.fix(new_mdx or mdx_data)
                    except Exception:
                        fixed_box, box_info = None, None
                    if fixed_box is not None and fixed_box != (new_mdx or mdx_data) and \
                            (box_info.get('mats') or box_info.get('geo_ext')):
                        new_mdx = fixed_box
                        box_models.append((mdx_rel.replace(os.sep, '\\'), box_info))
                if new_mdx:
                    mdx_target = os.path.join(r.OUT, 'arte', mdx_rel)
                    os.makedirs(os.path.dirname(mdx_target), exist_ok=True)
                    with open(mdx_target, 'wb') as h:
                        h.write(new_mdx)
        if mdx_groups:
            details['models_groups'] = mdx_groups
            WARNINGS.append('%d model(s) had a geoset of more than 255 matrix groups (the game hangs when the mouse is '
                            'over the unit): fixed: %s' % (len(mdx_groups), ', '.join(
                              '%s (%d -> %d groups)' % (n, a, d) for n, _m, a, d in mdx_groups[:6])))
            log('6. %d model(s) with more than 255 matrix groups fixed: %s'
                % (len(mdx_groups), ', '.join(x[0] for x in mdx_groups[:6])))
        if failed_groups:
            WARNINGS.append(
                '%d model(s) have a geoset of more than 255 matrix groups that could not be fixed (the game '
                'hangs when the mouse is over the unit): %s' % (len(failed_groups), '; '.join(failed_groups[:6]))
            )
        if retagged:
            details['retagged_models'] = retagged
            WARNINGS.append(
                '%d model(s) carried a version tag above 800 over the 800 layout (the old game did not load '
                'them; Reforged read them with the wrong layout and closed when the effect was created): '
                'retagged 800: %s' % (len(retagged), ', '.join('%s (%d)' % x for x in retagged[:6]))
            )
            log('6. %d model(s) retagged 800 (version tag above 800 over the 800 layout): %s'
                % (len(retagged), ', '.join(x[0] for x in retagged[:6])))
        if box_models:
            details['box_report'] = box_models
            WARNINGS.append('%d model(s) had a geoset with a bone index that is not a node or an empty box (the game '
                            'can crash on load): fixed: %s' % (len(box_models), ', '.join(
                              '%s (%s)' % (n, ', '.join(k for k in ('mats', 'geo_ext', 'modl_ext', 'seqs')
                                                       if i.get(k))) for n, i in box_models[:6])))
            log('6. %d model(s) with a box or bone-index defect fixed: %s'
                % (len(box_models), ', '.join(x[0] for x in box_models[:6])))
        if sd_models:
            job_progress.topo('classic', 'Keeping the classic look of the game effects')
            from doctor.port import sd_models as _sd
            sd, _s = _muted(_sd.applies, os.path.join(r.OUT, 'war3map.j'), r.DATA, extract, original,
                            os.path.join(r.OUT, 'arte'), log=lambda s: None,
                            sources=[os.path.join(r.ROOT, 'port', 'out', 'extract_en')])
            if isinstance(sd, SystemExit) or not isinstance(sd, dict):
                WARNINGS.append('the classic look of the game effects could not be applied: %s' % (sd,))
            else:
                details['sd_models'] = sd
                if sd['status'] == 'skipped':
                    WARNINGS.append('the classic look of the game effects was not applied: %s' % sd['reason'])
                elif sd['status'] == 'done':
                    log('6. %d game effect model(s) kept in the classic look (%.1f MB), %d reference(s) rewritten'
                        % (len(sd['models']), sd['bytes'] / 1e6, sum(sd['references'].values())))
        try:
            ic, _s = _muted(clickable_items, r, extract, original)
        except Exception as e:
            ic = e
        if not isinstance(ic, dict):
            WARNINGS.append('the items and units whose model has nothing to click in Reforged graphics could not be '
                            'fixed: %s' % (ic,))
        else:
            details['item_pick'] = dict((k, ic[k]) for k in ('state', 'reason', 'paths', 'items'))
            if ic['state'] == 'skipped':
                WARNINGS.append('the items and units whose model has nothing to click in Reforged graphics were not '
                                'fixed: %s' % ic['reason'])
            elif ic['state'] == 'done':
                log(
                    '6. %d item and unit type(s) whose model has nothing to click in Reforged graphics: the classic file '
                    'of %d model(s) copied under war3mapImported\\PickSD and their model fields pointed at it'
                    % (len(set((k, i) for k, _s, i, _p in ic['items'])), len(ic['paths']))
                )
        try:
            li, _s = _muted(object_id_lists, r, extract)
        except Exception as e:
            li = e
        if not isinstance(li, list):
            WARNINGS.append('the object ID lists with junk after an ID could not be fixed: %s' % (li,))
        elif li:
            details['object_id_list_fixes'] = li
            log('6. %d object ID list(s) with junk after an ID fixed' % len(li))
        try:
            dd, _s = _muted(doodads_30, r, original)
        except Exception as e:
            dd = e
        if not isinstance(dd, list):
            WARNINGS.append('the old doodad IDs a 3.0 patch renamed could not be fixed: %s' % (dd,))
        elif dd:
            details['doodads_30'] = dd
            log('6. %d old doodad ID(s) renamed to their 3.0 IDs: %s' % (
                sum(q for _a, _b, q in dd), ', '.join('%s -> %s (%d)' % x for x in dd)))
        try:
            _fora, _s = _muted(doodads_invalidos_30, r, original)
        except Exception as e:
            _fora = e
        if not isinstance(_fora, list):
            WARNINGS.append('the doodads whose object ID does not exist could not be removed: %s' % (_fora,))
        elif _fora:
            details['doodads_outside'] = _fora
            log('6. %d doodad(s) with an object ID that does not exist removed: %s' % (
                sum(q for _i, q in _fora), ', '.join('%s (%d)' % x for x in _fora[:12])))
        try:
            av, _s = _muted(without_avul_uabi, r, extract)
        except Exception as e:
            av = e
        if not isinstance(av, list):
            WARNINGS.append('the unit types whose script removes Avul could not be fixed: %s' % (av,))
        elif av:
            details['avul_uabi'] = av
            log('6. %d unit type(s) with Avul in uabi made vulnerable from birth: %s' % (
                len(av), ', '.join('%s' % x[0] for x in av)))
        try:
            sealed_codes, _s = _muted(negative_selection, r, extract)
        except Exception as e:
            sealed_codes = e
        if not isinstance(sealed_codes, list):
            WARNINGS.append('the unit types with a negative Selection Scale could not be fixed: %s' % (sealed_codes,))
        elif sealed_codes:
            details['negative_selection'] = sealed_codes
            log('6. %d unit type(s) with a negative Selection Scale set to 0.0: %s' % (
                len(sealed_codes), ', '.join('%s' % x[0] for x in sealed_codes[:12])))
        try:
            from doctor.models import reforged_texture
            console_skin = None
            for console_folder in (r.DATA, extract):
                console_skin_path = os.path.join(console_folder, 'war3mapSkin.txt')
                if os.path.isfile(console_skin_path):
                    with open(console_skin_path, 'rb') as h:
                        console_skin = h.read().decode('utf-8', 'replace')
                    break
            console_pieces_found = reforged_texture.console_of_map(mpqread.Archive(original).read, console_skin)
            for console_name, console_data in sorted(console_pieces_found.items()):
                console_target = os.path.join(r.OUT, 'arte', *console_name.split('\\'))
                if not os.path.exists(console_target):
                    os.makedirs(os.path.dirname(console_target), exist_ok=True)
                    with open(console_target, 'wb') as h:
                        h.write(console_data)
            if console_pieces_found:
                details['console'] = sorted(console_pieces_found)
                log('6. %d console piece(s) that the game draws beside the map\'s own console since 1.29 made '
                    'transparent: %s' % (len(console_pieces_found), ', '.join(sorted(console_pieces_found))))
        except Exception as e:
            WARNINGS.append('the console pieces that the game draws beside the map\'s own console could not be made '
                            'transparent (%s: %s): they may show over the map\'s interface' % (type(e).__name__, e))
        to_remove = (
            ([n for n in ('kkmap.jc', 'kkmap.jc1') if a.find(n)] or ['kkmap.jc'])
            if forma == 'kkwe'
            else (['war3map.bin'] if forma == 'j2b' else [])
        )
        if ht and ht['dlls']:
            to_remove += ht['dlls']
            log('6. the platform DLL disguised as a texture removed: %s' % ', '.join(ht['dlls']))
        to_remove += [n for n, _x, _d in binary_mdls if a.find(n) is not None and n not in to_remove]
        try:
            _ui = ui_game_files(a)
            if _ui:
                to_remove += [n for n in _ui if n not in to_remove]
                details['sombra_ui'] = _ui
                WARNINGS.append(
                    '%d interface file(s) of the map replaced the game\'s own and were removed (they can close '
                    'Reforged 3.0 or leave the loading screen black): %s'
                    % (len(_ui), ', '.join(n.replace('\\', '/') for n in _ui[:6]))
                )
                log('6. %d interface file(s) that replace the game\'s own removed: %s'
                    % (len(_ui), ', '.join(_ui)))
        except Exception:
            pass
        scripts_folder = scripts_folder_files(original, name_list)
        if scripts_folder:
            to_remove += scripts_folder
            log('6. the Scripts folder of the original removed: %s' % ', '.join(scripts_folder))
        script = None
        if lua:
            lua['translation'] = lua_translation
            lua['mend'] = mend_modules
            lua['engine'] = engine
            lua['multi_screen'] = multi_screen
            script = build_lua_route(r, lua, original, extract, log, details)
            to_remove += [
                n for n in ('war3map.j', 'scripts\\war3map.j') if a.find(n) is not None and n not in to_remove
            ]
        script, details['lobby_mode_bits'] = lobby_opened(original, r, script, log)
        if not lua:
            try:
                script, details['lobby_image'] = apply_lobby_image(original, r, script, log)
            except Exception as e:
                WARNINGS.append('the lobby preview image step failed (%s: %s): the preview stays the minimap'
                                % (type(e).__name__, e))
        job_progress.topo('assemble', 'Assembling the ported map')
        sz, slack, entrou = build_w3x(original, output, r, to_remove, listing, log, name_list=name_list, script=script)
        if (details.get('arte') or {}).get('local_vars'):
            try:
                details['arte']['local_folder'] = write_local_art(os.path.join(r.OUT, 'local_art'), output, log)
            except Exception as e:
                local_target = os.path.splitext(output)[0] + '_local_files'
                shutil.rmtree(local_target, ignore_errors=True)
                details['arte']['local_vars'] = 0
                WARNINGS.append(
                    'the art the map reads from the game folder (loose files) could not be saved next to the '
                    'ported map (%s: %s): the map still asks for it' % (type(e).__name__, e)
                )
        xm_porta.finish_map(output, log)
        if slack < 0 and shrink_large:
            job_progress.topo('shrinks', 'Making the map smaller')
            try:
                sz, slack = shrinks(output, sz, log, shrink_with_loss)
            except Exception as e:
                WARNINGS.append(
                    'the map is above 512 MiB and could not be made smaller (%s: %s)' % (type(e).__name__, e)
                )
        job_progress.topo('checks', 'Checking the ported map')
        port_checks(original, output, details)
        if slack >= 0:
            from doctor.data import map_size
            _bnet = map_size.bnet_warning(sz)
            if _bnet:
                WARNINGS.append(_bnet)
        details.update(output=output, bytes=sz, slack=slack, file_set=entrou,
                       result='ported' if slack >= 0 else 'ported, but above the 512 MiB the game opens')
    except Aborts as e:
        details['err'] = str(e)
    except Exception as e:
        import traceback
        details['err'] = '%s: %s' % (type(e).__name__, e)
        if getattr(e, 'no_game', None):
            details['no_game'] = e.no_game
            details['err'] = NO_GAME % e.no_game
        details['traceback'] = traceback.format_exc()[-2000:]
    details['seconds'] = round(time.time() - t0, 1)
    details['warnings'] = list(WARNINGS)
    return _closes(details, stats, log)


def _closes(details, stats, log):
    details['stats'] = stats
    try:
        with open(stats, 'w', encoding='utf-8', errors='replace', newline='\r\n') as f:
            f.write(report_text(details))
    except (OSError, UnicodeError) as e:
        details['report_error'] = str(e)
    log('%s%s' % (details['result'], (': ' + details['err']) if details.get('err') else ''))
    return details
