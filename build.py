# Builds the program with PyInstaller: the exe and its doctor.exe on Windows, one binary on Linux.
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(ROOT, 'doctor')
NAME = 'DevosMapDoctor'
LINUX = sys.platform.startswith('linux')
SYSTEM_LIBS = ('/lib/', '/usr/lib/', '/lib64/', '/usr/lib64/')
GUI_LIBS = re.compile(r'^lib(glib-2|gobject-2|gio-2|gmodule-2|gthread-2|girepository|mount|blkid|pcre|selinux|'
                      r'stdc\+\+|gcc_s|cairo|pixman|png16|freetype|fontconfig|harfbuzz|pango|gtk|gdk|atk|webkit|'
                      r'javascriptcore|soup|X|xcb|wayland|xkbcommon|epoxy|dbus)')
GI_MODULES = ('Gtk', 'Gdk', 'GLib', 'GObject', 'Gio', 'WebKit2', 'WebKit', 'Soup', 'JavaScriptCore', 'GdkPixbuf',
              'Pango', 'cairo', 'Atk', 'HarfBuzz', 'freetype2', 'GModule', 'xlib', 'GioUnix', 'GLibUnix',
              'Gst', 'GstBase', 'GstVideo', 'GstAudio', 'GstController', 'GstPbutils', 'GstApp')
EXCLUDE = ('cv2', 'matplotlib', 'pytest', 'setuptools', 'pip', 'unittest', 'pydoc_data', 'tkinter',
           'lupa.lua51', 'lupa.lua52', 'lupa.lua55', 'lupa.luajit20', 'lupa.luajit21')
LUA = ('lupa.lua53', 'lupa.lua54')
PACKAGES = ('numpy', 'pillow', 'pywebview', 'pythonnet', 'clr_loader', 'bottle', 'proxy_tools', 'cffi',
            'pycparser', 'typing_extensions', 'PyGObject', 'pycairo', 'zopfli', 'lupa', 'ctranslate2', 'sentencepiece',
            'onnxruntime', 'pycryptodome', 'pefile', 'capstone',
            'py7zr', 'pycryptodomex', 'pybcj', 'pyppmd', 'inflate64', 'brotli', 'multivolumefile', 'texttable',
            'psutil',
            'unicorn')

