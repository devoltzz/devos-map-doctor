# The viewers: the files of a map with a preview, the script, and the trigger tree, with cached file-name lookups.
import base64
import io
import json
import math
import os
import re
import struct
import time

from doctor.fix import unprotect
from doctor.mpq import mpqnames
from doctor.mpq import mpqread


READ_MAX = 256 << 20
PREVIEW_MAX = 8 << 20
SCRIPT_MAX = 64 << 20
HEX_BYTES = 4096
MAX_SIDE = 1024
SNIFF_MAX = 5000
SPECIAL = ('(listfile)', '(attributes)', '(signature)')
RX_NOT_ASCII = re.compile(r'[^\x00-\x7f]')
RX_HIGH_BYTE = re.compile(rb'[\x80-\xff]')
RX_SCRIPT_TEXT = re.compile(rb'"[^"\\\r\n]*+(?:\\.[^"\\\r\n]*+)*+"|//[^\r\n]*+|--[^\r\n]*+')
FREQUENT_HANGUL = (
    '이의다지력가스공니용격초레아사시기해마에능을벨치피킬미대를화증리로명데주어과수템하전성형타소적상강신구효재는유고드동합자장한만도보인체트은최모속정게간개입무중라조요위설방회서부영비첩급나제터복률있힘일'
    '배법습원확안추종환군반발우물각오민크착으감거당면여계브쿨티호변파폭내진천량경세임든운령료본그단류불등혼검닛버카클투음할범연프석창저받들특웅됩식작월포건표차생막션갑바술날현패득역번릭래선광며매토후왕되병'
    '획줍블노근르야디목태와심직히때더업같활절러관금분액옵율문큼외된악약키점없두옷않힙승망양올련루통행려혈던까괴킵실몬머필컬권살테열린너낭돌순워교메처별험준철골죽멸산캐함극른귀항암달결염빛슬울네걸돈쪽몽탈풍'
    '따탄총옥봉벤얻궁택텟플예베집림완룡턴립백향록책판횟언및품충룬빙알담말코허엘흑존것억챈락평퍼람펫축었랍난킨랑켜얼황페출깃손잠질란독씩꽃족탯즈쿠앞온새져녀했곤또흡참청팡줄늘길빨볼갈커냥콤채츠눈높밀누겨북링')
FREQUENT_HANZI = (
    '的伤害级等能击之性力技魔法攻一属物成时装天人点生秒神命位备值战加单造色型目高类标敌对提数使可每有取赋间灵次品效用无死该倍得会复护获在果围大动持地续为看自化增速到后查者率量甲中附以度特详细光你智不定捡和'
    '圣来强石上身习内学个火恢消并与是精暗术出冷了却理剑最英施唯暴女杀已外减我全唤活进金范士召主放星要于限额移下面雄所需耗界幻血周龙被分空方将白计立发层重黑风前这运行红冰概领本合王离巨兵亡免手炎真闪初则心入'
    '小通即当材灭世其恶升防开捷敏距狱想吸水影失具域经源任少军受蓝道换妖就团斯爵紫启魂雷至料皮环师体友挑远带种拳爆区变肤终元低态永碎戒殊皇过晕同子建头隔几破实衣打宠粉焰斗制多积守如宝感副弹夜触盔降基处族极日'
    '骑而必素绝杖御只意达场让解射器己拉混损花言若项结树黄疫阶们异状激还尔兽新炼此弓回避也请穿机虚眩切梦都练波选视乱程长月轻流明着向部卡狂式箭怪功再链形抗里致存利幸家说从传现城格冥图系奖遗吧普橙电更记币第未')
SHORT_PAIRS = 4
INCOMPLETE = ('unexpected end of data', 'incomplete multibyte sequence')
CAMPAIGN_SEEDS = tuple('war3campaign.' + e for e in ('w3f', 'w3u', 'w3t', 'w3a', 'w3b', 'w3d', 'w3h', 'w3q', 'wts',
                                                      'imp')) + ('war3campaignSkin.txt', 'war3campaignMisc.txt')

