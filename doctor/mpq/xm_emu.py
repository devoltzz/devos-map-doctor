# Runs the start-up of the xmload DLL under CPU emulation (never natively) to read the table of the natives it registers.
import collections
import os
import re
import struct
import time


GAME_BUILD = b'Warcraft III (build 52240)'
STUB = 0x7E000000
HEAP = 0x20000000
HEAP_SIZE = 0x10000000
STACK = 0x00100000
STACK_SIZE = 0x00800000
TEB = 0x7FFD0000
GDT = 0x00010000
SENTINEL = STUB + 0xFFFF0
MEMSEARCH_SIGS = ((bytes.fromhex('558bec8b450c53568bda578bf92bd83b'), False),
                  (bytes.fromhex('558bec8b450c538bda2bd856573bcb7362'), True))


class EmuError(Exception):
    pass


def _need():
    try:
        import pefile
    except ImportError as e:
        raise EmuError('the emulation needs the Python modules unicorn and pefile (%s)' % e)


def game_files(game_dir):
    if not game_dir or not os.path.isdir(game_dir):
        raise EmuError('no Warcraft III 1.27a folder given (--game=<folder with game.dll and Storm.dll>)')
    found = {f.lower(): os.path.join(game_dir, f) for f in os.listdir(game_dir)}
    g, s = found.get('game.dll'), found.get('storm.dll')
    if not g or not s:
        raise EmuError('%s has no game.dll and Storm.dll' % game_dir)
    with open(g, 'rb') as f:
        if GAME_BUILD not in f.read():
            raise EmuError('%s is not the game.dll of 1.27a (build 52240), the version the DLL checks' % g)
    return g, s


