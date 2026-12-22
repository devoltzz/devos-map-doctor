# Translates the texts of a map into English on this computer, with an open translation model.
import collections
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import zipfile

from doctor.translation import machine_translate_terms as terms
from doctor.translation import official_text
from doctor.translation import translation_io


MODELS = {
    'zh': {'fast': 'opus-mt-zh-en', 'best': 'opus-mt-tc-bible-big-zhx-en'},
    'ko': {'fast': 'opus-mt-ko-en', 'best': 'opus-mt-tc-big-ko-en'},
    'ja': {'fast': 'opus-mt-ja-en'},
    'ru': {'fast': 'opus-mt-ru-en', 'best': 'opus-mt-tc-big-zle-en'},
    'vi': {'fast': 'opus-mt-vi-en'},
    'th': {'fast': 'opus-mt-th-en'},
}
LANGUAGE_NAMES = {'zh': 'Chinese', 'ko': 'Korean', 'ja': 'Japanese', 'ru': 'Russian', 'vi': 'Vietnamese', 'th': 'Thai'}
MODELS_REPOSITORY = 'devoltzz/devos-map-doctor'
MODELS_TAG = 'translation-models'
MODEL_ZIPS = {
    'opus-mt-zh-en': {'size': 70627821,
                        'sha256': '0101b0e01b6832058c3029e6ebaaa4c8f4009986842dd34b34797575f4e84342'},
    'opus-mt-tc-bible-big-zhx-en': {'size': 220840555,
                                      'sha256': '84e657ff0ea2922d8e8a96cd1d9d8934f7a2339c1e8ce7f0c9da2ab9f8902f0c'},
    'opus-mt-ko-en': {'size': 67837388,
                        'sha256': '131f20ecbb16db60db0ec56e125ea3d1197c73a07532355ceae1818af03ddec8'},
    'opus-mt-tc-big-ko-en': {'size': 200954655,
                               'sha256': 'c8db454c2a564ddf668f7b965e0632d9fba2b277eaaf9c0850bf7fd3edfb41d1'},
    'opus-mt-ja-en': {'size': 64098277,
                        'sha256': 'a2d2b1aa3fa212aa2513d80583c317ea491b89216f7566d31edda98d591c86fb'},
    'opus-mt-ru-en': {'size': 67208583,
                        'sha256': 'd46482ea351118aee2995564b39e1e97ce5e70090ba78b236900636e35e8c56f'},
    'opus-mt-tc-big-zle-en': {'size': 221033629,
                                'sha256': '70a33489ca526bb33de7d5f837dc3619669c09888e9e9c1546f128f7e7ec6a60'},
    'opus-mt-vi-en': {'size': 61892596,
                        'sha256': '8be5f796d732efad4e5c1e34f72293dc40cffbbb406c688428dd67f86bc31a04'},
    'opus-mt-th-en': {'size': 67820863,
                        'sha256': 'a87cc13aae797e415a674232e056a73e758eb48e00ffec851789ac8d2d45bcae'},
}
MODEL_FILES = ('model.bin', 'config.json', 'source.spm', 'target.spm')
VOCABULARIES = (('shared_vocabulary.json',), ('source_vocabulary.json', 'target_vocabulary.json'))

HAN = '\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
KANA = '\u3040-\u30ff\u31f0-\u31ff'
HANGUL = '\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f'
SCRIPT_OF = {
    'zh': re.compile('[' + HAN + ']'),
    'ja': re.compile('[' + HAN + KANA + ']'),
    'ko': re.compile('[' + HANGUL + HAN + ']'),
    'ru': re.compile('[\u0400-\u04ff]'),
    'th': re.compile('[\u0e00-\u0e7f]'),
    'vi': re.compile('[\u0102\u0103\u0110\u0111\u01a0\u01a1\u01af\u01b0\u1ea0-\u1ef9]'),
}
SPACELESS = ('zh', 'ja', 'th')


def _nothing(*_a, **_k):
    pass


DETECT_SHARE = 0.08
RX_LATIN = re.compile('[A-Za-z]')


def detect_language(texts):
    count = collections.Counter()
    latin = 0
    for t in texts:
        if re.search('[' + KANA + ']', t):
            count['ja'] += 1
        elif re.search('[' + HANGUL + ']', t):
            count['ko'] += 1
        elif re.search('[' + HAN + ']', t):
            count['zh'] += 1
        elif SCRIPT_OF['ru'].search(t):
            count['ru'] += 1
        elif SCRIPT_OF['th'].search(t):
            count['th'] += 1
        elif SCRIPT_OF['vi'].search(t):
            count['vi'] += 1
        elif RX_LATIN.search(t):
            latin += 1
    if not count:
        return ''
    lang, n = count.most_common(1)[0]
    if n < DETECT_SHARE * (sum(count.values()) + latin):
        return ''
    if lang == 'zh' and count['ja'] * 4 >= n:
        lang = 'ja'
    return lang


def models_dir():
    if os.environ.get('DMD_MODELS_DIR'):
        return os.environ['DMD_MODELS_DIR']
    if sys.platform.startswith('linux'):
        base = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    else:
        base = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'DevosMapDoctor', 'models')


def model_path(name):
    return os.path.join(models_dir(), name)


def complete(d):
    return all(os.path.isfile(os.path.join(d, f)) for f in MODEL_FILES) and \
        any(all(os.path.isfile(os.path.join(d, f)) for f in v) for v in VOCABULARIES)


def installed(name):
    return complete(model_path(name))


def model_for(lang, quality='best'):
    m = MODELS.get(lang) or {}
    return m.get(quality) or m.get('fast')


def info(lang):
    out = {'language': lang or '', 'name': LANGUAGE_NAMES.get(lang, ''), 'models': [], 'ocr': None, 'large': None}
    try:
        from doctor.translation import image_translate
        out['ocr'] = image_translate.ocr_info(lang)
    except Exception:
        pass
    for q in ('best', 'fast'):
        name = (MODELS.get(lang) or {}).get(q)
        if name:
            out['models'].append({'quality': q, 'model': name, 'size': (MODEL_ZIPS.get(name) or {}).get('size', 0),
                                  'installed': installed(name)})
    if lang in MODELS:
        try:
            out['large'] = large_info()
        except Exception:
            pass
    return out


def model_url(name):
    base = os.environ.get('DMD_MODELS_URL') or 'https://github.com/%s/releases/download/%s' % (MODELS_REPOSITORY,
                                                                                               MODELS_TAG)
    return base.rstrip('/') + '/' + name + '.zip'


CA_FILES = ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt', '/etc/ssl/ca-bundle.pem',
            '/etc/ssl/cert.pem', '/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem')


def _ssl_context():
    import ssl
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats().get('x509_ca'):
        for f in CA_FILES:
            if os.path.isfile(f):
                try:
                    ctx.load_verify_locations(cafile=f)
                    break
                except (OSError, ssl.SSLError):
                    continue
    return ctx


def download(name, progress=None, complete=None, table=None):
    import urllib.request
    p = progress or _nothing
    complete = complete or globals()['complete']
    want = (MODEL_ZIPS if table is None else table).get(name) or {}
    os.makedirs(models_dir(), exist_ok=True)
    part = model_path(name) + '.zip.part'
    url = model_url(name)
    h = hashlib.sha256()
    got = 0
    if os.path.isfile(url):
        src = open(url, 'rb')
        total = os.path.getsize(url)
    else:
        src = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'DevosMapDoctor'}),
                                     timeout=60, context=_ssl_context())
        total = int(src.headers.get('Content-Length') or 0) or want.get('size') or 0
    try:
        with src, open(part, 'wb') as out:
            last = 0
            while True:
                chunk = src.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if total and got - last >= (4 << 20):
                    last = got
                    p('Downloading the translation model: %d of %d MB' % (got >> 20, total >> 20))
        if want and (got != want['size'] or h.hexdigest() != want['sha256']):
            raise OSError('the download of %s is incomplete or damaged' % name)
        tmp = model_path(name) + '.new'
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(part) as z:
            for info in z.infolist():
                base = os.path.basename(info.filename)
                if not base or base != info.filename.split('/')[-1] or '..' in info.filename:
                    continue
                with z.open(info) as f, open(os.path.join(_mk(tmp), base), 'wb') as o:
                    shutil.copyfileobj(f, o)
        if not complete(tmp):
            raise OSError('the %s model is missing files' % name)
        shutil.rmtree(model_path(name), ignore_errors=True)
        os.replace(tmp, model_path(name))
    finally:
        if os.path.exists(part):
            os.remove(part)


def _mk(d):
    os.makedirs(d, exist_ok=True)
    return d


PARALLEL = 4


