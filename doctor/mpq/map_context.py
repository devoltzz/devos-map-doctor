# Shares one open map archive, its name index, lookups and model references across the scans of the same file (with a memory ceiling); MAP_CONTEXT=0 turns it off.
import collections
import contextlib
import os
import sys
import threading

from doctor.mpq import mpqread


NOT_CACHED = object()
_MISSING = object()
_MB = 1 << 20
DEFAULT_ARCHIVE_CAP = 256 * _MB
LIGHT_VALID_CAP = 12 * _MB
MAX_SEARCH_ENTRIES = 32768
MAX_MEMO = 64
MAX_REFS = 4096
MAX_CONTEXTS = 8
MAX_GAME_MEMO = 32

_LOCK = threading.RLock()
_OPEN_ARCHIVES = collections.OrderedDict()
_OPEN_BYTES = [0]
_CONTEXTS = collections.OrderedDict()
_BY_PATH = {}
_GAME_MEMO = collections.OrderedDict()
_STATS = collections.Counter()


def active_body():
    v = os.environ.get('MAP_CONTEXT')
    return not (v is not None and v.strip().lower() in ('0', 'refuse', 'não', 'off', 'false'))


def _archive_cap():
    v = os.environ.get('MAP_CONTEXT_MB')
    if v:
        try:
            return max(0, int(v)) * _MB
        except ValueError:
            pass
    return DEFAULT_ARCHIVE_CAP


def _engine_names():
    u = sys.modules.get('unprotect')
    if u is not None and hasattr(u, 'map_names') and hasattr(u, '_listfile_status'):
        return u
    for m in list(sys.modules.values()):
        if m is not None and hasattr(m, 'map_names') and hasattr(m, '_listfile_status'):
            return m
    try:
        from doctor.fix import unprotect as u
        return u
    except Exception:
        return None


@contextlib.contextmanager
def _muted():
    u = _engine_names()
    if u is None:
        yield
        return
    with u.quiet():
        yield


class _Ctx(object):
    __slots__ = ('ident', 'find', 'find_locale', 'hash_entries', 'validate_light', 'light_valid_bytes', 'block_list',
                 'names_value', 'memo', 'refs')

    def __init__(self, ident):
        self.ident = ident
        self.find = collections.OrderedDict()
        self.find_locale = collections.OrderedDict()
        self.hash_entries = collections.OrderedDict()
        self.validate_light = collections.OrderedDict()
        self.light_valid_bytes = 0
        self.block_list = None
        self.names_value = _MISSING
        self.memo = collections.OrderedDict()
        self.refs = {}

    def cache_get(self, d, k):
        v = d.get(k, _MISSING)
        if v is not _MISSING:
            d.move_to_end(k)
        return v

    def saved(self, d, k, v, cap):
        d[k] = v
        while len(d) > cap and d:
            d.popitem(last=False)

    def store_light_valid(self, k, v):
        before = self.validate_light.pop(k, _MISSING)
        if before is not _MISSING:
            self.light_valid_bytes -= len(before[1])
        sz = len(v[1]) if isinstance(v, tuple) and len(v) > 1 and isinstance(v[1], (bytes, bytearray)) else 0
        if sz > LIGHT_VALID_CAP:
            return
        self.validate_light[k] = v
        self.light_valid_bytes += sz
        while self.light_valid_bytes > LIGHT_VALID_CAP and self.validate_light:
            _k, old = self.validate_light.popitem(last=False)
            self.light_valid_bytes -= len(old[1]) if isinstance(old, tuple) and len(old) > 1 and \
                isinstance(old[1], (bytes, bytearray)) else 0


def _new_ctx(ident):
    ctx = _CONTEXTS.get(ident)
    if ctx is not None:
        _CONTEXTS.move_to_end(ident)
        return ctx
    ctx = _Ctx(ident)
    _CONTEXTS[ident] = ctx
    while len(_CONTEXTS) > MAX_CONTEXTS:
        old = next((k for k in _CONTEXTS if k not in _OPEN_ARCHIVES), None)
        if old is None:
            old = next(iter(_CONTEXTS))
        _CONTEXTS.pop(old, None)
    return ctx


class CachedArchive(mpqread.Archive):
    _map_ctx = None

    def __init__(self, path):
        super(CachedArchive, self).__init__(path)
        if self._identity is not None:
            with _LOCK:
                self._map_ctx = _new_ctx(self._identity)

    def find(self, name):
        ctx = self._map_ctx
        if ctx is None or not active_body():
            return super(CachedArchive, self).find(name)
        with _LOCK:
            v = ctx.cache_get(ctx.find, name)
        if v is not _MISSING:
            _STATS['find_reused'] += 1
            return v
        _STATS['find_computed'] += 1
        v = super(CachedArchive, self).find(name)
        with _LOCK:
            ctx.saved(ctx.find, name, v, MAX_SEARCH_ENTRIES)
        return v

    def find_locale(self, name):
        ctx = self._map_ctx
        if ctx is None or not active_body():
            return super(CachedArchive, self).find_locale(name)
        with _LOCK:
            v = ctx.cache_get(ctx.find_locale, name)
        if v is not _MISSING:
            _STATS['find_locale_reused'] += 1
            return v
        _STATS['find_locale_computed'] += 1
        v = super(CachedArchive, self).find_locale(name)
        with _LOCK:
            ctx.saved(ctx.find_locale, name, v, MAX_SEARCH_ENTRIES)
        return v

    def hash_entries(self, name):
        ctx = self._map_ctx
        if ctx is None or not active_body():
            return super(CachedArchive, self).hash_entries(name)
        with _LOCK:
            v = ctx.cache_get(ctx.hash_entries, name)
        if v is not _MISSING:
            _STATS['entries_reused'] += 1
            return list(v)
        _STATS['entries_computed'] += 1
        v = super(CachedArchive, self).hash_entries(name)
        with _LOCK:
            ctx.saved(ctx.hash_entries, name, tuple(v), MAX_SEARCH_ENTRIES)
        return v

    def validate_light(self, bi, fname):
        ctx = self._map_ctx
        if ctx is None or not active_body():
            return super(CachedArchive, self).validate_light(bi, fname)
        k = (bi, fname)
        with _LOCK:
            v = ctx.cache_get(ctx.validate_light, k)
        if v is not _MISSING:
            _STATS['light_valid_reused'] += 1
            return v
        _STATS['light_valid_computed'] += 1
        v = super(CachedArchive, self).validate_light(bi, fname)
        with _LOCK:
            ctx.store_light_valid(k, v)
        return v

    def pointed_blocks(self):
        ctx = self._map_ctx
        if ctx is None or not active_body():
            return super(CachedArchive, self).pointed_blocks()
        with _LOCK:
            if ctx.block_list is None:
                ctx.block_list = tuple(super(CachedArchive, self).pointed_blocks())
            return list(ctx.block_list)