class _Emu:
    def __init__(self, dll, read_file, game_path, storm_path, log):
        import pefile
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_ALL, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
        from unicorn import x86_const as X
        from doctor.mpq import xm_emu_pops
        self.X = X
        self.log = log or (lambda *a: None)
        self.read_file = read_file
        self.pops = xm_emu_pops.POPS
        pe = pefile.PE(data=dll)
        self.pe = pe
        self.base = pe.OPTIONAL_HEADER.ImageBase
        img = bytearray(pe.get_memory_mapped_image())
        self.size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_32)
        for a, n in ((self.base, self.size), (STUB, 0x100000), (HEAP, HEAP_SIZE), (STACK, STACK_SIZE),
                     (TEB, 0x10000), (GDT, 0x1000)):
            mu.mem_map(a, n, UC_PROT_ALL)
        self.stubs, self.calls, self.events = {}, collections.Counter(), []
        k = 0
        for imp in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
            dname = imp.dll.decode().lower()
            for s in imp.imports:
                a = STUB + 16 * k
                k += 1
                self.stubs[a] = (dname, s.name.decode() if s.name else '#%d' % s.ordinal)
                struct.pack_into('<I', img, s.address - self.base, a)
        mu.mem_write(STUB, b'\xc3' * 0x100000)
        mu.mem_write(self.base, bytes(img))
        self.img = bytes(img)
        self.heap_top = HEAP + 0x1000
        self.mods = {}
        for path, key in ((game_path, 'game.dll'), (storm_path, 'storm.dll')):
            p = pefile.PE(path, fast_load=True)
            p.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
            b, n = p.OPTIONAL_HEADER.ImageBase, (p.OPTIONAL_HEADER.SizeOfImage + 0xFFFF) & ~0xFFFF
            mu.mem_map(b, n, UC_PROT_ALL)
            mu.mem_write(b, p.get_memory_mapped_image())
            ex = {}
            if hasattr(p, 'DIRECTORY_ENTRY_EXPORT'):
                ex = {'#%d' % e.ordinal: b + e.address for e in p.DIRECTORY_ENTRY_EXPORT.symbols}
            self.mods[key] = (b, n, ex)
            mu.hook_add(UC_HOOK_CODE, self._on_foreign, begin=b, end=b + n - 1)
        self.handles = {'game.dll': self.mods['game.dll'][0], 'storm.dll': self.mods['storm.dll'][0]}
        self._teb()
        mu.hook_add(UC_HOOK_CODE, self._on_stub, begin=STUB, end=STUB + 0x100000 - 1)
        mu.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)
        for sig, cstart in MEMSEARCH_SIGS:
            i = self.img.find(sig)
            if i > 0 and self.img.count(sig) == 1:
                mu.hook_add(UC_HOOK_CODE, (lambda c: lambda uc, a, s, u: self._memsearch(c))(cstart),
                            begin=self.base + i, end=self.base + i)
        self.state = {}
        self.unmapped = 0
        self.failed_init = []
        self.files = []
        self.foreign = collections.Counter()
        self.patches = 0
        self.unknown = collections.Counter()
        self.handlers = _handlers(self)

    def rd(self, a, n=4):
        return bytes(self.mu.mem_read(a, n))

    def u32(self, a):
        return struct.unpack('<I', self.rd(a))[0]

    def w(self, a, data):
        self.mu.mem_write(a, data)

    def cstr(self, a, wide=False, lim=8192):
        if not a:
            return None
        out = bytearray()
        step = 2 if wide else 1
        for i in range(0, lim, step):
            c = self.rd(a + i, step)
            if c == bytes(step):
                break
            out += c
        return out.decode('utf-16-le' if wide else 'latin1', 'replace')

    def arg(self, i):
        return self.u32(self.mu.reg_read(self.X.UC_X86_REG_ESP) + 4 + 4 * i)

    def alloc(self, n):
        n = (max(n, 1) + 15) & ~15
        a = self.heap_top
        self.heap_top += n + 16
        if self.heap_top > HEAP + HEAP_SIZE:
            raise EmuError('the emulated heap is full')
        return a

    def _teb(self):
        X, mu = self.X, self.mu
        pe = self.pe
        tls_block = self.alloc(0x10000)
        if hasattr(pe, 'DIRECTORY_ENTRY_TLS'):
            t = pe.DIRECTORY_ENTRY_TLS.struct
            self.w(tls_block, self.rd(t.StartAddressOfRawData, t.EndAddressOfRawData - t.StartAddressOfRawData))
            self.w(t.AddressOfIndex, b'\0' * 4)
        tls_array = self.alloc(0x100)
        self.w(tls_array, struct.pack('<I', tls_block))
        teb = bytearray(0x1000)
        struct.pack_into('<IIII', teb, 0, 0xFFFFFFFF, STACK + STACK_SIZE, STACK, 0)
        struct.pack_into('<I', teb, 0x18, TEB)
        struct.pack_into('<II', teb, 0x20, 1234, 5678)
        struct.pack_into('<I', teb, 0x2C, tls_array)
        struct.pack_into('<I', teb, 0x30, TEB + 0x2000)
        self.w(TEB, bytes(teb))

        def desc(base, limit, access, flags):
            d = (limit & 0xFFFF) | ((base & 0xFFFFFF) << 16) | ((access & 0xFF) << 40) | (((limit >> 16) & 0xF) << 48)
            return struct.pack('<Q', d | ((flags & 0xF) << 52) | (((base >> 24) & 0xFF) << 56))
        self.w(GDT + 8, desc(0, 0xFFFFF, 0x9A, 0xC))
        self.w(GDT + 16, desc(0, 0xFFFFF, 0x92, 0xC))
        self.w(GDT + 24, desc(TEB, 0xFFF, 0x92, 0x4))
        mu.reg_write(X.UC_X86_REG_GDTR, (0, GDT, 0x1000, 0x0))
        for r in (X.UC_X86_REG_SS, X.UC_X86_REG_DS, X.UC_X86_REG_ES):
            mu.reg_write(r, 2 << 3)
        mu.reg_write(X.UC_X86_REG_FS, 3 << 3)

    def _ret(self, value, pop=0, edx=None):
        X, mu = self.X, self.mu
        esp = mu.reg_read(X.UC_X86_REG_ESP)
        if edx is not None:
            mu.reg_write(X.UC_X86_REG_EDX, edx & 0xFFFFFFFF)
        mu.reg_write(X.UC_X86_REG_EAX, (value or 0) & 0xFFFFFFFF)
        mu.reg_write(X.UC_X86_REG_ESP, esp + 4 + pop)
        mu.reg_write(X.UC_X86_REG_EIP, self.u32(esp))

    def _stop(self, why):
        self.state['stop'] = why
        self.mu.emu_stop()

    def _on_stub(self, uc, addr, size, user):
        if addr == SENTINEL:
            return self._stop('done')
        if addr not in self.stubs:
            return self._stop('jump into the stub area at %#x' % addr)
        dll, name = self.stubs[addr]
        self.calls['%s!%s' % (dll, name)] += 1
        if name in ('_initterm', '_initterm_e'):
            a, b = self.arg(0), self.arg(1)
            self.state['pending'] = [self.u32(p) for p in range(a, b, 4)]
            return self._stop('initterm')
        h = self.handlers.get(name)
        pop = self.pops.get(dll, {}).get(name)
        if dll.startswith('dyn:') and name in _STDCALL_DYN:
            pop = _STDCALL_DYN[name]
        if h is None:
            crt = dll.startswith('api-ms-win-crt') or dll.startswith('vcruntime')
            if pop is None or (crt and name not in _CRT_ZERO):
                return self._stop('no stub for %s!%s' % (dll, name))
            self.unknown['%s!%s' % (dll, name)] += 1
            r = uc.reg_read(self.X.UC_X86_REG_ECX) if name.startswith(('??0', '??4')) else 0
        else:
            hp, h = h
            pop = hp if hp is not None else (pop or 0)
            try:
                r = h()
            except EmuError:
                raise
            except Exception as e:
                return self._stop('stub %s: %s' % (name, e))
        if isinstance(r, tuple):
            self._ret(r[0], pop or 0, r[1])
        else:
            self._ret(r, pop or 0)

    def _on_foreign(self, uc, addr, size, user):
        for key, (b, n, _ex) in self.mods.items():
            if b <= addr < b + n:
                self.foreign['%s+%#x' % (key, addr - b)] += 1
        self._ret(0)

    def _on_unmapped(self, uc, access, addr, size, value, user):
        from unicorn import UC_PROT_ALL, UcError
        from unicorn.unicorn_const import UC_MEM_FETCH_UNMAPPED
        if access == UC_MEM_FETCH_UNMAPPED or self.unmapped > 4000:
            return False
        try:
            uc.mem_map(addr & ~0xFFF, 0x1000, UC_PROT_ALL)
        except UcError:
            return False
        self.unmapped += 1
        return True

    def _memsearch(self, cstart):
        X, mu = self.X, self.mu
        start, end = mu.reg_read(X.UC_X86_REG_ECX), mu.reg_read(X.UC_X86_REG_EDX)
        esp = mu.reg_read(X.UC_X86_REG_ESP)
        pat = self.rd(self.u32(esp + 4), self.u32(esp + 8))
        hit = 0
        if 0 < end - start < 0x4000000 and pat:
            try:
                blob = self.rd(start, end - start)
            except Exception:
                blob = b''
            if cstart:
                i = blob.find(b'\x00' + pat)
                i = i + 1 if i >= 0 else (0 if blob.startswith(pat) else -1)
            else:
                i = blob.find(pat)
            if 0 <= i and start + i < end - len(pat) + 1:
                hit = start + i
        self._ret(hit)

    def _start(self, pc, budget, seconds):
        from unicorn import UcError
        self.state['stop'] = None
        try:
            self.mu.emu_start(pc, 0xFFFFFFFF, timeout=int(seconds * 1000000), count=budget)
        except UcError as e:
            self.state['stop'] = self.state['stop'] or 'CPU error %s at %#x' % (
                e,
                self.mu.reg_read(self.X.UC_X86_REG_EIP),
            )
        return self.state['stop'] or 'time box reached at %#x' % self.mu.reg_read(self.X.UC_X86_REG_EIP)

    def call(self, f, args, budget=400_000_000, seconds=240, stack_top=None):
        X, mu = self.X, self.mu
        esp = stack_top or (STACK + STACK_SIZE - 0x10000)
        for x in reversed(args):
            esp -= 4
            self.w(esp, struct.pack('<I', x))
        esp -= 4
        self.w(esp, struct.pack('<I', SENTINEL))
        mu.reg_write(X.UC_X86_REG_ESP, esp)
        mu.reg_write(X.UC_X86_REG_EBP, 0)
        pc = f
        t0 = time.time()
        while True:
            why = self._start(pc, budget, max(1, seconds - (time.time() - t0)))
            if why != 'initterm':
                return why
            fns = [x for x in self.state.pop('pending') if x]
            ctx = mu.context_save()
            inner = (mu.reg_read(X.UC_X86_REG_ESP) - 0x40000) & ~0xF
            for k, fn in enumerate(fns):
                w = self.call(fn, [], budget=20_000_000, seconds=30, stack_top=inner)
                if w != 'done':
                    self.failed_init.append((k, fn, w))
            mu.context_restore(ctx)
            esp2 = mu.reg_read(X.UC_X86_REG_ESP)
            pc = self.u32(esp2)
            mu.reg_write(X.UC_X86_REG_ESP, esp2 + 4)
            mu.reg_write(X.UC_X86_REG_EAX, 0)