class Engine(object):
    def __init__(self, name, threads=0):
        import ctranslate2
        import sentencepiece
        d = model_path(name)
        self.name = name
        total = threads or max(1, min(8, os.cpu_count() or 1))
        inter = max(1, min(PARALLEL, total // 2))
        self.threads, self.inter = total, inter
        self.translator = ctranslate2.Translator(d, device='cpu', compute_type='int8', inter_threads=inter,
                                                 intra_threads=max(1, total // inter))
        self.src = sentencepiece.SentencePieceProcessor(model_file=os.path.join(d, 'source.spm'))
        self.tgt = sentencepiece.SentencePieceProcessor(model_file=os.path.join(d, 'target.spm'))

    def translate(self, texts, progress=None, batch=32, beam=4, n=1):
        p = progress or _nothing
        out = [None] * len(texts)
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        jobs = []
        for start in range(0, len(order), batch):
            ids = order[start:start + batch]
            toks = [self.src.encode(texts[i], out_type=str)[:400] + ['</s>'] for i in ids]
            jobs.append((start, ids, self.translator.translate_batch(
                toks, beam_size=max(beam, n), num_hypotheses=n, max_batch_size=batch,
                max_decoding_length=min(512, 3 * max(map(len, toks)) + 16), repetition_penalty=1.1,
                no_repeat_ngram_size=4, asynchronous=True)))
        for start, ids, res in jobs:
            for i, r in zip(ids, res):
                hyps = [self.tgt.decode([x for x in h if x != '</s>']) for h in r.result().hypotheses]
                out[i] = hyps if n > 1 else hyps[0]
            nxt = start + batch
            p(min(len(order), nxt), len(order), texts[order[nxt]] if nxt < len(order) else texts[ids[-1]])
        return out

    def close(self):
        pass


LARGE = 'large'
LLM_NAME = 'Hy-MT3-1.8B'
LLM_DIR = 'hy-mt3-1.8b'
LLM_FILE = 'Hy-MT3-1.8B-Q4_K_M.gguf'
LLM_MODEL = {'url': 'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/' + LLM_FILE,
             'size': 1348432160, 'sha256': 'bae6e591103654ff43ef0de7d1492f6e6df1f955505f6bb2cc52e86fc399a942'}
LLAMA_TAG = 'b12930'
LLAMA_URL = 'https://github.com/ggml-org/llama.cpp/releases/download/' + LLAMA_TAG + '/'
LLAMA_BUILDS = {
    ('win', 'cpu'): {'file': 'llama-b12930-bin-win-cpu-x64.zip', 'size': 25565679,
                     'sha256': 'a1ce0f00f42a8cb7f3eff56b34f5f795c4b8a727b759119209fcfeeba2293bd0'},
    ('win', 'vulkan'): {'file': 'llama-b12930-bin-win-vulkan-x64.zip', 'size': 38095854,
                        'sha256': '7e2d15ddddead6eb4104b1fe7381029d42a7c12e81ed590aa99d5516632f99b7'},
    ('linux', 'cpu'): {'file': 'llama-b12930-bin-ubuntu-x64.tar.gz', 'size': 23722355,
                       'sha256': 'cdf102b73cbc500e341b62609b9e080e0204d1a266f64095399574a21e4d9e00'},
    ('linux', 'vulkan'): {'file': 'llama-b12930-bin-ubuntu-vulkan-x64.tar.gz', 'size': 35993040,
                          'sha256': 'fe4f2a0a61d91572237b27790cd3e76dcc899d2de4e8ac03e3c4433f938a69f0'},
}
LLM_PROMPT_ZH = '将以下文本翻译成英语，注意只需要输出翻译后的结果，不要额外解释：\n\n%s'
LLM_PROMPT = 'Translate the following segment into English, without additional explanation.\n\n%s'
LLM_SAMPLING = {'top_p': 0.6, 'top_k': 20, 'repeat_penalty': 1.05}
LLM_SLOTS = 4
SOFTWARE_GPU = re.compile(r'llvmpipe|lavapipe|swiftshader|basic render|softpipe', re.I)
LLM_JUNK = '⁇'


def _platform():
    return 'win' if os.name == 'nt' else 'linux'


def llm_model_path():
    return os.path.join(models_dir(), LLM_DIR, LLM_FILE)


def llm_model_installed():
    p = llm_model_path()
    return os.path.isfile(p) and os.path.getsize(p) == LLM_MODEL['size']


def llama_dir(kind):
    return os.path.join(models_dir(), 'llama.cpp-%s-%s' % (LLAMA_TAG, kind))


def llama_exe(kind):
    return os.path.join(llama_dir(kind), 'llama-server.exe' if os.name == 'nt' else 'llama-server')


def llama_installed(kind):
    return os.path.isfile(llama_exe(kind))


def vulkan_loader():
    import ctypes
    try:
        if os.name == 'nt':
            ctypes.WinDLL('vulkan-1.dll')
        else:
            ctypes.CDLL('libvulkan.so.1')
        return True
    except OSError:
        return False


def large_info():
    kind = 'vulkan' if vulkan_loader() else 'cpu'
    size = (0 if llm_model_installed() else LLM_MODEL['size']) + \
        (0 if llama_installed(kind) else LLAMA_BUILDS[(_platform(), kind)]['size'])
    return {'quality': LARGE, 'model': LLM_NAME, 'size': size, 'installed': not size}


def llm_url(name, url):
    base = os.environ.get('DMD_LLM_URL')
    return base.rstrip('/\\') + '/' + name if base else url


def _fetch(url, dest, want, progress, label):
    import urllib.request
    p = progress or _nothing
    part = dest + '.part'
    h = hashlib.sha256()
    got = 0
    if os.path.isfile(url):
        src = open(url, 'rb')
        total = os.path.getsize(url)
    else:
        src = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'DevosMapDoctor'}),
                                     timeout=60, context=_ssl_context())
        total = int(src.headers.get('Content-Length') or 0) or want.get('size') or 0
    try:
        with src, open(part, 'wb') as out:
            last = 0
            while True:
                chunk = src.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if total and got - last >= (4 << 20):
                    last = got
                    p(label % (got >> 20, total >> 20))
        if want and (got != want['size'] or h.hexdigest() != want['sha256']):
            raise OSError('the download of %s is incomplete or damaged' % os.path.basename(dest))
        os.replace(part, dest)
    finally:
        if os.path.exists(part):
            os.remove(part)


def llm_download_model(progress=None):
    os.makedirs(os.path.dirname(llm_model_path()), exist_ok=True)
    _fetch(llm_url(LLM_FILE, LLM_MODEL['url']), llm_model_path(), LLM_MODEL, progress,
           'Downloading the translation model: %d of %d MB')


def llama_download(kind, progress=None):
    want = LLAMA_BUILDS[(_platform(), kind)]
    os.makedirs(models_dir(), exist_ok=True)
    arc = llama_dir(kind) + '.download'
    _fetch(llm_url(want['file'], LLAMA_URL + want['file']), arc, want, progress,
           'Downloading the translation program: %d of %d MB')
    tmp = llama_dir(kind) + '.new'
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        _unpack(arc, _mk(tmp))
        if not os.path.isfile(os.path.join(tmp, os.path.basename(llama_exe(kind)))):
            raise OSError('the %s model is missing files' % ('llama.cpp ' + kind))
        shutil.rmtree(llama_dir(kind), ignore_errors=True)
        os.replace(tmp, llama_dir(kind))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if os.path.exists(arc):
            os.remove(arc)


def _unpack(arc, dest):
    import stat
    import tarfile
    if arc.endswith('.download') and zipfile.is_zipfile(arc):
        with zipfile.ZipFile(arc) as z:
            for info in z.infolist():
                base = info.filename.replace('\\', '/').split('/')[-1]
                if not base or info.is_dir() or base in ('.', '..'):
                    continue
                with z.open(info) as f, open(os.path.join(dest, base), 'wb') as o:
                    shutil.copyfileobj(f, o)
        return
    links = []
    with tarfile.open(arc, 'r:gz') as t:
        for m in t.getmembers():
            base = m.name.replace('\\', '/').rstrip('/').split('/')[-1]
            if not base or base in ('.', '..'):
                continue
            if m.issym():
                if '/' not in m.linkname and m.linkname not in ('.', '..'):
                    links.append((base, m.linkname))
                continue
            if not m.isfile():
                continue
            out = os.path.join(dest, base)
            with t.extractfile(m) as f, open(out, 'wb') as o:
                shutil.copyfileobj(f, o)
            os.chmod(out, stat.S_IRUSR | stat.S_IWUSR | (stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP |
                                                        stat.S_IROTH | stat.S_IXOTH if m.mode & 0o111 else 0))
    for _round in range(4):
        for base, target in links:
            p = os.path.join(dest, base)
            if os.path.lexists(p):
                continue
            try:
                os.symlink(target, p)
            except OSError:
                if os.path.isfile(os.path.join(dest, target)):
                    shutil.copyfile(os.path.join(dest, target), p)


def gpu_devices(exe, timeout=60):
    import subprocess
    try:
        r = subprocess.run([exe, '--list-devices'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=timeout, env=_server_env(exe),
                           creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_devices(r.stdout.decode('utf-8', 'replace'))


def parse_devices(out):
    found = re.findall(r'^\s*Vulkan\d+:\s*(.+?)\s*$', out, re.M)
    return [d for d in found if not SOFTWARE_GPU.search(d)]


_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0
_LIVE_SERVERS = set()


def _server_env(exe):
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith('LLAMA_ARG_'))
    if os.name != 'nt':
        rest = env.get('LD_LIBRARY_PATH_ORIG', '') if getattr(sys, 'frozen', False) else env.get('LD_LIBRARY_PATH', '')
        env['LD_LIBRARY_PATH'] = os.pathsep.join(x for x in (os.path.dirname(exe), rest) if x)
    return env


def _kill_on_close(proc):
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)

    class _Basic(ctypes.Structure):
        _fields_ = [('a', ctypes.c_int64), ('b', ctypes.c_int64), ('LimitFlags', wintypes.DWORD),
                    ('c', ctypes.c_size_t), ('d', ctypes.c_size_t), ('e', wintypes.DWORD), ('f', ctypes.c_size_t),
                    ('g', wintypes.DWORD), ('h', wintypes.DWORD)]

    class _Io(ctypes.Structure):
        _fields_ = [('x%d' % i, ctypes.c_uint64) for i in range(6)]

    class _Extended(ctypes.Structure):
        _fields_ = [('Basic', _Basic), ('Io', _Io), ('ProcessMemoryLimit', ctypes.c_size_t),
                    ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                    ('PeakJobMemoryUsed', ctypes.c_size_t)]
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = _Extended()
    info.Basic.LimitFlags = 0x2000
    if k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) and \
            k32.AssignProcessToJobObject(job, int(proc._handle)):
        return job
    k32.CloseHandle(job)
    return None


