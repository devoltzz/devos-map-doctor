# The disk cache of the Doctor: the file names of a map, the game file tree and the parsed game tables, kept while the files do not change.
import hashlib
import os
import pickle
import time


PREFIX = 'devos_'
KEEP_DAYS = 30
SWEEP_ABOVE = 600
_SWEPT = []


def default_folder():
    if os.name == 'nt':
        import tempfile
        return os.path.join(tempfile.gettempdir(), 'devos_map_doctor_ui')
    base = os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache')
    return os.path.join(base, 'DevosMapDoctor', 'ui')


def folder():
    p = os.environ.get('DOCTOR_CACHE')
    if not p:
        return None
    try:
        os.makedirs(p, exist_ok=True)
    except OSError:
        return None
    return p


def key(*parts):
    h = hashlib.sha1()
    for x in parts:
        if isinstance(x, bytes):
            h.update(b'b' + x)
        else:
            h.update(repr(x).encode('utf-8', 'surrogateescape'))
        h.update(b'\0')
    return h.hexdigest()[:24]


def file_key(path, sample=None):
    st = os.stat(path)
    return key(os.path.abspath(path).lower(), st.st_size, st.st_mtime_ns, st.st_ctime_ns, sample)


def _path(kind, k):
    base = folder()
    if base is None:
        return None
    return os.path.join(base, '%s%s_%s.pickle' % (PREFIX, kind, k))


def load(kind, k):
    p = _path(kind, k)
    if p is None:
        return None
    try:
        with open(p, 'rb') as f:
            value = pickle.load(f)
        try:
            os.utime(p, None)
        except OSError:
            pass
        return value
    except Exception:
        return None


def save(kind, k, value):
    p = _path(kind, k)
    if p is None:
        return False
    novo = '%s.new%d' % (p, os.getpid())
    try:
        with open(novo, 'wb') as f:
            pickle.dump(value, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(novo, p)
    except (OSError, pickle.PickleError, TypeError, AttributeError):
        try:
            os.remove(novo)
        except OSError:
            pass
        return False
    if not _SWEPT:
        _SWEPT.append(True)
        _sweep()
    return True


LOCK_STALE = 10.0
LOCK_WAIT = 900.0


def once(kind, k, make, valid=None):
    valid = valid or (lambda v: v is not None)
    value = load(kind, k)
    if valid(value):
        return value
    p = _path(kind, k)
    if p is None:
        return make()
    lock = p + '.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        fd = None
    except OSError:
        return make()
    if fd is None:
        end = time.time() + LOCK_WAIT
        while time.time() < end:
            try:
                if time.time() - os.stat(lock).st_mtime > LOCK_STALE:
                    os.remove(lock)
                    break
            except OSError:
                break
            time.sleep(0.1)
        value = load(kind, k)
        if valid(value):
            return value
        value = make()
        save(kind, k, value)
        return value
    stop = _heartbeat(lock)
    try:
        value = make()
        save(kind, k, value)
        return value
    finally:
        stop()
        os.close(fd)
        try:
            os.remove(lock)
        except OSError:
            pass


def _heartbeat(lock):
    try:
        import threading
        done = threading.Event()

        def beat():
            while not done.wait(1.0):
                try:
                    os.utime(lock, None)
                except OSError:
                    return
        threading.Thread(target=beat, daemon=True).start()
        return done.set
    except Exception:
        return lambda: None


def _sweep():
    base = folder()
    if base is None:
        return
    try:
        names = [n for n in os.listdir(base) if n.startswith(PREFIX) and n.endswith('.pickle')]
        if len(names) <= SWEEP_ABOVE:
            return
        limit = time.time() - KEEP_DAYS * 86400
        for n in names:
            p = os.path.join(base, n)
            try:
                if os.stat(p).st_mtime < limit:
                    os.remove(p)
            except OSError:
                pass
    except OSError:
        pass