IMAGE_EXT = tuple(mpqnames.IMAGE_EXT) + ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp', '.tex')
MODEL_EXT = tuple(mpqnames.MODEL_EXT) + ('.mdxs',)
PNG_SIG = b'\x89PNG\r\n\x1a\n'
SOUND_MIME = {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.flac': 'audio/flac'}
SCRIPT_EXT = {'.j': 'jass', '.ai': 'jass', '.lua': 'lua'}
TEXT_EXT = tuple(sorted(set(mpqnames.EXT_TEXT) - set(SCRIPT_EXT))) + ('.wts',)
MAP_DATA_EXT = ('.w3e', '.w3i', '.wtg', '.wct', '.w3u', '.w3t', '.w3a', '.w3b', '.w3d', '.w3h', '.w3q', '.w3c', '.w3r',
                '.w3s', '.doo', '.wpm', '.shd', '.mmp', '.imp', '.w3f', '.w3v', '.w3x', '.w3m', '.w3n')
IMAGE_MIME = ((b'\x89PNG', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'), (b'GIF87a', 'image/gif'),
              (b'GIF89a', 'image/gif'), (b'BM', 'image/bmp'))
SOUND_MAGIC = ((b'RIFF', '.wav'), (b'ID3', '.mp3'), (b'\xff\xfb', '.mp3'), (b'\xff\xf3', '.mp3'),
               (b'\xff\xf2', '.mp3'), (b'OggS', '.ogg'), (b'fLaC', '.flac'))
PLUGIN_MAGIC = ((b'CTEX\x01\x00\x00\x00', '.ctex'), (b'CVFX', '.cvfx'))

_ARCHIVE = []
_NAMES = {}
_INDEX = []
_MHEC = {}
_D7RS = {}
_MDX2 = {}
_BASE = {}
_SNIFF = []


def _quiet(*_a, **_k):
    pass


def _error(e):
    if isinstance(e, SystemExit):
        return str(e) or 'the map cannot be read'
    return '%s: %s' % (type(e).__name__, e) if str(e) else type(e).__name__


def _b64(data):
    return base64.b64encode(data).decode('ascii')


def _key(path):
    p = os.path.abspath(path)
    return p, os.path.getsize(p), os.path.getmtime(p)


def forget():
    del _ARCHIVE[:]
    _NAMES.clear()
    _MHEC.clear()
    _D7RS.clear()
    _MDX2.clear()
    _BASE.clear()
    del _SNIFF[:]
    mpqread.clear_cache()


def _open(path):
    key = _key(path)
    if _ARCHIVE and _ARCHIVE[0][0] == key:
        return _ARCHIVE[0][1], _ARCHIVE[0][2]
    forget()
    from doctor.mpq import ntfs_undo
    notes = []
    archive, failure = None, None
    try:
        archive = unprotect._open(path)
        data = archive.d
    except (Exception, SystemExit) as e:
        failure = e
        with open(path, 'rb') as f:
            data = f.read()
    if ntfs_undo.detect_ntfs(data) is not None:
        restored, _report = unprotect.restore_copy(path, data)
        if restored:
            archive = unprotect._open(restored)
            notes.append('The file is a copy made from a folder compressed by NTFS; it is read as the Doctor restores '
                         'it.')
    del data
    if archive is None:
        raise failure
    _ARCHIVE.append((key, archive, notes))
    return archive, notes


def _map_names(path, a):
    key = _key(path)
    names = _NAMES.get(key)
    if names is None:
        with unprotect.quiet():
            names = unprotect.map_names(a)
            if mpqnames._find_cached(a, 'war3campaign.w3f'):
                have = set(n.upper() for n in names)
                extra = mpqnames.referenced_closure(a, seeds=list(CAMPAIGN_SEEDS))
                names = sorted(names + [n for n in extra if n.upper() not in have and n.lower() not in SPECIAL],
                               key=lambda n: (n.lower(), n))
        _NAMES[key] = names
    return names


def _game_block(a, name):
    r = mpqnames._find_cached(a, name)
    if not r:
        return None
    es = mpqnames._entries_cached(a, name)
    if len(es) > 1:
        b0 = es[0][3]
        if any(e[3] != b0 for e in es[1:]) and a.validate_light(r[1], name)[0] != 'ok':
            r = a.find_locale(name) or r
    return r[1]


def _existe(a, name):
    if _game_block(a, name) is not None:
        return True
    from doctor.mpq import mpqplus
    return mpqplus.present(a, name)


def kind_of(name):
    ext = os.path.splitext(name)[1].lower()
    if name.lower() == '(listfile)':
        return 'text'
    if ext in IMAGE_EXT:
        return 'image'
    if ext in MODEL_EXT:
        return 'model'
    if ext in SOUND_MIME:
        return 'sound'
    if ext in SCRIPT_EXT:
        return 'script'
    if ext in TEXT_EXT:
        return 'text'
    if ext in MAP_DATA_EXT:
        return 'map data'
    return 'other'


CAME_NOTE = ('This map is inside a KK platform container (CAME): its files are encrypted outside the MPQ archive, so '
             'they are not listed here. Run "Fix map" and open the fixed map to see and extract them.')


def _in_container(a):
    try:
        from doctor.mpq import kk_came
        return bool(kk_came.is_came(a.d) and not kk_came.kept_container(a.d))
    except Exception:
        return False


def _webp(data):
    return data[:4] == b'RIFF' and data[8:12] == b'WEBP'


def _sniff(data):
    if type(data) is bytes and _SNIFF and _SNIFF[0][0] is data:
        return _SNIFF[0][1]
    r = _sniff_content(data)
    if type(data) is bytes:
        _SNIFF[:] = [(data, r)]
    return r


def tex_png(data):
    if not data:
        return None
    if bytes(data[:8]) == PNG_SIG:
        return bytes(data)
    i = bytes(data[:64]).find(PNG_SIG)
    if i > 0 and bytes(data[i + 12:i + 16]) == b'IHDR':
        return bytes(data[i:])
    return None


def mdxs_parts(data):
    if bytes(data[:4]) != b'MDXS' or len(data) < 40:
        raise ValueError('not an MDXS model')
    version = struct.unpack_from('<I', data, 4)[0]
    js, bin_ = None, b''
    if data[20:24] == b'glTF' and data[36:40] == b'JSON':
        jlen = struct.unpack_from('<I', data, 32)[0]
        if 40 + jlen <= len(data):
            js = bytes(data[40:40 + jlen])
            p = 40 + jlen
            if p + 8 <= len(data) and data[p + 4:p + 8] == b'BIN\x00':
                blen = struct.unpack_from('<I', data, p)[0]
                if p + 8 + blen <= len(data):
                    bin_ = bytes(data[p + 8:p + 8 + blen])
    if js is None:
        p = data.find(b'JSON')
        if p < 0:
            raise ValueError('MDXS without its JSON chunk')
        js = bytes(data[p + 4:]).split(b'\x00', 1)[0]
    return js, bin_, version


def mdxs_glb(data):
    import json
    js, bin_, _version = mdxs_parts(data)
    json.loads(js.decode('utf-8'))
    jp = js + b' ' * ((4 - len(js) % 4) % 4)
    bp = bin_ + b'\x00' * ((4 - len(bin_) % 4) % 4)
    total = 12 + 8 + len(jp) + ((8 + len(bp)) if bin_ else 0)
    out = bytearray(b'glTF' + struct.pack('<II', 2, total))
    out += struct.pack('<II', len(jp), 0x4E4F534A) + jp
    if bin_:
        out += struct.pack('<II', len(bp), 0x004E4942) + bp
    return bytes(out)


def _sniff_content(data):
    if not data:
        return 'other', '.bin'
    if data[:4] == b'MHEC':
        return 'model', '.mdx'
    if data[:4] == b'MDXS':
        return 'model', '.mdxs'
    if data[:8] != PNG_SIG and tex_png(data[:64]) is not None:
        return 'image', '.tex'
    if _webp(data):
        return 'image', '.webp'
    for magic, e in PLUGIN_MAGIC:
        if data.startswith(magic):
            return 'other', e
    from doctor.mpq import carver
    try:
        standard, ext, _what = carver.identify(data[:1 << 20])
    except Exception:
        standard, ext = None, '.bin'
    for magic, e in SOUND_MAGIC:
        if data.startswith(magic):
            ext = e
    for magic, mime in IMAGE_MIME[:4]:
        if data.startswith(magic):
            ext = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif'}[mime]
    if standard:
        return kind_of(standard), ext
    return kind_of('x' + ext), ext


def _mhec_key(path, data):
    k = _key(path)
    if k not in _MHEC:
        from doctor.models import mhec
        candidates = []
        try:
            own = mhec.key_of_map(path)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            own = None
        if own is not None:
            candidates.append(own)
        try:
            candidates += mhec.stored_keys()
        except Exception:
            pass
        _MHEC.clear()
        _MHEC[k] = mhec.key_for([(0, data)], candidates)
    return _MHEC[k]


def _d7rs_key(path, data, name):
    from doctor.models import d7rs
    k = (_key(path), bytes(data[24:40]))
    if k not in _D7RS:
        a, _notes = _open(path)
        _D7RS.clear()
        _D7RS[k] = d7rs.key_of_map(a, (data, name))
    return _D7RS[k]


def _plain_d7rs(path, name, data, out=None):
    if bytes(data[:8]) != b'D7RSC001':
        return data
    count = out.setdefault('d7rs', {'decoded': 0, 'failed': 0}) if out is not None else {'decoded': 0, 'failed': 0}
    if not name or name.startswith('#'):
        count['failed'] += 1
        return data
    from doctor.models import d7rs
    try:
        key = _d7rs_key(path, data, name)
        if key is None:
            raise ValueError('no key')
        plain = d7rs.decrypt(data, name, key)
    except Exception:
        count['failed'] += 1
        return data
    count['decoded'] += 1
    return plain


def _plain_model(path, data, out=None):
    if data[:4] != b'MHEC':
        return data
    from doctor.models import mhec
    count = out.setdefault('mhec', {'decoded': 0, 'failed': 0}) if out is not None else {'decoded': 0, 'failed': 0}
    try:
        plain = mhec.decode_mhec(data, _mhec_key(path, data))
    except Exception:
        count['failed'] += 1
        return data
    count['decoded'] += 1
    return plain


def _mdx2_key(path):
    k = _key(path)
    if k not in _MDX2:
        chave = None
        try:
            from doctor.models import mdx2_release
            from doctor.mpq import mpqplus
            a, _notes = _open(path)
            r = a.find(mdx2_release.index_name())
            if r:
                indice = bytes(a.read(mdx2_release.index_name(), bi=r[1]) or b'')
                dlls = []
                for n in unprotect.map_names(a):
                    if not n.lower().endswith('.dll'):
                        continue
                    try:
                        bi = _game_block(a, n)
                        if bi is not None and a.blocks[bi][2] >= 4096:
                            dlls.append(bytes(a.read(n, bi=bi) or b''))
                    except Exception:
                        pass
                t = mpqplus.opens(a)
                if t:
                    for te in t.hash_entries():
                        if te['name'].lower().endswith('.dll') and te['size'] >= 4096:
                            try:
                                dlls.append(t.read_data(te['name']))
                            except Exception:
                                pass
                if dlls:
                    chave = mdx2_release.release_key(indice, dlls)
        except Exception:
            chave = None
        _MDX2.clear()
        _MDX2[k] = chave
    return _MDX2[k]


def _plain_mdx2(path, name, data, out=None):
    if bytes(data[:4]) != b'MDX2':
        return data
    count = out.setdefault('mdx2', {'decoded': 0, 'failed': 0}) if out is not None else {'decoded': 0, 'failed': 0}
    from doctor.models import mdx2_release
    try:
        key = _mdx2_key(path)
        if key is None:
            raise ValueError('no release key')
        plain, _undone = mdx2_release.unprotect(data, key)
    except Exception:
        count['failed'] += 1
        return data
    count['decoded'] += 1
    return plain


def _plain_texture(name, data, out=None):
    if not _webp(data) or name.startswith('#'):
        return data
    from doctor.models import webp_texture
    if not webp_texture.has_texture_name(name):
        return data
    count = out.setdefault('webp', {'converted': 0, 'failed': 0}) if out is not None else {'converted': 0, 'failed': 0}
    try:
        plain = webp_texture.converte(data, name)
    except Exception:
        count['failed'] += 1
        return data
    count['converted'] += 1
    return plain


def _by_base(files):
    by_base = {}
    for f in files or []:
        by_base.setdefault(f['name'].rsplit('\\', 1)[-1].upper(), []).append(f['name'])
    return by_base


def base_names(path):
    k = _key(path)
    if k not in _BASE:
        listing = list_files(path)
        if listing.get('error') or k not in _BASE:
            return _by_base(listing.get('files'))
    return _BASE[k]


def _stored(a, bi, name):
    ini, end = a.interval(bi, name)
    return max(0, end - ini)


def _index():
    if not _INDEX:
        idx = None
        try:
            idx = mpqnames.load_big()
        except Exception:
            idx = None
        if idx is None:
            try:
                idx = mpqnames.load_data()
            except Exception:
                idx = None
        _INDEX.append(idx)
    return _INDEX[0]


def _dictionary_names(a, unnamed, known):
    idx = _index()
    wanted = set(unnamed)
    if idx is None or not wanted:
        return {}
    ht = a.ht
    pairs = []
    for i in range(a.hash_n_read):
        bi = ht[4 * i + 3]
        if bi < 0xFFFFFFFE and (bi & mpqread.BLOCK_MASK) in wanted:
            pairs.append((ht[4 * i], ht[4 * i + 1]))
    if not pairs:
        return {}
    found = set()
    if hasattr(idx, 'lookup_batch'):
        for i in idx.lookup_batch([p[0] for p in pairs], [p[1] for p in pairs]):
            if i >= 0:
                found.add(idx.fname(int(i)))
    else:
        for p in pairs:
            n = idx.lookup(p[0], p[1])
            if n:
                found.add(n)
    if not found:
        return {}
    with unprotect.quiet():
        accepted, _counts = mpqnames.dictionary_leftovers(a, known, sorted(found))
    return dict((n, bi) for n, bi in accepted.items() if bi in wanted)


def _about(name):
    from doctor.data import map_formats
    d = map_formats.describe(name)
    if d is None:
        return None
    who = {'game': 'read by the game', 'editor': 'read only by the World Editor', 'both': 'read by the game and the '
           'World Editor', 'tools': 'read by the archive tools'}.get(d['read_by'], '')
    return '%s (%s%s)' % (d['what'], who, ', Reforged %s' % d['era'] if d['era'] in ('1.32', '2.0') else '')


def _hidden(d, names):
    try:
        from doctor.mpq import kk_mpqpack
        lay = kk_mpqpack.probe_map(d, names)
        if lay is None:
            return []
        heads = list(kk_mpqpack.records(d, lay, decode=False))
        pairs = [(h[0] ^ lay.k0, h[1] ^ lay.k1) if lay.k0 is not None else (h[0], h[1]) for h in heads]
        named = kk_mpqpack.name_records(pairs, names)
        return [{'name': named.get(p) or kk_mpqpack._fallback_name(i, p), 'size': heads[i][2]}
                for i, p in enumerate(pairs)]
    except Exception:
        return []


def list_files(path, progress=None, dictionary=True, classify=False):
    say = progress or _quiet
    out = {'files': [], 'unnamed': [], 'total': 0, 'map': None, 'notes': [], 'error': None}
    try:
        say('Reading the map')
        a, notes = _open(path)
        out['notes'] = list(notes)
        if _in_container(a):
            out['notes'].append(CAME_NOTE)
        out['map'] = {'name': unprotect.map_name(a.d), 'size': len(a.d), 'blocks': len(a.blocks),
                      'hash_entries': a.hash_n_read}
        say('Finding the file names')
        names = _map_names(path, a)
        known = {}
        mpqnames._warm_hashes(list(names) + list(SPECIAL))
        for n in list(names) + [s for s in SPECIAL if mpqnames._find_cached(a, s)]:
            bi = _game_block(a, n)
            if bi is None:
                continue
            known.setdefault(n, bi)
            out['files'].append({'name': n, 'size': a.blocks[bi][2], 'stored': _stored(a, bi, n), 'kind': kind_of(n),
                                 'known_name': True, 'block': bi, 'about': _about(n)})
        try:
            from doctor.mpq import mpqplus
            tail = mpqplus.opens(a)
        except Exception:
            tail = None
        if tail:
            have = set(f['name'].upper() for f in out['files'])
            for te in tail.hash_entries():
                n = te['name']
                if n.upper() in have:
                    continue
                have.add(n.upper())
                out['files'].append({'name': n, 'size': te['size'], 'stored': None, 'kind': kind_of(n),
                                     'known_name': True, 'block': None, 'about': _about(n), 'tail': True})
        unnamed = mpqnames.unnamed_blocks(a, set(known.values()))
        if dictionary and unnamed:
            say('Looking up the unnamed files in the name list')
            known_dic = dict((n, bi) for n, bi in known.items() if n not in SPECIAL)
            extra = None
            cache_k = None
            try:
                cache_k = mpqnames._derived_memo_key(a, sorted(known_dic))
                if cache_k is not None:
                    from doctor.data import memo
                    v = memo.load('dicmapa1', cache_k)
                    iso = set(unnamed)
                    if isinstance(v, dict) and all(isinstance(n, str) and isinstance(bi, int) and bi in iso and
                                                   n not in known_dic for n, bi in v.items()):
                        extra = v
            except Exception:
                extra = None
            if extra is None:
                extra = _dictionary_names(a, unnamed, known_dic)
                if cache_k is not None:
                    try:
                        from doctor.data import memo
                        memo.save('dicmapa1', cache_k, extra)
                    except Exception:
                        pass
            for n, bi in sorted(extra.items(), key=lambda x: (x[0].lower(), x[0])):
                out['files'].append({'name': n, 'size': a.blocks[bi][2], 'stored': _stored(a, bi, n),
                                     'kind': kind_of(n), 'known_name': False, 'block': bi})
            got = set(extra.values())
            unnamed = [bi for bi in unnamed if bi not in got]
            if extra and unnamed:
                with unprotect.quiet():
                    try:
                        derived = mpqnames.derived_names(a, [f['name'] for f in out['files']
                                                             if f['name'] not in SPECIAL])
                    except Exception:
                        derived = {}
                left = set(unnamed)
                for n, bi in sorted(derived.items(), key=lambda x: (x[0].lower(), x[0])):
                    if bi in left:
                        left.discard(bi)
                        out['files'].append({'name': n, 'size': a.blocks[bi][2], 'stored': _stored(a, bi, n),
                                             'kind': kind_of(n), 'known_name': False, 'block': bi})
                unnamed = [bi for bi in unnamed if bi in left]
        say('Looking at the unnamed files')
        verdicts = {}
        if classify and unnamed:
            from doctor.mpq import mpqdoctor
            if not mpqdoctor.virtual_tables(a):
                with unprotect.quiet():
                    states, _sizes = mpqdoctor.classify_blocks(a, list(known))
                words = {'real': 'real', 'junk': 'junk'}
                verdicts = dict((bi, words.get(s, 'unknown')) for bi, (s, _m) in states.items())
        for k, bi in enumerate(unnamed):
            item = {'block': bi, 'size': a.blocks[bi][2], 'stored': _stored(a, bi, None), 'kind': 'other',
                    'ext': '.bin', 'state': verdicts.get(bi, 'unknown')}
            if k < SNIFF_MAX:
                if bi not in verdicts:
                    try:
                        verdict = a.validate(bi, None)[0]
                    except Exception:
                        verdict = 'invalid'
                    item['state'] = {'ok': 'real', 'invalid': 'junk'}.get(verdict, 'unknown')
                item['kind'], item['ext'] = _sniff(mpqnames.read_unnamed(a, bi, whole=False))
            item['name'] = '#%d' % bi
            item['path'] = safe_path(item['name'], item['ext'])
            out['unnamed'].append(item)
        out['files'].sort(key=lambda f: (f['name'].lower(), f['name']))
        out['total'] = len(out['files']) + len(out['unnamed'])
        if dictionary:
            _BASE[_key(path)] = _by_base(out['files'])
        out['hidden'] = _hidden(a.d, [f['name'] for f in out['files']])
        if not names:
            out['notes'].append('No name reaches the files of this map (its tables are scrambled or its names are '
                                'gone): "Fix map" rebuilds what can be rebuilt.' if out['unnamed'] else
                                'No entry of the hash table reaches a file of this map (its tables are scrambled): '
                                '"Fix map" rebuilds the map from its content.')
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
    return out


def _read(a, name):
    if name.startswith('#') and name[1:].isdigit():
        bi = int(name[1:])
        if bi >= len(a.blocks) or not a.exists(bi):
            raise LookupError('there is no block %d' % bi)
        if a.blocks[bi][2] > READ_MAX:
            raise ValueError('too large to read (%d bytes)' % a.blocks[bi][2])
        data = mpqnames.read_unnamed(a, bi)
        if data is None:
            raise ValueError('block %d cannot be read without its name' % bi)
        return data, bi
    name = name.replace('/', '\\')
    bi = _game_block(a, name)
    if bi is None:
        from doctor.mpq import mpqplus
        t = mpqplus.opens(a)
        e = t.entry(name) if t else None
        if e is not None:
            if e['size'] > READ_MAX:
                raise ValueError('too large to read (%d bytes)' % e['size'])
            return t.read_data(name), None
        raise LookupError('the map has no file named %s' % name)
    if a.blocks[bi][2] > READ_MAX:
        raise ValueError('too large to read (%d bytes)' % a.blocks[bi][2])
    with unprotect.quiet():
        data = a.read(name, bi=bi)
    if data is None:
        raise ValueError('%s cannot be read' % name)
    return data, bi


def _decodes(data, encoding):
    for cut in range(4):
        try:
            return data[:len(data) - cut].decode(encoding)
        except UnicodeDecodeError as e:
            if e.start < len(data) - 4:
                return None
        except LookupError:
            return None
    return None


def _cjk_tail(sample):
    try:
        sample.decode('utf-8')
        return False
    except UnicodeDecodeError as e:
        if e.reason in INCOMPLETE and e.end == len(sample):
            return False
    for enc in ('gbk', 'cp949', 'big5'):
        try:
            sample.decode(enc)
            return True
        except UnicodeDecodeError:
            pass
    return False


def _frequency(text, frequent):
    rank = _RANKS.get(frequent)
    if rank is None:
        rank = _RANKS[frequent] = dict((c, i) for i, c in enumerate(frequent))
    return -sum(math.log(rank.get(c, 8 * len(frequent)) + 10) for c in text if ord(c) > 127)


_RANKS = {}


CJK_PAGES = ('gbk', 'big5', 'euc-kr', 'cp949')
SHORT_BYTES = 2 * SHORT_PAIRS
RX_CJK_CHAR = re.compile('[㐀-䶿一-鿿가-힣぀-ヿ]')


def _non_ascii(data):
    return len(RX_HIGH_BYTE.findall(data))


def map_encoding(blobs):
    weight = {}
    total = 0
    for b in blobs:
        if not b:
            continue
        n = _non_ascii(b)
        if n <= SHORT_BYTES:
            continue
        enc = guess_encoding(b)
        weight[enc] = weight.get(enc, 0) + n
        total += n
    if not total:
        return None
    if 'cp949' in weight or 'euc-kr' in weight:
        weight['euc-kr'] = weight['cp949'] = weight.get('euc-kr', 0) + weight.get('cp949', 0)
    enc = max(weight, key=weight.get)
    if enc not in CJK_PAGES or weight[enc] < 0.7 * total:
        return None
    return 'cp949' if enc in ('cp949', 'euc-kr') else enc


def guess_encoding(data, script=False, prior=None):
    if prior in CJK_PAGES and data and not data.startswith((b'\xef\xbb\xbf', b'\xff\xfe', b'\xfe\xff')):
        n = _non_ascii(data[:1 << 20])
        if 0 < n <= SHORT_BYTES:
            u = _decodes(data, 'utf-8')
            if not (u is not None and RX_CJK_CHAR.search(u)) and _decodes(data, prior) is not None:
                return prior
    return _guess_encoding(data, script)


def _script_text(data, keep=1 << 20, scan=16 << 20):
    parts, total = [], -1
    for m in RX_SCRIPT_TEXT.finditer(data, 0, scan):
        parts.append(m.group())
        total += len(parts[-1]) + 1
        if total >= keep:
            break
    return b'\n'.join(parts)[:keep]


def _guess_encoding(data, script=False):
    sample = data[:1 << 20]
    if script and not sample.startswith((b'\xef\xbb\xbf', b'\xff\xfe', b'\xfe\xff')):
        text = _script_text(data)
        if RX_HIGH_BYTE.search(text):
            sample = text
    if sample.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'
    if sample.startswith((b'\xff\xfe', b'\xfe\xff')):
        return 'utf-16'
    if _decodes(sample, 'utf-8') is not None and not _cjk_tail(sample):
        return 'utf-8'
    loose = sample.decode('utf-8', 'replace')
    bad = loose.count('\ufffd')
    if bad * 50 <= len(RX_NOT_ASCII.findall(loose)) - bad:
        return 'utf-8'
    pairs = low_trail = high_lead = rows = 0
    i, n = 0, len(sample)
    while i < n - 1:
        c = sample[i]
        if c >= 0x81 and c != 0xFF:
            t = sample[i + 1]
            pairs += 1
            low_trail += t < 0xA1
            if c >= 0xB0:
                rows += 1
                high_lead += c >= 0xC9
            i += 2
        else:
            i += 1
    ok = dict((e, _decodes(sample, e) is not None) for e in ('gbk', 'big5', 'euc-kr', 'cp949', 'cp1252'))
    if pairs and pairs <= SHORT_PAIRS and ok['gbk'] and (ok['euc-kr'] or ok['cp949']):
        korean = 'euc-kr' if ok['euc-kr'] else 'cp949'
        return korean if _frequency(sample.decode(korean, 'replace'), FREQUENT_HANGUL) > \
            _frequency(sample.decode('gbk', 'replace'), FREQUENT_HANZI) else 'gbk'
    if pairs and rows and high_lead <= 0.03 * rows and (ok['euc-kr'] or ok['cp949']):
        return 'euc-kr' if ok['euc-kr'] else 'cp949'
    if pairs and ok['big5'] and low_trail > 0.15 * pairs:
        return 'big5'
    if ok['gbk'] and (low_trail <= 0.5 * pairs or not ok['cp1252']):
        return 'gbk'
    for e in ('big5', 'cp949', 'cp1252'):
        if ok[e]:
            return e
    return min(('utf-8', 'gbk', 'cp949', 'big5', 'cp1252'), key=lambda e: sample.decode(e, 'replace').count('\ufffd'))


def line_endings(text):
    crlf = text.count('\r\n')
    cr, lf = text.count('\r') - crlf, text.count('\n') - crlf
    kinds = [k for k, n in (('crlf', crlf), ('lf', lf), ('cr', cr)) if n]
    return kinds[0] if len(kinds) == 1 else ('mixed' if kinds else 'none')


def decode_text(data, max_bytes=PREVIEW_MAX, script=False):
    encoding = guess_encoding(data, script)
    head = data[:max_bytes]
    text = _decodes(head, encoding)
    if text is None:
        text = head.decode(encoding, 'replace')
    ends = line_endings(text)
    return {'text': text.replace('\r\n', '\n').replace('\r', '\n'), 'encoding': encoding,
            'invalid': text.count('\ufffd'), 'line_endings': ends, 'truncated': len(data) > max_bytes,
            'size': len(data)}


def _hexdump(data, offset=0):
    lines = []
    for p in range(0, len(data), 16):
        row = data[p:p + 16]
        hexes = ' '.join('%02x' % c for c in row)
        text = ''.join(chr(c) if 32 <= c < 127 else '.' for c in row)
        lines.append('%08x  %-47s  |%s|' % (offset + p, hexes, text))
    return '\n'.join(lines)


def _hex(data, note=None, n=HEX_BYTES):
    out = {'kind': 'other', 'hex': _hexdump(data[:n]), 'hex_bytes': min(n, len(data)), 'size': len(data),
           'truncated': len(data) > n}
    if note:
        out['note'] = note
    return out


def _pixels(im, max_side, image_format):
    from PIL import Image
    im = im.convert('RGBA')
    source = im.size
    if max(im.size) > max_side:
        im = im.copy()
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    out = {'width': im.size[0], 'height': im.size[1], 'source_width': source[0], 'source_height': source[1],
           'scaled': im.size != source}
    if image_format == 'png':
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        out['data'], out['mime'] = _b64(buf.getvalue()), 'image/png'
    else:
        out['rgba'] = _b64(im.tobytes())
    return out


def _image(data, ext, max_bytes, max_side, image_format):
    from PIL import Image
    if ext == '.tex':
        png = tex_png(data)
        if png is None:
            raise ValueError('not a PNG texture')
        out = _image(png, '.png', max_bytes, max_side, image_format)
        out['format'] = 'TEX (PNG)'
        return out
    if data[:4] in (b'BLP1', b'BLP2', b'BLX1'):
        from doctor.models import blpread
        info = blpread.header_bytes(data)
        mip = 0
        while (
            max(info['map_width'] >> mip, info['map_height'] >> mip) > max_side and mip < 15 and info['sizes'][mip + 1]
        ):
            mip += 1
        try:
            im, _info = blpread.read_bytes(data, mip, info)
        except Exception:
            im, _info = blpread.read_bytes(data, 0, info)
            mip = 0
        out = _pixels(im, max_side, image_format)
        out.update(source_width=info['map_width'], source_height=info['map_height'], format=info['format'], mip=mip,
                   mips=sum(1 for s in info['sizes'] if s), alpha_bits=info['alpha_bits'])
        out['scaled'] = (out['width'], out['height']) != (info['map_width'], info['map_height'])
        return out
    if _webp(data):
        from doctor.models import webp_texture
        size = webp_texture.byte_size(data)
        if size and len(data) <= max_bytes:
            return {'data': _b64(data), 'mime': 'image/webp', 'width': size[0], 'height': size[1],
                    'source_width': size[0], 'source_height': size[1], 'scaled': False, 'format': 'WEBP'}
        out = _pixels(webp_texture.webp_image(data), max_side, image_format)
        out['format'] = 'WEBP'
        return out
    for magic, mime in IMAGE_MIME:
        if data.startswith(magic):
            im = Image.open(io.BytesIO(data))
            if len(data) <= max_bytes:
                return {'data': _b64(data), 'mime': mime, 'width': im.size[0], 'height': im.size[1],
                        'source_width': im.size[0], 'source_height': im.size[1], 'scaled': False,
                        'format': mime.split('/')[1].upper()}
            im.load()
            out = _pixels(im, max_side, image_format)
            out['format'] = mime.split('/')[1].upper()
            return out
    formats = {'.tga': ['TGA'], '.dds': ['DDS']}.get(ext) or (['DDS'] if data[:4] == b'DDS ' else ['TGA'])
    im = Image.open(io.BytesIO(data), formats=formats)
    im.load()
    out = _pixels(im, max_side, image_format)
    out['format'] = formats[0] + ('/' + im.mode if im.mode else '')
    return out


NODE_NAMES = {'BONE': 'bones', 'HELP': 'helpers', 'ATCH': 'attachments', 'CLID': 'collision shapes',
              'EVTS': 'event objects', 'LITE': 'lights', 'PREM': 'particle emitters', 'PRE2': 'particle emitters 2',
              'RIBB': 'ribbon emitters'}


def model_info(data, has_file=None):
    if data[:4] == b'MDLX':
        return _mdx_info(data, has_file)
    if data[:4] == b'MDXS':
        return _mdxs_info(data, has_file)
    return _mdl_info(data, has_file)


def _mdxs_info(data, has_file=None):
    import json
    info = {'format': 'MDXS', 'version': None, 'name': '', 'textures': [], 'sequences': [], 'geosets': 0,
            'vertices': 0, 'materials': 0, 'nodes': {}, 'chunks': ['glTF', 'JSON'], 'problem': None}
    try:
        if len(data) < 40:
            raise ValueError('MDXS shorter than its header')
        info['version'] = struct.unpack_from('<I', data, 4)[0]
        if data[20:24] == b'glTF' and data[36:40] == b'JSON':
            jlen = struct.unpack_from('<I', data, 32)[0]
            js = json.loads(data[40:40 + jlen].decode('utf-8'))
        else:
            p = data.find(b'JSON')
            if p < 0:
                raise ValueError('no JSON chunk')
            js = json.loads(data[p + 4:].decode('utf-8', 'ignore').split('\x00', 1)[0])
        meshes = js.get('meshes') or []
        accessors = js.get('accessors') or []
        verts = 0
        for m in meshes:
            for pr in m.get('primitives') or []:
                ai = (pr.get('attributes') or {}).get('POSITION')
                if isinstance(ai, int) and 0 <= ai < len(accessors):
                    verts += int(accessors[ai].get('count') or 0)
        info['geosets'] = len(meshes)
        info['vertices'] = verts
        info['materials'] = len(js.get('materials') or [])
        info['nodes'] = {'nodes': len(js.get('nodes') or []), 'skins': len(js.get('skins') or [])}
        for a in js.get('animations') or []:
            info['sequences'].append({'name': a.get('name') or '', 'start': 0, 'end': 0, 'looping': True})
        for img in js.get('images') or []:
            uri = img.get('uri')
            if uri:
                info['textures'].append(_texture(uri, 0, has_file))
        info['name'] = (js.get('scenes') or [{}])[0].get('name') or ''
    except Exception as e:
        info['problem'] = '%s: %s' % (type(e).__name__, e)
    return info


def _texture(path, rid, has_file):
    return {'path': path, 'replaceable_id': rid, 'in_map': bool(path) and bool(has_file and has_file(path))}


def _mdx_info(data, has_file):
    from doctor.models import mdx_anim
    from doctor.models import mdx_tex
    from doctor.models import mdxcheck
    from doctor.models import mdxnodes
    _chunks, problem = mdxcheck.walk_path(data)
    info = {'format': 'MDX', 'version': None, 'name': '', 'textures': [], 'sequences': [], 'geosets': 0,
            'vertices': 0, 'materials': 0, 'nodes': {}, 'chunks': [], 'problem': problem}
    end = len(data)
    for tag, off, n in mdx_tex.read_chunks(data, 4, end):
        info['chunks'].append(tag)
        n = min(n, end - off)
        try:
            if tag == 'VERS':
                info['version'] = struct.unpack_from('<I', data, off)[0]
            elif tag == 'MODL':
                info['name'] = mdx_tex.cstr(data[off:off + 80])
            elif tag == 'TEXS':
                info['textures'] = [
                    _texture(t['path'], t['repl'], has_file) for t in mdx_tex.read_textures(data, off, n)
                ]
            elif tag == 'SEQS':
                info['sequences'] = [{'name': s['fname'], 'start': s['begin'], 'end': s['end_pos'],
                                      'looping': not s['laco']} for s in mdx_anim.read_sequences(data, off, n)]
            elif tag == 'GEOS':
                geos = mdx_tex.read_geoset_materials(data, off, n)
                info['geosets'] = len(geos)
                info['vertices'] = sum(nv for _m, nv in geos)
            elif tag == 'MTLS':
                info['materials'] = len(mdx_tex.read_materials(data, off, n, info['version'] or 800))
            elif tag.encode('latin-1') in mdxnodes.NODE_CHUNKS:
                body = data[off:off + n]
                count = sum(1 for _e in mdxnodes.iter_entries(tag.encode('latin-1'), body))
                info['nodes'][NODE_NAMES.get(tag, tag)] = count
        except (struct.error, IndexError, ValueError) as e:
            info['problem'] = info['problem'] or '%s: %s' % (tag, e)
    return info


RX_MDL_TEXTURE = re.compile(r'Bitmap\s*\{([^{}]*)\}', re.S)
RX_MDL_SEQUENCE = re.compile(r'Anim\s+"([^"]*)"\s*\{((?:[^{}]|\{[^{}]*+\})*+)\}', re.S)
MDL_NODES = (('Bone', 'bones'), ('Helper', 'helpers'), ('Attachment', 'attachments'), ('CollisionShape',
             'collision shapes'), ('EventObject', 'event objects'), ('Light', 'lights'), ('ParticleEmitter',
             'particle emitters'), ('ParticleEmitter2', 'particle emitters 2'), ('RibbonEmitter', 'ribbon emitters'))


def _mdl_info(data, has_file):
    text = decode_text(data, len(data))['text']
    info = {'format': 'MDL', 'version': None, 'name': '', 'textures': [], 'sequences': [], 'geosets': 0,
            'vertices': 0, 'materials': 0, 'nodes': {}, 'chunks': [], 'problem': None}
    m = re.search(r'FormatVersion\s+(\d+)', text)
    info['version'] = int(m.group(1)) if m else None
    m = re.search(r'(?m)^Model\s+"([^"]*)"', text)
    info['name'] = m.group(1) if m else ''
    if not m:
        info['problem'] = 'no Model block: this is not an MDL model'
    for body in RX_MDL_TEXTURE.findall(text):
        image = re.search(r'Image\s+"([^"]*)"', body)
        rid = re.search(r'ReplaceableId\s+(\d+)', body)
        info['textures'].append(_texture(image.group(1) if image else '', int(rid.group(1)) if rid else 0, has_file))
    for name, body in RX_MDL_SEQUENCE.findall(text):
        interval = re.search(r'Interval\s*\{\s*(-?\d+)\s*,\s*(-?\d+)', body)
        info['sequences'].append({'name': name, 'start': int(interval.group(1)) if interval else 0,
                                  'end': int(interval.group(2)) if interval else 0,
                                  'looping': 'NonLooping' not in body})
    info['geosets'] = len(re.findall(r'(?m)^Geoset\s*\{', text))
    info['vertices'] = sum(int(x) for x in re.findall(r'(?m)^\s*Vertices\s+(\d+)\s*\{', text))
    m = re.search(r'(?m)^Materials\s+(\d+)', text)
    info['materials'] = int(m.group(1)) if m else 0
    for block, label in MDL_NODES:
        count = len(re.findall(r'(?m)^%s\s+"' % block, text))
        if count:
            info['nodes'][label] = count
    info['chunks'] = sorted(set(re.findall(r'(?m)^([A-Z][A-Za-z0-9]+)\b', text)))
    return info


def _content_kind(name, data):
    if name.startswith('#'):
        return _sniff(data)
    ext = os.path.splitext(name)[1].lower()
    kind = kind_of(name)
    if kind == 'image' and _webp(data):
        return kind, ext
    if kind == 'image' and ext in ('.blp', '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp') and \
            not data.startswith((b'BLP1', b'BLP2', b'BLX1') + tuple(m for m, _t in IMAGE_MIME)):
        return 'other', ext
    if kind == 'image' and ext == '.dds' and not data.startswith(b'DDS '):
        return 'other', ext
    if kind == 'image' and ext == '.tex' and tex_png(data) is None:
        return 'other', ext
    if kind == 'model' and ext == '.mdx' and not data.startswith(b'MDLX'):
        return 'other', ext
    if kind == 'model' and ext == '.mdxs' and not data.startswith(b'MDXS'):
        return 'other', ext
    if kind == 'sound' and not data.startswith(tuple(m for m, _e in SOUND_MAGIC)):
        return 'other', ext
    return kind, ext


def preview(path, name, max_bytes=PREVIEW_MAX, max_side=MAX_SIDE, image_format='rgba'):
    out = {'kind': None, 'name': name, 'size': None, 'block': None, 'error': None}
    try:
        a, _notes = _open(path)
        data, out['block'] = _read(a, name)
        data = _plain_model(path, _plain_mdx2(path, name, _plain_d7rs(path, name, data)))
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
        return out
    out['size'] = len(data)
    kind, ext = _content_kind(name, data)
    out['kind'] = kind
    try:
        if kind == 'image':
            out.update(_image(data, ext, max_bytes, max_side, image_format))
        elif kind in ('text', 'script'):
            out.update(decode_text(data, max_bytes, script=kind == 'script'))
            if kind == 'script':
                out['language'] = SCRIPT_EXT.get(ext, 'jass')
        elif kind == 'sound':
            mime = next((SOUND_MIME[e] for m, e in SOUND_MAGIC if data.startswith(m)), SOUND_MIME.get(ext))
            out.update(data=_b64(data[:max_bytes]), mime=mime, truncated=len(data) > max_bytes)
        elif kind == 'model':
            out['info'] = model_info(data, lambda p: _existe(a, p.replace('/', '\\')))
        else:
            out.update(_hex(data))
            out['kind'] = kind
    except Exception as e:
        out.update(_hex(data, 'cannot be shown as %s: %s' % (kind, _error(e))))
        out['wanted_kind'] = kind
    return out


RX_BAD_CHARS = re.compile(r'[<>:"|?*\x00-\x1f]')
RESERVED = frozenset(['CON', 'PRN', 'AUX', 'NUL'] + ['COM%d' % i for i in range(1, 10)] +
                     ['LPT%d' % i for i in range(1, 10)])


def safe_path(name, ext='.bin'):
    if name.startswith('#') and name[1:].isdigit():
        return os.path.join('unnamed', 'block_%06d%s' % (int(name[1:]), ext))
    parts = []
    for part in re.split(r'[\\/]+', name):
        part = RX_BAD_CHARS.sub('_', part).rstrip(' .')
        if not part or part in ('.', '..'):
            continue
        if part.split('.')[0].upper() in RESERVED:
            part = '_' + part
        parts.append(part)
    return os.path.join(*parts) if parts else '_'


writing_hook = None


def _writing(path):
    if writing_hook is not None:
        try:
            writing_hook(path)
        except Exception:
            pass


def _write(root, name, rel, data, overwrite, out, folders):
    target = os.path.abspath(os.path.join(root, rel))
    if os.path.commonpath([root, target]) != root:
        raise ValueError('the name leaves the folder')
    item = {'name': name, 'path': os.path.relpath(target, root), 'size': len(data)}
    if os.path.exists(target) and not overwrite:
        with open(target, 'rb') as f:
            (out['same'] if f.read() == data else out['exists']).append(item)
        return
    os.makedirs(os.path.dirname(target), exist_ok=True)
    part = target + '.part'
    _writing(part)
    try:
        with open(part, 'wb') as f:
            f.write(data)
        os.replace(part, target)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise
    finally:
        _writing(None)
    with open(target, 'rb') as f:
        if f.read() != data:
            raise IOError('the file on disk does not read back the same')
    out['written'].append(item)
    folder = os.path.dirname(item['path'])
    while folder and folder.lower() not in folders:
        folders[folder.lower()] = folder
        folder = os.path.dirname(folder)


def _new_report(out_dir):
    return {'out_dir': os.path.abspath(out_dir), 'written': [], 'same': [], 'exists': [], 'failed': [], 'folders': [],
            'error': None}


def extract(path, names, out_dir, progress=None, overwrite=False):
    say = progress or _quiet
    out = _new_report(out_dir)
    try:
        a, _notes = _open(path)
        root = os.path.abspath(out_dir)
        os.makedirs(root, exist_ok=True)
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
        return out
    folders = {}
    names = list(names)
    for k, name in enumerate(names):
        say('Extracting %d of %d' % (k + 1, len(names)))
        try:
            data, _bi = _read(a, name)
            ext = _sniff(data)[1] if name.startswith('#') else ''
            data = _plain_texture(name, _plain_model(path, _plain_mdx2(path, name, _plain_d7rs(
                path, name, data, out), out), out), out)
            _write(root, name, safe_path(name, ext), data, overwrite, out, folders)
        except (Exception, SystemExit) as e:
            out['failed'].append({'name': name, 'reason': _error(e)})
    out['folders'] = sorted(folders.values(), key=lambda f: (f.lower(), f))
    return out


RX_MDL_IMAGE = re.compile(r'\bImage\s+"([^"]+)"')
RX_MDL_EMITTED = re.compile(r'\bPath\s+"([^"]+\.md[lx])"', re.I)
EXTRACT_KINDS = ('image', 'model', 'sound', 'text', 'script', 'map data', 'other')


def mdxs_assets(model_name, names):
    model_name = str(model_name).replace('/', '\\')
    folder, base = model_name.rsplit('\\', 1) if '\\' in model_name else ('', model_name)
    stem = os.path.splitext(base)[0].lower()
    stems = set()
    texs = []
    for n in names or ():
        nn = str(n).replace('/', '\\')
        f2, b2 = nn.rsplit('\\', 1) if '\\' in nn else ('', nn)
        if f2.lower() != folder.lower():
            continue
        bl = b2.lower()
        if bl.endswith(('.mdxs', '.mdx', '.mdl')):
            stems.add(os.path.splitext(bl)[0])
        elif bl.endswith('.tex'):
            texs.append((nn, os.path.splitext(bl)[0]))
    other = sorted(stems - {stem}, key=len, reverse=True)
    out = []
    for nn, bst in texs:
        if (bst == stem or bst.startswith(stem + '_') or bst.startswith(stem + '-')
                or bst.startswith('texture_') or bst in ('white', 'palette')
                or not any(bst.startswith(o) for o in other)):
            out.append(nn)
    return out


def model_refs(data):
    if data[:4] == b'MDLX':
        from doctor.models import art_audit
        from doctor.models import mdxtex
        refs = list(mdxtex.mdx_textures(data)) + art_audit.emitters(data)
    elif data[:4] == b'MDXS':
        refs = []
    else:
        text = decode_text(data, len(data))['text']
        refs = RX_MDL_IMAGE.findall(text) + RX_MDL_EMITTED.findall(text)
    out = []
    for r in refs:
        r = re.sub(r'[\\/]+', r'\\', (r or '').strip().strip('"')).lstrip('\\')
        if r and r not in out:
            out.append(r)
    return out


def _resolve(a, ref, model_rel, by_base):
    cands = [ref]
    if ref.lower().endswith('.mdl'):
        cands.append(ref[:-4] + '.mdx')
    folder = os.path.dirname(model_rel)
    if folder and '\\' not in ref:
        cands += [folder.replace('/', '\\') + '\\' + c for c in list(cands)]
    for c in cands:
        if _existe(a, c):
            return c, safe_path(c)
    base_name = ref.rsplit('\\', 1)[-1]
    hits = by_base.get(base_name.upper()) or []
    if len(hits) == 1:
        return hits[0], os.path.join(folder, safe_path(base_name))
    return None


def _extract_source(path, out_dir, say, out, game_dir=None):
    from doctor.mpq import kk_ehta
    try:
        ehta = kk_ehta.is_map(path)
    except (Exception, SystemExit):
        ehta = False
    if ehta:
        try:
            s = kk_ehta.source(path, out_dir, log=say)
        except (Exception, SystemExit) as e:
            out['error'] = _error(e)
            return out
        out['written'] = [{'name': w.replace(os.sep, '\\'), 'path': w} for w in s['written']]
        out['total'] = len(out['written'])
        out['source'] = [x for x in kk_ehta.readme(s).splitlines() if x.strip()]
        return out
    from doctor.mpq import xm_source
    try:
        s = xm_source.extract(path, out_dir, log=say, game_dir=game_dir)
    except xm_source.SourceError as e:
        out['error'] = str(e)
        return out
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
        return out
    out['written'] = [{'name': w.replace(os.sep, '\\'), 'path': w} for w in s['written']]
    out['total'] = len(out['written'])
    out['source'] = [x for x in xm_source.readme(s).splitlines() if x.strip()]
    return out


def extract_all(path, out_dir, progress=None, kind=None, overwrite=False, game_dir=None):
    say = progress or _quiet
    out = _new_report(out_dir)
    out.update(kind=kind, total=0, models=0, textures=0, outside=[])
    if kind in ('all', ''):
        kind = None
    if kind == 'models':
        kind = 'model'
    if kind == 'source':
        return _extract_source(path, out_dir, say, out, game_dir)
    if kind is not None and kind not in EXTRACT_KINDS:
        out['error'] = 'unknown kind %r: models, source, %s' % (kind, ', '.join(EXTRACT_KINDS))
        return out
    listing = list_files(path, progress)
    if listing.get('error'):
        out['error'] = listing['error']
        return out
    try:
        a, _notes = _open(path)
        if _in_container(a):
            out['error'] = CAME_NOTE
            return out
        root = os.path.abspath(out_dir)
        os.makedirs(root, exist_ok=True)
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
        return out
    folders = {}
    items = [(f['name'], f['kind']) for f in listing['files']] + [(u['name'], u['kind']) for u in listing['unnamed']]
    if kind is not None:
        items = [x for x in items if x[1] == kind]
    out['total'] = len(items)
    by_base = {}
    for f in listing['files']:
        by_base.setdefault(f['name'].rsplit('\\', 1)[-1].upper(), []).append(f['name'])
    done = set()
    outside = set()
    queue = [name for name, _k in items]
    k = 0
    while queue:
        name = queue.pop(0)
        k += 1
        say('Extracting %d of %d' % (k, k + len(queue)))
        try:
            data, _bi = _read(a, name)
            rel = safe_path(name, _sniff(data)[1] if name.startswith('#') else '')
            if rel.upper() in done:
                continue
            done.add(rel.upper())
            data = _plain_texture(name, _plain_model(path, _plain_mdx2(path, name, _plain_d7rs(
                path, name, data, out), out), out), out)
            _write(root, name, rel, data, overwrite, out, folders)
        except (Exception, SystemExit) as e:
            out['failed'].append({'name': name, 'reason': _error(e)})
            continue
        if kind != 'model' or _content_kind(name, data)[0] != 'model':
            continue
        out['models'] += 1
        try:
            if data[:4] == b'MDXS':
                refs = mdxs_assets(name, [f['name'] for f in listing.get('files') or []]
                                   + [u['name'] for u in listing.get('unnamed') or []])
            else:
                refs = model_refs(data)
        except Exception:
            refs = []
        for ref in refs:
            got = _resolve(a, ref, rel, by_base)
            if got is None:
                outside.add(ref)
                continue
            ref_name, ref_rel = got
            if ref_rel.upper() in done:
                continue
            if os.path.splitext(ref_name)[1].lower() in MODEL_EXT:
                queue.append(ref_name)
                continue
            try:
                ref_data, _bi = _read(a, ref_name)
                done.add(ref_rel.upper())
                ref_data = _plain_texture(ref_name, _plain_mdx2(path, ref_name, _plain_d7rs(
                    path, ref_name, ref_data, out), out), out)
                _write(root, ref_name, ref_rel, ref_data, overwrite, out, folders)
                out['textures'] += 1
            except (Exception, SystemExit) as e:
                out['failed'].append({'name': ref_name, 'reason': _error(e)})
    out['outside'] = sorted(outside, key=lambda x: (x.lower(), x))
    out['folders'] = sorted(folders.values(), key=lambda f: (f.lower(), f))
    if kind is None and listing.get('hidden'):
        from doctor.mpq import kk_mpqpack
        say('Extracting the hidden files (KK virtual MPQ)')
        try:
            h = kk_mpqpack.extract(path, os.path.join(root, 'hidden'),
                                   names=[f['name'] for f in listing.get('files') or []])
            out['hidden'] = {'records': h['records'], 'named': h['named'], 'bytes': h['bytes'],
                             'folder': os.path.join(root, 'hidden')}
        except (Exception, SystemExit) as e:
            out['failed'].append({'name': 'hidden (KK virtual MPQ)', 'reason': _error(e)})
    return out


def _script_file(a):
    j_name = 'war3map.j' if a.find('war3map.j') else ('scripts\\war3map.j' if a.find('scripts\\war3map.j') else None)
    j = unprotect._read(a, 'war3map.j')
    if j is None:
        j = unprotect._read(a, 'scripts\\war3map.j')
    lua = a.find('war3map.lua')
    with unprotect.quiet():
        language = unprotect.language_from_w3i(unprotect._read(a, 'war3map.w3i'))
    if lua and (language == 1 or not j):
        return 'lua', 'war3map.lua', unprotect._read(a, 'war3map.lua'), '', None
    if j and unprotect.script_j2b(a, j):
        size = a.blocks[a.find(unprotect.J2B_FILE)[1]][2]
        return 'j2b', j_name, j, ('The real script is the compiled war3map.bin (%d bytes, encrypted bytecode); %s is '
                                  'the shell that loads it. Open in World Editor turns it back into JASS.'
                                  % (size, j_name)), {'name': unprotect.J2B_FILE, 'size': size}
    if j is not None and len(j) < 450 and (a.find('kkmap.jc') or a.find('kkmap.jc1')):
        from doctor.script import kkwe
        jc_nome = kkwe.file_in_map(a)
        try:
            loader = kkwe.is_loader(kkwe.bytecode(unprotect._read(a, jc_nome)))[0]
        except Exception:
            loader = False
        size = a.blocks[a.find(jc_nome)[1]][2]
        if loader:
            return 'none', j_name, j, ('The map is encrypted by the KK platform: kkmap.jc only loads the real map, '
                                       'which is outside the MPQ. There is no script to show.'), \
                {'name': jc_nome, 'size': size}
        return 'kkwe', j_name, j, ('The real script is the KKWE bytecode in kkmap.jc (%d bytes); %s is a stub. Open '
                                   'in World Editor turns it back into JASS.' % (size, j_name)), \
            {'name': jc_nome, 'size': size}
    if j:
        return 'jass', j_name, j, '', None
    if a.find('war3campaign.w3f'):
        return 'none', None, None, 'This is a campaign: each map inside it has its own script.', None
    return 'none', None, None, 'The map has no script (war3map.j, scripts\\war3map.j or war3map.lua).', None


def readable_script(a, path):
    language, _name, data, note, _compiled = _script_file(a)
    notes = [note] if note and language not in ('kkwe', 'j2b') else []
    if language in ('kkwe', 'j2b'):
        try:
            from doctor.fix import editor_prep
            text = editor_prep.decompiled_script(a, language, False, False)[0]
        except Exception as e:
            return language, None, ['The real script is compiled (%s) and could not be turned back into JASS to read '
                                    'it: %s' % (language, e)]
        notes.append('The real script is compiled (%s): it was turned back into JASS to read it (in memory, not '
                     'proven like Open in World Editor does).' % language)
        return 'jass', text.lstrip('﻿'), notes
    if language not in ('jass', 'lua') or not data:
        return language, None, notes
    text = data.decode('utf-8', 'surrogateescape').lstrip('﻿')
    if language == 'jass' and 'LoadStr(' in text:
        try:
            kk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'kk')
            from doctor.port import text_table
            if text_table.detect(text):
                with unprotect.quiet():
                    back, info = text_table.prepare(data.decode('latin-1'), path)
                if info:
                    text = back.encode('latin-1').decode('utf-8', 'surrogateescape').lstrip('﻿')
                    notes.append('The script keeps its texts in a table a platform DLL fills in while the game runs: '
                                 '%d texts and %d numbers were put back to read it.'
                                 % (info['str_swaps'], info['int_swaps']))
        except Exception as e:
            notes.append('The script keeps its texts in a table a platform DLL fills in, and they could not be read '
                         'back (%s: %s): its texts are missing here.' % (type(e).__name__, e))
    return language, text, notes


def loader_modules(a, text):
    try:
        from doctor.script import ydwe_lua
        entries = ydwe_lua.RX_EXEC.findall(text or '')
    except Exception:
        return {}, {}, []
    if not entries:
        return {}, {}, []
    kk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'kk')
    try:
        from doctor.port import ydwe_modules
        with unprotect.quiet():
            col = ydwe_modules.collect(a, entries, None, True)
    except Exception as e:
        return {}, {}, ['The script loads Lua modules (exec-lua: %s) that could not be read (%s: %s).'
                        % (', '.join(entries), type(e).__name__, e)]
    modules = dict((n, (m['forma'], m['data_bytes'])) for n, m in col['lua_modules'].items())
    notes = ['The script loads its game in Lua (exec-lua: %s): %d Lua modules were read too (the calls with fixed '
             'arguments; what a module computes at run time is not seen).' % (', '.join(entries), len(modules))]
    if col.get('ttp2'):
        notes.append('%d of them are encrypted (TTP2) and were decrypted with the key of the map\'s own loader to '
                     'read them.' % len(col['ttp2']))
    return modules, dict(col.get('file_set') or {}), notes