_CRT_ZERO = {
    '_lock_file',
    '_unlock_file',
    'srand',
    'setlocale',
    '_tzset',
    'fflush',
    'clearerr',
    'perror',
    'raise',
    'free',
    '_free_base',
    '_aligned_free',
    '_set_new_mode',
    '_configthreadlocale',
    '_cexit',
    '_seh_filter_dll',
    '__std_type_info_destroy_list',
    '_crt_atexit',
    'terminate',
    '_invalid_parameter_noinfo',
    'signal',
    '_invalid_parameter_noinfo_noreturn',
    '_initialize_onexit_table',
    '_register_onexit_function',
    '_execute_onexit_table',
    '_configure_narrow_argv',
    '_initialize_narrow_environment',
    'rand',
    '_time64',
    '_purecall',
    'fread',
    'fgets',
    'fgetc',
    'getc',
    'fseek',
    '_fseeki64',
    'ftell',
    '_ftelli64',
    'feof',
    'ferror',
    'fputc',
    'setvbuf',
    'ungetc',
    '_fileno',
    '_setmode',
    '_close',
    '_read_uncached',
    '_write',
    '_open',
    'fgetpos',
    'fsetpos',
    '__p__fmode',
    'tmpfile',
    'tmpnam',
    '_popen',
    '_pclose',
    'system',
    'freopen',
    'freopen_s',
    '_unlink',
    'rename',
    'remove',
    '_fstat64',
    '_get_stream_buffer_pointers',
    'strerror',
    'strerror_s',
    '_mkgmtime64',
    '_localtime64_s',
    '_localtime64',
    '_gmtime64',
    '_gmtime64_s',
    '_mktime64',
    '_difftime64',
    'strftime',
    '_getch',
    'abort',
    'exit',
    '_exit',
    'fclose',
    'fwrite',
    'fputs',
    'puts',
    '__stdio_common_vfprintf',
    '__acrt_iob_func',
    'ldexp',
    '_CIfmod',
    'localeconv',
    '_callnewh',
    'getenv',
    '_errno',
    '_set_abort_behavior',
    '_wassert',
    '_assert',
    'atexit',
    'printf',
}
_STDCALL_DYN = {'#267': 8, '#268': 16, '#265': 8, '#269': 20, '#253': 4}


