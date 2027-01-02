# The script chain of a port: every step from the map script to the one that passes the compiler.
import collections
import hashlib
import json
import os
import sys
import time

from doctor.port import fast_rx as re
from doctor.port import layer
from doctor.port import class1
from doctor.port import xlsx_table
from doctor.port import desync
from doctor.port import effects
from doctor.port import statuses
from doctor.port import lbkkapi
from doctor.port import memory_hacks
from doctor.port import map_ai_exploit
from doctor.port import deferred_main
from doctor.port import typecast
from doctor.port import shadowed
from doctor.port import dead_type
from doctor.port import save_wiring
from doctor.port import hud_lol
from doctor.port import return_fixes
from doctor.port import smartcast
from doctor.port import swap_calls
from doctor.port import inject
from doctor.port import engine
from doctor.port import natives
from doctor.script import pjass
from doctor.script import jass_ast
from doctor.app import job_progress
from doctor.port import field_table
from doctor.port import char_table
from doctor.port import ui_local
from doctor.port import ui_frames_local
from doctor.port import ops_chunks
from doctor.port import thread_local
from doctor.port import dica_borda


RX_STRINGHASH = re.compile(r'StringHash\("((?:[^"\\]|\\.)*)"\)')


def sha(t):
    return hashlib.sha256(t.encode('latin-1')).hexdigest()[:16]


def aborts(stage, failures):
    print('\nABORT at %s:' % stage)
    for f in failures:
        print('  ' + str(f))
    sys.exit(1)


def to_utf8(t):
    return t.encode('latin-1').decode('utf-8', 'surrogateescape')


def from_utf8(t):
    return t.encode('utf-8', 'surrogateescape').decode('latin-1')


def needs_locking(exp_len):
    if exp_len is None:
        return True
    if isinstance(exp_len, dict):
        return any(needs_locking(v) for v in exp_len.values())
    return False


def report_measures(exp_len, medidas):
    keys = [k for k in medidas if k not in exp_len or needs_locking(exp_len.get(k))]
    if not keys:
        return
    print(
        '\nMEASURES (the expected ones without a lock: %s). The measured block, to paste in the EXPECTED of the recipe:'
        % ', '.join(keys)
    )
    print('ESPERADAS = {')
    for k, v in medidas.items():
        print('    %r: %r,%s' % (k, v, '' if k in keys else '   # already locked'))
    print('}')
    print('MEDIDAS_JSON: %s' % json.dumps(medidas, ensure_ascii=True, sort_keys=False))


def verify(stage, expected_one, medida):
    if expected_one is None:
        print('   (MEASURED, no lock: %s = %s)' % (stage, medida))
        return
    if expected_one != medida:
        aborts(stage, ['measured %s, expected %s' % (medida, expected_one)])


def bj_local(t, exp_len, branches=False, roots=None, elseif_local=False, warning=False):
    exempt_sites = exp_len.get('bj_exempt') or {}
    no_reason = sorted(f for f, m in exempt_sites.items() if not str(m or '').strip())
    if no_reason:
        aborts('8b (BJ in local code)', ["ESPERADAS['bj_exempt'] without a reason: %s" % ', '.join(no_reason)])
    bj_n = thread_local.bj_new(t, branches=branches, roots=roots, elseif_local=elseif_local)
    bj_open = [a for a in bj_n if a[0] not in exempt_sites]
    if bj_open and warning:
        for f, chain, _chain_path in bj_open:
            print('WARNING 8b BJ in local code (the Doctor port goes on): %s calls %s' % (f, chain))
        print('8b BJ: %d call(s) of a game BJ that creates something in local code, only warned' % len(bj_n))
        return {'calls': len(bj_n), 'exempt_count': 0, 'warnings': [(f, chain) for f, chain, _chain_path in bj_open]}
    if bj_open:
        aborts('8b (BJ in local code)', ['%s calls %s  [%s]' % (f, chain, cpath[:200]) for f, chain, cpath in bj_open]
               + ["the game BJ creates on one machine only (it desyncs): fix the map or, until the fix, exempt the "
                  "function with the reason in ESPERADAS['bj_exempt']"])
    for f, chain, _chain_path in bj_n:
        print('WARNING 8b exempt BJ (%s): %s calls %s' % (exempt_sites[f], f, chain))
    for f in sorted(set(exempt_sites) - set(a[0] for a in bj_n)):
        print("WARNING 8b: ESPERADAS['bj_exempt'] %s no longer finds anything (take it out of the recipe)" % f)
    print(
        '8b BJ: %d call(s) of a game BJ that creates in local code (%d exempt)' % (len(bj_n), len(bj_n) - len(bj_open))
    )
    return {'calls': len(bj_n), 'exempt_count': len(bj_n) - len(bj_open)}