def script(path, max_bytes=SCRIPT_MAX):
    out = {'language': 'none', 'name': None, 'text': '', 'size': 0, 'encoding': None, 'truncated': False, 'note': '',
           'compiled': None, 'error': None}
    try:
        a, notes = _open(path)
        out['language'], out['name'], data, out['note'], out['compiled'] = _script_file(a)
        from doctor.data import map_formats
        layers = map_formats.locale_script_names(a.find)
        if layers:
            out['locale_scripts'] = sorted(layers.values())
            layer = ('This is the root script, which the classic game reads. Reforged runs the script of its own '
                     'language layer instead: the map has %d (%s); the Files tab extracts them.'
                     % (len(layers), ', '.join(sorted(layers))))
            out['note'] = ('%s %s' % (out['note'], layer)).strip()
        if data is not None:
            t = decode_text(data, max_bytes, script=True)
            out.update(text=t['text'], size=len(data), encoding=t['encoding'], line_endings=t['line_endings'],
                       truncated=t['truncated'], invalid=t['invalid'])
        if notes:
            out['note'] = ' '.join(notes + [out['note']]).strip()
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
    return out


def save_script(path, out_file):
    out = {'file': None, 'name': None, 'size': 0, 'language': 'none', 'error': None}
    part = out_file + '.part'
    try:
        a, _notes = _open(path)
        out['language'], out['name'], data, note, _compiled = _script_file(a)
        if data is None:
            out['error'] = note or 'The map has no script.'
            return out
        _writing(part)
        try:
            with open(part, 'wb') as f:
                f.write(data)
            with open(part, 'rb') as f:
                if f.read() != data:
                    raise IOError('the file on disk does not read back the same')
            os.replace(part, out_file)
        finally:
            if os.path.exists(part):
                os.remove(part)
            _writing(None)
        out.update(file=os.path.abspath(out_file), size=len(data))
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
    return out