def _register_open(ident, path, a):
    cap = _archive_cap()
    if ident is None or cap <= 0:
        return
    sz = len(a.d)
    file_path = os.path.normcase(os.path.abspath(path))
    old = _BY_PATH.get(file_path)
    if old is not None and old != ident:
        b = _OPEN_ARCHIVES.pop(old, None)
        if b is not None:
            _OPEN_BYTES[0] -= len(b.d)
    _BY_PATH[file_path] = ident
    if sz > cap:
        return
    if ident in _OPEN_ARCHIVES:
        return
    _OPEN_ARCHIVES[ident] = a
    _OPEN_BYTES[0] += sz
    while _OPEN_BYTES[0] > cap and _OPEN_ARCHIVES:
        _k, old_a = _OPEN_ARCHIVES.popitem(last=False)
        _OPEN_BYTES[0] -= len(old_a.d)


def opens(path):
    if not active_body():
        with _muted():
            return mpqread.Archive(path)
    try:
        ident = mpqread._file_identity(path)
    except Exception:
        ident = None
    if ident is not None:
        with _LOCK:
            a = _OPEN_ARCHIVES.get(ident)
            if a is not None:
                _OPEN_ARCHIVES.move_to_end(ident)
                _STATS['archive_reused'] += 1
                return a
    with _muted():
        a = CachedArchive(path)
    _STATS['archive_opened'] += 1
    if ident is not None and getattr(a, '_identity', None) != ident:
        ident = getattr(a, '_identity', None)
    with _LOCK:
        _register_open(ident, path, a)
    return a


def _original_names(a):
    u = _engine_names()
    if u is None:
        raise ImportError('the engine module (desprotege/unprotect) is not loaded')
    with u.quiet():
        if u._listfile_status(a)['status'] == 'ok':
            return u.listfile_names(a)
        return u.map_names(a)


def name_list(a):
    ctx = getattr(a, '_map_ctx', None)
    if ctx is None or not active_body():
        return _original_names(a)
    with _LOCK:
        if ctx.names_value is not _MISSING:
            _STATS['names_reused'] += 1
            return list(ctx.names_value)
    v = _original_names(a)
    with _LOCK:
        ctx.names_value = tuple(v)
    _STATS['names_computed'] += 1
    return list(v)


def map_model_refs(a, bi):
    ctx = getattr(a, '_map_ctx', None)
    if ctx is None or not active_body() or bi is None:
        return NOT_CACHED
    with _LOCK:
        v = ctx.refs.get(bi, NOT_CACHED)
        if v is not NOT_CACHED:
            _STATS['refs_reused'] += 1
    return v


def store_model_refs(a, bi, refs):
    ctx = getattr(a, '_map_ctx', None)
    if ctx is None or not active_body() or bi is None or refs is None:
        return
    with _LOCK:
        if bi not in ctx.refs and len(ctx.refs) >= MAX_REFS:
            return
        ctx.refs[bi] = tuple(refs)
        _STATS['refs_stored'] += 1


def memo(a, hash_key, factory):
    ctx = getattr(a, '_map_ctx', None)
    if ctx is None or not active_body():
        return factory()
    with _LOCK:
        v = ctx.memo.get(hash_key, _MISSING)
        if v is not _MISSING:
            ctx.memo.move_to_end(hash_key)
            _STATS['memo_reused'] += 1
            return v
        v = factory()
        ctx.memo[hash_key] = v
        while len(ctx.memo) > MAX_MEMO:
            ctx.memo.popitem(last=False)
        _STATS['memo_computed'] += 1
        return v


def game_memo(casc, hash_key, factory):
    if casc is None or not active_body():
        return factory()
    game = getattr(casc, 'game', None)
    build = getattr(casc, 'build_key', None)
    if not game or not build:
        return factory()
    k = (hash_key, os.path.abspath(game).lower(), build, getattr(casc, 'version_num', ''))
    with _LOCK:
        e = _GAME_MEMO.get(k)
        if e is not None and e[0] is casc:
            _GAME_MEMO.move_to_end(k)
            _STATS['game_memo_reused'] += 1
            return e[1]
    v = factory()
    with _LOCK:
        _GAME_MEMO[k] = (casc, v)
        while len(_GAME_MEMO) > MAX_GAME_MEMO:
            _GAME_MEMO.popitem(last=False)
        _STATS['game_memo_computed'] += 1
    return v


def game_storage():
    try:
        from doctor.mpq import import_lint
        return import_lint.game_storage()
    except Exception:
        return None