def _handlers(e):
    H = {}
    arg, u32, rd, w, cstr = e.arg, e.u32, e.rd, e.w, e.cstr

    def api(name, pop=None):
        def deco(f):
            H[name] = (pop, f)
            return f
        return deco

    def const(name, value, pop=None):
        H[name] = (pop, lambda: value)

    def cmp(a, b):
        return 0 if a == b else (1 if a > b else 0xFFFFFFFF)

    def bs(p, n=None):
        s = cstr(p).encode('latin1')
        return s if n is None else s[:n]

    @api('malloc')
    def _m():
        return e.alloc(arg(0))
    H['_malloc_base'] = H['malloc']

    @api('calloc')
    def _c():
        n = arg(0) * arg(1)
        a = e.alloc(n)
        w(a, bytes(n))
        return a
    H['_calloc_base'] = H['calloc']

    @api('realloc')
    def _r():
        a = e.alloc(arg(1))
        if arg(0):
            w(a, rd(arg(0), arg(1)))
        return a

    @api('_aligned_malloc')
    def _am():
        al = max(arg(1), 1)
        return (e.alloc(arg(0) + al) + al - 1) // al * al

    @api('HeapAlloc', 12)
    def _ha():
        a = e.alloc(arg(2))
        w(a, bytes(arg(2)))
        return a

    @api('HeapReAlloc', 16)
    def _hra():
        a = e.alloc(arg(3))
        w(a, rd(arg(2), arg(3)))
        return a

    @api('VirtualAlloc', 16)
    def _va():
        n = (arg(1) + 0xFFF) & ~0xFFF
        a = (e.alloc(n + 0x1000) + 0xFFF) & ~0xFFF
        w(a, bytes(n))
        return a

    @api('VirtualQuery', 12)
    def _vq():
        a = arg(0) & ~0xFFF
        w(arg(1), struct.pack('<IIIIIII', a, a, 0x40, 0x1000, 0x1000, 0x40, 0x20000))
        return 28

    @api('memset')
    def _ms():
        w(arg(0), bytes([arg(1) & 0xFF]) * arg(2))
        return arg(0)

    @api('memcpy')
    def _mc():
        if arg(2):
            w(arg(0), rd(arg(1), arg(2)))
        return arg(0)
    H['memmove'] = H['memcpy']
    H['memcmp'] = (None, lambda: cmp(rd(arg(0), arg(2)), rd(arg(1), arg(2))))

    @api('memchr')
    def _mch():
        i = rd(arg(0), arg(2)).find(bytes([arg(1) & 0xFF]))
        return 0 if i < 0 else arg(0) + i
    H['strlen'] = (None, lambda: len(bs(arg(0))))
    H['wcslen'] = (None, lambda: len(cstr(arg(0), True)))
    H['strnlen'] = (None, lambda: min(len(bs(arg(0))), arg(1)))
    H['strcmp'] = (None, lambda: cmp(bs(arg(0)), bs(arg(1))))
    H['strcoll'] = H['strcmp']
    H['strncmp'] = (None, lambda: cmp(bs(arg(0), arg(2)), bs(arg(1), arg(2))))
    H['_mbsncmp'] = H['strncmp']
    H['_stricmp'] = (None, lambda: cmp(bs(arg(0)).lower(), bs(arg(1)).lower()))
    H['_strnicmp'] = (None, lambda: cmp(bs(arg(0), arg(2)).lower(), bs(arg(1), arg(2)).lower()))
    H['_wcsicmp'] = (None, lambda: cmp(cstr(arg(0), True).lower(), cstr(arg(1), True).lower()))

    def find_in(fn):
        def f():
            s = bs(arg(0))
            i = fn(s)
            return 0 if i is None or i < 0 else arg(0) + i
        return f
    H['strchr'] = (None, lambda: find_in(lambda s: s.find(bytes([arg(1) & 0xFF])))())
    H['strrchr'] = (None, lambda: find_in(lambda s: s.rfind(bytes([arg(1) & 0xFF])))())
    H['strstr'] = (None, lambda: find_in(lambda s: s.find(bs(arg(1))))())
    H['_mbschr'] = H['strchr']
    H['strpbrk'] = (None, lambda: find_in(lambda s: next((i for i, c in enumerate(s) if c in bs(arg(1))), -1))())
    H['_mbspbrk'] = H['strpbrk']
    H['strcspn'] = (None, lambda: next((i for i, c in enumerate(bs(arg(0))) if c in bs(arg(1))), len(bs(arg(0)))))
    H['strspn'] = (None, lambda: next((i for i, c in enumerate(bs(arg(0))) if c not in bs(arg(1))), len(bs(arg(0)))))

    def wfind(rev):
        def f():
            s = cstr(arg(0), True)
            i = s.rfind(chr(arg(1) & 0xFFFF)) if rev else s.find(cstr(arg(1), True))
            return 0 if i < 0 else arg(0) + 2 * i
        return f
    H['wcsstr'] = (None, wfind(False))
    H['wcsrchr'] = (None, wfind(True))

    @api('strcpy')
    def _sc():
        w(arg(0), bs(arg(1)) + b'\0')
        return arg(0)

    @api('strcpy_s')
    def _scs():
        w(arg(0), bs(arg(2)) + b'\0')
        return 0

    @api('strcat_s')
    def _scat():
        w(arg(0), bs(arg(0)) + bs(arg(2)) + b'\0')
        return 0

    @api('strncat')
    def _sncat():
        w(arg(0), bs(arg(0)) + bs(arg(1), arg(2)) + b'\0')
        return arg(0)

    @api('strncpy')
    def _sncpy():
        s = bs(arg(1))[:arg(2)]
        w(arg(0), s + bytes(arg(2) - len(s)))
        return arg(0)

    @api('strncpy_s')
    def _sncpys():
        s = bs(arg(2))
        w(arg(0), (s if arg(3) == 0xFFFFFFFF else s[:arg(3)]) + b'\0')
        return 0

    @api('wcscpy_s')
    def _wcpy():
        w(arg(0), cstr(arg(2), True).encode('utf-16-le') + b'\0\0')
        return 0

    @api('wcscat_s')
    def _wcat():
        w(arg(0), (cstr(arg(0), True) + cstr(arg(2), True)).encode('utf-16-le') + b'\0\0')
        return 0

    @api('_strdup')
    def _sdup():
        s = bs(arg(0))
        a = e.alloc(len(s) + 1)
        w(a, s + b'\0')
        return a
    tok = [0]

    @api('strtok')
    def _stok():
        p = arg(0) or tok[0]
        if not p:
            return 0
        dl, s = bs(arg(1)), bs(p)
        i = 0
        while i < len(s) and s[i] in dl:
            i += 1
        if i == len(s):
            tok[0] = 0
            return 0
        j = i
        while j < len(s) and s[j] not in dl:
            j += 1
        if j < len(s):
            w(p + j, b'\0')
            tok[0] = p + j + 1
        else:
            tok[0] = 0
        return p + i

    def strtol():
        s = bs(arg(0)).decode('latin1')
        m = re.match(r'\s*([+-]?)(0[xX])?([0-9a-fA-F]+)' if arg(2) in (0, 16) else r'\s*([+-]?)()([0-9]+)', s)
        v, used = 0, 0
        if m:
            b = 16 if (m.group(2) or arg(2) == 16) else (arg(2) or 10)
            digits = m.group(3) if b == 16 else (re.match(r'[0-9]*', m.group(3)).group(0) or '0')
            v = int(digits, b) * (-1 if m.group(1) == '-' else 1)
            used = m.end()
        if arg(1):
            w(arg(1), struct.pack('<I', arg(0) + used))
        return v & 0xFFFFFFFF
    H['strtol'] = (None, strtol)
    H['strtoul'] = (None, strtol)

    def atoi():
        m = re.match(r'\s*([+-]?\d+)', bs(arg(0)).decode('latin1'))
        return int(m.group(1)) & 0xFFFFFFFF if m else 0
    H['atoi'] = (None, atoi)
    H['atol'] = (None, atoi)
    for n, p in (('isalpha', str.isalpha), ('isdigit', str.isdigit), ('isspace', str.isspace), ('isalnum', str.isalnum),
                 ('isprint', str.isprintable), ('islower', str.islower), ('isupper', str.isupper),
                 ('isxdigit', lambda c: c in '0123456789abcdefABCDEF'),
                 ('iscntrl', lambda c: ord(c) < 32 or ord(c) == 127),
                 ('ispunct', lambda c: c.isprintable() and not c.isalnum() and not c.isspace()),
                 ('isgraph', lambda c: c.isprintable() and not c.isspace())):
        H[n] = (None, (lambda p_: lambda: int(arg(0) < 128 and p_(chr(arg(0)))))(p))
    H['tolower'] = (None, lambda: ord(chr(arg(0)).lower()) if arg(0) < 128 else arg(0))
    H['toupper'] = (None, lambda: ord(chr(arg(0)).upper()) if arg(0) < 128 else arg(0))
    H['towlower'] = (None, lambda: ord(chr(arg(0) & 0xFFFF).lower()[0]))
    H['towupper'] = (None, lambda: ord(chr(arg(0) & 0xFFFF).upper()[0]))

    @api('_itoa')
    def _itoa():
        v, base = arg(0), arg(2)
        if base == 10 and v >= 1 << 31:
            v -= 1 << 32
        n, out = abs(v), ''
        while True:
            out = '0123456789abcdefghijklmnopqrstuvwxyz'[n % base] + out
            n //= base
            if not n:
                break
        w(arg(1), (('-' if v < 0 else '') + out).encode() + b'\0')
        return arg(1)

    def fmt(f, ap):
        out, pos = [], 0
        for m in re.finditer(r'%([-+ #0]*)(\*|\d+)?(?:\.(\*|\d+))?(hh|h|ll|l|I64|I32|z)?([diouxXscpfgeES%])', f):
            out.append(f[pos:m.start()])
            pos = m.end()
            fl, wd, pr, ln, cv = m.groups()
            if wd == '*':
                wd = str(u32(ap))
                ap += 4
            if pr == '*':
                pr = str(u32(ap))
                ap += 4
            if cv == '%':
                out.append('%')
                continue
            if cv in 'fgeE':
                v = struct.unpack('<d', rd(ap, 8))[0]
                ap += 8
            elif ln in ('ll', 'I64'):
                v = struct.unpack('<Q', rd(ap, 8))[0]
                ap += 8
            else:
                v = u32(ap)
                ap += 4
            spec = '%' + (fl or '') + (wd or '') + ('.' + pr if pr is not None else '')
            if cv in 'sS':
                out.append((spec + 's') % ((cstr(v, cv == 'S') or '') if v else '(null)'))
            elif cv == 'c':
                out.append(chr(v & 0xFF))
            elif cv in 'di':
                bits = 64 if ln in ('ll', 'I64') else 32
                out.append((spec + 'd') % (v - (1 << bits) if v >> (bits - 1) else v))
            elif cv == 'p':
                out.append('%08X' % v)
            else:
                out.append((spec + cv) % v)
        out.append(f[pos:])
        return ''.join(out)

    def vsprintf(bi, si, fi, ai, wide=False):
        def f():
            s = fmt(cstr(arg(fi), wide), arg(ai))
            b = s.encode('utf-16-le' if wide else 'latin1', 'replace')
            unit = 2 if wide else 1
            if arg(bi):
                cap = arg(si)
                if cap != 0xFFFFFFFF and len(b) // unit >= cap:
                    b = b[:max(cap - 1, 0) * unit]
                w(arg(bi), b + bytes(unit))
            return len(b) // unit
        return f
    H['__stdio_common_vsprintf'] = (None, vsprintf(2, 3, 4, 6))
    H['__stdio_common_vsprintf_s'] = (None, vsprintf(2, 3, 4, 6))
    H['__stdio_common_vsnprintf_s'] = (None, vsprintf(2, 3, 5, 7))
    H['__stdio_common_vswprintf'] = (None, vsprintf(2, 3, 4, 6, True))
    H['_setjmp3'] = (None, lambda: 0)
    H['__std_type_info_compare'] = (None, lambda: 0 if arg(0) == arg(1) or cstr(arg(0) + 8) == cstr(arg(1) + 8) else 1)
    H['__std_type_info_name'] = (None, lambda: arg(0) + 8)
    H['__vcrt_InitializeCriticalSectionEx'] = (None, lambda: 1)
    H['_getpid'] = (None, lambda: 1234)
    H['clock'] = (None, lambda: 1000)
    for n in ('_access', '_stat64', '_stat64i32'):
        H[n] = (None, lambda: 0xFFFFFFFF)

    @api('_dupenv_s')
    def _de():
        w(arg(0), bytes(4))
        return 0

    def opened(kind, i, wide=False, out=None):
        def f():
            e.files.append((kind, cstr(arg(i), wide)))
            if out is not None:
                w(arg(out), bytes(4))
                return 2
            return 0
        return f
    H['fopen'] = (None, opened('fopen', 0))
    H['fopen_s'] = (None, opened('fopen', 1, out=0))
    H['_wfopen'] = (None, opened('fopen', 0, True))
    qpc = [123456789]

    def qpc64():
        qpc[0] += 100000
        return qpc[0] & 0xFFFFFFFF, qpc[0] >> 32
    H['_Query_perf_frequency'] = (None, lambda: (10000000, 0))
    H['_Query_perf_counter'] = (None, qpc64)
    H['_Xtime_get_ticks'] = (None, lambda: (134000000000000000 & 0xFFFFFFFF, 134000000000000000 >> 32))

    @api('QueryPerformanceFrequency', 4)
    def _qpf():
        w(arg(0), struct.pack('<Q', 10000000))
        return 1

    @api('QueryPerformanceCounter', 4)
    def _qpc():
        lo, hi = qpc64()
        w(arg(0), struct.pack('<II', lo, hi))
        return 1

    @api('GetSystemTimeAsFileTime', 4)
    def _st():
        w(arg(0), struct.pack('<Q', 134000000000000000))
        return 0

    @api('GetLocalTime', 4)
    def _lt():
        w(arg(0), struct.pack('<8H', 2026, 12, 4, 4, 12, 0, 0, 0))
        return 0
    H['GetSystemTime'] = H['GetLocalTime']
    for n, v, p in (
        ('GetCurrentThreadId', 5678, 0),
        ('GetCurrentProcessId', 1234, 0),
        ('GetCurrentProcess', 0xFFFFFFFF, 0),
        ('GetCurrentThread', 0xFFFFFFFE, 0),
        ('GetTickCount', 1000000, 0),
        ('GetLastError', 0, 0),
        ('IsDebuggerPresent', 0, 0),
        ('IsProcessorFeaturePresent', 1, 4),
        ('GetProcessHeap', 0xF00000, 0),
        ('GetACP', 936, 0),
        ('GetOEMCP', 936, 0),
        ('DisableThreadLibraryCalls', 1, 4),
        ('InitializeCriticalSectionAndSpinCount', 1, 8),
        ('InitializeCriticalSectionEx', 1, 12),
        ('HeapFree', 1, 12),
        ('VirtualProtect', 1, 16),
        ('VirtualFree', 1, 12),
        ('CloseHandle', 1, 4),
        ('FlushInstructionCache', 1, 12),
        ('GetVersion', 0x23F00206, 0),
        ('TlsFree', 1, 4),
        ('FlsFree', 1, 4),
        ('InitOnceExecuteOnce', 1, 16),
        ('GetFileVersionInfoSizeA', 0, 8),
        ('GetFileVersionInfoSizeW', 0, 8),
    ):
        const(n, v, p)
    H['EncodePointer'] = (4, lambda: arg(0))
    H['DecodePointer'] = (4, lambda: arg(0))
    tls = {}
    nxt = [1]

    def tls_alloc():
        nxt[0] += 1
        return nxt[0] - 1
    H['TlsAlloc'] = (0, tls_alloc)
    H['FlsAlloc'] = (4, tls_alloc)
    H['TlsGetValue'] = (4, lambda: tls.get(arg(0), 0))
    H['FlsGetValue'] = (4, lambda: tls.get(arg(0), 0))
    H['TlsSetValue'] = (8, lambda: (tls.__setitem__(arg(0), arg(1)), 1)[1])
    H['FlsSetValue'] = (8, lambda: (tls.__setitem__(arg(0), arg(1)), 1)[1])

    @api('GetSystemInfo', 4)
    def _gsi():
        b = bytearray(36)
        struct.pack_into('<IIIIIIHH', b, 0, 0, 0x1000, 0x10000, 0x7FFEFFFF, 1, 4, 586, 0)
        struct.pack_into('<I', b, 28, 0x10000)
        w(arg(0), bytes(b))
        return 0
    H['GetNativeSystemInfo'] = H['GetSystemInfo']
    cmdw, cmda = e.alloc(128), e.alloc(128)
    w(cmdw, '"C:\\Warcraft III\\war3.exe"'.encode('utf-16-le') + b'\0\0')
    w(cmda, b'"C:\\Warcraft III\\war3.exe"\0')
    H['GetCommandLineW'] = (0, lambda: cmdw)
    H['GetCommandLineA'] = (0, lambda: cmda)

    @api('GetStartupInfoW', 4)
    def _gsw():
        w(arg(0), bytes(68))
        return 0

    def modname(p, wide):
        s = (cstr(p, wide) or '').replace('/', '\\').split('\\')[-1].lower()
        return s if s.endswith('.dll') else s + '.dll'

    def gmh(wide):
        def f():
            if not arg(0):
                return e.base
            n = modname(arg(0), wide)
            e.events.append(('module', n))
            if n not in e.handles:
                e.handles[n] = 0x16000000 + 0x100000 * len(e.handles)
            return e.handles[n]
        return f
    H['GetModuleHandleA'] = (4, gmh(False))
    H['GetModuleHandleW'] = (4, gmh(True))
    H['LoadLibraryA'] = (4, gmh(False))
    H['LoadLibraryW'] = (4, gmh(True))
    H['LoadLibraryExA'] = (12, gmh(False))
    H['LoadLibraryExW'] = (12, gmh(True))

    @api('GetModuleHandleExW', 12)
    def _gmhe():
        w(arg(2), struct.pack('<I', e.base))
        return 1
    procs = {}

    @api('GetProcAddress', 8)
    def _gpa():
        p = arg(1)
        n = ('#%d' % p) if p < 0x10000 else cstr(p)
        mod = next((k for k, v in e.handles.items() if v == arg(0)), '%#x' % arg(0))
        e.events.append(('proc', mod, n))
        if mod == 'storm.dll' and n not in H and n in e.mods['storm.dll'][2]:
            return e.mods['storm.dll'][2][n]
        if (mod, n) not in procs:
            a = STUB + 0xF0000 + 16 * len(procs)
            procs[(mod, n)] = a
            e.stubs[a] = ('dyn:' + mod, n)
        return procs[(mod, n)]

    def modfile(wide):
        def f():
            name = (
                'C:\\Warcraft III\\war3.exe'
                if arg(0) in (0, e.handles['game.dll'])
                else 'C:\\Warcraft III\\luahelper.dll'
            )
            w(arg(1), name.encode('utf-16-le') + b'\0\0' if wide else name.encode() + b'\0')
            return len(name)
        return f
    H['GetModuleFileNameA'] = (12, modfile(False))
    H['GetModuleFileNameW'] = (12, modfile(True))

    @api('MultiByteToWideChar', 24)
    def _mb2w():
        s = rd(arg(2), arg(3)) if arg(3) != 0xFFFFFFFF else bs(arg(2)) + b'\0'
        t = s.decode('utf-8' if arg(0) == 65001 else 'gbk', 'replace').encode('utf-16-le')
        if arg(5) and arg(4):
            w(arg(4), t[:2 * arg(5)])
        return len(t) // 2

    @api('WideCharToMultiByte', 32)
    def _w2mb():
        n = arg(3)
        s = rd(arg(2), 2 * n) if n != 0xFFFFFFFF else cstr(arg(2), True).encode('utf-16-le') + b'\0\0'
        t = s.decode('utf-16-le', 'replace').encode('utf-8' if arg(0) == 65001 else 'gbk', 'replace')
        if arg(5) and arg(4):
            w(arg(4), t[:arg(5)])
        return len(t)

    def nofile(kind, wide):
        def f():
            e.files.append((kind, cstr(arg(0), wide)))
            return 0xFFFFFFFF
        return f
    H['CreateFileA'] = (28, nofile('CreateFile', False))
    H['CreateFileW'] = (28, nofile('CreateFile', True))
    H['GetFileAttributesA'] = (4, nofile('GetFileAttributes', False))
    H['GetFileAttributesW'] = (4, nofile('GetFileAttributes', True))

    @api('CreateThread', 24)
    def _ct():
        e.events.append(('thread', arg(2)))
        return 0x222

    @api('_beginthreadex')
    def _bt():
        e.events.append(('thread', arg(2)))
        return 0x223

    @api('WriteProcessMemory', 20)
    def _wpm():
        w(arg(1), rd(arg(2), arg(3)))
        e.patches += 1
        if arg(4):
            w(arg(4), struct.pack('<I', arg(3)))
        return 1

    @api('ReadProcessMemory', 20)
    def _rpm():
        w(arg(2), rd(arg(1), arg(3)))
        if arg(4):
            w(arg(4), struct.pack('<I', arg(3)))
        return 1
    for n in ('InitializeSListHead', 'InterlockedFlushSList', 'InterlockedPopEntrySList', 'InitializeCriticalSection',
              'EnterCriticalSection', 'LeaveCriticalSection', 'DeleteCriticalSection', 'InitializeSRWLock',
              'AcquireSRWLockExclusive', 'ReleaseSRWLockExclusive', 'AcquireSRWLockShared', 'ReleaseSRWLockShared',
              'InitializeConditionVariable', 'WakeAllConditionVariable', 'WakeConditionVariable', 'Sleep',
              'SetLastError', 'SetUnhandledExceptionFilter', 'UnhandledExceptionFilter', 'OutputDebugStringA',
              'OutputDebugStringW', 'timeBeginPeriod', 'CoInitialize'):
        const(n, 0, 4)
    for n, v, p in (('CreateEventA', 0x111, 16), ('CreateEventW', 0x111, 16), ('CreateMutexA', 0x112, 12),
                    ('SetEvent', 1, 4), ('ResetEvent', 1, 4), ('WaitForSingleObject', 0, 8), ('WSAStartup', 0, 8),
                    ('CoInitializeEx', 0, 8)):
        const(n, v, p)
    H['GetTickCount64'] = (0, lambda: (1000000, 0))
    const('InterlockedPushEntrySList', 0, 8)

    opened_files = {}

    def sopen(name_i, out_i):
        def f():
            n = cstr(arg(name_i))
            data = e.read_file(n)
            e.files.append(('map', n, None if data is None else len(data)))
            if data is None:
                return 0
            h = 0x5F000 + 4 * len(opened_files)
            opened_files[h] = [data, 0]
            w(arg(out_i), struct.pack('<I', h))
            return 1
        return f
    H['#267'] = (8, sopen(0, 1))
    H['#268'] = (16, sopen(1, 3))

    @api('#265', 8)
    def _ssize():
        f = opened_files.get(arg(0))
        if arg(1):
            w(arg(1), bytes(4))
        return len(f[0]) if f else 0xFFFFFFFF

    @api('#269', 20)
    def _sread():
        f = opened_files.get(arg(0))
        if not f:
            return 0
        chunk = f[0][f[1]:f[1] + arg(2)]
        f[1] += len(chunk)
        w(arg(1), chunk)
        if arg(3):
            w(arg(3), struct.pack('<I', len(chunk)))
        return 1
    H['#253'] = (4, lambda: (opened_files.pop(arg(0), None), 1)[1])
    return H