WORLD_EDIT_STRINGS = 'war3.w3mod:_locales\\enus.w3mod:ui\\worldeditstrings.txt'
BRANCH_HEADINGS = {'IfThenElseMultiple': ('WESTRING_TRIGSUBFUNC_IFCONDITIONS', 'WESTRING_TRIGSUBFUNC_IFTHENACTIONS',
                                          'WESTRING_TRIGSUBFUNC_IFELSEACTIONS'),
                   'AndMultiple': ('WESTRING_TRIGSUBFUNC_ANDORCONDITIONS',),
                   'OrMultiple': ('WESTRING_TRIGSUBFUNC_ANDORCONDITIONS',)}
LOOP_HEADING = 'WESTRING_TRIGSUBFUNC_FORLOOPACTIONS'
FALLBACK_STRINGS = {'WESTRING_TRIGSUBFUNC_IFCONDITIONS': 'If - Conditions',
                    'WESTRING_TRIGSUBFUNC_IFTHENACTIONS': 'Then - Actions',
                    'WESTRING_TRIGSUBFUNC_IFELSEACTIONS': 'Else - Actions',
                    'WESTRING_TRIGSUBFUNC_ANDORCONDITIONS': 'Conditions', LOOP_HEADING: 'Loop - Actions'}
OBJECT_GLOBAL = re.compile(r'^gg_(unit|item|dest)_(.{4})_(\d+)$')
RX_TRIGSTR = re.compile(r'^TRIGSTR_0*(\d+)$')
_STRINGS = []


