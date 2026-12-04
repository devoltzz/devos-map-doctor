# The Korean TMO launcher emulated in the map's own script, with the save decision read from the map, and the Port of a map whose only platform is TMO.
import os
import re
import shutil
import tempfile


HERE = os.path.dirname(os.path.abspath(__file__))

PART = os.path.join(HERE, 'compat', 'plat_tmo.j')
RX_CALL = re.compile(r'GetLocalizedString\("w3a:')
RX_MAIN = re.compile(r'(function main takes nothing returns nothing\r?\n(?:local [^\r\n]*\r?\n)*)')
RX_OPERATION = re.compile(r'"w3a:([a-z][a-z0-9_.]*)')
SUPPORTED = frozenset(('loaded', 'auth.ready', 'session', 'time.now', 'time.refresh', 'buffer.create', 'buffer.append',
                       'buffer.release', 'saves.get', 'saves.put', 'saves.delete', 'request.status', 'request.http',
                       'request.error', 'request.version', 'request.size', 'request.read', 'request.next',
                       'request.release'))
READY_KEYS = ('"w3a:loaded"', '"w3a:auth.ready"')
SCRIPT_NAMES = ('war3map.j', 'scripts\\war3map.j')
LUA_NAMES = ('war3map.lua', 'scripts\\war3map.lua')
MODES = ('auto', 'local', 'server', 'off')
NOT_A_SAVE_FOLDER = frozenset(('war3mapimported', 'replaceabletextures', 'ui', 'units', 'abilities', 'buildings',
                               'doodads', 'textures', 'sound', 'objects', 'environment', 'scripts', 'fonts'))

RX_FUNCTION = re.compile(r'^\s*(?:constant\s+)?function\s+(\w+)\s+takes\s+.*?\s+returns\s+(\w+)\s*$')
RX_END = re.compile(r'^\s*endfunction\b')
RX_BOOL_GLOBAL = re.compile(r'^\s*boolean\s+(\w+)\s*(?:=|$)')
RX_SET = re.compile(r'^(\s*)set\s+(\w+)\s*=\s*(.*?)\s*$')
RX_NATIVE = re.compile(r'^\s*(?:constant\s+)?native\s+(\w+)\s+takes', re.M)
RX_NAME = re.compile(r'\b([A-Za-z_]\w*)\b')
RX_STRING_CONST = re.compile(r'^\s*(?:constant\s+)?string\s+(\w+)\s*=\s*"([^"\\]*)"\s*$', re.M)


class TMOError(Exception):
    pass


def detect(text):
    return len(RX_CALL.findall(text))


def operations(text):
    return {m.group(1) for m in RX_OPERATION.finditer(text)} - {'error'}


def part(folder):
    with open(PART, encoding='utf-8') as f:
        t = f.read()
    if '{{TMO_PASTA}}' not in t:
        raise TMOError('the part %s has no {{TMO_PASTA}}' % PART)
    t = t.replace('{{TMO_PASTA}}', folder)
    g = t.index('//{{TMO_GLOBAIS}}')
    f = t.index('//{{TMO_FUNCOES}}')
    return t[g + len('//{{TMO_GLOBAIS}}'):f].strip('\n'), t[f + len('//{{TMO_FUNCOES}}'):].strip('\n')


def apply(text, folder, expected=None):
    if 'TMOE_' in text:
        raise TMOError('the script already has TMOE_ (applied twice?)')
    n = detect(text)
    if not n:
        raise TMOError('the script does not call GetLocalizedString("w3a:...): not a TMO map')
    if expected is not None and n != expected:
        raise TMOError('GetLocalizedString("w3a: calls: %d, %d expected' % (n, expected))
    new = sorted(operations(text) - SUPPORTED)
    if new:
        raise TMOError('launcher operations the emulation does not answer: %s (answer them in compat/plat_tmo.j, '
                       '`TMOE_LS`, and add them to tmo_port.SUPPORTED; docs/plataforma-tmo.md)' % ', '.join(new))
    end = '\r\n' if '\r\n' in text else '\n'
    glob, func = part(folder)
    glob, func = glob.replace('\n', end), func.replace('\n', end)
    i = text.find('endglobals')
    if i < 0:
        raise TMOError('the script has no endglobals')
    j = text.index('\n', i) + 1
    text = text[:i] + glob + end + text[i:j] + func + end + text[j:]
    text, swapped = RX_CALL.subn('TMOE_LS("w3a:', text)
    if swapped != n or detect(text):
        raise TMOError('swapped %d of %d calls' % (swapped, n))
    m = list(RX_MAIN.finditer(text))
    if len(m) != 1:
        raise TMOError('function main: %d occurrence(s)' % len(m))
    text = text[:m[0].end()] + 'call TMOE_Init()' + end + text[m[0].end():]
    return text, n


