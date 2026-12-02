# Opens and re-encrypts the TTP2-protected Lua modules with the key of the map's own loader.
import hashlib
import os
import re
import struct

from Crypto.Cipher import ChaCha20_Poly1305

from doctor.data.casc_wc3 import _lz4_block


RX_STUB = re.compile(r'^return require\("(__p_[0-9A-Za-z_]+)"\)\.run\("((?:[^"\\]|\\.)*)","([0-9a-f]{24})",'
                     r'"([0-9a-f]*)","([0-9a-f]{32})",\.\.\.\)\s*$', re.S)
RX_KEY = re.compile(r"crypto\.fromhex\(\s*require\s*\(?\s*['\"](__p_[0-9A-Za-z_]+)['\"]\s*\)?\s*\)")
RX_SHARE = re.compile(r"crypto\.fromhex\(\s*'([0-9a-f]{64})'\s*\)")
RX_AAD = re.compile(r"crypto\.open\(\s*key\s*,[^,]+,\s*'((?:[^'\\]|\\.)*)'\s*\.\.\s*id")


class TTP2Error(Exception):
    pass


class Stub(object):
    __slots__ = ('loader', 'id_lit', 'nonce', 'cipher', 'tag')

    def __init__(self, loader, id_lit, nonce, cipher, tag):
        self.loader, self.id_lit, self.nonce, self.cipher, self.tag = loader, id_lit, nonce, cipher, tag

    @property
    def id(self):
        return lua_short(self.id_lit)

    def body_text(self):
        return 'return require("%s").run("%s","%s","%s","%s",...)' % (
            self.loader, self.id_lit, self.nonce.hex(), self.cipher.hex(), self.tag.hex())


def lua_short(s):
    return re.sub(r'\\(\d{1,3}|.)', lambda m: chr(int(m.group(1))) if m.group(1).isdigit() else
                  {'n': '\n', 't': '\t', 'r': '\r', '0': '\0'}.get(m.group(1), m.group(1)), s)


def stub_of(body_text):
    m = RX_STUB.match(body_text)
    if not m:
        return None
    return Stub(m.group(1), m.group(2), bytes.fromhex(m.group(3)), bytes.fromhex(m.group(4)), bytes.fromhex(m.group(5)))


def _read_file(file_path):
    with open(file_path, 'rb') as f:
        return f.read()


def _lua_files(folder):
    for root, _d, files_ in os.walk(folder):
        for a in sorted(files_):
            if a.lower().endswith('.lua'):
                p = os.path.join(root, a)
                yield os.path.relpath(p, folder), p


class Protection(object):
    def __init__(self, folder, texts=None):
        self.folder = folder
        self._texts = texts
        self.loader = self.key_mod = None
        for details, txt in self._all_names():
            if 'crypto.open(' in txt and 'TPS1' in txt and RX_KEY.search(txt) and RX_SHARE.search(txt):
                self.loader = os.path.splitext(os.path.basename(details))[0]
                self.key_mod = RX_KEY.search(txt).group(1)
                share = bytes.fromhex(RX_SHARE.search(txt).group(1))
                aad = RX_AAD.search(txt)
                if not aad:
                    raise TTP2Error('the loader %s has no crypto.open(key, nonce, <prefix> .. id, ...)' % details)
                self.prefix = lua_short(aad.group(1)).encode('latin-1')
                break
        if not self.loader:
            raise TTP2Error('no TTP2 loader (crypto.open + TPS1 + the key module) among the .lua files')
        key_txt = self._text(self.key_mod + '.lua')
        m = re.search(r"['\"]([0-9a-f]{64})['\"]", key_txt or '')
        if not m:
            raise TTP2Error('the key module %s.lua has no 64-hex-digit string' % self.key_mod)
        self.hash_key = bytes(a ^ b for a, b in zip(bytes.fromhex(m.group(1)), share))

    def _all_names(self):
        if self._texts is not None:
            return sorted(self._texts.items())
        return [(details, _read_file(p).decode('utf-8', 'replace')) for details, p in _lua_files(self.folder)]

    def _text(self, fname):
        for details, txt in self._all_names():
            if os.path.basename(details).lower() == fname.lower():
                return txt
        return None

    def stubs(self):
        return [
            (details, s) for details, txt in self._all_names() for s in [stub_of(txt)] if s and s.loader == self.loader
        ]

    def _aad(self, stub):
        return self.prefix + stub.id.encode('utf-8')

    def opens(self, stub):
        c = ChaCha20_Poly1305.new(key=self.hash_key, nonce=stub.nonce)
        c.update(self._aad(stub))
        try:
            pk = c.decrypt_and_verify(stub.cipher, stub.tag)
        except ValueError:
            raise TTP2Error('%s: authentication failed' % stub.id)
        if len(pk) < 8:
            raise TTP2Error('%s: protected module truncated' % stub.id)
        magic_bytes, sz = pk[:4], struct.unpack('<I', pk[4:8])[0]
        if magic_bytes == b'TPS1':
            plain = pk[8:]
        elif magic_bytes == b'TPZ1':
            plain = _lz4_block(pk[8:], sz)
        else:
            raise TTP2Error('%s: unknown format %r' % (stub.id, magic_bytes))
        if len(plain) != sz:
            raise TTP2Error('%s: size %d, header %d' % (stub.id, len(plain), sz))
        return plain

    def on_close(self, stub, source):
        nonce = hashlib.sha256(b'ttp2-nonce\0' + stub.id.encode('utf-8') + b'\0' + source).digest()[:12]
        c = ChaCha20_Poly1305.new(key=self.hash_key, nonce=nonce)
        c.update(self._aad(stub))
        ct, tag = c.encrypt_and_digest(b'TPS1' + struct.pack('<I', len(source)) + source)
        return Stub(stub.loader, stub.id_lit, nonce, ct, tag).body_text()


def decrypt(folder, output, log=print):
    pr = Protection(folder)
    n = 0
    for details, s in pr.stubs():
        tgt = os.path.join(output, details)
        os.makedirs(os.path.dirname(tgt) or '.', exist_ok=True)
        with open(tgt, 'wb') as f:
            f.write(pr.opens(s))
        n += 1
    log('ttp2: %d modules decrypted (loader %s, key module %s)' % (n, pr.loader, pr.key_mod))
    return n


def encrypt(folder, sources, output, log=print):
    pr = Protection(folder)
    done = []
    for details, s in pr.stubs():
        f = os.path.join(sources, details)
        if not os.path.isfile(f):
            continue
        new_text = _read_file(f)
        if new_text == pr.opens(s):
            continue
        tgt = os.path.join(output, details)
        os.makedirs(os.path.dirname(tgt) or '.', exist_ok=True)
        with open(tgt, 'wb') as fh:
            fh.write(pr.on_close(s, new_text).encode('utf-8'))
        done.append((details, tgt))
    log('ttp2: %d modules re-encrypted' % len(done))
    return done