def editor_strings(td=None):
    if _STRINGS:
        return _STRINGS[0]
    from doctor.data import slk
    from doctor.triggers import triggerdata
    strings, raw = {}, None
    try:
        from doctor.data import casc_wc3
        casc = casc_wc3.CascWC3()
        try:
            strings = slk.parse_ini_bytes(casc.read_data(WORLD_EDIT_STRINGS)).get('WorldEditStrings', {})
            raw = casc.read_wc3(triggerdata.GAME_PATH)
        finally:
            casc.on_close()
    except Exception:
        pass
    if raw is None and os.path.isfile(triggerdata.DOCS_COPY):
        with open(triggerdata.DOCS_COPY, 'rb') as f:
            raw = f.read()
    hidden = {}
    if raw:
        for key, value in slk.parse_ini_bytes(raw).get('TriggerCategories', {}).items():
            fields = triggerdata._fields(value)
            hidden[key] = len(fields) > 2 and fields[2] == '1'
    _STRINGS.append((strings, hidden))
    return _STRINGS[0]


class _Display(object):
    def __init__(self, td, object_names, trigger_names, map_strings=None):
        self.td = td
        self.strings, self.hidden = editor_strings(td)
        self.objects = object_names or {}
        self.trigger_names = trigger_names
        self.map_strings = map_strings or {}
        self._layouts = {}

    def text(self, key):
        if not key:
            return ''
        if key.startswith('WESTRING_'):
            return self.strings.get(key) or FALLBACK_STRINGS.get(key) or key[9:].split('_')[-1].title()
        return key

    def function(self, kind, name):
        tables = [self.td.get(kind, name)] + [self.td.get(k, name) for k in (3, 2, 1, 0) if k != kind]
        return next((f for f in tables if f is not None), None)

    def line(self, f, top=True):
        tf = self.function(f.kind, f.name)
        if tf is None:
            return '%s(%s)' % (f.name, ', '.join(self.param(p, None) for p in f.params))
        from doctor.triggers import triggerdata
        spec = tf.meta.get('Parameters')
        layout = self._layouts.get(spec) if spec else []
        if layout is None:
            layout = self._layouts[spec] = triggerdata._fields(spec)
        if len(layout) > 1 and layout[0] == tf.display_name and not layout[0].startswith('~') and \
                any(x.startswith('~') for x in layout[1:]):
            layout = layout[1:]
        if not layout:
            layout = [tf.display_name or f.name]
        params, types = list(f.params), list(tf.arg_types)
        pieces, k = [], 0
        for piece in layout:
            if not piece.startswith('~'):
                pieces.append(piece)
                continue
            if k < len(params):
                pieces.append(self.param(params[k], types[k] if k < len(types) else None))
            else:
                pieces.append(piece[1:])
            k += 1
        if k < len(params):
            pieces.append(' ' + ', '.join(self.param(p, types[i + k] if i + k < len(types) else None)
                                          for i, p in enumerate(params[k:])))
        text = ''.join(pieces)
        category = tf.category
        if (top or tf.kind == 'action') and category and not self.hidden.get(category) and \
                category in self.td.categories:
            text = '%s - %s' % (self.text(self.td.categories[category][0]), text)
        return text

    def param(self, p, type_):
        from doctor.triggers import wtg
        if p is None:
            return ''
        if p.kind == wtg.PRESET:
            preset = self.td.presets.get(p.value)
            return self.text(preset.display) if preset is not None else p.value
        if p.kind == wtg.VARIABLE:
            text = self.variable(p.value)
            if p.index is not None:
                text += '[%s]' % self.param(p.index, 'integer')
            return text
        if p.kind == wtg.FUNCTION:
            return '(%s)' % self.line(p.function, top=False) if p.function is not None else p.value
        if p.kind == wtg.LITERAL:
            if type_ and type_ != 'string' and self.td.base_type(type_) == 'integer' and len(p.value) == 4 and \
                    type_ in self.td.types and type_ != 'integer':
                return self.objects.get(p.value, p.value)
            if type_ == 'boolean' and p.value in ('true', 'false'):
                return self.text('WESTRING_' + p.value.upper())
            m = RX_TRIGSTR.match(p.value)
            if m and int(m.group(1)) in self.map_strings:
                return self.map_strings[int(m.group(1))]
            return p.value
        return '(%s)' % (type_ or 'nothing')

    def variable(self, name):
        m = OBJECT_GLOBAL.match(name)
        if m:
            return '%s %s <gen>' % (self.objects.get(m.group(2), m.group(2)), m.group(3))
        if name.startswith('gg_trg_'):
            return '%s <gen>' % self.trigger_names.get(name[7:], name[7:].replace('_', ' '))
        for prefix in ('gg_rct_', 'gg_cam_', 'gg_snd_'):
            if name.startswith(prefix):
                return '%s <gen>' % name[len(prefix):].replace('_', ' ')
        return name

    def lines(self, functions, depth=0, out=None):
        from doctor.triggers import triggerdata
        out = [] if out is None else out
        for f in functions:
            out.append({'text': self.line(f), 'depth': depth, 'enabled': bool(f.enabled), 'function': f.name})
            branches = triggerdata.MULTIPLE.get(f.name)
            if branches is None and not f.children:
                continue
            branches = branches or ('action',)
            headings = BRANCH_HEADINGS.get(f.name) or (LOOP_HEADING,) * len(branches)
            for b in range(len(branches)):
                out.append({'text': self.text(headings[b]), 'depth': depth + 1, 'enabled': bool(f.enabled),
                            'function': None, 'heading': True})
                self.lines([c for c in f.children if (c.branch or 0) == b], depth + 2, out)
        return out