def _die_with_parent():
    import ctypes
    import signal
    try:
        ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)
    except Exception:
        pass


def _stop_all():
    for s in list(_LIVE_SERVERS):
        s.stop()


class LlamaServer(object):
    def __init__(self, exe, model, gpu, threads=0, slots=LLM_SLOTS):
        self.exe, self.model, self.gpu, self.slots = exe, model, gpu, slots
        self.threads = threads or max(1, min(8, (os.cpu_count() or 2) // 2))
        self.proc = self.job = None
        self.port = 0
        self.key = hashlib.sha256(os.urandom(32)).hexdigest()[:32]
        self.log = os.path.join(os.path.dirname(exe), 'server.log')

    def command(self):
        return [self.exe, '-m', self.model, '--host', '127.0.0.1', '--port', str(self.port), '--api-key', self.key,
                '-c', str(2048 * self.slots), '-np', str(self.slots), '-t', str(self.threads),
                '-ngl', '99' if self.gpu else '0', '-cram', '0', '--no-webui']

    def start(self, timeout=300, poll=0.25):
        import atexit
        import socket
        import subprocess
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        if not _LIVE_SERVERS:
            atexit.register(_stop_all)
        with open(self.log, 'wb') as log:
            self.proc = subprocess.Popen(self.command(), stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                         env=_server_env(self.exe), cwd=os.path.dirname(self.exe),
                                         creationflags=_NO_WINDOW,
                                         preexec_fn=_die_with_parent if os.name != 'nt' else None)
        _LIVE_SERVERS.add(self)
        try:
            self.job = _kill_on_close(self.proc)
        except Exception:
            self.job = None
        try:
            end = time.time() + timeout
            while time.time() < end:
                if self.proc.poll() is not None:
                    raise OSError('the translator stopped while starting (%s)' % self._log_tail())
                try:
                    if self._get('/health', 5).get('status') == 'ok':
                        return self
                except Exception:
                    pass
                time.sleep(poll)
            raise OSError('the translator did not start in %d s' % timeout)
        except BaseException:
            self.stop()
            raise

    def _log_tail(self):
        try:
            with open(self.log, 'rb') as f:
                lines = [x for x in f.read().decode('utf-8', 'replace').splitlines() if x.strip()]
            return (lines[-1] if lines else 'exit code %s' % self.proc.returncode)[:200]
        except OSError:
            return 'exit code %s' % self.proc.returncode

    def _opener(self):
        import urllib.request
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _get(self, path, timeout):
        import urllib.request
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path),
                                   headers={'Authorization': 'Bearer ' + self.key})
        with self._opener().open(r, timeout=timeout) as f:
            return json.load(f)

    def chat(self, prompt, temperature=0.0, max_tokens=256, seed=0, timeout=600):
        import urllib.request
        body = dict(LLM_SAMPLING, messages=[{'role': 'user', 'content': prompt}], temperature=temperature,
                    max_tokens=max_tokens, seed=seed)
        r = urllib.request.Request('http://127.0.0.1:%d/v1/chat/completions' % self.port,
                                   data=json.dumps(body).encode('utf-8'),
                                   headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        with self._opener().open(r, timeout=timeout) as f:
            return json.load(f)['choices'][0]['message']['content'] or ''

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        import subprocess
        p, self.proc = self.proc, None
        _LIVE_SERVERS.discard(self)
        if p is not None and p.poll() is None:
            try:
                p.kill()
                p.wait(10)
            except (OSError, subprocess.SubprocessError):
                pass
        if self.job:
            import ctypes
            job, self.job = self.job, None
            ctypes.WinDLL('kernel32').CloseHandle(ctypes.c_void_p(job))


def start_llm(threads=0, progress=None, server_class=None):
    p = progress or _nothing
    server_class = server_class or LlamaServer
    if not llm_model_installed():
        p('Downloading the translation model')
        llm_download_model(p)
    tried = []
    why_cpu = []
    if vulkan_loader():
        try:
            if not llama_installed('vulkan'):
                llama_download('vulkan', p)
            cards = gpu_devices(llama_exe('vulkan'))
            if cards:
                p('Starting the translator on the graphics card')
                s = server_class(llama_exe('vulkan'), llm_model_path(), True, threads).start()
                try:
                    ok = _first_answer(s)
                except BaseException:
                    s.stop()
                    raise
                if ok:
                    s.cards = cards
                    return s
                s.stop()
                tried.append('the graphics card gave no answer')
            else:
                why_cpu.append('Vulkan lists no graphics card it can use')
        except Exception as e:
            tried.append(translation_io._error(e))
    else:
        why_cpu.append('no Vulkan driver on this computer')
    if not llama_installed('cpu'):
        llama_download('cpu', p)
    p('Starting the translator on the processor')
    s = server_class(llama_exe('cpu'), llm_model_path(), False, threads).start()
    s.fallback = tried
    s.why_cpu = why_cpu + ['the graphics card failed: %s' % t for t in tried]
    return s


def _first_answer(server):
    try:
        return bool(server.chat(LLM_PROMPT % 'Hallo Welt', max_tokens=16, timeout=120).strip())
    except Exception:
        return False


LLM_ASCII = {'–': '-', '—': '-', '‒': '-', '―': '-', '−': '-', '…': '...',
             '→': '->', '←': '<-', '⇒': '=>', '×': 'x', '‘': "'", '’': "'",
             '‚': "'", '“': '"', '”': '"', '„': '"', ' ': ' ', ' ': ' ', '​': '',
             '•': '-', '±': '+/-', '≤': '<=', '≥': '>=', '≈': '~', '÷': '/'}
RX_LLM_TALK = re.compile(r"\b(?:breakdown|explanation|translat\w*|literally|in english|the original (?:text|sentence)|"
                         r"the source (?:text|sentence)|here is the)\b", re.I)
RX_LLM_PREFACE = re.compile(r'^\s*(?:english|translation|english translation|answer)\s*:\s*', re.I)
QUOTES = (('"', '"'), ("'", "'"), ('“', '”'), ('‘', '’'), ('「', '」'), ('『', '』'))


def llm_output(src, out):
    o = (out or '').strip()
    o = RX_LLM_PREFACE.sub('', o).strip()
    if not o or '\n' in o or '\r' in o:
        return LLM_JUNK
    for a, b in QUOTES:
        if len(o) > 2 and o.startswith(a) and o.endswith(b) and not src.strip().startswith(a) and \
                a not in o[1:-1] and b not in o[1:-1]:
            o = o[1:-1].strip()
            break
    if RX_LLM_TALK.search(o) and not RX_LLM_TALK.search(src) and len(o.split()) > 3:
        if not re.search('[翻译譯訳번역]', src):
            return LLM_JUNK
    if len(o) > 40 + 8 * len(src):
        return LLM_JUNK
    o = ''.join(LLM_ASCII.get(c, c) for c in unicodedata.normalize('NFKC', o))
    if any(ord(c) > 127 for c in o):
        o = ''.join(c for c in unicodedata.normalize('NFKD', o) if not unicodedata.combining(c) or c in src)
        o = unicodedata.normalize('NFC', o)
    plain = set(re.findall(r'\d+', src))
    o = RX_THOUSANDS.sub(lambda m: m.group(0).replace(',', '') if m.group(0).replace(',', '') in plain and
                         m.group(0) not in src else m.group(0), o)
    return ' '.join(o.split())


class LlmEngine(object):
    def __init__(self, lang, server):
        self.lang = lang
        self.server = server
        self.name = LLM_NAME

    def prompt(self, text):
        return (LLM_PROMPT_ZH if self.lang == 'zh' else LLM_PROMPT) % text

    def one(self, text, temperature=0.0, seed=0):
        try:
            raw = self.server.chat(self.prompt(text), temperature, min(512, 4 * len(text) + 32), seed)
        except Exception:
            if not self.server.alive():
                raise OSError('the translator stopped')
            return LLM_JUNK
        return llm_output(text, raw)

    def translate(self, texts, progress=None, batch=32, beam=4, n=1):
        import concurrent.futures
        p = progress or _nothing
        jobs = [(i, k) for i in range(len(texts)) for k in range(n)]
        out = [None] * len(texts) if n == 1 else [[None] * n for _t in texts]
        ex = concurrent.futures.ThreadPoolExecutor(getattr(self.server, 'slots', LLM_SLOTS))
        try:
            futs = dict((ex.submit(self.one, texts[i], 0.0 if n == 1 else 0.7, k + 1), (i, k)) for i, k in jobs)
            done, last = 0, 0
            answered, waiting = set(), 0
            for f in concurrent.futures.as_completed(futs):
                i, k = futs[f]
                if n == 1:
                    out[i] = f.result()
                else:
                    out[i][k] = f.result()
                done += 1
                answered.add(i * n + k)
                while waiting in answered:
                    waiting += 1
                if done - last >= 8 or done == len(jobs):
                    last = done
                    p(done // n, len(texts), texts[jobs[min(waiting, len(jobs) - 1)][0]])
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        return out

    def close(self):
        self.server.stop()


PROTECT = re.compile(r'(\|[cC][0-9a-fA-F]{8}|\|[rRnN]|%(?:\d+\$)?[sd]|\\[n"\\]|\r\n|[\r\n]|'
                     r'<[A-Za-z0-9]{4},[A-Za-z0-9]+(?:,%)?>)')
COLOR = re.compile(r'\|[cC][0-9a-fA-F]{8}$|\|[rR]$')
SPLIT = re.compile(r'([\u3002\uff01\uff1f\uff1b!?;\u2026]+|[\u3010\u3011\[\]\uff08\uff09()\u300a\u300b\u300c\u300d'
                   r'\u300e\u300f\u201c\u201d\u3008\u3009])')
PUNCT = {'\u3002': '.', '\uff01': '!', '\uff1f': '?', '\uff1b': ';', '\u2026': '...', '\u3010': '[', '\u3011': ']',
         '\uff08': '(', '\uff09': ')', '\u300a': '[', '\u300b': ']', '\u300c': "'", '\u300d': "'", '\u300e': "'",
         '\u300f': "'", '\u201c': "'", '\u201d': "'", '\u3008': '[', '\u3009': ']', '\uff0c': ',', '\u3001': ',',
         '\uff1a': ':', '\uff5e': '~', '\u3000': ' ', '\u00b7': '\u00b7'}
LONG = {'zh': 24, 'ja': 30, 'ko': 40}
RX_LEVEL_END = re.compile(r'^(.*?\S)(\s*(?:Lv|LV|lv)\.?\s*\d+)$', re.S)
CLAUSE = re.compile(r'(\s*[，,、：:]\s*)')
OPENING = '([<'
CLOSING = ')]>.,!?;:'
RX_MULT_ZH = re.compile(r'(\d+(?:\.\d+)?)[ \t]*([\u767e\u5343\u4e07\u4ebf])')
MULT_ZH = {'\u767e': 100, '\u5343': 1000, '\u4e07': 10000, '\u4ebf': 100000000, 'w': 10000, 'W': 10000}
RX_MULT_W = re.compile(r'(\d+(?:\.\d+)?)[ \t]*([wW])(?![A-Za-z])')


ASCII_PUNCT = dict((c, chr(c - 0xfee0)) for c in range(0xff01, 0xff5f))
ASCII_PUNCT.update((ord(c), v) for c, v in PUNCT.items())


def _ascii_punct(s):
    return s.translate(ASCII_PUNCT)


def _expand_mult(m):
    v = float(m.group(1)) * MULT_ZH[m.group(2)]
    return '%d' % round(v) if abs(v - round(v)) < 1e-6 else ('%f' % v).rstrip('0').rstrip('.')


_NUM_ZH = '零〇一二两三四五六七八九十百千万亿'
RX_NUMERAL_RUN_ZH = re.compile(r'(?<![\d.' + _NUM_ZH + r'])[一二两三四五六七八九'
                               r'十][' + _NUM_ZH + r']+(?![\d' + _NUM_ZH + r'])(?!分之)')
RX_PERCENT_ZH = re.compile(r'百分之[ \t]*(?:(\d+(?:\.\d+)?)|([零〇一二两三四'
                           r'五六七八九十百千]+)(?:点([零〇一二'
                           r'三四五六七八九]+))?)')
RX_DECIMAL_UNIT_ZH = re.compile(r'(?<![\d.' + _NUM_ZH + r'])([一二两三四五六七八'
                                r'九])点([零〇一二三四五六七八九]+)'
                                r'([千万亿])')
_BIG_UNITS_ZH = '百千万亿'
_DIGITS_ZH = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5,
              '六': 6, '七': 7, '八': 8, '九': 9}


def _digits_of(s):
    return ''.join(str(_DIGITS_ZH[c]) for c in s)


def _terms_spans(s, lang):
    spans = []
    for src, _en in _terms(lang):
        if len(src) >= 2:
            k = s.find(src)
            while k >= 0:
                spans.append((k, k + len(src)))
                k = s.find(src, k + 1)
    return spans


def _thousands(v):
    if abs(v - round(v)) < 1e-6:
        return '{:,}'.format(int(round(v)))
    return ('%f' % v).rstrip('0').rstrip('.')


def zh_numerals(s, lang='zh'):
    if not any(c in s for c in _NUM_ZH):
        return s
    from doctor.translation import tr_pair_check

    def pct(m):
        if m.group(1):
            return m.group(1) + '%'
        w = m.group(2)
        v = 100 if w == '百' else tr_pair_check._zh_value(w)
        if v is None and w == '零':
            v = 0
        if v is None:
            return m.group(0)
        return '%d%s%%' % (v, '.' + _digits_of(m.group(3)) if m.group(3) else '')

    s = RX_PERCENT_ZH.sub(pct, s)

    def dec(m):
        v = float(_digits_of(m.group(1)) + '.' + _digits_of(m.group(2))) * MULT_ZH[m.group(3)]
        return _thousands(v)

    s = RX_DECIMAL_UNIT_ZH.sub(dec, s)
    spans = None

    def run(m):
        nonlocal spans
        w = m.group(0)
        if not any(c in _BIG_UNITS_ZH for c in w):
            return w
        v = tr_pair_check._zh_value(w)
        if not v or v == 1:
            return w
        if spans is None:
            spans = _terms_spans(s, lang)
        if any(a < m.end() and m.start() < b for a, b in spans):
            return w
        return _thousands(v)
    return RX_NUMERAL_RUN_ZH.sub(run, s)


class Plan(object):
    def __init__(self, lang, text=''):
        self.lang = lang
        self.text = text
        self.script = SCRIPT_OF[lang]
        self.parts = []

    def needs(self, s):
        return bool(self.script.search(s))

    def add_core(self, s):
        m = re.match(r'^(\s*[^\w]*)(.*?)([^\w]*\s*)$', s, re.S)
        if m.group(1):
            self.parts.append(('lit', _ascii_punct(m.group(1))))
        if m.group(2):
            if self.needs(m.group(2)):
                self.add_mt(m.group(2))
            else:
                self.parts.append(('lit', _ascii_punct(m.group(2))))
        if m.group(3):
            self.parts.append(('lit', _ascii_punct(m.group(3))))

    def add_mt(self, s):
        m = RX_LEVEL_END.match(s)
        if m and self.needs(m.group(1)):
            self.parts.append(('mt', m.group(1)))
            self.parts.append(('lit', m.group(2)))
        else:
            self.parts.append(('mt', s))

    def add_text(self, s):
        for i, chunk in enumerate(SPLIT.split(s)):
            if not chunk:
                continue
            if i % 2:
                self.parts.append(('lit', _ascii_punct(chunk)))
                continue
            core = chunk.strip()
            lead = chunk[:len(chunk) - len(chunk.lstrip())]
            trail = chunk[len(chunk.rstrip()):]
            m = re.match(r'^([^\w]*)(.*?)([^\w]*)$', core, re.S)
            pre, mid, post = m.group(1), m.group(2), m.group(3)
            if lead:
                self.parts.append(('lit', _ascii_punct(lead)))
            if pre:
                self.parts.append(('lit', _ascii_punct(pre)))
            if mid and self.needs(mid):
                if len(mid) > LONG.get(self.lang, 90):
                    for k, cl in enumerate(CLAUSE.split(mid)):
                        if k % 2:
                            self.parts.append(('lit', _ascii_punct(cl)))
                        elif cl.strip():
                            self.add_core(cl)
                else:
                    self.add_mt(mid)
            elif mid:
                self.parts.append(('lit', _ascii_punct(mid)))
            if post:
                self.parts.append(('lit', _ascii_punct(post)))
            if trail:
                self.parts.append(('lit', _ascii_punct(trail)))


def plan(text, lang):
    pl = Plan(lang, text)
    pieces = PROTECT.split(text)
    i = 0
    n = len(pieces)
    while i < n:
        s = pieces[i]
        if i % 2:
            pl.parts.append(('code', s))
            i += 1
            continue
        run = [s]
        codes = []
        j = i
        while (j + 2 < n and COLOR.match(pieces[j + 1]) and _tiny(pieces[j], pl) and _tiny(pieces[j + 2], pl)):
            codes.append(pieces[j + 1])
            run.append(pieces[j + 2])
            j += 2
        if len(run) >= 3:
            pl.parts.append(('run', ''.join(run), codes))
            i = j + 1
            continue
        if s:
            pl.add_text(s)
        i += 1
    pl.parts = [('lit', RX_MULT_W.sub(_expand_mult, p[1])) if p[0] == 'lit' else p for p in pl.parts]
    return pl


def _tiny(s, pl):
    return 1 <= len(s) <= 2 and all(pl.script.match(c) for c in s)


def segments_of(pl):
    return [p[1] for p in pl.parts if p[0] in ('mt', 'run')]


def model_input(s, lang):
    return inject(expand_numbers(s, lang), lang)


def expand_numbers(s, lang):
    s = unicodedata.normalize('NFKC', s)
    s = RX_MULT_W.sub(_expand_mult, s)
    if lang in ('zh', 'ja'):
        s = RX_MULT_ZH.sub(_expand_mult, s)
        s = zh_numerals(s, lang)
    if lang == 'ko':
        s = RX_ENHANCE_KO.sub(r'+\1', s)
        s = RX_EOK_MAN_KO.sub(lambda m: '%d' % (int(m.group(1)) * 10 ** 8 + int(m.group(2)) * MULT_KO[m.group(3)]), s)
        s = RX_MAN_CHEON_KO.sub(lambda m: '%d' % (int(m.group(1)) * 10 ** 4 + int(m.group(2)) * 1000), s)
        s = RX_MAN_REST_KO.sub(lambda m: '%d' % (int(m.group(1)) * 10 ** 4 + int(m.group(2))), s)
        s = RX_MULT_KO.sub(_expand_mult_ko, s)
    return s


RX_MULT_KO = re.compile(r'(\d+(?:\.\d+)?)\s*(\ucc9c\ub9cc|\ubc31\ub9cc|\uc2ed\ub9cc|\ub9cc|\uc5b5)(?!\ud07c)')
MULT_KO = {'\ucc9c\ub9cc': 10 ** 7, '\ubc31\ub9cc': 10 ** 6, '\uc2ed\ub9cc': 10 ** 5, '\ub9cc': 10 ** 4,
           '\uc5b5': 10 ** 8}
RX_EOK_MAN_KO = re.compile(r'(?<![\d.])(\d+)\s*\uc5b5\s*(\d+)\s*(\ucc9c\ub9cc|\ubc31\ub9cc|\uc2ed\ub9cc|\ub9cc)'
                           r'(?!\ud07c)')
RX_MAN_CHEON_KO = re.compile(r'(?<![\d.])(\d+)\ub9cc\s*(\d)\ucc9c(?![\d.\ub9cc])')
RX_MAN_REST_KO = re.compile(r'(?<![\d.])(\d+)\ub9cc(\d{1,4})(?![\d.\ub9cc\ucc9c\ubc31\uc5b5])')


def _expand_mult_ko(m):
    v = float(m.group(1)) * MULT_KO[m.group(2)]
    return '%d' % round(v) if abs(v - round(v)) < 1e-6 else ('%f' % v).rstrip('0').rstrip('.')


RX_ENHANCE_KO = re.compile(r'(?<![\d.])\+?(\d+)\s*\uac15(?!\ud654)')
_TERMS = {}


def _terms(lang):
    if lang not in _TERMS:
        _TERMS[lang] = sorted(terms.TERMS.get(lang, []), key=lambda t: -len(t[0]))
    return _TERMS[lang]


def glossary(s, lang):
    k = unicodedata.normalize('NFKC', s.strip())
    for src, en in _terms(lang):
        if k == src:
            return en
    return None


def inject(s, lang):
    if lang not in terms.TERMS:
        return s
    pad = ' ' if lang in SPACELESS else ''
    for src, en in _terms(lang):
        if len(src) >= 2 and src in s:
            s = s.replace(src, pad + en + pad)
    return ' '.join(s.split()) if pad else s


def split_verb(s, lang):
    for src, en in terms.VERBS.get(lang, []):
        if s.startswith(src) and SCRIPT_OF[lang].search(s[len(src):]):
            return en, s[len(src):].strip()
    for src, en in terms.SUFFIX_VERBS.get(lang, []):
        if s.endswith(src) and SCRIPT_OF[lang].search(s[:-len(src)]):
            return en, s[:-len(src)].strip()
    return None


def translate_sources(sources, lang, engine, progress=None):
    out, verb, todo = {}, {}, collections.OrderedDict()
    for s in sources:
        g = glossary(s, lang)
        if g:
            out[s] = g
            continue
        v = split_verb(s, lang)
        if v:
            verb[s] = v
            if not glossary(v[1], lang):
                i = model_input(v[1], lang)
                if SCRIPT_OF[lang].search(i):
                    todo.setdefault(i, []).append(v[1])
                else:
                    out.setdefault(v[1], i)
            continue
        i = model_input(s, lang)
        if not SCRIPT_OF[lang].search(i):
            out[s] = i
            continue
        todo.setdefault(i, []).append(s)
    inputs = list(todo)
    outs = engine.translate(inputs, progress) if inputs else []
    bad = [k for k, (i, o) in enumerate(zip(inputs, outs)) if not good_output(i, o)]
    if bad:
        if progress:
            progress(len(inputs), len(inputs))
        alts = engine.translate([inputs[k] for k in bad], None, beam=8, n=8)
        lost = []
        for k, hyps in zip(bad, alts):
            ok = [h for h in hyps if good_output(inputs[k], h)]
            if ok:
                outs[k] = ok[0]
            else:
                lost.append(k)
        cut = cut_translations([inputs[k] for k in lost], lang, engine)
        rest = [inputs[k] for k in lost if not (cut.get(inputs[k]) and good_output(inputs[k], cut[inputs[k]]))]
        cut.update(cut_translations(rest, lang, engine, RX_SYMBOL_CUT))
        for k in lost:
            if cut.get(inputs[k]) and good_output(inputs[k], cut[inputs[k]]):
                outs[k] = cut[inputs[k]]
            elif '\u2047' in outs[k] or outs[k].strip().rstrip('.').lower() in JUNK or junk_output(inputs[k], outs[k]):
                outs[k] = ''
    by_src = {}
    for i, o in zip(inputs, outs):
        for s in todo[i]:
            by_src[s] = clean_output(s, o)
    for s in sources:
        if s in out:
            continue
        if s in verb:
            en, rest = verb[s]
            r = glossary(rest, lang) or by_src.get(rest) or out.get(rest)
            if r:
                r = re.sub(r'^(?:the|a|an)\s+', '', r, flags=re.I)
                out[s] = en + ' ' + r
            continue
        out[s] = by_src.get(s)
    return out, len(inputs)


RX_NUMBER_TOKEN = re.compile(r'((?:[A-Za-z]+[.-]?\s*)?[-+]?\d+(?:\.\d+)?%?)')


def cut_translations(inputs, lang, engine, at=None):
    rx = at or RX_NUMBER_TOKEN
    cuts = {s: rx.split(s) for s in inputs}
    words = list(collections.OrderedDict.fromkeys(
        p.strip() for parts in cuts.values() for p in parts[0::2] if SCRIPT_OF[lang].search(p)))
    if not words:
        return {}
    tw = {w: clean_output(w, o) for w, o in zip(words, engine.translate(words, None))}

    def bad(w, t):
        return not t or '\u2047' in t or SCRIPT_OF[lang].search(t) or junk_output(w, t)
    again = [w for w in words if bad(w, tw[w])]
    if again:
        for w, hyps in zip(again, engine.translate(again, None, beam=8, n=8)):
            ok = [h for h in (clean_output(w, x) for x in hyps) if not bad(w, h)]
            tw[w] = ok[0] if ok else None
    out = {}
    for s, parts in cuts.items():
        en = []
        for i, p in enumerate(parts):
            p = p.strip()
            if i % 2 == 0 and SCRIPT_OF[lang].search(p):
                t = tw.get(p)
                if bad(p, t):
                    en = None
                    break
                en.append((0, t))
            elif p:
                en.append((i % 2, p if at is None else _ascii_punct(p)))
        if en:
            out[s] = ' '.join(t for _k, t in en) if at is None else _join_cut(en)
    return out


RX_SYMBOL_CUT = re.compile(r'(\s*(?:[+=\u00b7/\uff0c,\u3001\uff1a:\-~\uff5e]|(?<!\d)\.(?!\d))\s*)')


def _join_cut(parts):
    out = ''
    for k, p in parts:
        if k:
            out += {'+': ' + ', '=': ' = ', '-': ' - ', '~': '~', ',': ', ', ':': ': ', '.': '. '}.get(p, p)
        else:
            out += p
    return out.strip()


def junk_output(i, o):
    return bool(RX_CJK_OUTPUT.search(o) or (RX_JUNK_OUTPUT.search(o) and not RX_JUNK_OUTPUT.search(i)))


RX_END = re.compile(r'[.!?\u3002\uff01\uff1f]$')


JUNK = frozenset(('about us', 'contact us', 'home', 'main page', 'shh', 'see also', 'external links', 'references',
                  'notes', 'school', 'category'))


def good_output(i, o):
    if '\u2047' in o or not o.strip() or o.strip().rstrip('.').lower() in JUNK:
        return False
    if junk_output(i, o):
        return False
    from doctor.translation import tr_pair_check
    o = fix_numbers(i, o)
    b = collections.Counter(tr_pair_check.numbers(tr_pair_check.without_thousands(o), origin=False))
    for lst in [tr_pair_check.numbers(tr_pair_check.without_thousands(i))] + tr_pair_check.zh_readings(
        tr_pair_check.without_thousands(i), list(b.elements())
    ):
        a = collections.Counter(lst)
        if set((a - b) + (b - a)) <= {'1'}:
            return True
    return False


RX_CJK_OUTPUT = re.compile('[' + HAN + KANA + HANGUL + ']')
RX_JUNK_OUTPUT = re.compile(r'\[email[^\]]*\]|@[A-Za-z0-9-]+\.[A-Za-z]{2,}|\bOVERSEAS WEDDING\b|https?://|www\.|'
                            r'\bPowered by\b|\bWordPress\b|\bPage Top\b|[■-◿]', re.I)


RX_LANG_TAG = re.compile(r'>>\w+<<\s*')


def clean_output(src, out):
    out = ' '.join(RX_LANG_TAG.sub('', out).split())
    if out.startswith('Category:') and ':' not in src and '\uff1a' not in src:
        out = out[len('Category:'):].strip()
    if not re.search('[(\uff08]', src):
        out = re.sub(r'\s*\([^()]*\)', '', out).strip() or out
    if out.endswith('.') and not out.endswith('...') and not RX_END.search(src.strip()):
        out = out[:-1]
    return RX_HO_KO.sub(r'No. \1', out)


RX_HO_KO = re.compile(r'(\d+)\s*\ud638(?![\uac00-\ud7a3])')


def _spread(words, codes):
    k = len(codes) + 1
    n = len(words)
    at = collections.defaultdict(list)
    for c_i, code in enumerate(codes):
        at[min(n, max(1, round((c_i + 1) * n / k)))].append(code)
    out = []
    for w_i, w in enumerate(words):
        if at.get(w_i):
            out.append(''.join(at[w_i]) + w)
        else:
            out.append(w)
    s = ' '.join(out)
    if at.get(n):
        s += ''.join(at[n])
    return s


def assemble(pl, tr):
    items = []
    for p in pl.parts:
        if p[0] == 'code':
            items.append(('code', p[1]))
        elif p[0] == 'lit':
            items.append(('lit', p[1]))
        elif p[0] == 'mt':
            t = tr.get(p[1])
            items.append(('mt', t) if t else ('lit', p[1]))
        else:
            t = tr.get(p[1])
            if not t:
                return None
            items.append(('mt', _spread(t.split(), p[2])))
    out = []
    last_vis = None
    pending = []
    for kind, s in items:
        if kind == 'code':
            pending.append(s)
            if s.lower() in ('|n', '\\n', '\n', '\r\n', '\r'):
                last_vis = None
            continue
        if not s:
            continue
        if kind == 'mt' and last_vis is not None and last_vis[1].rstrip()[-1:] in (',', ';'):
            s = _lower_first(s)
        if last_vis is not None and ('mt' in (kind, last_vis[0])) and _needs_space(last_vis[1], s):
            k = 0
            while k < len(pending) and pending[k].lower() == '|r':
                k += 1
            out.extend(pending[:k])
            pending = pending[k:]
            out.append(' ')
        out.extend(pending)
        pending = []
        out.append(s)
        last_vis = (kind, s)
    out.extend(pending)
    return ''.join(out)


CLAUSE_WORDS = set('and but or the a an it its this that these those then when if with for to of in on at by each '
                   'every deal deals increase increases increased reduce reduces reduced slow slows slowed lasts last '
                   'can will also while after before which who and makes make causes cause gives give gains gain '
                   'restores restore recovers recover heals heal is are was were has have'.split())


def _lower_first(s):
    w = re.match(r'[A-Za-z]+', s)
    if w and w.group(0).lower() in CLAUSE_WORDS and not w.group(0).isupper():
        return s[0].lower() + s[1:]
    return s


def _needs_space(left, right):
    a, b = left[-1], right[0]
    if a.isspace() or b.isspace():
        return False
    if a in OPENING or b in CLOSING:
        return False
    left_ok = a.isalnum() or a in ')]>.!?;:,%\'"'
    right_ok = b.isalnum() or b in OPENING
    return left_ok and right_ok


def entry_plans(e, lang):
    tx = e.get('_tx') or {}
    text = e['text']
    if tx.get('comma') and not tx.get('quoted'):
        return [plan(x, lang) for x in text.split(',')], 'comma'
    if tx.get('quoted') and '","' in text:
        return [plan(x, lang) for x in text.split('","')], 'quoted'
    return [plan(text, lang)], None


NUMBER_WORDS = {
    'one': 1,
    'two': 2,
    'three': 3,
    'four': 4,
    'five': 5,
    'six': 6,
    'seven': 7,
    'eight': 8,
    'nine': 9,
    'ten': 10,
    'eleven': 11,
    'twelve': 12,
    'fifteen': 15,
    'twenty': 20,
    'thirty': 30,
    'forty': 40,
    'fifty': 50,
    'sixty': 60,
    'seventy': 70,
    'eighty': 80,
    'ninety': 90,
    'hundred': 100,
    'once': 1,
    'twice': 2,
    'thrice': 3,
    'double': 2,
    'triple': 3,
}
RX_NUMBER_WORD = re.compile(r'\b(?:(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)-(one|two|three|four|'
                            r'five|six|seven|eight|nine)|(' + '|'.join(NUMBER_WORDS) + r'))\b', re.I)
RX_ORDINAL_SRC = re.compile(r'(\d+)\s*(?:\ucc28|\ubc88\uc9f8|\u756a\u76ee)|\u7b2c\s*(\d+)')
ORDINAL_WORDS = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6, 'seventh': 7, 'eighth': 8,
                 'ninth': 9, 'tenth': 10}
