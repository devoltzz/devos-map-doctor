# Tells whether a map runs on Warcraft III 3.0, from the problems measured on real maps.
import os
import re

from doctor.fix import unprotect
from doctor.script import jass_ast
from doctor.script import lua_ast
from doctor.mpq import map_context
from doctor.data import map_size
from doctor.models import model_check
from doctor.mpq import mpqread
from doctor.script import missing_natives
from doctor.fix import single_player


REF_30 = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref', '3.0'))
MAX_MAP = 512 * 1024 * 1024
PORT_FAMILY = getattr(missing_natives, 'PORT_FAMILY', 'JASS of the archive / of the port')
PLATFORM_FAMILIES = frozenset(lbl for lbl, rx in missing_natives.FAMILIES
                              if lbl != PORT_FAMILY and not rx.startswith('^Blz'))
KK_FAMILY = 'KK platform (KK*)'
RX_KK = re.compile(r'KK[A-Z]\w*\Z')
HIDDEN_NATIVES = frozenset((
    'BlzDeleteHeroAbility', 'BlzGetDestructableSkin', 'BlzGetHeroPrimaryStat', 'BlzGetHeroPrimaryStatById',
    'BlzGetHeroStat', 'BlzGetUnitArmorType', 'BlzGetUnitMovementType', 'BlzSetCameraGuardBand',
    'BlzSetDestructableSkin', 'BlzSetHeroPrimaryStat', 'BlzSetHeroStatEx', 'BlzSetUnitMovementType',
    'ClearStackedSound', 'ClearStackedSoundRect', 'DebugBreak', 'DialogSetAsync', 'GetPlayerStartLocationX',
    'GetPlayerStartLocationY', 'SetCinematicSceneWithSkinId', 'SetSoundFacialAnimationPlaybackMode', 'SetStackedSound',
    'SetStackedSoundRect'))
PROTECTIONS = ('fake_header', 'missing_hm3w', 'read_only', 'virtual_tables', 'sprotect', 'full_hash_table', 'alias',
               'fake_entries', 'fake_files', 'game_only_reads', 'script_decoy', 'locale_decoy',
               'scrambled_ids', 'sector512')
SEVERITIES = ('blocker', 'warning', 'info')
_REF = {}
_REFS = {}


def _version(version):
    if not version:
        return None
    from doctor.data import wc3_versions
    v = wc3_versions.normalize(version)
    if v is None:
        raise ValueError('unknown game version: %s (the Doctor knows %s and 3.0)' % (
            version, ', '.join(wc3_versions.versions())))
    if v in wc3_versions.REFORGED_OLD:
        raise ValueError('the check knows 3.0 and the classic games; for Reforged %s, port the map to it (port '
                         '--to=%s): its report lists what that game does not have' % (v, v))
    return None if v == wc3_versions.REFORGED else v


def _label(version):
    return 'Warcraft III %s' % version if version else '3.0'


def _nothing(*_a, **_k):
    pass


def _item(code, severity, text, fix, **data):
    out = {'code': code, 'severity': severity, 'text': text, 'fix': fix}
    if data:
        out['data'] = data
    return out


def _mb(n):
    return '%.1f MB' % (n / 1048576.0)


def _reference_tables(common, blizzard, ai):
    try:
        from doctor.script import script_rules_native
        return script_rules_native.game_reference(common, blizzard, ai)
    except Exception:
        return None


def reference(version=None):
    version = _version(version)
    if version:
        if version not in _REFS:
            from doctor.data import wc3_versions
            folder = wc3_versions.scripts_dir(version)
            if folder is None:
                raise FileNotFoundError('the scripts of Warcraft III %s' % version)
            texts = {}
            for key, name in (('natives', 'common.j'), ('ai_natives', 'common.ai'), ('functions', 'blizzard.j')):
                texts[name] = jass_ast.read_script(os.path.join(folder, name))
            t = _reference_tables(texts['common.j'], texts['blizzard.j'], texts['common.ai'])
            if t is not None:
                ref = {'globals': set(t['common_globals']) | set(t['blizzard_globals']),
                       'common_globals': set(t['common_globals']), 'hidden': frozenset(),
                       'natives': t['natives'], 'ai_natives': t['ai_natives'], 'functions': t['functions']}
            else:
                ref = {'globals': set(), 'common_globals': set(), 'hidden': frozenset()}
                for key, name in (('natives', 'common.j'), ('ai_natives', 'common.ai'), ('functions', 'blizzard.j')):
                    tree = jass_ast.parse(texts[name])
                    src = tree.functions if key == 'functions' else tree.natives
                    ref[key] = dict((f.name, len(f.params)) for f in src)
                    if key != 'ai_natives':
                        ref['globals'].update(g.name for g in tree.globals)
                    if key == 'natives':
                        ref['common_globals'].update(g.name for g in tree.globals)
            _REFS[version] = ref
        return _REFS[version]
    if not _REF:
        from doctor.triggers import triggerdata
        texts = {}
        for key, name in (('natives', 'common.j'), ('ai_natives', 'common.ai'), ('functions', 'blizzard.j')):
            path = os.path.join(REF_30, name)
            text = jass_ast.read_script(path) if os.path.isfile(path) else triggerdata.game_script(name)
            if not text:
                raise FileNotFoundError('the Warcraft III 3.0 %s: no copy and no installed game' % name)
            texts[name] = text
        t = _reference_tables(texts['common.j'], texts['blizzard.j'], texts['common.ai'])
        if t is not None:
            ref = {'globals': set(t['common_globals']) | set(t['blizzard_globals']),
                   'natives': t['natives'], 'ai_natives': t['ai_natives'], 'functions': t['functions'],
                   'hidden': HIDDEN_NATIVES}
        else:
            ref = {'globals': set()}
            for key, name in (('natives', 'common.j'), ('ai_natives', 'common.ai'), ('functions', 'blizzard.j')):
                tree = jass_ast.parse(texts[name])
                src = tree.functions if key == 'functions' else tree.natives
                ref[key] = dict((f.name, len(f.params)) for f in src)
                if key != 'ai_natives':
                    ref['globals'].update(g.name for g in tree.globals)
            ref['hidden'] = HIDDEN_NATIVES
        _REF.update(ref)
    return _REF


def family(name):
    f = missing_natives.family(name)
    return KK_FAMILY if f == 'other_entries' and RX_KK.match(name) else f


def is_platform(name):
    return family(name) in PLATFORM_FAMILIES or family(name) == KK_FAMILY


def _names(rows, limit=30):
    return sorted(rows, key=lambda r: (-r['uses'], r['name']))[:limit]


def _jass_facts(tree):
    declared = [(f.name, len(f.params)) for f in tree.natives]
    defined = [(f.name, len(f.params)) for f in tree.functions]
    globals_names = [g.name for g in tree.globals]
    uses = {}
    calls = []
    call_idx = {}
    team_zero = 0
    call_type, funcref_type = jass_ast.Call, jass_ast.FuncRef
    literal_type, binary_type, paren_type = jass_ast.Literal, jass_ast.Binary, jass_ast.Paren
    for n in jass_ast.walk(tree):
        t = type(n)
        if t is call_type or t is funcref_type:
            uses[n.name] = uses.get(n.name, 0) + 1
            if t is call_type:
                key = (n.name, len(n.args))
                idx = call_idx.get(key)
                if idx is None:
                    call_idx[key] = len(calls)
                    calls.append((n.name, len(n.args), 1))
                else:
                    name, nargs, count = calls[idx]
                    calls[idx] = (name, nargs, count + 1)
        elif t is binary_type and n.op in ('==', '!=', '<', '>', '<=', '>='):
            sides = (n.left.inner if type(n.left) is paren_type else n.left,
                     n.right.inner if type(n.right) is paren_type else n.right)
            if any(type(s) is call_type and s.name == 'GetPlayerTeam' for s in sides) and \
                    any(type(s) is literal_type and s.kind == 'integer' and s.value == 0 for s in sides):
                team_zero += 1
    return {'natives': declared, 'functions': defined, 'globals': globals_names,
            'uses': list(uses.items()), 'calls': calls, 'team_zero': team_zero}


