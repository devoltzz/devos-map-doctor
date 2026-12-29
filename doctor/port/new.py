# The port rules: the diagnosis of a platform map and the parts of the layer it needs.
import math
import os
import pprint
import subprocess
import sys

from doctor.port import fast_rx as re


HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, 'model')
REF = os.path.normpath(os.path.join(HERE, '..', 'ref', '3.0'))

LAYER_FIELDS = ['unit.file', 'unit.rangeN1', 'item.Art', 'item.Name', 'item.Ubertip']
EMPTY_EXPECTED = {
    'data_bytes': None,
    'lbkkapi': None,
    'typecast': None,
    'shadowed': None,
    'class1': None,
    'translation': None,
    'effects': None,
    'statuses': None,
    'engine': None,
    'ui_local': None,
    'desync': None,
}
RX_NATIVE = re.compile(r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+(\w+)[ \t]+takes[^\r\n]*')
RX_FUNCTION = re.compile(r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes')
RX_TEMPLATE = re.compile(r'\{\{([A-Z0-9_]+)\}\}')
ALWAYS_NAMES = ['(listfile)', 'war3map.j', 'war3map.lua', 'scripts\\war3map.j', 'war3map.w3i', 'war3map.wts',
                'war3map.w3e', 'war3map.w3u', 'war3map.w3t', 'war3map.w3a', 'war3map.w3b', 'war3map.w3d',
                'war3map.w3h', 'war3map.w3q', 'war3map.doo', 'war3mapUnits.doo', 'war3map.imp', 'war3map.mmp',
                'war3map.shd', 'war3map.wpm', 'war3mapMisc.txt', 'war3mapSkin.txt', 'war3mapExtra.txt',
                'war3mapMap.blp', 'war3mapPreview.tga', 'kkmap.jc', 'kkmap.jc1', 'UI\\template.fdf',
                'Scripts\\Blizzard.j', 'Scripts\\common.j']


def log(s=''):
    print(s)
    sys.stdout.flush()


def run_action(label, cmd, cwd, log_file):
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable] + cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=env)
    out = (r.stdout or '') + (r.stderr or '')
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    open(log_file, 'w', encoding='utf-8').write(out)
    last_unit = next((line for line in reversed(out.strip().splitlines()) if line.strip()), '')
    log('   [%s] code %d -- %s  (log: %s)' % (label, r.returncode, last_unit[:150], os.path.basename(log_file)))
    return r.returncode, out


def model(fname, value_list):
    t = open(os.path.join(TEMPLATE, fname + '.template'), encoding='utf-8').read()
    value_list = dict(TEMPLATE_DEFAULTS, **value_list)

    def swap(m):
        if m.group(1) not in value_list:
            raise SystemExit('model %s: the value of {{%s}} is missing' % (fname, m.group(1)))
        return str(value_list[m.group(1)])
    return RX_TEMPLATE.sub(swap, t)


def save(file_path, body_text):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, 'w', encoding='utf-8', errors='surrogateescape', newline='\n') as f:
        f.write(body_text)


def render(v, indent_trim=4):
    t = pprint.pformat(v, width=110, sort_dicts=False)
    return t.replace('\n', '\n' + ' ' * indent_trim)


PANEL_PARTS = ('KK:kk_ui.j', 'out/out_ui_dados.j', 'KK:kk_painel.j', 'out/out_painel_dados.j')
TEMPLATE_DEFAULTS = {'REPO_REL': "'..', '..'",
                     'MAIN_LOCALS': 'False',
                     'SMARTCAST': 'False',
                     'FRAME_READS': 'False', 'INFO_BAR_OFF': 'False', 'KEY_BOX': 'False',
                     'LAYER_GLOBALS_ON_TOP': 'False'}


def layer_parts(jn=False, blizzard=False, ujapi=False, panel=False, smartcast=False):
    return (
        [
            'KK:part_0_natives.j',
            'KK:part_1_types.j',
            'out/slk_campos_tabela.j',
            ('KK:part_natives.j', 'out_profile_slots.j'),
            'KK:part_3_save2.j',
            'KK:part_2_profile.j',
            'KK:part_13_hooks.j',
            'KK:part_14_states.j',
            'KK:part_15_time.j',
            'KK:part_16_hash.j',
            'out_sh_chars.j',
            'out_seqs.j',
            'out_anim_names.j',
            'KK:part_17_quick_save.j',
            'KK:part_18_network_profile.j',
            'KK:kk_natives_extra.j',
            'KK:kk_natives_extra2.j',
            'KK:kk_natives_extra3.j',
            'KK:kk_deferred_save.j',
            'KK:kk_profiles_wait.j',
            'KK:kk_engine.j',
        ]
        + (['KK:kk_jn.j', 'KKN:nat_jn.j'] if jn else [])
        + ['KKN:nat_blizzard.j', 'KKN:nat_shop.j', 'KKN:nat_dzapi.j', 'KKN:nat_relatives.j', 'KKN:nat_emulated.j']
        + (['KKN:nat_ujapi.j', 'KKN:nat_ujapi_eq.j'] if ujapi else [])
        + (list(PANEL_PARTS) if panel else [])
        + (['KK:kk_smartcast.j'] if smartcast else [])
        + (['out_blizzard_mapa.j'] if blizzard else [])
    )


SLK_QUERY_ONLY = ('upgradedata.slk',)


def slk_mode(units):
    return os.path.isdir(units) and any(
        f.lower().endswith('.slk') and f.lower() not in SLK_QUERY_ONLY and os.path.getsize(os.path.join(units, f))
        for f in os.listdir(units))


def smartcast_enabled(body_text):
    from doctor.port import smartcast
    d = smartcast.detect(body_text)
    if d is None:
        return False, None
    if d['failures']:
        return False, 'the library is there and stays neutral (the keys dead): ' + '; '.join(d['failures'])[:300]
    if not d['record_count']:
        return False, 'the library is there with no key registration (the author turned it off)'
    return True, (
        'on: %d key registration(s) of `%s`, keys %s%s'
        % (
            d['record_count'],
            d['handler'],
            ''.join(d['key_codes']),
            '; the key that is on forces ALWAYS' if d['always'] else '',
        )
    )


JN_PARAMETERS = {
    '_sync_note': (
        'KK_SYNC_FATIA: DzSyncData above 200 bytes goes in pieces and the receiver reassembles before firing '
        'the map triggers (part_natives.j, SYNC section): the engine cuts BlzSendSyncData '
        'in ~255 bytes, and the M16 platform delivered the whole text.'
    ),
    'KK_SYNC_FATIA': 'true',
}


def natives_of(body_text):
    return set(m.group(1) for m in RX_NATIVE.finditer(body_text))


RX_LITERAL = r'\s*[!=]=\s*"((?:[^"\\\n]|\\.)*)"'


def _close_parens(t, i):
    max_depth = 1
    while i < len(t):
        c = t[i]
        if c == '"':
            i += 1
            while i < len(t) and t[i] not in '"\n':
                i += 2 if t[i] == '\\' else 1
        elif c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
            if max_depth == 0:
                return i + 1
        elif c == '\n':
            return -1
        i += 1
    return -1


def free_daily(body_text, literal):
    if not literal:
        return 'false'
    line_list = body_text.replace('\r\n', '\n').split('\n')
    forms = [re.escape(literal)]
    try:
        raw_bytes = literal.encode('utf-8').decode('latin-1')
    except UnicodeError:
        raw_bytes = literal
    if raw_bytes != literal:
        forms.append(re.escape(raw_bytes))
    rx_if = re.compile(r'^\s*(?:if|elseif)\b.*==\s*"(?:%s)"\s*then\s*$' % '|'.join(forms))
    for i, line in enumerate(line_list):
        if not rx_if.match(line):
            continue
        max_depth = 0
        for l2 in line_list[i + 1:i + 400]:
            s = l2.strip()
            if re.match(r'^if\b', s):
                max_depth += 1
            elif s.startswith('endif'):
                if max_depth == 0:
                    break
                max_depth -= 1
            elif re.match(r'^else(?:if)?\b', s) and max_depth == 0:
                break
            if 'JNDailySave' in s:
                return 'true'
    return 'false'