RX_ORDINAL_WORD = re.compile(r'\b(?:' + '|'.join(ORDINAL_WORDS) + r')\b', re.I)
RX_BIG_NUMBER = re.compile(r'(\d+(?:\.\d+)?)\s*(thousand|million|billion)\b', re.I)
BIG = {'thousand': 10 ** 3, 'million': 10 ** 6, 'billion': 10 ** 9}


def fix_numbers(src, out):
    from doctor.translation import tr_pair_check
    missing = collections.Counter(tr_pair_check.numbers(tr_pair_check.without_thousands(src))) - \
        collections.Counter(tr_pair_check.numbers(tr_pair_check.without_thousands(out), origin=False))
    if not missing:
        return out

    def big(m):
        v = float(m.group(1)) * BIG[m.group(2).lower()]
        v = '%d' % round(v) if abs(v - round(v)) < 1e-6 else str(v)
        if missing.get(v):
            missing[v] -= 1
            return v
        return m.group(0)

    def put(m):
        if m.group(1):
            v = str(NUMBER_WORDS[m.group(1).lower()] + NUMBER_WORDS[m.group(2).lower()])
            word = ''
        else:
            v = str(NUMBER_WORDS[m.group(3).lower()])
            word = ' times' if m.group(3).lower() in ('once', 'twice', 'thrice') else ''
        if missing.get(v):
            missing[v] -= 1
            return v + word
        return m.group(0)
    ordinals = set(a or b for a, b in RX_ORDINAL_SRC.findall(src))

    def nth(m):
        v = str(ORDINAL_WORDS[m.group(0).lower()])
        if v in ordinals and missing.get(v):
            missing[v] -= 1
            return v + ({'1': 'st', '2': 'nd', '3': 'rd'}.get(v, 'th'))
        return m.group(0)
    pieces = PROTECT.split(out)
    for k in range(0, len(pieces), 2):
        pieces[k] = RX_ORDINAL_WORD.sub(nth, RX_NUMBER_WORD.sub(put, RX_BIG_NUMBER.sub(big, pieces[k])))
    return ''.join(pieces)