def _jass_items_from_facts(facts, own_blizzard=None, version=None):
    version = _version(version)
    try:
        ref = reference(version)
    except FileNotFoundError:
        if version:
            return [_item('reference_missing', 'info', 'The natives were not checked: the scripts of Warcraft III %s '
                          'are not here.' % version, 'none')]
        return [_item('reference_missing', 'info', 'The natives were not checked: the scripts of Warcraft III 3.0 were '
                      'not found (the game is not installed here).', 'none')]
    declared = dict(facts['natives'])
    defined = dict(facts['functions'])
    own_functions = {}
    if version and own_blizzard:
        try:
            own_functions = dict((f.name, len(f.params)) for f in jass_ast.parse(own_blizzard).functions)
        except jass_ast.JassSyntaxError:
            own_functions = dict((n, None) for n in missing_natives.declara_functions(own_blizzard))
    functions = dict(ref['functions'], **own_functions) if own_functions else ref['functions']
    uses = dict(facts['uses'])
    bad_args = {}
    for name, nargs, count in facts['calls']:
        want = defined.get(name, declared.get(name, ref['natives'].get(name, functions.get(name))))
        if want is not None and want != nargs:
            row = bad_args.get(name)
            if row is None:
                bad_args[name] = [want, nargs, count]
            else:
                row[2] += count
    team_zero = facts['team_zero']
    if version:
        return _classic_jass_items(facts['globals'], ref, version, declared, defined, own_blizzard, own_functions,
                                   uses, bad_args)
    items = []
    hidden = [n for n in declared if n in ref['hidden'] and n not in ref['natives']]
    missing = [n for n in declared if n not in ref['natives'] and n not in ref['ai_natives'] and n not in hidden]
    unknown = [n for n in uses if n not in defined and n not in declared and n not in ref['natives'] and
               n not in ref['functions']]
    platform = [{'name': n, 'family': family(n), 'uses': uses.get(n, 0)} for n in missing + unknown if is_platform(n)]
    if platform:
        fams = {}
        for r in platform:
            fams[r['family']] = fams.get(r['family'], 0) + 1
        items.append(_item('platform_natives', 'blocker', 'The script uses %d natives of a platform client (KK/DzAPI, '
                           'JAPI, JN or YDWE), called %d times. The game does not have them, so the map needs a port.'
                           % (len(platform), sum(r['uses'] for r in platform)), 'port', families=fams,
                           natives=_names(platform)))
    other = [{'name': n, 'uses': uses.get(n, 0)} for n in missing if not is_platform(n)]
    if other:
        items.append(_item('missing_natives', 'blocker', 'The script declares %d natives the game does not have, so '
                           'it does not compile.' % len(other), 'none', natives=_names(other)))
    if hidden:
        items.append(_item('hidden_natives', 'info', 'The script declares %d natives the game has but does not '
                           'publish (like BlzSetDestructableSkin). They work while the game keeps them.' % len(hidden),
                           'none', natives=_names([{'name': n, 'uses': uses.get(n, 0)} for n in hidden])))
    own = missing_natives.declara_functions(own_blizzard) if own_blizzard else {}
    rest = [n for n in unknown if not is_platform(n)]
    from_own = [{'name': n, 'uses': uses[n]} for n in rest if n in own]
    if from_own:
        items.append(_item('own_blizzard_j', 'blocker', 'The map brings its own Scripts\\Blizzard.j, which 3.0 does '
                           'not load, and the script calls %d functions that only that file has.' % len(from_own),
                           'port', functions=_names(from_own)))
    nowhere = [{'name': n, 'uses': uses[n]} for n in rest if n not in own]
    if nowhere:
        items.append(_item('undeclared_functions', 'blocker', 'The script calls %d functions that nothing declares, '
                           'so it does not compile.' % len(nowhere), 'none', functions=_names(nowhere)))
    again = sorted(set(g for g in facts['globals'] if g in ref['globals']) |
                   set(n for n in list(defined) + list(declared) if n in ref['natives'] or n in ref['functions']))
    if again:
        items.append(_item('redeclared_names', 'blocker', 'The script declares again %d names the 3.0 common.j or '
                           'blizzard.j already has (like EVENT_PLAYER_UNIT_DAMAGED), so it does not compile.'
                           % len(again), 'port', names=again[:30]))
    if bad_args:
        rows = [{'name': n, 'takes': w, 'given': g, 'uses': k} for n, (w, g, k) in bad_args.items()]
        items.append(_item('wrong_arguments', 'blocker', 'The script calls %d functions with a number of arguments the '
                           'game does not take (like the JAPI SetUnitMoveSpeed with three), so it does not compile.'
                           % len(rows), 'port', functions=_names(rows)))
    if team_zero:
        items.append(_item('neutral_team_zero', 'info', 'The script compares a player\'s team with 0 (%d times). In '
                           '3.0 the neutral players are on team 0: if one of these checks is meant for the neutral '
                           'monsters, kills give no experience, gold or items.' % team_zero, 'port', count=team_zero))
    return items


def jass_items(tree, own_blizzard=None, version=None):
    return _jass_items_from_facts(_jass_facts(tree), own_blizzard, version)


def _classic_jass_items(globals_names, ref, version, declared, defined, own_blizzard, own_functions, uses, bad_args):
    from doctor.data import wc3_versions
    label = _label(version)
    vkey = wc3_versions._key(version)
    functions = own_functions if own_functions else ref['functions']
    names_of_game = set(ref['natives']) | set(functions)
    items = []
    missing = [n for n in declared if n not in ref['natives'] and n not in ref['ai_natives']]
    unknown = [n for n in uses if n not in defined and n not in declared and n not in ref['natives'] and
               n not in functions]
    newer, platform, other, nowhere = [], [], [], []
    for n in missing + unknown:
        patch = wc3_versions.first_patch(n)
        if patch and wc3_versions._key(patch) > vkey:
            newer.append({'name': n, 'patch': patch, 'uses': uses.get(n, 0)})
        elif is_platform(n):
            platform.append({'name': n, 'family': family(n), 'uses': uses.get(n, 0)})
        elif n in declared:
            other.append({'name': n, 'uses': uses.get(n, 0)})
        else:
            nowhere.append({'name': n, 'uses': uses[n]})
    if newer:
        rows = _names(newer)
        items.append(_item('newer_natives', 'blocker', 'The script uses %d natives that %s does not have: they came in '
                           'later patches (%s), so it does not compile on that game.' % (
                               len(newer), label, ', '.join('%s %s' % (r['name'], r['patch']) for r in rows[:3])),
                           'none', natives=rows))
    if platform:
        fams = {}
        for r in platform:
            fams[r['family']] = fams.get(r['family'], 0) + 1
        items.append(_item('platform_natives', 'blocker', 'The script uses %d natives of a platform client (KK/DzAPI, '
                           'JAPI, JN or YDWE), called %d times. %s does not have them: the map runs only with that '
                           'client.' % (len(platform), sum(r['uses'] for r in platform), label), 'none',
                           families=fams, natives=_names(platform)))
    if other:
        items.append(_item('missing_natives', 'blocker', 'The script declares %d natives %s does not have, so it does '
                           'not compile.' % (len(other), label), 'none', natives=_names(other)))
    if own_functions:
        own_used = sorted(n for n in uses if n in own_functions and n not in ref['functions'])
        items.append(
            _item(
                'own_blizzard_j_loaded',
                'info',
                'The map brings its own Scripts\\Blizzard.j, which %s loads '
                'in place of its own%s.'
                % (label, ' (the script calls %d functions only that file has)' % len(own_used) if own_used else ''),
                'none',
                functions=own_used[:30],
            )
        )
    if nowhere:
        items.append(_item('undeclared_functions', 'blocker', 'The script calls %d functions that nothing declares, '
                           'so it does not compile.' % len(nowhere), 'none', functions=_names(nowhere)))
    game_globals = ref['common_globals'] if own_functions else ref['globals']
    if own_functions:
        try:
            game_globals = game_globals | set(g.name for g in jass_ast.parse(own_blizzard).globals)
        except jass_ast.JassSyntaxError:
            pass
    again = sorted(set(g for g in globals_names if g in game_globals) |
                   set(n for n in list(defined) + list(declared) if n in names_of_game))
    if again:
        items.append(_item('redeclared_names', 'blocker', 'The script declares again %d names the common.j or '
                           'blizzard.j of %s already has, so it does not compile.' % (len(again), label), 'none',
                           names=again[:30]))
    if bad_args:
        rows = [{'name': n, 'takes': w, 'given': g, 'uses': k} for n, (w, g, k) in bad_args.items()]
        items.append(_item('wrong_arguments', 'blocker', 'The script calls %d functions with a number of arguments %s '
                           'does not take, so it does not compile.' % (len(rows), label), 'none',
                           functions=_names(rows)))
    return items


