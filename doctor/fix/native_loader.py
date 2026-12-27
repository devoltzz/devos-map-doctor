# Finds the code that loads native code (a DLL) on the player's computer: the Windows programs inside the map, a memory exploit AI script the map starts, a program name spelled in integer constants.
import functools
import os
import re
import struct


HERE = os.path.dirname(os.path.abspath(__file__))
KK = os.path.normpath(os.path.join(HERE, '..', 'kk'))

PROGRAM_EXTS = ('.dll', '.exe', '.asi', '.mix', '.sys', '.ocx', '.cpl', '.scr')
RX_AI_CALL = re.compile(r'\b(?:StartCampaignAI|StartMeleeAI)[ \t]*\([^\r\n]*?,[ \t]*"([^"\r\n]+)"[ \t]*\)')
_RX_AI_CALL_PADRAO = RX_AI_CALL
RX_INT32 = re.compile(r'(?<![\w$.])(?:0[xX]([0-9A-Fa-f]{1,8})|\$([0-9A-Fa-f]{1,8})|([1-9][0-9]{0,9}))(?![\w.])')
RX_HEX32 = re.compile(r'(?:0[xX]|\$)(?=[0-9A-Fa-f])')
RX_PROGRAM_NAME = re.compile(r'[\w.\-]{1,64}\.(?:dll|exe|asi)\b', re.I)
_NUMBER_CHARS = frozenset('$0123456789abcdefABCDEFxX')
RX_NUMBER = re.compile(r'0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|\d+')
_RX_HEX32_PADRAO = RX_HEX32
_RX_INT32_PADRAO = RX_INT32
RX_FILE_NAME = re.compile(r'[\w\-]{1,64}\.[A-Za-z0-9]{2,4}\b')
SYSTEM_DLLS = frozenset(('kernel32.dll', 'kernelbase.dll', 'ntdll.dll', 'user32.dll', 'gdi32.dll', 'advapi32.dll',
                         'shell32.dll', 'ole32.dll', 'oleaut32.dll', 'msvcrt.dll', 'ws2_32.dll', 'wininet.dll',
                         'winmm.dll', 'version.dll', 'psapi.dll', 'comctl32.dll', 'storm.dll', 'game.dll',
                         'war3.exe', 'warcraft iii.exe'))
INSTALLERS = ((b'NullsoftInst', 'NSIS'), (b'Nullsoft Install System', 'NSIS'), (b'Inno Setup Setup Data', 'Inno Setup'))


def _nothing(*_a, **_k):
    pass


def pe_kind(head):
    if len(head) < 0x40 or head[:2] != b'MZ':
        return None
    off = struct.unpack_from('<I', head, 0x3C)[0]
    if off < 0x40 or off + 24 > len(head) or head[off:off + 4] != b'PE\0\0':
        return None
    characteristics = struct.unpack_from('<H', head, off + 22)[0]
    return 'dll' if characteristics & 0x2000 else 'exe'


def installer_of(data):
    for mark, name in INSTALLERS:
        if mark in data:
            return name
    return None


def _cut(s, lo, hi):
    def back(i, chars):
        while i > lo and s[i - 1] in chars:
            i -= 1
        return i
    starts = []
    s2 = back(hi, ' \t,')
    if s2 < hi:
        starts.append(s2)
    i = back(hi, ' \t')
    if i > lo and s[i - 1] == ',':
        i = back(i - 1, ' \t')
    j = i
    while j > lo and (s[j - 1] in _NUMBER_CHARS or s[j - 1].isdecimal()):
        j -= 1
    if j == i or RX_NUMBER.fullmatch(s, j, i):
        k = back(j, ' \t')
        if k > lo and s[k - 1] == '+':
            starts.append(back(k - 1, ' \t'))
    return min(starts) if starts else hi


RX_PROGRAM_EXT = re.compile(r'\.(?:dll|exe|asi)', re.I)
RX_NAME_CHAR = re.compile(r'[\w.\-]')


def program_names(text):
    out = []
    done = -1
    n = len(text)
    for e in RX_PROGRAM_EXT.finditer(text):
        if e.start() < done:
            continue
        a = e.start()
        while a > 0 and RX_NAME_CHAR.match(text, a - 1):
            a -= 1
        b = e.end()
        while b < n and RX_NAME_CHAR.match(text, b):
            b += 1
        out.extend(m.group(0) for m in RX_PROGRAM_NAME.finditer(text[a:b]))
        done = b
    return out


def _same_place(text, a, b):
    if b is None:
        return False
    if a[0] == b[0]:
        return a[1] == b[1]
    return a[1] - a[0] == b[1] - b[0] and text[a[0]:a[1]] == text[b[0]:b[1]]


def _ai_calls(text):
    if RX_AI_CALL is _RX_AI_CALL_PADRAO:
        try:
            from doctor.fix import checks_native
            nat = checks_native.load_data()
            if nat is not None:
                r = nat.ai_calls(text)
                if r is not checks_native.NO:
                    return sorted(set(x.replace('\\\\', '\\') for x in r))
        except Exception:
            pass
    return sorted(set(m.group(1).replace('\\\\', '\\') for m in RX_AI_CALL.finditer(text)))