def numbers_source(pl):
    return ' '.join(expand_numbers(p[1], pl.lang) if p[0] in ('mt', 'run') else p[1]
                    for p in pl.parts if p[0] != 'code')


RX_THOUSANDS = re.compile(r'(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,]|\.\d)')


def square_brackets(src, out):
    from doctor.translation import translation_io
    for t in dict.fromkeys(translation_io.false_references(src, out)):
        out = out.replace(t, '[' + t[1:-1] + ']')
    return out


def entry_translation(e, lang, tr):
    plans, join = entry_plans(e, lang)
    parts = []
    for pl in plans:
        s = assemble(pl, tr)
        if s is None:
            return None
        s = fix_numbers(numbers_source(pl), s)
        if '++' in s and '++' not in pl.text:
            s = s.replace('++', '+')
        s = square_brackets(pl.text, s)
        if join == 'comma':
            s = RX_THOUSANDS.sub(lambda m: m.group(0).replace(',', ''), s).replace(',', ';')
        parts.append(s)
    return {'comma': ',', 'quoted': '","'}.get(join, '').join(parts)


def translate_entries(entries, lang, engine, progress=None, language='', meter=None):
    p = progress or _nothing
    plans = {}
    wanted = collections.OrderedDict()
    for e in entries:
        if not SCRIPT_OF[lang].search(e['text']):
            continue
        pls, _join = entry_plans(e, lang)
        plans[e['id']] = pls
        for pl in pls:
            for s in segments_of(pl):
                wanted.setdefault(s, None)
    sources = list(wanted)
    t0 = time.time()

    def step(done, total, text=None):
        el = time.time() - t0
        left = el / done * (total - done) if done else 0
        p('Translating: %d of %d pieces, about %d s left' % (done, total, left))
        if meter is not None:
            meter.step(done, total, text)
    if meter is not None:
        meter.begin(t0)
    tr, n_inputs = translate_sources(sources, lang, engine, step)
    if meter is not None:
        meter.sources_done(time.time())
    result, rejected = {}, collections.Counter()
    for e in entries:
        if e['id'] not in plans:
            continue
        t = entry_translation(e, lang, tr)
        if t is None:
            rejected['not translated'] += 1
            continue
        t, _n = translation_io.unglue(e['text'], t, language)
        t = translation_io.fit_object_text(e, t)
        if t is None:
            rejected['too long for the classic game'] += 1
            continue
        errs = translation_io.check_entry(e, t, language)
        if errs:
            rejected[errs[0].split(' (')[0]] += 1
            continue
        result[e['id']] = t
    return result, {'pieces': n_inputs, 'seconds': round(time.time() - t0, 1), 'rejected': dict(rejected)}