def return_literal(body_text, natives):
    t = body_text.replace('\r\n', '\n').replace('\r', '\n')
    for nat in natives:
        for m in re.finditer(r'\b%s\s*\(' % re.escape(nat), t):
            begin = t.rfind('\n', 0, m.start()) + 1
            if re.match(r'[ \t]*(?:constant[ \t]+)?native\b', t[begin:m.start()]):
                continue
            end_pos = _close_parens(t, m.end())
            if end_pos < 0:
                continue
            matches = []
            c = re.match(RX_LITERAL, t[end_pos:end_pos + 400])
            if c:
                matches.append(c.group(1))
            a = re.search(r'\bset[ \t]+(\w+(?:\[[^\]\n]*\])?)[ \t]*=[ \t]*$', t[begin:m.start()])
            if not matches and a:
                matches = [x.group(1) for x in re.finditer(r'(?<![\w\]])' + re.escape(a.group(1)) + RX_LITERAL, t)]
                if all(re.match(r'^-?\d*$', x) for x in matches) and '[' not in a.group(1):
                    for c in re.finditer(r'\bset[ \t]+(\w+)[ \t]*=[ \t]*%s[ \t]*$' % re.escape(a.group(1)), t, re.M):
                        matches += [x.group(1) for x in re.finditer(r'(?<![\w\]])' + re.escape(c.group(1)) + RX_LITERAL,
                                                                     t)]
                matches.sort(key=lambda s: bool(re.match(r'^-?\d*$', s)))
            if a:
                _ach286 = [x.group(1) for x in re.finditer(
                    r'\bJNStringContains\s*\(\s*%s\s*,\s*"((?:[^"\\\n]|\\.)*)"\s*\)' % re.escape(a.group(1)), t)]
                _ach286 = [x for x in _ach286
                           if '성공' in _jass_text(x) or 'success' in _jass_text(x).lower()]
                if _ach286:
                    _ach286.sort(key=lambda s: bool(re.match(r'^-?\d*$', s)))
                    matches = _ach286 + matches
            if not matches:
                matches = _literal_over_network(t, m.start(), a.group(1) if a else None)
            matches = [x for x in matches if _jass_text(x) not in JN_FAILURE_REPLIES]
            if matches:
                return _jass_text(matches[0])
    return None


JN_FAILURE_REPLIES = ('서버와 연결이 끊겨있습니다', 'M16Tool서버에 접속할 수 없거나 저장이 실패하였습니다',
                      '저장이 실패하였습니다.')


def _jass_text(lit):
    try:
        return lit.encode('latin-1').decode('utf-8')
    except UnicodeError:
        return lit


def _literal_over_network(t, pos, var):
    rx_sync = r'\bDzSyncData(?:Immediately)?[ \t]*\([ \t]*("(?:[^"\\\n]|\\.)*"|\w+)[ \t]*,'
    prefixes = []
    if var:
        end_pos = t.find('endfunction', pos)
        body = t[pos:end_pos if end_pos >= 0 else len(t)]
        for s in re.finditer(rx_sync + r'([^\n]*)', body):
            if re.search(r'(?<![\w\]])%s\b' % re.escape(var), s.group(2)):
                prefixes.append(s.group(1))
    else:
        begin = t.rfind('\n', 0, pos) + 1
        s = re.search(rx_sync, t[begin:pos])
        if s:
            prefixes.append(s.group(1))
    matches = []
    for p in prefixes:
        for r in re.finditer(r'\bDzTriggerRegisterSyncData[ \t]*\([ \t]*(\w+)[ \t]*,[ \t]*%s[ \t]*,' % re.escape(p), t):
            action_match = re.compile(r'\bTriggerAddAction[ \t]*\([ \t]*%s[ \t]*,[ \t]*function[ \t]+(\w+)[ \t]*\)'
                                      % re.escape(r.group(1))).search(t, r.end())
            if not action_match:
                continue
            f = re.compile(
                r'(?ms)^[ \t]*function[ \t]+%s\b.*?^[ \t]*endfunction' % re.escape(action_match.group(1))
            ).search(t)
            if not f:
                continue
            for c in re.finditer(RX_LITERAL, f.group(0)):
                lit = c.group(1)
                if len(_jass_text(lit)) > 1 and not re.match(r'^-?\d*$', lit):
                    matches.append(lit)
            if matches:
                return matches
    return matches


RX_GAME_END = re.compile(r'\b(?:EndGame|CustomDefeatBJ|CustomDefeatDialogBJ|RemovePlayer|RemovePlayerSimple)\s*\(')


def jnuse_gate(body_text):
    t = body_text.replace('\r\n', '\n').replace('\r', '\n')
    if 'JNUse' not in t:
        return 'false'
    name_list = set(m.group(1) for m in re.finditer(r'\bset[ \t]+(\w+)[ \t]*=[ \t]*JNUse[ \t]*\([ \t]*\)', t))
    rx = re.compile(r'\bJNUse[ \t]*\([ \t]*\)' + ''.join(r'|\b%s\b' % re.escape(n) for n in name_list))
    rx_negate = re.compile(
        r'\bnot[ \t(]+(?:JNUse[ \t]*\([ \t]*\)' + ''.join(r'|%s\b' % re.escape(n) for n in name_list) + ')'
    )
    line_list = t.split('\n')
    for k, ln in enumerate(line_list):
        if re.match(r'[ \t]*(?:if|elseif)\b', ln) and rx_negate.search(ln):
            block_entry = []
            for line in line_list[k + 1:k + 16]:
                if re.match(r'[ \t]*(?:else|elseif|endif)\b', line):
                    break
                block_entry.append(line.strip())
            if any(re.match(r'return\b', line) for line in block_entry):
                return 'true'
    bodies = [(m.group(1), m.group(0)) for m in
              re.finditer(r'(?ms)^[ \t]*function\s+(\w+)\b[^\n]*\n.*?^[ \t]*endfunction', t)]
    fatal_funcs = set()
    for fname, body in bodies:
        if RX_GAME_END.search(body):
            fatal_funcs.add(fname)
    if fatal_funcs:
        while True:
            rx_fatal = re.compile(
                r'(?:\b(?:%s)[ \t]*\(|\bfunction[ \t]+(?:%s)\b)'
                % (
                    '|'.join(re.escape(n) for n in sorted(fatal_funcs)),
                    '|'.join(re.escape(n) for n in sorted(fatal_funcs)),
                )
            )
            new_ones = set(fname for fname, body in bodies if fname not in fatal_funcs and rx_fatal.search(body))
            if not new_ones:
                break
            fatal_funcs |= new_ones
    for fname, body in bodies:
        if fname not in fatal_funcs:
            continue
        for ln in body.split('\n'):
            if re.match(r'[ \t]*(?:if|elseif)\b', ln) and rx.search(ln):
                return 'true'
    if name_list:
        rx_var = re.compile(r'\b(?:%s)\b' % '|'.join(re.escape(n) for n in name_list))
        for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', t):
            if re.search(r'\bJNObjectCharacter(?:Init|Save)[ \t]*\(', body) and any(
                    re.match(r'[ \t]*(?:if|elseif)\b', line) and rx_var.search(line) for line in body.split('\n')):
                return 'true'
    rx_use = re.compile(r'\bJNUse[ \t]*\([ \t]*\)')
    for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', t):
        if re.search(r'\bJNObject(?:Character|User)(?:Init|Save)[ \t]*\(', body) and any(
                re.match(r'[ \t]*(?:if|elseif)\b', line) and rx_use.search(line) for line in body.split('\n')):
            return 'true'
    for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', t):
        if rx.search(body) and re.search(r'\bJNObject(?:Map|Character|User)\w*[ \t]*\(', body):
            return 'true'
    return 'false'


def clock_gate(body_text):
    out = {}
    if re.search(r'\b(?:JNServerTime|JNGetLocalDateTime)\s*\(', body_text):
        out.update({'KK_JN_RELOGIO': 'true', 'KK_JN_DATA': 'true'})
    elif re.search(r'\bJNServerUnixTime\s*\(', body_text):
        out['KK_JN_RELOGIO'] = 'true'
    if re.search(r'\b(?:JNGetLocalUnixTime|JNGetLocalDateTime)\s*\(', body_text):
        out.update({'KK_JN_RELOGIO': 'true', 'KK_JN_RELOGIO_LOCAL': 'true'})
    return out


RX_MIX = re.compile(r'\bJNGetModuleHandle[ \t]*\([ \t]*"([^"\r\n]*)"[ \t]*\)[ \t]*((?:[!=]=)[ \t]*0\b(?![.\w]))?')


