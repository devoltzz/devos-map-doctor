# Exports the texts a player sees to one file and imports a translation back, checked.
import bisect
import collections
import gc
import hashlib
import json
import os
import re
import shutil
import struct

from doctor.fix import unprotect
from doctor.script import lua_ast
from doctor.mpq import mpqadd
from doctor.data import object_names
from doctor.data import objbin
from doctor.data import slk_patch
from doctor.translation import tr_apply
from doctor.translation import tr_compared
from doctor.translation import tr_extract
from doctor.translation import tr_pair_check
from doctor.translation import tr_lua
from doctor.translation import tr_screen_cjk
from doctor.data import w3i


FORMAT = 'devos-map-doctor-translation'
VERSION = 1
SCRIPTS = ('war3map.j', 'scripts\\war3map.j')
TEXT_FIELDS = {
    'w3u': {'unam': 'Name', 'utip': 'Tooltip', 'utub': 'Extended tooltip', 'ides': 'Description',
            'upro': 'Proper names', 'uawt': 'Awaken tooltip', 'utpr': 'Revive tooltip',
            'ucun': 'Caster upgrade names', 'ucut': 'Caster upgrade tooltips'},
    'w3t': {'unam': 'Name', 'utip': 'Tooltip', 'utub': 'Extended tooltip', 'ides': 'Description'},
    'w3a': {'anam': 'Name', 'atp1': 'Tooltip', 'aub1': 'Extended tooltip', 'aret': 'Research tooltip',
            'arut': 'Research extended tooltip', 'aut1': 'Turn off tooltip', 'auu1': 'Turn off extended tooltip'},
    'w3h': {'ftip': 'Tooltip', 'fube': 'Extended tooltip'},
    'w3q': {'gnam': 'Name', 'gtp1': 'Tooltip', 'gub1': 'Extended tooltip'},
    'w3b': {'bnam': 'Name'},
}
OBJECT_KIND = {'w3u': 'unit', 'w3t': 'item', 'w3a': 'ability', 'w3h': 'buff', 'w3q': 'upgrade', 'w3b': 'destructable'}
NAME_FIELDS = ('unam', 'anam', 'gnam', 'bnam', 'upro', 'ucun')
OBJECT_NAME_FIELDS = ('unam', 'anam', 'gnam', 'bnam', 'fnam')
W3I_FIELDS = (('name', 'map name'), ('author', 'map author'), ('description', 'map description'),
              ('players_recommended', 'suggested players'), ('loading_title', 'loading screen title'),
              ('loading_subtitle', 'loading screen subtitle'), ('loading_text', 'loading screen text'),
              ('prologue_title', 'prologue title'), ('prologue_subtitle', 'prologue subtitle'),
              ('prologue_text', 'prologue text'))
MISC_FILES = ('war3mapSkin.txt', 'war3mapMisc.txt')
DISPLAY_CALLS = ('Display', 'BlzFrameSetText', 'BlzFrameAddText', 'BlzFrameSetTooltip', 'DzFrameSetText',
                 'BlzSetAbilityTooltip', 'BlzSetAbilityExtendedTooltip', 'BlzSetAbilityActivated',
                 'BlzSetAbilityResearch', 'BlzSetUnitName', 'BlzSetHeroProperName', 'BlzSetItemName',
                 'BlzSetItemTooltip', 'BlzSetItemExtendedTooltip', 'BlzSetItemDescription', 'BlzDisplayChatMessage',
                 'SetTextTag', 'CreateTextTag', 'Dialog', 'Quest', 'CreateQuest', 'Multiboard', 'CreateMultiboard',
                 'Leaderboard', 'CreateLeaderboard', 'TimerDialogSetTitle', 'CreateTimerDialog', 'CustomVictory',
                 'CustomDefeat', 'SetPlayerName', 'TransmissionFromUnit', 'DoTransmission', 'SetCinematicScene',
                 'BJDebugMsg')
NOT_TEXT_CALLS = ('SetUnitAnimation', 'QueueUnitAnimation', 'AddUnitAnimationProperties', 'SetDestructableAnimation',
                  'QueueDestructableAnimation', 'SetDoodadAnimation', 'AddSpecialEffect', 'AddSpellEffect',
                  'BlzSetSpecialEffect', 'BlzPlaySpecialEffect', 'Issue', 'ExecuteFunc', 'Preload', 'CreateSound',
                  'CreateMIDISound', 'SetSoundParamsFromLabel', 'PlayMusic', 'PlayThematicMusic', 'SetMapMusic',
                  'TriggerRegisterPlayerChatEvent', 'GetLocalizedString', 'GetLocalizedHotkey', 'OrderId', 'S2I',
                  'S2R', 'BlzLoadTOCFile', 'DzLoadToc', 'BlzFrameSetTexture', 'DzFrameSetTexture', 'BlzFrameSetModel',
                  'DzFrameSetModel', 'BlzFrameSetFont', 'DzFrameSetFont', 'SetSkyModel', 'SetCineFilterTexture',
                  'AddLightning', 'DzSetUnitModel', 'DzSetUnitTexture', 'DzSync', 'BlzSendSyncData',
                  'BlzTriggerRegisterPlayerSyncEvent', 'BlzSetAbilityIcon', 'BlzSetItemIconPath')
CJK_LANGUAGES = ('zh', 'ja', 'ko', 'cn', 'jp', 'kr', 'chinese', 'japanese', 'korean')
RX_COLOR = object_names.RX_COLOR
RX_MOLDE_CHAVE = re.compile(r'(%d|%s)')
RX_TRIGSTR = re.compile(r'\s*TRIGSTR_(\d+)\s*$')
RX_WESTRING = re.compile(r'\s*WESTRING_\w+\s*$')
RX_FILE = re.compile(r'\.(?:mdl|mdx|blp|tga|dds|png|jpg|wav|mp3|flac|ogg|txt|slk|fdf|toc|j|lua|ai|pld|w3[a-z])$',
                     re.I)
RX_FORMAT = re.compile(r'%(?:\d+\$)?[sd]')
RX_ANGLE = re.compile(r'<[^<>\r\n]*>')
RX_DATA_REF = re.compile(r'<[A-Za-z0-9]{4},[A-Za-z0-9]+(?:,%)?>$')
ANGLE_SOURCES = ('object', 'profile', 'wts')


def false_references(original, translation):
    return [t for t in RX_ANGLE.findall(translation) if not RX_DATA_REF.match(t) and t not in original]


RX_COMPILER_DEBUG = re.compile(r'(?:when (?:calling|writing array) \S+ in \S+, line \d+|via function reference \S+, '
                               r'line \d+|\S+, line \d+|Called \S+ on invalid object\.|'
                               r'Nullpointer exception when calling \S+|Out of memory: Could not create \S+|'
                               r'Could not initialize package \S+\.|Double free: object of type \S+)$')
RX_KEY = re.compile(r'^([A-Za-z0-9_]+)=(.*)$')
RX_SECTION = re.compile(r'^\[(.+)\]\s*$')
HELP = (
    'Fill "translation" for each entry you translate; leave it empty to keep the original text.',
    'Keep every color code (|cAARRGGBB ... |r) and line break code (|n) in the same order, every number, %s and %d.',
    'When the original gives each character its own color, keep the codes between whole words, with the space before '
    'the code: "Fire |cffff8000Rain |cffffff00Bow", not "Fire|cffff8000Rain|cffffff00Bow".',
    'Script entries are JASS strings: keep \\" and \\\\ as they are and write no real line break.',
    'Lua entries are the text itself: write quotes and backslashes as they should read.',
    'Profile entries with commas are lists of levels: keep the same number of commas.',
    'Chat commands stay as they are, also when a tooltip quotes them.',
    'An entry with a "note" about the script comparing it: give every entry with that text the same translation.',
    'For a Chinese, Japanese or Korean translation, set "language" (zh, ja or ko).',
    'Image entries are the text drawn in an image (read by OCR): the translation is drawn in its place; for a text '
    'in several lines, the words are spread over them.')
def _head(fmt, sep=' ('):
    return fmt.split(sep)[0]


LEVELS_COMMAS = 'niveis: %d virgulas, esperado %d'
LEVELS_QUOTES = 'niveis: %d aspas, esperado %d'
LEVELS = _head(LEVELS_COMMAS, ':') + ':'
JASS_LITERAL_MAX = 1023
NUMBERS = _head('numbers differ (%s -> %s)')
TOO_LONG = _head('muito longo (%d chars vs %d)')
REASONS = (('empty', 'empty translation'), ('CJK restante', 'Chinese, Japanese or Korean text left'),
           ('mencao a IA/traducao', 'mentions AI or translation'),
           ('raw line break', 'a real line break (use |n)'),
           (_head('different color codes (%s -> %s)'), 'color codes changed'),
           ('double quotes in a txt value', 'double quotes in a data value'),
           ('different quote escaping', 'escaped quotes changed'),
           ('unescaped quotes in a JASS literal', 'a double quote without a backslash in a script text'),
           ('barra invertida solta', 'a lone backslash in a script text'),
           (TOO_LONG, 'much longer than the original'), (NUMBERS, 'numbers changed'),
           (LEVELS, 'level commas changed'), ('not a string', 'not a string'),
           ('key:value record', 'a key:value record changed (keep its keys and its `:`, no `,` or `:` inside a '
                                'value)'))


KEEPABLE = ('numbers changed', 'much longer than the original', 'Chinese, Japanese or Korean text left',
            'Russian text left', 'Vietnamese text left', 'Korean text left', 'Japanese text left')


def tr_validate_fala_de_ia(texto):
    from doctor.translation import tr_validate
    return any(x in texto for x in tr_validate.SOURCE_SPEAKS) or bool(tr_validate.RX_SOURCE_SPEAKS.search(texto))

TRANSLATION_CREDIT = 'Translated by devotranslate - devoltz.party'


def is_map_description(e):
    return e.get('id') == 'w3i:description' or 'w3i map description' in (e.get('context') or '')


def without_credit(text):
    t = text.rstrip()
    if not t.endswith(TRANSLATION_CREDIT):
        return text
    t = t[:-len(TRANSLATION_CREDIT)]
    for sep in (' | ', '\r\n\r\n', '\n\n'):
        if t.endswith(sep):
            return t[:-len(sep)]
    return t.rstrip()


def _nothing(*_a, **_k):
    pass


def _read(a, name):
    return unprotect._read(a, name)


def _decode(b):
    return b.decode('utf-8', 'surrogateescape')


def _encode(s):
    return s.encode('utf-8', 'surrogateescape')


_RX_BAD_UTF8 = re.compile(r'[\udc80-\udcff]')


def _bad_utf8(s):
    return _RX_BAD_UTF8.search(s) is not None


def is_text(s):
    v = s.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        v = v[1:-1]
    return any(map(str.isalpha, RX_COLOR.sub('', v))) and not RX_TRIGSTR.match(v) and not RX_WESTRING.match(v)


def path_like(s, script=False):
    v = s.strip()
    if not v:
        return False
    if ' ' in v:
        return ('\\' in v or '/' in v) and bool(RX_FILE.search(v))
    return ('\\\\' in v if script else '\\' in v) or bool(RX_FILE.search(v))


def _cjk(s):
    return bool(tr_extract.CJK.search(s))


ORIGENS_EXTRA = ()


def _de_origem(s):
    if _cjk(s):
        return True
    if not ORIGENS_EXTRA:
        return False
    from doctor.translation import writing_systems
    return writing_systems.lang(s) in ORIGENS_EXTRA


def _short(s, n=160):
    s = ' '.join(s.split())
    return s if len(s) <= n else s[:n - 3] + '...'


