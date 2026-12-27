# The paths of the installed game in every layer of its storage, for the checks that compare with it, over the native game-tree index when its library is there.
import contextlib
import io
import os
import re
import sys



RX_LAYER = re.compile(r'\Awar3\.w3mod:(?:(?:_locales\\)?[^\\:]+\.w3mod:)*')
_OPEN = []
_MAPS = []
_MAP_NAMES = []
_GAME = []
_ESPECIAIS = ('(listfile)', '(attributes)', '(signature)')
_MASCARA_BLOCO = 0x0FFFFFFF


def norm(path):
    return path.replace('/', '\\').lstrip('\\').lower()


class GameFiles(object):
    def __init__(self, casc):
        self.casc = casc
        arq = getattr(casc, 'file_set', None)
        self._arq = arq
        self._gt = 0
        self._gt_full = False
        self._gt_tried = False
        self._names = None
        view = getattr(arq, 'game_view', None)
        if view is not None:
            self._game = view()
            self._by = None
            return
        self._game = None
        self._by = {}
        by, ends = self._by, {}
        for key in casc.file_set:
            head = key[:key.rfind('.w3mod:') + 7]
            end = ends.get(head)
            if end is None:
                m = RX_LAYER.match(head)
                end = ends[head] = m.end() if m else 0
            short = key[end:]
            if short in by:
                by[short].append(key)
            else:
                by[short] = [key]

    def _tree(self, full=False):
        if not self._gt_tried or (full and self._gt and not self._gt_full):
            self._gt_tried = True
            try:
                from doctor.fix import game_tree_native
                h = game_tree_native.tree_for_arq(self._arq, full)
                if h:
                    self._gt = h
                    self._gt_full = self._gt_full or full
            except Exception:
                pass
        return self._gt

    def _python_names(self):
        if self._game is not None:
            return self._game.names()
        return set(self._by)

    def has(self, path):
        short = norm(path)
        if self._game is not None:
            h = self._tree()
            if h:
                from doctor.fix import game_tree_native
                r = game_tree_native.view_has(h, short)
                if r is not None:
                    return r
            return self._game.has(short)
        return short in self._by

    def names(self):
        if self._names is None:
            self._names = self._python_names()
        return set(self._names)

    def _order(self, keys):
        def rank(k):
            if k.startswith('war3.w3mod:_hd.w3mod:'):
                return 1
            if '_locales\\enus.w3mod:' in k:
                return 2
            return 0 if k.count('.w3mod:') == 1 else 3
        return sorted(keys, key=rank)

    def read(self, path):
        short = norm(path)
        if self._game is not None:
            h = self._tree(full=True)
            if h:
                from doctor.fix import game_tree_native
                keys = game_tree_native.view_keys(h, short)
                if keys is not None:
                    return self._read_keys(keys)
            keys = self._game.keys(short)
        else:
            keys = self._by.get(short, ())
        return self._read_keys(keys)

    def _read_keys(self, keys):
        for key in self._order(keys):
            try:
                return self.casc.read_data(key)
            except Exception:
                continue
        return None

    def glob(self, ext):
        if self._game is not None:
            h = self._tree()
            if h:
                from doctor.fix import game_tree_native
                got = game_tree_native.view_glob(h, ext)
                if got is not None:
                    got.sort()
                    return got
            return self._game.glob(ext)
        return sorted(n for n in self._by if n.endswith(ext))


@contextlib.contextmanager
def _calado():
    velhos = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = io.StringIO()
    try:
        yield
    finally:
        sys.stdout, sys.stderr = velhos


