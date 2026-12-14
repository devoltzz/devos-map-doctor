# The japi of the YDWE Lua engine DLL as a map calls it (a wrapper per function that writes the signature into a hashtable): the port gives each one a body in the layer.
import glob
import os

from doctor.port import fast_rx as re


HERE = os.path.dirname(os.path.abspath(__file__))
RX_SIGNATURE = re.compile(r'(?m)^[ \t]*function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]+returns[ \t]+(\w+)')

RX_FUNCTION = re.compile(
    r'(?ms)^function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]+returns[ \t]+(\w+)[ \t]*\r?\n(.*?)^endfunction[ \t]*\r?\n'
)
RX_DISPATCH = re.compile(r'\bcall[ \t]+UnitId[ \t]*\([ \t]*\(?[ \t]*"(\w+)"[ \t]*\)?[ \t]*\)')
RX_LINE_OK = re.compile(
    r'^[ \t]*(?:call[ \t]+Save(?:Str|Integer|Real|Boolean)[ \t]*\([ \t]*(\w+)[ \t]*,'
    r'|call[ \t]+UnitId[ \t]*\(|return[ \t]+(?:\(?[ \t]*)?(?:Load(?:Str|Integer|Real|Boolean)[ \t]*\([ \t]*(\w+)'
    r'|[\w.]+[ \t]*$|true|false|0|null)|$)'
)
RX_HT = re.compile(r'(?m)^[ \t]*hashtable[ \t]+(\w+)[ \t]*=[ \t]*InitHashtable\s*\(\s*\)')
RX_NATIVE_AI = re.compile(
    r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+(GetUnitGoldCost|TeleportCaptain|SetHeroLevels)\b[^\n]*\n'
)
RX_GOLD = re.compile(r'\bGetUnitGoldCost[ \t]*\(')
RX_TELEPORT = re.compile(r'\bTeleportCaptain[ \t]*\(([^,()]*(?:\([^()]*\)[^,()]*)*),[ \t]*(?:\.0|0\.0?|0)[ \t]*\)')
RX_SETHERO = re.compile(r'(?m)^[ \t]*call[ \t]+SetHeroLevels[ \t]*\([^\n]*\)[ \t]*\r?\n')
RX_FIRST_FUNCTION_x = re.compile(r'(?m)^function[ \t]')


def _is_wrapper(fname, body, ht):
    tgt = RX_DISPATCH.findall(body)
    if tgt != [fname]:
        return False
    for ln in body.splitlines():
        m = RX_LINE_OK.match(ln)
        if not m:
            return False
        used = m.group(1) or m.group(2)
        if used and used != ht:
            return False
    return True


def _type_of_nodes(args):
    args = args.strip()
    return tuple(a.split()[0] for a in args.split(',')) if args and args != 'nothing' else ()


def layer_signatures(folder=None):
    out = {}
    for f in sorted(glob.glob(os.path.join(folder or os.path.join(HERE, 'compat'), '*.j'))):
        with open(f, encoding='utf-8', errors='replace') as h:
            for m in RX_SIGNATURE.finditer(h.read()):
                out.setdefault(m.group(1), (_type_of_nodes(m.group(2)), m.group(3)))
    return out


def detect(body_text):
    hts = set(RX_HT.findall(body_text))
    if not hts:
        return None
    for m in RX_FUNCTION.finditer(body_text):
        in_use = _wrapper_names(m.group(1), m.group(4))
        if in_use is None:
            continue
        for ht in hts:
            if in_use <= {ht}:
                return ht
    return None


def _wrapper_names(fname, body):
    if RX_DISPATCH.findall(body) != [fname]:
        return None
    in_use = set()
    for ln in body.splitlines():
        m = RX_LINE_OK.match(ln)
        if not m:
            return None
        used = m.group(1) or m.group(2)
        if used:
            in_use.add(used)
    return in_use


def prepare(body_text, layer=None):
    ht = detect(body_text)
    if not ht:
        return body_text, None
    layer = layer_signatures() if layer is None else layer

    def equal(fname, args, ret):
        return fname in layer and layer[fname] == (_type_of_nodes(args), ret)
    replaced, kept, natives = [], [], []

    def swap(m):
        fname, args, ret, body = m.group(1), m.group(2), m.group(3), m.group(4)
        if not _is_wrapper(fname, body, ht):
            return m.group(0)
        if not equal(fname, args, ret):
            kept.append(fname)
            return m.group(0)
        replaced.append(fname)
        natives.append('native %s takes %s returns %s\n' % (fname, args.strip(), ret))
        return ''
    new = RX_FUNCTION.sub(swap, body_text)
    damage = {}
    for fname, rx in (('EXGetEventDamageData', RX_FUNCTION), ('EXSetEventDamage', RX_FUNCTION)):
        if fname not in layer:
            continue
        for m in rx.finditer(new):
            if m.group(1) != fname:
                continue
            body = m.group(4)
            if not equal(fname, m.group(2), m.group(3)):
                continue
            if (fname == 'EXGetEventDamageData' and RX_GOLD.search(body)) or \
                    (fname == 'EXSetEventDamage' and 'TeleportCaptain' in body):
                damage[fname] = m
    for fname in sorted(damage, key=lambda n: -damage[n].start()):
        m = damage[fname]
        new = new[:m.start()] + new[m.end():]
        natives.append('native %s takes %s returns %s\n' % (fname, m.group(2).strip(), m.group(3)))
        replaced.append(fname)
    n_gold = n_tele = 0
    if 'EXGetEventDamageData' in layer and ('EXGetEventDamageData' in damage or
                                            not re.search(r'(?m)^function[ \t]+EXGetEventDamageData\b', new)):
        new, n_gold = RX_GOLD.subn('EXGetEventDamageData(', new)
    if 'EXSetEventDamage' in layer and ('EXSetEventDamage' in damage or
                                        not re.search(r'(?m)^function[ \t]+EXSetEventDamage\b', new)):
        new, n_tele = RX_TELEPORT.subn(lambda m: 'EXSetEventDamage(%s)' % m.group(1).strip(), new)
    new, n_sethero = RX_SETHERO.subn('', new)
    removed = []

    def left_out(m):
        fname = m.group(1)
        if re.search(r'\b%s\b' % fname, new[:m.start()] + new[m.end():]):
            return m.group(0)
        removed.append(fname)
        return ''
    new = RX_NATIVE_AI.sub(left_out, new)
    existing = set(re.findall(r'(?m)^[ \t]*(?:constant[ \t]+)?native[ \t]+(\w+)', new))
    natives = [n for n in natives if n.split()[1] not in existing]
    m = RX_FIRST_FUNCTION_x.search(new)
    if natives and m:
        new = new[:m.start()] + ''.join(natives) + new[m.start():]
    info = {'hashtable': ht, 'natives': sorted(replaced), 'kept': sorted(kept), 'gold': n_gold,
            'teleport': n_tele, 'sethero': n_sethero, 'ai_natives_removed': sorted(removed)}
    return new, info
