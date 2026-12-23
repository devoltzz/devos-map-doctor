# Adds what the World Editor needs to open a protected or optimized map.
import os
import re
import struct
import shutil

from doctor.mpq import mpq_rebuild
from doctor.mpq import mpqadd
from doctor.mpq import mpqdoctor
from doctor.mpq import mpqnames
from doctor.mpq import mpqread
from doctor.data import w3i
from doctor.fix import inflated_counts
from doctor.fix import doodads
from doctor.fix import duplicate_textures
from doctor.models import jpeg_flat
from doctor.data import skin_split
from doctor.triggers import wtg_triggers
from doctor.app import job_progress


CRLF = '\r\n'
RX_NATIVE = re.compile(r'^war3(map|campaign)(skin)?((\.(w[a-zA-Z0-9]{2}|doo|shd|mmp|j|imp))|misc\.txt|\.txt|map\.blp|'
                       r'units\.doo|extra\.txt)$', re.I)
SPECIAL_FILES = {'(listfile)', '(attributes)', '(signature)', 'scripts\\war3map.j', 'conversation.json'}
EDITOR_ESSENTIALS = ('war3map.wtg', 'war3map.wct', 'war3map.imp')
ENGINE_TEXTURES = ('Textures\\white.blp',)


def is_blp(data):
    return bool(data) and data[:4] in (b'BLP0', b'BLP1', b'BLP2')

EXTRA_JASSHELPER = b'[MapExtraInfo]\nEnableJassHelper=true\n\n'
KNOWN_W3I = 39


def enable_jasshelper(extra):
    if not extra:
        return EXTRA_JASSHELPER, True
    body_text = extra.decode('latin-1')
    eol = '\r\n' if '\r\n' in body_text else '\n'
    line_list = body_text.split(eol)
    for i, line in enumerate(line_list):
        if line.strip().lower().startswith('enablejasshelper='):
            if line.strip().lower() == 'enablejasshelper=true':
                return extra, False
            line_list[i] = 'EnableJassHelper=true'
            return eol.join(line_list).encode('latin-1'), True
    for i, line in enumerate(line_list):
        if line.strip().lower() == '[mapextrainfo]':
            line_list.insert(i + 1, 'EnableJassHelper=true')
            return eol.join(line_list).encode('latin-1'), True
    return (body_text.rstrip(eol) + eol + '[MapExtraInfo]' + eol + 'EnableJassHelper=true' + eol).encode(
        'latin-1'
    ), True


class EditorVersionMismatch(ValueError):
    pass


def target_editor(version_num):
    if version_num is None:
        return None
    from doctor.fix import editor_version
    v = editor_version.normalize(version_num)
    if v is None:
        return None
    tgt = editor_version.profile(v)
    tgt['td'] = editor_version.trigger_data(v)
    tgt['ref'] = editor_version.scripts_dir(v)
    tgt['arities'] = wtg_triggers.arities(editor_version.trigger_data_text(v))
    tgt['sound_label_map'] = editor_version.sound_labels(v)
    tgt['jasshelper_writing'] = False
    return tgt


def check_version(a, tgt):
    from doctor.fix import editor_version

    def read_data(fname):
        try:
            return a.read(fname) if a.find(fname) else None
        except Exception:
            return None
    c = editor_version.check_map(tgt['version'], read_data)
    if c['blocks']:
        raise EditorVersionMismatch('; '.join(t for _c, t in c['blocks']))
    j = read_data('war3map.j') or read_data('scripts\\war3map.j') or b''
    return {'version_num': tgt['version'], 'label': tgt['label'], 'files_at': tgt['files_at'],
            'warnings': [t for _c, t in c['warnings']], 'regenerate': c['regenerate_triggers'],
            'missing_functions': editor_version.missing_natives(tgt['version'], j.decode('latin-1')),
            'editor_profile': tgt['family'], 'jasshelper': tgt['jasshelper']}


def needs_jasshelper(trigger_list, restored, restoration, details):
    if not trigger_list:
        return False
    if restored:
        return not (restoration[0].get('editor_fit') or {}).get('vanilla')
    return not (details.get('editor_fit') or {}).get('vanilla')


def fix_w3i(b, sobe=False):
    new, report, tail = _fix_w3i(b)
    if sobe:
        new, report = raise_w3i(new, report)
    return new, report, tail


W3I_RAISED_TO = 31
W3I_GDV_TFT = 1
W3I_MODES = 3


def raise_w3i(b, report):
    try:
        m = w3i.parse(b)
    except Exception:
        return b, report
    v = m['version']
    if v >= W3I_RAISED_TO:
        return b, report
    n_players = [(p['number'], p['type'], p['race'], p['fixed_start']) for p in m['players']]
    m['supported_modes'] = W3I_MODES
    m['game_data_version'] = W3I_GDV_TFT
    new = w3i.write(m, version=W3I_RAISED_TO)
    m2 = w3i.parse(new)
    if (m2['version'] != W3I_RAISED_TO or m2['game_data_version'] != W3I_GDV_TFT or m2.get('_tail')
            or [(p['number'], p['type'], p['race'], p['fixed_start']) for p in m2['players']] != n_players
            or w3i.write(m2) != new):
        raise ValueError('w3i v%d -> v%d: the new one does not round-trip' % (v, W3I_RAISED_TO))
    return new, '%s; v%d -> v%d, game_data_version %d (TFT), supported_modes %d (%d -> %d B)' % (
        report, v, W3I_RAISED_TO, W3I_GDV_TFT, W3I_MODES, len(b), len(new))


def _fix_w3i(b):
    try:
        m = w3i.parse(b)
        if w3i.write(m) == b and not m.get('_tail'):
            return b, 'intact (read with an exact round trip)', False
    except Exception:
        m = None
    v = struct.unpack_from('<i', b, 0)[0]
    if m is None and v > KNOWN_W3I:
        return b, 'new_version %d (an editor newer than the reader): left as is' % v, False
    if b[-1:] == b'\xff':
        n = 4 if v >= 25 else 3
        new = b[:-1] + b'\x00' * (4 * n)
        try:
            m = w3i.parse(new)
            if w3i.write(m) == new and not m.get('_tail'):
                return (
                    new,
                    'the truncated tail (0xFF) became %d zero counters (%d -> %d B)' % (n, len(b), len(new)),
                    True,
                )
        except Exception:
            pass
    m, deviations = w3i.parse_tolerant(b)
    type0 = [p for p in m['players'] if p['type'] == 0]
    if type0:
        m['players'] = [p for p in m['players'] if p['type'] != 0]
    new = w3i.write(m)
    m2 = w3i.parse(new)
    if w3i.write(m2) != new or m2.get('_tail'):
        raise ValueError('w3i version %d: the rewritten file does not round-trip yet' % v)
    return (
        new,
        (
            'rewritten in the editor format (%s%s; %d -> %d B)'
            % (
                ', '.join(deviations) or 'no deviations',
                '; %d player(s) of type 0 removed' % len(type0) if type0 else '',
                len(b),
                len(new),
            )
        ),
        bool({'tail_ff', 'truncated_tail'} & set(deviations)),
    )


def empty_w3r():
    return struct.pack('<ii', 5, 0)


def empty_w3c():
    return struct.pack('<ii', 0, 0)


def empty_w3s(version_num=3):
    return struct.pack('<ii', version_num, 0)


def empty_mmp():
    return struct.pack('<ii', 0, 0)


def _game_is_132(b_w3i):
    if not b_w3i:
        return None
    try:
        gv = w3i.parse(b_w3i).get('game_version')
    except Exception:
        return None
    if not gv or len(gv) < 2:
        return None
    return (gv[0] * 100 + gv[1]) >= 132


def empty_units_doo(w3i_version=None, current=None, game_132=None):
    version_num, subversion, _skin = inflated_counts.units_layout(current, w3i_version, game_132)
    return b'W3do' + struct.pack('<iii', version_num, subversion, 0)


def single_category_wtg(fname='Map Script', index_=0):
    return (b'WTG!' + struct.pack('<ii', 7, 1) +
            struct.pack('<i', index_) + fname.encode('utf-8') + b'\x00' + struct.pack('<i', 0) +
            struct.pack('<ii', 2, 0) + struct.pack('<i', 0))