def spelled_names(text, rx=RX_PROGRAM_NAME):
    uniq = {}
    for t in _spelled_texts(text):
        for m in rx.finditer(t):
            uniq.setdefault(m.group(0).lower(), m.group(0))
    return list(uniq.values())


@functools.lru_cache(maxsize=2)
def _spelled_texts(text):
    if RX_HEX32 is _RX_HEX32_PADRAO and RX_INT32 is _RX_INT32_PADRAO:
        try:
            from doctor.fix import checks_native
            nat = checks_native.load_data()
            if nat is not None:
                r = nat.spelled_texts(text)
                if r is not checks_native.NO:
                    return r
        except Exception:
            pass
    out = []
    run = []

    def flush():
        if len(run) >= 2:
            out.append(''.join(run))
        del run[:]

    def text_bytes(b):
        return bool(b) and all(32 < c < 127 for c in b)
    last, last_target = -1, None
    seen, line_start = 0, 0
    here = 0
    while True:
        if not run:
            m = RX_HEX32.search(text, here)
            if m is None:
                break
            here = m.start()
            m = RX_INT32.match(text, here)
            if m is None:
                here += 1
                continue
        else:
            m = RX_INT32.search(text, here)
            if m is None:
                break
        here = m.end()
        if m.group(3):
            v = int(m.group(3))
            if not run or v > 0xFFFFFFFF or m.start() - last >= 400:
                continue
            if not text_bytes(struct.pack('<I', v).rstrip(b'\0')):
                continue
        else:
            v = int(m.group(1) or m.group(2), 16)
        nl = text.rfind('\n', seen, m.start())
        if nl >= 0:
            line_start = nl + 1
        seen = m.start()
        target = (line_start, _cut(text, line_start, m.start()))
        if last >= 0 and (m.start() - last >= 400 or not _same_place(text, target, last_target)):
            flush()
        last, last_target = m.end(), target
        parts = struct.pack('<I', v).split(b'\0')
        if not text_bytes(parts[0]) and parts[0]:
            flush()
            continue
        if parts[0]:
            run.append(parts[0].decode('ascii'))
        if len(parts) > 1:
            flush()
            for rest in parts[1:]:
                if text_bytes(rest):
                    flush()
                    run.append(rest.decode('ascii'))
    flush()
    return out


def _read(a, name):
    from doctor.fix import unprotect
    try:
        return unprotect._read(a, name)
    except Exception:
        return None


def scan(path, text=None, progress=None, names=None):
    from doctor.mpq import map_context
    from doctor.mpq import mpqnames
    from doctor.models import model_check
    p = progress or _nothing
    out = {'binaries': [], 'exploit_scripts': [], 'spelled': [], 'found': False}
    a = map_context.opens(path) if isinstance(path, str) else path
    if text is None:
        raw = _read(a, 'war3map.j') or _read(a, 'scripts\\war3map.j') or _read(a, 'war3map.lua') or b''
        text = raw.decode('latin-1')
    names = set(names if names is not None else model_check._names(a))
    calls = _ai_calls(text)
    names.update(calls)
    names.update(program_names(text))
    p('Reading the scripts the map starts')
    from doctor.port import map_ai_exploit
    spelled = spelled_names(text)
    files = spelled_names(text, RX_FILE_NAME)
    for n in calls:
        ai = _read(a, n)
        if not ai:
            continue
        ai = ai.decode('latin-1')
        if map_ai_exploit.signature(ai.replace('\r\n', '\n').replace('\r', '\n')):
            out['exploit_scripts'].append(n)
        spelled += spelled_names(ai)
        files += spelled_names(ai, RX_FILE_NAME)
    names.update(files)
    p('Looking for programs inside the map')
    by_block = {}
    for n in sorted(names, key=str.lower):
        try:
            r = a.find(n)
        except Exception:
            r = None
        if r is not None:
            by_block.setdefault(r[1], n)
    for bi in a.pointed_blocks():
        name = by_block.get(bi)
        try:
            if name is not None:
                state, head = a.validate_light(bi, name)
                if state != 'ok':
                    continue
            else:
                head = mpqnames.read_unnamed(a, bi, whole=False)
        except Exception:
            continue
        kind = pe_kind(head or b'')
        if not kind:
            continue
        data = (_read(a, name) if name is not None else mpqnames.read_unnamed(a, bi)) or b''
        inst = installer_of(data)
        ext = os.path.splitext(name or '')[1].lower()
        out['binaries'].append({'name': name or '#%d' % bi, 'size': len(data) or a.blocks[bi][2],
                                'kind': 'installer' if inst else kind, 'installer': inst,
                                'disguised': bool(name) and ext not in PROGRAM_EXTS})
    seen = set()
    out['spelled'] = [n for n in spelled if n.lower() not in SYSTEM_DLLS
                      and not (n.lower() in seen or seen.add(n.lower()))]
    out['binaries'].sort(key=lambda b: (b['name'].startswith('#'), b['name'].lower()))
    out['found'] = bool(out['binaries'] or out['exploit_scripts'] or out['spelled'])
    return out