def _view(mt, texts, td, object_names, map_strings=None):
    from doctor.triggers import gui_render
    names = dict((gui_render.trigger_identifier(t.name), t.name) for t in mt.triggers)
    show = _Display(td, object_names, names, map_strings)
    categories, by_id = [], {}
    for c in mt.categories:
        item = {'name': c.name, 'comment': bool(c.is_comment), 'triggers': []}
        categories.append(item)
        by_id.setdefault(c.id, item)
    counts = {'triggers': 0, 'gui': 0, 'text': 0, 'comments': 0, 'disabled': 0, 'lines': 0}
    for i, t in enumerate(mt.triggers):
        text = texts[i] if i < len(texts) else None
        item = {'name': t.name, 'enabled': bool(t.enabled), 'description': t.description,
                'initially_off': bool(t.initially_off), 'run_on_init': bool(t.run_on_init)}
        if t.is_comment:
            item.update(kind='text', comment=True, text=t.description)
            counts['comments'] += 1
        elif t.is_text:
            item.update(kind='text', comment=False, text=(text or '').replace('\r\n', '\n'))
            counts['text'] += 1
        else:
            item.update(kind='gui', comment=False,
                        events=show.lines([f for f in t.functions if f.kind == 0]),
                        conditions=show.lines([f for f in t.functions if f.kind == 1]),
                        actions=show.lines([f for f in t.functions if f.kind == 2]))
            counts['gui'] += 1
            counts['lines'] += len(item['events']) + len(item['conditions']) + len(item['actions'])
        counts['triggers'] += 1
        counts['disabled'] += not t.enabled
        target = by_id.get(t.category_id)
        if target is None:
            target = {'name': 'Triggers', 'comment': False, 'triggers': []}
            categories.append(target)
            by_id[t.category_id] = target
        target['triggers'].append(item)
    variables = []
    for v in mt.variables:
        t = td.types.get(v.type)
        variables.append({'name': v.name, 'type': v.type, 'type_display': show.text(t.display) if t else v.type,
                          'array': bool(v.is_array), 'size': v.array_size if v.is_array else 1,
                          'initial': v.initial_value if v.initialized else ''})
    counts['variables'] = len(variables)
    counts['categories'] = len(categories)
    return categories, variables, counts