def _sstr(e, a):
    size, cap = e.u32(a + 16), e.u32(a + 20)
    if size > 4096 or cap < size:
        return None
    return e.rd(a if cap < 16 else e.u32(a), size).decode('latin1')


def _find_map(e, seeds):
    heap = e.rd(HEAP, e.heap_top - HEAP)
    for name in seeds:
        b = name.encode()
        i = heap.find(b)
        while i >= 0:
            a = HEAP + i
            cands = [a]
            p = heap.find(struct.pack('<I', a))
            if p >= 0:
                cands.append(HEAP + p)
            for key in cands:
                node = key - 16
                try:
                    if _sstr(e, key) != name:
                        continue
                    head, hops = node, 0
                    while e.rd(head + 13, 1) != b'\x01' and hops < 80:
                        head, hops = e.u32(head + 4), hops + 1
                    if e.rd(head + 13, 1) != b'\x01':
                        continue
                    nodes = []

                    def rec(n, depth):
                        if depth > 80 or e.rd(n + 13, 1) == b'\x01':
                            return
                        rec(e.u32(n), depth + 1)
                        nodes.append(n)
                        rec(e.u32(n + 8), depth + 1)
                    rec(e.u32(head + 4), 0)
                    if len(nodes) > 1:
                        return head, nodes
                except Exception:
                    continue
            i = heap.find(b, i + 1)
    return None, []