FDF_PHRASES = (
    ('fdf_duplicate_mainframe', '%d frames defined twice in one file (the game ignores the rest of the file)'),
    ('fdf_braces', '%d unbalanced braces'),
    ('fdf_missing_comma', '%d actions missing the comma that ends the one before'),
    ('fdf_hierarchy', '%d simple frames inside a plain frame'),
    ('fdf_include_missing', '%d included files that neither the map nor the game has'),
    ('toc_missing_file', '%d table of contents lines naming a file that neither the map nor the game has'),
    ('fdf_inherits_missing', '%d frames inherited from a frame no file defines'),
    ('toc_final_line', '%d tables of contents without a final line break (the last frame file is not read)'),
)


def check_items(path, made_for=None):
    items = []

    def safe(f):
        nome = (getattr(f, '__module__', '') or '').split('.')[-1]
        try:
            r = f(path)
        except Exception as e:
            items.append(
                _item(
                    'check_failed',
                    'info',
                    'The %s check did not run (%s).' % (nome, str(e) or type(e).__name__),
                    'none',
                    check=nome,
                )
            )
            return None
        if isinstance(r, dict) and r.get('error'):
            items.append(_item('check_failed', 'info', 'The %s check did not run (%s).' % (nome, r['error']), 'none',
                               check=nome))
        return r
    from doctor.fix import fdf_lint
    r = safe(fdf_lint.lint)
    if r and r.get('counts'):
        c = r['counts']
        parts = [txt % c[code] for code, txt in FDF_PHRASES if c.get(code)]
        if parts:
            sev = 'warning' if any(f.get('severity') == 'warning' for fs in r['files'].values() for f in fs) else 'info'
            items.append(_item('fdf_lint', sev, 'The frame files (.fdf, .toc) have %d problems the game skips: %s.' % (
                sum(c.get(code, 0) for code, _t in FDF_PHRASES), '; '.join(parts)),
                'doctor' if r.get('fixable') else 'none', files=sorted(r['files'])[:30]))
    from doctor.port import game_files
    s = safe(game_files.scan)
    if s and s.get('files') and s.get('severity') == 'warning':
        under_ui = sum(1 for n in s['files'] if str(n).lower().startswith('ui\\'))
        identical = len(s.get('identical') or [])
        items.append(
            _item(
                'game_file_override',
                'warning',
                '%d files of the map have the path of a file of the game '
                '(%d under UI), so 3.0 uses the map\'s copy instead of its own. Two maps made the game close this way '
                '(UI\\MiniMap textures in LAN with HD graphics; a port with 1,486 repacked game textures); '
                'removing them fixed both. The map may do it on purpose (a new skin)%s. Folders: %s.'
                % (
                    len(s['files']),
                    under_ui,
                    ('; %d of them are byte-for-byte copies of the game\'s file, which can always go' % identical)
                    if identical
                    else '',
                    ', '.join('%s %d' % tuple(x) for x in (s.get('folders') or [])[:4]),
                ),
                'doctor',
                count=len(s['files']),
                identical=identical,
            )
        )
    core = safe(game_files.core_files)
    if core and core.get('files'):
        c = core['counts']
        shown = ', '.join(core['files'][:8]) + (', ...' if len(core['files']) > 8 else '')
        items.append(
            _item(
                'game_core_override',
                'info',
                '%d files of the map have the path of a file of the game\'s own '
                'interface (%d frame definitions, %d interface data files): %s. Where the game loads that '
                'file during the map, it reads the map\'s copy instead of its own, so what 3.0 added there is '
                'missing; an old copy of the game\'s files once made a ported map close the game (in '
                'ClientSdk.dll), and removing them fixed it. If the map does not mean to replace them, '
                'remove them.' % (len(core['files']), c.get('frames', 0), c.get('interface', 0), shown),
                'none',
                files=core['files'][:60],
                counts=c,
            )
        )
    from doctor.fix import native_loader
    nl = safe(native_loader.scan)
    if nl and nl.get('exploit_scripts'):
        if nl.get('spelled'):
            text = (
                'The map starts %s, an AI script that is a memory exploit: it writes into the game\'s memory to load '
                'native code on the player\'s computer (the program %s). Reforged does not run it, since the '
                'addresses it writes are not there; the Port switches that script off.'
                % (', '.join(nl['exploit_scripts']), ', '.join(nl['spelled']))
            )
        else:
            text = (
                'The map starts %s, an AI script that is a memory exploit: it writes into the game\'s memory to load '
                'native code (a DLL) on the player\'s computer. Reforged does not run it, since the addresses it '
                'writes are not there; the Port switches that script off.' % ', '.join(nl['exploit_scripts'])
            )
        items.append(_item('native_code_exploit', 'warning', text, 'port', scripts=nl['exploit_scripts'],
                           programs=nl.get('spelled') or []))
    elif nl and nl.get('spelled'):
        items.append(_item('native_code_exploit', 'warning', 'The map script spells the name of a program (%s) in '
                           'integer constants, the way a memory exploit writes a DLL name into the game\'s memory to '
                           'load it on the player\'s computer. Reforged does not run such code.'
                           % ', '.join(nl['spelled']), 'none', programs=nl['spelled']))
    if nl and nl.get('binaries'):
        bins = nl['binaries']
        named = [b['name'] for b in bins if not b['name'].startswith('#')]
        shown = ', '.join(named[:8]) + (', ...' if len(named) > 8 else '')
        hidden = sum(1 for b in bins if b.get('disguised'))
        n_dll = sum(1 for b in bins if b['kind'] == 'dll')
        n_exe = sum(1 for b in bins if b['kind'] == 'exe')
        n_inst = sum(1 for b in bins if b['kind'] == 'installer')
        if shown:
            text = ('%d files of the map are Windows programs (%d DLL, %d EXE, %d installers; %d with the name of '
                    'another kind of file): %s. Reforged never loads a program from a map, and the map has no use for '
                    'them there; do not extract or run them.' % (len(bins), n_dll, n_exe, n_inst, hidden, shown))
        else:
            text = ('%d files of the map are Windows programs (%d DLL, %d EXE, %d installers), all without a name. '
                    'Reforged never loads a program from a map, and the map has no use for them there; do not extract '
                    'or run them.' % (len(bins), n_dll, n_exe, n_inst))
        items.append(_item('native_code_files', 'warning', text, 'none', files=bins[:30]))
    from doctor.fix import requirement_check
    q = safe(requirement_check.scan)
    if q and q.get('count'):
        names = ', '.join(sorted(q.get('bases') or {})[:5])
        if q.get('new_count'):
            items.append(_item('inherited_requirement', 'warning', '%d abilities inherit a requirement from their base '
                               'ability that the map does not define (%s), and the 3.0 game data has it where the '
                               'classic data did not. Players report such skills locked ("requires Berserker Upgrade" '
                               'on a hero in a map with no orc tech tree). The Doctor writes an empty requirement.' % (
                                   q['new_count'], names), 'doctor', fixable=q['new_count']))
        rest = q['count'] - (q.get('new_count') or 0)
        if rest:
            items.append(_item('inherited_requirement_classic', 'info', '%d more abilities inherit a requirement the '
                               'classic data had too; if the gate is intended, leave it.' % rest, 'none'))
    if q and q.get('item_count'):
        names = ', '.join(sorted(q.get('item_bases') or {})[:5])
        if q.get('item_new_count'):
            items.append(
                _item(
                    'inherited_item_requirement',
                    'warning',
                    '%d items inherit a requirement from their base '
                    'item that the map does not define (%s), and the 3.0 game data has it where the classic '
                    'data did not, so a shop asks for a building the map never has (the Orb of Slow: '
                    '"requires Castle"). The Doctor writes an empty requirement.' % (q['item_new_count'], names),
                    'doctor',
                    fixable=q['item_new_count'],
                )
            )
        rest = q['item_count'] - (q.get('item_new_count') or 0)
        if rest:
            items.append(_item('inherited_item_requirement_classic', 'info', '%d more items inherit a requirement the '
                               'classic data had too; if the gate is intended, leave it.' % rest, 'none'))
    from doctor.fix import model_paths
    m = safe(model_paths.scan)
    if m and m.get('missing'):
        bad = [x for x in m['missing'] if x.get('severity') == 'warning']
        soft = len(m['missing']) - len(bad)
        items.append(_item('model_path_missing', 'warning' if bad else 'info', '%d model paths in the script and the '
                           'object data resolve to no file in the map or the game, so the unit or effect draws nothing '
                           '(the engine logs "model creation failed" on each try). %d more are empty placeholders and '
                           'doodads or destructables that may never be placed.' % (len(bad), soft), 'none',
                           paths=[dict((k, x.get(k)) for k in ('source', 'id', 'field', 'path', 'suggestion'))
                                  for x in (bad or m['missing'])[:10]]))
        fixable = (m.get('counts') or {}).get('fixable') or 0
        if fixable:
            items.append(_item('model_path_fixable', 'info', '%d model paths in the object data name no file, but each '
                               'matches exactly one model the map has (or only repeats the war3mapImported folder), so '
                               'Fix map can point them at it.' % fixable, 'doctor', fixable=fixable))
    rng = (made_for or {}).get('range') if isinstance(made_for, dict) else None
    if rng is None:
        try:
            from doctor.data import wc3_versions
            rng = (wc3_versions.detect(path) or {}).get('range')
        except Exception:
            rng = None
    if rng == '1.30+':
        from doctor.fix import gfx_modes
        gm = safe(gfx_modes.scan)
        if gm and gm.get('severity'):
            items.append(_item('graphics_mode_only', gm['severity'], ' '.join(gm['lines']), 'doctor',
                               modes_ok=gm['modes_ok'], reference=gm['reference'],
                               fixable=sum(gm['fixable'].values()), missing=gm['fixable'],
                               terrain=gm.get('terrain') or [], room=gm.get('room') or 0, bytes=gm.get('bytes') or 0))
    from doctor.fix import item_pick
    ip = safe(item_pick.scan)
    if ip and ip.get('items'):
        names = ', '.join('%s %s' % (x['id'], x['name']) if x['name'] else x['id'] for x in ip['items'][:5])
        n_units = sum(1 for x in ip['items'] if x['kind'] == 'unit')
        items.append(
            _item(
                'item_pick_hd',
                'warning',
                '%d item types and %d unit types use as their model an effect or a '
                'doodad of the game whose Reforged graphics file has nothing a click can hit (no collision '
                'shape, no geoset box): in Reforged graphics they can only be selected with a drag box, while '
                'in Classic graphics the click works (%s). The Doctor\'s port points them at a copy of the '
                'classic file. Models: %s.'
                % (len(ip['items']) - n_units, n_units, names, ', '.join(sorted(ip['models'])[:4])),
                'none',
                count=len(ip['items']),
                units=n_units,
                models=sorted(ip['models']),
                items=[dict((k, x[k]) for k in ('kind', 'id', 'name', 'path', 'source')) for x in ip['items'][:10]],
            )
        )
    from doctor.fix import map_rules
    mr = safe(map_rules.scan)
    for f in (mr or {}).get('findings') or []:
        items.append(_item('players_mismatch', 'warning', 'The lobby (war3map.w3i) and the script\'s config() '
                           'disagree: %s' % f.get('text', ''), 'none'))
    from doctor.fix import attributes_check
    at = safe(attributes_check.scan)
    if at and at.get('stale'):
        items.append(_item('attributes_stale', 'warning', '%d files no longer match their checksum in (attributes), '
                           'which can make the game refuse the map as corrupted (%s).' % (
                               len(at['stale']), ', '.join(str(x) for x in at['stale'][:5])), 'doctor',
                           fixable=len(at['stale'])))
    g = safe(removed_ids_scan)
    if g and g.get('found'):
        items.append(_item('removed_game_object', 'info', 'The map uses %s, which the 3.0 game data no longer defines '
                           '(%s); what the game shows in its place was not measured.' % (
                               ', '.join(sorted(g['found'])),
                               '; '.join('%s: %s' % (k, REMOVED_IDS[k]) for k in sorted(g['found']))), 'none',
                           found=g['found']))
    from doctor.fix import order_collision
    oc = safe(order_collision.scan)
    if oc and oc.get('collisions'):
        shown = '; '.join('%s: %s (%s)' % (u['unit'], ', '.join(u['abilities'][:4]), u['order'])
                          for u in oc['units'][:3])
        items.append(
            _item(
                'order_collision',
                'info',
                '%d unit types carry two or more abilities with the same order '
                'string (Base Order ID of Channel, Spell Book or Neutral Spell): the game casts by the order, '
                'so the key of one can cast the other, or one never casts. %s.' % (oc['unit_count'], shown),
                'none',
                count=oc['unit_count'],
                units=[dict(u) for u in oc['units'][:30]],
            )
        )
    w = safe(wts_cut_scan)
    if w and w.get('string') is not None:
        items.append(_item('wts_truncated', 'info', 'The string table (war3map.wts) is cut short: STRING %d has no '
                           'closing line, so a reader that needs it drops that text, and where the map uses it '
                           'TRIGSTR_%03d can show as raw text (not measured in game).' % (w['string'], w['string']),
                           'none', string=w['string']))
    return items