def separators(text, lines):
    seps, pos = [], 0
    for line in lines[:-1]:
        pos += len(line)
        sep = '\r\n' if text.startswith('\r\n', pos) else text[pos:pos + 1]
        if sep not in ('\r\n', '\r', '\n'):
            raise ValueError('lines do not split the text at line breaks')
        seps.append(sep)
        pos += len(sep)
    if ''.join(line + s for line, s in zip(lines, seps + [''])) != text:
        raise ValueError('lines do not rebuild the text')
    return seps


def join_lines(lines, seps):
    return ''.join(line + s for line, s in zip(lines, list(seps) + ['']))


def _dedupe(entries):
    seen = collections.Counter()
    for e in entries:
        seen[e['id']] += 1
        if seen[e['id']] > 1:
            e['id'] = '%s#%d' % (e['id'], seen[e['id']])


class MapText(object):
    def __init__(self):
        self.entries = []
        self.files = {}
        self.skipped = collections.Counter()
        self.script = 'none'
        self.script_file = None
        self.map_name = ''
        self.refs = collections.defaultdict(list)
        self.compared_trigstr = set()
        self.name_trigstr = set()
        self.name_objects = collections.defaultdict(set)
        self.layer_texts = collections.Counter()
        self.archive = None
        self.w3i_format = None
        self.longest_object_text = 0
        self.flow = None
        self.search_keys = set()
        self.search_patterns = set()
        self.search_reqs = []
        self.search_tokens = set()
        self.script_note = None
        self.script_info = []
        self.ttp2 = {}

    def add(self, **kw):
        self.entries.append(kw)
        return kw


def _ref(mt, value, who, name=False, obj=None):
    m = RX_TRIGSTR.match(value)
    if m:
        mt.refs[int(m.group(1))].append(who)
        if name:
            mt.name_trigstr.add(int(m.group(1)))
        if obj:
            mt.name_objects[int(m.group(1))].add(obj)
    return bool(m)


OBJECT_TEXT_LIMIT = 1023


NAME_LOCK_FILE, NAME_LOCK_MARK = 'last_tiara.ai', b'WWMWWMWWM'


def _name_locked(read):
    try:
        b = read(NAME_LOCK_FILE)
    except Exception:
        return False
    return bool(b) and NAME_LOCK_MARK in b


def _collect_w3i(mt, read):
    b = read('war3map.w3i')
    if not b:
        return
    try:
        mt.w3i_format = struct.unpack('<i', b[:4])[0]
    except struct.error:
        pass
    try:
        m = w3i.parse(b)
        same = w3i.write(m) == b
    except Exception:
        mt.skipped['w3i: unreadable'] += 1
        return
    mt.files['war3map.w3i'] = b
    rows = [(field, label, ('field', field), m.get(field)) for field, label in W3I_FIELDS]
    rows += [('player:%d' % i, 'player %d name' % (p['number'] + 1), ('player', i), p.get('name'))
             for i, p in enumerate(m.get('players') or [])]
    rows += [('force:%d' % i, 'force %d name' % (i + 1), ('force', i), f.get('name'))
             for i, f in enumerate(m.get('forces') or [])]
    mt.map_name = _decode(m.get('name') or b'')
    locked = _name_locked(read)
    for key, label, where, value in rows:
        if value is None:
            continue
        if key == 'name' and locked:
            mt.skipped['w3i: map name checked by the map\'s ModelEncrypt plugin'] += 1
            continue
        s = _decode(value)
        if _ref(mt, s, 'w3i ' + label) or not is_text(s):
            continue
        if not same:
            mt.skipped['w3i: not rewritable byte for byte'] += 1
            continue
        mt.add(id='w3i:' + key, source='w3i', file='war3map.w3i', context=label, text=s, _kind='meta', _where=where)


def _collect_wts(mt, read):
    b = read('war3map.wts')
    if not b:
        return {}
    mt.files['war3map.wts'] = b
    t = _decode(b)
    texts = {}
    for mo in tr_extract.wts_entries(t):
        texts.setdefault(int(mo.group(1)), mo.group(2))
    found = []
    tr_extract.extract_wts_text(t, found, collections.Counter(), tem_text=is_text)
    seen = set()
    for e in found:
        n = int(e['key'].split()[1])
        if n in seen:
            mt.skipped['wts: repeated string number'] += 1
            continue
        seen.add(n)
        if path_like(e['text']):
            mt.skipped['wts: a file path'] += 1
            continue
        mt.add(id='wts:%d' % n, source='wts', file='war3map.wts', context='', text=e['text'], _kind='tip', _where=n)
    return texts


def _collect_objects(mt, read):
    try:
        names = object_names.names(read, game=False)
    except Exception:
        names = {}
    for prefix in ('war3map.', 'war3mapSkin.'):
        for ext in sorted(TEXT_FIELDS):
            name = prefix + ext
            b = read(name)
            if not b:
                continue
            levels = name.lower() in objbin.WITH_LEVELS
            try:
                _version, tables, _end = objbin.read_data(b, levels)
            except Exception:
                mt.skipped['object data: %s unreadable' % name] += 1
                continue
            mt.files[name] = b
            for ti, table in enumerate(tables):
                for oi, (old, new, mods) in enumerate(table):
                    ident = new if ti == 1 else old
                    for mi, (mid, vt, lvl, _dptr, val) in enumerate(mods):
                        if vt != 3:
                            continue
                        mt.longest_object_text = max(mt.longest_object_text, len(val))
                        s = _decode(val)
                        label = TEXT_FIELDS[ext].get(mid)
                        what = '%s %s %s' % (OBJECT_KIND[ext], ident, label or mid)
                        named = ident if mid in OBJECT_NAME_FIELDS else None
                        if _ref(mt, s, what, mid in NAME_FIELDS, named) or not label or not is_text(s):
                            continue
                        title = names.get(ident)
                        mt.add(id='obj:%s:%s:%s%s' % (name, ident, mid, ':%d' % lvl if lvl else ''), source='object',
                               file=name, context='%s %s%s, %s%s' % (
                                   OBJECT_KIND[ext], ident, ' (%s)' % title if title and mid not in NAME_FIELDS else '',
                                   label, ' level %d' % lvl if lvl else ''),
                               text=s, _kind='name' if mid in NAME_FIELDS else 'tip', _where=(ti, oi, mi),
                               _levels=levels)


def _object_limits(mt):
    if mt.w3i_format is None or mt.w3i_format > 25 or mt.longest_object_text > OBJECT_TEXT_LIMIT:
        return
    for e in mt.entries:
        if e['source'] == 'object':
            e['_limit'] = OBJECT_TEXT_LIMIT


def fit_object_text(e, translation):
    limit = e.get('_limit')
    if not limit or not isinstance(translation, str) or len(_encode(translation)) <= limit:
        return translation
    cuts = [m.start() for m in re.finditer(r'\|n|\|N|\r?\n', translation)]
    for c in reversed(cuts):
        part = translation[:c].rstrip()
        if not part or len(_encode(part)) > limit:
            continue
        if sorted(RX_FORMAT.findall(part)) != sorted(RX_FORMAT.findall(e['text'])):
            return None
        opened = len(re.findall(r'\|[cC][0-9a-fA-F]{8}', part))
        closed = len(re.findall(r'\|[rR]', part))
        if opened > closed:
            part += '|r' * (opened - closed)
            if len(_encode(part)) > limit:
                continue
        return part
    return None


def _sections(lines):
    out, current = [], ''
    for line in lines:
        m = RX_SECTION.match(line)
        if m:
            current = m.group(1)
        out.append(current)
    return out


def _collect_profiles(mt, read, names):
    files = slk_patch.table_files(names, read)
    for name in sorted(files, key=lambda n: n.lower()):
        if not name.lower().endswith('.txt'):
            continue
        text = _decode(files[name])
        found = []
        tr_extract.extract_txt_text(name, text, found, collections.Counter(), collections.Counter(), is_text, set())
        lines = tr_extract.misc_parts(text)[0]
        sections = _sections(lines)
        for ln, line in enumerate(lines):
            m = RX_KEY.match(line)
            if m:
                _ref(mt, m.group(2).strip('"'), '%s [%s] %s' % (name, sections[ln], m.group(1)),
                     m.group(1).lower() in ('name', 'propernames'),
                     sections[ln] if m.group(1).lower() == 'name' else None)
        if found:
            mt.files[name] = files[name]
        for e in found:
            mt.add(id='txt:%s:%s:%s' % (name, e['obj'], e['key']), source='profile', file=name,
                   context='%s [%s] %s' % (name, e['obj'], e['key']), text=e['text'], _kind=e['kind'],
                   _where=e['line'], _key=e['key'], _tx={'quoted': e['quoted'], 'comma': e['comma']})
    for name in MISC_FILES:
        b = read(name)
        if not b:
            continue
        text = _decode(b)
        found = []
        tr_extract.extract_misc_text(name, text, found, collections.Counter(), tem_text=is_text)
        lines = tr_extract.misc_parts(text)[0]
        sections = _sections(lines)
        for ln, line in enumerate(lines):
            m = RX_KEY.match(line)
            if m:
                _ref(mt, m.group(2), '%s [%s] %s' % (name, sections[ln], m.group(1)))
        kept = [e for e in found if sections[e['line']].lower() == 'framedef' or
                (_de_origem(e['text']) and not path_like(e['text']))]
        if kept:
            mt.files[name] = b
        for e in kept:
            mt.add(id='txt:%s:%s:%s' % (name, sections[e['line']], e['key']), source='profile', file=name,
                   context='%s [%s] %s' % (name, sections[e['line']], e['key']), text=e['text'], _kind='tip',
                   _where=e['line'], _key=e['key'], _misc=True)


RX_FDF_TEXT = re.compile(r'^(\s*Text\s+")((?:[^"\\\r\n]|\\.)*)("\s*,?\s*(?://.*)?)$')
RX_TOC_LITERAL = re.compile(r'"([^"\r\n]{1,200}?\.toc)"', re.I)
RX_FDF_INCLUDE = re.compile(r'^\s*IncludeFile\s+"([^"]+\.fdf)"', re.I | re.M)


LISTFILE_COVER = 0.9


def map_names(a):
    listed = unprotect.listfile_names(a)
    if listed:
        try:
            cover = unprotect._listfile_status(a)
            whole = cover['named'] >= LISTFILE_COVER * cover['file_set']
        except Exception:
            whole = True
        if whole:
            return listed
    path = getattr(a, 'path', None)
    if not path or not os.path.isfile(path):
        return listed
    found = _listed_names(path)
    have = set(found)
    return found + [n for n in listed if n not in have]