def ex_cooldown_gate(body_text):
    t = re.sub(r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+EX(?:Get|Set)AbilityState\b[^\r\n]*', '', body_text)
    return 'true' if re.search(r'\bEX(?:Get|Set)AbilityState\s*\(', t) else 'false'


def mix_gate(body_text):
    mix = [m for m in RX_MIX.finditer(body_text) if m.group(1).lower().endswith('.mix')]
    if mix and all(m.group(2) for m in mix):
        return {'KK_JN_MIX': 'true'}
    return {}


def jninit_gate(body_text):
    t = body_text
    if re.search(r'\b(?:User)?StorageDownload___', t):
        return 'true'
    if re.search(r'==\s*\(?\s*-\s*1\b', t) and re.search(r'==\s*\(?\s*-\s*2\b', t) and \
            re.search(r'==\s*\(?\s*-\s*3\b', t) and 'JNObject' in t and 'Init' in t:
        return 'true'
    for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', t.replace('\r\n', '\n')):
        for m in re.finditer(r'\bset[ \t]+(\w+)[ \t]*=[ \t]*JNObject(?:Character|User)Init[ \t]*\(', body):
            if re.search(r'\b%s[ \t]*[!=]=[ \t]*\(?[ \t]*-[ \t]*3\b' % re.escape(m.group(1)), body):
                return 'true'
    return 'false'


def jnregex_gate(body_text):
    if re.search(r'\bJNStringRegex\s*\(', body_text):
        return 'true'
    for m in re.finditer(r'\bJNStringCount[ \t]*\(', body_text):
        end_pos = _close_parens(body_text, m.end())
        if end_pos < 0:
            continue
        args, max_depth, i, cut = body_text[m.end():end_pos - 1], 0, 0, None
        while i < len(args) and cut is None:
            c = args[i]
            if c == '"':
                i += 1
                while i < len(args) and args[i] != '"':
                    i += 2 if args[i] == '\\' else 1
            elif c == '(':
                max_depth += 1
            elif c == ')':
                max_depth -= 1
            elif c == ',' and max_depth == 0:
                cut = i
            i += 1
        lits = re.findall(r'"((?:[^"\\\n]|\\.)*)"', args[cut + 1:]) if cut is not None else []
        if any(re.search(r'[\[\](){}.*+?^$|]|\\\\', s) for s in lits):
            return 'true'
    return 'false'


RX_PLUGIN = re.compile(r'\bJNServerPluginVersion[ \t]*\([ \t]*\)[ \t]*(<=|<|>=|>|==)[ \t]*\(?[ \t]*(\d+)')


def jnplugin_gate(body_text):
    v = None
    for ln in body_text.replace('\r\n', '\n').split('\n'):
        code = ln.split('//', 1)[0]
        for m in RX_PLUGIN.finditer(code):
            n = int(m.group(2)) + (1 if m.group(1) in ('<=', '>') else 0)
            v = n if v is None else max(v, n)
    return v


RX_STATE_14 = re.compile(r'ConvertUnitState\s*\(\s*(?:0[xX]0*14|\$0*14|20)\s*\)|\bUNIT_STATE_DAMAGE_MIN\b|'
                         r'\bDB_estado_le\s*\([^()]*(?:\([^()]*\)[^()]*)*,\s*0[xX]14\s*\)')


def ui_alpha(body_text):
    return 'true' if 'DzFrameSetText' in body_text and re.search(r'\|[cC]00[0-9A-Fa-f]{6}', body_text) else 'false'


RX_FDF_BUTTON = re.compile(
    r'(?<![\w"])Frame\s+"(?:BUTTON|GLUEBUTTON|GLUETEXTBUTTON|SIMPLEBUTTON)"\s+"([^"|\\]+)"', re.I
)


def _jass_close_call(t, i):
    max_depth = 1
    n = len(t)
    while i < n:
        c = t[i]
        if c == '"':
            i += 1
            while i < n and t[i] != '"':
                i += 2 if t[i] == '\\' else 1
            i += 1
            continue
        if c == "'":
            i += 1
            while i < n and t[i] != "'" and t[i] != '\n':
                i += 2 if t[i] == '\\' else 1
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            i = t.find('\n', i)
            if i < 0:
                return -1
            continue
        if c == '(':
            max_depth += 1
        elif c == ')':
            max_depth -= 1
            if max_depth == 0:
                return i + 1
        i += 1
    return -1


def _jass_arguments(t, begin, end_pos):
    out, paren_depth, i, first_pos = [], 0, begin, begin
    while i < end_pos:
        c = t[i]
        if c == '"':
            i += 1
            while i < end_pos and t[i] != '"':
                i += 2 if t[i] == '\\' else 1
            i += 1
            continue
        if c == "'":
            i += 1
            while i < end_pos and t[i] != "'":
                i += 2 if t[i] == '\\' else 1
            i += 1
            continue
        if c in '([':
            paren_depth += 1
        elif c in ')]':
            paren_depth -= 1
        elif c == ',' and paren_depth == 0:
            out.append(t[first_pos:i])
            first_pos = i + 1
        i += 1
    if t[first_pos:end_pos].strip() or out:
        out.append(t[first_pos:end_pos])
    return out


def _jass_literal(body_text):
    e = body_text.lstrip()
    if not e.startswith('"'):
        return None
    i, n, out = 1, len(e), []
    while i < n:
        c = e[i]
        if c == '\\' and i + 1 < n:
            out.append(e[i + 1])
            i += 2
            continue
        if c == '"':
            return ''.join(out), e[i + 1:]
        out.append(c)
        i += 1
    return None


def fdf_buttons(extract, body_text):
    if 'DzCreateFrame' not in body_text or not extract or not os.path.isdir(extract):
        return None
    fdf_names = set()
    for d, _ds, fs in os.walk(extract):
        for f in fs:
            if f.lower().endswith('.fdf'):
                t = open(os.path.join(d, f), 'rb').read().decode('latin-1')
                fdf_names.update(m.group(1) for m in RX_FDF_BUTTON.finditer(t))
    if not fdf_names:
        return None
    t = body_text.replace('\r\n', '\n').replace('\r', '\n')
    exact_names, prefixes, script_flow, call_vars = set(), set(), {}, []
    for m in re.finditer(r'\bDzCreateFrame\s*\(', t):
        end_pos = _jass_close_call(t, m.end())
        if end_pos < 0:
            continue
        args = _jass_arguments(t, m.end(), end_pos - 1)
        if not args:
            continue
        expr = args[0]
        lit = _jass_literal(expr)
        if lit is not None:
            val, rest = lit
            if rest.strip() == '':
                exact_names.add(val)
            elif rest.lstrip().startswith('+') and val:
                prefixes.add(val)
        elif re.match(r'^[A-Za-z_]\w*$', expr.strip()):
            call_vars.append((m.start(), expr.strip()))
    if call_vars:
        func_defs = []
        for m in re.finditer(r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes[ \t]+([^\n]*?)[ \t]+returns\b', t):
            end_pos = t.find('\nendfunction', m.end())
            if end_pos < 0:
                continue
            raw = m.group(2).strip()
            if raw == 'nothing' or raw == '':
                param_parts = []
            else:
                param_parts = [p.strip().rsplit(' ', 1)[-1] for p in raw.split(',') if p.strip()]
            func_defs.append((m.start(), end_pos + 12, m.group(1), param_parts))
        import bisect
        starts = [f[0] for f in func_defs]

        def _function_at(pos):
            i = bisect.bisect_right(starts, pos) - 1
            if i >= 0 and pos <= func_defs[i][1]:
                return func_defs[i][2], func_defs[i][3]
            return None, None

        for pos, var in call_vars:
            fn, param_parts = _function_at(pos)
            if fn is not None and var in param_parts:
                script_flow.setdefault(fn, set()).add(param_parts.index(var))
        done = set()
        work_queue = [(fn, idx) for fn, idxs in script_flow.items() for idx in idxs]
        while work_queue:
            fn, idx = work_queue.pop()
            if (fn, idx) in done:
                continue
            done.add((fn, idx))
            for m in re.finditer(r'(?<![\w.])%s\s*\(' % re.escape(fn), t):
                end_pos = _jass_close_call(t, m.end())
                if end_pos < 0:
                    continue
                args = _jass_arguments(t, m.end(), end_pos - 1)
                if idx >= len(args):
                    continue
                expr = args[idx]
                lit = _jass_literal(expr)
                if lit is not None:
                    val, rest = lit
                    if rest.strip() == '':
                        exact_names.add(val)
                    elif rest.lstrip().startswith('+') and val:
                        prefixes.add(val)
                    continue
                e = expr.strip()
                if re.match(r'^[A-Za-z_]\w*$', e):
                    pfn, param_names = _function_at(m.start())
                    if pfn is not None and e in param_names:
                        pi = param_names.index(e)
                        if (pfn, pi) not in script_flow.setdefault(pfn, set()):
                            script_flow[pfn].add(pi)
                            work_queue.append((pfn, pi))
    in_use = set(n for n in fdf_names if n in exact_names)
    for pre in prefixes:
        in_use.update(n for n in fdf_names if n.startswith(pre))
    if not in_use:
        return None
    return '|%s|' % '|'.join(sorted(in_use))


def buttons_in_chunks(listing, chunks=8, byte_size=1000, hash_key='KK_UI_BOTOES_%d'):
    name_list = [n for n in listing.split('|') if n]
    out, current, i = {}, '|', 1
    for n in name_list:
        if len(current) + len(n) + 1 > byte_size:
            out[hash_key % i] = current
            i += 1
            current = '|'
            if i > chunks:
                break
        current += n + '|'
    if i <= chunks:
        out[hash_key % i] = current
    for k in range(1, chunks + 1):
        out.setdefault(hash_key % k, '')
    return out


RX_FDF_BUTTON_OPEN = re.compile(r'(?<![\w"])Frame\s+"(?:BUTTON|GLUEBUTTON|GLUETEXTBUTTON)"\s+"([^"|\\=]+)"\s*'
                                r'(?:INHERITS\s+(?:WITHCHILDREN\s+)?"[^"]*"\s*)?\{', re.I)
RX_FDF_HOTKEY = re.compile(r'\bControlShortcutKey\s+"([A-Za-z0-9])"')
HOTKEY_BUTTON_FIELDS = {'controlshortcutkey', 'width', 'height', 'setpoint', 'setallpoints', 'tabfocusdefault',
                        'tabfocusnext', 'useactivecontext', 'layerstyle'}


def fdf_hotkeys(extract, body_text, byte_size=1000):
    if not extract or not os.path.isdir(extract):
        return None
    pairs = {}
    for d, _ds, fs in os.walk(extract):
        for f in sorted(fs):
            if not f.lower().endswith('.fdf'):
                continue
            t = open(os.path.join(d, f), 'rb').read().decode('latin-1')
            t = re.sub(r'//[^\n]*', '', t)
            for m in RX_FDF_BUTTON_OPEN.finditer(t):
                max_depth, i = 1, m.end()
                while i < len(t) and max_depth:
                    max_depth += {'{': 1, '}': -1}.get(t[i], 0)
                    i += 1
                body = t[m.end():i - 1]
                if '{' in body:
                    continue
                fields = {c.lower() for c in re.findall(r'(?m)^\s*([A-Za-z]\w*)', body)}
                key_char = RX_FDF_HOTKEY.search(body)
                if key_char and fields <= HOTKEY_BUTTON_FIELDS and '"%s"' % m.group(1) in body_text:
                    pairs[m.group(1)] = ord(key_char.group(1).upper())
    if not pairs:
        return None
    listing = '|'
    for fname in sorted(pairs):
        item = '%s=%d|' % (fname, pairs[fname])
        if len(listing) + len(item) > byte_size:
            break
        listing += item
    return listing


def empty_sync(body_text):
    return 'true' if re.search(r'\bDzSyncData(?:Immediately)?\s*\([^,()]+,\s*""\s*\)', body_text) else 'false'


RX_SYNC_PIECE = re.compile(r'"(?:[^"\\\r\n]|\\.)*"|//[^\r\n]*|\b(function|endfunction|loop|endloop)\b|'
                           r'\b(DzSyncData(?:Immediately)?)[ \t]*\(')
SYNC_BURST_SITES = 8


def sync_burst(body_text):
    matches = []
    fname, sitios, in_loop, laco = None, 0, False, 0
    for m in RX_SYNC_PIECE.finditer(body_text):
        hash_key, sync = m.group(1), m.group(2)
        if hash_key == 'function':
            r = re.match(r'[ \t]+([A-Za-z_][A-Za-z0-9_]*)[ \t]+takes\b', body_text[m.end():m.end() + 300])
            if r:
                fname, sitios, in_loop, laco = r.group(1), 0, False, 0
        elif hash_key == 'endfunction':
            if fname and sitios and (in_loop or sitios >= SYNC_BURST_SITES):
                matches.append((fname, sitios, in_loop))
            fname, sitios, in_loop, laco = None, 0, False, 0
        elif hash_key == 'loop':
            laco += 1
        elif hash_key == 'endloop':
            laco = max(0, laco - 1)
        elif sync and fname:
            begin = body_text.rfind('\n', 0, m.start()) + 1
            if re.match(r'[ \t]*(?:constant[ \t]+)?native\b', body_text[begin:m.start()]):
                continue
            sitios += 1
            in_loop = in_loop or laco > 0
    matches.sort(key=lambda x: (-x[1], x[0]))
    return ('true' if matches else 'false'), matches


def _call(body_text, native, args=r'[^\n]*'):
    for m in re.finditer(r'\b%s[ \t]*\(%s' % (re.escape(native), args), body_text):
        begin = body_text.rfind('\n', 0, m.start()) + 1
        if not re.match(r'[ \t]*(?:constant[ \t]+)?native\b', body_text[begin:m.start()]):
            return True
    return False


def wide_ui(body_text):
    return 'true' if re.search(r'\bDzEnableWideScreen[ \t]*\([ \t]*true[ \t]*\)', body_text) else 'false'


def ui_mouse_pos(body_text):
    if 'DzSetMousePos' not in body_text:
        return 'false'
    for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', body_text):
        if re.search(r'\bDzSetMousePos[ \t]*\(', body) and re.search(r'\bDzGetMouse[XY]Relative[ \t]*\(', body):
            return 'true'
    return 'false'


def ui_borders(body_text):
    for m in re.finditer(r'\bDzFrameEditBlackBorders[ \t]*\(', body_text):
        begin = body_text.rfind('\n', 0, m.start()) + 1
        if re.match(r'[ \t]*(?:constant[ \t]+)?native\b', body_text[begin:m.start()]):
            continue
        args, level, k = [''], 1, m.end()
        while k < len(body_text) and level and body_text[k] != '\n':
            c = body_text[k]
            level += (c == '(') - (c == ')')
            if level == 1 and c == ',':
                args.append('')
            elif level:
                args[-1] += c
            k += 1
        if len(args) == 2 and re.fullmatch(r'[\d \t.()*/+\-]+', args[1]) and '**' not in args[1]:
            try:
                if eval(args[1], {'__builtins__': {}}) == 0:
                    return 'true'
            except (SyntaxError, ZeroDivisionError, TypeError):
                pass
    return 'false'


def ui_portrait(body_text):
    return (
        'true'
        if re.search(r'\bDzFrameClearAllPoints[ \t]*\([ \t]*\(?[ \t]*DzFrameGetPortrait[ \t]*\([ \t]*\)', body_text)
        else 'false'
    )


def ui_mini(body_text):
    clean = re.search(r'\bDzFrameClearAllPoints[ \t]*\([ \t]*\(?[ \t]*DzFrameGetMinimapButton[ \t]*\(', body_text)
    anchor_text = re.search(
        r'\bDzFrameSet(?:Point|AbsolutePoint|AllPoints)[ \t]*\([ \t]*\(?[ \t]*DzFrameGetMinimapButton[ \t]*\(',
        body_text,
    )
    return 'true' if clean and not anchor_text else 'false'


def ui_parent(body_text):
    if not re.search(r'\bDzFrameHideInterface[ \t]*\(', body_text):
        return 'false'
    return (
        'true'
        if re.search(r'\bDzFrameGet(?:HeroBarButton|ItemBarButton|MinimapButton)[ \t]*\(', body_text)
        else 'false'
    )


def ui_focus_requested(body_text):
    return 'false' if _call(body_text, 'DzGetMouseFocus') else 'true'


def ui_wheel_requested(body_text):
    if _call(body_text, 'DzTriggerRegisterMouseWheelEvent') or _call(
        body_text, 'DzTriggerRegisterMouseWheelEventByCode'
    ):
        return 'false'
    return 'true'


def ui_move_requested(body_text):
    from doctor.port import layer
    for n in layer.BLOCK_OFF['KK_UI_MOV_PEDIDO']:
        if _call(body_text, n):
            return 'false'
    return 'true'


RX_NAME_BY_TEXT = re.compile(
    r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+(?:DzFrameSetScript|DzFrameSetUpdateCallback)\b'
)


def ui_hover_probe(body_text):
    if not _call(body_text, 'DzCreateFrameByTagName') or not (_call(body_text, 'DzFrameSetScriptByCode')
                                                              or _call(body_text, 'DzFrameSetScript')):
        return 'false'
    from doctor.port import layer
    name_list = [n for v in layer.BLOCK_VETO['KK_UI_HOVER_SONDA']['vetoes'] for n in v[0]]
    name_list.append('DestroyFrame')
    return (
        'false'
        if layer.live_calls(body_text, name_list, assembled=RX_NAME_BY_TEXT.search(body_text) is not None)
        else 'true'
    )


def ui_names(body_text):
    from doctor.port import ui_local
    return 'true' if ui_local.RX_NAME_LIT.search(body_text) else 'false'


def ui_names_ctx(body_text):
    from doctor.port import ui_local
    return 'true' if ui_names(body_text) == 'true' and ui_local.computed_names(body_text) else 'false'


RX_HUD_POINT = re.compile(r'\bDzFrameSet(?:Point|AbsolutePoint)[ \t]*\(')
RX_HUD_DETAIL = re.compile(r'"SimpleInfoPanel(?:Unit|Building|Item|Destructable|Cargo)Detail"')
RX_HUD_FORWARDER = re.compile(
    r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes[^\r\n]*[\r\n][\r\n\t ]*return[ \t]+(DzFrameGet\w+)[ \t]*'
    r'\([^\r\n]*\)[ \t]*[\r\n][\r\n\t ]*endfunction\b'
)


def frame_uses(body_text, native):
    forwards = dict((m.group(1), m.span()) for m in RX_HUD_FORWARDER.finditer(body_text) if m.group(2) == native)
    gaps_found = list(forwards.values())
    uses = []
    for fname in [native] + sorted(forwards):
        for m in re.finditer(r'\b%s[ \t]*\(' % re.escape(fname), body_text):
            if any(a <= m.start() < b for a, b in gaps_found):
                continue
            begin = body_text.rfind('\n', 0, m.start()) + 1
            if re.match(r'[ \t]*(?:(?:constant[ \t]+)?native|function)\b', body_text[begin:m.start()]):
                continue
            n, i = 1, m.end()
            while i < len(body_text) and n and body_text[i] not in '\r\n':
                n += {'(': 1, ')': -1}.get(body_text[i], 0)
                i += 1
            uses.append(body_text[m.end():i - 1].strip() if not n else body_text[m.end():i].strip())
    return uses


def ui_hud(body_text):
    out = {}
    if not RX_HUD_POINT.search(body_text):
        return out
    hero_ids = frame_uses(body_text, 'DzFrameGetHeroBarButton')
    if (frame_uses(body_text, 'DzFrameGetPortrait') or frame_uses(body_text, 'DzFrameGetMinimapButton') or hero_ids
            or RX_HUD_DETAIL.search(body_text)):
        out['KK_UI_FORA'] = 'true'
        out['KK_UI_FORA_HEROI'] = 'true' if hero_ids and all(h in ('0', '(0)') for h in hero_ids) else 'false'
    if frame_uses(body_text, 'DzFrameGetCommandBarButton') and _call(body_text, 'DzFrameSetSize'):
        out['KK_UI_COMANDO_ESCALA'] = 'true'
    if frame_uses(body_text, 'DzFrameGetMinimap'):
        out['KK_UI_MINI_TAMANHO'] = 'true'
    return out


def ui_requests(body_text, with_lua=False, wide=None):
    focus_state = 'false' if with_lua else ui_focus_requested(body_text)
    probe_scan = 'false' if with_lua else ui_hover_probe(body_text)
    if not with_lua and focus_state != 'true' and probe_scan == 'true':
        focus_state = 'true'
    pair = {'KK_UI_FOCO_PEDIDO': focus_state,
            'KK_UI_RODA_PEDIDA': 'false' if with_lua else ui_wheel_requested(body_text),
            'KK_UI_MOV_PEDIDO': 'false' if with_lua else ui_move_requested(body_text),
            'KK_UI_ESCONDE_UMA': 'true'}
    pair['KK_UI_HOVER_SONDA'] = probe_scan if focus_state == 'true' else 'false'
    if wide is not None:
        pair['KK_UI_LARGA_QUIETA'] = 'true' if wide == 'true' else 'false'
    return pair


def ui_hud_lol(body_text):
    for rx in (r'(?m)^\s*integer\s+LoLHUD_LastHover\b', r'(?m)^\s*integer\s+array\s+LoLHUD_SlotAbil\b',
               r'(?m)^\s*unit\s+LoLHUD_Hero\b', r'(?m)^\s*boolean\s+AltDown\b'):
        if not re.search(rx, body_text):
            return 'false'
    for s in 'AFGZQWERD':
        if not re.search(r'(?m)^\s*constant\s+integer\s+SLOT_%s\b' % s, body_text):
            return 'false'
    return 'true'


RX_CARD = re.compile(r'\bJNMemoryGetInteger[ \t]*\([ \t]*\(?[ \t]*\w+[ \t]*\+[ \t]*400[ \t]*\)?[ \t]*\)')


def card_gate(body_text):
    if 'DzFrameGetCommandBarButton' not in body_text or '+400' not in body_text.replace(' ', ''):
        return 'false'
    for body in re.findall(r'(?ms)^[ \t]*function\s+\w+.*?^[ \t]*endfunction', body_text):
        if 'DzFrameGetCommandBarButton' in body and RX_CARD.search(body):
            return 'true'
    return 'false'


RX_MEMORY_READ = re.compile(r'\bJNMemoryGetInteger[ \t]*\(')


def _closing_paren(body_text, i):
    level = 0
    k = i
    n = len(body_text)
    while k < n:
        c = body_text[k]
        if c == '"':
            k += 1
            while k < n and body_text[k] != '"':
                if body_text[k] == '\\' and k + 1 < n:
                    k += 1
                elif body_text[k] in '\r\n':
                    return None
                k += 1
            if k >= n:
                return None
        elif c == '(':
            level += 1
        elif c == ')':
            level -= 1
            if level == 0:
                return k + 1
        elif c in '\r\n':
            return None
        k += 1
    return None


def _no_parens(s):
    s = s.strip()
    while s.startswith('(') and _closing_paren(s, 0) == len(s):
        s = s[1:-1].strip()
    return s


def _b0_base(arg):
    arg = _no_parens(arg)
    level, more = 0, -1
    for k, c in enumerate(arg):
        if c == '(':
            level += 1
        elif c == ')':
            level -= 1
        elif c == '+' and level == 0:
            more = k
    if more <= 0:
        return None
    right_side = _no_parens(arg[more + 1:]).lower()
    try:
        field_value = int(right_side[1:], 16) if right_side.startswith('$') else int(right_side, 0)
    except ValueError:
        return None
    base = arg[:more].strip()
    return base if field_value == 0xB0 and base else None


def frame_b0_reads(body_text):
    pieces, i, n = [], 0, 0
    for m in RX_MEMORY_READ.finditer(body_text):
        if m.start() < i:
            continue
        end_pos = _closing_paren(body_text, m.end() - 1)
        if end_pos is None:
            continue
        inside, n_inside = frame_b0_reads(body_text[m.end():end_pos - 1])
        base = _b0_base(inside)
        pieces.append(body_text[i:m.start()])
        if base is not None:
            pieces.append('KKJN_quadro_b0(%s)' % base)
            n += 1
        else:
            pieces.append(body_text[m.start():m.end()] + inside + ')')
        n += n_inside
        i = end_pos
    if not n:
        return body_text, 0
    pieces.append(body_text[i:])
    return ''.join(pieces), n


def frame_gate(body_text):
    return 'true' if frame_b0_reads(body_text)[1] else 'false'


RX_1D4 = re.compile(r'(?<![0-9A-Za-z_])(?:0[xX]0*1[dD]4|\$0*1[dD]4|468)(?![0-9A-Za-z_])')
RX_FDF_CHECKBOX = re.compile(r'(?<![\w"])Frame\s+"(?:GLUECHECKBOX|CHECKBOX)"\s+"([^"|\\]+)"', re.I)
RX_MOUSE_REG_NULL = re.compile(
    r'(?m)^[ \t]*call[ \t]+DzTriggerRegisterMouseEvent(?:ByCode)?[ \t]*\([ \t]*([A-Za-z_]\w*)[ \t]*,[^,\r\n]+,[^,\r\n]+,[^,\r\n]+,[ \t]*null[ \t]*\)'
)
RX_TRIG_ADD_COND = re.compile(
    r'(?m)^([ \t]*call[ \t]+TriggerAddCondition[ \t]*\([ \t]*([A-Za-z_]\w*)[ \t]*,[ \t]*Condition[ \t]*\([ \t]*function[ \t]+)([A-Za-z_]\w*)([ \t]*\)[ \t]*\))'
)
RX_TRIG_SET = re.compile(r'(?m)^[ \t]*set[ \t]+([A-Za-z_]\w*)[ \t]*=')
RX_QUOTED = re.compile(r'"([^"\\\r\n|]{1,120})"')
RX_CHECKBOX_TYPE = re.compile(r'"(?:GLUE)?CHECKBOX"')


def _opening_of(body_text, j, opens, on_close):
    level = 0
    for k in range(j, -1, -1):
        c = body_text[k]
        if c == on_close:
            level += 1
        elif c == opens:
            level -= 1
            if level == 0:
                return k
        elif c in '\r\n"':
            return None
    return None


def _primary_before(body_text, p):
    j = p - 1
    while j >= 0 and body_text[j] in ' \t':
        j -= 1
    if j < 0:
        return None
    c = body_text[j]
    if c in ')]':
        k = _opening_of(body_text, j, '(' if c == ')' else '[', c)
        if k is None:
            return None
        begin = k
        while begin > 0 and (body_text[begin - 1].isalnum() or body_text[begin - 1] == '_'):
            begin -= 1
        return None if c == ']' and begin == k else begin
    if c.isalnum() or c == '_':
        begin = j
        while begin > 0 and (body_text[begin - 1].isalnum() or body_text[begin - 1] == '_'):
            begin -= 1
        return None if body_text[begin].isdigit() else begin
    return None


def _func_span_for(body_text, pos):
    begin = body_text.rfind('\nfunction ', 0, pos)
    if begin < 0:
        if body_text.startswith('function '):
            begin = 0
        else:
            return 0, 0
    else:
        begin += 1
    end_pos = body_text.find('\nendfunction', pos)
    if end_pos < 0:
        return 0, 0
    return begin, end_pos + len('\nendfunction')


def _is_mem_468(body_text, begin, a, b):
    ln = max(body_text.rfind('\n', 0, begin), body_text.rfind('\r', 0, begin)) + 1
    line_end = body_text.find('\n', b)
    if line_end < 0:
        line_end = len(body_text)
    ln_txt = body_text[ln:line_end]
    if 'JNMemoryGetInteger' in ln_txt or 'JNMemorySetInteger' in ln_txt:
        return True
    if re.match(r'[ \t]*set[ \t]+[A-Za-z_]\w*[ \t]*=', ln_txt):
        fs, close_at = _func_span_for(body_text, begin)
        if close_at > fs:
            body = body_text[fs:close_at]
            if ('JNMemoryGetInteger' in body or 'JNMemorySetInteger' in body) and re.search(
                r'(?<![0-9A-Za-z_])(?:32|0[xX]20|\$20)(?![0-9A-Za-z_])', body
            ):
                return True
    return False


def rewrite_checkbox_1d4(body_text):
    pieces, i, n = [], 0, 0
    for m in RX_1D4.finditer(body_text):
        a, unclosed = m.start() - 1, 0
        while a >= 0 and body_text[a] in ' \t(':
            unclosed += body_text[a] == '('
            a -= 1
        if a < 0 or body_text[a] != '+':
            continue
        b = m.end()
        while unclosed and b < len(body_text) and body_text[b] in ' \t)':
            unclosed -= body_text[b] == ')'
            b += 1
        if unclosed:
            continue
        begin = _primary_before(body_text, a)
        if begin is None or begin < i:
            continue
        k = begin - 1
        while k >= 0 and body_text[k] in ' \t':
            k -= 1
        if k < 0 or not (body_text[k] in '(,=' or re.search(r'\breturn$', body_text[max(0, k - 6):k + 1])):
            continue
        ln = max(body_text.rfind('\n', 0, begin), body_text.rfind('\r', 0, begin)) + 1
        if body_text.count('"', ln, begin) % 2 or '//' in body_text[ln:begin]:
            continue
        if m.group(0) == '468' and not _is_mem_468(body_text, begin, a, b):
            continue
        pieces.append(body_text[i:begin])
        pieces.append('DB_caixa_1d4(%s)' % body_text[begin:a].strip())
        i = b
        n += 1
    if not n:
        return body_text, 0
    pieces.append(body_text[i:])
    return ''.join(pieces), n


def guard_mouse_conditions(body_text):
    if 'DzTriggerRegisterMouseEvent' not in body_text or 'TriggerAddCondition' not in body_text:
        return body_text, 0
    line_list = body_text.split('\n')
    wrappers = []
    seen_wrap = set()
    replacements = 0
    in_func = False
    mouse_vars = set()
    for idx, txt_ln in enumerate(line_list):
        st = txt_ln.lstrip()
        if st.startswith('function ') or st.startswith('constant function '):
            in_func = True
            mouse_vars = set()
            continue
        if st.startswith('endfunction'):
            in_func = False
            mouse_vars = set()
            continue
        if not in_func:
            continue
        ms = RX_TRIG_SET.match(txt_ln)
        if ms:
            mouse_vars.discard(ms.group(1))
            continue
        mr = RX_MOUSE_REG_NULL.match(txt_ln)
        if mr:
            mouse_vars.add(mr.group(1))
            continue
        if mouse_vars:
            mc = RX_TRIG_ADD_COND.match(txt_ln)
            if mc and mc.group(2) in mouse_vars:
                fn = mc.group(3)
                if fn not in ('DB_ui_cond_botao', 'DB_cond_local', 'DB_ui_cond_mouse') and not fn.startswith('KK_mc_'):
                    wname = 'KK_mc_' + fn
                    line_list[idx] = txt_ln[:mc.start(3)] + wname + txt_ln[mc.end(3):]
                    replacements += 1
                    if fn not in seen_wrap:
                        seen_wrap.add(fn)
                        wrappers.append(fn)
    if not replacements:
        return body_text, 0
    wrap_set = set(wrappers)
    out = []
    cur_fn = None
    for txt_ln in line_list:
        out.append(txt_ln)
        mf = re.match(
            r'^[ \t]*(?:constant[ \t]+)?function[ \t]+([A-Za-z_]\w*)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+boolean\b',
            txt_ln,
        )
        if mf and mf.group(1) in wrap_set:
            cur_fn = mf.group(1)
        elif cur_fn and re.match(r'^[ \t]*endfunction\b', txt_ln):
            wname = 'KK_mc_' + cur_fn
            out.append('function %s takes nothing returns boolean' % wname)
            out.append('    if not DB_ui_cond_mouse() then')
            out.append('        return false')
            out.append('    endif')
            out.append('    return %s()' % cur_fn)
            out.append('endfunction')
            wrap_set.discard(cur_fn)
            cur_fn = None
    if wrap_set:
        return body_text, 0
    return '\n'.join(out), replacements


RX_TIMER_START_SUAVE = re.compile(
    r'TimerStart[ \t]*\([ \t]*[^,\r\n]+,[ \t]*([A-Za-z_]\w*|\d+(?:\.\d+)?)[ \t]*,[ \t]*true[ \t]*,[ \t]*function[ \t]+([A-Za-z_]\w*)[ \t]*\)'
)


def smooth_clock(body_text):
    if 'TimerStart' not in body_text or 'RMinBJ' not in body_text:
        return body_text, 0
    targets = {}
    for m in RX_TIMER_START_SUAVE.finditer(body_text):
        clock_period, fn = m.group(1), m.group(2)
        targets.setdefault(fn, set()).add(clock_period)
    if not targets:
        return body_text, 0
    name_list = '|'.join(re.escape(n) for n in sorted(targets))
    rx_clock_fn = re.compile(
        r'(?m)^([ \t]*function[ \t]+(%s)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)' % name_list, re.S)
    replacements = 0

    def clock_swap_fn(m):
        nonlocal replacements
        header, fname, body, end_pos = m.group(1), m.group(2), m.group(3), m.group(4)
        for clock_period in targets.get(fname, ()):
            rx_clockwise_inc = re.compile(
                r'(?m)^([ \t]*set[ \t]+([A-Za-z_]\w*)[ \t]*=[ \t]*\2[ \t]*\+[ \t]*)%s'
                r'(?=[ \t]*(?:\r?$|//))' % re.escape(clock_period))
            def clock_swap_inc(mi):
                nonlocal replacements
                var = mi.group(2)
                if not re.search(r'RMinBJ[ \t]*\([ \t]*1(?:\.0+)?[ \t]*,[ \t]*%s[ \t]*/' % re.escape(var), body):
                    return mi.group(0)
                replacements += 1
                return mi.group(1) + 'DB_timer_dt()'
            body = rx_clockwise_inc.sub(clock_swap_inc, body)
        body = re.sub(r'RMinBJ[ \t]*\([ \t]*1(?:\.0+)?[ \t]*,[ \t]*[A-Za-z_]\w*[ \t]*/[^()\r\n]*\)',
                      '1.0', body)
        return header + body + end_pos
    text2 = rx_clock_fn.sub(clock_swap_fn, body_text)
    return (text2, replacements) if replacements else (body_text, 0)


def conta_jn(body_text):
    if 'SupportMainID' not in body_text or 'EXExecuteScript' not in body_text:
        return body_text, 0
    rx = re.compile(
        r'(?m)^([ \t]*function[ \t]+(\w+)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+string[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)', re.S)
    replacements = 0

    def swap(m):
        nonlocal replacements
        body = m.group(3)
        if 'SupportMainID' not in body or 'EXExecuteScript' not in body:
            return m.group(0)
        replacements += 1
        nl = '\r\n' if m.group(1).endswith('\r\n') else '\n'
        evidence = re.search(r'(?m)^([ \t]+)\S', body)
        return (
            m.group(1)
            + (evidence.group(1) if evidence else '    ')
            + 'return DB_nome_conta(GetLocalPlayer())'
            + nl
            + m.group(4)
        )

    text2 = rx.sub(swap, body_text)
    return (text2, replacements) if replacements else (body_text, 0)


def diag_ui(body_text):
    if not ('DzEnableWideScreen' in body_text and 'View__OnSmooth' in body_text and
            'Screen__sideLeft' in body_text and 'Screen__gaugeFill' in body_text and 'call Screen_Init()' in body_text):
        return body_text, 0
    if 'DB_diag_start' in body_text:
        return body_text, 0
    m = re.search(r'(?m)^([ \t]*)call[ \t]+Screen_Init\(\)[^\r\n]*(\r?\n)', body_text)
    if not m:
        return body_text, 0
    evidence, nl = m.group(1), m.group(2)
    call = evidence + 'call DB_diag_start(Screen__sideLeft, Screen__gaugeFill, ScreenL, ScreenW)' + nl
    return body_text[:m.end()] + call + body_text[m.end():], 1

def camera_direta(body_text):
    need = ('function View_Step takes integer p,real x,real y returns nothing' in body_text and
            'function View__Apply takes integer p,real t returns nothing' in body_text and
            'function View__OnSmooth takes nothing returns nothing' in body_text and
            'function View__OnTick takes nothing returns nothing' in body_text)
    if not need:
        return body_text, 0
    nl = '\r\n' if '\r\n' in body_text else '\n'
    replacements = 0
    rx_ge = re.compile(r'(?m)^endglobals\b')
    if 'timer View__mono' not in body_text:
        m = rx_ge.search(body_text)
        if m:
            body_text = (
                body_text[: m.start()]
                + 'timer View__mono=CreateTimer()'
                + nl
                + 'real View__fstart=0.0'
                + nl
                + body_text[m.start() :]
            )
            replacements += 1
    old = re.compile(r'(?m)^([ \t]*set[ \t]+View__camY0\[p\][ \t]*=[ \t]*y)[^\r\n]*')
    body_text, n = old.subn(lambda m: m.group(1) + ' + 100.0', body_text, count=1)
    if n:
        replacements += 1
    rx_step = re.compile(
        r'(?ms)^([ \t]*function[ \t]+View_?Step[ \t]+takes[ \t]+integer[ \t]+p,real[ \t]+x,real[ \t]+y[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)')
    view_body = (
        '        if not View__placed[p] then' + nl +
        '            call View_Snap(p , x , y)' + nl +
        '            return' + nl +
        '        endif' + nl +
        '        set View__heroX0[p]=View__heroX1[p]' + nl +
        '        set View__heroY0[p]=View__heroY1[p]' + nl +
        '        set View__camX0[p]=View__camX1[p]' + nl +
        '        set View__camY0[p]=View__camY1[p]' + nl +
        '        set View__heroX1[p]=x' + nl +
        '        set View__heroY1[p]=y' + nl +
        '        set View__camX1[p]=x' + nl +
        '        set View__camY1[p]=y + 100.0' + nl +
        '        set View__fstart=TimerGetElapsed(View__mono)' + nl)
    body_text, n = rx_step.subn(lambda m: m.group(1) + view_body + m.group(3), body_text, count=1)
    if n:
        replacements += 1
    rx_smooth = re.compile(
        r'(?ms)^([ \t]*function[ \t]+View__OnSmooth[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)')
    smooth = (
        '        local integer p=0'
        + nl
        + '        local real t=(TimerGetElapsed(View__mono)-View__fstart)/FRAME_TIME'
        + nl
        + '        if t<0.0 then'
        + nl
        + '            set t=0.0'
        + nl
        + '        elseif t>1.0 then'
        + nl
        + '            set t=1.0'
        + nl
        + '        endif'
        + nl
        + '        loop'
        + nl
        + '            exitwhen p>=MAX_PLAYERS'
        + nl
        + '            if PWatch[p]>=0 and not ( View_CanWatch(p) and PActive[PWatch[p]] and View__placed[PWatch[p]] ) then'
        + nl
        + '                set PWatch[p]=- 1'
        + nl
        + '            endif'
        + nl
        + '            if View__placed[p] then'
        + nl
        + '                call View__Apply(p , t)'
        + nl
        + '            endif'
        + nl
        + '            set p=p+1'
        + nl
        + '        endloop'
        + nl
    )
    body_text, n = rx_smooth.subn(lambda m: m.group(1) + smooth + m.group(3), body_text, count=1)
    if n:
        replacements += 1
    rx_sl = re.compile(
        r'(?ms)^([ \t]*function[ \t]+Screen_Layout[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)')
    def troca_sl(m):
        nonlocal replacements
        b = m.group(2)
        pat = re.compile(r'if[ \t]+\(?[ \t]*w[ \t]*>[ \t]*0\.0[ \t]+and[ \t]+h[ \t]*>[ \t]*0\.0[ \t]*\)?[ \t]+then')
        if not pat.search(b):
            return m.group(0)
        nb = pat.sub('if w > 0.0 and h > 0.0 and (w / h) > 4.0 / 3.0 then', b, count=1)
        replacements += 1
        return m.group(1) + nb + m.group(3)
    body_text = rx_sl.sub(troca_sl, body_text, count=1)
    old = re.compile(r'(?m)^[ \t]*set[ \t]+View__since[ \t]*=[ \t]*0\.0[^\r\n]*\r?\n')
    body_text, n = old.subn('', body_text)
    if n:
        replacements += 1
    rx_tick = re.compile(
        r'(?ms)^([ \t]*function[ \t]+View__OnTick[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*\r?\n)'
        r'(.*?)(^[ \t]*endfunction\b)')
    tick = (
        '    local real w=DzGetWindowWidth()' + nl +
        '    local real h=DzGetWindowHeight()' + nl +
        '    local real aspect=16.0/9.0' + nl +
        '    local real dist' + nl +
        '    if w>0.0 and h>0.0 then' + nl +
        '        set aspect=w/h' + nl +
        '    endif' + nl +
        '    if aspect==View__since then' + nl +
        '        return' + nl +
        '    endif' + nl +
        '    set View__since=aspect' + nl +
        '    set dist=VIEW_HEIGHT_PX * SCALE * aspect / ( 2.0 * Tan(VIEW_FOV * 0.5 * bj_DEGTORAD) )' + nl +
        '    call SetCameraField(CAMERA_FIELD_ANGLE_OF_ATTACK, VIEW_ANGLE, 0.0)' + nl +
        '    call SetCameraField(CAMERA_FIELD_ROTATION, 90.0, 0.0)' + nl +
        '    call SetCameraField(CAMERA_FIELD_FIELD_OF_VIEW, VIEW_FOV, 0.0)' + nl +
        '    call SetCameraField(CAMERA_FIELD_TARGET_DISTANCE, dist, 0.0)' + nl +
        '    call SetCameraField(CAMERA_FIELD_FARZ, dist + 1000.0, 0.0)' + nl +
        '    call SetCameraField(CAMERA_FIELD_ZOFFSET, 0.0, 0.0)' + nl)
    text2, n = rx_tick.subn(lambda m: m.group(1) + tick + m.group(3), body_text, count=1)
    if n:
        body_text = text2
        replacements += 1
    if 'function DB_camdiag_tick ' not in body_text and 'function DB_camdiag_tick(' not in body_text:
        fn = (
            'function DB_camdiag_tick takes nothing returns nothing'
            + nl
            + '    local integer p=0'
            + nl
            + '    local real sy'
            + nl
            + '    local string pl="0"'
            + nl
            + '    if GetLocalPlayer()!=Player(0) then'
            + nl
            + '        return'
            + nl
            + '    endif'
            + nl
            + '    if View__placed[p] then'
            + nl
            + '        set pl="1"'
            + nl
            + '    endif'
            + nl
            + '    set sy=VIEW_HEIGHT_PX * 0.5 - ( View__heroY1[p] - View__camY1[p] ) / SCALE'
            + nl
            + '    call DisplayTimedTextToPlayer(GetLocalPlayer(),0.0,0.0,5.0,"[CAM] heroY="+R2S(View__heroY1[p])+" camY="+R2S(View__camY1[p])+" camRealY="+R2S(GetCameraTargetPositionY())+" sy="+R2S(sy)+" maxY="+R2S(GetCameraBoundMaxY())+" minY="+R2S(GetCameraBoundMinY())+" placed="+pl)'
            + nl
            + 'endfunction'
            + nl
        )
        m = re.search(r'(?m)^[ \t]*function[ \t]+View__Init[ \t]+takes', body_text)
        if m:
            body_text = body_text[:m.start()] + fn + body_text[m.start():]
            replacements += 1
    rx_init = re.compile(
        r'(?ms)^([ \t]*function[ \t]+View__Init[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[^\r\n]*\r?\n)(.*?)(^[ \t]*endfunction\b)'
    )
    init_body = (
        '        local integer p=0' + nl +
        '        loop' + nl +
        '            exitwhen p>=MAX_PLAYERS' + nl +
        '            set PWatch[p]=- 1' + nl +
        '            set p=p+1' + nl +
        '        endloop' + nl +
        '        call TimerStart(View__mono, 1000000.0, false, null)' + nl +
        '        call TimerStart(View__tick, View__PERIOD, true, function View__OnTick)' + nl +
        '        call TimerStart(View__smooth, View__SMOOTH, true, function View__OnSmooth)' + nl +
        '        call TimerStart(CreateTimer(), 2.0, true, function DB_camdiag_tick)' + nl)
    body_text, n = rx_init.subn(lambda m: m.group(1) + init_body + m.group(3), body_text, count=1)
    if n:
        replacements += 1
    return (body_text, replacements) if replacements else (body_text, 0)

RX_LOCAL_WRAPPER = re.compile(r'(?m)^(function KK_loc_\w+ takes nothing returns (nothing|boolean)[ \t]*(\r?\n)'
                              r'\tif GetTriggerPlayer\(\)==GetLocalPlayer\(\) then[ \t]*\r?\n)')


def silence_checkbox(body_text):
    def place(m):
        nl = m.group(3)
        goes_back = 'return false' if m.group(2) == 'boolean' else 'return'
        return m.group(1) + '\t\tif DB_caixa_proprio() then' + nl + '\t\t\t' + goes_back + nl + '\t\tendif' + nl
    return RX_LOCAL_WRAPPER.subn(place, body_text)


def fdf_checkboxes(extract, body_text, cap=4000):
    if not rewrite_checkbox_1d4(body_text)[1]:
        return None
    name_list = set()
    if extract and os.path.isdir(extract):
        for d, _ds, fs in os.walk(extract):
            for f in fs:
                if f.lower().endswith('.fdf'):
                    t = open(os.path.join(d, f), 'rb').read().decode('latin-1')
                    name_list.update(m.group(1) for m in RX_FDF_CHECKBOX.finditer(t))
    if not name_list:
        return '|' if RX_CHECKBOX_TYPE.search(body_text) else None
    cited = set(RX_QUOTED.findall(body_text)) & name_list
    listing, sz = [], 1
    for fname in sorted(cited) + sorted(name_list - cited):
        if sz + len(fname) + 1 > cap:
            break
        listing.append(fname)
        sz += len(fname) + 1
    return '|%s|' % '|'.join(listing)


_LINE_START = r'(?:(?<=[\r\n])|\A)'
RX_JASS_FUNCTION = re.compile(_LINE_START + r'([ \t]*function[ \t]+\w+[ \t]+takes\b[^\r\n]*(?:\r\n|\r|\n))(.*?)'
                              + _LINE_START + r'([ \t]*endfunction\b)', re.S)
RX_GAMEUI_LOCAL = re.compile(_LINE_START + r'[ \t]*local[ \t]+integer[ \t]+(\w+)[ \t]*=[ \t]*\(?[ \t]*DzGetGameUI[ \t]*'
                             r'\([ \t]*\)')


def _reads_info_bar(body, var):
    rx = (r'\bJNMemoryGetInteger[ \t]*\([ \t(]*%s[ \t)]*\+[ \t(]*(?:0[xX]0*3[cC]4|\$0*3[cC]4|964)\b'
          % re.escape(var))
    return re.search(rx, body) is not None


def info_bar_1_28_calls(body_text):
    pieces, i, n = [], 0, 0
    for m in RX_JASS_FUNCTION.finditer(body_text):
        body = m.group(2)
        g = RX_GAMEUI_LOCAL.search(body)
        if not g or not _reads_info_bar(body, g.group(1)) or 'KKJN_info_1_28' in body:
            continue
        line_end = re.search(r'\r\n|\r|\n', m.group(1)).group(0)
        line_list = re.findall(r'[^\r\n]*(?:\r\n|\r|\n)', body)
        k = 0
        while k < len(line_list) and re.match(r'[ \t]*(?:local\b|$|//)', line_list[k]):
            k += 1
        pos = m.start(2) + sum(len(x) for x in line_list[:k])
        pieces.append(body_text[i:pos])
        pieces.append('call KKJN_info_1_28()' + line_end)
        i = pos
        n += 1
    if not n:
        return body_text, 0
    pieces.append(body_text[i:])
    return ''.join(pieces), n


def info_bar_gate(body_text):
    return 'true' if info_bar_1_28_calls(body_text)[1] else 'false'


def savecode_gate(body_text):
    for m in re.finditer(r'\bJNSetSaveCode[ \t]*\(', body_text):
        first_pos = max(body_text.rfind('\n', 0, m.start()), body_text.rfind('\r', 0, m.start())) + 1
        if not re.match(r'[ \t]*native\b', body_text[first_pos:m.start()]):
            return 'true'
    return 'false'


def covered_attack(extract):
    import contextlib
    import io
    from doctor.port import slk_tables
    if not extract or not slk_tables.has_slk(extract):
        return None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            units, abils, _items = slk_tables.build_tables(extract)
    except Exception:
        return None
    button_slot = '3,0'
    U = os.path.join(extract, 'units')
    for f in os.listdir(U) if os.path.isdir(U) else ():
        if f.lower() == 'commandfunc.txt':
            sec = None
            for ln in open(os.path.join(U, f), 'rb').read().decode('utf-8', 'replace').splitlines():
                s = ln.strip()
                m = re.match(r'^\[(.+)\]$', s)
                if m:
                    sec = m.group(1).strip().lower()
                elif sec == 'cmdattack' and s.split('=', 1)[0].strip().lower() == 'buttonpos' and '=' in s:
                    button_slot = s.split('=', 1)[1].strip()

    def _norm(p):
        p = re.sub(r'\s+', '', p or '').strip('"')
        return p if re.match(r'^-?\d+,-?\d+$', p) else None
    button_slot = _norm(button_slot)
    if button_slot is None:
        return None
    out = []
    for uid, fields in units.items():
        if not uid or len(uid) != 4 or not re.match(r'^[\x21-\x7e]{4}$', uid):
            continue
        if (fields.get('weapson') or '0').strip() in ('', '0', '_', '-'):
            continue
        listing = ','.join(fields.get(k) or '' for k in ('abillist', 'heroabillist'))
        for aid in (a.strip().strip('"') for a in listing.split(',')):
            if aid and aid in abils and _norm(abils[aid].get('buttonpos')) == button_slot:
                out.append(uid)
                break
    return ','.join(sorted(out)) if out else None


BIG_LIFE = 10000000


def big_life(extract):
    import struct
    p = os.path.join(extract or '', 'war3map.w3u')
    if not os.path.isfile(p):
        return 'false'
    try:
        from doctor.data import objbin
        _ver, tables, _p = objbin.read_data(open(p, 'rb').read(), False)
    except Exception:
        return 'false'
    for t in tables:
        for _old, _new, mods in t:
            for mid, vt, _l, _d, val in mods:
                if mid == 'uhpm' and vt == 0 and len(val) == 4 and struct.unpack('<i', val)[0] >= BIG_LIFE:
                    return 'true'
    return 'false'


RX_MEM_CAP = r'(?:0x|\$)0*D38804\b'
RX_NUMBER = r'[0-9]+\.?[0-9]*|\.[0-9]+'


def speed_cap(body_text):
    if not re.search(RX_MEM_CAP, body_text):
        return None
    globals_block = dict((n, float(v)) for n, v in re.findall(
        r'(?m)^[ \t]*(?:constant[ \t]+)?real[ \t]+(\w+)[ \t]*=[ \t]*(%s)[ \t\r]*$' % RX_NUMBER, body_text))

    def field_value(arg):
        arg = arg.strip().strip('()').strip()
        if re.fullmatch(RX_NUMBER, arg):
            return float(arg)
        return globals_block.get(arg)
    vals = []
    for m in re.finditer(
        r'\bJNMemorySetReal[ \t]*\([^,\n]*%s[ \t]*\)?[ \t]*,[ \t]*([^)\n]+)\)' % RX_MEM_CAP, body_text
    ):
        vals.append(field_value(m.group(1)))
    for m in re.finditer(r'(?s)\bfunction[ \t]+(\w+)[ \t]+takes[ \t]+real[ \t]+(\w+)[ \t]+returns[ \t]+nothing(.*?)'
                         r'\bendfunction', body_text):
        fname, pair, body = m.groups()
        if re.search(r'\bJNMemorySetReal[ \t]*\([^,\n]*%s[ \t]*\)?[ \t]*,[ \t]*%s[ \t]*\)' % (RX_MEM_CAP, pair), body):
            vals.extend(field_value(a) for a in re.findall(r'\b%s[ \t]*\(([^()\n]*)\)' % fname, body_text))
    vals = [v for v in vals if v]
    return max(vals) if vals else None


def queried_keys(body_text):
    out = set()
    for m in re.finditer(r'\bDzIsKeyDown[ \t]*\([ \t]*(0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|\d+)[ \t]*\)', body_text):
        x = m.group(1)
        n = int(x, 16) if x[:2].lower() == '0x' else int(x[1:], 16) if x[0] == '$' else int(x)
        if 0 < n < 256:
            out.add(n)
    return ','.join(str(n) for n in sorted(out))


def hero_xp(extract, body_text):
    if not re.search(r'\bDzGetUnitNeededXP[ \t]*\(', re.sub(r'(?m)^[ \t]*native\b.*$', '', body_text)):
        return {'KK_XP': 'false'}
    vals = {'NeedHeroXP': '200', 'NeedHeroXPFormulaA': '1', 'NeedHeroXPFormulaB': '100', 'NeedHeroXPFormulaC': '0'}
    p = None
    for d in os.listdir(extract) if extract and os.path.isdir(extract) else []:
        if d.lower() == 'war3mapmisc.txt':
            p = os.path.join(extract, d)
    sec = None
    for ln in (open(p, 'rb').read().decode('utf-8', 'replace').splitlines() if p else []):
        s = ln.strip()
        m = re.match(r'^\[(.+)\]$', s)
        if m:
            sec = m.group(1).strip().lower()
        elif sec == 'misc' and '=' in s and s.split('=', 1)[0].strip() in vals:
            vals[s.split('=', 1)[0].strip()] = s.split('=', 1)[1].strip()

    def real(x, default_value):
        return real_jass(x, default_value)
    table = ','.join(str(int(float(v))) for v in re.findall(r'-?\d+(?:\.\d+)?', vals['NeedHeroXP'])
                     if math.isfinite(float(v))) or '200'
    return {'KK_XP': 'true', 'KK_XP_TABELA': table, 'KK_XP_A': real(vals['NeedHeroXPFormulaA'], '1.0'),
            'KK_XP_B': real(vals['NeedHeroXPFormulaB'], '100.0'), 'KK_XP_C': real(vals['NeedHeroXPFormulaC'], '0.0')}


def primary_bonus(extract):
    p = None
    for d in os.listdir(extract) if extract and os.path.isdir(extract) else []:
        if d.lower() == 'war3mapmisc.txt':
            p = os.path.join(extract, d)
    sec = None
    for ln in (open(p, 'rb').read().decode('utf-8', 'replace').splitlines() if p else []):
        s = ln.strip()
        m = re.match(r'^\[(.+)\]$', s)
        if m:
            sec = m.group(1).strip().lower()
        elif sec == 'misc' and s.split('=', 1)[0].strip() == 'StrAttackBonus' and '=' in s:
            return real_jass(s.split('=', 1)[1].strip(), '1.0')
    return '1.0'


def real_jass(x, default_value):
    try:
        f = float(x)
    except ValueError:
        return default_value
    if not math.isfinite(f):
        return default_value
    r = repr(f)
    if 'e' not in r and 'E' not in r:
        return r
    r = ('%.10f' % f).rstrip('0')
    return r + '0' if r.endswith('.') else r


def reads_state_14(body_text):
    return 'true' if RX_STATE_14.search(body_text) else 'false'


def inclusion_points():
    pts = set()
    folder = os.path.join(HERE, 'compat')
    for f in os.listdir(folder):
        if f.endswith('.j'):
            pts.update(re.findall(r'\{\{KK_INCLUI:([a-z0-9_]+)\}\}', open(os.path.join(folder, f), encoding='utf-8',
                                                                        errors='replace').read()))
    return sorted(pts)


def layer_functions():
    name_list = set()
    folder = os.path.join(HERE, 'compat')
    for f in os.listdir(folder):
        if f.endswith('.j'):
            name_list.update(
                RX_FUNCTION.findall(open(os.path.join(folder, f), encoding='utf-8', errors='replace').read())
            )
    return name_list