def wct(code, comment_text='', n_triggers=0):
    c = code.encode('latin-1')
    out = struct.pack('<i', 1) + comment_text.encode('utf-8') + b'\x00'
    out += (struct.pack('<i', len(c) + 1) + c + b'\x00') if c else struct.pack('<i', 0)
    return out + struct.pack('<i', n_triggers) + struct.pack('<i', 0) * n_triggers


def imp(name_list):
    out = struct.pack('<ii', 1, len(name_list))
    for n in name_list:
        out += b'\x0d' + n.encode('utf-8', 'surrogateescape') + b'\x00'
    return out


IMPORTED_FOLDER = 'war3mapImported\\'


def read_imp(b):
    return _read_imp(b)[:2]


def _read_imp(b):
    version_num, n = struct.unpack_from('<ii', b, 0)
    p, out = 8, []
    for _ in range(n):
        f = b.index(b'\0', p + 1)
        out.append((b[p], b[p + 1:f].decode('utf-8', 'surrogateescape')))
        p = f + 1
    return version_num, out, p


def missing_from_imp(b, imported):
    _version, hash_entries = read_imp(b)
    listed = set()
    for _mark, fname in hash_entries:
        fname = fname.replace('/', '\\').upper()
        listed.add(fname)
        listed.add(IMPORTED_FOLDER.upper() + fname)
    return [n for n in imported if n.replace('/', '\\').upper() not in listed]


def unnamed(a, name_list):
    comment = set()
    for n in list(name_list) + sorted(SPECIAL_FILES):
        r = a.find(n)
        if r:
            comment.add(r[1])
    out = {'models': 0, 'images': 0, 'others': 0}
    for bi in mpqnames.unnamed_blocks(a, comment):
        if not a.blocks[bi][2] or a.validate(bi)[0] != 'ok':
            continue
        begin_pos = (mpqnames.read_unnamed(a, bi, whole=False) or b'')[:4]
        out[
            'models' if begin_pos == b'MDLX' else 'images' if begin_pos in (b'BLP1', b'BLP2', b'DDS ') else 'others'
        ] += 1
    return out


def imp_with(b, missing_items):
    version_num, hash_entries, end_pos = _read_imp(b)
    return (
        struct.pack('<ii', version_num, len(hash_entries) + len(missing_items)) + b[8:end_pos] + imp(missing_items)[8:]
    )


RX_FUNCTION = re.compile(r'(?ms)^[ \t]*function[ \t]+(\w+)[ \t]+takes.*?^[ \t]*endfunction[ \t]*(?://[^\n]*)?$\n?')


class ScriptCutOff(ValueError):
    pass


def split_script(body_text):
    g = re.search(r'(?ms)\A(.*?)^[ \t]*globals[ \t]*\n(.*?)^[ \t]*endglobals[ \t]*\n', body_text)
    if not g and not re.search(r'(?m)^[ \t]*globals\b', body_text):
        globals_block, rest = '', body_text
    elif not g or g.group(1).strip():
        raise ValueError(
            'the script does not start with the globals block (%r comes before it)' % (g.group(1)[:80] if g else '?')
        )
    else:
        globals_block = g.group(2)
        rest = body_text[g.end():]
    bodies = {}
    for fname in ('main', 'config'):
        ms = [m for m in RX_FUNCTION.finditer(rest) if m.group(1) == fname]
        if not ms:
            signatures = list(re.finditer(r'(?m)^[ \t]*function[ \t]+%s[ \t]+takes' % fname, rest))
            if not signatures or not re.search(r'(?m)^[ \t]*endfunction\b', rest[signatures[-1].end():]):
                raise ScriptCutOff('function %s: the script ends before it' % fname)
        if len(ms) != 1:
            raise ValueError('function %s: %d definitions' % (fname, len(ms)))
        m = ms[0]
        line_list = m.group(0).split('\n')
        if not re.match(r'^[ \t]*function[ \t]+%s[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*(?://.*)?$'
                        % fname, line_list[0]):
            raise ValueError('function %s with an unexpected signature: %r' % (fname, line_list[0]))
        body = '\n'.join(line_list[1:])
        body = body[:body.rstrip().rfind('endfunction')]
        bodies[fname] = body
        rest = rest[:m.start()] + rest[m.end():]
    return globals_block, rest, bodies['main'], bodies['config']


RX_LEADING_COMMENT = re.compile(
    r'(?:\ufeff|\u00ef\u00bb\u00bf)?(?:[ \t]*(?://[^\n]*|(?:constant[ \t]+)?native[ \t][^\n]*|type[ \t][^\n]*)?\n)*'
)


SKELETON_NAMES = (r'InitGlobals', r'InitCustomTriggers', r'RunInitializationTriggers', r'InitCustomPlayerSlots',
                  r'InitCustomTeams', r'InitAllyPriorities', r'CreateAllUnits', r'CreateUnitsForPlayer\d+',
                  r'CreateNeutralHostile', r'CreateNeutralPassiveBuildings', r'CreateNeutralPassive',
                  r'CreatePlayerBuildings', r'CreatePlayerUnits', r'Unit\d+_DropItems', r'ItemTable\w*_DropItems',
                  r'CreateRegions', r'CreateCameras',
                  r'InitSounds', r'CreateAllDestructables', r'CreateAllItems', r'CreateBuildingsForPlayer\d+',
                  r'CreateNeutralHostileBuildings', r'Doodad\d+_DropItems', r'InitTechTree(?:_Player\d+)?',
                  r'InitUpgrades(?:_Player\d+)?')