def official_entries(entries, language=''):
    out = official_text.match(entries)
    by_id = dict((e['id'], e) for e in entries if e['id'] in out)
    for i in list(out):
        t = translation_io.fit_object_text(by_id[i], out[i])
        if t is None or translation_io.check_entry(by_id[i], t, language):
            del out[i]
        else:
            out[i] = t
    return out


def translate_map(path, out_file, progress=None, only=None, quality='best', lang=None, threads=0, images=False,
                  keep=None, log=None):
    t_job = time.time()
    p = progress or _nothing
    rep = {'state': None, 'error': None, 'file': None, 'entries': 0, 'language': '', 'model': None, 'translated': 0,
           'left': 0, 'rejected': {}, 'pieces': 0, 'seconds': 0, 'images': None, 'kept': 0, 'official': 0}
    if translation_io.output_is_input(path, out_file):
        rep.update(state='failed', error=translation_io.SAME_FILE)
        return rep
    try:
        p('reading map')
        mt = translation_io.map_text(path, p)
    except (Exception, SystemExit) as e:
        rep.update(state='failed', error='cannot read the map (%s)' % translation_io._error(e))
        return rep
    if only is not None:
        mt.entries, _extra = translation_io._only(mt.entries, only)
    rep['entries'] = len(mt.entries)
    if not mt.entries:
        rep['state'] = 'no_text'
        return rep
    kdoc = None
    if keep:
        try:
            kdoc = translation_io._load(keep)
        except (OSError, ValueError) as e:
            rep.update(state='failed', error='cannot read the translation file to keep (%s)' % translation_io._error(e))
            return rep
    lang = lang or detect_language(e['text'] for e in mt.entries)
    rep['language'] = lang
    if lang not in MODELS:
        rep.update(state='failed', error='the texts are not in a language the local translation knows (Chinese, '
                                         'Korean, Japanese, Russian, Vietnamese or Thai)')
        return rep
    name = LLM_NAME if quality == LARGE else model_for(lang, quality)
    rep['model'] = name
    t_load = time.time()
    try:
        if quality == LARGE:
            engine = LlmEngine(lang, start_llm(threads, p))
        else:
            if not installed(name):
                p('Downloading the translation model')
                download(name, p)
            p('Loading the translation model')
            engine = Engine(name, threads)
    except Exception as e:
        rep.update(state='failed', error='cannot get the translation model %s (%s)' % (name, translation_io._error(e)))
        return rep
    meter = TranslationLog(engine, quality, lang, log, t_job, t_load, os.path.basename(path))
    try:
        return meter.finish(_translate_loaded(path, out_file, p, mt, rep, kdoc, lang, name, engine, images, meter))
    except OSError as e:
        if quality != LARGE:
            raise
        rep.update(state='failed', error='cannot get the translation model %s (%s)' % (name, translation_io._error(e)))
        return meter.finish(rep)
    finally:
        engine.close()


