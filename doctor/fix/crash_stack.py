# Reads the stack of a Reforged crash report against the installed game of the same build: the function of each address and its class (C++ RTTI), without running anything.
import bisect
import os
import re
import struct


EXE_REL_PATH = os.path.join('_retail_', 'x86_64', 'Warcraft III.exe')


def _default_exe():
    try:
        from doctor.data import casc_wc3
        return os.path.join(casc_wc3.DEFAULT_GAME, EXE_REL_PATH)
    except Exception:
        return os.path.join(r'C:\Program Files (x86)\Warcraft III', EXE_REL_PATH)


def read_crash(body_text):
    m = re.search(r'DBG-MODULE<([0-9A-Fa-f]+) ([0-9A-Fa-f]+) "Warcraft III\.exe".*? (\d+)>', body_text)
    if not m:
        raise ValueError('the Crash.txt has no DBG-MODULE line of the Warcraft III.exe')
    base, sz, ts = int(m.group(1), 16), int(m.group(2), 16), int(m.group(3))
    addresses = []
    rip = re.search(r'RIP:0x([0-9a-fA-F]+)', body_text)
    if rip:
        addresses.append(int(rip.group(1), 16))
    pieces = body_text.split('<Exception.Assertion:>')
    block_entry = pieces[1].split('<:Exception.Assertion>')[0] if len(pieces) > 1 else body_text
    for a in re.findall(r'DBG-ADDR<([0-9A-Fa-f]+)>\("Warcraft III\.exe"\)', block_entry):
        addresses.append(int(a, 16))
    return base, sz, ts, addresses


def _header(file_path):
    with open(file_path, 'rb') as fh:
        h = fh.read(4096)
    if h[:2] != b'MZ':
        raise ValueError('not a Windows executable')
    pe = struct.unpack_from('<I', h, 0x3C)[0]
    if h[pe:pe + 4] != b'PE\0\0':
        raise ValueError('not a Windows executable')
    nsec, ts = struct.unpack_from('<HI', h, pe + 6)
    opt_tam = struct.unpack_from('<H', h, pe + 20)[0]
    opt = pe + 24
    if struct.unpack_from('<H', h, opt)[0] != 0x20B:
        raise ValueError('not a 64-bit executable')
    base = struct.unpack_from('<Q', h, opt + 24)[0]
    byte_size = struct.unpack_from('<I', h, opt + 56)[0]
    sections = []
    for k in range(nsec):
        o = opt + opt_tam + 40 * k
        fname = h[o:o + 8].rstrip(b'\0').decode('latin-1')
        vs, current_val, raw, ptr = struct.unpack_from('<IIII', h, o + 8)
        sections.append((fname, current_val, vs, raw, ptr))
    return {'byte_size': byte_size, 'ts': ts, 'base': base, 'sections': sections}


class Exe(object):
    def __init__(self, file_path):
        header = _header(file_path)
        self.byte_size, self.ts, ib = header['byte_size'], header['ts'], header['base']
        img = bytearray(self.byte_size)
        with open(file_path, 'rb') as fh:
            for _name, current_val, vs, raw, ptr in header['sections']:
                fh.seek(ptr)
                data_bytes = fh.read(min(raw, vs or raw, max(0, self.byte_size - current_val)))
                img[current_val:current_val + len(data_bytes)] = data_bytes
        img = bytes(img)
        secs = dict((n, (current_val, vs)) for n, current_val, vs, _r, _p in header['sections'])
        pa, ps = secs['.pdata']
        funcs = []
        for i in range(pa, pa + ps - 11, 12):
            b, e, _u = struct.unpack_from('<III', img, i)
            if b == 0:
                break
            funcs.append((b, e))
        funcs.sort()
        self.funcs, self.starts = funcs, [f[0] for f in funcs]
        ra, rs = secs['.rdata']
        ta, ts_ = secs['.text']
        classes = {}
        for off in range(ra, ra + rs - 8, 8):
            col = struct.unpack_from('<Q', img, off)[0] - ib
            if not (ra <= col < ra + rs - 24):
                continue
            sig, _o1, _o2, td, _chd, pself = struct.unpack_from('<IIIIII', img, col)
            if sig != 1 or pself != col or not (0 < td < len(img) - 16):
                continue
            fname = img[td + 16: td + 216].split(b'\0')[0].decode('latin-1')
            if not fname.startswith('.?A'):
                continue
            vt = off + 8
            for k in range(400):
                p = struct.unpack_from('<Q', img, vt + 8 * k)[0] - ib
                if not (ta <= p < ta + ts_):
                    break
                classes.setdefault(p, set()).add((fname, k))
        self.classes, self.vtable_starts = classes, sorted(classes)

    def function(self, rva):
        i = bisect.bisect_right(self.starts, rva) - 1
        if i >= 0 and self.funcs[i][0] <= rva < self.funcs[i][1]:
            return self.funcs[i]
        return None

    def near_classes(self, begin, n=1):
        i = bisect.bisect_left(self.vtable_starts, begin)
        out = []
        for j in range(i - n, i + n):
            if 0 <= j < len(self.vtable_starts):
                v = self.vtable_starts[j]
                out.append((sorted(set(x[0] for x in self.classes[v])), v - begin))
        return out


