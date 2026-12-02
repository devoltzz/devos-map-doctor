# Reads and writes the map string table (war3map.wts) and names the language layers.
import re

from doctor.data import map_formats
from doctor.data import object_names


BOM = b'\xef\xbb\xbf'
_LONE_CLOSE = re.compile(r'(?m)^[ \t]*\}[ \t]*\r?$')


def read_data(data):
    if data.startswith(BOM):
        data = data[len(BOM):]
    txt = data.decode('utf-8', 'surrogateescape')
    return dict((int(e.group(1)), e.group(2)) for e in object_names.wts_entries(txt))


def write_wts(hash_entries):
    pieces = []
    for n in sorted(hash_entries):
        body_text = hash_entries[n]
        if _LONE_CLOSE.search(body_text):
            raise ValueError('STRING %d: a line "}" alone in the text would close the block' % n)
        pieces.append('STRING %d\r\n{\r\n%s\r\n}\r\n\r\n' % (n, body_text))
    return BOM + ''.join(pieces).encode('utf-8', 'surrogateescape')


def layer_path(locale):
    if locale not in map_formats.LOCALES:
        raise SystemExit(
            'ERROR: the game does not have the language %r (the CASC ones: %s)'
            % (locale, ' '.join(map_formats.LOCALES))
        )
    return '%s%s.w3mod\\war3map.wts' % (map_formats.LOCALE_DIR, locale)