VERSION_FILE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers=({v}), prodvers=({v}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', "Devo's Map Doctor"),
      StringStruct('FileVersion', '{s}'),
      StringStruct('InternalName', '{n}'),
      StringStruct('OriginalFilename', '{n}.exe'),
      StringStruct('ProductName', "Devo's Map Doctor"),
      StringStruct('ProductVersion', '{s}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def app_version():
    text = open(os.path.join(ROOT, 'DevosMapDoctor.py'), encoding='utf-8').read()
    return re.search(r"^VERSION = '([^']+)'", text, re.M).group(1)


def no_guard_cf(exe):
    import struct
    with open(exe, 'r+b') as f:
        f.seek(0x3C)
        pe = struct.unpack('<I', f.read(4))[0]
        f.seek(pe)
        if f.read(4) != b'PE\0\0':
            raise SystemExit('%s: no PE header' % exe)
        f.seek(pe + 24)
        if struct.unpack('<H', f.read(2))[0] != 0x20B:
            raise SystemExit('%s: not a 64-bit program' % exe)
        where = pe + 24 + 70
        f.seek(where)
        flags = struct.unpack('<H', f.read(2))[0]
        f.seek(where)
        f.write(struct.pack('<H', flags & ~0x4000))
    return flags


def notices():
    from importlib import metadata
    text = open(os.path.join(ROOT, 'THIRD_PARTY_NOTICES.md'), encoding='utf-8').read()
    parts = [text, '\n## Python %d.%d.%d\n\n' % sys.version_info[:3]]
    for p in (os.path.join(sys.base_prefix, 'LICENSE.txt'), os.path.join(os.path.dirname(os.__file__), 'LICENSE.txt'),
              '/usr/share/doc/python%d.%d/copyright' % sys.version_info[:2]):
        if os.path.isfile(p):
            parts.append(open(p, encoding='utf-8', errors='replace').read())
            break
    else:
        parts.append('Python Software Foundation License Version 2 (https://docs.python.org/3/license.html)\n')
    for name in PACKAGES:
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        files = [f for f in dist.files or [] if re.search(r'(LICEN[CS]E|COPYING|NOTICE)', f.name, re.I)]
        licenses = '\n\n'.join(f.read_text(encoding='utf-8') or '' for f in files)
        declared = dist.metadata.get('License-Expression') or dist.metadata.get('License') or ''
        if name == 'unicorn':
            licenses = 'The Unicorn Engine in this package is licensed under the GNU General Public License, ' \
                'version 2:\n\n' + open(os.path.join(ROOT, 'GPL-2.0.txt'), encoding='utf-8').read()
        parts.append('\n## %s %s\n\n' % (dist.metadata['Name'], dist.version) + (licenses or declared) + '\n')
    if LINUX:
        parts.append(ZLIB_NG_LICENSE)
    return ''.join(parts)


ZLIB_NG_LICENSE = """
## zlib-ng 2.2.4 (https://github.com/zlib-ng/zlib-ng)

(C) 1995-2024 Jean-loup Gailly and Mark Adler

This software is provided 'as-is', without any express or implied warranty. In no event will the authors be held
liable for any damages arising from the use of this software.

Permission is granted to anyone to use this software for any purpose, including commercial applications, and to alter
it and redistribute it freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not claim that you wrote the original software.
   If you use this software in a product, an acknowledgment in the product documentation would be appreciated but is
   not required.
2. Altered source versions must be plainly marked as such, and must not be misrepresented as being the original
   software.
3. This notice may not be removed or altered from any source distribution.
"""


def native_decryption():
    lib = os.path.join(ENGINE, 'mpq', 'mpqcrypt.so' if LINUX else 'mpqcrypt.dll')
    source = os.path.join(ENGINE, 'mpq', 'mpqcrypt.c')
    if os.path.isfile(lib) and os.path.getmtime(lib) >= os.path.getmtime(source):
        return
    import subprocess
    target = ['-target', 'x86_64-linux-gnu.2.17', '-fPIC'] if LINUX else ['-target', 'x86_64-windows-gnu']
    r = subprocess.run([sys.executable, '-m', 'ziglang', 'cc'] + target + ['-shared', '-O2', '-s', '-o', lib, source],
                       capture_output=True, text=True)
    if r.returncode and os.path.isfile(lib):
        print('%s could not be built (pip install ziglang): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))
    elif r.returncode:
        print(
            '%s could not be built (pip install ziglang): the program decrypts maps in Python' % os.path.basename(lib)
        )


def native_sectors():
    lib = os.path.join(ENGINE, 'mpq', 'setor512.so' if LINUX else 'setor512.dll')
    source = os.path.join(ENGINE, 'mpq', 'setor512.c')
    if os.path.isfile(lib) and os.path.getmtime(lib) >= os.path.getmtime(source):
        return
    import subprocess
    target = ['-target', 'x86_64-linux-gnu.2.17', '-fPIC'] if LINUX else ['-target', 'x86_64-windows-gnu']
    r = subprocess.run([sys.executable, '-m', 'ziglang', 'cc'] + target + ['-shared', '-DS512_QUICK_ONLY', '-O2', '-s',
                        '-o', lib, source], capture_output=True, text=True)
    if os.path.isfile(os.path.join(ENGINE, 'mpq', 'setor512.lib')):
        os.remove(os.path.join(ENGINE, 'mpq', 'setor512.lib'))
    if r.returncode and os.path.isfile(lib):
        print('%s could not be built (pip install ziglang): kept the older one' % os.path.basename(lib))
    elif r.returncode:
        print('%s could not be built (pip install ziglang): the program makes maps smaller in Python'
              % os.path.basename(lib))


def native_checks():
    lib = os.path.join(ENGINE, 'script', 'jass_checks.so' if LINUX else 'jass_checks.dll')
    crate = os.path.join(ROOT, 'native', 'jass_checks')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libjass_checks.so' if LINUX else 'jass_checks.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program runs the script checks in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_blocks():
    lib = os.path.join(ENGINE, 'mpq', 'mpq_blocks.so' if LINUX else 'mpq_blocks.dll')
    crate = os.path.join(ROOT, 'native', 'mpq_blocks')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libmpq_blocks.so' if LINUX else 'mpq_blocks.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program reads the MPQ blocks in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_blood():
    lib = os.path.join(ENGINE, 'mpq', 'blood_kernels.so' if LINUX else 'blood_kernels.dll')
    pack = os.path.join(ROOT, 'native', 'blood_kernels')
    newest = max(os.path.getmtime(os.path.join(pack, f)) for f in os.listdir(pack) if f.endswith('.blood'))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    blood = shutil.which('blood') or os.path.join(os.path.expanduser('~'), '.blood', 'bin',
                                                  'blood.exe' if os.name == 'nt' else 'blood')
    import subprocess
    try:
        r = subprocess.run([blood, 'build', '--emit', 'cdylib', '-o', lib], cwd=pack, capture_output=True,
                           text=True, encoding='utf-8', errors='replace')
    except OSError:
        r = None
    if r is not None and r.returncode == 0 and os.path.isfile(lib):
        return
    if not os.path.isfile(lib):
        print('%s could not be built (https://github.com/anomalyco/blood): the program runs the name search and the '
              'ID scan in Python' % os.path.basename(lib))
    else:
        print('%s could not be built (https://github.com/anomalyco/blood): kept the older one' % os.path.basename(lib))


def native_casc():
    lib = os.path.join(ENGINE, 'data', 'casc_tvfs.so' if LINUX else 'casc_tvfs.dll')
    crate = os.path.join(ROOT, 'native', 'casc_tvfs')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libcasc_tvfs.so' if LINUX else 'casc_tvfs.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program reads the CASC tree in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_mdx():
    lib = os.path.join(ENGINE, 'models', 'mdx_scan.so' if LINUX else 'mdx_scan.dll')
    crate = os.path.join(ROOT, 'native', 'mdx_scan')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libmdx_scan.so' if LINUX else 'mdx_scan.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program checks the models in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_modos():
    lib = os.path.join(ENGINE, 'fix', 'modos_graficos.so' if LINUX else 'modos_graficos.dll')
    crate = os.path.join(ROOT, 'native', 'modos_graficos')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libmodos_graficos.so' if LINUX else 'modos_graficos.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program scans the graphics modes in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_game_tree():
    lib = os.path.join(ENGINE, 'fix', 'game_tree.so' if LINUX else 'game_tree.dll')
    crate = os.path.join(ROOT, 'native', 'game_tree')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libgame_tree.so' if LINUX else 'game_tree.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program resolves the game tree in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_single_player():
    lib = os.path.join(ENGINE, 'fix', 'single_player_scan.so' if LINUX else 'single_player_scan.dll')
    crate = os.path.join(ROOT, 'native', 'single_player_scan')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libsingle_player_scan.so' if LINUX else 'single_player_scan.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program analyses the single-player checks in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_script_rules():
    lib = os.path.join(ENGINE, 'script', 'script_rules.so' if LINUX else 'script_rules.dll')
    crate = os.path.join(ROOT, 'native', 'script_rules')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libscript_rules.so' if LINUX else 'script_rules.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program runs the script rules in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_checks_native():
    lib = os.path.join(ENGINE, 'fix', 'checks_native.so' if LINUX else 'checks_native.dll')
    crate = os.path.join(ROOT, 'native', 'checks_native')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'libchecks_native.so' if LINUX else 'checks_native.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program runs the small checks in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def native_lint_scan():
    lib = os.path.join(ENGINE, 'script', 'lint_scan.so' if LINUX else 'lint_scan.dll')
    crate = os.path.join(ROOT, 'native', 'lint_scan')
    newest = max(os.path.getmtime(os.path.join(crate, 'src', f)) for f in os.listdir(os.path.join(crate, 'src')))
    if os.path.isfile(lib) and os.path.getmtime(lib) >= newest:
        return
    cargo = shutil.which('cargo') or os.path.join(os.path.expanduser('~'), '.cargo', 'bin', 'cargo')
    import subprocess
    target = os.path.join(ROOT, 'build', 'cargo')
    try:
        r = subprocess.run([cargo, 'build', '--release', '--lib', '--manifest-path', os.path.join(crate, 'Cargo.toml')],
                           capture_output=True, text=True, env=dict(os.environ, CARGO_TARGET_DIR=target))
    except OSError:
        r = None
    built = os.path.join(target, 'release', 'liblint_scan.so' if LINUX else 'lint_scan.dll')
    if r is not None and r.returncode == 0 and os.path.isfile(built):
        shutil.copyfile(built, lib)
    elif not os.path.isfile(lib):
        print('%s could not be built (https://rustup.rs): the program runs the lint kernels in Python'
              % os.path.basename(lib))
    else:
        print('%s could not be built (https://rustup.rs): kept the older one, what was added since runs in Python'
              % os.path.basename(lib))


def launcher(work):
    out = os.path.join(work, 'doctor.exe')
    import subprocess

    r = subprocess.run(
        [
            sys.executable,
            '-m',
            'ziglang',
            'cc',
            '-target',
            'x86_64-windows-gnu',
            '-municode',
            '-O2',
            '-s',
            '-o',
            out,
            os.path.join(ROOT, 'launcher', 'doctor_launcher.c'),
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode:
        print('doctor.exe could not be built (pip install ziglang): the exe has no command line launcher')
        return None
    return out


ONLY_THE_WINDOWS = r"""
import struct as _struct


def _needed(path):
    # the libraries this file names itself (DT_NEEDED), not ldd's list: ldd also lists what they need in turn, and
    # PyGObject would reach brotli through GTK
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return []
    if data[:4] != b'\x7fELF' or data[4] != 2 or data[5] != 1:
        return []
    phoff, = _struct.unpack_from('<Q', data, 32)
    phentsize, phnum = _struct.unpack_from('<HH', data, 54)
    loads, dynamic = [], None
    for i in range(phnum):
        kind, _flags, offset, vaddr, _paddr, filesz = _struct.unpack_from('<IIQQQQ', data, phoff + i * phentsize)
        if kind == 1:
            loads.append((vaddr, offset, filesz))
        elif kind == 2:
            dynamic = (offset, filesz)
    if dynamic is None:
        return []

    def at(vaddr):
        for start, offset, size in loads:
            if start <= vaddr < start + size:
                return offset + vaddr - start
        return None
    names, strtab = [], None
    for i in range(dynamic[1] // 16):
        tag, value = _struct.unpack_from('<qQ', data, dynamic[0] + i * 16)
        if tag == 0:
            break
        if tag == 1:
            names.append(value)
        elif tag == 5:
            strtab = at(value)
    if strtab is None:
        return []
    return [data[strtab + n:data.index(b'\0', strtab + n)].decode('utf-8', 'replace') for n in names]


def _system_lib(b):
    name = str(b[0])
    return (str(b[1]).startswith(%r) and '/' not in name and name.startswith('lib')
            and not name.startswith('libpython'))


_by_name = dict((os.path.basename(str(b[0])), b) for b in a.binaries)
_reached, _todo = set(), [b for b in a.binaries if not _system_lib(b)]
while _todo:
    _b = _todo.pop()
    if str(_b[0]) in _reached:
        continue
    _reached.add(str(_b[0]))
    for _name in _needed(str(_b[1])):
        _d = _by_name.get(_name)
        if _d is not None and str(_d[0]) not in _reached:
            _todo.append(_d)
_left = sorted(str(b[0]) for b in a.binaries if _system_lib(b) and str(b[0]) not in _reached)
print('left to the system (only the window libraries need them): ' + (', '.join(_left) or 'none'))
a.binaries = [b for b in a.binaries if not _system_lib(b) or str(b[0]) in _reached]
""" % (SYSTEM_LIBS,)


RESTART_HOOK = """import os
import sys


def _restart_clean():
    mei = getattr(sys, '_MEIPASS', None)
    if os.name == 'nt' or not getattr(sys, 'frozen', False) or not mei or '--worker' in sys.argv[1:]:
        return
    if os.environ.get('DEVOS_MAP_DOCTOR_RESTARTED'):
        return
    if os.path.isfile(os.path.join(mei, 'doctor', 'ref', '3.0', 'common.ai')):
        return
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1', DEVOS_MAP_DOCTOR_RESTARTED='1')
    os.execve(sys.executable, [sys.executable] + sys.argv[1:], env)


_restart_clean()
"""


def linux_spec(args, work):
    from PyInstaller.utils.cliutils import makespec
    spec_args, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ('--workpath', '--distpath'):
            skip = True
        elif a not in ('--noconfirm', '--clean'):
            spec_args.append(a)
    sys.argv = ['pyi-makespec'] + spec_args
    makespec.run()
    spec = os.path.join(work, NAME + '.spec')
    with open(spec, encoding='utf-8') as f:
        text = f.read()
    cut = ('\nimport re as _re\n'
           'a.binaries = [b for b in a.binaries if not (str(b[1]).startswith(%r) and '
           '_re.match(%r, os.path.basename(str(b[0]))))]\n'
           'a.datas = [d for d in a.datas if not str(d[0]).startswith(\'gi_typelibs\')]\n'
           % (SYSTEM_LIBS, GUI_LIBS.pattern)) + ONLY_THE_WINDOWS
    text = text.replace('\npyz = PYZ(', cut + 'pyz = PYZ(', 1)
    if 'a.binaries = [b for b' not in text:
        raise SystemExit('the spec PyInstaller wrote has no PYZ line: cannot take the window libraries out')
    with open(spec, 'w', encoding='utf-8') as f:
        f.write('import os\n' + text)
    return spec


def main():
    import PyInstaller.__main__
    native_decryption()
    native_sectors()
    native_checks()
    native_blocks()
    native_blood()
    native_casc()
    native_mdx()
    native_modos()
    native_game_tree()
    native_single_player()
    native_script_rules()
    native_checks_native()
    native_lint_scan()
    version = app_version()
    numbers = (re.findall(r'\d+', version) + ['0'] * 4)[:4]
    work = os.path.join(ROOT, 'build', 'linux' if LINUX else 'windows')
    os.makedirs(work, exist_ok=True)
    icon = os.path.join(ROOT, 'assets', 'devos_map_doctor.ico')
    args = [os.path.join(ROOT, 'DevosMapDoctor.py'), '--onefile', '--noconfirm', '--clean', '--name', NAME,
            '--add-data', icon + os.pathsep + '.', '--workpath', work, '--distpath', os.path.join(ROOT, 'dist'),
            '--specpath', work, '--add-data', os.path.join(ROOT, 'ui') + os.pathsep + 'ui']
    if LINUX:
        from PIL import Image
        png = os.path.join(work, 'devos_map_doctor.png')
        with Image.open(icon) as im:
            im.save(png)
        args += ['--add-data', png + os.pathsep + '.']
        hook = os.path.join(work, 'restart_clean.py')
        with open(hook, 'w', encoding='utf-8') as f:
            f.write(RESTART_HOOK)
        args += ['--runtime-hook', hook]
    if not LINUX:
        version_file = os.path.join(work, 'version.txt')
        with open(version_file, 'w', encoding='utf-8') as f:
            f.write(VERSION_FILE.replace('{v}', ', '.join(numbers)).replace('{s}', version).replace('{n}', NAME))
        args += ['--windowed', '--icon', icon, '--version-file', version_file]
        doctor = launcher(work)
        if doctor:
            args += ['--add-binary', doctor + os.pathsep + '.']
    native = ('.so',) if LINUX else ('.exe', '.dll')
    other = ('.exe', '.dll') if LINUX else ('.so',)
    for folder, dirs, files in os.walk(ENGINE):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        rel = os.path.relpath(folder, ROOT)
        for f in sorted(files):
            if f.endswith('.py'):
                name = f[:-3]
                package = rel.replace(os.sep, '.')
                args += ['--hidden-import', package if name == '__init__' else package + '.' + name]
            elif f.endswith(native) or (LINUX and f == 'pjass'):
                args += ['--add-binary', os.path.join(folder, f) + os.pathsep + rel]
            elif f.endswith(other):
                continue
            elif not f.endswith('.pyc'):
                args += ['--add-data', os.path.join(folder, f) + os.pathsep + rel]
    pjass_name = 'pjass' if LINUX else 'pjass.exe'
    pjass = os.environ.get('PJASS')
    if pjass and os.path.isfile(pjass):
        args += ['--add-binary', pjass + os.pathsep + os.path.join('doctor', 'script')]
    elif not os.path.isfile(os.path.join(ENGINE, 'script', pjass_name)):
        print('%s not found (doctor/script/%s or PJASS): the program cannot port maps' % (pjass_name, pjass_name))
    for extra in (
        'compression',
        'compression.zstd',
        'Crypto',
        'Crypto.Cipher',
        'Crypto.Cipher.AES',
        'Crypto.Cipher.Salsa20',
        'Crypto.Cipher.ChaCha20_Poly1305',
        'Crypto.Util._raw_api',
    ):
        args += ['--hidden-import', extra]
    for extra in ('pefile', 'capstone'):
        args += ['--hidden-import', extra]
    args += ['--collect-binaries', 'capstone']
    args += ['--hidden-import', 'unicorn', '--collect-submodules', 'unicorn', '--collect-binaries', 'unicorn']
    import importlib.util
    unicorn_lib = os.path.join(os.path.dirname(importlib.util.find_spec('unicorn').origin), 'lib')
    for extra in sorted(os.listdir(unicorn_lib)):
        if '.so.' in extra:
            args += ['--add-binary', os.path.join(unicorn_lib, extra) + os.pathsep + os.path.join('unicorn', 'lib')]
    for extra in ('py7zr', 'py7zr.compressor', 'Cryptodome', 'Cryptodome.Cipher', 'Cryptodome.Cipher.AES',
                  'pybcj', 'pyppmd', 'inflate64', 'brotli', 'multivolumefile', 'texttable'):
        args += ['--hidden-import', extra]
    for package in ('pybcj', 'pyppmd', 'inflate64'):
        args += ['--collect-binaries', package]
    if not LINUX:
        import importlib.util
        for package in ('zopfli',):
            spec = importlib.util.find_spec(package)
            if not spec or not spec.origin:
                continue
            libs = os.path.join(os.path.dirname(os.path.dirname(spec.origin)), package + '.libs')
            if os.path.isdir(libs):
                for f in sorted(os.listdir(libs)):
                    args += ['--add-binary', os.path.join(libs, f) + os.pathsep + package + '.libs']
    for module in EXCLUDE:
        args += ['--exclude-module', module]
    for module in LUA:
        args += ['--hidden-import', module]
    if LINUX:
        for module in GI_MODULES:
            args += ['--exclude-module', 'gi.repository.' + module]
        args += ['--collect-submodules', 'gi']
        PyInstaller.__main__.run([linux_spec(args, work), '--noconfirm', '--clean', '--workpath', work,
                                  '--distpath', os.path.join(ROOT, 'dist')])
    else:
        PyInstaller.__main__.run(args)
        no_guard_cf(os.path.join(ROOT, 'dist', NAME + '.exe'))
        if doctor:
            shutil.copyfile(doctor, os.path.join(ROOT, 'dist', 'doctor.exe'))
        else:
            print('doctor.exe is not in dist: the release would go without its command line')
    notices_name = 'THIRD_PARTY_NOTICES-linux.txt' if LINUX else 'THIRD_PARTY_NOTICES.txt'
    with open(os.path.join(ROOT, 'dist', notices_name), 'w', encoding='utf-8') as f:
        f.write(notices())
    index = os.path.join(ROOT, 'names.npz')
    if os.path.isfile(index):
        shutil.copyfile(index, os.path.join(ROOT, 'dist', 'names.npz'))
    else:
        print('names.npz not found: download it from the latest release to ship it with the exe')
    print('built', os.path.join(ROOT, 'dist', NAME + ('' if LINUX else '.exe')))


if __name__ == '__main__':
    main()