def traduz(r, body_text, raw_data):
    tr_dir = getattr(r, 'TR_DIR', None)
    if not tr_dir or not os.path.isfile(os.path.join(tr_dir, 'strings.json')):
        print('3h: no dictionary (%s) -- the script comes out untranslated' % tr_dir)
        return body_text, 0
    os.environ['TR_DIR'] = tr_dir
    from doctor.translation import tr_apply as ta
    entries = json.load(open(os.path.join(tr_dir, 'strings.json'), encoding='utf-8'))
    tr = ta.load_translations()
    all_entries = {}
    if getattr(r, 'TR_EXTRAS', False):
        extras, all_entries = ta.load_extras(), ta.load_all()
        tr.update(ta.extras_by_id(entries, extras))
        tr.update(ta.extras_by_id(entries, all_entries))
        by_text_map = ta.translation_map(entries, tr, extras)
        new, _cats_, _details, n = ta.apply_by_occurrence(to_utf8(body_text), by_text_map, False, all_entries)
    else:
        by_text_map = ta.translation_map(entries, tr)
        new, _cats_, _details, n = ta.apply_by_occurrence(to_utf8(body_text), by_text_map)
    new = from_utf8(new)
    if getattr(r, 'TR_LOCK_STRINGHASH', True):
        before = collections.Counter(RX_STRINGHASH.findall(to_utf8(body_text)))
        after_diag = collections.Counter(RX_STRINGHASH.findall(to_utf8(new)))
        outside = sorted(k for k in (before - after_diag) if k not in all_entries)
        if outside:
            aborts('3h (translation)', ['%d StringHash argument(s) changed outside text_en_all.json: %s'
                                        % (len(outside), ', '.join(outside[:8]))])
    untouchable = os.path.join(tr_dir, 'intocaveis.json')
    if os.path.isfile(untouchable):
        doc = json.load(open(untouchable, encoding='utf-8'))
        fallen = []
        for lit in doc['protected_literals']:
            try:
                b = lit.encode('utf-8').decode('latin-1')
            except UnicodeEncodeError:
                b = lit
            tgt = b if '"' in b else '"' + b + '"'
            if new.count(tgt) < raw_data.count(tgt):
                fallen.append((lit, raw_data.count(tgt), new.count(tgt)))
        if fallen:
            aborts('3h (protected literals)', ['%r: %d -> %d' % c for c in fallen])
        print('3h translation: %d swaps; the %d protected literals checked, 0 fell'
              % (n, len(doc['protected_literals'])))
    else:
        print('3h translation: %d on-screen occurrences translated (the StringHash keys checked: equal)' % n)
    return new, n


RX_RAWCODE_CONTROLE = re.compile(r"'[^']{0,3}[\x00-\x1f][^']{0,3}'")