def _functions(lines):
    out, cur = [], None
    for k, line in enumerate(lines):
        if cur is None:
            m = RX_FUNCTION.match(line)
            if m:
                cur = (m.group(1), m.group(2), k)
        elif RX_END.match(line):
            out.append((cur[0], cur[1], cur[2], k))
            cur = None
    return out


def _globals_block(lines):
    inside, ks = False, []
    for k, line in enumerate(lines):
        s = line.strip()
        if s == 'globals':
            inside = True
        elif s == 'endglobals':
            inside = False
        elif inside:
            ks.append(k)
    return ks


def _strip_strings(line):
    return re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)


def _save_folder(text, lines):
    consts = dict(RX_STRING_CONST.findall(text))
    for pool in ([l for l in lines if 'Preload' in l],
                 [l for l in lines if l.lstrip().startswith('return') and '"\\\\' in l]):
        counts = {}
        for line in pool:
            for m in re.finditer(r'"([A-Za-z0-9 _.\-]{2,40})\\\\', line):
                counts[m.group(1)] = counts.get(m.group(1), 0) + 1
            for m in re.finditer(r'\b(\w+)\s*\+\s*"\\\\', line):
                v = consts.get(m.group(1))
                if v and re.match(r'^[A-Za-z0-9 _.\-]{2,40}$', v):
                    counts[v] = counts.get(v, 0) + 1
        counts = {k: v for k, v in counts.items() if k.lower() not in NOT_A_SAVE_FOLDER}
        if counts:
            return max(sorted(counts), key=lambda k: counts[k])
    return None


def _folder_from_name(name):
    base = re.sub(r'[^A-Za-z0-9]+', '', os.path.splitext(os.path.basename(name or ''))[0])[:32]
    return 'TMO_' + (base or 'Map')


def decide(text, name=''):
    lines = text.split('\n')
    ops = operations(text)
    funcs = _functions(lines)
    body = {f[0]: (f[2], f[3]) for f in funcs}
    returns = {f[0]: f[1] for f in funcs}
    d = {'calls': detect(text), 'operations': sorted(ops), 'unsupported': sorted(ops - SUPPORTED),
         'server_save': 'saves.put' in ops, 'local_save': 'PreloadGenEnd(' in text, 'clock': 'time.now' in ops,
         'ready': [], 'switches': [], 'patches': [], 'mode': 'none', 'why': ''}
    folder = _save_folder(text, lines)
    d['folder_name'] = folder or _folder_from_name(name)
    d['folder'] = '"%s\\\\"' % d['folder_name']
    if not d['calls']:
        d['why'] = 'the script does not talk to the TMO launcher'
        return d
    ready = set()
    for name_f, (a, b) in body.items():
        if returns[name_f] == 'boolean' and any(k in lines[i] for i in range(a, b + 1) for k in READY_KEYS):
            ready.add(name_f)
    grew = True
    while grew:
        grew = False
        for name_f, (a, b) in body.items():
            if name_f in ready or returns[name_f] != 'boolean':
                continue
            if any(lines[i].strip().startswith('return') and any(re.search(r'\b%s\s*\(' % re.escape(r), lines[i])
                                                                 for r in ready) for i in range(a, b + 1)):
                ready.add(name_f)
                grew = True
    d['ready'] = sorted(ready)
    calls = {}
    names = set(body)
    for name_f, (a, b) in body.items():
        seen = set()
        for i in range(a + 1, b + 1):
            for m in RX_NAME.finditer(_strip_strings(lines[i])):
                if m.group(1) in names:
                    seen.add(m.group(1))
        calls[name_f] = seen
    writes = {f for f, (a, b) in body.items() if any('PreloadGenEnd(' in lines[i] for i in range(a, b + 1))}

    def reaches_write(f, depth=4):
        frontier, done = {f}, set()
        for _ in range(depth + 1):
            if frontier & writes:
                return True
            done |= frontier
            frontier = set().union(*(calls.get(x, set()) for x in frontier)) - done
            if not frontier:
                return False
        return False
    bools = {RX_BOOL_GLOBAL.match(lines[k]).group(1) for k in _globals_block(lines) if RX_BOOL_GLOBAL.match(lines[k])}
    rx_ready = re.compile(r'\b(?:%s)\s*\(' % '|'.join(re.escape(r) for r in sorted(ready))) if ready else None
    candidates = set()
    if rx_ready:
        for f, (a, b) in body.items():
            for i in range(a + 1, b + 1):
                m = RX_SET.match(lines[i])
                if m and m.group(2) in bools and rx_ready.search(m.group(3)):
                    candidates.add(m.group(2))
    switches = []
    for g in sorted(candidates):
        rx_g = re.compile(r'\b%s\b' % re.escape(g))
        used = False
        for f, (a, b) in body.items():
            if any(re.match(r'^\s*(?:if|elseif|exitwhen)\b', lines[i]) and rx_g.search(_strip_strings(lines[i]))
                   for i in range(a + 1, b + 1)) and reaches_write(f):
                used = True
                break
        if used:
            switches.append(g)
    d['switches'] = switches
    for g in switches:
        for f, (a, b) in body.items():
            for i in range(a + 1, b + 1):
                m = RX_SET.match(lines[i])
                if m and m.group(2) == g and m.group(3) != 'false':
                    d['patches'].append((i, lines[i], '%sset %s=false%s' % (m.group(1), g,
                                                                             '\r' if lines[i].endswith('\r') else '')))
    d['patches'].sort()
    if not d['server_save'] and 'saves.get' not in ops:
        d['mode'], d['why'] = 'launcher', 'the map asks the launcher for no save'
    elif d['local_save'] and switches:
        d['mode'] = 'local'
        d['why'] = ('the map has a save file of its own and sends the character to the server only when the launcher '
                    'is ready (%s): the character stays in its own file' % ', '.join(switches))
    elif d['local_save']:
        d['mode'] = 'server'
        d['why'] = ('the map has a save file of its own, but no switch was found that picks it over the server: the '
                    'emulated server keeps the save on this PC')
    else:
        d['mode'] = 'server'
        d['why'] = 'the map saves only on the server: the emulated server keeps the save on this PC'
    return d


