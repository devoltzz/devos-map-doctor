# Finds a map whose Lua the YDWE Lua engine ran (a DLL only the old game loaded): it does not run on Reforged.
import re


RX_EXEC = re.compile(
    r'\b(?:AbilityId|Cheat)\s*+\(\s*+"exec-lua:\s*+(?:\\"|\')?((?:[^"\'\\\s]|\\\\)++)(?:\\"|\')?\s*+"\s*+\)'
)
RX_LOADER = re.compile(r'StartCampaignAI\s*\([^\n]*"callback"\s*\)')
RX_TRIGGERS = (re.compile(r'CreateTrigger(?<!\wCreateTrigger)\s*\('), re.compile(r'TimerStart(?<!\wTimerStart)\s*\('))
_RX_STRING_OR_COMMENT = re.compile(r'"(?:[^"\\\n]|\\.)*+"|//[^\r\n]*')


def sem_comentarios(script):
    return _RX_STRING_OR_COMMENT.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), script or '')
FOLDERS = ('scripts\\', 'w3x2lni\\plugin\\import\\scripts\\', '')


def _module(name, read):
    base = name.replace('.', '\\')
    for folder in FOLDERS:
        for path in (folder + base + '.lua', folder + base + '\\init.lua'):
            try:
                data = read(path)
            except Exception:
                data = None
            if data:
                return {'name': path, 'bytes': len(data), 'bytecode': data[:4] == b'\x1bLua'}
    return None


def _exec_names(script):
    out = []
    k = script.find('exec-lua:')
    while k >= 0:
        i = k - 1
        if i > 0 and script[i] == '"':
            i -= 1
            while i > 0 and script[i].isspace():
                i -= 1
            if script[i] == '(':
                i -= 1
                while i > 0 and script[i].isspace():
                    i -= 1
                for name in ('AbilityId', 'Cheat'):
                    m = RX_EXEC.match(script, i + 1 - len(name)) if script.endswith(name, 0, i + 1) else None
                    if m:
                        out.append(m.group(1))
        k = script.find('exec-lua:', k + 9)
    return out


def detect(script, read=None):
    if 'exec-lua:' not in (script or ''):
        return None
    script = sem_comentarios(script)
    entries = list(dict.fromkeys(e.replace('\\\\', '\\') for e in _exec_names(script)))
    if not entries:
        return None
    triggers = sum(len(rx.findall(script)) for rx in RX_TRIGGERS)
    modules = [m for m in (_module(e, read) for e in entries) if m] if read else []
    return {'entries': entries, 'loader': bool(RX_LOADER.search(script)), 'all_lua': triggers == 0,
            'triggers': triggers, 'modules': modules}


def message(found):
    lua = 'Lua modules %s' % ', '.join(found['entries'][:6])
    if any(m['bytecode'] for m in found['modules']):
        lua += ', compiled'
    if found['all_lua']:
        return ('The game of this map is Lua run by the YDWE Lua engine (%s): a DLL the map ships, which only the old '
                'game loaded, through a memory trick. Reforged cannot load it, so the map starts and nothing happens. '
                'The port turns it into a Lua map that runs those modules.' % lua)
    return ('Part of this map is Lua run by the YDWE Lua engine (%s): a DLL the map ships, which only the old game '
            'loaded. Reforged cannot load it, so what the Lua did does not happen; the rest of the map (its JASS) '
            'runs. The port turns it into a Lua map that runs those modules.' % lua)