def native_map(dll, read_file, game_dir, log=None, seconds=240):
    _need()
    gpath, spath = game_files(game_dir)
    from doctor.mpq import xm_source
    t0 = time.time()
    e = _Emu(dll, read_file, gpath, spath, log)
    pe = e.pe
    if hasattr(pe, 'DIRECTORY_ENTRY_TLS') and pe.DIRECTORY_ENTRY_TLS.struct.AddressOfCallBacks:
        p = pe.DIRECTORY_ENTRY_TLS.struct.AddressOfCallBacks
        while e.u32(p):
            e.call(e.u32(p), [e.base, 1, 0], seconds=30)
            p += 4
    why = e.call(e.base + pe.OPTIONAL_HEADER.AddressOfEntryPoint, [e.base, 1, 0], seconds=seconds)
    seeds = [n for n, _p, _r in xm_source.natives_table(dll) if n.startswith(('XM', 'EX'))]
    head, nodes = _find_map(e, seeds or ['XMShowEffect'])
    rows = []
    for n in nodes:
        name, fn, sig = _sstr(e, n + 16), e.u32(n + 40), _sstr(e, n + 44)
        if name:
            rows.append((name, fn, sig or ''))
    glob = None
    if head:
        img = e.rd(e.base, e.size)
        k = img.find(struct.pack('<I', head))
        glob = e.base + k if k >= 0 else None
    return {'natives': rows, 'map_head': head, 'map_global': glob, 'stop': why, 'seconds': time.time() - t0,
            'files': e.files, 'calls': sum(e.calls.values()), 'unknown_imports': dict(e.unknown),
            'failed_initializers': [(k, '%#x' % f, w) for k, f, w in e.failed_init], 'game_patches': e.patches,
            'foreign_calls': sum(e.foreign.values()), 'events': e.events}