def wts_cut_scan(path):
    from doctor.data import object_names
    b = unprotect._read(map_context.opens(path), 'war3map.wts')
    return {'string': object_names.wts_truncated(b) if b else None}


REMOVED_IDS = {'Udrb': 'the Balnazzar/Tichondrius skin of the 2.0 data'}
_REMOVED_FILES = ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'war3map.w3u', 'war3mapskin.w3u',
                  'war3mapunits.doo')


def removed_ids_scan(path):
    a = map_context.opens(path)
    found = {}
    for name in _REMOVED_FILES:
        b = unprotect._read(a, name)
        if not b:
            continue
        for k in REMOVED_IDS:
            if k.encode() in b:
                found.setdefault(k, []).append(name)
    return {'found': found}


def _script_rules_old(made):
    try:
        from doctor.data import wc3_versions
        v = (made or {}).get('version')
        return bool(v) and wc3_versions.normalize(v) != wc3_versions.REFORGED
    except Exception:
        return False


def script_rule_items(tree, text, made):
    items = []
    old = _script_rules_old(made)
    try:
        from doctor.script import script_rules_native
        got = script_rules_native.item_entries(tree, text, old, _item) if isinstance(text, str) else None
    except Exception:
        got = None
    if got is not None:
        return got
    if tree is None:
        tree = jass_ast.parse_shared(text)
    from doctor.fix import cheat_signs
    from doctor.fix import handle_nulls
    from doctor.fix import script_lint
    from doctor.fix import script_locks
    for run in (lambda: handle_nulls.reforged_items(handle_nulls.analyze(tree), _item),
                lambda: script_lint.reforged_items(script_lint.lint(tree), old, _item),
                lambda: script_locks.reforged_items(script_locks.scan_jass_tree(tree), _item),
                lambda: cheat_signs.reforged_items(cheat_signs.signs(tree, text), _item)):
        try:
            items += run() or []
        except Exception:
            pass
    return items


