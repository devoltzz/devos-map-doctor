# Rewrites the calls that behave differently on the Warcraft III 3.0 engine.
from doctor.port import fast_rx as re
from doctor.port import ui_local
from doctor.port import swap_calls


DAMAGE_SWAPS = {'UnitDamageTarget': 'KK_dano_alvo', 'UnitDamageTargetBJ': 'KK_dano_alvo_bj',
                'EXGetEventDamageData': 'KK_dano_dado'}
DAMAGE_KEYS = {
    'UnitDamageTarget': 'damage_target',
    'UnitDamageTargetBJ': 'target_damage_bj',
    'EXGetEventDamageData': 'damage_dealt',
}

RX_DESTROYS = re.compile(r'\bcall[ \t]+DestroyTimer[ \t]*\(')
RX_TYPE_CHECK = re.compile(r'(?<![\w.])IsUnitType\s*\(')
RX_AVUL = re.compile(r'(?<![\w.])(UnitRemoveAbility(?:BJ)?)\s*\(')
RX_TEXT = re.compile(r'//[^\n]*|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\\n]|\\.){1,4}\'', re.S)


_LAST = [None]


def _outside_text(body_text):
    import bisect
    kept = _LAST[0]
    if kept is not None and kept[0] == body_text:
        return kept[1]
    begin, end_pos = [], []
    for m in RX_TEXT.finditer(body_text):
        if m.group(0)[0] != '/':
            begin.append(m.start())
            end_pos.append(m.end())

    def outside(p):
        k = bisect.bisect_right(begin, p) - 1
        return k < 0 or p >= end_pos[k]
    _LAST[0] = (body_text, outside)
    return outside


def swap_destroy(body_text):
    if 'DestroyTimer' not in body_text:
        return body_text, 0
    outside = _outside_text(body_text)
    n = [0]

    def sub(m):
        if not outside(m.start()):
            return m.group(0)
        n[0] += 1
        return 'call KK_tmr_destroi('
    return RX_DESTROYS.sub(sub, body_text), n[0]


def dead_swap(body_text):
    replacements = []
    outside = _outside_text(body_text) if 'UNIT_TYPE_DEAD' in body_text else None
    for m in RX_TYPE_CHECK.finditer(body_text):
        if outside is None or not outside(m.start()):
            continue
        opens = m.end() - 1
        end_pos = ui_local.on_close(body_text, opens)
        if end_pos < 0:
            continue
        core_part = body_text[opens + 1:end_pos]
        if '\n' in core_part:
            continue
        args = ui_local.arguments(core_part)
        if len(args) != 2 or core_part[args[1][0]:args[1][1]].strip() != 'UNIT_TYPE_DEAD':
            continue
        replacements.append((m.start(), end_pos + 1, 'KK_unid_morta(%s)' % core_part[args[0][0]:args[0][1]].strip()))
    return ui_local.apply_replacements(body_text, replacements), len(replacements)


def avul_swap(body_text):
    if 'Avul' not in body_text:
        return body_text, 0
    outside = _outside_text(body_text)
    replacements = []
    for m in RX_AVUL.finditer(body_text):
        if not outside(m.start()):
            continue
        opens = m.end() - 1
        end_pos = ui_local.on_close(body_text, opens)
        if end_pos < 0:
            continue
        core_part = body_text[opens + 1:end_pos]
        if '\n' in core_part:
            continue
        args = ui_local.arguments(core_part)
        if len(args) != 2:
            continue
        a, b = [core_part[x[0]:x[1]].strip() for x in args]
        if m.group(1) == 'UnitRemoveAbilityBJ':
            abil, u = a, b
        else:
            u, abil = a, b
        if abil not in ("'Avul'", '"Avul"') or not u:
            continue
        replacements.append((m.start(), end_pos + 1, 'KK_tira_avul(%s)' % u))
    return ui_local.apply_replacements(body_text, replacements), len(replacements)


RX_FILE_HASH = re.compile(r'^([ \t]*)if[ \t]+EXLoadFileHashKey\(\s*"((?:[^"\\]|\\.)*)"\s*\)\s*!=\s*"[0-9A-Fa-f]*"'
                          r'[ \t]+then[ \t]*$')