RX_SKELETON = re.compile(r'\b(' + '|'.join(SKELETON_NAMES) + r')\b')
RX_DEFINE = re.compile(r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes')
SKELETON_PREFIX = 'devo_'


def skeleton_names(body_text):
    return sorted(n for n in set(RX_DEFINE.findall(body_text)) if RX_SKELETON.fullmatch(n))


def rename_skeleton(body_text, name_list=None):
    map_path = name_list if isinstance(name_list, dict) else skeleton_map(
        body_text, skeleton_names(body_text) if name_list is None else name_list)
    if not map_path:
        return body_text
    rx = re.compile(r'\b(' + '|'.join(re.escape(n) for n in sorted(map_path, key=len, reverse=True)) + r')\b')
    return rx.sub(lambda m: map_path[m.group(1)], body_text)


RX_LOCAL = re.compile(r'(?m)^[ \t]*local[ \t]+\w+[ \t]+(?:array[ \t]+)?(\w+)')
def skeleton_map(body_text, name_list):
    map_path = {}
    for n in name_list:
        k, new = 1, SKELETON_PREFIX + n
        while (new in body_text and re.search(r'\b%s\b' % re.escape(new), body_text)) or new in map_path.values():
            k += 1
            new = 'devo%d_%s' % (k, n)
        map_path[n] = new
    return map_path


def split_comment(body_text):
    m = RX_LEADING_COMMENT.match(body_text)
    return body_text[:m.end()], body_text[m.end():]


def custom_script(body_text, inject=True):
    prefix, body_text = split_comment(body_text)
    globals_block, functions, main, config = split_script(body_text)
    defined = skeleton_map(body_text, skeleton_names(body_text))
    functions, main, config = (rename_skeleton(functions, defined), rename_skeleton(main, defined),
                               rename_skeleton(config, defined))
    warning = jass_warning(main)
    block_entry = ('globals\n' + globals_block + 'endglobals\n') if globals_block.strip() else ''
    cs = (prefix + block_entry + functions + ('' if functions.endswith('\n') else '\n') +
          '//! inject main\n' + mark_dovjassinit(main) + warning + '//! endinject\n' +
          '//! inject config\n' + config + '//! endinject\n')
    if not inject:
        cs = prefix + block_entry + functions + ('' if functions.endswith('\n') else '\n') + EDITOR_JASS_NOTE
    assembled = (prefix + block_entry + functions + ('' if functions.endswith('\n') else '\n') +
                 'function main takes nothing returns nothing\n' + main + 'endfunction\n' +
                 'function config takes nothing returns nothing\n' + config + 'endfunction\n')
    return cs.replace('\n', CRLF), assembled


RX_INITBLIZZARD = re.compile(r'^[ \t]*call[ \t]+InitBlizzard[ \t]*\([ \t]*\)[ \t]*$', re.I | re.M)
DOVJASSINIT = '//! dovjassinit\n'


def mark_dovjassinit(main):
    if 'dovjassinit' in main:
        return main
    m = RX_INITBLIZZARD.search(main)
    if m:
        return main[:m.end()] + '\n' + DOVJASSINIT + main[m.end():].lstrip('\n')
    return DOVJASSINIT + main


EDITOR_CALLS = ('CreateAllUnits', 'CreateRegions', 'InitCustomTriggers', 'RunInitializationTriggers')


def jass_warning(main):
    called = set(m.group(1) for m in re.finditer(r'\bcall[ \t]+(?:devo_)?(\w+)[ \t]*\(', main))
    missing_items = [n for n in EDITOR_CALLS if n not in called]
    if missing_items:
        asks = ("A unit, region or trigger you add in the editor only runs\n"
                "// if main calls it: add %s at the end here (the editor generates those functions).\n"
                % ' and '.join('call %s()' % n for n in missing_items))
    else:
        asks = ("main already calls everything the editor generates (%s):\n"
                "// a unit, region or trigger you add in the editor runs without changing anything here.\n"
                % ', '.join(EDITOR_CALLS))
    return (
        "// The map's ORIGINAL main and config, through JassHelper (//! inject): saving from the World Editor with\n"
        "// JassHelper ENABLED builds the same script again. "
        + asks
        + "// The map's own copies of the functions the editor also generates (InitGlobals, CreateAllUnits, ...) are\n"
        "// prefixed with \"devo_\" here: two functions with the same name do not compile.\n"
    )


EDITOR_JASS_NOTE = (
    "// The map's main and config are the ones the World Editor writes (the same code), so there is no\n"
    "// //! inject here. The map's own copies of other functions the editor also generates keep the\n"
    "// \"devo_\" prefix: two functions with the same name do not compile.\n"
)
LUA_WARNING = (
    "-- The map's ORIGINAL script, whole, inside do ... end. When you save, the World Editor writes this custom script\n"
    "-- into war3map.lua and adds its own main() and config() after it; the local _ENV line at the end sends\n"
    "-- those to a separate table, so the game still runs the map's own main() and config(). A unit, region or\n"
    "-- trigger you add in the editor only runs if the map's main() calls it.\n"
)
ENV_LINE = 'local _ENV = setmetatable({}, {__index = _G})\n'


def custom_script_lua(body_text):
    return LUA_WARNING + 'do\n' + body_text + ('' if body_text.endswith('\n') else '\n') + 'end\n' + ENV_LINE


def compile_lua(code):
    try:
        from lupa import lua53
    except Exception:
        return 'no_lupa'
    L = lua53.LuaRuntime(register_eval=False)
    f = L.eval('function(s) local f, e = load(s, "=war3map.lua", "t") return e end')
    return f(code)


def _without_trailing_comment(ln):
    if '//' not in ln:
        return ln
    quoted = None
    i, n = 0, len(ln)
    while i < n:
        c = ln[i]
        if quoted:
            if c == '\\' and quoted == '"':
                i += 2
                continue
            if c == quoted:
                quoted = None
        elif c in '"\'':
            quoted = c
        elif c == '/' and ln.startswith('//', i):
            return ln[:i].rstrip()
        i += 1
    return ln


def _code(body_text):
    prefix, body_text = split_comment(body_text)
    line_list = [_without_trailing_comment(line.strip()) for line in body_text.split('\n')]
    code_part = [line for line in line_list if line.strip() and not line.strip().startswith('//')]
    globals_block, functions, current = [], [], None
    inside_globals = False
    for line in code_part:
        s = line.strip()
        if current is None and not inside_globals and re.match(r'^globals\b', s):
            inside_globals = True
            continue
        if inside_globals:
            if re.match(r'^endglobals\b', s):
                inside_globals = False
            else:
                globals_block.append(line)
            continue
        m = re.match(r'^(?:constant\s+)?function\s+(\w+)\s+takes\b', s)
        if m and current is None:
            current = (m.group(1), [line])
            continue
        if current is not None:
            current[1].append(line)
            if re.match(r'^endfunction\b', s):
                functions.append(current)
                current = None
            continue
        globals_block.append(line)
    return globals_block, functions


def same_code(assembled, original):
    g1, f1 = _code(assembled)
    g2, f2 = _code(original)
    end_pos = [f for f in f2 if f[0] in ('main', 'config')]
    end_pos.sort(key=lambda f: 0 if f[0] == 'main' else 1)
    return g1 == g2 and f1 == [f for f in f2 if f[0] not in ('main', 'config')] + end_pos


_skipped = []


def _warning(step_size, e, log):
    ln = '%s: %s: %s' % (step_size, type(e).__name__, e)
    log(ln)
    if ln not in _skipped:
        _skipped.append(ln)


def to_standard_script(body_text, b_w3i, log=print, doo=None, ref=None):
    try:
        from doctor.script import jass_normal
        from doctor.triggers import trigger_restore
    except ImportError:
        return body_text, None, None
    try:
        n_players = jass_normal.players_of(struct.unpack_from('<i', b_w3i, 8)[0]) if b_w3i else None
    except struct.error:
        n_players = None
    try:
        new, report = trigger_restore.standard_script(body_text, n_players, log, doo, ref)
        report['line_list'] = trigger_restore.optimizer_lines(report)
        return new, report, n_players
    except Exception as e:
        _warning('standard script', e, log)
        return body_text, None, n_players


def restore_triggers(
    body_text, is_lua, log=print, file_set=None, n_players=None, default_value=None, read_data=None, tgt=None
):
    try:
        from doctor.triggers import trigger_restore
    except ImportError:
        return None
    try:
        name_list = None
        if read_data is not None:
            try:
                from doctor.data import object_names
                name_list = lambda: object_names.names(read_data)
            except ImportError:
                name_list = None
        if tgt is None:
            r = trigger_restore.restore(body_text, 'lua' if is_lua else 'jass', log=log, editor_files=file_set,
                                        players=n_players, standard=default_value, object_names=name_list)
        else:
            r = trigger_restore.restore(
                body_text,
                'lua' if is_lua else 'jass',
                td=tgt['td'],
                log=log,
                editor_files=file_set,
                players=n_players,
                standard=default_value,
                object_names=name_list,
                ref_dir=tgt['ref'],
                editor=tgt['editor'],
                jasshelper=tgt['jasshelper_writing'],
                sound_labels=tgt['sound_label_map'],
            )
    except Exception as e:
        log('trigger_restore: %s: %s' % (type(e).__name__, e))
        return {'used': False, 'reason': 'failed: %s: %s' % (type(e).__name__, e)}, None, None, None
    if r is None:
        return None
    went_ok, reason, wtg_b, wct_b, header_text, rep, proof_results, summary = trigger_restore.outcome(r)
    as_text = rep.get('text', ())
    info = {
        'used': bool(went_ok and not reason),
        'reason': reason,
        'proof_results': proof_results,
        'gui': rep.get('gui', 0),
        'as_text': len(as_text) if isinstance(as_text, (list, tuple)) else as_text,
        'variable_count': rep.get('variables', 0),
        'custom_line_count': rep.get('custom_lines', 0),
        'clean_gui': rep.get('gui_clean', 0),
        'custom_only': rep.get('only_custom', 0),
        'helpers': list(rep.get('external_to_header') or []),
        'init_trigger_names': list(rep.get('init_triggers') or []),
        'names_obfuscated': bool(rep.get('obfuscated')),
        'disabled_triggers': len(rep.get('disabled') or ()),
        'object_globals': list(rep.get('object_globals_used') or []),
        'name_conflicts': list(rep.get('editor_name_conflicts') or []),
        'summary': list(summary),
    }
    if rep.get('editor_save') is not None:
        info['editor_fit'] = dict(rep['editor_save'])
    if not info['used'] and not info['reason']:
        info['reason'] = 'proofs: ' + ', '.join(k for k, ok in proof_results.items() if ok is False)
    return info, wtg_b, wct_b, header_text


COMPILED_SCRIPT = {'kkwe': 'kkmap.jc', 'j2b': 'war3map.bin'}
RX_PJASS_WHERE = re.compile(r'^.*?war3map\.j:\d+:\s*')
PJASS_RUNTIME_ONLY = ('is uninitialized', 'String literals over 1023 chars')


class ScriptNotRestored(ValueError):
    pass


RX_REAL_FUNCTION = re.compile(r'^\s*(?:constant\s+)?function\s+\w+\s+takes\b.*\breturns\s+real\s*$')
RX_INTEGER_RETURN = re.compile(r'^(\s*return\s+)(-?\d+)(\s*(?://.*)?)$')


def real_literal_return(body_text):
    line_list = body_text.split('\n')
    real, n = False, 0
    for i, txt_ln in enumerate(line_list):
        s = txt_ln.strip()
        if s.startswith('function ') or s.startswith('constant function '):
            real = bool(RX_REAL_FUNCTION.match(txt_ln))
        elif s.startswith('endfunction'):
            real = False
        elif real:
            m = RX_INTEGER_RETURN.match(txt_ln)
            if m:
                line_list[i] = '%s%s.0%s' % (m.group(1), m.group(2), m.group(3))
                n += 1
    return ('\n'.join(line_list), n) if n else (body_text, 0)


RX_SIGNATURE = r'(?m)^[ \t]*(?:constant[ \t]+)?%s[ \t]+%s[ \t]+takes[ \t]+(.*?)[ \t]+returns[ \t]+(\w+)'


def _signature(body_text, kind, fname):
    m = re.search(RX_SIGNATURE % (kind, re.escape(fname)), body_text)
    if not m:
        return None
    takes = m.group(1).strip()
    types = () if takes == 'nothing' else tuple(p.split()[0] for p in takes.split(',') if p.split())
    return types, m.group(2)


def clashing_functions(body_text, clashes, game):
    out = []
    for fname in clashes:
        mine = _signature(body_text, 'function', fname)
        if mine is None:
            continue
        theirs = _signature(game, 'native', fname) or _signature(game, 'function', fname)
        if theirs is not None and theirs != mine:
            out.append(fname)
    return out


def _pjass_check(body_text, clashes):
    try:
        from doctor.script import pjass
    except ImportError as e:
        return True, 'skipped: %s' % e
    exe = pjass.exe()
    if not os.path.isfile(exe):
        return True, 'skipped: no pjass at %s' % exe
    import tempfile
    tmp = tempfile.mkdtemp('', 'devos_map_doctor_pjass_')
    try:
        origin = os.path.join(tmp, 'script.j')
        with open(origin, 'wb') as f:
            f.write(body_text.encode('utf-8', 'surrogateescape'))
        ref = pjass.default_ref()
        r = pjass.run_action(
            [
                (os.path.join(ref, 'common.j'), 'common.j'),
                (os.path.join(ref, 'blizzard.j'), 'Blizzard.j'),
                (origin, 'war3map.j'),
            ],
            tmp=os.path.join(tmp, 'pjass'),
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.get('missing'):
        return True, 'skipped: no %s' % os.path.basename(r['missing'])
    error_list = [RX_PJASS_WHERE.sub('', line) for line in r['line_list'] if RX_PJASS_WHERE.match(line)]
    rx = re.compile(r'\b(%s)\b.*al+ready defined' % '|'.join(re.escape(c) for c in clashes)) if clashes else None
    others = [e for e in error_list if not (rx and rx.search(e))]
    others = [e for e in others if not any(s in e for s in PJASS_RUNTIME_ONLY)]
    return not others, 'rc=%s, %d error(s)%s' % (
        r['rc'],
        len(error_list),
        ': ' + '; '.join(others[:3]) if others else '',
    )


def script_restore(entry, output, kind, log=print, classic=False, aberto=None):
    body_text, details, compiled, j_name = decompiled_script(entry if aberto is None else aberto, kind, classic)
    clashes = [c for c in details['clashes'] if c not in (details.get('renamed') or [])]
    proof_renames = dict((n, 'devo_' + n) for n in details.get('proof_clashes') or [])
    checked_text = rename_skeleton(body_text, proof_renames) if proof_renames else body_text
    ok, details['pjass'] = _pjass_check(checked_text, clashes)
    if not ok:
        without_memory, done = memory_reforged(checked_text, log)
        if done:
            ok2, after_diag = _pjass_check(without_memory, clashes)
            if ok2:
                ok, details['pjass'] = True, '%s; all of them in the memory hacks the Reforged route replaces (%s)' % (
                    details['pjass'], after_diag)
                details['pjass_memory'] = done
    log('script back (%s): %d instructions, %d functions; %d global(s) renamed; pjass %s'
        % (kind, details['instructions'], details['functions'], len(details.get('renamed') or []), details['pjass']))
    for score in details.get('notes') or []:
        log('script back: %s' % score)
    if not ok:
        raise ScriptNotRestored(
            'the script came back, but the Reforged compiler (pjass) rejects it: %s' % details['pjass']
        )
    new = body_text.encode('utf-8', 'surrogateescape')
    shutil.copyfile(entry, output)
    no_slot = []
    mpqadd.add_files(output, [(j_name, new)], to_delete=[compiled], log=log, no_slot=no_slot)
    s = mpqread.Archive(output)
    if no_slot or s.read(j_name) != new or s.find(compiled):
        raise ScriptNotRestored('the new %s could not be written into the map' % j_name)
    details.update({'kind': kind, 'file_name': compiled, 'bytes': len(new)})
    return details


def decompiled_script(a, kind, classic=False, proof=True):
    try:
        from doctor.script import j2b
        from doctor.script import kkwe
        from doctor.script import kkwe_decompile
        from doctor.triggers import triggerdata
    except ImportError as e:
        raise ScriptNotRestored('the decompiler is not part of this build (%s)' % e)
    compiled = COMPILED_SCRIPT[kind]
    if not hasattr(a, 'read'):
        a = mpqread.Archive(a)
    if kind == 'kkwe':
        compiled = kkwe.file_in_map(a) or compiled
    j_name = 'war3map.j' if a.find('war3map.j') else 'scripts\\war3map.j'
    try:
        shell = a.read(j_name) or b''
        data_bytes = a.read(compiled)
    except Exception as e:
        raise ScriptNotRestored('%s cannot be read (%s)' % (compiled, e))
    if not data_bytes:
        raise ScriptNotRestored('%s is missing or empty' % compiled)
    common, blizzard = triggerdata.game_script('common.j'), triggerdata.game_script('blizzard.j')
    if not common or not blizzard:
        raise ScriptNotRestored(
            'the game scripts (common.j and blizzard.j) could not be read: the decompiler takes the '
            'signature of every native from them, so Warcraft III has to be installed'
        )
    try:
        if kind == 'j2b':
            from doctor.script import j2b_calls
            bc = j2b.bytecode(data_bytes, reference=j2b_calls.reference_texts(common, blizzard, shell))
            map_own = shell.decode('utf-8', 'surrogateescape')
        else:
            bc = kkwe.bytecode(data_bytes)
            map_own = ''
        body_text, details = kkwe_decompile.recover(bc, common, blizzard, None, map_own, no_clash=True,
                                                    classic_reals=classic, proof=proof)
    except kkwe_decompile.DecompileError as e:
        raise ScriptNotRestored(str(e))
    except OSError as e:
        raise ScriptNotRestored('a file of the decompiler is missing (%s)' % e)
    except (ValueError, struct.error, IndexError) as e:
        raise ScriptNotRestored('%s is not in the format this tool reads (%s)' % (compiled, e))
    rename_items = details.get('global_clashes') or []
    if rename_items:
        body_text = rename_skeleton(body_text, rename_items)
        details['renamed'] = list(rename_items)
    functions = clashing_functions(body_text, details.get('clashes') or [], common + '\n' + blizzard)
    if functions and classic:
        details['proof_clashes'] = functions
    elif functions:
        body_text = rename_skeleton(body_text, dict((n, 'devo_' + n) for n in functions))
        details['renamed'] = list(details.get('renamed') or []) + functions
        details['renamed_functions'] = functions
    from doctor.port import return_fixes
    body_text, info = return_fixes.applies(body_text)
    details['real_returns'] = info['real_blocks']
    details['return_fixes'] = info
    details['origins'] = dict(details.get('origins') or {})
    return body_text, details, compiled, j_name


def texts_back(entry, output, log=print, aberto=None):
    from doctor.port import text_table
    a = aberto if aberto is not None else mpqread.Archive(entry)
    j_name = 'war3map.j' if a.find('war3map.j') else 'scripts\\war3map.j'
    raw_bytes = a.read(j_name) or b''
    body_text = raw_bytes.decode('latin-1')
    if not text_table.detect(body_text):
        return None
    try:
        new, info = text_table.prepare(body_text, entry)
    except text_table.TableError as e:
        raise ScriptNotRestored('the texts the platform DLL fills in could not be read back: %s' % e)
    new = new.encode('latin-1')
    shutil.copyfile(entry, output)
    no_slot = []
    mpqadd.add_files(output, [(j_name, new)], log=log, no_slot=no_slot)
    if no_slot or mpqread.Archive(output).read(j_name) != new:
        raise ScriptNotRestored('the new %s could not be written into the map' % j_name)
    log('texts back: %d text(s) and %d constant(s) from table %s' % (info['str_swaps'], info['int_swaps'],
                                                                     info['hashtable']))
    return {'hashtable': info['hashtable'], 'texts': info['str_swaps'], 'w3p_constants': info['int_swaps'],
            'cut_texts': info['cut_texts'], 'bytes': len(new)}


EDITOR_FILE_NAMES = ('war3map.w3i', 'war3map.w3r', 'war3map.w3c', 'war3map.w3s', 'war3mapUnits.doo', 'war3map.doo',
                     'war3map.w3e', 'war3map.w3u', 'war3mapSkin.w3u', 'war3map.w3t', 'war3mapSkin.w3t',
                     'war3map.w3a', 'war3mapSkin.w3a', 'war3map.w3b', 'war3mapSkin.w3b')


def _without_text(fname):
    return re.compile(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*|\b%s\b' % re.escape(fname))


def _typecasts(line_list, specs, candidates):
    body_text = '\n'.join(line_list)
    vectors = set(
        m.group(1) for m in re.finditer(r'(?m)^[ \t]*(?:constant[ \t]+)?\w+[ \t]+array[ \t]+(\w+)', body_text)
    )
    out = set()
    for fname in sorted(candidates & vectors):
        inside = set()
        for _f, f_start, f_end, parameters, local_vars in specs:
            if fname in parameters or fname in local_vars:
                inside.update(range(f_start - 1, min(f_end, len(line_list))))
        rx = _without_text(fname)
        decl = re.compile(r'^[ \t]*(?:constant[ \t]+)?\w+[ \t]+array[ \t]+%s\b' % re.escape(fname))
        for i, ln in enumerate(line_list):
            if i in inside or fname not in ln or decl.match(ln):
                continue
            if any(m.group(0) == fname and not ln[m.end():].lstrip().startswith('[') for m in rx.finditer(ln)):
                out.add(fname)
                break
    return out


def locals_without_clash(body_text, log=print, kept=None):
    try:
        from doctor.script import jass_ast
        tree = jass_ast.parse(body_text)
    except Exception as e:
        log('locals without clash: the script does not parse (%s: %s)' % (type(e).__name__, e))
        return body_text, []
    name_list = jass_ast.declared_names(tree)
    line_list = body_text.split('\n')
    specs = list(jass_ast.function_specs(tree))
    name_conflicts = set(
        n for _f, _i, _e, parameters, local_vars in specs for n in list(parameters) + list(local_vars) if n in name_list
    )
    typecast = _typecasts(line_list, specs, name_conflicts) if name_conflicts else set()
    replacements = []
    for f_name, f_start, f_end, parameters, local_vars in specs:
        decl = list(parameters) + list(local_vars)
        bad_ones = sorted(set(n for n in decl if n in name_list))
        if not bad_ones:
            continue
        in_use = set(decl) | name_list
        for old in bad_ones:
            if old in typecast:
                if kept is not None:
                    kept.append((f_name, old))
                continue
            new, k = old + '_l', 2
            while new in in_use:
                new, k = '%s_l%d' % (old, k), k + 1
            in_use.add(new)
            rx = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*|(?<!function )\b%s\b(?!\s*\()' % re.escape(old))
            for i in range(f_start - 1, min(f_end, len(line_list))):
                line_list[i] = rx.sub(lambda m: new if m.group(0) == old else m.group(0), line_list[i])
            replacements.append((f_name, old, new))
    return '\n'.join(line_list), replacements


def memory_reforged(body_text, log=print):
    try:
        from doctor.port import lbkkapi
        from doctor.port import memory_hacks
        new, info = memory_hacks.applies(body_text, lbkkapi.read_reference(), equivalents=True, neutralize=True)
    except Exception as e:
        log('memory hacks: not checked (%s: %s)' % (type(e).__name__, e))
        return body_text, {}
    bridge = info.get('bridge') or {}
    done = {'arrays': sum(info['arrays'].values()), 'names': sorted(info['arrays'])[:10],
            'codes': len(info['codes']), 'neutral': len(info['neutrals']) + len(bridge.get('neutral_expr') or []),
            'casts': len(info['conversions']), 'effects': len(info['effects'])}
    if new == body_text or not any(v for k, v in done.items() if k != 'names'):
        return body_text, {}
    return new, done


RX_DECLARED_NATIVE = re.compile(r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+([A-Za-z]\w*)')


def natives_outside_game(body_text):
    try:
        from doctor.fix import editor_version
        game = editor_version.game_names(None)
    except Exception:
        return []
    return sorted(set(RX_DECLARED_NATIVE.findall(body_text or '')) - set(game))


PRAGMA_ON, PRAGMA_OFF ='//# +nosemanticerror', '//# -nosemanticerror'


def typecast_for_jasshelper(body_text, kept, compiled=False):
    done = {'decoys': [], 'marked': []}
    if not kept:
        return body_text, done
    try:
        from doctor.script import jass_ast
        specs = list(jass_ast.function_specs(jass_ast.parse(body_text)))
    except Exception:
        return body_text, done
    line_list = body_text.split('\n')
    plain_globals = set()
    for blk in re.finditer(r'(?ms)^[ \t]*globals\b(.*?)^[ \t]*endglobals\b', body_text):
        for m in re.finditer(r'(?m)^[ \t]*(?:constant[ \t]+)?(\w+)[ \t]+(\w+)', blk.group(1)):
            if m.group(1) != 'array' and m.group(2) != 'array':
                plain_globals.add(m.group(2))
    vectors = sorted(set(n for _f, n in kept))
    declare = dict((n, set(f for f, v in kept if v == n)) for n in vectors)
    after_diag, before = {}, {}
    accepted, rejected_arrays = [], []
    for fname in vectors:
        isca = fname[3:] if fname.startswith('l__') else None
        owners = [s for s in specs if s[0] in declare[fname]]
        if (
            not isca
            or isca not in plain_globals
            or not owners
            or any(
                isca in local_vars or isca in parameters or fname in parameters
                for _f, _i, _e, parameters, local_vars in owners
            )
        ):
            rejected_arrays.append(fname)
        else:
            accepted.append(fname)
    blocked_readers = set()
    for fname in rejected_arrays:
        rx = _without_text(fname)
        for f_name, f_start, f_end, parameters, local_vars in specs:
            if f_name in declare[fname] or fname in parameters or fname in local_vars:
                continue
            if any(m.group(0) == fname and not line_list[i][m.end():].lstrip().startswith('[')
                   for i in range(f_start - 1, min(f_end, len(line_list))) for m in rx.finditer(line_list[i])):
                blocked_readers.add(f_name)
    for fname in accepted:
        isca = fname[3:]
        rx = _without_text(fname)
        for f_name, f_start, f_end, parameters, local_vars in specs:
            body = range(f_start - 1, min(f_end, len(line_list)))
            if f_name in declare[fname]:
                if compiled:
                    continue
                for i in body:
                    line_list[i] = rx.sub(lambda m: isca if m.group(0) == fname else m.group(0), line_list[i])
                done['decoys'].append((f_name, isca))
            elif fname not in parameters and fname not in local_vars:
                reads_without_index = any(m.group(0) == fname and not line_list[i][m.end():].lstrip().startswith('[')
                                          for i in body for m in rx.finditer(line_list[i]))
                if not reads_without_index or f_name in done['marked'] or f_name in blocked_readers:
                    continue
                begin, end_pos = f_start - 1, min(f_end, len(line_list)) - 1
                if begin > 0 and line_list[begin - 1].strip() == PRAGMA_ON:
                    continue
                cr = '\r' if line_list[begin].endswith('\r') else ''
                before.setdefault(begin, []).append(PRAGMA_ON + cr)
                after_diag.setdefault(end_pos, []).append(
                    PRAGMA_OFF + ('\r' if line_list[end_pos].endswith('\r') else '')
                )
                done['marked'].append(f_name)
    if not after_diag and not before and not done['decoys']:
        return body_text, done
    out = []
    for i, ln in enumerate(line_list):
        out.extend(before.get(i, ()))
        out.append(ln)
        out.extend(after_diag.get(i, ()))
    return '\n'.join(out), done


def fit_to_editor(header_text, file_set, original, log=print, tgt=None):
    try:
        from doctor.triggers import editor_render
        from doctor.triggers import triggerdata
    except ImportError:
        return None
    try:
        if tgt is not None:
            td = tgt['td']
            return editor_render.outcome(editor_render.fit(header_text, file_set, td, original=original, log=log,
                                                           editor=tgt['editor'], ref_dir=tgt['ref'],
                                                           jasshelper=tgt['jasshelper_writing'],
                                                           sound_labels=tgt['sound_label_map']), td)
        td = triggerdata.load()
        return editor_render.outcome(editor_render.fit(header_text, file_set, td, original=original, log=log), td)
    except Exception as e:
        _warning('editor_render', e, log)
        return None


def prepare(entry, output, extra_names=(), log=print, method='attach', safe_units=True, extra_ids=(),
            options=None, version_num=None, aberto=None):
    def step_on(hash_key):
        return options is None or options.get(hash_key, True) is not False
    del _skipped[:]
    a = aberto if aberto is not None else mpqread.Archive(entry)
    details = {}
    tgt = target_editor(version_num)
    if tgt is not None:
        details['editor_target'] = check_version(a, tgt)
    b_w3i = a.read('war3map.w3i')
    new_w3i, details['w3i'], details['w3i_tail'] = fix_w3i(b_w3i, sobe=tgt is None)
    w3i_era = _fix_w3i(b_w3i)[0]
    details['w3i_raised'] = new_w3i != w3i_era
    try:
        lang = w3i.parse(new_w3i).get('script_language')
    except Exception:
        lang = None
    is_lua = bool(a.find('war3map.lua')) and (lang == 1 or not (a.find('war3map.j') or a.find('scripts\\war3map.j')))
    details['lua'] = is_lua
    if is_lua:
        j_source = 'war3map.lua'
    else:
        j_source = 'war3map.j' if a.find('war3map.j') else 'scripts\\war3map.j'
    raw_bytes = a.read(j_source)
    if raw_bytes is None:
        raise ValueError('the map has no war3map.j (nor scripts\\war3map.j, nor war3map.lua)')
    map_raw = raw_bytes
    if is_lua:
        from doctor.script import lua_fuscator
        _plaintext, _rf = lua_fuscator.peel(raw_bytes)
        details['lua_fuscator'] = dict(
            (k, _rf.get(k)) for k in ('ok', 'family', 'layers', 'renamed_locals', 'notes', 'error')
        )
        if _rf.get('ok'):
            raw_bytes = _plaintext
        elif _rf.get('error'):
            _skipped.append('%s: %s' % ('lua_fuscator', _rf['error']))
    body_text = raw_bytes.decode('latin-1').replace('\r\n', '\n').replace('\r', '\n')
    details['good'] = body_text.startswith('\xef\xbb\xbf')
    if details['good']:
        body_text = body_text[3:]
    default_value, details['n_players'] = None, None
    if not is_lua:
        with job_progress.stage('default_value'):
            body_text, default_value, details['n_players'] = to_standard_script(body_text, b_w3i, log,
                                                             a.read('war3map.doo') if a.find('war3map.doo') else None,
                                                             tgt['ref'] if tgt is not None else None)
        details['optimizer'] = default_value
        if tgt is not None:
            details['kept_locals'] = []
            body_text, details['renamed_locals'] = locals_without_clash(body_text, log, kept=details['kept_locals'])
            body_text, details['typecast_jasshelper'] = typecast_for_jasshelper(body_text, details['kept_locals'])
            from doctor.fix import editor_version
            body_text, details['jassnative'] = editor_version.without_jassnative_mark(body_text)
        else:
            body_text, details['memory_hacks'] = memory_reforged(body_text, log)
            details['declared_platform_natives'] = natives_outside_game(body_text)
            details['kept_locals'] = []
            body_text, details['renamed_locals'] = locals_without_clash(body_text, log, kept=details['kept_locals'])
    if not is_lua:
        try:
            from doctor.translation import grt_text
            _t8 = body_text.encode('latin-1').decode('utf-8', 'surrogateescape')
            _d8, _i8 = grt_text.dobra(_t8)
            _n8 = sum(u for _e, u in _i8['vectors'].values()) + _i8['folded']
            if _n8:
                body_text = _d8.encode('utf-8', 'surrogateescape').decode('latin-1')
                details['split_text'] = {'piece_list': _n8, 'joined': _i8['joined'],
                                         'remaining_count': sum(_i8.get('vectors_left', {}).values())}
        except Exception as e:
            _warning('grt_text', e, log)
        try:
            from doctor.translation import grt_text
            body_text, _g8 = grt_text.fold_globals(body_text)
            if _g8['readings']:
                details['global_texts'] = _g8
        except Exception as e:
            _warning('grt_text', e, log)
        if step_on('readable_names'):
            try:
                from doctor.fix import readable_names
                body_text, _r8 = readable_names.renomeia(body_text)
                if _r8['status'] == 'done':
                    details['readable_names'] = dict((k, v) for k, v in _r8.items() if k != 'map_path')
            except Exception as e:
                _warning('readable_names', e, log)
    expected_len = body_text
    counts = inflated_counts.analyze_map(a)
    broken = dict((x['file_name'], x) for x in counts)
    details['count'] = []
    trigger_list = bool(set(broken) & {'war3map.wtg', 'war3map.wct'}) or \
        not (a.find('war3map.wtg') and a.find('war3map.wct'))
    if not trigger_list:
        try:
            reason = wtg_triggers.needs_regeneration(a.read('war3map.wtg'), tgt['arities'] if tgt else None,
                                                     wtg_triggers.CLASSIC_LIMIT if tgt else None) or (
                details['editor_target']['regenerate'] if tgt else None)
        except Exception:
            reason = None
        if reason:
            trigger_list = True
            details['regenerated_triggers'] = reason
    name_list = set(n for n in extra_names if a.find(n))
    lf = a.read('(listfile)') or b''
    name_list.update(n.strip() for n in lf.decode('utf-8', 'surrogateescape').splitlines()
                     if n.strip() and a.find(n.strip()))
    imported = sorted((n for n in name_list if n.lower() not in {x.lower() for x in SPECIAL_FILES}
                       and not RX_NATIVE.match(n.split('\\')[-1])),
                      key=lambda n: (n.lower(), n))
    engine = []
    for t in (ENGINE_TEXTURES if tgt is None else ()):
        try:
            if a.find(t) and jpeg_flat.blp_is_white(a.read(t) or b''):
                engine.append(t)
        except Exception as e:
            _warning(t, e, log)
    if engine:
        left_out = set(x.lower() for x in engine)
        name_list = set(n for n in name_list if n.lower() not in left_out)
        imported = [n for n in imported if n.lower() not in left_out]
        details['engine_textures'] = engine
    new_ones = {}
    missing_items = []
    replacements = {} if new_w3i == b_w3i else {'war3map.w3i': new_w3i}
    try:
        skin_files = {} if tgt is not None else skin_split.split(dict(
            (n, a.read(n)) for n in ('war3map.w3u', 'war3map.w3t', 'war3mapSkin.w3u', 'war3mapSkin.w3t') if a.find(n)))
    except Exception as e:
        skin_files = {}
        _warning('skin', e, log)
    for n in sorted(skin_files):
        if a.find(n):
            replacements[n] = skin_files[n]
        else:
            new_ones[n] = skin_files[n]
            missing_items.append(n)
    if skin_files:
        details['skin'] = sorted(n for n in skin_files if n.startswith('war3mapSkin'))
    if tgt is not None:
        details['textures_power_of_two'] = []
        bad_ones = []
        from doctor.fix import blp_check
        for n in imported:
            if not n.lower().endswith('.blp'):
                continue
            data_bytes = a.read(n) or b''
            if not is_blp(data_bytes):
                continue
            try:
                new_blp, blp_info = blp_check.power_of_two(data_bytes)
            except Exception as e:
                log('%s: %s' % (n, e))
                bad_ones.append((n, e))
                continue
            if new_blp is not None:
                replacements[n] = new_blp
                details['textures_power_of_two'].append((n, blp_info['from'], blp_info['to']))
        if bad_ones:
            _warning(bad_ones[0][0] if len(bad_ones) == 1 else '%s (+%d)' % (bad_ones[0][0], len(bad_ones) - 1),
                     bad_ones[0][1], lambda *_a: None)
    try:
        w3i_version = struct.unpack_from('<i', w3i_era, 0)[0] if w3i_era else None
    except struct.error:
        w3i_version = None
    try:
        editor_w3i = w3i.parse(w3i_era).get('editor_version')
    except Exception:
        editor_w3i = None
    context = {'w3i': w3i_version, 'game_132': _game_is_132(w3i_era), 'mpq': a,
               'safe_units': safe_units, 'editor_w3i': editor_w3i, 'file_set': replacements}
    if tgt is not None:
        context['w3s_version'] = tgt['w3s']
    context['editor_reforged'] = tgt is None
    try:
        _bd = a.read('war3map.doo')
        _game = (doodads.game_ids(version_num=tgt['base']) if tgt is not None else doodads.game_ids()) \
            if _bd else set()
        if _bd and _game:
            _definidos = doodads.defined_ids(a) | set(extra_ids)
            _valid = _game | doodads.map_ids(a) | _definidos
            if _valid:
                _valid = doodads.drop_legacy(_valid, _game | _definidos)
                _placed = set(doodads.ids(_bd))
                _bd, _renamed = doodads.rename_ids(_bd, _valid)
                if _renamed:
                    replacements['war3map.doo'] = _bd
                    details['renamed_doodads'] = [
                        {'from_': v.decode('latin-1'), 'new_value': n.decode('latin-1'), 'n': k} for v, n, k in _renamed
                    ]
                _object_files, _parents, _stayed = doodads.rename_parents(
                    dict((n, a.read(n)) for n in doodads.DOODAD_OBJECT_FILES if a.find(n)), _valid, _placed)
                replacements.update(_object_files)
                if _parents:
                    details['doodad_parents_renamed'] = [
                        {'file_name': n, 'table': t, 'from_': v, 'new_value': p, 'object_data': o}
                        for n, t, v, p, o in _parents
                    ]
                if _stayed:
                    details['doodad_parents_kept'] = [{'file_name': n, 'from_': v, 'reason': m} for n, v, m in _stayed]
                _new_doo, _bad = doodads.without_invalid_ids(_bd, _valid)
                if _bad:
                    replacements['war3map.doo'] = _new_doo
                    details['doodads'] = [{'id': k.decode('latin-1'), 'n': v} for k, v in _bad]
                    details['doodads_outside'] = sum(v for _k, v in _bad)
    except Exception as e:
        _warning('war3map.doo', e, log)
    try:
        _duplicates, details['duplicate_textures'] = (
            duplicate_textures.make_distinct(a, sorted(name_list, key=lambda n: (n.lower(), n)))
            if tgt is None and (options or {}).get('duplicate_textures') is True
            else ({}, [])
        )
        replacements.update(_duplicates)
    except Exception as e:
        details['duplicate_textures'] = []
        _warning('identical textures', e, log)
    EMPTY_FILES = {'war3map.w3r': empty_w3r, 'war3map.w3c': empty_w3c, 'war3map.mmp': empty_mmp,
                   'war3map.w3s': empty_w3s if tgt is None else (lambda: empty_w3s(tgt['w3s']))}

    def empty_file(fname, b):
        if fname == 'war3mapUnits.doo':
            return empty_units_doo(context.get('w3i'), b, context.get('game_132'))
        return EMPTY_FILES[fname]()

    for fname in sorted(n for n in broken if n not in ('war3map.wtg', 'war3map.wct')):
        data_bytes, done = inflated_counts.fixable(fname, a.read(fname), script=body_text,
                                                   context=dict(context, current=a.read(fname)))
        if data_bytes is None and broken[fname]['reason'] == inflated_counts.EMPTY and \
                (fname in EMPTY_FILES or fname == 'war3mapUnits.doo'):
            data_bytes, done = empty_file(fname, a.read(fname)), {
                'file_name': fname, 'declared': None, 'read_count': 0, 'new': 0, 'from_script': False,
                'reason': inflated_counts.EMPTY, 'report': '%s: empty (not even the header)' % fname}
        if data_bytes is None:
            continue
        replacements[fname] = data_bytes
        details['count'].append(done)
    for n in ('war3map.w3s', 'war3map.w3r', 'war3map.w3c', 'war3mapUnits.doo'):
        if n in replacements:
            continue
        present = inflated_counts.count_in_file(n, a)
        done = inflated_counts.fix_from_script(n, body_text, context=dict(context, current=a.read(n))) \
            if step_on('script_objects') else None
        if done and done[1]['new'] and (not a.find(n) or present is None or done[1]['new'] > present):
            data_bytes, info = done
            info['reason'] = 'was_missing' if not a.find(n) else ('empty' if present == 0 else 'missing_objects')
            info['in_file'] = present
            if a.find(n):
                replacements[n] = data_bytes
            else:
                new_ones[n] = data_bytes
                missing_items.append(n)
            details['count'].append(info)
            continue
        if n == 'war3mapUnits.doo' and a.find(n) and step_on('script_objects'):
            done = inflated_counts.update_units_doo(a.read(n), body_text, context=dict(context, current=a.read(n)))
            if done:
                replacements[n] = done[0]
                details['count'].append(done[1])
                continue
        if not a.find(n) and n != 'war3map.w3s':
            new_ones[n] = empty_file(n, None)
            missing_items.append(n)
    for info in details['count']:
        where = replacements if 'war3map.w3r' in replacements else new_ones
        if info.get('file_name') == 'war3map.w3r' and info.get('from_script') and 'war3map.w3r' in where:
            w3s_final = replacements.get('war3map.w3s', new_ones.get('war3map.w3s', a.read('war3map.w3s')))
            where['war3map.w3r'], info['sounds_dropped'] = inflated_counts.w3r_without_outside_sounds(
                where['war3map.w3r'], w3s_final
            )
    editor_file_set = {}
    for n in EDITOR_FILE_NAMES:
        data_bytes = replacements.get(n, new_ones.get(n))
        if data_bytes is None and a.find(n):
            data_bytes = a.read(n)
        if data_bytes is not None:
            editor_file_set[n] = data_bytes
    lua_error = None
    fit_wtg = None
    def read_file(fname):
        data_bytes = replacements.get(fname, new_ones.get(fname))
        return data_bytes if data_bytes is not None else (a.read(fname) if a.find(fname) else None)

    restoration = None
    if trigger_list and step_on('gui_triggers'):
        with job_progress.stage('trigger_list'):
            restoration = (
                restore_triggers(raw_bytes[3:] if details['good'] else raw_bytes, is_lua, log, editor_file_set)
                if is_lua
                else restore_triggers(
                    body_text.encode('latin-1'),
                    is_lua,
                    log,
                    editor_file_set,
                    details['n_players'],
                    default_value,
                    read_file,
                    tgt,
                )
            )
    restored = restoration is not None and restoration[0].get('used', False)
    if restoration is not None:
        details['restoration'] = restoration[0]
    if trigger_list and restored:
        cs, assembled = restoration[3], expected_len
        if is_lua:
            lua_error = compile_lua(cs)
        details['script'] = ('%s, %d B; the triggers restored in the editor: %d as GUI, %d as text, %d variables; the '
                             'header (the script without them) in the custom script' % (
                             j_source, len(raw_bytes), restoration[0]['gui'], restoration[0]['as_text'],
                             restoration[0]['variable_count']))
    elif trigger_list and is_lua:
        cs, assembled = custom_script_lua(body_text), body_text
        lua_error = compile_lua(cs)
        details['script'] = (
            '%s, %d B (Lua): the whole script in the custom script, in `do ... end`, and the `local _ENV` at the end; '
            'compiles in Lua 5.3: %s'
            % (
                j_source,
                len(raw_bytes),
                'yes'
                if lua_error is None
                else 'not verified (without lupa)'
                if lua_error == 'no_lupa'
                else 'NO (%s)' % lua_error,
            )
        )
    elif trigger_list:
        expected_len = rename_skeleton(body_text)
        cs, assembled = custom_script(body_text)
        renamed = len(skeleton_names(body_text))
        details['script'] = (
            '%s, %d B; the %d names the editor skeleton also defines were prefixed with `%s` (without that, the '
            'JassHelper refuses to compile: "Function redeclared: InitGlobals"); the script built by '
            'JassHelper is %s the original'
            % (
                j_source,
                len(raw_bytes),
                renamed,
                SKELETON_PREFIX,
                'IDENTICAL to'
                if assembled == expected_len
                else 'the SAME CODE as (only the comments move around)'
                if same_code(assembled, expected_len)
                else 'DIFFERENT from',
            )
        )
        adjustment = fit_to_editor(expected_len, editor_file_set, body_text, log, tgt)
        if adjustment is not None:
            details['editor_fit'] = adjustment[6]
            if adjustment[0]:
                cs, assembled, fit_wtg = custom_script(adjustment[2], adjustment[3])[0], expected_len, adjustment[4]
                details['script'] += (
                    '; fitted to the editor (%s): %d globals and %d functions stay with it, proven by '
                    'pjass and by the functions the game runs'
                    % (adjustment[1], len(adjustment[6]['dropped']), len(adjustment[6]['replaced']))
                )
    else:
        cs, assembled = None, body_text
        details['script'] = '%s, %d B; the map already has war3map.wtg and war3map.wct: its own are kept' % (
            j_source,
            len(raw_bytes),
        )
        details.pop('typecast_jasshelper', None)
        details.pop('global_texts', None)
    details['replaced'] = []
    if trigger_list:
        if restored:
            pair = (('war3map.wtg', restoration[1]), ('war3map.wct', restoration[2]))
        else:
            from doctor.triggers import wtg as _wtg
            cs_wct = _wtg.double_percents(cs) if tgt is None and not is_lua else cs
            pair = (('war3map.wtg', fit_wtg or single_category_wtg()),
                    ('war3map.wct', wct(cs_wct.replace('\r\n', '\n').replace('\n', CRLF),
                                        n_triggers=1 if fit_wtg else 0)))
        for n, data_bytes in pair:
            if a.find(n):
                replacements[n] = data_bytes
                details['replaced'].append(n)
            else:
                new_ones[n] = data_bytes
                missing_items.append(n)
        for fname in sorted(set(broken) & {'war3map.wtg', 'war3map.wct'}):
            details['count'].append(
                {
                    'file_name': fname,
                    'declared': broken[fname]['declared'],
                    'read_count': broken[fname]['read_count'],
                    'new': None,
                    'from_script': True,
                    'reason': broken[fname]['reason'],
                    'pair': True,
                    'report': ('%s: the wtg/wct pair regenerated, with the map script in the custom script' % fname),
                }
            )
    else:
        details['wct'] = 'the map already has war3map.wtg and war3map.wct: keeping its own'
    if not a.find('war3map.imp'):
        new_ones['war3map.imp'] = imp(imported)
        missing_items.append('war3map.imp')
    else:
        b_imp = a.read('war3map.imp') or b''
        try:
            outside = missing_from_imp(b_imp, imported)
            new_imp = imp_with(b_imp, outside) if outside else None
        except Exception as e:
            _warning('war3map.imp', e, log)
            outside, new_imp = list(imported), imp(imported)
        if new_imp is not None:
            replacements['war3map.imp'] = new_imp
            details['imp_added'] = len(outside)
    try:
        details['unnamed'] = unnamed(a, name_list)
    except Exception as e:
        _warning('unnamed files', e, log)
    if tgt is not None:
        details['editor_target']['needs_jasshelper'] = needs_jasshelper(trigger_list, restored, restoration, details)
    if trigger_list and not is_lua and tgt is None:
        extra, changed = enable_jasshelper(a.read('war3mapExtra.txt') if a.find('war3mapExtra.txt') else b'')
        if changed:
            if a.find('war3mapExtra.txt'):
                replacements['war3mapExtra.txt'] = extra
                details['replaced'].append('war3mapExtra.txt')
            else:
                new_ones['war3mapExtra.txt'] = extra
                missing_items.append('war3mapExtra.txt')
            details['jasshelper'] = 'enabled in war3mapExtra.txt'
    removed = []
    output_script, final_script = j_source, raw_bytes
    if not is_lua and j_source != 'war3map.j':
        output_script = 'war3map.j'
        removed.append(j_source)
        details['script_at_root'] = j_source
    if (details.get('jassnative') or {}).get('removed'):
        from doctor.fix import editor_version
        without_mark = editor_version.without_jassnative_mark_bytes(raw_bytes)
        details['jassnative']['removed_from_script'] = without_mark is not None
        if without_mark is not None:
            final_script = without_mark
    if (details.get('renamed_locals') or details.get('kept_locals')) and not is_lua:
        kept_j = []
        new_j, renamed_done = locals_without_clash(final_script.decode('latin-1'), log, kept=kept_j)
        new_j, tc_j = typecast_for_jasshelper(new_j, kept_j, compiled=True)
        if renamed_done or tc_j['marked']:
            final_script = new_j.encode('latin-1')
        if renamed_done:
            details['locals_in_script'] = len(renamed_done)
    if output_script != j_source or final_script != map_raw:
        (replacements if a.find(output_script) else new_ones)[output_script] = final_script
    details['new_ones'] = missing_items
    details['imported'] = len(imported)
    left_out = set(n.lower() for n in removed)
    all_items = sorted(
        (n for n in name_list | set(new_ones) | set(replacements) if n.lower() not in left_out),
        key=lambda n: (n.lower(), n),
    )
    if method == 'rebuild':
        r = mpq_rebuild.rebuild(entry, output, all_items, replacements=replacements, new_ones=new_ones,
                                to_remove=['(attributes)'] + engine + removed, sector_shift=3, level=6, log=log)
    else:
        listfile = (CRLF.join(n for n in all_items if n not in ('(listfile)', '(attributes)')) + CRLF).encode(
            'utf-8', 'surrogateescape')
        replacements['(listfile)'] = listfile
        shutil.copyfile(entry, output)
        order = ('war3map.j', 'war3map.wtg', 'war3map.wct', 'war3map.imp', 'war3mapExtra.txt', '(listfile)',
                 'war3map.w3r', 'war3map.w3c', 'war3mapUnits.doo')
        combined = dict(replacements)
        combined.update(new_ones)
        free_slots = mpqdoctor.analyze_tables(a)['free_slots']
        tight = free_slots <= len(combined) + 1
        if tight:
            work_queue = sorted(combined.items(), key=lambda kv: (order.index(kv[0]) if kv[0] in order else len(order),
                                                                  kv[0].lower()))
        else:
            work_queue = sorted(replacements.items()) + sorted(new_ones.items())
        no_slot = []
        sz = mpqadd.add_files(
            output,
            work_queue,
            to_delete=(['(attributes)'] if a.find('(attributes)') else []) + engine + removed,
            fake_count=tight,
            no_slot=no_slot,
            log=log,
            grow=sorted((n for n in name_list if n.lower() not in left_out), key=lambda n: (n.lower(), n))
            if tight
            else None,
        )
        r = {'method': 'attach', 'byte_size': sz, 'attached': len(work_queue) - len(no_slot), 'error_list': [],
             'no_slot': no_slot, 'free_slots': free_slots}
        if no_slot:
            details['no_slot'] = no_slot
            essential = [n for n in no_slot if n in EDITOR_ESSENTIALS or (removed and n == output_script)]
            if essential:
                r['error_list'].append(
                    'the hash table of the map is full (%d entries, %d free) and there is no slot '
                    'for %s: without it the editor does not open the map (or loses the imported files on save)'
                    % (a.hash_n_read, free_slots, ', '.join(essential))
                )
    details['mpq'] = r
    s = mpqread.Archive(output)
    failures = []
    for n, d in list(new_ones.items()) + list(replacements.items()):
        if n in (r.get('no_slot') or ()):
            continue
        if s.read(n) != d:
            failures.append('%s: differs when read back' % n)
    if s.read(output_script) != final_script:
        failures.append('%s: the game script changed' % output_script)
    failures.extend('%s: still in the map' % n for n in engine + removed if s.find(n))
    try:
        w3i.parse(s.read('war3map.w3i'))
    except Exception as e:
        if not details['w3i'].startswith('new_version'):
            failures.append('w3i cannot be read: %s' % e)
    if assembled != expected_len and not same_code(assembled, expected_len):
        failures.append('the script JassHelper would build differs from the original')
    if lua_error not in (None, 'no_lupa'):
        failures.append('the Lua custom script does not compile: %s' % lua_error)
    details['failures'] = failures + list(r.get('error_list') or [])
    details['warnings'] = list(_skipped)
    return details, assembled