def thread_items(text, own_blizzard=None, seconds=8.0):
    from doctor.script import jass_eval
    from doctor.triggers import triggerdata
    libs = []
    for name in ('common.j', 'blizzard.j'):
        if name == 'blizzard.j' and own_blizzard:
            libs.append(own_blizzard)
            continue
        path = os.path.join(REF_30, name)
        libs.append(jass_ast.read_script(path) if os.path.isfile(path) else (triggerdata.game_script(name) or ''))
    try:
        r = jass_eval.thread_limits(text, libs, seconds=seconds, budget=10000000)
    except Exception:
        return []
    if not r['over']:
        return []
    stops = [x for x in r['over'] if x[2] == 'stops']
    names = ', '.join('%s (%s)' % (n, '{:,}'.format(c)) for n, c, _v in r['over'][:6])
    if stops:
        return [
            _item(
                'thread_limit',
                'warning',
                '%d thread(s) of the map\'s start do much more work than the game lets '
                'one thread do, so the game stops them in the middle, without a message: %s operations. Make a '
                'diagnostic copy (Diagnose) to see where they stop.' % (len(r['over']), names),
                'none',
                threads=[list(x) for x in r['over']],
            )
        ]
    return [_item('thread_limit', 'info', '%d thread(s) of the map\'s start come close to the work the game lets one '
                  'thread do (%s operations): if something stops halfway, start there.' % (len(r['over']), names),
                  'none', threads=[list(x) for x in r['over']])]


def pjass_items(text, version, own_blizzard=None):
    from doctor.data import wc3_versions
    r = wc3_versions.pjass_check(text, version, own_blizzard)
    if r.get('skipped'):
        return [_item('pjass_skipped', 'info', 'The script was not compiled with pjass (%s).' % r['skipped'], 'none')]
    if r['rc'] == 0 and not r['errors']:
        return []
    errors = [e for e in r['errors'] if not e.startswith(('Parse failed', 'war3map.j failed'))] or r['errors']
    if wc3_versions.pjass_runtime_only(r['errors']):
        return [
            _item(
                'pjass_runtime',
                'warning',
                'pjass, with the common.j and blizzard.j of %s, finds %d error(s) that '
                'only stop a thread when the game reaches the line, not the map (the first: %s).'
                % (_label(version), len(errors), errors[0]),
                'none',
                errors=errors[:30],
            )
        ]
    return [_item('pjass_errors', 'blocker', 'pjass, with the common.j and blizzard.j of %s, finds %d errors in the '
                  'script (the first: %s).' % (_label(version), len(errors), errors[0] if errors else 'exit %d'
                                               % r['rc']), 'none', errors=errors[:30])]


def parser_stack_items(text, version):
    from doctor.port import classic_stack
    known = classic_stack.reader_known(version)
    if not known:
        return []
    m = classic_stack.measure(text)
    over = m['above_cap'] or m['near_limit']
    if not over:
        return []
    line, depth = max(over, key=lambda x: x[1])
    why = ''
    if m['chain'] and m['chain'][1] > 100:
        why = ' An if/elseif chain of %d elseif starts at line %d (each one takes 5 entries).' % (m['chain'][1],
                                                                                              m['chain'][0])
    elif m['logic_run'] and m['logic_run'][1] > 150:
        why = ' Line %d has a run of %d "and"/"or" (each one takes 3 entries).' % m['logic_run']
    if known != 'read_value' or not m['above_cap']:
        return [
            _item(
                'parser_stack',
                'warning',
                'The script may be too deep for the script reader of %s: the one of '
                '1.28 and older holds 600 entries and line %d needs about %d (%d line(s) like this)%s.%s The '
                'port to an older game rewrites them.'
                % (
                    _label(version),
                    line,
                    depth,
                    len(over),
                    '; 1.29 was not checked' if known != 'read_value' else '',
                    why,
                ),
                'port',
                line=line,
                depth=depth,
                lines=len(over),
            )
        ]
    return [_item('parser_stack', 'blocker', 'The script is too deep for the script reader of %s: it holds 600 entries '
                  'and line %d needs about %d, so the game crashes while it opens the map (%d line(s) like this).%s '
                  'The port to an older game rewrites them.' % (_label(version), line, depth, len(m['above_cap']), why),
                  'port', line=line, depth=depth, lines=len(m['above_cap']))]


def model_items(path, progress=None, version=None):
    r = model_check.scan(path, progress, sanity=True, version=version)
    if r.get('error'):
        return [], 0
    hang = [m['file'] for m in r['models'] if any(x['code'] == 'matrix_groups' for x in m['problems'])]
    if version:
        hang = []
        r = dict(r, portraits=[])
    fixable = all(x.get('fixable') for m in r['models'] for x in m['problems'] if x['code'] == 'matrix_groups')
    broken = [m['file'] for m in r['models'] if any(x['code'] == 'broken_structure' for x in m['problems'])]
    items = []
    if hang:
        items.append(_item('model_matrix_groups', 'blocker', '%d models have a geoset with more than 255 matrix '
                           'groups: the game hangs when the mouse is over them.%s' % (
                               len(hang), ' The Doctor fixes them.' if fixable else ''), 'doctor' if fixable else
                           'none', models=hang[:30]))
    if broken:
        items.append(_item('model_broken', 'blocker', '%d models have a broken file structure: the game crashes when '
                           'it loads them.' % len(broken), 'none', models=broken[:30]))
    portraits = r.get('portraits') or []
    if portraits:
        items.append(
            _item(
                'portrait_camera',
                'info',
                '%d portrait models have a camera from a model version below 900: '
                'reported to show a black portrait in 3.0. The Doctor can remove those cameras (check the '
                'portraits in game).' % len(portraits),
                'doctor',
                models=portraits[:30],
            )
        )
    from doctor.fix import model_names
    enc = model_names.scan(path)
    if enc.get('renamed'):
        items.append(_item('model_names', 'info', '%d model names carry the suffix the "Model_Encrypt" tool adds '
                           '(`体`): the files were renamed and the map cites the new name. The Doctor can give them '
                           'their name back.' % len(enc['renamed']), 'doctor',
                           names=[list(x) for x in enc['renamed'][:30]],
                           collisions=[list(x) for x in enc.get('collisions') or []][:10]))
    try:
        from doctor.fix import mdx_sanity
        for it in mdx_sanity.summary(r.get('sanity') or {}, version):
            items.append(_item(it['code'], it['severity'], it['text'], 'none', models=it['files'], count=it['count']))
    except Exception:
        pass
    try:
        from doctor.fix import blp_check
        t = blp_check.scan_map(path, version, progress)
        for it in blp_check.summary(t, version):
            items.append(_item(it['code'], it['severity'], it['text'], 'none', textures=it['files'], count=it['count']))
    except Exception:
        pass
    return items, r['checked']


def object_items(path):
    from doctor.fix import data_pointers
    from doctor.fix import uabi_runtime
    items = []
    dp = data_pointers.scan(path)
    if dp.get('fixable'):
        rows = [{'file': f, 'object': x['object'], 'field': x['field']} for f, xs in dp['files'].items() for x in xs
                if x['fix'] is not None]
        items.append(_item('data_pointers', 'warning', '%d leveled fields of the object data point to another data '
                           'column on some levels: on those levels the field the author meant keeps its base value. '
                           'The Doctor sets them to the column the other levels use.' % dp['fixable'], 'doctor',
                           fields=rows[:30]))
    ua = uabi_runtime.scan(path)
    if ua.get('risky'):
        items.append(_item('uabi_distinct', 'warning', 'The unit types carry %d distinct abilities in their normal '
                           'ability lists. Players report that a map with about 2,000 drops almost every game on '
                           'Reforged, and that the same abilities added by the script do not. %s' % (
                               ua['distinct'], 'The Doctor can move the lists to the script.' if not ua['slk'] else
                               'The lists are in the SLK tables, which the Doctor does not move.'),
                           'none' if ua['slk'] else 'doctor', distinct=ua['distinct'], references=ua['references']))
    return items


def texture_items(path):
    from doctor.fix import kk_textures
    r = kk_textures.scan(path)
    if r.get('error') or not r['count']:
        return []
    return [_item('kk_textures', 'warning', '%d textures are encrypted by the KK platform (BLX1): only its client '
                  'reads them, so the game shows the models without them and the icons green. The Doctor decrypts '
                  'them.' % r['count'], 'doctor', files=r['files'][:30], count=r['count'])]