def _translate_loaded(path, out_file, p, mt, rep, kdoc, lang, name, engine, images, meter=None):
    if images:
        n, _lang, err = translation_io.add_images(mt, path, p)
        rep['images'] = {'entries': n, 'error': err}
        rep['entries'] = len(mt.entries)
    kept = {}
    if kdoc is not None:
        texts = dict((e['id'], e['text']) for e in mt.entries)
        for t in kdoc.get('entries') or []:
            if isinstance(t, dict) and isinstance(t.get('id'), str) and isinstance(t.get('translation'), str) and \
                    t['translation'] and isinstance(t.get('text'), str) and texts.get(t['id']) == t['text']:
                kept[t['id']] = t['translation']
        by_text = dict((texts[i], tr) for i, tr in kept.items())
        for e in mt.entries:
            if e['id'] not in kept and e['text'] in by_text:
                kept[e['id']] = by_text[e['text']]
        rep['kept'] = len(kept)
    official = official_entries([e for e in mt.entries if e['id'] not in kept], lang) if lang == 'zh' else {}
    rep['official'] = len(official)
    result, info = translate_entries([e for e in mt.entries if e['id'] not in kept and e['id'] not in official],
                                     lang, engine, p, meter=meter)
    rep.update(info)
    result.update(official)
    result.update(kept)
    order = {'w3i': 0, 'wts': 1, 'object': 2, 'profile': 3, 'fdf': 4, 'script': 5, 'lua': 6, 'image': 7}
    entries = []
    for e in sorted(mt.entries, key=lambda e: order[e['source']]):
        x = translation_io.public(e)
        x['translation'] = result.get(e['id'], '')
        entries.append(x)
    rep['translated'] = sum(1 for x in entries if x['translation'])
    rep['left'] = len(entries) - rep['translated']
    doc = collections.OrderedDict([('format', translation_io.FORMAT), ('version', translation_io.VERSION),
                                   ('map', os.path.basename(path)), ('map_name', mt.map_name), ('language', ''),
                                   ('machine', {'model': name, 'from': lang}),
                                   ('help', list(translation_io.HELP)), ('entries', entries)])
    p('writing')
    part = out_file + '.part'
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
        rep.update(state='failed', error='cannot write the file (%s)' % translation_io._error(e))
        return rep
    rep.update(state='done', file=out_file)
    return rep


LOG_EVERY = 0.5
LOG_WINDOW = 10.0
LOG_TEXT = 60
NPU_CLASS_GUID = 'f01a9d53-3ff6-48d2-9f97-c8a7004be10c'
TIER_NAMES = {'best': 'Best', 'fast': 'Fast', LARGE: 'Large'}
_HARDWARE = {}


def cpu_name():
    if 'cpu' not in _HARDWARE:
        found = ''
        try:
            if os.name == 'nt':
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                    'HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0') as k:
                    found = winreg.QueryValueEx(k, 'ProcessorNameString')[0]
            else:
                with open('/proc/cpuinfo', encoding='utf-8', errors='replace') as f:
                    for line in f:
                        if line.lower().startswith('model name') and ':' in line:
                            found = line.split(':', 1)[1]
                            break
        except (OSError, ImportError):
            found = ''
        _HARDWARE['cpu'] = ' '.join(str(found or '').split())
    return _HARDWARE['cpu']


def present_devices(guid):
    if os.name != 'nt':
        return []
    import ctypes
    import release_uuid
    from ctypes import wintypes

    class _Guid(ctypes.Structure):
        _fields_ = [('b', ctypes.c_ubyte * 16)]

    class _DevInfo(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('ClassGuid', _Guid), ('DevInst', wintypes.DWORD),
                    ('Reserved', ctypes.c_void_p)]
    try:
        sa = ctypes.WinDLL('setupapi', use_last_error=True)
    except OSError:
        return []
    sa.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    sa.SetupDiGetClassDevsW.argtypes = (ctypes.POINTER(_Guid), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD)
    sa.SetupDiEnumDeviceInfo.argtypes = (ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DevInfo))
    sa.SetupDiGetDeviceRegistryPropertyW.argtypes = (ctypes.c_void_p, ctypes.POINTER(_DevInfo), wintypes.DWORD,
                                                     ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, wintypes.DWORD,
                                                     ctypes.POINTER(wintypes.DWORD))
    sa.SetupDiDestroyDeviceInfoList.argtypes = (ctypes.c_void_p,)
    g = _Guid()
    g.b[:] = list(release_uuid.UUID(guid).bytes_le)
    h = sa.SetupDiGetClassDevsW(ctypes.byref(g), None, None, 0x2)
    if not h or h == ctypes.c_void_p(-1).value:
        return []
    names = []
    try:
        for i in range(32):
            d = _DevInfo()
            d.cbSize = ctypes.sizeof(d)
            if not sa.SetupDiEnumDeviceInfo(h, i, ctypes.byref(d)):
                break
            buf = ctypes.create_unicode_buffer(512)
            for prop in (0xC, 0x0):
                if sa.SetupDiGetDeviceRegistryPropertyW(h, ctypes.byref(d), prop, None, buf, ctypes.sizeof(buf), None) \
                        and buf.value.strip():
                    names.append(' '.join(buf.value.split()))
                    break
    finally:
        sa.SetupDiDestroyDeviceInfoList(h)
    return names