def control_rawcodes(body_text):
    n = [0]
    if not RX_RAWCODE_CONTROLE.search(body_text):
        return body_text, 0

    def swap(m):
        s = m.group(1)
        if s is None or not any(ord(c) < 32 for c in s):
            return m.group(0)
        n[0] += 1
        return str(int.from_bytes(s.encode('latin-1'), 'big'))
    new = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|' + r"'([^']{4})'", swap, body_text, flags=re.S)
    return new, n[0]


RX_LOOSE_CONTROL = re.compile(r'"(?:\\.|[^"\\])*"|\'[^\']*\'|//[^\n]*|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
CONTROL_BYTE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def loose_control_bytes(body_text):
    n = [0]
    if not CONTROL_BYTE.search(body_text):
        return body_text, 0

    def swap(m):
        s = m.group(0)
        if s[0] in '"\'':
            return s
        new = CONTROL_BYTE.sub(' ', s)
        n[0] += sum(1 for a, b in zip(s, new) if a != b)
        return new
    new = RX_LOOSE_CONTROL.sub(swap, body_text)
    return new, n[0]


def strip_bom(body_text):
    n = len(re.findall(r'(?m)^\xef\xbb\xbf', body_text))
    return (re.sub(r'(?m)^(?:\xef\xbb\xbf)+', '', body_text), n) if n else (body_text, 0)


def spreadsheets(r, t, raw_data):
    paths = xlsx_table.script_files(to_utf8(t))
    if not paths:
        aborts(
            '2b (spreadsheets)',
            ['`out/xlsx_tabela.j` in PARTS, but the script opens no spreadsheet (`DzXlsxOpen("...")`)'],
        )
    read_back = []
    for c in paths:
        file_ = os.path.join(r.EXTRACT, *c.replace('/', '\\').split('\\'))
        if not os.path.isfile(file_):
            aborts('2b (spreadsheets)', ['%s is not in the extraction (%s): `mpqextract.py <map> %s "%s"`'
                                         % (c, file_, r.EXTRACT, c)])
        read_back.append((c, xlsx_table.read_xlsx(open(file_, 'rb').read())))
    all_entries = all_texts(r)
    alias_names = tab_aliases(r, [a for _c, sheet_tabs in read_back for a in sheet_tabs], all_entries)
    body_text, info = xlsx_table.build_part(
        read_back,
        generator=getattr(r, 'GENERATOR', 'chain.py'),
        translation=spreadsheet_translation(r),
        script=to_utf8(raw_data),
        all_entries=all_entries,
        alias_names=alias_names,
        unlocked=xlsx_table.read_config(getattr(r, 'TR_DIR', None)).get('unlocked'),
    )
    open(os.path.join(r.OUT, 'xlsx_tabela.j'), 'wb').write(body_text.encode('utf-8'))
    print(
        '2b: %d spreadsheet(s), %d cell(s) in %d load function(s); %d translated, %d by text_en_all; '
        '%d tab(s) with the translated name accepted -> out/xlsx_tabela.j'
        % (
            len(read_back),
            info['slk_cells'],
            info['functions'],
            info['translated'],
            info['all_entries'],
            len(alias_names),
        )
    )
    return info['slk_cells']


def all_texts(r):
    tr_dir = getattr(r, 'TR_DIR', None)
    p = os.path.join(tr_dir, 'text_en_all.json') if tr_dir else None
    if not getattr(r, 'TR_EXTRAS', False) or not p or not os.path.isfile(p):
        return {}
    return {k: v for k, v in json.load(open(p, encoding='utf-8')).items() if not k.startswith('_') and v and v != k}


def tab_aliases(r, sheet_tabs, all_entries):
    tr_dir = getattr(r, 'TR_DIR', None)
    by_text_map = {}
    if tr_dir and os.path.isfile(os.path.join(tr_dir, 'strings.json')):
        os.environ['TR_DIR'] = tr_dir
        from doctor.translation import tr_apply as ta
        by_text_map = ta.translation_map(json.load(open(os.path.join(tr_dir, 'strings.json'), encoding='utf-8')),
                                         ta.load_translations())
    out = {}
    for a in sheet_tabs:
        name_list = sorted(set(n for n in (by_text_map.get(a), all_entries.get(a)) if n and n != a))
        if name_list:
            out[a] = name_list
    return out


def swap_all_hashes(t, all_entries):
    from doctor.script import sstrhash
    u = to_utf8(t)
    hexes = collections.Counter(m.group(0).upper() for m in re.finditer(r'0[xX][0-9A-Fa-f]{8}\b', u))
    by_en = collections.defaultdict(list)
    for k, v in all_entries.items():
        by_en[v.upper()].append(k)
    failures = []
    replacements = {}
    new = t
    for k, v in sorted(all_entries.items()):
        hk = '0X%08X' % (sstrhash.sstrhash2_bytes(k.encode('utf-8')) & 0xFFFFFFFF)
        if not hexes.get(hk):
            continue
        hv = '0x%08X' % (sstrhash.sstrhash2(v) & 0xFFFFFFFF)
        if len(by_en[v.upper()]) > 1:
            failures.append('%r and %r have the same English %r: the two keys would become one' % (
                k, [x for x in by_en[v.upper()] if x != k], v))
            continue
        if hexes.get(hv.upper()):
            failures.append('the English hash %r (%s) is already in the script: another entry' % (v, hv))
            continue
        new, n = re.subn(r'(?i)\b%s\b' % re.escape(hk), hv, new)
        replacements[k] = n
    if failures:
        aborts('3b (hash of the translated keys)', failures)
    return new, replacements


def spreadsheet_translation(r):
    tr_dir = getattr(r, 'TR_DIR', None)
    if not tr_dir or not os.path.isfile(os.path.join(tr_dir, 'strings.json')):
        return {}
    os.environ['TR_DIR'] = tr_dir
    from doctor.translation import tr_apply as ta
    tr = ta.load_translations()
    entries = json.load(open(os.path.join(tr_dir, 'strings.json'), encoding='utf-8'))
    return {e['text']: tr[e['id']] for e in entries if e.get('src') == 'xlsx' and e['id'] in tr}


def single_player_lock(r, t):
    from doctor.fix import single_player
    from doctor.data import object_names
    ext = getattr(r, 'EXTRACT', None)

    def read_data(fname):
        if not ext or not fname:
            return None
        cpath = ext
        for part in fname.replace('/', chr(92)).split(chr(92)):
            if not part or not os.path.isdir(cpath):
                return None
            finding = next((f for f in os.listdir(cpath) if f.lower() == part.lower()), None)
            if finding is None:
                return None
            cpath = os.path.join(cpath, finding)
        return open(cpath, 'rb').read() if os.path.isfile(cpath) else None

    wts = read_data('war3map.wts')
    texts = object_names.strings(wts) if wts else None
    details = single_player.unlock_text(to_utf8(t), 'jass', texts, read_data if ext else None)
    new_t = t
    folder = os.path.join(r.OUT, 'single_player_lock')
    if os.path.isdir(folder):
        import shutil
        shutil.rmtree(folder)
    if details['state'] == 'done':
        new_t = from_utf8(details['text'])
        for fname, (data_bytes, _how) in sorted(details['files'].items()):
            tgt = os.path.join(folder, *fname.replace('/', chr(92)).split(chr(92)))
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            open(tgt, 'wb').write(data_bytes)
        print(
            '4s single player: %d change(s) (%s)'
            % (
                len(details['changes']),
                '; '.join(
                    '%s:%s %s' % (c.get('function'), c.get('line'), c.get('file') or 'condition')
                    for c in details['changes'][:8]
                ),
            )
        )
    elif details['state'] == 'refused':
        print('WARNING 4s single player: the lock was NOT opened (%s)' % details['reason'])
    else:
        print('4s single player: the map does not end the game in single player mode')
    info = dict((k, v) for k, v in details.items() if k not in ('text', 'files'))
    info['files'] = dict((n, how) for n, (_d, how) in details['files'].items())
    info['folder'] = folder if details['state'] == 'done' and details['files'] else None
    r.SINGLE_PLAYER_INFO = info
    return new_t, info


def esconde_nativa_auto(t):
    nl = '\r\n' if '\r\n' in t else '\n'
    rx_def = re.compile(r'(?m)^function[ \t]+(\w+)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\r?$')
    rx_end = re.compile(r'(?m)^[ \t]*endfunction[ \t]*\r?(?:\n|$)')
    rx_hide = re.compile(r'(?m)^[ \t]*call[ \t]+DzFrameHideInterface[ \t]*\([ \t]*\)[ \t]*(?://.*)?$')
    funcs = []
    pos = 0
    while True:
        m = rx_def.search(t, pos)
        if not m:
            break
        e = rx_end.search(t, m.end())
        if not e:
            break
        funcs.append((m.group(1), m.start(), m.end(), e.start(), e.end(), t[m.end():e.start()]))
        pos = e.end()
    hides = [f for f in funcs if rx_hide.search(f[5])]
    if not hides:
        return t, None
    dead = []
    live = False
    for f in hides:
        name, begin, _me, _es, end, _body = f
        rest = t[:begin] + t[end:]
        if re.search(r'(?<!\w)%s(?!\w)' % re.escape(name), rest):
            live = True
        else:
            dead.append(f)
    if live or not dead:
        return t, None
    w = 'KK_ui_nativa_esconde'
    while re.search(r'(?<!\w)%s(?!\w)' % re.escape(w), t):
        w += '_'
    kk = list(
        re.finditer(r'(?m)^function[ \t]+KK_adia_(\d+)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\r?$', t)
    )
    if kk:
        tgt = max(kk, key=lambda x: int(x.group(1)))
    else:
        tgt = re.search(r'(?m)^function[ \t]+main[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\r?$', t)
        if not tgt:
            return t, None
    e = rx_end.search(t, tgt.end())
    if not e:
        return t, None
    call_expr = '    call TimerStart(CreateTimer(), 0.00, false, function %s)%s' % (w, nl)
    t = t[:e.start()] + call_expr + t[e.start():]
    m = re.search(r'(?m)^function[ \t]+KK_adia_\d+[ \t]+takes', t) or re.search(
        r'(?m)^function[ \t]+main[ \t]+takes', t
    )
    wrapper = 'function %s takes nothing returns nothing%s    call DB_ui_nativa_esconde()%sendfunction%s' % (
        w,
        nl,
        nl,
        nl,
    )
    t = t[:m.start()] + wrapper + t[m.start():]
    return t, {'funcao_morta': dead[0][0], 'wrapper': w}


def fdf_larga_auto(t, data_bytes):
    if not data_bytes or not data_bytes.get('layout'):
        return t, None
    nl = '\r\n' if '\r\n' in t else '\n'
    rx_main = re.compile(r'(?m)^function[ \t]+main[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\r?$')
    m = rx_main.search(t)
    if not m:
        return t, None
    p = m.end()
    if t.startswith('\r\n', p):
        p += 2
    elif t.startswith('\n', p):
        p += 1
    dx = float(data_bytes.get('mini_dx') or 0.0)
    txt = '    set DB_fdf_fixo=true%s' % nl
    if dx > 0.0:
        num = ('%.6f' % dx).rstrip('0').rstrip('.')
        txt += '    set DB_fdf_mini_dx=%s%s' % (num, nl)
    t = t[:p] + txt + t[p:]
    return t, {'function': 'DB_fdf_fixo', 'templates': len(data_bytes['layout']),
               'ancoras': list(data_bytes.get('ancoras') or []), 'mini_dx': dx}


def assemble(r, argv=None):
    argv = sys.argv[1:] if argv is None else argv
    t0 = time.time()
    exp_len = r.EXPECTED
    table = os.path.join(r.OUT, 'slk_campos_tabela.j')
    blizzard = os.path.join(r.OUT, 'blizzard.j')
    layer_path = os.path.join(r.OUT, 'camada.j')
    pre = os.path.join(r.OUT, 'war3map_pre_injecao.j')
    final = os.path.join(r.OUT, 'war3map.j')
    chars = os.path.join(r.COMPAT, 'out_sh_chars.j')
    map_natives = os.path.join(r.COMPAT, 'part_0_map_natives.j')
    os.makedirs(r.OUT, exist_ok=True)
    medidas = collections.OrderedDict()
    raw_data = open(r.CRU, 'rb').read().decode('latin-1')
    print('raw: %s (%d B, %d lines, sha %s)' % (r.CRU, len(raw_data), raw_data.count('\n'), sha(raw_data)))
    job_progress.step_size('0a', 'Building the script: line endings')
    raw_data, n_rc = control_rawcodes(raw_data)
    if n_rc:
        print('0a: %d rawcode(s) with a control byte became a number' % n_rc)
    raw_data, n_ctl = loose_control_bytes(raw_data)
    if n_ctl:
        print('0a: %d loose control byte(s) in the code became spaces' % n_ctl)
    loose_ones = len(re.findall(r'\r(?!\n)', raw_data))
    if loose_ones:
        raw_data = jass_ast.lone_cr_to_lf(raw_data)
        print('0a: %d lone CR line ending(s) became LF' % loose_ones)
    raw_data, boms = strip_bom(raw_data)
    if boms:
        print('0a: %d byte order mark(s) (BOM) at the start of a line removed' % boms)
    t = raw_data

    job_progress.step_size('0b', 'Building the script: object data')
    if hasattr(r, 'data_bytes'):
        failures, info = r.data_bytes()
        if failures:
            aborts('0b (data)', failures)
        if hasattr(r, 'data_report'):
            r.data_report(info)
        if isinstance(info, dict) and 'medidas' in info:
            medidas['data_bytes'] = info['medidas']

    job_progress.step_size('0c', 'Building the script: the LBKKAPI block')
    t, info = lbkkapi.applies(t)
    if info['failures']:
        aborts('0c (LBKKAPI x common.j 3.0)', info['failures'])
    print('0c LBKKAPI: %s -- %s' % (info['status'], info['detail']))
    verify('0c lbkkapi', exp_len.get('lbkkapi'), info['removed_ones'])
    medidas['lbkkapi'] = info['removed_ones']

    job_progress.step_size('0d', 'Building the script: the return bug')
    t, info = typecast.applies(t)
    if info['failures']:
        aborts('0d (typecast)', info['failures'])
    typecast.report_data(info)
    verify('0d typecast', exp_len.get('typecast'), info['rewrites'])
    medidas['typecast'] = info['rewrites']
    if getattr(r, 'END_HOOK', False):
        t, n_hook = typecast.end_hook(t)
        if n_hook:
            print('0d end-game hook: the global EndGameHook_pCallbackCodeIndex starts at 0')
        medidas['end_hook'] = n_hook

    job_progress.step_size('0e', 'Building the script: globals')
    t, info = shadowed.applies(t, version_num=getattr(r, 'MAP_VERSION', None))
    r.SHADOWED_INFO = info
    if info['failures']:
        aborts('0e (redeclared globals)', info['failures'])
    shadowed.report_data(info)
    verify('0e shadowed', exp_len.get('shadowed'), len(info['removed_ones']))
    medidas['shadowed'] = len(info['removed_ones'])

    job_progress.step_size('0f', 'Building the script: dead types')
    t, info = dead_type.applies(t, dead_type.engine_types(
        open(os.path.join(layer.REF_30, 'common.j'), 'rb').read().decode('latin-1')),
        pais=dead_type.platform_parents())
    if info['failures']:
        aborts('0f (dead type)', info['failures'])
    dead_type.report_data(info)
    no_stub = list(info['natives'])
    layer_types = dict(info['declare_types'])
    if 'dead_type' in exp_len or info['types']:
        verify('0f dead type', exp_len.get('dead_type'), len(info['functions']))
        medidas['dead_type'] = len(info['functions'])

    job_progress.step_size('0g', 'Building the script: returns')
    t, info = return_fixes.applies(t)
    return_fixes.report_data(info)
    if 'return_fixes' in exp_len or info['real_blocks'] or info['codes'] or info['shadows']:
        verify('0g returns', exp_len.get('return_fixes'), info['real_blocks'] + info['codes'] + info['shadows'])
        medidas['return_fixes'] = info['real_blocks'] + info['codes'] + info['shadows']

    job_progress.step_size('0h', 'Building the script: memory hacks')
    t, info = map_ai_exploit.applies(t, getattr(r, 'EXTRACT', None))
    map_ai_exploit.report_data(info)
    if info['neutrals'] or 'map_ai_exploit' in exp_len:
        verify('0h map_ai_exploit', exp_len.get('map_ai_exploit'), sum(n for _, n in info['neutrals']))
        medidas['map_ai_exploit'] = sum(n for _, n in info['neutrals'])
    memory_level = getattr(r, 'MEMORY_LEVEL', None)
    if memory_level:
        t, info = memory_hacks.applies(t, lbkkapi.read_reference(), equivalents=True,
                                       neutralize=(memory_level == 'neutralize'))
        memory_hacks.report_data(info)
        r.MEMORY_INFO = info

    job_progress.step_size('0i', 'Building the script: available abilities')
    if getattr(r, 'COMMAND_CARD', False):
        t, info = swap_calls.applies(t, {'SetPlayerAbilityAvailable': 'KKJN_disponivel',
                                         'SetPlayerAbilityAvailableBJ': 'KKJN_disponivel_bj'})
        if info['failures']:
            aborts('0i (available ability)', info['failures'])
        print('0i: %d SetPlayerAbilityAvailable(BJ) call(s) -> KKJN_disponivel(_bj)'
              % sum(info['by_native'].values()))
    if getattr(r, 'FRAME_READS', False):
        from doctor.port import new as _new_module
        t, n_frame_reads = _new_module.frame_b0_reads(t)
        print('0i: %d frame memory read(s) (+0xB0) -> KKJN_quadro_b0' % n_frame_reads)
    if getattr(r, 'KEY_BOX', False):
        from doctor.port import new as _new_module
        t, n_checkbox = _new_module.rewrite_checkbox_1d4(t)
        print('0i: %d check box address(es) (+0x1D4) -> DB_caixa_1d4' % n_checkbox)
    if getattr(r, 'INFO_BAR_OFF', False):
        from doctor.port import new as _new_module
        t, n_info_bar = _new_module.info_bar_1_28_calls(t)
        print('0i: %d function(s) that take the 1.28 info bar off -> KKJN_info_1_28' % n_info_bar)
    if 'DzTriggerRegisterMouseEvent' in t and 'TriggerAddCondition' in t:
        from doctor.port import new as _new_module
        t, n_mouse_cond = _new_module.guard_mouse_conditions(t)
        if n_mouse_cond:
            print('0i: %d mouse condition(s) guarded -> DB_ui_cond_mouse' % n_mouse_cond)
    if 'TimerStart' in t and 'RMinBJ' in t:
        from doctor.port import new as _new_module
        t, n_smooth_clock = _new_module.smooth_clock(t)
        if n_smooth_clock:
            print('0i: %d smooth interpolation clock(s) -> DB_timer_dt' % n_smooth_clock)
    if 'SupportMainID' in t and 'EXExecuteScript' in t:
        from doctor.port import new as _new_module
        t, n_conta = _new_module.conta_jn(t)
        if n_conta:
            print('0i: %d M16 account read(s) through EXExecuteScript -> DB_nome_conta' % n_conta)
    if 'DzEnableWideScreen' in t and 'Screen__sideLeft' in t and 'View__OnSmooth' in t:
        from doctor.port import new as _new_module
        t, n_diag = _new_module.diag_ui(t)
        if n_diag:
            print('0i: wide-screen diagnostic -> DB_diag_tick')
    if 'View_Step' in t and 'View__Apply' in t and 'View__OnSmooth' in t:
        from doctor.port import new as _new_module
        t, n_cam = _new_module.camera_direta(t)
        if n_cam:
            print('0i: camera direta no View_Step/View__OnTick -> DB_camdiag_tick')

    job_progress.step_size('1', 'Building the script: the field table')
    failures, _info, _pixel_data = field_table.run_action(r.TABLE_SOURCE, table, r.LEVEL_FIELDS,
                                                          controle=getattr(r, 'CONTROL_TABLE', True),
                                                          by_name=getattr(r, 'SLK_BY_NAME', False),
                                                          units_w3u=getattr(r, 'EXTRACT', None),
                                                          w3u_model_carriers=getattr(r, 'W3U_CARRIERS', None))
    if failures:
        aborts('1 (3d table)', failures)

    job_progress.step_size('2', 'Building the script: SLK reads')
    t, info = class1.applies(t, table=table, expected_count=exp_len['class1'],
                             tolerant_mode=getattr(r, 'CLASS1_TOLERANT', False))
    if info['by_class'].get('class 1 in game'):
        print(
            '3d: %d class 1 site(s) with the field or the id only in the game: the EXExecuteScript of the game answers'
            % info['by_class']['class 1 in game']
        )
    if info['failures']:
        aborts('2 (3d)', info['failures'])
    print('3d: %d EXExecuteScript -> DB_slk_get' % info['swapped'])
    medidas['class1'] = info['swapped']

    if any(str(p) == 'out/xlsx_tabela.j' for p in r.PARTS if not isinstance(p, (list, tuple))):
        n = spreadsheets(r, t, raw_data)
        verify('2b spreadsheets', exp_len.get('xlsx'), n)
        medidas['xlsx'] = n

    job_progress.step_size('3', 'Building the script: Lua hooks')
    t, n = r.traduz(t, raw_data) if hasattr(r, 'traduz') else traduz(r, t, raw_data)
    verify('3h swaps', exp_len.get('translation'), n)
    medidas['translation'] = n

    if getattr(r, 'TR_ALL_HASH', False):
        t, replacements = swap_all_hashes(t, all_texts(r))
        n = sum(replacements.values())
        print('3b: %d hash constant(s) of %d translated key(s) -> the English hash' % (n, len(replacements)))
        verify('3b key hashes', exp_len.get('all_entries_hash'), n)
        medidas['all_entries_hash'] = n

    job_progress.step_size('4a', 'Building the script: dotted model names')
    listing = getattr(r, 'NO_DOT', None)
    if listing:
        from doctor.port import name_without_dot

        lat = dict(
            (o.encode('utf-8').decode('latin-1'), n.encode('utf-8').decode('latin-1')) for o, n in listing.items()
        )
        t, tally = name_without_dot.swap(t, lat, sep=chr(92) * 2)
        n = sum(tally.values())
        print('4a no_dot: %d model literal(s) with several dots -> the alias %s'
              % (n, dict((k, v) for k, v in tally.items() if v)))
        verify('4a no_dot', exp_len.get('no_dot'), n)
        medidas['no_dot'] = n

    job_progress.step_size('4', 'Building the script: map fixes')
    if getattr(r, 'UI_DEFAULT', False):
        import ui_front
        try:
            t, rep_ui = ui_front.kk(r, t)
        except ui_front.FrontFailed as e:
            aborts('4 ui_front (the UI kit and the F2 panel)', [e])
        if rep_ui.get('dialogs') is not None:
            medidas['dialogs'] = rep_ui['dialogs']
    if hasattr(r, 'decisoes'):
        t, details = r.decisoes(t)
        print('user decisions and fixes of the original map: %s' % details)

    if getattr(r, 'SINGLE_PLAYER', False):
        job_progress.step_size('4s', 'Building the script: single player')
        t, info = single_player_lock(r, t)
        if 'single_player_lock' in exp_len or info['state'] != 'nothing':
            verify('4s single player', exp_len.get('single_player_lock'), len(info['changes']))
            medidas['single_player_lock'] = len(info['changes'])

    job_progress.step_size('4c', 'Building the script: chat commands')
    if getattr(r, 'CHAT_NORMAL', False):
        n = t.count('GetEventPlayerChatString()')
        t = t.replace('GetEventPlayerChatString()', 'KK_chat()')
        print('4c chat: %d chat read(s) -> KK_chat() (the command is case-insensitive)' % n)
        verify('4c chat', exp_len.get('chat'), n)
        medidas['chat'] = n

    job_progress.step_size('5', 'Building the script: effects and unit states')
    t, info = effects.applies(t, expected_count=exp_len['effects'])
    if info['failures']:
        aborts('5 (3f)', info['failures'])
    print('3f: %s' % {k: v for k, v in info.items() if k not in ('failures',)})
    medidas['effects'] = dict(info['by_native'])
    t, info = statuses.applies(t, expected_count=exp_len['statuses'])
    if info['failures']:
        aborts('6 (3g)', info['failures'])
    print('3g: %s' % {k: v for k, v in info.items() if k not in ('failures',)})
    medidas['statuses'] = dict(info['by_category'])

    job_progress.step_size('7', 'Building the script: save wiring')
    if hasattr(r, 'wiring'):
        t, info = r.wiring(t)
        if info['failures']:
            aborts('7 (wiring)', info['failures'])

    job_progress.step_size('7c', 'Building the script: save wiring')
    if getattr(r, 'SAVE_WIRING', False):
        t, info = save_wiring.applies(t)
        if info['failures']:
            aborts('7c (save wiring)', info['failures'])
        save_wiring.report_data(info)

    job_progress.step_size('7b', 'Building the script: engine differences')
    t, info = engine.applies(t, expected_count=exp_len['engine'])
    if info['failures']:
        aborts('7b (engine)', info['failures'])
    engine.report_data(info)
    medidas['engine'] = dict((k, info[k]) for k in ('destroy_timer', 'dead_unit', 'damage_target', 'target_damage_bj',
                                                  'damage_dealt'))

    if getattr(r, 'SMARTCAST', False):
        if not any(str(p).replace('KK:', '') == smartcast.PART for p in r.PARTS if not isinstance(p, (list, tuple))):
            aborts(
                '7d (smartcast)', ['the recipe turns SMARTCAST on without the part KK:%s in PARTES' % smartcast.PART]
            )
        t, info = smartcast.applies(t, getattr(r, 'EXTRACT', None))
        if info['failures']:
            aborts('7d (smartcast)', info['failures'])
        smartcast.report_data(info)

    job_progress.step_size('8', 'Building the script: local interface code')
    t, info = ui_local.applies(t, exp_len['ui_local'], fixed_ones=getattr(r, 'UI_FIXED', False),
                               tolerant_mode=getattr(r, 'UI_TOLERANT', False))
    if info.get('outside'):
        print(
            'WARNING 3n: %d interface event record(s) without literal `sync`/`code` were left without the local wrapper: %s'
            % (len(info['outside']), '; '.join(info['outside'][:5]))
        )
    if info['failures']:
        aborts('8 (3n)', info['failures'])
    ui_local.report_data(info)
    medidas['ui_local'] = dict(
        (k, info[k]) for k in ('local_vars', 'functions', 'synchronous_ones', 'quadro', 'boot_info')
    )
    params_file = os.path.join(r.ROOT, 'port', 'kk_parametros.json')
    _names_params = json.load(open(params_file, encoding='utf-8')) if os.path.isfile(params_file) else {}
    if _names_params.get('KK_UI_NOMES') == 'true':
        _computed = _names_params.get('KK_UI_NOMES_CTX') == 'true'
        t, n = ui_local.name_list(t, computed=_computed)
        print('3n names: %d frame name(s) converted on every machine (KK_UI_NOMES)%s'
              % (n, '; plus %d looked up with a computed number (KK_UI_NOMES_CTX)' % len(ui_local.computed_names(t))
                 if _computed else ''))
        verify('8a names', exp_len.get('ui_names'), n)
    if 'thread_fix' in exp_len:
        t, info = thread_local.fixable(t, methods=bool(exp_len.get('thread_metodos')),
                                       calls=exp_len.get('thread_chamadas'), roots=exp_len.get('thread_raizes'),
                                       elseif_local=bool(exp_len.get('thread_elseif')))
        if info['failures']:
            aborts('8b (the local code fix)', info['failures'])
        print('8b fix: %d function(s) switched to %d copy(ies) without a trigger (%s)'
              % (info['replacements'], len(info['copies']), ', '.join(info['copies'][:8])))
        verify('8b fix', exp_len['thread_fix'], {'replacements': info['replacements'], 'copies': len(info['copies'])})
    elif getattr(r, 'THREAD_FIX', False):
        t_c, info = thread_local.fixable(t, methods=True)
        if info['failures']:
            print('WARNING 8b fix: refused, the text stays as it was (%s)' % '; '.join(info['failures'][:4]))
        else:
            t = t_c
            print('8b fix: %d function(s) switched to %d copy(ies) without a trigger (%s)'
                  % (info['replacements'], len(info['copies']), ', '.join(info['copies'][:8])))
        r.THREAD_INFO = {'replacements': 0 if info['failures'] else info['replacements'],
                         'copies': 0 if info['failures'] else len(info['copies']), 'failures': list(info['failures'])}
        medidas['thread_fix'] = dict((k, r.THREAD_INFO[k]) for k in ('replacements', 'copies'))
    if getattr(r, 'THREAD_FIX', False):
        t, info_lf = ui_frames_local.aplica(t)
        ui_frames_local.relata(info_lf)
        r.LOCAL_FRAMES_INFO = info_lf
    branches = 'thread_fix' in exp_len
    roots_t, elseif_t = exp_len.get('thread_raizes'), bool(exp_len.get('thread_elseif'))
    found_t = thread_local.audit(t, branches=branches, roots=roots_t, elseif_local=elseif_t)
    found_c = [a for a in thread_local.audit(t, creation=True, branches=branches, roots=roots_t, elseif_local=elseif_t)
               if all(x.startswith('+') for x in a[1])]
    if 'local' in exp_len:
        thread_local.report_data(found_t)
        if found_c:
            print('   natives that create a handle reached from local code: %d function(s) (%s)'
                  % (len(found_c), ', '.join(a[0] for a in found_c[:8])))
        medida = {'threads': len(found_t), 'cria': len(found_c)}
        verify('8b (local code)', exp_len['local'], medida)
        medidas['local'] = medida
    elif found_t:
        print('WARNING 8b: a thread in local code (it desyncs; `thread_local.py`): %s'
              % '; '.join('%s (%s)' % (a[0], ', '.join(a[1])) for a in found_t[:6]))
    r.BJ_INFO = bj_local(t, exp_len, branches, roots_t, elseif_t, warning=getattr(r, 'BJ_AVISO', False))
    if getattr(r, 'KEY_BOX', False):
        from doctor.port import new as _new_module
        t, n_silenced = _new_module.silence_checkbox(t)
        print('8c: %d local wrapper(s) skip the event of the layer click on a check box' % n_silenced)

    job_progress.step_size('9', 'Building the script: terrain and desync')
    cfg = {'ext': r.DESYNC_EXT, 'extract': r.EXTRACT, 'raw_data': r.CRU, 'copy': os.path.join(r.OUT, 'mapa_terreno.j'),
           'expected_count': exp_len['desync']}
    t, info = desync.applies(t, cfg)
    if info['failures']:
        aborts('9 (3q)', info['failures'])
    desync.report_data(info)
    medidas['desync'] = {
        'replacements': info['replacements'],
        'voo': info['voo'],
        'line_list': info['h'],
        'segments': info['segments'],
        'platforms': info['platforms'],
        'platform_tilepoints': info['platform_tilepoints'],
    }

    if getattr(r, 'HUD_LOL', False):
        t, info = hud_lol.applies(t)
        if info['failures']:
            aborts('9b (hud_lol)', info['failures'])
        hud_lol.report_data(info)

    requested = getattr(r, 'DEFERRED_MAIN', None)
    if requested is not False:
        t2, info = deferred_main.applies(t, local_vars=bool(getattr(r, 'MAIN_LOCALS', False)))
        if info['failures'] and requested:
            aborts('9c (deferred main)', info['failures'])
        if info.get('ja_aplicado'):
            print('9c main adiado: ja aplicado neste texto (marcador presente); mantido')
        elif info['failures']:
            print('9c deferred main: NOT applied (main stays on the loading screen): %s' % '; '.join(info['failures']))
        else:
            t = t2
            deferred_main.report_data(info)
            medidas['deferred_main'] = {
                'frames': info['frames'],
                'slices': info['slices'],
                'trigger_list': info['trigger_list'],
            }

    if getattr(r, 'OPS_CHUNKS', False):
        t, info_ops = ops_chunks.applies(t)
        ops_chunks.report_data(info_ops)
        r.OPS_INFO = info_ops
        medidas['ops_chunks'] = {'functions': len(info_ops.get('functions') or [])}
        t, trigger_info = ops_chunks.trigger_list(t)
        if any(trigger_info.get(k) for k in ('trigger_list', 'removed', 'multiboard', 'deindex')):
            ops_chunks.report_trigger_fixes(trigger_info)

    if getattr(r, 'UI_NATIVE_AUTO', False):
        t, info_ui = esconde_nativa_auto(t)
        if info_ui:
            print('9e UI nativa: %s vivia sem chamada; DB_ui_nativa_esconde() entra num relogio de 0 s depois do inicio'
                  % info_ui['funcao_morta'])
            medidas['ui_nativa_auto'] = info_ui

    if getattr(r, 'FDF_LARGA', False):
        dados_fdf = getattr(r, 'FDF_INFO', None)
        if not dados_fdf or not dados_fdf.get('layout'):
            from doctor.port import fdf_larga as _fdf_larga
            dados_fdf = _fdf_larga.collect(r.EXTRACT)
        t, info_fdf = fdf_larga_auto(t, dados_fdf)
        if info_fdf:
            print('9f FDF larga: %d template(s) no modo 16:9 fixo centrado (DB_fdf_fixo=true no main, mini_dx=%.6g)'
                  % (info_fdf['templates'], info_fdf.get('mini_dx') or 0.0))
            medidas['fdf_larga'] = {'templates': info_fdf['templates'], 'function': info_fdf['function'],
                                     'mini_dx': info_fdf.get('mini_dx') or 0.0}

    t, info_dica = dica_borda.applies(t)
    if info_dica:
        print('9g tooltip edge flip: %d helper(s) now call the map flip helper after showing the tooltip (%s)'
              % (info_dica['replacements'], ', '.join(info_dica['functions'][:8])))
        medidas['dica_borda'] = info_dica

    job_progress.step_size('10-12', 'Building the script: the port layer')
    source = ['--source=' + r.NATIVES_SOURCE] if getattr(r, 'NATIVES_SOURCE', None) else []
    layer.configure_layer(r.ROOT, r.PARTS, compat=r.COMPAT, out=r.OUT, output=blizzard, analise=r.OUT,
                          map_natives=map_natives, generator=r.GENERATOR, no_stub=no_stub,
                          types=layer_types)
    texts = [to_utf8(t)] + [layer.read_part_utf8(p) for p in layer.layer_files()
                            if os.path.basename(p) != os.path.basename(chars)]
    n_chars, sha_chars = char_table.make_table(texts, chars, generator=r.GENERATOR)
    print('DB_SH character table: %d characters -> %s (sha %s)' % (n_chars, chars, sha_chars))
    old_keys = getattr(r, 'PREVIOUS_LAYER', None)
    if old_keys:
        base_layer_report = os.path.join(r.OUT, 'base_layer_report.j')
        rc = layer.main(['--no-pjass', '--layer=' + base_layer_report] + source)
        if rc:
            aborts('12 (re-port base)', ['camada.main returned %s' % rc])
        base_layer_text = open(base_layer_report, 'rb').read().decode('latin-1')
        recovered_map_part, map_part_info = layer.recover_previous_map_part(old_keys, base_layer_text, t)
        if recovered_map_part:
            map_part_file = os.path.join(r.OUT, 'previous_map_part.j')
            open(map_part_file, 'wb').write(recovered_map_part.encode('latin-1', 'replace'))
            print('10-12: re-port: %d function(s) and %d global(s) from the previous layer kept in '
                  'out/previous_map_part.j' % (len(map_part_info['functions']), len(map_part_info['globals_block'])))
            r.PARTS = list(r.PARTS) + ['out/previous_map_part.j']
            r.LAYER_GLOBALS_ON_TOP = True
            layer.configure_layer(r.ROOT, r.PARTS, compat=r.COMPAT, out=r.OUT, output=blizzard, analise=r.OUT,
                                  map_natives=map_natives, generator=r.GENERATOR, no_stub=no_stub,
                                  types=layer_types)
            texts = [to_utf8(t), recovered_map_part] + [layer.read_part_utf8(p) for p in layer.layer_files()
                                                        if os.path.basename(p) != os.path.basename(chars)]
            n_chars, sha_chars = char_table.make_table(texts, chars, generator=r.GENERATOR)
            print('DB_SH character table: %d characters -> %s (sha %s)'
                  % (n_chars, chars, sha_chars))
    rc = layer.main(['--no-pjass', '--output=' + blizzard] + source)
    if rc:
        aborts('11 (blizzard.j of the layer)', ['camada.main returned %s' % rc])
    blz = open(blizzard, 'rb').read().decode('latin-1')
    t, info = natives.drop_emulated(t, natives.defined_in_layer(blz))
    if info['failures']:
        aborts('11 (strip the emulated natives)', info['failures'])
    natives.report_strip(info, r.CRU)
    t, info = natives.inject_engine(t, open(map_natives, 'rb').read().decode('latin-1'))
    if info['failures']:
        aborts('11 (the natives of the engine)', info['failures'])
    natives.report_engine(info)
    open(pre, 'wb').write(t.encode('latin-1'))
    print('pre-injection: %s (%d B, sha %s)' % (pre, len(t), sha(t)))
    rc = layer.main(['--layer=' + layer_path] + source)
    if rc:
        aborts('12 (the layer in 3 sections)', ['camada.main returned %s' % rc])
    inject.configure_layer(r.ROOT, j=pre, layer_file=layer_path, extract=r.CRU, map_natives=map_natives,
                           no_stub=no_stub, layer_globals_on_top=getattr(r, 'LAYER_GLOBALS_ON_TOP', False))
    rc = inject.main(['--apply', '--j=' + pre, '--output=' + final, '--layer=' + layer_path])
    if rc:
        aborts('12 (injection)', ['injeta.main returned %s' % rc])
    end_pos = open(final, 'rb').read().decode('latin-1')
    print('FINAL: %s (%d B, sha %s)' % (final, len(end_pos), sha(end_pos)))
    report_measures(exp_len, medidas)
    if '--no-pjass' not in argv:
        tmp = os.path.join(r.OUT, '_pjass')
        print('\n### GATE G1 (the blizzard.j of the layer and the war3map.j PRE-injection)')
        job_progress.step_size('g1', 'Checking the script: compiler gate 1')
        g1 = pjass.main(['--conjunto', '--j=' + pre, '--blizzard=' + blizzard], root=r.ROOT, tmp=tmp)
        print('\n### GATE G2 (the blizzard.j OF THE GAME + the war3map.j WITH the layer)')
        job_progress.step_size('g2', 'Checking the script: compiler gate 2')
        g2 = pjass.main(['--j=' + final], root=r.ROOT, tmp=tmp)
        print('\nG1 %s | G2 %s' % ('PASS' if g1 == 0 else 'FAIL', 'PASS' if g2 == 0 else 'FAIL'))
        if g1 or g2:
            sys.exit(1)
    print('\ndone in %.0f s' % (time.time() - t0))
    return 0