def icon_items(path):
    from doctor.fix import disabled_icons
    items = []
    try:
        m = disabled_icons.missing_icons(path)
    except Exception:
        m = {}
    if m.get('missing'):
        items.append(_item('icon_path_missing', 'info', '%d icon paths in the object data name a file that neither '
                           'the map nor the game has: the game draws those buttons with the missing texture. Only '
                           'the author can fix it (import the icon or correct the path).' % len(m['missing']), 'none',
                           icons=[x['icon'] for x in m['missing'][:30]], count=len(m['missing'])))
    r = disabled_icons.scan(path)
    if r.get('error') or not r['missing']:
        return items
    return items + [
        _item(
            'disabled_icons',
            'info',
            '%d of the %d imported icons have no disabled art: the game draws them '
            'green where the button is disabled (a dead hero, the items of another unit, an ability not yet '
            'available). The Doctor makes it from each icon.' % (len(r['missing']), r['icons']),
            'doctor',
            icons=[x['icon'] for x in r['missing'][:30]],
            count=len(r['missing']),
        )
    ]


def console_items(path):
    from doctor.models import reforged_texture
    try:
        pieces = reforged_texture.console_of_file(path)
    except Exception:
        return []
    if not pieces:
        return []
    return [_item('console_sides', 'info', '%d console pieces that the game draws since 1.29 (beside the command card '
                  'and at the top) are missing from the map, which replaces the rest of the console: they show the '
                  'default stone over its interface. The Doctor makes them transparent.' % len(pieces), 'doctor',
                  files=pieces, count=len(pieces))]


def import_items(path):
    from doctor.mpq import import_lint
    r = import_lint.lint(path)
    c = r.get('counts') or {}
    if r.get('error') or not any(c.values()):
        return []
    parts = []
    if c.get('not_in_imp'):
        parts.append('%d are not in the import list, so the World Editor drops them when it saves' % c['not_in_imp'])
    if c.get('odd_extension'):
        parts.append('%d are of a type the game does not load' % c['odd_extension'])
    if c.get('game_file'):
        parts.append('%d replace a file of the game' % c['game_file'])
    return [_item('import_lint', 'info', 'Of the imported files, %s.' % '; '.join(parts), 'none', counts=c,
                  files=sorted(r['files'])[:30])]


_ARCHIVE = {
    'ntfs_copy': ('ntfs_copy', 'blocker', 'The file was copied with the bytes of the NTFS compression inside, so the '
                  'archive does not read. The Doctor restores it.', 'doctor'),
    'w3xe': ('w3xe', 'blocker', 'The map is encrypted (W3XE, AES-256-CCM, the container of the Reforged campaigns): '
             'the game opens it only for the account it was made for. The Doctor decrypts it.', 'doctor'),
    'unreadable_tables': ('unreadable_tables', 'blocker', 'No entry of the archive tables points to a file the game '
                          'would read.', 'none'),
    'kk_encrypted': ('kk_encrypted', 'blocker', 'The map is encrypted by the KK platform: its real content is outside '
                     'the archive and only the platform client opens it. It cannot be ported.', 'none'),
    'kk_came': ('kk_came', 'blocker', 'The map is in the CAME container of the KK platform: the whole map is '
                'encrypted outside the archive (AES-256-GCM + zstd) and only the platform client reads it as it is. '
                '"Fix map" decrypts it into a normal map; then it needs a port.', 'doctor'),
    'script_kkwe': ('kk_compiled_script', 'blocker', 'The script is KKWE bytecode (kkmap.jc), which only the KK '
                    'platform client runs. The Doctor turns it back into JASS for the editor; the map then needs a '
                    'port.', 'port'),
    'script_j2b': ('kk_compiled_script', 'blocker', 'The script is j2b bytecode (war3map.bin), which only the KK '
                   'platform plugin runs. The Doctor turns it back into JASS for the editor; the map then needs a '
                   'port.', 'port'),
}
_SLK = {
    'slk_file_column': (
        'slk_file_column',
        'blocker',
        'Units\\UnitUI.slk or ItemData.slk still has the "file" column: '
        '3.0 crashes on the first unit or item created (section 2).',
    ),
    'fdf_stray_comment': (
        'fdf_comment',
        'blocker',
        'A .fdf file closes a comment that was never opened: 3.0 closes on the loading screen (section 1).',
    ),
    'slk_levels': (
        'slk_levels',
        'warning',
        'Units\\AbilityData.slk stops at level 4: every field of levels 5 and 6 '
        'reads empty, and those skills vanish (section 6).',
    ),
    'slk_coluna_desconhecida': (
        'slk_unknown_columns',
        'blocker',
        'Units\\AbilityData.slk has a column 3.0 does not '
        'know: 3.0 freezes or closes on the loading screen before the script runs.',
    ),
    'slk_id_list': (
        'slk_id_lists',
        'warning',
        'A list of ids in the SLK tables has a "|n" inside: 3.0 stops reading '
        'there, so a unit or item points to an ability that does not exist.',
    ),
    'slk_buttonpos': (
        'slk_button_position',
        'warning',
        'Button positions in Units\\*.txt are written in half '
        '(Buttonpos=,2): 3.0 no longer completes them (section 4).',
    ),
    'slk_quoted_numbers': (
        'slk_quoted_numbers',
        'info',
        'Numbers written as text in the SLK tables (walk="280."): not a crash, cleaned as well (section 3).',
    ),
}


def _finish(res, unknown):
    items = res['items']
    items.sort(key=lambda x: SEVERITIES.index(x['severity']))
    sev = set(x['severity'] for x in items)
    res['verdict'] = ('no' if 'blocker' in sev else 'unknown' if unknown else 'probably' if 'warning' in sev
                      else 'yes')
    return res


def made_for(read, text=None, lang=None, size=None, platform=None):
    try:
        from doctor.data import wc3_versions
        objects = dict((n, read(n)) for n in wc3_versions.OBJECT_FILES)
        return wc3_versions.detect_parts(read('war3map.w3i'), text, lang, objects, read('war3map.wtg'), size,
                                         platform)
    except Exception:
        return None


def _made_for_archive(src, size, script):
    try:
        a = single_player.read_map(src)[0]
    except Exception:
        return None
    return made_for(lambda name: unprotect._read(a, name), None, None, size,
                    'the script is %s bytecode, which only the KK platform client runs' % (
                        'KKWE' if script == 'kkwe' else 'j2b'))


def limit_items(version, size, detected):
    from doctor.data import map_size
    from doctor.data import wc3_versions
    lim = wc3_versions.limits(version)
    label = _label(version)
    items = []
    size_warning = map_size.version_warning(size, version, lim['map_bytes'])
    if size_warning:
        items.append(_item('map_too_large', 'warning', size_warning, 'none', size=size))
    d = detected or {}
    info = d.get('w3i') or {}
    if info.get('format') is not None and info['format'] > lim['w3i']:
        items.append(_item('map_info_format', 'blocker', 'The map info (war3map.w3i) is in format %d%s; %s reads up to '
                           'format %d, so it does not open the map.' % (
                               info['format'], ', saved by the %s editor' % info['game'] if info.get('game') else '',
                               label, lim['w3i']), 'none', format=info['format']))
    if d.get('players') and d['players'] > lim['players']:
        items.append(_item('too_many_players', 'blocker', 'The map has %d player slots; %s has %d.' % (
            d['players'], label, lim['players']), 'none', players=d['players']))
    newer_objects = [r for r in d.get('reasons') or [] if 'object data format' in r]
    if newer_objects:
        items.append(_item('object_format', 'warning', 'The object data is in a newer format than %s writes (%s): '
                           'the older game may not read the custom objects.' % (label, newer_objects[0]), 'none'))
    return items


def _lua54_attributes(tree, text):
    if not re.search(r'<\s*(?:const|close)\s*>', text):
        return 0
    first = 0
    stack = [tree]
    while stack:
        x = stack.pop()
        if isinstance(x, lua_ast.LocalStmt) and any(x.attribs):
            first = x.line if not first else min(first, x.line)
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, (lua_ast.Node, lua_ast.Chunk)):
            for cls in type(x).__mro__:
                for slot in getattr(cls, '__slots__', ()):
                    stack.append(getattr(x, slot, None))
    return first