def apply_decision(text, decision, mode='auto'):
    if mode not in (None, '', 'auto', 'local', 'server'):
        raise TMOError('save mode %r: local, server or auto' % mode)
    if mode in (None, '', 'auto') or decision['mode'] == 'launcher':
        mode = decision['mode']
    if mode == 'local':
        if not decision['patches']:
            raise TMOError('the local save needs a switch that sends the save to the server, and the script has none')
        lines = text.split('\n')
        for i, old, new in decision['patches']:
            if lines[i] != old:
                raise TMOError('line %d changed since the decision: %r' % (i + 1, old[:80]))
            lines[i] = new
        text = '\n'.join(lines)
    text, n = apply(text, decision['folder'])
    return text, n, mode


def _read_script(a):
    for n in SCRIPT_NAMES:
        try:
            b = a.read(n)
        except Exception:
            b = None
        if b:
            return n, b
    for n in LUA_NAMES:
        try:
            if a.read(n):
                return n, None
        except Exception:
            pass
    return None, None


def _game_natives():
    try:
        from doctor.script import pjass
        ref = pjass.game_scripts_dir()
        if not ref:
            return None
        with open(os.path.join(ref, 'common.j'), 'rb') as f:
            return set(RX_NATIVE.findall(f.read().decode('latin-1')))
    except Exception:
        return None


def inspect_map(path):
    from doctor.mpq import mpqread
    try:
        a = mpqread.Archive(path)
    except Exception:
        return None
    name, raw = _read_script(a)
    if name is None:
        return None
    if raw is None:
        for n in LUA_NAMES:
            try:
                b = a.read(n)
            except Exception:
                b = None
            if b and RX_CALL.search(b.decode('utf-8', 'surrogateescape')):
                return {'calls': detect(b.decode('utf-8', 'surrogateescape')), 'script': n, 'lua': True,
                        'natives': [], 'decision': None, 'alone': False}
        return None
    text = raw.decode('utf-8', 'surrogateescape')
    if not detect(text):
        return None
    declared = set(RX_NATIVE.findall(text))
    game = _game_natives()
    natives = sorted(declared - game) if game is not None else sorted(declared)
    return {'calls': detect(text), 'script': name, 'lua': False, 'natives': natives, 'text': text,
            'decision': decide(text, path), 'alone': not natives}


MODE_LINES = {
    'local': 'the character save stays in the map\'s own save file (the map\'s path for a player without the launcher); '
    'the server only answers login, time and the rest',
    'server': 'the map\'s server save is kept on this PC (in the map\'s save folder), and the map says it saved',
    'launcher': 'the map asks the launcher for no save: only login, time and the rest are answered',
}


