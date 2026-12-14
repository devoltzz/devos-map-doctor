# Reads a precompiled Lua 5.3 chunk: its functions, constants and instructions.
import struct


SIGNATURE = b'\x1bLua'


class Reader(object):
    def __init__(self, data):
        if data[:4] != SIGNATURE or len(data) < 18 or data[4] != 0x53:
            raise ValueError('not a Lua 5.3 chunk (%r)' % data[:6])
        self.d = data
        self.sint, self.ssize, self.sinstr, self.sinteger, self.snumber = data[12:17]
        if self.sint != 4 or self.ssize not in (4, 8) or self.sinstr != 4 or self.sinteger not in (4, 8) \
                or self.snumber not in (4, 8):
            raise ValueError('not a Lua 5.3 chunk this reads (sizes %d/%d/%d/%d/%d)'
                             % (self.sint, self.ssize, self.sinstr, self.sinteger, self.snumber))
        self.i = 17 + self.sinteger + self.snumber + 1
        self.depth = 0

    def count(self):
        n = self.int()
        if n < 0 or n > len(self.d) - self.i:
            raise ValueError('count %d at byte %d past the end of the chunk' % (n, self.i))
        return n

    def byte(self):
        return self.raw(1)[0]

    def raw(self, n):
        if self.i + n > len(self.d):
            raise ValueError('the chunk ends early (%d of %d)' % (self.i + n, len(self.d)))
        v = self.d[self.i:self.i + n]
        self.i += n
        return v

    def int(self):
        return int.from_bytes(self.raw(self.sint), 'little', signed=True)

    def size(self):
        return int.from_bytes(self.raw(self.ssize), 'little')

    def string(self):
        n = self.byte()
        if n == 0:
            return None
        if n == 0xFF:
            n = self.size()
            if n == 0:
                raise ValueError('a long string of size 0 at byte %d' % self.i)
        return self.raw(n - 1)

    def _words(self, n, kind):
        end = self.i + 4 * n
        if end > len(self.d):
            return [int.from_bytes(self.raw(4), 'little', signed=kind == 'i') for _ in range(n)]
        v = list(struct.unpack_from('<%d%s' % (n, kind), self.d, self.i))
        self.i = end
        return v

    def function(self, parent_source=None):
        self.depth += 1
        if self.depth > 200:
            raise ValueError('more than 200 nested functions')
        try:
            return self._function(parent_source)
        finally:
            self.depth -= 1

    def _function(self, parent_source=None):
        f = {'source': self.string() or parent_source}
        f['line'], f['lastline'] = self.int(), self.int()
        f['params'], f['vararg'], f['stack'] = self.byte(), self.byte(), self.byte()
        n = self.count()
        f['code_offset'] = self.i
        f['code'] = self._words(n, 'I')
        consts = []
        for _ in range(self.count()):
            d, i = self.d, self.i
            t = d[i] if i + 1 < len(d) else 0
            if t in (4, 0x14) and 0 < d[i + 1] < 0xFF and i + 1 + d[i + 1] <= len(d):
                self.i = i + 1 + d[i + 1]
                consts.append(d[i + 2:self.i])
                continue
            if t == 0x13 and i + 1 + self.sinteger <= len(d):
                self.i = i + 1 + self.sinteger
                consts.append(int.from_bytes(d[i + 1:self.i], 'little', signed=True))
                continue
            t = self.byte()
            if t == 0:
                consts.append(None)
            elif t == 1:
                consts.append(bool(self.byte()))
            elif t == 3:
                consts.append(struct.unpack('<d', self.raw(8))[0])
            elif t == 0x13:
                consts.append(int.from_bytes(self.raw(self.sinteger), 'little', signed=True))
            elif t in (4, 0x14):
                consts.append(self.string())
            else:
                raise ValueError('constant of type %d at byte %d' % (t, self.i))
        f['consts'] = consts
        f['upvals'] = [(self.byte(), self.byte()) for _ in range(self.count())]
        f['protos'] = [self.function(f['source']) for _ in range(self.count())]
        f['lineinfo'] = self._words(self.count(), 'i')
        f['locvars'] = [(self.string(), self.int(), self.int()) for _ in range(self.count())]
        f['upnames'] = [self.string() for _ in range(self.count())]
        return f


def load(data):
    r = Reader(data)
    f = r.function()
    return f, r.i == len(data)


def walk(f):
    yield f
    for p in f['protos']:
        yield from walk(p)


def strings(f):
    return [c for g in walk(f) for c in g['consts'] if isinstance(c, bytes)]