def open_map(path):
    try:
        st = os.stat(path)
        k = (os.path.abspath(path).lower(), st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    except Exception:
        k = None
    if k is not None:
        for kk, a, err in _MAPS:
            if kk == k:
                return a, err
    mc = sys.modules.get('map_context') if 'unprotect' in sys.modules else None
    try:
        if mc is not None and getattr(mc, 'active_body', lambda: False)():
            a = mc.opens(path)
        else:
            from doctor.mpq import mpqread
            with _calado():
                a = mpqread.Archive(path)
        err = None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return None, 'The map does not open (%s).' % (str(e) or type(e).__name__)
    if k is not None:
        _MAPS.insert(0, (k, a, err))
        del _MAPS[2:]
    return a, err


def read_map(a, nome):
    try:
        r = a.find_locale(nome) if a.find(nome) else None
        return a.read(nome, bi=r[1]) if r else None
    except Exception:
        return None


def _valido(a, bi, nome):
    from doctor.mpq import mpqread
    v, det = a.validate(bi, nome)
    if v != 'ok':
        from doctor.mpq import mpqnames
        return v == 'invalid' and mpqnames.read_by_name(a, bi, nome)
    if det in mpqread.VALID_FOR_GAME:
        from doctor.mpq import mpqnames
        try:
            return mpqnames.content_matches(nome, a.read(nome, bi=bi) or b'')
        except Exception:
            return False
    return True


def valid_map_file(a, nome):
    f = a.find(nome)
    if f and _valido(a, f[1], nome):
        return f[1]
    if f:
        f2 = a.find_locale(nome)
        if f2 and f2[1] != f[1] and _valido(a, f2[1], nome):
            return f2[1]
    return None


def _read_listfile(a):
    vivos = set()
    for i in range(a.hash_n_read):
        bi = a.ht[i * 4 + 3]
        if bi == 0xFFFFFFFF or bi == 0xFFFFFFFE:
            continue
        b = bi & _MASCARA_BLOCO
        if b < len(a.blocks) and a.blocks[b][3] & 0x80000000:
            vivos.add(b)
    lf = read_map(a, '(listfile)')
    nomeados = set()
    for n in _ESPECIAIS:
        f = a.find(n)
        if f:
            nomeados.add(f[1])
    nomes = None
    if lf:
        linhas = lf.decode('utf-8', 'surrogateescape').splitlines()
        nomes = [l.strip().replace('/', '\\') for l in linhas if l.strip()]
        for l in linhas:
            n = l.strip()
            if n:
                f = a.find(n)
                if f:
                    nomeados.add(f[1])
    nomeados &= vivos
    estado = 'absent' if lf is None else ('ok' if len(nomeados) >= len(vivos) else 'incomplete')
    return nomes, estado


def _names_memo_key(a):
    try:
        caminho = getattr(a, 'path', None)
        if not caminho or not os.path.isfile(caminho) or len(a.d) != os.path.getsize(caminho):
            return None
        from doctor.data import memo
        return memo.file_key(caminho, a.d[:65536] + a.d[-65536:])
    except (OSError, TypeError, ValueError):
        return None


def map_names(a):
    for aa, ns in _MAP_NAMES:
        if aa is a:
            return ns
    ns = None
    try:
        mc = sys.modules.get('map_context')
        if getattr(a, '_map_ctx', None) is not None and mc is not None and getattr(mc, 'active_body', lambda: False)():
            ns = mc.name_list(a)
        else:
            nomes, estado = _read_listfile(a)
            if estado == 'ok':
                ns = nomes
            else:
                k = _names_memo_key(a)
                if k:
                    from doctor.data import memo
                    v = memo.load('names3', k)
                    if isinstance(v, list):
                        ns = v
    except Exception:
        ns = None
    if ns is None:
        try:
            from doctor.models import model_check
            ns = model_check._names(a)
        except Exception:
            raise
    _MAP_NAMES.insert(0, (a, ns))
    del _MAP_NAMES[4:]
    return ns


def open_game(casc=None):
    if casc is None:
        li = sys.modules.get('import_lint')
        if li is not None:
            try:
                casc = li.game_storage()
            except Exception:
                casc = None
        else:
            if not _GAME:
                try:
                    from doctor.data import casc_wc3
                    with _calado():
                        _GAME.append(casc_wc3.CascWC3())
                except Exception:
                    _GAME.append(None)
            casc = _GAME[0]
    if casc is None:
        return None
    for c, g in _OPEN:
        if c is casc:
            return g
    g = GameFiles(casc)
    _OPEN.insert(0, (casc, g))
    del _OPEN[2:]
    return g