def _listed_names(path):
    st = os.stat(path)
    key = hashlib.sha1(('%s|%d|%d|%d' % (os.path.abspath(path).lower(), st.st_size, st.st_mtime_ns,
                                         st.st_ctime_ns)).encode())
    from doctor.data import memo
    folder = os.environ.get('DOCTOR_CACHE') or memo.default_folder()
    cache = os.path.join(folder, 'names_%s.json' % key.hexdigest())
    try:
        with open(cache, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    from doctor.viewers import map_files
    listing = map_files.list_files(path)
    names = [x['name'] for x in listing.get('files') or []]
    if not names or listing.get('error'):
        return names
    try:
        os.makedirs(folder, exist_ok=True)
        with open(cache, 'w', encoding='utf-8') as f:
            f.write(json.dumps(names, ensure_ascii=False))
    except OSError:
        pass
    return names


def _fdf_names(a, read, mt):
    names = [n for n in map_names(a) if n.lower().endswith(('.fdf', '.toc'))]
    for sname in ('war3map.j', 'scripts\\war3map.j', 'war3map.lua'):
        b = mt.files.get(sname) or read(sname)
        if b:
            names += [m.group(1).replace('\\\\', '\\') for m in RX_TOC_LITERAL.finditer(_decode(b))]
    seen, fdfs, todo = set(), [], list(names)
    while todo:
        n = todo.pop(0)
        if n.lower() in seen:
            continue
        seen.add(n.lower())
        b = read(n)
        if not b:
            continue
        t = _decode(b)
        if n.lower().endswith('.toc'):
            todo += [line.strip() for line in t.splitlines() if line.strip().lower().endswith('.fdf')]
        else:
            fdfs.append((n, b))
            todo += RX_FDF_INCLUDE.findall(t)
    return fdfs


def _collect_fdf(mt, a, read):
    for name, b in _fdf_names(a, read, mt):
        text = _decode(b)
        lines = tr_extract.line_break(text)[0]
        found = False
        for ln, line in enumerate(lines):
            m = RX_FDF_TEXT.match(line)
            if not m or not is_text(m.group(2)) or path_like(m.group(2)):
                continue
            found = True
            mt.add(id='fdf:%s:%d' % (name, ln + 1), source='fdf', file=name, context='%s line %d (Text of a frame)'
                   % (name, ln + 1), text=m.group(2), _kind='tip', _where=ln)
        if found:
            mt.files[name] = b


def _script_candidate(lit):
    return is_text(lit) and not path_like(lit, script=True)


RX_LAYER_MARK = re.compile(r'(?:^|(?<=[\r\n]))//@@CAMADA_INLINE_([A-Z]+)_(INI|FIM)(?=[ \t]*(?:[\r\n]|$))')


LAYER_MARK = '//@@CAMADA_INLINE_'


def layer_spans(text):
    spans, inside = [], None
    at = text.find(LAYER_MARK)
    while at >= 0:
        m, at = RX_LAYER_MARK.match(text, at), text.find(LAYER_MARK, at + 1)
        if m is None:
            continue
        if m.group(2) == 'INI' and inside is None:
            inside = (m.group(1), m.start())
        elif m.group(2) == 'ENDINGS' and inside and inside[0] == m.group(1):
            spans.append((inside[1], m.end()))
            inside = None
    if inside:
        spans.append((inside[1], len(text)))
    return spans


def layer_lines(lines, seps, spans):
    starts, ends, pos = [], [], 0
    for line, sep in zip(lines, list(seps) + ['']):
        starts.append(pos)
        ends.append(pos + len(line))
        pos += len(line) + len(sep)
    out = [False] * len(starts)
    for s, e in spans:
        first = min(bisect.bisect_right(ends, s), bisect.bisect_left(starts, s))
        last = bisect.bisect_left(starts, e)
        if last > first:
            out[first:last] = [True] * (last - first)
    return out


def script_view(text):
    lines = tr_extract.line_break(text, jass=True, multiline=True)[0]
    spans = layer_spans(text)
    if not spans:
        return lines, None, [False] * len(lines), list(lines), text
    seps = separators(text, lines)
    layer = layer_lines(lines, seps, spans)
    view = ['' if x else line for line, x in zip(lines, layer)]
    view_text = join_lines(view, seps)
    if len(tr_extract.line_break(view_text, jass=True, multiline=True)[0]) != len(lines):
        raise RuntimeError('the script without its port layer does not split into the same lines')
    return lines, seps, layer, view, view_text


def _layer_literals(lines, layer):
    out = collections.Counter()
    for line, x in zip(lines, layer):
        if x:
            for _pos, lit in tr_extract.ki.literals(line):
                out[lit] += 1
    return out


def _functions_by_line(lines):
    out, current = [], None
    for line in lines:
        if 'function' not in line:
            out.append(current)
            continue
        m = tr_extract.RX_FUNCTION.match(line)
        if m:
            current = m.group(1)
        out.append(current)
        if tr_extract.RX_END_FUNCTION.match(line):
            current = None
    return out


SCRIPT_NOTE_LUA_ROUTE = ('The map was ported by the Lua route of Port to Reforged: the texts of its converted script '
                         '(quests, dialogs, menus) are not exported, only those of its Lua modules. Translate the '
                         'original map instead (export its texts, then Fix map with the translated file) and port the '
                         'translated map: the port keeps the translation.')
SCRIPT_NOTE_LUA = 'The map script is Lua that does not read as Lua 5.3: its texts are not exported.'


def script_language(a, read):
    name = next((n for n in SCRIPTS if read(n) is not None), None)
    j = read(name) if name else None
    lua = read('war3map.lua')
    lang = unprotect.language_from_w3i(read('war3map.w3i'))
    if lua is not None and (lang == 1 or j is None):
        return 'lua', 'war3map.lua', lua
    if j is None:
        return 'none', None, None
    if unprotect.script_j2b(a, j):
        return 'j2b', name, j
    if len(j) < 450 and (a.find('kkmap.jc') or a.find('kkmap.jc1')):
        return 'kkwe', name, j
    return 'jass', name, j


RX_GRT_VECTOR = re.compile(rb'"\+\w+\[[^\]\r\n]{1,80}\]\+"')
RX_GRT_VECTOR_SET = re.compile(rb'\bset\s+\w+\s*\[[^\]\r\n]*[-+*][^\r\n]{0,400}?\]\s*=\s*"(?:[^"\\]|\\.)"')


def _grt_fold(mt, b):
    if b'LoadStr' not in b and not RX_GRT_VECTOR.search(b) and not RX_GRT_VECTOR_SET.search(b):
        return b
    try:
        from doctor.translation import grt_text
        new, info = grt_text.dobra(_decode(b))
    except Exception:
        return b
    vectors = sum(u for _n, u in (info.get('vectors') or {}).values())
    if not info['folded'] and not vectors:
        return b
    mt.script_info.append('The script text was split into letters by a protector (GRT): %d pieces were put back '
                          'and %d literals joined to export it; a translated copy carries the joined script.'
                          % (info['folded'] + vectors, info['joined']))
    return _encode(new)


def _ttp2_found(mt, col, names, plain):
    opened = (col or {}).get('ttp2') or {}
    if not opened:
        return
    found = col['lua_modules']
    for name in names:
        bi = found[name].get('block_entry')
        if bi in opened:
            plain[name] = found[name]['data_bytes']
            mt.ttp2[name] = opened[bi]
    if mt.ttp2:
        mt.script_info.append('%d Lua modules are encrypted (TTP2): they were decrypted with the key of the map\'s own '
                              'loader to export their texts; a translated copy encrypts them again.' % len(mt.ttp2))


def _collect_script(mt, a, read):
    mt.script, name, b = script_language(a, read)
    if mt.script != 'jass':
        if mt.script != 'none':
            mt.skipped['script: %s, literals not exported' % mt.script] += 1
        if mt.script == 'lua' and b'__ydwe' in b:
            mt.script_note = SCRIPT_NOTE_LUA_ROUTE
        return None, []
    mt.script_file = name
    b = _grt_fold(mt, b)
    mt.files[name] = b
    full, _seps, layer, lines, src = script_view(_decode(b))
    if any(layer):
        mt.layer_texts = _layer_literals(full, layer)
        n = sum(1 for lit in mt.layer_texts if _script_candidate(lit))
        if n:
            mt.skipped['script: the port layer of Port to Reforged (the Doctor\'s own code)'] += n
    found = []
    tr_extract.extract_script_text(src, found, collections.Counter(), (), _script_candidate, True)
    functions = _functions_by_line(lines)
    screen = dict((e['text'], e) for e in found if e['kind'] == 'script')
    cats = collections.defaultdict(collections.Counter)
    mt.flow = tr_apply.ScriptFlow(full, layer if any(layer) else None)
    try:
        mt.search_keys, mt.search_patterns = tr_apply.chaves_buscadas(full, mt.flow)
    except Exception:
        mt.search_keys, mt.search_patterns = set(), set()
    mt.search_reqs, mt.search_tokens = _search_reqs(mt.search_keys, mt.search_patterns)
    for ln, lit, cat in tr_screen_cjk.occurrences(lines, lambda x: x in screen or RX_TRIGSTR.match(x), protected=(),
                                                  script_flow=mt.flow):
        m = RX_TRIGSTR.match(lit)
        if m:
            n = int(m.group(1))
            mt.refs[n].append('script function %s' % functions[ln] if functions[ln] else 'script globals')
            if cat.split(':', 1)[0] in ('caution', 'hash_key'):
                mt.compared_trigstr.add(n)
            continue
        cats[lit][cat] += 1
    for e in found:
        lit = e['text']
        forced = bool(_de_origem(lit)) and (lit in mt.search_tokens or
                                            any(p in lit for p, _t, _s in mt.search_reqs))
        if e['kind'] != 'script' and not forced:
            mt.skipped['script: compared or key text' if e['kind'] == 'command' else 'script: data read by position'] \
                += 1
            continue
        c = cats[lit]
        groups = collections.Counter()
        for cat, n in c.items():
            groups[cat.split(':', 1)[0]] += n
        calls = [cat.split(':', 1)[1] for cat in c if cat.startswith('screen:')]
        if 'localizada' in e['uses']:
            reason = 'a game string key'
        elif groups['caution'] and not groups['datum'] and all(
                cat.startswith('caution:flow ') for cat in c if cat.startswith('caution')):
            reason = 'compared or used as a key through a function or variable of the map'
        elif groups['caution'] or groups['datum']:
            reason = 'compared by the script'
        elif not groups['screen']:
            reason = 'used as a key only'
        elif all(f.startswith(NOT_TEXT_CALLS) for f in calls):
            reason = 'not screen text'
        elif not _de_origem(lit) and RX_COMPILER_DEBUG.match(lit):
            reason = 'a compiler debug message'
        elif not _de_origem(lit) and not ('exibicao' in e['uses'] or any(f.startswith(DISPLAY_CALLS) for f in calls) or
                                    ' ' in RX_COLOR.sub('', lit).strip() or RX_COLOR.search(lit)):
            reason = 'not screen text'
        else:
            reason = None
        if reason and forced:
            reason = None
        if reason:
            mt.skipped['script: ' + reason] += 1
            continue
        ln = e['lines'][0]
        where = 'function %s' % functions[ln] if functions[ln] else 'globals'
        entry = mt.add(id='script:' + hashlib.sha1(_encode(lit)).hexdigest()[:12], source='script', file=name,
                       context='%s: %s' % (where, _short(e['contexts'][0])), text=lit, _kind='script', _where=None,
                       _screen=e['count'] if forced else groups['screen'])
        if forced:
            entry['_group'] = 'script'
            entry['note'] = ('The script searches for this text inside other texts: every copy of it in the script '
                             'gets this translation, and the texts that carry it keep it before "+" or "-".')
        elif groups['hash_key']:
            entry['note'] = 'Also used as a key by the script: those %d copies stay as they are.' % groups['hash_key']
    return src, found


def _lua_sources(mt, a, read):
    out, context, plain = [], [], {}
    if mt.script == 'lua':
        b = read('war3map.lua')
        names = ['war3map.lua'] if b is not None else []
    elif mt.script == 'jass' and mt.script_file:
        from doctor.script import ydwe_lua
        if not ydwe_lua.detect(_decode(mt.files[mt.script_file]), read):
            return out, context
        from doctor.port import ydwe_modules
        try:
            col = ydwe_modules.collect(a, (), None, True)
            found = col['lua_modules']
        except Exception:
            col, found = {}, {}
        names = sorted(n for n, m in found.items() if m.get('forma') == 'body_text' and n.lower() != 'war3map.lua')
        mt.lua_segments = set(p for n in found for p in re.split(r'[\\/]', re.sub(r'(?i)\.lua$', '', n)) if p)
        _ttp2_found(mt, col, names, plain)
    else:
        return out, context
    for name in names:
        b = plain[name] if name in plain else read(name)
        if b is None or b.startswith(b'\x1bLua'):
            continue
        text = _decode(b)
        try:
            srcs = tr_lua.sources(name, text)
            for s in srcs:
                s.lexed()
        except (lua_ast.LuaSyntaxError, RecursionError, ValueError):
            mt.skipped['lua: %s does not read as Lua' % name] += 1
            if name == 'war3map.lua':
                mt.script_note = SCRIPT_NOTE_LUA
            continue
        mt.files[name] = b
        out += srcs
        if srcs and srcs[0].module is not None:
            whole = tr_lua.Source(name, text)
            try:
                whole.lexed()
                context.append(whole)
            except (lua_ast.LuaSyntaxError, RecursionError):
                pass
    return out, context


def _collect_lua(mt, a, read, script_entries):
    srcs, context = _lua_sources(mt, a, read)
    if not srcs:
        return
    segments = getattr(mt, 'lua_segments', None) or set()
    flow = tr_lua.flow_of(srcs + context)
    jass_out = set(e['text'] for e in script_entries if e['kind'] != 'script')
    cats = collections.defaultdict(collections.Counter)
    calls = collections.defaultdict(set)
    where = collections.OrderedDict()
    for s in context:
        for _i, _start, _end, value, cat in tr_lua.occurrences(s, flow):
            if cat.partition(':')[0] != 'screen':
                cats[value][cat.partition(':')[0]] += 1
    for s in srcs:
        newlines = [m.start() for m in re.finditer('\n', s.text)]
        for _i, start, stop, value, cat in tr_lua.occurrences(s, flow):
            group, _, detail = cat.partition(':')
            cats[value][group] += 1
            if group == 'screen':
                calls[value].add(detail)
            key = (s.file, s.module, value)
            if key not in where:
                ln = bisect.bisect_left(newlines, start)
                lo = max(newlines[ln - 1] + 1 if ln else 0, start - 120)
                hi = min(newlines[ln] if ln < len(newlines) else len(s.text), stop + 120)
                where[key] = [s, ln + 1, s.text[lo:hi].strip(), 0]
            where[key][3] += 1
    reasons = {}
    for value, c in cats.items():
        if not is_text(value) or path_like(value):
            reason = None if not is_text(value) else 'a file path'
        elif c['hash_key'] or c['caution']:
            reason = 'compared or used as a key'
        elif value in segments:
            reason = 'a piece of a module path'
        elif not c['screen']:
            reason = 'not screen text'
        elif value in jass_out:
            reason = 'compared or used as a key by the JASS script'
        elif tr_lua.module_like(value):
            reason = 'a module name'
        elif tr_lua.pattern_like(value):
            reason = 'a Lua pattern'
        elif all(f.startswith(NOT_TEXT_CALLS) or tr_lua._last(f).startswith(NOT_TEXT_CALLS) for f in calls[value]):
            reason = 'not screen text'
        elif not _de_origem(value) and not (any(tr_lua._last(f).startswith(DISPLAY_CALLS) for f in calls[value]) or
                                      ' ' in RX_COLOR.sub('', value).strip() or RX_COLOR.search(value)):
            reason = 'not screen text'
        else:
            reason = False
        reasons[value] = reason
    fora = [v for v, r in reasons.items() if r is not False]
    for value, reason in list(reasons.items()):
        if reason is not False or ' ' in value or not RX_MOLDE_CHAVE.search(value) or RX_COLOR.search(value):
            continue
        partes = RX_MOLDE_CHAVE.split(value)
        if not partes[0] or len(partes) > 7:
            continue
        rx = re.compile('^' + ''.join(re.escape(p) if i % 2 == 0 else (r'-?\d+' if p == '%d' else '.+?')
                                      for i, p in enumerate(partes)) + '$')
        if any(rx.match(v) for v in fora if v != value):
            reasons[value] = 'the template of a key'
    for (file, module, value), (s, line, code, n) in where.items():
        reason = reasons[value]
        if reason is None:
            continue
        if reason:
            mt.skipped['lua: ' + reason] += 1
            continue
        place = module or file
        mt.add(id='lua:%s:%s' % (place, hashlib.sha1(_encode(value)).hexdigest()[:12]), source='lua', file=file,
               context='%s line %d: %s' % (place, line, _short(code)), text=value, _kind='lua', _where=None,
               _module=module, _count=n)


def _lua_links(mt):
    lua = collections.defaultdict(list)
    other = collections.defaultdict(set)
    for e in mt.entries:
        if e['source'] == 'lua':
            lua[e['text']].append(e)
        else:
            other[e['text']].add(e['file'])
    for text, members in lua.items():
        if len(members) > 1 and not any(m.get('_group') for m in members):
            for m in members:
                m['_group'] = 'lua'
                m['note'] = 'The same text is in %d Lua files of the map: give every entry with it the same ' \
                            'translation.' % len(members)
        elif other.get(text) and not members[0].get('note'):
            for m in members:
                m['note'] = 'The same text is also in %s: give it the same translation there.' % \
                            sorted(other[text])[0]


def _search_reqs(keys, patterns):
    keys = {x for x in (keys or ()) if x and _de_origem(x)}
    pats = {x for x in (patterns or ()) if x and _de_origem(x)}
    reqs, have = [], set()
    for p in sorted(pats):
        hit = False
        for sign in '+-':
            if p.endswith(sign) and p[:-1] in keys:
                reqs.append((p, p[:-1], sign))
                have.add(p[:-1])
                hit = True
        if not hit:
            reqs.append((p, p, ''))
            have.add(p)
    for k in sorted(keys - have):
        reqs.append((k, k, ''))
    return reqs, set(t for _p, t, _s in reqs)


def _search_rules(mt):
    tokens = getattr(mt, 'search_tokens', None)
    if not tokens:
        return
    pats = [p for p, _t, _s in (getattr(mt, 'search_reqs', None) or ()) if p]
    for e in mt.entries:
        t = e['text']
        if t in tokens:
            e['_group'] = 'script'
            e.setdefault('note', 'The script searches for this text inside other texts: give every entry with it the '
                                 'same translation, and keep it before "+" or "-" in the texts that carry it.')
        elif any(p in t for p in pats) and not e.get('_group'):
            e['_group'] = 'search'


def _search_errors(mt, e, tr, token_tr):
    reqs = getattr(mt, 'search_reqs', None) or ()
    if not reqs or e['text'] in (getattr(mt, 'search_tokens', None) or ()):
        return []
    errs, seen = [], set()
    for pat, tok, sign in reqs:
        if pat not in e['text'] or (tok, sign) in seen:
            continue
        seen.add((tok, sign))
        nome = token_tr.get(tok)
        need = (nome or tok) + sign
        if need not in tr:
            if nome:
                errs.append('the script searches this text for "%s": keep "%s" (the translated name of "%s" is "%s", '
                            'with no space before the sign)' % (pat, need, tok, nome))
            else:
                errs.append('the script searches this text for "%s": keep "%s" (translate the searched name "%s" in '
                            'the script too, or keep it in the original here)' % (pat, need, tok))
    return errs


def _comparison_rules(mt, src, script_entries, wts_texts):
    data = [e for e in mt.entries if e['source'] != 'script']
    linked, keyed = {}, set()
    if src is not None:
        fake = [{'id': e['id'], 'src': e['file'], 'kind': e['_kind'], 'text': e['text'], 'key': ''} for e in data]
        by = tr_compared.measure(src, list(script_entries) + fake, dict((e['id'], e['text']) for e in data))
        for lit, d in by.items():
            if d['rec'] == 'all_entries' and d['clusters'].get('hash_key'):
                keyed.add(lit)
            elif d['rec'] == 'all_entries':
                linked[lit] = 'script'
        window = sorted(lit for lit, d in by.items() if d['rec'] == 'window')
    else:
        window = []
    for n in mt.compared_trigstr:
        if n in wts_texts:
            linked.setdefault(wts_texts[n], 'wts')
    keep = []
    for e in mt.entries:
        is_name = e['_kind'] == 'name' or (e['source'] == 'wts' and e['_where'] in mt.name_trigstr)
        if is_name and window and any(w in e['text'] for w in window):
            mt.skipped['%s: a name the script reads by byte position' % e['source']] += 1
            continue
        if e['source'] != 'script' and e['text'] in keyed:
            mt.skipped['%s: compared and used as a key by the script' % e['source']] += 1
            continue
        if e['source'] != 'script' and e['text'] in linked and e['text'] in mt.layer_texts:
            mt.skipped['%s: compared by the script and kept by the port layer' % e['source']] += 1
            continue
        if e['source'] != 'script' and e['text'] in linked:
            e['_group'] = linked[e['text']]
            e['note'] = 'The script compares this text: give every entry with it the same translation.'
        keep.append(e)
    mt.entries = keep


def _wts_contexts(mt):
    for e in mt.entries:
        if e['source'] != 'wts':
            continue
        who = list(dict.fromkeys(mt.refs.get(e['_where'], ())))
        if not who:
            e['context'] = 'not used by the object data, the map info or the script'
        else:
            e['context'] = 'used by ' + '; '.join(who[:3]) + (' and %d more' % (len(who) - 3) if len(who) > 3 else '')


def _data_names(mt, src):
    if not src:
        return
    from doctor.translation import tr_data_names

    def obj(e):
        parts = e['id'].split(':')
        return parts[2] if len(parts) > 3 and e['source'] in ('object', 'profile') else None
    names = [(obj(e), e['text']) for e in mt.entries if e.get('_kind') == 'name' and obj(e)]
    text = src if isinstance(src, str) else _encode(src).decode('utf-8', 'surrogateescape')
    out = set(tr_data_names.measure(text, names)[0])
    if not out:
        return
    keep = []
    for e in mt.entries:
        held = e['source'] == 'wts' and mt.name_objects.get(e['_where'], set()) & out
        if e.get('_kind') == 'name' and obj(e) in out or held:
            mt.skipped['%s: a name the script reads as data' % e['source']] += 1
        else:
            keep.append(e)
    mt.entries = keep


BLOB_CHARS = 65536
BLOB_RUN = 4096
RX_BLOB_RUN = re.compile(r'[A-Za-z0-9+/=_\-]{%d}' % BLOB_RUN)


def blob_like(text):
    return len(text) > BLOB_CHARS and RX_BLOB_RUN.search(text) is not None


def collect(a, progress=None):
    p = progress or _nothing
    mt = MapText()
    mt.archive = a

    def read(name):
        return _read(a, name)
    p('map info')
    _collect_w3i(mt, read)
    p('strings')
    wts_texts = _collect_wts(mt, read)
    p('object data')
    _collect_objects(mt, read)
    p('profiles')
    _collect_profiles(mt, read, unprotect.listfile_names(a))
    p('script')
    src, script_entries = _collect_script(mt, a, read)
    _data_names(mt, src)
    p('frame definitions')
    _collect_fdf(mt, a, read)
    p('Lua')
    _collect_lua(mt, a, read, script_entries)
    _search_rules(mt)
    _comparison_rules(mt, src, script_entries, wts_texts)
    _lua_links(mt)
    _object_limits(mt)
    _wts_contexts(mt)
    m = RX_TRIGSTR.match(mt.map_name)
    if m:
        mt.map_name = wts_texts.get(int(m.group(1)), mt.map_name)
    mt.map_name = object_names.clean(_encode(mt.map_name).decode('utf-8', 'replace'))
    good = []
    for e in mt.entries:
        if _bad_utf8(e['text']) or _bad_utf8(e['id']):
            mt.skipped['%s: not valid UTF-8' % e['source']] += 1
        elif blob_like(e['text']):
            mt.skipped['%s: a code or data blob' % e['source']] += 1
        else:
            good.append(e)
    mt.entries = good
    _dedupe(mt.entries)
    return mt


def _open(path):
    with unprotect.quiet():
        return unprotect.mpqread.Archive(path)


collect_memo = None
MAP_TEXT_BYTES = 512 << 20


def map_text(path, progress=None):
    a = _open(path)
    k = None
    if collect_memo is not None:
        try:
            k = collect_memo(path)
        except Exception:
            k = None
    import pickle
    if k is not None:
        from doctor.data import memo
        data = memo.load('maptext', k)
        try:
            mt = pickle.loads(data) if isinstance(data, bytes) else None
        except Exception:
            mt = None
        if isinstance(mt, MapText):
            mt.archive = a
            return mt
    mt = collect(a, progress)
    if k is not None:
        mt.archive = None
        try:
            data = pickle.dumps(mt, protocol=pickle.HIGHEST_PROTOCOL)
            if len(data) <= MAP_TEXT_BYTES:
                memo.save('maptext', k, data)
        except Exception:
            pass
        finally:
            mt.archive = a
    return mt


def _error(e):
    return '%s: %s' % (type(e).__name__, e) if str(e) else type(e).__name__


SAME_FILE = 'the output is the input map itself: write a copy'


def output_is_input(path_in, path_out):
    if os.path.normcase(os.path.abspath(path_in)) == os.path.normcase(os.path.abspath(path_out)):
        return True
    try:
        return os.path.exists(path_out) and os.path.samefile(path_in, path_out)
    except OSError:
        return False


OBJECT_LABEL = {'w3u': 'Units', 'w3t': 'Items', 'w3a': 'Abilities', 'w3h': 'Buffs', 'w3q': 'Upgrades',
                'w3b': 'Destructables'}
GROUP_ORDER = {'w3i': 0, 'wts': 1, 'script': 2, 'lua': 3, 'object': 4, 'profile': 5, 'fdf': 6}


def group_label(key, source):
    low = key.lower()
    ext = low.rsplit('.', 1)[-1]
    if source == 'w3i':
        return 'Map info'
    if source == 'wts':
        return 'Trigger strings'
    if source == 'script':
        return 'Script'
    if source == 'lua':
        return 'Lua script'
    if source == 'fdf':
        return 'Frame definitions (FDF)'
    if source == 'object' and ext in OBJECT_LABEL:
        return OBJECT_LABEL[ext] + (' (skin)' if 'skin' in low else '')
    if os.path.basename(low.replace('\\', '/')) in ('war3mapskin.txt', 'war3mapmisc.txt'):
        return 'Interface texts'
    return 'Object profile'


def _groups_of(entries):
    out, order = collections.OrderedDict(), {}
    kinds = list(OBJECT_LABEL)
    for e in entries:
        g = out.get(e['file'])
        if g is None:
            g = out[e['file']] = {'key': e['file'], 'label': group_label(e['file'], e['source']), 'count': 0}
            ext = e['file'].lower().rsplit('.', 1)[-1]
            order[e['file']] = (GROUP_ORDER[e['source']], kinds.index(ext) if ext in kinds else len(kinds),
                                'skin' in e['file'].lower(), e['file'].lower())
        g['count'] += 1
    return sorted(out.values(), key=lambda g: order[g['key']])


def _only(entries, only):
    keep = set(only)
    picked = [e for e in entries if e['file'] in keep]
    linked = set(e['text'] for e in picked if e.get('_group'))
    ids = set(id(e) for e in picked)
    extra = set(id(e) for e in entries if id(e) not in ids and e.get('_group') and e['text'] in linked)
    return [e for e in entries if id(e) in ids or id(e) in extra], len(extra)


def groups(path, progress=None):
    p = progress or _nothing
    rep = {'state': None, 'error': None, 'groups': [], 'entries': 0, 'script_note': None}
    try:
        p('reading map')
        mt = map_text(path, p)
    except (Exception, SystemExit) as e:
        rep.update(state='failed', error='cannot read the map (%s)' % _error(e))
        return rep
    rep.update(groups=_groups_of(mt.entries), entries=len(mt.entries),
               state='done' if mt.entries else 'no_text', script_note=mt.script_note, script_info=mt.script_info)
    try:
        from doctor.translation import machine_translate
        rep['machine'] = machine_translate.info(machine_translate.detect_language(e['text'] for e in mt.entries))
    except Exception:
        rep['machine'] = None
    return rep


def public(e):
    out = collections.OrderedDict((k, e[k]) for k in ('id', 'source', 'file', 'context', 'text'))
    out['context'] = _encode(out['context']).decode('utf-8', 'replace')
    out['file'] = _encode(out['file']).decode('utf-8', 'replace')
    if e.get('note'):
        out['note'] = e['note']
    out['translation'] = ''
    return out


def add_images(mt, path, progress=None):
    from doctor.translation import image_translate
    from doctor.translation import machine_translate
    from doctor.viewers import map_files
    lang = machine_translate.detect_language(e['text'] for e in mt.entries)
    if lang not in image_translate.OCR_REC:
        return 0, lang, 'the texts are not in a language the text reader knows'
    names = map_names(mt.archive) or [f['name'] for f in map_files.list_files(path).get('files') or []]
    try:
        n = image_translate.add_entries(mt, lambda nm: _read(mt.archive, nm), names, lang, progress)
    except Exception as e:
        return 0, lang, 'cannot read the text in images (%s)' % _error(e)
    return n, lang, None


writing_hook = None


def _writing(path):
    if writing_hook is not None:
        try:
            writing_hook(path)
        except Exception:
            pass


def export(path, out_file, progress=None, only=None, images=False):
    p = progress or _nothing
    rep = {'state': None, 'error': None, 'file': None, 'map_name': None, 'script': None, 'entries': 0,
           'by_source': {}, 'skipped': {}, 'linked': 0, 'linked_added': 0, 'images': None}
    if output_is_input(path, out_file):
        rep.update(state='failed', error=SAME_FILE)
        return rep
    try:
        p('reading map')
        mt = map_text(path, p)
    except (Exception, SystemExit) as e:
        rep.update(state='failed', error='cannot read the map (%s)' % _error(e))
        return rep
    if only is not None:
        mt.entries, rep['linked_added'] = _only(mt.entries, only)
    if images:
        n, _lang, err = add_images(mt, path, p)
        rep['images'] = {'entries': n, 'error': err}
    rep.update(map_name=mt.map_name, script=mt.script, script_note=mt.script_note, script_info=mt.script_info,
               skipped=dict(sorted(mt.skipped.items())),
               entries=len(mt.entries), linked=sum(1 for e in mt.entries if e.get('_group')),
               by_source=dict(collections.Counter(e['source'] for e in mt.entries)))
    if not mt.entries:
        rep['state'] = 'no_text'
        return rep
    order = {'w3i': 0, 'wts': 1, 'object': 2, 'profile': 3, 'fdf': 4, 'script': 5, 'lua': 6, 'image': 7}
    entries = [public(e) for e in sorted(mt.entries, key=lambda e: order[e['source']])]
    doc = collections.OrderedDict([('format', FORMAT), ('version', VERSION), ('map', os.path.basename(path)),
                                   ('map_name', mt.map_name), ('language', ''), ('help', list(HELP)),
                                   ('entries', entries)])
    p('writing')
    part = out_file + '.part'
    _writing(part)
    try:
        with open(part, 'w', encoding='utf-8', newline='\n') as f:
            text = json.dumps(doc, ensure_ascii=False, indent=1)
            f.write(text)
        with open(part, encoding='utf-8') as f:
            if f.read() != text:
                raise ValueError('the file did not read back the same')
        os.replace(part, out_file)
    except Exception as e:
        if os.path.exists(part):
            os.remove(part)
        rep.update(state='failed', error='cannot write the file (%s)' % _error(e))
        return rep
    rep.update(state='done', file=out_file)
    return rep


RX_CODES = re.compile(r'(\|c[0-9A-Fa-f]{8}|\|[rRnN]|%(?:\d+\$)?[sd]|\\n|\n)')


def _html_text(s):
    import html
    out = []
    for i, part in enumerate(RX_CODES.split(s)):
        if not part:
            continue
        if i % 2:
            out.append('<span translate="no" class="c">%s</span>' % html.escape(part).replace('\n', '&#10;'))
        else:
            out.append(html.escape(part).replace('\n', '<br>'))
    return ''.join(out)


def export_html(path, out_file, progress=None, only=None):
    import html
    if output_is_input(path, out_file):
        return {'state': 'failed', 'error': SAME_FILE, 'file': None, 'map_name': None, 'script': None, 'entries': 0,
                'by_source': {}, 'skipped': {}, 'linked': 0, 'linked_added': 0, 'images': None}
    tmp = out_file + '.json.part'
    rep = export(path, tmp, progress, only)
    if rep['state'] != 'done':
        return rep
    _writing(tmp)
    try:
        with open(tmp, encoding='utf-8') as f:
            doc = json.load(f)
    finally:
        os.remove(tmp)
    odd = [e for e in doc['entries'] if _odd_breaks(e['text'])]
    if odd:
        doc['entries'] = [e for e in doc['entries'] if not _odd_breaks(e['text'])]
        rep['entries'] = len(doc['entries'])
        rep['html_skipped'] = len(odd)
    rows = []
    for e in doc['entries']:
        text = e['text'].replace('\r\n', '\n')
        rows.append('<tr data-id="%s"%s><td translate="no" class="id">%s</td>'
                    '<td translate="no" class="src">%s</td><td class="t">%s</td></tr>'
                    % (html.escape(e['id'], True).replace('\r', '&#13;'),
                       ' data-crlf="1"' if '\r\n' in e['text'] else '',
                       html.escape(e['id']), html.escape(text), _html_text(text)))
    body = (
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="format" content="%s;%d">'
        '<title>%s</title><style>td{border:1px solid #ccc;padding:4px;vertical-align:top}.id,.src{color:#777;'
        'font-size:80%%}.c{color:#a50}</style></head><body><p translate="no">Devo\'s Map Doctor translation file for '
        '%s. Translate only the last column; leave the gray cells and the brown codes as they are, then load the '
        'translated file back in the Translation tab.</p><table>\n%s\n</table></body></html>\n'
        % (
            doc.get('language') or 'und',
            FORMAT,
            VERSION,
            html.escape(doc['map']),
            html.escape(doc['map']),
            '\n'.join(rows),
        )
    )
    part = out_file + '.part'
    _writing(part)
    try:
        with open(part, 'w', encoding='utf-8', newline='\n') as f:
            f.write(body)
        back = _load_html(part)
        if [x['id'] for x in back['entries']] != [e['id'] for e in doc['entries']] or \
                any(x['translation'] != e['text'] for x, e in zip(back['entries'], doc['entries'])):
            raise ValueError('the HTML file did not read back the same')
        os.replace(part, out_file)
    except Exception as e:
        if os.path.exists(part):
            os.remove(part)
        rep.update(state='failed', file=None, error='cannot write the file (%s)' % _error(e))
        return rep
    rep['file'] = out_file
    return rep


def _odd_breaks(text):
    rest = text.replace('\r\n', '')
    return '\r' in rest or ('\r\n' in text and '\n' in rest)


def _load_html(translation_file):
    import html
    import html.parser

    class Reader(html.parser.HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.rows, self.cell, self.buf, self.lang = [], None, [], ''

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == 'html' and a.get('lang'):
                self.lang = a['lang']
            elif tag == 'tr' and 'data-id' in a:
                self.rows.append({'id': a['data-id'], 'src': '', 't': '', 'crlf': 'data-crlf' in a})
            elif tag == 'td' and self.rows:
                cls = a.get('class') or ''
                self.cell = 'src' if 'src' in cls else 't' if 't' in cls.split() else None
                self.buf = []
            elif tag == 'br' and self.cell == 't':
                self.buf.append('\n')

        def handle_endtag(self, tag):
            if tag == 'td' and self.cell and self.rows:
                self.rows[-1][self.cell] = ''.join(self.buf)
                self.cell = None

        def handle_data(self, data):
            if self.cell:
                self.buf.append(data)

    r = Reader()
    with open(translation_file, encoding='utf-8-sig') as f:
        r.feed(f.read())
    if not r.rows:
        raise ValueError('not a Devo\'s Map Doctor translation file')
    lang = r.lang if r.lang and r.lang != 'und' else ''
    def back(s, crlf):
        s = s.replace('\r\n', '\n')
        return s.replace('\n', '\r\n') if crlf else s
    return {'format': FORMAT, 'language': lang,
            'entries': [{'id': x['id'], 'text': back(x['src'], x['crlf']), 'translation': back(x['t'], x['crlf'])}
                        for x in r.rows]}


def _english(err):
    for pt, en in REASONS:
        if err.startswith(pt):
            rest = err[len(pt):]
            if pt == LEVELS:
                m = re.match(r'\s*(\d+) (virgulas|aspas), esperado (\d+)', rest)
                if m:
                    return 'level %s: %s, expected %s' % ('commas' if m.group(2) == 'virgulas' else 'quotes',
                                                         m.group(1), m.group(3))
            if pt == TOO_LONG:
                rest = rest.replace(' chars vs ', ' characters vs ')
            return en + (rest if rest.startswith(' (') else '')
    return err


def _is_cjk_language(language):
    return (language or '').strip().lower().startswith(CJK_LANGUAGES)


RX_COLOR_RUN = re.compile(r'(?:\|[cC][0-9a-fA-F]{8}|\|[rR])+')


def unglue(text, translation, language=''):
    if not isinstance(translation, str) or not _cjk(text) or _is_cjk_language(language):
        return translation, 0
    count = [0]

    def put(m):
        s, end = m.start(), m.end()
        before = translation[s - 1] if s else ''
        after = translation[end] if end < len(translation) else ''
        if s >= 2 and translation[s - 2] == '|' and before in 'nN':
            return m.group(0)
        if 'a' <= before <= 'z' and 'A' <= after <= 'Z':
            count[0] += 1
            return ' ' + m.group(0)
        return m.group(0)
    return RX_COLOR_RUN.sub(put, translation), count[0]


def check_entry(e, translation, language=''):
    if not isinstance(translation, str):
        return ['not a string']
    if is_map_description(e) and translation.rstrip().endswith(TRANSLATION_CREDIT):
        translation = without_credit(translation) or e['text']
    tx = e.get('_tx') or {}
    entry_ = {'text': e['text'], 'kind': e['_kind'], 'src': e['file'], 'quoted': tx.get('quoted', False),
               'comma': tx.get('comma', False)}
    item = {'t': e['text']}
    if tx.get('comma') and not tx.get('quoted'):
        item['level_list'] = e['text'].count(',') + 1
    errs = tr_pair_check.errors_of(item, entry_, translation)
    if tx.get('quoted') and '","' in e['text']:
        expected = len(tr_pair_check.level_commas('"%s"' % e['text'], True))
        found = len(tr_pair_check.level_commas('"%s"' % translation, True))
        if found != expected:
            errs.append(LEVELS_COMMAS % (found, expected))
        elif translation.count('"') % 2 != e['text'].count('"') % 2:
            errs.append(LEVELS_QUOTES % (translation.count('"'), e['text'].count('"')))
    if e['source'] == 'profile' and '"' in e['text'] and translation.count('"') != e['text'].count('"') and \
            not any(x.startswith(LEVELS) for x in errs):
        errs.append(LEVELS_QUOTES % (translation.count('"'), e['text'].count('"')))
    if not _cjk(e['text']) or _is_cjk_language(language):
        errs = [x for x in errs if not x.startswith('CJK restante')]
    from doctor.translation import writing_systems
    alvo = writing_systems.target_of(language)
    sobra = writing_systems.sobrou(e['text'], translation, alvo)
    if sobra:
        errs.append(sobra)
    if writing_systems.new_ai(e['text'], translation, alvo) and not tr_validate_fala_de_ia(e['text']):
        errs.append('mencao a IA/traducao')
    if _is_cjk_language(language) and any(x.startswith(NUMBERS) for x in errs):
        def numbers(s):
            return collections.Counter(
                tr_pair_check.numbers(s if item.get('level_list') else tr_pair_check.without_thousands(s))
            )

        a, b = numbers(e['text']), numbers(translation)
        if set((a - b) + (b - a)) <= {'1'}:
            errs = [x for x in errs if not x.startswith(NUMBERS)]
    out = [_english(x) for x in errs]
    if e['source'] == 'script' and len(_encode(translation)) > JASS_LITERAL_MAX >= len(_encode(e['text'])):
        out.append('longer than the %d bytes a JASS string literal holds' % JASS_LITERAL_MAX)
    if '\x00' in translation:
        out.append('a NUL character')
    if sorted(RX_FORMAT.findall(e['text'])) != sorted(RX_FORMAT.findall(translation)):
        out.append('format codes (%s, %d) changed')
    if e['source'] in ANGLE_SOURCES and false_references(e['text'], translation):
        out.append('%s: the game reads <...> as a data reference and it can crash the map; write [ ] instead'
                   % ' '.join(dict.fromkeys(false_references(e['text'], translation))))
    if e['source'] == 'wts' and re.search(r'^\}', translation, re.M):
        out.append('a line starting with } (it ends a wts string)')
    if e['source'] in ('profile', 'fdf') and ('\r' in translation or '\n' in translation):
        out.append('a real line break in a profile value')
    if e['source'] == 'fdf' and re.search(r'(?<!\\)(?:\\\\)*\\$', translation):
        out.append('a backslash at the end (it would escape the quote of the FDF text)')
    if e['source'] not in ('script', 'fdf') and translation.count('\\') != e['text'].count('\\'):
        out.append('backslashes changed (%d -> %d): this file reads no escape, a backslash shows as it is'
                   % (e['text'].count('\\'), translation.count('\\')))
    if _bad_utf8(translation):
        out.append('not valid UTF-8')
    if e.get('_limit') and len(_encode(_written(e, translation))) > e['_limit']:
        out.append('longer than the %d bytes the classic game reads in an object text (it would break the loading of '
                   'that file)' % e['_limit'])
    return list(dict.fromkeys(out))


def _written(e, translation):
    if e['source'] == 'profile' and not e.get('_misc'):
        return tr_apply.fix_value(translation, dict(e['_tx'], text=e['text']))
    if e['source'] in ('profile', 'fdf'):
        return translation.replace('"', "'")
    return translation


def replace_wts(t, new):
    out, last, done = [], 0, set()
    for m in tr_extract.wts_entries(t):
        n = int(m.group(1))
        if n in new and n not in done:
            out += [t[last:m.start(2)], new[n]]
            last = m.end(2)
            done.add(n)
    if done != set(new):
        raise RuntimeError('wts strings not found: %s' % sorted(set(new) - done)[:5])
    return ''.join(out) + t[last:]


def _build(mt, wanted, linked):
    by_file = collections.defaultdict(list)
    images = [(e, t) for e, t in wanted if e['source'] == 'image']
    for e, t in wanted:
        if e['source'] != 'image':
            by_file[e['file']].append((e, t))
    if linked and mt.script_file:
        by_file.setdefault(mt.script_file, [])
    out, script = {}, {'replaced': 0, 'categories': {}, 'per_literal': {}, 'lua': {}}
    for name, items in sorted(by_file.items()):
        orig = mt.files[name]
        if items and items[0][0]['source'] == 'lua':
            text = _decode(orig)
            want = collections.defaultdict(dict)
            for e, tr in items:
                want[e.get('_module')][e['text']] = tr
            pieces, last = [], 0
            for s in tr_lua.sources(name, text):
                if not want.get(s.module):
                    continue
                new_text, n = tr_lua.apply(s, want[s.module])
                for value, k in n.items():
                    script['lua'][(name, s.module, value)] = k
                pieces += [text[last:s.base], new_text]
                last = s.base + len(s.text)
            pieces.append(text[last:])
            new = _encode(''.join(pieces))
        elif name == 'war3map.wts':
            new = _encode(replace_wts(_decode(orig), dict((e['_where'], tr) for e, tr in items)))
        elif name == 'war3map.w3i':
            m = w3i.parse(orig)
            for e, tr in items:
                kind, key = e['_where']
                value = _encode(tr)
                if kind == 'field':
                    m[key] = value
                elif kind == 'player':
                    m['players'][key]['name'] = value
                else:
                    m['forces'][key]['name'] = value
            new = w3i.write(m)
        elif name == mt.script_file:
            src = _decode(orig)
            lines, seps, layer, view, _view_text = script_view(src)
            if seps is None:
                seps = separators(src, lines)
            by_text = dict((e['text'], tr) for e, tr in items)
            by_text.update(linked)
            cats, detail, n = tr_apply.apply_by_occurrence_lines(view, by_text, False, linked, protected=(),
                                                                 script_flow=mt.flow)
            script.update(replaced=n, categories=dict(cats), per_literal=dict(
                (lit, d['screen'] + d['all_entries']) for lit, d in detail.items()))
            new = _encode(join_lines([line if x else v for line, v, x in zip(lines, view, layer)], seps))
        elif items[0][0]['source'] == 'fdf':
            text = _decode(orig)
            lines = tr_extract.line_break(text)[0]
            seps = separators(text, lines)
            for e, tr in items:
                m = RX_FDF_TEXT.match(lines[e['_where']])
                if not m or m.group(2) != e['text']:
                    raise RuntimeError('%s: line %d is not the frame text' % (name, e['_where'] + 1))
                lines[e['_where']] = m.group(1) + _written(e, tr) + m.group(3)
            new = _encode(join_lines(lines, seps))
        elif items[0][0]['source'] == 'object':
            change = dict((e['_where'], _encode(_written(e, tr))) for e, tr in items)
            new, n = objbin.rewrite(orig, items[0][0]['_levels'], lambda ti, oi, mi, _f, _v: change.get((ti, oi, mi)))
            if n != len(change):
                raise RuntimeError('%s: %d of %d values written' % (name, n, len(change)))
        else:
            text = _decode(orig)
            lines = tr_extract.line_break(text)[0]
            seps = separators(text, lines)
            misto = not tr_extract.misc_parts(text)[1]
            if misto:
                lines = tr_extract.misc_parts(text)[0]
            for e, tr in items:
                m = RX_KEY.match(lines[e['_where']])
                if not m or m.group(1) != e['_key']:
                    raise RuntimeError('%s: line %d is not %s' % (name, e['_where'] + 1, e['_key']))
                lines[e['_where']] = '%s=%s' % (e['_key'], _written(e, tr))
            new = _encode(''.join(lines) if misto else join_lines(lines, seps))
        if new != orig:
            if name in mt.ttp2:
                pr, stub = mt.ttp2[name]
                new = pr.on_close(stub, new).encode('utf-8')
            out[name] = new
    if images:
        from doctor.translation import image_translate
        out.update(image_translate.build_files(images, lambda n: _read(mt.archive, n)))
    return out, script


def _lua_readback(mt, wanted, replaced, data):
    missing = []
    files = collections.defaultdict(lambda: collections.defaultdict(dict))
    for e, tr in wanted:
        if e['source'] == 'lua':
            files[e['file']][e.get('_module')][e['text']] = tr
            if replaced.get((e['file'], e.get('_module'), e['text']), 0) != e['_count']:
                missing.append((e['id'], '%d of %d copies' % (replaced.get((e['file'], e.get('_module'), e['text']),
                                                                           0), e['_count'])))
    for name, modules in sorted(files.items()):
        before, after = _decode(mt.files[name]), _decode(data(name))
        try:
            b_srcs, a_srcs = tr_lua.sources(name, before), tr_lua.sources(name, after)
        except (lua_ast.LuaSyntaxError, ValueError) as ex:
            missing.append((name, 'does not read as Lua (%s)' % ex))
            continue
        if [s.module for s in b_srcs] != [s.module for s in a_srcs]:
            missing.append((name, 'the Lua modules changed'))
            continue
        outside_b = [before[x.base + len(x.text):y.base] for x, y in zip(b_srcs, b_srcs[1:])]
        outside_a = [after[x.base + len(x.text):y.base] for x, y in zip(a_srcs, a_srcs[1:])]
        if before[:b_srcs[0].base] != after[:a_srcs[0].base] or outside_b != outside_a or \
                before[b_srcs[-1].base + len(b_srcs[-1].text):] != after[a_srcs[-1].base + len(a_srcs[-1].text):]:
            missing.append((name, 'the code around the Lua modules changed'))
        for sb, sa in zip(b_srcs, a_srcs):
            try:
                whys = tr_lua.readback(sb.text, sa.text, modules.get(sb.module) or {})
            except lua_ast.LuaSyntaxError as ex:
                whys = ['does not read as Lua (%s)' % ex]
            for why in whys:
                missing.append(('%s%s' % (name, ' [%s]' % sb.module if sb.module else ''), why))
    return missing


def _script_counts(text, watch):
    lines = script_view(text)[3]
    return collections.Counter(lit for _ln, lit, _c in tr_screen_cjk.occurrences(lines, lambda x: x in watch,
                                                                                  protected=()))


def _readback(a, mt, wanted, linked, script, reader=None):
    missing = []
    cache, parsed = {}, {}

    def data(name):
        if name not in cache:
            cache[name] = reader(name) if reader else _read(a, name)
            if name in mt.ttp2 and cache[name] is not None:
                from doctor.script import ttp2
                pr = mt.ttp2[name][0]
                stub = ttp2.stub_of(_decode(cache[name]))
                cache[name] = pr.opens(stub) if stub else b''
        return cache[name]

    def view(e):
        if e['file'] not in parsed:
            b = data(e['file'])
            if e['source'] == 'wts':
                v = {}
                for mo in tr_extract.wts_entries(_decode(b)):
                    v.setdefault(int(mo.group(1)), mo.group(2))
            elif e['source'] == 'w3i':
                v = w3i.parse(b)
            elif e['source'] == 'object':
                v = objbin.read_data(b, e['_levels'])[1]
            elif e['source'] == 'fdf':
                v = tr_extract.line_break(_decode(b))[0]
            else:
                v = tr_extract.misc_parts(_decode(b))[0]
            parsed[e['file']] = v
        return parsed[e['file']]
    missing += _lua_readback(mt, wanted, script.get('lua') or {}, data)
    for e, tr in wanted:
        if e['source'] in ('script', 'image', 'lua'):
            continue
        v = view(e)
        if e['source'] == 'wts':
            got = v.get(e['_where'])
        elif e['source'] == 'w3i':
            kind, key = e['_where']
            raw = v[key] if kind == 'field' else (v['players'] if kind == 'player' else v['forces'])[key]['name']
            got = _decode(raw)
        elif e['source'] == 'object':
            ti, oi, mi = e['_where']
            got = _decode(v[ti][oi][2][mi][4])
        elif e['source'] == 'fdf':
            m = RX_FDF_TEXT.match(v[e['_where']])
            got = m.group(2) if m else None
        else:
            m = RX_KEY.match(v[e['_where']])
            got = m.group(2) if m else None
        if got != _written(e, tr):
            missing.append((e['id'], got))
    texts = dict((e['text'], tr) for e, tr in wanted if e['source'] == 'script')
    texts.update(linked)
    if mt.script_file and layer_spans(_decode(mt.files[mt.script_file])):
        def layer_of(text):
            lines, _s, layer = script_view(text)[:3]
            return [line for line, x in zip(lines, layer) if x]
        before_layer = layer_of(_decode(mt.files[mt.script_file]))
        after_layer = layer_of(_decode(data(mt.script_file)))
        if after_layer != before_layer:
            changed = sum(1 for x, y in zip(before_layer, after_layer) if x != y) + \
                abs(len(before_layer) - len(after_layer))
            missing.append(('the port layer', '%d line(s) changed' % changed))
    if texts:
        watch = set(texts) | set(texts.values())
        before = _script_counts(_decode(mt.files[mt.script_file]), watch)
        after = _script_counts(_decode(data(mt.script_file)), watch)
        replaced = script['per_literal']
        made = collections.Counter()
        for lit, tr in texts.items():
            made[tr] += replaced.get(lit, 0)
        for x in sorted(watch):
            if after[x] != before[x] - replaced.get(x, 0) + made[x]:
                missing.append(('script literal %r' % x[:40], '%d copies, expected %d' % (
                    after[x], before[x] - replaced.get(x, 0) + made[x])))
        for e, tr in wanted:
            if e['source'] == 'script' and replaced.get(e['text'], 0) != e['_screen']:
                missing.append((e['id'], '%d of %d screen copies' % (replaced.get(e['text'], 0), e['_screen'])))
        for lit in linked:
            if replaced.get(lit, 0) != before[lit]:
                missing.append(('script copy of %r' % lit[:40], '%d of %d copies' % (replaced.get(lit, 0),
                                                                                    before[lit])))
    return missing


def _load(translation_file):
    if translation_file.lower().endswith(('.html', '.htm')):
        return _load_html(translation_file)
    with open(translation_file, encoding='utf-8-sig') as f:
        doc = json.load(f)
    if not isinstance(doc, dict) or doc.get('format') != FORMAT or not isinstance(doc.get('entries'), list):
        raise ValueError('not a Devo\'s Map Doctor translation file')
    return doc


def _id_without_case(ident):
    if ident.startswith(('txt:', 'obj:')):
        p = ident.split(':', 2)
        if len(p) == 3:
            return '%s:%s:%s' % (p[0], p[1].lower(), p[2])
    return ident


def _plan(mt, doc, keep=False):
    language = str(doc.get('language') or '')
    current = dict((e['id'], e) for e in mt.entries)
    for t in doc['entries']:
        ident = t.get('id') if isinstance(t, dict) else None
        if isinstance(ident, str) and ident.startswith('img:') and ident not in current and t.get('translation') \
                and mt.archive is not None:
            from doctor.translation import image_translate
            try:
                current[ident] = image_translate.entry_from_id(ident, t.get('text'),
                                                               lambda n: _read(mt.archive, n))
            except ValueError as e:
                current[ident] = {'id': ident, '_bad': str(e), 'text': t.get('text')}
    folded = dict((_id_without_case(i), e) for i, e in current.items())
    wanted, rejected, unknown, seen = [], [], [], set()
    empty = 0
    for t in doc['entries']:
        ident = t.get('id') if isinstance(t, dict) and isinstance(t.get('id'), str) else None
        tr = t.get('translation') if isinstance(t, dict) else None
        if tr is None or tr == '':
            empty += 1
            continue
        e = current.get(ident)
        if e is None and isinstance(ident, str):
            e = folded.get(_id_without_case(ident))
        reason, soft = None, False
        if ident in seen:
            reason = 'repeated id in the file'
        elif e is None:
            unknown.append(ident)
        elif e.get('_bad'):
            reason = e['_bad']
        elif t.get('text') != e['text']:
            reason = 'the text in the map is not the one in the file'
        else:
            tr = unglue(e['text'], tr, language)[0]
            errs = check_entry(e, tr, language)
            soft = bool(errs) and all(x.startswith(KEEPABLE) for x in errs)
            if errs and not (keep and soft):
                reason = '; '.join(errs)
            else:
                wanted.append((e, tr))
        if reason:
            rejected.append({'id': ident, 'text': tr if isinstance(tr, str) else repr(tr), 'reason': reason,
                             'keepable': soft})
        seen.add(ident)
    linked, groups = {}, collections.defaultdict(list)
    for e in mt.entries:
        if e.get('_group'):
            groups[e['text']].append(e)
    given = dict((e['id'], tr) for e, tr in wanted)
    drop = set()
    for text, members in sorted(groups.items()):
        trs = [given[m['id']] for m in members if m['id'] in given]
        if not trs:
            continue
        reason = None
        if len(trs) != len(members) or len(set(trs)) != 1:
            reason = ('the script searches inside this text: every entry with it needs the same translation'
                      if members[0]['_group'] == 'search' else
                      'the script compares this text: every entry with it needs the same translation')
        elif members[0]['_group'] == 'script' and ('"' in trs[0] or '\\' in trs[0]):
            reason = 'the script compares this text: no double quote or backslash in its translation'
        if reason:
            for m in members:
                if m['id'] in given:
                    drop.add(m['id'])
                    rejected.append({'id': m['id'], 'text': given[m['id']], 'reason': reason})
        elif members[0]['_group'] == 'script':
            linked[text] = trs[0]
    wanted = [(e, tr) for e, tr in wanted if e['id'] not in drop]
    tokens = getattr(mt, 'search_tokens', None) or ()
    if tokens:
        token_tr = dict((t, linked[t]) for t in tokens if t in linked)
        keep, bad = [], set()
        for e, tr in wanted:
            errs = _search_errors(mt, e, tr, token_tr)
            if errs:
                rejected.append({'id': e['id'], 'text': tr, 'reason': '; '.join(errs)})
                if e.get('_group'):
                    bad.add(e['text'])
            else:
                keep.append((e, tr))
        wanted = keep
        for t in bad:
            linked.pop(t, None)
    return wanted, linked, rejected, empty, unknown


def check(path, translation_file, progress=None):
    p = progress or _nothing
    rep = {'ok': 0, 'rejected': [], 'empty': 0, 'unknown': [], 'error': None, 'images': 0}
    try:
        doc = _load(translation_file)
    except Exception as e:
        rep['error'] = 'cannot read the translation file (%s)' % _error(e)
        return rep
    try:
        p('reading map')
        mt = map_text(path, p)
    except (Exception, SystemExit) as e:
        rep['error'] = 'cannot read the map (%s)' % _error(e)
        return rep
    p('checking translations')
    wanted, _linked, rejected, empty, unknown = _plan(mt, doc)
    rep.update(ok=len(wanted), rejected=rejected, empty=empty, unknown=unknown,
               keepable=sum(1 for r in rejected if r.get('keepable')),
               images=sum(1 for t in doc['entries'] if isinstance(t, dict) and str(t.get('id', '')).startswith('img:')))
    return rep


def images_review(path, translation_file, progress=None):
    p = progress or _nothing
    try:
        doc = _load(translation_file)
        p('reading map')
        a = _open(path)
        from doctor.translation import image_translate
        p('Drawing the images')
        return {'images': image_translate.review(lambda n: _read(a, n), doc), 'error': None}
    except (Exception, SystemExit) as e:
        return {'images': [], 'error': _error(e)}


def image_preview(path, entries):
    try:
        a = _open(path)
        from doctor.translation import image_translate
        return {'preview': image_translate.preview(lambda n: _read(a, n), entries), 'error': None}
    except (Exception, SystemExit) as e:
        return {'preview': None, 'error': _error(e)}


def update(translation_file, changes):
    try:
        with open(translation_file, encoding='utf-8-sig') as f:
            doc = json.load(f)
        if not isinstance(doc, dict) or doc.get('format') != FORMAT:
            raise ValueError('not a Devo\'s Map Doctor translation file')
        n = 0
        for t in doc.get('entries') or []:
            if isinstance(t, dict) and t.get('id') in changes and t.get('translation') != changes[t['id']]:
                t['translation'] = changes[t['id']]
                n += 1
        part = translation_file + '.part'
        with open(part, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(doc, ensure_ascii=False, indent=1))
        os.replace(part, translation_file)
        return {'changed': n, 'error': None}
    except Exception as e:
        return {'changed': 0, 'error': _error(e)}


def _other_blocks(path_in, b, names):
    a = _open(path_in)
    skip = set()
    for n in list(names) + list(unprotect.SPECIAL_FILES):
        r = a.find_locale(n) if a.find(n) else None
        if r:
            skip.add(r[1])
    todo = [(i, blk) for i, blk in enumerate(a.blocks) if i not in skip and blk[3] & 0x80000000]
    bad = None
    if a.h.offset == b.h.offset:
        spans = sorted(((a.h.offset + blk[0]) & 0xFFFFFFFF, ((a.h.offset + blk[0]) & 0xFFFFFFFF) + blk[1])
                       for _i, blk in todo)
        merged = []
        for s, e in spans:
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        bad = [(s, e) for s, e in merged if a.d[s:e] != b.d[s:e]]
    same = differ = 0
    for i, blk in todo:
        pa, pb = (a.h.offset + blk[0]) & 0xFFFFFFFF, (b.h.offset + blk[0]) & 0xFFFFFFFF
        if bad is not None and not any(s < pa + blk[1] and pa < e for s, e in bad):
            equal = True
        else:
            equal = a.d[pa:pa + blk[1]] == b.d[pb:pb + blk[1]]
        if i < len(b.blocks) and b.blocks[i] == blk and equal:
            same += 1
        else:
            differ += 1
    return same, differ


def _remove(path):
    gc.collect()
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _original(mt, name):
    return mt.files[name] if name in mt.files and not getattr(mt, 'ttp2', {}).get(name) else _read(mt.archive, name)


def _layers(mt, wanted, linked, changed, layers):
    from doctor.translation import translation_layers
    from doctor.data import map_formats
    if isinstance(layers, str) and layers != 'auto':
        if layers not in map_formats.LOCALES:
            raise ValueError('the game has no %r language (%s)' % (layers, ' '.join(map_formats.LOCALES)))
        locales = [layers]
    else:
        locales = translation_layers.locale_of([e['text'] for e, _t in wanted])
        if not locales:
            raise ValueError('the original language cannot be told from its letters: name it (%s)'
                             % ' '.join(map_formats.LOCALES))
    kept = set(tr for e, tr in wanted if e.get('_group')) | set(linked.values())
    kept_files = _build(mt, [(e, tr) for e, tr in wanted if e.get('_group') and e['source'] in ('profile', 'fdf')],
                        {})[0]
    files, info = translation_layers.build(lambda n: _original(mt, n), changed, mt.script_file, locales, kept,
                                           kept_files)
    added = [n for n in files if n not in changed]
    listfile = _read(mt.archive, '(listfile)')
    if added and listfile is not None:
        known = set(x.strip().lower() for x in _decode(listfile).splitlines())
        more = [n for n in added if n.lower() not in known]
        if more:
            nl = '\r\n' if b'\r\n' in listfile else '\n'
            files['(listfile)'] = listfile + (b'' if listfile.endswith((b'\n', b'\r')) or not listfile else
                                              nl.encode()) + nl.join(more).encode('utf-8') + nl.encode()
    info['added'] = sorted(added)
    return files, info, kept_files


def import_(path_in, translation_file, path_out, progress=None, keep=False, layers=None):
    p = progress or _nothing
    rep = {'state': None, 'error': None, 'output': None, 'applied': 0, 'applied_by_source': {}, 'empty': 0,
           'rejected': [], 'unknown': [], 'rejected_by_reason': {}, 'files_changed': [], 'script_copies': 0,
           'verified': None}
    if output_is_input(path_in, path_out):
        rep.update(state='failed', error=SAME_FILE)
        return rep
    try:
        doc = _load(translation_file)
    except Exception as e:
        rep.update(state='failed', error='cannot read the translation file (%s)' % _error(e))
        return rep
    try:
        p('reading map')
        a = _open(path_in)
        mt = collect(a, p)
    except (Exception, SystemExit) as e:
        rep.update(state='failed', error='cannot read the map (%s)' % _error(e))
        return rep
    p('checking translations')
    wanted, linked, rejected, empty, unknown = _plan(mt, doc, keep)
    rep.update(rejected=rejected, empty=empty, unknown=unknown,
               rejected_by_reason=dict(collections.Counter(r['reason'] for r in rejected)))
    if not wanted:
        rep['state'] = 'nothing_to_apply'
        return rep
    if a.h.version != 0 or a.hash_n_read < a.hash_n:
        rep.update(state='failed', error='the map is protected: run "Fix map" on it first')
        return rep
    del a
    p('building files')
    try:
        changed, script = _build(mt, wanted, linked)
    except Exception as e:
        rep.update(state='failed', error='cannot rewrite the files (%s)' % _error(e))
        return rep
    rep['script_copies'] = sum(script['per_literal'].get(t, 0) for t in linked)
    if not changed:
        rep['state'] = 'nothing_to_apply'
        return rep
    single = None
    if layers:
        p('language layers')
        try:
            single, (changed, rep['layers'], kept_files) = changed, _layers(mt, wanted, linked, changed, layers)
        except Exception as e:
            rep.update(state='failed', error='cannot keep the original language (%s)' % _error(e))
            return rep
    p('writing')
    part = unprotect._part(path_out)
    error = None
    try:
        shutil.copyfile(path_in, part)
        no_slot = []
        with unprotect.quiet():
            mpqadd.add_files(part, sorted(changed.items()), log=_nothing, no_slot=no_slot)
        if no_slot:
            raise RuntimeError('no room in the hash table for %s' % ', '.join(no_slot))
        p('checking')
        b = _open(part)
        bad = [n for n, d in changed.items() if _read(b, n) != d]
        if bad:
            raise RuntimeError('%s not read back as written' % ', '.join(sorted(bad)))
        with unprotect.quiet():
            same = unprotect.check_content(path_in, part, exclude=list(changed))
            blocks_same, blocks_differ = _other_blocks(path_in, b, changed)
        if single is None:
            missing = _readback(b, mt, wanted, linked, script)
        else:
            missing = _readback(b, mt, wanted, linked, script, lambda n: single[n] if n in single else _read(b, n))
            from doctor.translation import translation_layers
            problems, rep['layers']['verified'] = translation_layers.verify(
                lambda n: _read(b, n), single, lambda n: _original(mt, n), mt.script_file, rep['layers']['locales'],
                kept_files)
            if problems:
                raise RuntimeError('the language layers do not read back: %s' % problems[0])
        del b
        rep['verified'] = {
            'identical': same['identical'],
            'differ': same['different'],
            'missing': same['missing_items'],
            'blocks_identical': blocks_same,
            'blocks_differ': blocks_differ,
            'translations_found': len(wanted) - len(missing),
        }
        if same['different'] or same['missing_items'] or blocks_differ:
            raise RuntimeError('files the translation does not touch changed: %s' % ', '.join(
                (same['different'] + same['missing_items'])[:5] or ['%d unnamed block(s)' % blocks_differ]))
        if missing:
            raise RuntimeError('%d translation(s) not found in the written map, first: %s (%s)'
                               % (len(missing), missing[0][0], missing[0][1]))
        os.replace(part, path_out)
    except (Exception, SystemExit) as e:
        error = _error(e)
    if error:
        _remove(part)
        rep.update(state='failed', error=error)
        return rep
    rep.update(state='done', output=path_out, applied=len(wanted), files_changed=sorted(changed),
               applied_by_source=dict(collections.Counter(e['source'] for e, _t in wanted)))
    if single is not None:
        v = rep['layers'].get('verified') or {}
        n = max(1, len(rep['layers']['locales']))
        rep['lines'] = ['The translation is the default text; the map\'s own text stays for a game in %s (%d texts; '
                        '%d stay translated in every language, like the ones the script compares). Not tested in the '
                        'game.' % (' and '.join(rep['layers']['locales']), v.get('original', 0) // n,
                                   v.get('kept', 0) // n)]
    return rep


CHECKSUM_FILES = ('war3map.j', 'scripts\\war3map.j', 'war3map.w3e', 'war3map.wpm', 'war3map.doo', 'war3map.w3u',
                  'war3map.w3b', 'war3map.w3d', 'war3map.w3a', 'war3map.w3q')


def held_reason(e):
    if e['source'] in ('script', 'lua'):
        return 'script'
    if e['file'].lower().replace('/', '\\') in CHECKSUM_FILES:
        return 'checksum'
    if e.get('_group'):
        return 'compared'
    return None


def override(path_in, translation_file, path_out, progress=None):
    p = progress or _nothing
    rep = {'state': None, 'error': None, 'output': None, 'applied': 0, 'applied_by_source': {}, 'files': [],
           'held': {}, 'empty': 0, 'rejected': [], 'rejected_by_reason': {}, 'unknown': [], 'map_texts': None,
           'verified': None}
    if output_is_input(path_in, path_out):
        rep.update(state='failed', error=SAME_FILE)
        return rep
    try:
        doc = _load(translation_file)
    except Exception as e:
        rep.update(state='failed', error='cannot read the translation file (%s)' % _error(e))
        return rep
    try:
        p('reading map')
        mt = map_text(path_in, p)
    except (Exception, SystemExit) as e:
        rep.update(state='failed', error='cannot read the map (%s)' % _error(e))
        return rep
    held, keep = {}, []
    for e in mt.entries:
        why = held_reason(e)
        if why:
            held[_id_without_case(e['id'])] = why
        else:
            keep.append(e)
    rep['map_texts'] = {'total': len(mt.entries), 'reachable': len(keep),
                        'held': dict(collections.Counter(held.values()))}
    mt.entries = keep
    mt.script_file = None
    p('checking translations')
    wanted, _linked, rejected, empty, unknown = _plan(mt, doc)
    left, rest = collections.Counter(), []
    for ident in unknown:
        why = held.get(_id_without_case(ident)) if isinstance(ident, str) else None
        if why:
            left[why] += 1
        else:
            rest.append(ident)
    rep.update(held=dict(left), empty=empty, rejected=rejected, unknown=rest,
               rejected_by_reason=dict(collections.Counter(r['reason'] for r in rejected)))
    if not wanted:
        rep['state'] = 'nothing_to_apply'
        return rep
    p('building files')
    try:
        changed, _script = _build(mt, wanted, {})
    except Exception as e:
        rep.update(state='failed', error='cannot rewrite the files (%s)' % _error(e))
        return rep
    inside = [n for n in changed if n.lower().replace('/', '\\') in CHECKSUM_FILES]
    if inside:
        rep.update(state='failed', error='a file of the map checksum would go in: %s' % ', '.join(sorted(inside)))
        return rep
    if not changed:
        rep['state'] = 'nothing_to_apply'
        return rep
    from doctor.mpq import mpq_rebuild
    p('writing')
    part = unprotect._part(path_out)
    error = None
    try:
        w = mpq_rebuild.write_mpq(part, changed)
        if w['error_list']:
            raise RuntimeError('%s not read back as written' % ', '.join(sorted(w['error_list'])[:5]))
        p('checking')
        b = _open(part)
        bad = [n for n, d in changed.items() if _read(b, n) != d]
        if bad:
            raise RuntimeError('%s not read back as written' % ', '.join(sorted(bad)[:5]))
        found = [(e, t) for e, t in wanted if e['source'] == 'image' or e['file'] in changed]
        missing = _readback(b, mt, found, {}, {'per_literal': {}, 'lua': {}})
        del b
        rep['verified'] = {'files': len(changed), 'translations_found': len(found) - len(missing)}
        if missing:
            raise RuntimeError('%d translation(s) not found in the archive, first: %s (%s)'
                               % (len(missing), missing[0][0], missing[0][1]))
        os.replace(part, path_out)
    except (Exception, SystemExit) as e:
        error = _error(e)
    if error:
        _remove(part)
        rep.update(state='failed', error=error)
        return rep
    rep.update(state='done', output=path_out, applied=len(wanted), files=sorted(changed),
               applied_by_source=dict(collections.Counter(e['source'] for e, _t in wanted)))
    return rep