def locale_layer_items(read, root_text, root_lang):
    from doctor.data import map_formats
    layers = map_formats.locale_scripts(read)
    if not layers:
        return None
    loc = 'enUS' if 'enUS' in layers else sorted(layers)[0]
    name, data = layers[loc]
    lang = 'lua' if name.lower().endswith('.lua') else 'jass'
    distinct = len(set(b for _n, b in layers.values()))
    have = sorted(layers)
    items = [_item('locale_script', 'info', 'Reforged runs the script of its own language layer in place of the root '
                   'war3map.j: the map has one for %d of the game\'s %d languages (%s). This check reads the %s one '
                   '(%s)%s.' % (len(have), len(map_formats.LOCALES), ', '.join(have), loc, name,
                                ', and the layers hold %d different scripts' % distinct if distinct > 1 else ''),
                   'none', locales=have, file=name, scripts=distinct)]
    missing = [x for x in map_formats.LOCALES if x not in layers]
    if missing:
        blockers = 0
        if root_lang == 'jass' and root_text:
            try:
                root_tree = jass_ast.parse(root_text)
                blockers = sum(1 for x in jass_items(root_tree, None, None) if x['severity'] == 'blocker')
            except Exception:
                blockers = 0
        if blockers:
            items.append(_item('locale_script_missing', 'warning', 'With the game in %s, Reforged finds no language '
                               'layer and runs the root war3map.j, which has %d blocker(s) of its own: those players '
                               'cannot start the map.' % (', '.join(missing), blockers), 'port', locales=missing,
                               blockers=blockers))
        else:
            items.append(_item('locale_script_missing', 'info', 'With the game in %s, Reforged finds no language layer '
                               'and runs the root war3map.j.' % ', '.join(missing), 'none', locales=missing))
    return data.decode('utf-8', 'surrogateescape'), lang, items


def _script_items(src, diag, progress, version=None, extra=None):
    p = progress
    items = []
    try:
        a, sc, strings = single_player.read_map(src)
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return [_item('unreadable', 'warning', 'The archive cannot be read (%s).' % unprotect._error(e), 'none')], True
    lang = diag.get('script')
    if sc['bytes'] is None or sc['language'] != lang:
        return [_item('script_unreadable', 'warning', 'The script cannot be read.', 'none')], True
    p('Reading the script')
    text = sc['bytes'].decode('utf-8', 'surrogateescape')
    if extra is not None:
        try:
            got = map_context.memo(a, ('reforged_check.made_for', lang, diag.get('byte_size')),
                                   lambda: made_for(lambda name: unprotect._read(a, name), text, lang,
                                                    diag.get('byte_size')))
            if isinstance(got, dict):
                got = dict(got)
                for _k in ('reasons', 'fine_reasons'):
                    if isinstance(got.get(_k), list):
                        got[_k] = list(got[_k])
                if isinstance(got.get('w3i'), dict):
                    got['w3i'] = dict(got['w3i'])
            extra['made_for'] = got
        except Exception:
            extra['made_for'] = made_for(lambda name: unprotect._read(a, name), text, lang, diag.get('byte_size'))
    if not version:
        layer = locale_layer_items(lambda name: unprotect._read(a, name), text, lang)
        if layer:
            text, lang, found = layer
            items += found
    if version and lang == 'lua':
        return [_item('lua_script', 'blocker', 'The script is Lua, which only 1.31 and later run; %s runs JASS.'
                      % _label(version), 'none')], False
    tree = None
    stream = None
    jass_rules_raw = None
    jass_facts = None
    if lang == 'jass' and len(text) >= jass_ast.NATIVE_MIN:
        try:
            stream = jass_ast.native_stream_shared(text)
        except Exception:
            stream = None
        if stream is not None:
            try:
                from doctor.script import script_rules_native
                prep = script_rules_native.rules_and_facts(
                    text, _script_rules_old((extra or {}).get('made_for')), stream)
            except Exception:
                prep = None
            if prep is not None:
                jass_rules_raw, jass_facts = prep
    try:
        if jass_facts is None:
            tree = jass_ast.parse_shared(text) if lang == 'jass' else lua_ast.parse(text)
    except (jass_ast.JassSyntaxError, lua_ast.LuaSyntaxError) as e:
        vjass = lang == 'jass' and re.search(r'(?m)^\s*(?:scope|library|struct|interface|module)\s+\w', text)
        if vjass:
            try:
                detail = jass_ast.vjass_summary(jass_ast.parse_vjass(text))
            except jass_ast.JassSyntaxError as ev:
                detail = 'vJass: %s' % ev
            items.append(_item('script_vjass', 'blocker', 'The script still has vJass code (scope, library, struct) '
                               'that was never compiled, so the game cannot run it (%s).' % (detail or e), 'none'))
        else:
            items.append(_item('script_syntax', 'blocker', 'The %s script does not compile (%s).' % (
                'JASS' if lang == 'jass' else 'Lua', e), 'none'))
    if tree is not None and lang == 'lua':
        line = _lua54_attributes(tree, text)
        if line:
            items.append(_item('lua_attributes', 'blocker', 'The script declares a local with a Lua 5.4 attribute '
                               '(<const> or <close>, line %d), which the game\'s Lua 5.3 does not read: the script '
                               'does not load.' % line, 'none'))
        try:
            from doctor.script import lua_desync
            items += lua_desync.reforged_items(lua_desync.scan(text, tree), _item)
        except Exception as e:
            items.append(_item('check_failed', 'info', 'The lua_desync check did not run (%s).'
                               % (str(e) or type(e).__name__), 'none', check='lua_desync'))
        try:
            from doctor.fix import script_locks
            items += script_locks.reforged_items(script_locks.scan_lua_tree(tree), _item)
        except Exception as e:
            items.append(_item('check_failed', 'info', 'The script_locks check did not run (%s).'
                               % (str(e) or type(e).__name__), 'none', check='script_locks'))
    try:
        from doctor.script import local_branch_audit
        items += local_branch_audit.reforged_items(text, lang == 'lua', _item)
    except Exception as e:
        items.append(_item('check_failed', 'info', 'The local_branch_audit check did not run (%s).'
                           % (str(e) or type(e).__name__), 'none', check='local_branch_audit'))
    if lang == 'jass':
        from doctor.script import ydwe_lua
        lua = ydwe_lua.detect(text, lambda name: unprotect._read(a, name))
        if lua:
            items.append(_item('ydwe_lua_engine', 'blocker' if lua['all_lua'] else 'warning', ydwe_lua.message(lua),
                               'port', entries=lua['entries'], modules=[m['name'] for m in lua['modules']]))
        try:
            from doctor.models import xor4
            qimp = xor4.probe_scan(a)
        except Exception:
            qimp = None
        if qimp:
            items.append(
                _item(
                    'masked_engine_files',
                    'blocker',
                    'The map\'s models and textures are masked and its Lua modules encrypted by its Lua engine '
                    '(wenhao_plugin), which only the platform client loads: in Reforged they do not load. Port, '
                    'or Fix map with "Make the Lua run on Reforged", opens them.',
                    'port',
                    **qimp,
                )
            )
        from doctor.port import text_table
        ht = text_table.detect(text)
        if ht:
            rx_s, rx_i = text_table.rx_reads(ht)
            n_s = len(rx_s.findall(text))
            n_i = len(rx_i.findall(text)) - n_s
            items.append(_item('platform_text_table', 'blocker', 'The script has no texts of its own: %d texts and %d '
                               'numbers are read from a table (%s) that the platform DLL fills in at startup, and the '
                               'game does not load that DLL. As it is, the map shows no text and those numbers are 0. '
                               'The port puts them back into the script.' % (n_s, n_i, ht), 'port', hashtable=ht,
                               texts=n_s, numbers=n_i))
    if (tree is not None or jass_facts is not None) and lang == 'jass':
        p('Checking the natives')
        own = unprotect._read(a, 'scripts\\blizzard.j')
        own_text = own.decode('latin-1') if own else None
        made = (extra or {}).get('made_for')
        if jass_facts is not None:
            try:
                from doctor.script import script_rules_native
                jass_got = _jass_items_from_facts(jass_facts, own_text, version)
                rule_got = script_rules_native.items_from_rules(jass_rules_raw, _script_rules_old(made), _item)
            except Exception:
                if tree is None:
                    tree = jass_ast.parse_shared(text)
                jass_got = jass_items(tree, own_text, version)
                rule_got = script_rule_items(tree, text, made)
            items += jass_got
            items += rule_got
        else:
            items += jass_items(tree, own_text, version)
            items += script_rule_items(tree, text, made)
        if version:
            p('Compiling the script with pjass')
            items += pjass_items(sc['bytes'], version, own)
            items += parser_stack_items(text, version)
            try:
                from doctor.fix import downgrade
                items += downgrade.media_items(src, version, p)
            except Exception:
                pass
        else:
            p('Running the start of the script')
            items += thread_items(text, own_text)
    if lang == 'lua':
        try:
            from doctor.models import xor4
            left = xor4.pluralize(a)
        except Exception:
            left = None
        if left and left['total']:
            items.append(_item('masked_assets_left', 'info',
                               '%d models and textures of the map are still masked by its Lua engine (wenhao_plugin): '
                               'no key was found for them (their names are not in the map). The game reads them as '
                               'broken files: those models and textures do not show.' % left['total'], 'none', **left))
    if (tree is not None or jass_facts is not None) and not version:
        sp = single_player.analyze(text, lang, strings, tree, stream=stream)
        if sp['found']:
            items.append(_item('single_player_lock', 'warning', 'The map ends the game in single player mode. Since '
                               '3.0 there is no LAN, so playing alone is single player: the Doctor can unlock it.',
                               'doctor', sites=sp['sites']))
    return items, False