def strip_file_hash_checks(body_text):
    if 'EXLoadFileHashKey' not in body_text:
        return body_text, []
    line_list = body_text.split('\n')
    removed = []
    i = 0
    while i < len(line_list):
        m = RX_FILE_HASH.match(line_list[i].rstrip('\r'))
        if not m:
            i += 1
            continue
        level, j = 0, i + 1
        while j < len(line_list):
            s = line_list[j].strip()
            if re.match(r'if\b', s):
                level += 1
            elif re.match(r'endif\b', s):
                if level == 0:
                    break
                level -= 1
            elif level == 0 and re.match(r'else(if)?\b', s):
                j = -1
                break
            j += 1
        if j < 0 or j >= len(line_list):
            i += 1
            continue
        cr = '\r' if line_list[i].endswith('\r') else ''
        line_list[i] = '%s// [port] removed the anti-tamper check: %s%s' % (m.group(1), m.group(2), cr)
        for k in range(i + 1, j + 1):
            line_list[k] = '%s//%s%s' % (m.group(1), line_list[k].strip(), '\r' if line_list[k].endswith('\r') else '')
        removed.append(m.group(2))
        i = j + 1
    return '\n'.join(line_list), removed


RX_STRING_LITERAL = r'"(?:[^"\\]|\\.)*"'
RX_QUEST_ARG = r'(?:%s|GetLocalizedString\s*\(\s*%s\s*\))' % (RX_STRING_LITERAL, RX_STRING_LITERAL)
RX_QUEST_BJ = re.compile(r'(\bCreateQuestBJ\s*\(\s*[^,()"]+,\s*)(%s)(\s*,\s*)(%s)' % (RX_QUEST_ARG, RX_QUEST_ARG))
RX_QUEST_SET = re.compile(r'(\bQuestSet(?:Title|Description)\s*\(\s*[^,()"]+,\s*)""(\s*\))')


def empty_quest_text(body_text):
    n = [0]

    def _bj(m):
        title_text, decomp = m.group(2), m.group(4)
        if title_text == '""':
            title_text, n[0] = '" "', n[0] + 1
        if decomp == '""':
            decomp, n[0] = '" "', n[0] + 1
        return m.group(1) + title_text + m.group(3) + decomp

    def _set(m):
        n[0] += 1
        return m.group(1) + '" "' + m.group(2)
    if 'Quest' not in body_text:
        return body_text, 0
    outside = _outside_text(body_text)
    body_text = RX_QUEST_BJ.sub(lambda m: _bj(m) if outside(m.start()) else m.group(0), body_text)
    outside = _outside_text(body_text)
    body_text = RX_QUEST_SET.sub(lambda m: _set(m) if outside(m.start()) else m.group(0), body_text)
    return body_text, n[0]


def applies(body_text, expected_count=None, to_report=False):
    failures = []
    info = {'failures': failures}
    line_list = body_text.count('\n')
    body_text, n_dt = swap_destroy(body_text)
    body_text, n_dead = dead_swap(body_text)
    body_text, n_avul = avul_swap(body_text)
    body_text, info['file_hash_checks'] = strip_file_hash_checks(body_text)
    body_text, info['empty_quest_text'] = empty_quest_text(body_text)
    info['destroy_timer'] = n_dt
    info['dead_unit'] = n_dead
    info['avul'] = n_avul
    body_text, i_damage = swap_calls.applies(body_text, DAMAGE_SWAPS)
    failures.extend(i_damage['failures'])
    for native, hash_key in DAMAGE_KEYS.items():
        info[hash_key] = i_damage['by_native'][native]
    for k, v in (expected_count or {}).items():
        if v is not None and info.get(k) != v:
            failures.append('%s: measured %d, expected %d' % (k, info.get(k), v))
    if body_text.count('\n') != line_list:
        failures.append('the number of lines changed')
    if to_report and not failures:
        report_data(info)
    return body_text, info


def report_data(info):
    print('Reforged engine: %d `DestroyTimer` of the map -> KK_tmr_destroi (pause first); %d `IsUnitType(x, '
          'UNIT_TYPE_DEAD)` -> KK_unid_morta (removed counts as dead)' % (info['destroy_timer'], info['dead_unit']))
    print('  trigger damage (not physical): %d UnitDamageTarget -> KK_dano_alvo, %d UnitDamageTargetBJ -> '
          'KK_dano_alvo_bj, %d EXGetEventDamageData -> KK_dano_dado'
          % (info.get('damage_target', 0), info.get('target_damage_bj', 0), info.get('damage_dealt', 0)))
    if info.get('avul'):
        print('  invulnerable: %d UnitRemoveAbility(u, \'Avul\') -> KK_tira_avul(u) (takes the invulnerable state off)'
              % info['avul'])
    if info.get('empty_quest_text'):
        print('  quest: %d empty title/description literal(s) -> " " (the F9 quest log reads the empty text as a null '
              'pointer and closes the game)' % info['empty_quest_text'])
    if info.get('file_hash_checks'):
        print('  anti-tamper: %d file hash check(s) removed (%s): a port never matches the original hashes'
              % (len(info['file_hash_checks']), ', '.join(info['file_hash_checks'])))