def _object_names(a):
    from doctor.data import object_names
    try:
        with unprotect.quiet():
            return object_names.names(lambda n: unprotect._read(a, n))
    except Exception:
        return {}


def _restore(a, language, raw, td, fit, object_names_):
    from doctor.fix import editor_prep
    from doctor.triggers import trigger_restore
    text = raw.decode('latin-1').replace('\r\n', '\n').replace('\r', '\n')
    bom = text.startswith('\xef\xbb\xbf')
    if bom:
        text = text[3:]
    files = None
    if fit:
        files = dict((n, unprotect._read(a, n)) for n in editor_prep.EDITOR_FILE_NAMES if a.find(n))
        files = dict((n, d) for n, d in files.items() if d is not None)
    with unprotect.quiet():
        if language == 'lua':
            res = trigger_restore.restore(raw[3:] if bom else raw, 'lua', td=td, editor_files=files)
        else:
            doo = unprotect._read(a, 'war3map.doo')
            text, standard, players = editor_prep.to_standard_script(
                text, unprotect._read(a, 'war3map.w3i'), _quiet, doo
            )
            res = trigger_restore.restore(text.encode('latin-1'), 'jass', td=td, editor_files=files, players=players,
                                          standard=standard, object_names=lambda: object_names_)
    return res, text