def report_lines(info, mode, calls):
    d = info['decision']
    out = ['TMO launcher: emulated in the map (%d call(s) answered as the launcher would: ready, logged in)' % calls,
           '- save: %s' % MODE_LINES[mode],
           '- why: %s' % (d['why'] if mode == d['mode'] else 'chosen by the option (the map alone: %s)' % d['mode']),
           '- save folder: CustomMapData\\%s' % d['folder_name']]
    if d['switches'] and mode == 'local':
        out.append('- switched off: %d assignment(s) of %s' % (len(d['patches']), ', '.join(d['switches'])))
    if d['clock']:
        out.append('- the map reads the server time: Reforged has no world clock, so each game starts on the next day '
                   '(daily rewards open every game; a reward for time away pays as if a day had passed)')
    return out


def _pjass_errors(text, tmp, label):
    from doctor.script import pjass
    ref = pjass.game_scripts_dir()
    if not ref or not os.path.isfile(pjass.exe()):
        return None
    src = os.path.join(tmp, label + '.j')
    with open(src, 'wb') as f:
        f.write(text.encode('utf-8', 'surrogateescape'))
    r = pjass.run_action([(os.path.join(ref, 'common.j'), 'common.j'), (os.path.join(ref, 'blizzard.j'), 'blizzard.j'),
                          (src, 'war3map.j')], tmp=os.path.join(tmp, label))
    found = sorted(re.sub(r':\d+:', ':', l) for l in (r.get('error_list') or []) + (r.get('warnings') or [])
                   if not re.search(r'Parse successful|errors? found', l))
    if r.get('rc') != 0 and not found:
        found = ['pjass exit %s' % r.get('rc')]
    return found


def emulated_map(path, out, mode='auto', log=None):
    log = log or (lambda s: None)
    info = inspect_map(path)
    res = {'state': 'stopped', 'error': None, 'info': info, 'mode': None, 'calls': 0, 'lines': [], 'gate': None}
    if info is None:
        res['error'] = 'the map does not talk to the TMO launcher'
        return res
    if info['lua']:
        res['error'] = 'the map talks to the TMO launcher from Lua, which the emulation does not cover (JASS only)'
        return res
    try:
        text, n, used = apply_decision(info['text'], info['decision'], mode)
    except TMOError as e:
        res['error'] = 'the TMO emulation: %s' % e
        return res
    res.update(mode=used, calls=n)
    tmp = tempfile.mkdtemp(prefix='tmo_port_')
    try:
        before = _pjass_errors(info['text'], tmp, 'original')
        after = _pjass_errors(text, tmp, 'emulated')
        if after is not None:
            new = sorted(set(after) - set(before or []))
            if new:
                res['error'] = 'pjass: the emulated script has errors the original does not: %s' % '; '.join(new[:3])
                return res
            res['gate'] = 'pass' if not after else 'same'
        from doctor.port import map_path
        from doctor.mpq import mpqread
        part_out = out + '.part'
        new_bytes = text.encode('utf-8', 'surrogateescape')
        map_path.attach(path, part_out, [(info['script'], new_bytes)], all_entries=True, log=log)
        back = mpqread.Archive(part_out)
        if back.read(info['script']) != new_bytes:
            res['error'] = 'the map with the emulated script: the script read back is not the one written'
            try:
                os.remove(part_out)
            except OSError:
                pass
            return res
        os.replace(part_out, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    res['state'] = 'done'
    res['lines'] = report_lines(info, used, n)
    if res['gate'] == 'pass':
        res['lines'].append('- script check (pjass, the game\'s common.j and blizzard.j): pass')
    elif res['gate'] == 'same':
        res['lines'].append('- script check (pjass): the map\'s own findings only, the same as before the emulation')
    return res


def port_map(path, out, mode='auto', report=None, log=None):
    res = emulated_map(path, out, mode, log)
    if report:
        text = ['Port to Reforged 3.0 - report', '=' * 30, '', 'Map: %s' % path,
                'Result: %s' % ('ported' if res['state'] == 'done' else 'stopped'), '']
        if res['state'] == 'done':
            text += ['The map already runs on Reforged; it only waited for the TMO launcher. Saved as %s: the map byte '
                     'for byte with the emulated script.' % out, ''] + res['lines']
        else:
            text += ['The port stopped: %s' % res['error']]
        with open(report + '.part', 'w', encoding='utf-8', newline='\r\n') as f:
            f.write('\n'.join(text) + '\n')
        os.replace(report + '.part', report)
        res['report'] = report
    return res


def prepare_copy(path, work, mode='auto', log=None):
    folder = os.path.join(work, 'tmo')
    os.makedirs(folder, exist_ok=True)
    copy = os.path.join(folder, os.path.basename(path))
    res = emulated_map(path, copy, mode, log)
    if res['state'] != 'done':
        return path, ['TMO launcher: not emulated (%s); the map still waits for it.' % res['error']], res
    return copy, res['lines'], res