def summaries(dll, natives, limit=400):
    try:
        import capstone
        import pefile
    except ImportError:
        return {}
    pe = pefile.PE(data=dll, fast_load=True)
    img = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    by_addr = {}
    for n, a, _s in natives:
        by_addr.setdefault(a, n)

    def text_at(v):
        o = v - base
        if 0 <= o < len(img):
            e = img.find(b'\0', o, o + 80)
            t = img[o:e] if e > o else b''
            if 3 <= len(t) and all(32 <= c < 127 for c in t):
                return t.decode()
        return None
    out = {}
    for name, a, _sig in natives:
        o = a - base
        calls, fourcc, strings, globs, n, inner, reads = [], set(), set(), set(), 0, set(), set()
        for ins in md.disasm(img[o:o + limit * 8], a):
            n += 1
            ops = ins.op_str
            if ins.mnemonic == 'call':
                if ops.startswith('0x'):
                    t = int(ops, 16)
                    if t in by_addr and by_addr[t] != name:
                        calls.append(by_addr[t])
                    else:
                        inner.add(t)
                elif ops.startswith('dword ptr [0x'):
                    globs.add(ops[11:-1])
            elif 'ptr [0x' in ops and ins.mnemonic in ('mov', 'cmp', 'movss', 'movzx', 'test'):
                reads.add(re.search(r'\[(0x[0-9a-f]+)', ops).group(1))
            for tok in re.findall(r'0x[0-9a-f]+', ops):
                v = int(tok, 16)
                if 0x20202020 <= v <= 0x7A7A7A7A and all(0x20 < b < 0x7F for b in v.to_bytes(4, 'big')) and \
                        ins.mnemonic in ('mov', 'cmp', 'push'):
                    s = v.to_bytes(4, 'big').decode()
                    if re.fullmatch(r'[A-Za-z0-9]{4}', s):
                        fourcc.add(s)
                t = text_at(v)
                if t:
                    strings.add(t)
            if ins.mnemonic == 'int3':
                break
        parts = ['%d instr' % n]
        if calls:
            parts.append('calls ' + ', '.join(sorted(set(calls))[:6]))
        if inner:
            parts.append('%d DLL helper(s)' % len(inner))
        if globs:
            parts.append(
                '%d call(s) through pointers the DLL resolved (%s)' % (len(globs), ', '.join(sorted(globs)[:3]))
            )
        if reads:
            parts.append('reads globals ' + ', '.join(sorted(reads)[:4]))
        if fourcc:
            parts.append('ids ' + ', '.join(sorted(fourcc)[:6]))
        if strings:
            parts.append('strings ' + ', '.join(repr(s) for s in sorted(strings)[:4]))
        out[name] = '; '.join(parts)
    return out


def map_text(r, summ=None, used=None):
    from doctor.mpq import xm_source
    L = ['// the native table of the DLL, read from its own memory after its start-up ran under CPU emulation',
         '// (xm_emu: the names are not in the file; the DLL decrypts them with the map\'s xm.key). %d natives, '
         'std::map at %s (global %s); start-up: %s in %.0f s, %d import calls, %d game.dll patches' % (
             len(r['natives']), '%#x' % r['map_head'] if r['map_head'] else '?',
             '%#x' % r['map_global'] if r['map_global'] else '?', r['stop'], r['seconds'], r['calls'],
             r['game_patches']),
         '// name | C function | signature | as JASS | Lua uses | what the code touches', '']
    for name, fn, sig in r['natives']:
        m = re.fullmatch(r'\((.*)\)(.+)', sig or '')
        jass = xm_source.native_line(name, m.group(1), m.group(2)) if m else ''
        L.append('%s\t0x%08x\t%s\t%s\t%s\t%s' % (name, fn, sig, jass, (used or {}).get(name, ''),
                                                 (summ or {}).get(name, '')))
    return '\n'.join(L) + '\n'