def _custom_script_alone(text, language):
    from doctor.fix import editor_prep
    try:
        if language == 'lua':
            return editor_prep.custom_script_lua(text)
        return editor_prep.custom_script(text)[0].replace('\r\n', '\n')
    except Exception:
        return text


def _cut(text, max_chars):
    text = text or ''
    return {'text': text[:max_chars], 'size': len(text), 'truncated': len(text) > max_chars}


def triggers(path, progress=None, fit=True, max_chars=SCRIPT_MAX):
    say = progress or _quiet
    started = time.time()
    out = {'source': 'none', 'reason': '', 'notes': [], 'language': None, 'categories': [], 'variables': [],
           'custom_script': None, 'counts': {}, 'restore': None, 'seconds': {}, 'error': None}
    try:
        say('Reading the map')
        a, notes = _open(path)
        out['notes'] = list(notes)
        say('Reading the trigger editor data')
        from doctor.triggers import triggerdata
        from doctor.triggers import wtg
        try:
            td = triggerdata.load()
        except Exception as e:
            out['reason'] = ("The trigger editor's data (TriggerData.txt) cannot be read: Warcraft III is not "
                             "installed or its files cannot be read (%s)." % _error(e))
            return out
        if 'cannot be read' in (td.source or ''):
            out['notes'].append("Warcraft III's files cannot be read: the archive's copy of TriggerData.txt is used.")
        language, _name, raw, script_note, _compiled = _script_file(a)
        out['language'] = language
        mt = texts = header = None
        wtg_b, wct_b = unprotect._read(a, 'war3map.wtg'), unprotect._read(a, 'war3map.wct')
        if wtg_b and wct_b:
            say('Reading the map triggers')
            try:
                mt, ct = wtg.read_wtg(wtg_b, td), wtg.read_wct(wct_b)
                if mt.sub_version is not None:
                    ct = wtg.to_classic_wct(ct, mt)
                    mt = wtg.to_classic(mt)
                texts, header = wtg.trigger_texts(mt, ct), ct.header
                out['source'] = 'map'
            except Exception as e:
                mt = None
                out['notes'].append("The map's own trigger files cannot be read by the World Editor 3.0 (%s): Open in "
                                    "World Editor rebuilds them from the script." % _error(e)[:200])
        out['seconds']['read'] = round(time.time() - started, 2)
        objects = None
        if mt is None:
            if language in ('kkwe', 'j2b'):
                out['reason'] = ('The script is compiled (%s): Open in World Editor turns it back into JASS first; the '
                                 'triggers can be shown from that map.' % ('KKWE bytecode' if language == 'kkwe' else
                                                                          'j2b bytecode'))
                return out
            if language == 'none' or raw is None:
                out['reason'] = script_note or 'The map has no script to restore triggers from.'
                return out
            say('Reading the object names')
            objects = _object_names(a)
            say('Restoring the triggers from the script')
            t0 = time.time()
            res, text = _restore(a, language, raw, td, fit, objects)
            out['seconds']['restore'] = round(time.time() - t0, 2)
            from doctor.triggers import trigger_restore
            ok, reason, _w, _c, _h, rep, proofs, summary = trigger_restore.outcome(res)
            out['restore'] = {'ok': ok, 'reason': reason, 'gui': rep.get('gui', 0), 'text': len(rep.get('text', ())),
                              'gui_clean': rep.get('gui_clean', 0), 'variables': rep.get('variables', 0),
                              'failed_proofs': sorted(k for k, v in proofs.items() if not v), 'summary': summary}
            if reason or not ok:
                out['reason'] = ('No trigger can be restored from the script (%s): Open in World Editor puts the whole '
                                 'script in the custom script.' % reason if reason else
                                 'The restored triggers did not pass every proof (%s): Open in World Editor puts the '
                                 'whole script in the custom script.' % ', '.join(out['restore']['failed_proofs']))
                out['custom_script'] = _cut(_custom_script_alone(text, language), max_chars)
                return out
            mt = res.triggers
            ct = wtg.read_wct(res.wct)
            texts, header = list(ct.texts), res.header
            out['source'] = 'restored'
        say('Building the trigger lines')
        t0 = time.time()
        if objects is None:
            objects = _object_names(a)
        from doctor.data import object_names
        wts = object_names.strings(unprotect._read(a, 'war3map.wts'))
        out['categories'], out['variables'], out['counts'] = _view(mt, texts, td, objects, wts)
        out['custom_script'] = _cut((header or '').replace('\r\n', '\n'), max_chars)
        out['seconds']['display'] = round(time.time() - t0, 2)
    except (Exception, SystemExit) as e:
        out['error'] = _error(e)
        out['source'] = 'none'
    finally:
        out['seconds']['total'] = round(time.time() - started, 2)
    return out