def _source(path, diag, codes):
    src = diag.get('restored')
    if src and os.path.isfile(src):
        return src
    if 'ntfs_copy' in codes:
        try:
            with unprotect.quiet():
                src = unprotect.restore_copy(path)[0]
        except Exception:
            src = None
        if src:
            return src
    if 'w3xe' in codes:
        try:
            with unprotect.quiet():
                src = unprotect.restore_w3xe(path)[0]
        except Exception:
            src = None
        if src:
            return src
    return path


@mpqread.whole_map_kept()
@jass_ast.nodes_kept()
def check(path, progress=None, diag=None, version=None):
    version = _version(version)
    p = progress or _nothing
    res = {'verdict': None, 'items': [], 'script': None, 'size': None, 'models': 0, 'version': version or '3.0',
           'made_for': None}
    items = res['items']
    p('Reading the archive')
    if diag is None:
        try:
            with unprotect.quiet():
                diag = unprotect.diagnose(path)
        except Exception as e:
            items.append(_item('unreadable', 'warning', 'The file cannot be read (%s).' % unprotect._error(e), 'none'))
            return _finish(res, True)
    res['script'], res['size'] = diag.get('script'), diag.get('byte_size')
    state = diag.get('fixable')
    if state == 'not_a_map':
        items.append(_item('not_a_map', 'warning', 'The file is not a Warcraft III map.', 'none'))
        return _finish(res, True)
    if state == 'cannot_read':
        items.append(_item('unreadable', 'warning', 'The archive cannot be read (%s).' % diag.get('err'), 'none'))
        return _finish(res, True)
    if state == 'incomplete':
        items.append(_item('truncated', 'blocker', 'The file is cut short: the end of the archive, where its tables '
                           'are, is missing. Only a complete copy can run.', 'none'))
        return _finish(res, False)
    if not version:
        if (res['size'] or 0) > MAX_MAP:
            items.append(_item('map_too_large', 'blocker', 'The map is %s; the game does not list maps above 512 MiB.'
                               % _mb(res['size']), 'none', size=res['size']))
        else:
            bw = map_size.bnet_warning(res['size'])
            if bw:
                items.append(_item('map_too_large_bnet', 'warning', bw, 'doctor', size=res['size']))
    prot = diag.get('protections') or []
    codes = [x['code'] for x in prot]
    for x in prot:
        if x['code'] in _ARCHIVE:
            code, sev, text, fix = _ARCHIVE[x['code']]
            if x['code'] == 'unreadable_tables' and unprotect.is_carvable(diag):
                text, fix = text + ' The files are in the archive: the Doctor rebuilds it.', 'doctor'
            items.append(_item(code, sev, text, fix))
    for x in prot:
        if x['code'] == 'webp_art':
            items.append(_item('webp_textures', 'warning',
                               '%d textures of the map are WebP images under a .blp or .tga name, which only the '
                               "map's own plugin draws: in Reforged the models show without them. Fix map converts "
                               'them to real BLP/TGA.' % (x.get('textures') or 0), 'doctor',
                               textures=x.get('textures') or 0))
        if x['code'] == 'xor_art':
            items.append(_item('xor_encrypted_art', 'blocker',
                               '%d models and %d textures of the map are encrypted (a 16-byte XOR) for the platform '
                               'plugin, which Reforged does not load: in Reforged they do not show. Fix map decodes '
                               'them, and Port does it by itself.' % (x.get('mdx') or 0, x.get('blp') or 0), 'doctor',
                               models=x.get('mdx') or 0, textures=x.get('blp') or 0))
    protections = [c for c in PROTECTIONS if c in codes]
    if protections:
        items.append(_item('protected_archive', 'info', 'The archive is protected against editing tools. The game '
                           'still reads it; the Doctor removes the protection, which only matters to open or change '
                           'the map.', 'doctor', protections=protections))
    for x in prot:
        if x['code'] in _SLK and not version:
            code, sev, text = _SLK[x['code']]
            items.append(_item(code, sev, text, 'doctor', count=x.get('n'), files=x.get('file_set')))
    if diag.get('kind') == 'campaign_info':
        from doctor.data import campaign_info
        try:
            camp = campaign_info.read(path) or {}
        except Exception:
            camp = {}
        maps = [m for m in camp.get('maps') or [] if m.get('title') or m.get('file')]
        text = 'This is a campaign: check each of its maps on its own.'
        if camp.get('name') and not camp.get('error'):
            text = 'This is the campaign "%s"%s, with %d map%s%s: check each of its maps on its own.' % (
                camp['name'], ' by %s' % camp['author'] if camp.get('author') else '', len(maps),
                '' if len(maps) == 1 else 's',
                ' (%s%s)' % (', '.join(m['title'] or m['file'] for m in maps[:6]), ', ...' if len(maps) > 6 else '')
                if maps else '')
        items.append(_item('campaign', 'info', text, 'none', name=camp.get('name'), author=camp.get('author'),
                           maps=maps[:60]))
        return _finish(res, True)
    unknown = False
    src = _source(path, diag, codes)
    extra = {}
    if res['script'] in ('jass', 'lua'):
        try:
            found, unknown = _script_items(src, diag, p, version, extra)
        except Exception as e:
            found, unknown = [_item('script_unreadable', 'warning', 'The script could not be checked (%s).'
                                    % unprotect._error(e), 'none')], True
        items += found
    elif res['script'] is None and not any(x['severity'] == 'blocker' for x in items):
        items.append(_item('no_script', 'warning', 'The map has no script the game can find.', 'none'))
        unknown = True
    res['made_for'] = extra.get('made_for')
    if res['made_for'] is None and res['script'] in ('kkwe', 'j2b'):
        res['made_for'] = _made_for_archive(src, res['size'], res['script'])
    if version:
        items += limit_items(version, res['size'], res['made_for'])
    if res['script'] != 'kk_encrypted' and not unknown:
        found, res['models'] = model_items(src, p, version)
        items += found
        if not version:
            p('Checking the object data')
            items += object_items(src)
            p('Checking the frame files, the game files and the model paths')
            items += check_items(src, res.get('made_for'))
        p('Checking the imported files')
        items += import_items(src)
        p('Checking the textures')
        items += texture_items(src)
        if not version:
            p('Checking the icons')
            items += icon_items(src)
            p('Checking the console')
            items += console_items(src)
    return _finish(res, unknown)