def classe(fname):
    if not fname.startswith('.?A') or '?$' in fname:
        return fname
    pieces = [x for x in fname[4:].split('@') if x]
    return '::'.join(reversed(pieces)) or fname


def frames(body_text, exe, n_near=1):
    base, _size, _ts, addresses = read_crash(body_text)
    out = []
    for n, a in enumerate(addresses):
        rva = a - base
        f = exe.function(rva) if 0 <= rva < exe.byte_size else None
        q = {'n': n, 'rva': rva, 'func': f, 'virtual': [], 'near_classes': []}
        if f:
            c = exe.classes.get(f[0])
            if c:
                q['virtual'] = [(classe(x[0]), x[1]) for x in sorted(c)[:3]]
            else:
                q['near_classes'] = [
                    ([classe(x) for x in name_list[:2]], d) for name_list, d in exe.near_classes(f[0], n_near)
                ]
        out.append(q)
    return out


def line_en(q):
    s = '#%02d %s rva 0x%07x' % (q['n'], 'RIP' if q['n'] == 0 else '   ', q['rva'])
    if not q['func']:
        return s + '  (outside the functions the exe lists)'
    f = q['func']
    s += '  function 0x%07x+0x%x' % (f[0], q['rva'] - f[0])
    if q['virtual']:
        return s + '  virtual method of ' + ', '.join('%s[%d]' % x for x in q['virtual'])
    return (
        s
        + '  near the code of '
        + ' | '.join('%s (%+#x)' % (', '.join(name_list), d) for name_list, d in q['near_classes'])
    )


def resolve(body_text, file_path=None, out_limit=40):
    file_path = file_path or _default_exe()
    out = {'ok': False, 'code': None, 'why': None, 'exe': file_path, 'frames': []}

    def refuse(code, why):
        out['code'], out['why'] = code, why
        return out
    try:
        _base, sz, ts, addresses = read_crash(body_text)
    except ValueError:
        return refuse('no_module', 'the report has no module line for Warcraft III.exe')
    if not addresses:
        return refuse('no_address', 'the report lists no address inside Warcraft III.exe')
    if not os.path.isfile(file_path):
        return refuse('no_exe', 'the game\'s Warcraft III.exe was not found (%s)' % file_path)
    try:
        header = _header(file_path)
    except (OSError, ValueError, struct.error) as e:
        return refuse('unreadable', 'the installed Warcraft III.exe could not be read (%s)' % e)
    if (header['byte_size'], header['ts']) != (sz, ts):
        return refuse('other_build', 'the installed game is another build than the one that crashed (the exe\'s image '
                      'size and timestamp differ: %x/%d in the report, %x/%d installed); the addresses only mean '
                      'something in the same build' % (sz, ts, header['byte_size'], header['ts']))
    try:
        exe = Exe(file_path)
        out['frames'] = [line_en(q) for q in frames(body_text, exe)[:out_limit]]
    except (OSError, ValueError, KeyError, struct.error) as e:
        return refuse('unreadable', 'the installed Warcraft III.exe could not be read (%s: %s)' % (type(e).__name__, e))
    out['ok'] = True
    return out