def npu_names():
    if 'npu' not in _HARDWARE:
        found = []
        try:
            if os.name == 'nt':
                found = present_devices(NPU_CLASS_GUID)
            elif os.path.isdir('/sys/class/accel'):
                for n in sorted(os.listdir('/sys/class/accel')):
                    drv = os.path.join('/sys/class/accel', n, 'device', 'driver')
                    found.append('%s (%s)' % (n, os.path.basename(os.path.realpath(drv))) if os.path.exists(drv) else n)
        except Exception:
            found = []
        _HARDWARE['npu'] = found
    return list(_HARDWARE['npu'])


def _card_name(d):
    m = re.match(r'^(.*?)\s*\((\d+)\s*MiB\b', d)
    return '%s, %s MiB' % (m.group(1), m.group(2)) if m else d


def device_of(engine):
    info = {'backend': '', 'device': '', 'threads': 0, 'why_cpu': [], 'npu': npu_names()}
    cpu = cpu_name()
    server = getattr(engine, 'server', None)
    if server is not None:
        gpu = bool(getattr(server, 'gpu', False))
        info['threads'] = int(getattr(server, 'threads', 0) or 0)
        info['backend'] = 'llama.cpp %s, %s build, %d parallel slots' % (
            LLAMA_TAG, 'Vulkan' if gpu else 'CPU', int(getattr(server, 'slots', LLM_SLOTS) or LLM_SLOTS))
        if gpu:
            cards = [_card_name(c) for c in getattr(server, 'cards', None) or []]
            info['device'] = 'GPU (Vulkan): ' + (' + '.join(cards) if cards else 'the graphics card') + \
                ', the whole model on the card'
        else:
            info['device'] = 'CPU' + (': ' + cpu if cpu else '')
            info['why_cpu'] = list(getattr(server, 'why_cpu', None) or [])
        return info
    threads = int(getattr(engine, 'threads', 0) or 0)
    inter = int(getattr(engine, 'inter', 0) or 0)
    info['threads'] = threads
    try:
        import ctranslate2
        version = ' ' + ctranslate2.__version__
    except Exception:
        version = ''
    info['backend'] = 'CTranslate2%s, int8' % version + (
        ', %d batches at once x %d threads' % (inter, max(1, threads // inter)) if inter and threads else '')
    info['device'] = 'CPU' + (': ' + cpu if cpu else '')
    return info


def _short(text):
    t = ' '.join(str(text or '').split())
    return t if len(t) <= LOG_TEXT else t[:LOG_TEXT - 3] + '...'


def duration(s):
    s = max(0.0, float(s or 0))
    if s < 60:
        return '%.1f s' % s
    s = int(round(s))
    if s < 3600:
        return '%d min %02d s' % (s // 60, s % 60)
    return '%d h %02d min' % (s // 3600, s % 3600 // 60)


class TranslationLog(object):
    def __init__(self, engine, quality, lang, emit=None, t_job=None, t_load=None, map_name='', clock=time.time):
        self.clock = clock
        now = clock()
        self.emit = emit
        try:
            hw = device_of(engine)
        except Exception as e:
            hw = {'backend': '', 'device': 'unknown (%s)' % translation_io._error(e), 'threads': 0, 'why_cpu': [],
                  'npu': []}
        self.info = dict(hw, engine=getattr(engine, 'name', ''), tier=quality, language=lang, map=map_name)
        self.t_job = t_job or now
        self.t_load = t_load or now
        self.loaded = now
        self.t0 = self.t_pass = self.t_sources = None
        self.samples = collections.deque()
        self.done = self.total = 0
        self.last = 0.0
        self.text = ''

    def begin(self, t0):
        self.t0 = t0

    def step(self, done, total, text=None):
        now = self.clock()
        if self.t0 is None:
            self.t0 = now
        if self.t_pass is not None and done == self.done and total == self.total:
            return None
        self.done, self.total = int(done), int(total)
        if text:
            self.text = _short(text)
        self.samples.append((now, self.done))
        while len(self.samples) > 2 and now - self.samples[0][0] > LOG_WINDOW:
            self.samples.popleft()
        if self.done >= self.total and self.t_pass is None:
            self.t_pass = now
        if self.done < self.total and now - self.last < LOG_EVERY:
            return None
        self.last = now
        ev = self.event(now)
        if self.emit is not None:
            try:
                self.emit(ev)
            except Exception:
                pass
        return ev

    def speeds(self, now):
        el = max(1e-6, (self.t_pass or now) - (self.t0 or now))
        avg = self.done / el if self.done else 0.0
        t1, d1 = self.samples[0] if self.samples else (now, 0)
        cur = (self.done - d1) / (now - t1) if now - t1 >= 1.0 and self.done > d1 else avg
        left = (self.total - self.done) / avg if avg > 0 else None
        return cur, avg, left

    def event(self, now=None):
        now = self.clock() if now is None else now
        cur, avg, left = self.speeds(now)
        ev = {'type': 'mt_log', 'done': self.done, 'total': self.total, 'rate': round(cur, 2), 'avg': round(avg, 2),
              'elapsed': round(now - (self.t0 or now), 1), 'eta': None if left is None else round(left, 1),
              'text': self.text}
        ev.update(self.info)
        return ev

    def sources_done(self, t):
        self.t_sources = t

    def summary(self, rep):
        now = self.clock()
        pass_end = self.t_pass or self.t_sources or now
        model = max(0.0, pass_end - self.t0) if self.t0 is not None else 0.0
        s = dict(self.info)
        s.update(state=rep.get('state'), error=rep.get('error'), entries=rep.get('entries') or 0,
                 translated=rep.get('translated') or 0, official=rep.get('official') or 0, kept=rep.get('kept') or 0,
                 pieces=self.total or rep.get('pieces') or 0, done=self.done,
                 load_seconds=round(self.loaded - self.t_load, 1), model_seconds=round(model, 1),
                 retry_seconds=round(max(0.0, (self.t_sources or pass_end) - pass_end), 1),
                 total_seconds=round(now - self.t_job, 1),
                 avg=round(self.done / model, 2) if model and self.done else 0,
                 started=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.t_job)))
        return s

    def finish(self, rep):
        try:
            rep['log'] = self.summary(rep)
        except Exception:
            pass
        return rep


def log_lines(s):
    out = ['Translation log, %s' % s.get('started', '')]
    if s.get('map'):
        out.append('Map: %s' % s['map'])
    out.append('Engine: %s (%s), %s' % (s.get('engine'), TIER_NAMES.get(s.get('tier'), s.get('tier')),
                                       s.get('backend') or '?'))
    out.append('Device: %s' % (s.get('device') or '?') + (', %d threads' % s['threads'] if s.get('threads') else ''))
    for why in s.get('why_cpu') or []:
        out.append('  Not on the graphics card: %s' % why)
    for n in s.get('npu') or []:
        out.append('NPU: %s, not used (neither translation engine runs on an NPU)' % n)
    if s.get('language'):
        out.append('Language: %s to English' % LANGUAGE_NAMES.get(s['language'], s['language']))
    out.append('Pieces sent to the model: %d of %d (the distinct texts left after the game words and the official '
               'texts)' % (s.get('done') or 0, s.get('pieces') or 0))
    out.append('Loading the model: %s' % duration(s.get('load_seconds')))
    out.append('Model pass: %s, %.1f pieces per second on average' % (duration(s.get('model_seconds')),
                                                                      s.get('avg') or 0))
    if s.get('retry_seconds'):
        out.append('Second tries (pieces that lost a number or a word): %s' % duration(s['retry_seconds']))
    out.append('Total: %s' % duration(s.get('total_seconds')))
    res = 'Result: %s, %d of %d texts translated' % (s.get('state') or '?', s.get('translated') or 0,
                                                       s.get('entries') or 0)
    if s.get('official'):
        res += ", %d of them the game's official English" % s['official']
    if s.get('kept'):
        res += ', %d kept from a file' % s['kept']
    out.append(res + ('' if not s.get('error') else ' (%s)' % s['error']))
    return out


def log_path(map_path):
    return os.path.splitext(os.path.abspath(map_path))[0] + '_translation_log.txt'


def write_log(map_path, summary, fallback_dir=None):
    text = '\n'.join(log_lines(summary)) + '\n\n'
    for p in [log_path(map_path)] + ([os.path.join(fallback_dir, os.path.basename(log_path(map_path)))]
                                     if fallback_dir else []):
        try:
            with open(p, 'a', encoding='utf-8', newline='\n') as f:
                f.write(text)
            return p
        except OSError:
            continue
    return None
