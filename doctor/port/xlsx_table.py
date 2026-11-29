# The spreadsheets a KK map reads in the game (DzXlsxOpen) written into the script as a table at build time.
import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET


NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
NS_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
NS_PKG = '{http://schemas.openxmlformats.org/package/2006/relationships}'
RX_REF = re.compile(r'^([A-Z]+)(\d+)$')
RX_DZXLSX = re.compile(r'DzXlsxOpen\s*\(\s*"((?:\\.|[^"\\])*)"\s*\)')

PER_FUNCTION = 300


def column_index(letters):
    n = 0
    for c in letters:
        n = n * 26 + (ord(c) - 64)
    return n


def _rich_text(el):
    t = el.find(NS + 't')
    if t is not None:
        return t.text or ''
    return ''.join((r.find(NS + 't').text or '') for r in el.findall(NS + 'r') if r.find(NS + 't') is not None)


def number_as_text(v):
    try:
        f = float(v)
    except ValueError:
        return v
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    r = repr(f)
    if 'e' in r or 'E' in r:
        r = ('%.20f' % f).rstrip('0').rstrip('.')
    return r


def read_xlsx(datum):
    z = zipfile.ZipFile(io.BytesIO(datum))
    name_list = set(z.namelist())
    shared_strings = []
    if 'xl/sharedStrings.xml' in name_list:
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        shared_strings = [_rich_text(si) for si in root.findall(NS + 'si')]
    rels = {}
    root = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    for r in root.findall(NS_PKG + 'Relationship'):
        tgt = r.get('Target')
        tgt = tgt[1:] if tgt.startswith('/') else 'xl/' + tgt
        rels[r.get('Id')] = tgt
    workbook = ET.fromstring(z.read('xl/workbook.xml'))
    sheet_tabs = {}
    for s in workbook.find(NS + 'sheets').findall(NS + 'sheet'):
        fname = s.get('name')
        file_path = rels[s.get(NS_R + 'id')]
        slk_cells = {}
        worksheet = ET.fromstring(z.read(file_path))
        data_bytes = worksheet.find(NS + 'sheetData')
        for ln in (data_bytes.findall(NS + 'row') if data_bytes is not None else []):
            for c in ln.findall(NS + 'c'):
                m = RX_REF.match(c.get('r') or '')
                if not m:
                    raise ValueError('%s: cell without a reference (%r)' % (fname, c.get('r')))
                pos = (int(m.group(2)), column_index(m.group(1)))
                kind = c.get('t') or 'n'
                v = c.find(NS + 'v')
                if kind == 's':
                    if v is None or v.text is None:
                        continue
                    slk_cells[pos] = ('s', shared_strings[int(v.text)])
                elif kind == 'inlineStr':
                    el = c.find(NS + 'is')
                    if el is not None:
                        slk_cells[pos] = ('s', _rich_text(el))
                elif kind in ('str', 'e'):
                    if v is not None and v.text is not None:
                        slk_cells[pos] = ('s', v.text)
                elif kind == 'b':
                    if v is not None and v.text is not None:
                        slk_cells[pos] = ('b', '1' if v.text.strip() in ('1', 'true') else '0')
                else:
                    if v is not None and v.text is not None:
                        slk_cells[pos] = ('n', number_as_text(v.text.strip()))
        sheet_tabs[fname] = {p: x for p, x in slk_cells.items() if x[1] != ''}
    return sheet_tabs


def script_files(body_text):
    seen = []
    for m in RX_DZXLSX.finditer(body_text):
        c = m.group(1).replace('\\\\', '\\')
        if c not in seen:
            seen.append(c)
    return seen


def jass_literal(s):
    return '"%s"' % (s.replace('\\', '\\\\').replace('"', '\\"').replace('\r\n', '\n').replace('\r', '\\n')
                     .replace('\n', '\\n').replace('\t', '\\t'))


KEY_NAMES = frozenset(('StringHash', 'SubString', 'SubStringBJ', 'YDWES2ItemId', 'S2I', 'S2R', '=='))
CELL_CALL = 'DzXlsxWorksheetGetCellString('


def _args(s, i):
    max_depth = 0
    begin = k = i
    out = []
    n = len(s)
    while k < n:
        c = s[k]
        if c == '"':
            k += 1
            while k < n and s[k] != '"':
                k += 2 if s[k] == '\\' else 1
        elif c == '(':
            max_depth += 1
        elif c == ')':
            if max_depth == 0:
                out.append(s[begin:k].strip())
                return out, k + 1
            max_depth -= 1
        elif c == ',' and max_depth == 0:
            out.append(s[begin:k].strip())
            begin = k + 1
        k += 1
    return out, k


def loop_range(body_text, pos, var):
    f_start = body_text.rfind('\nfunction ', 0, pos)
    segment = body_text[f_start if f_start >= 0 else 0:pos]
    sets = list(re.finditer(r'set\s+%s\s*=\s*(\d+)\s*\n' % re.escape(var), segment))
    if not sets:
        return None
    m = sets[-1]
    e = re.compile(r'\s*loop\s*\n\s*exitwhen\s+%s\s*>\s*(\d+)\s*\n' % re.escape(var)).match(segment, m.end())
    if not e:
        return None
    return int(m.group(1)), int(e.group(1))


def script_uses(body_text):
    out = []
    for m in re.finditer(re.escape(CELL_CALL), body_text):
        a, end_pos = _args(body_text, m.end())
        if len(a) != 4:
            continue
        sheet_tab = a[1][1:-1] if len(a[1]) >= 2 and a[1][0] == '"' and a[1][-1] == '"' else None
        col = int(a[3]) if re.fullmatch(r'\d+', a[3]) else None
        before = body_text[body_text.rfind('\n', 0, m.start()) + 1:m.start()]
        stack = []
        for mm in re.finditer(r'([A-Za-z_]\w*)?\s*\(|\)', before):
            if mm.group(0) == ')':
                if stack:
                    stack.pop()
            else:
                stack.append(mm.group(1) or '(')
        owner = next((x for x in reversed(stack) if x != '('), '?')
        after_diag = body_text[end_pos:end_pos + 16]
        if re.match(r'^[\s)]*(==|!=)', after_diag) or re.search(r'(==|!=)\s*\(*\s*$', before):
            owner = '=='
        band = None
        if col is None and re.fullmatch(r'[A-Za-z_]\w*', a[3]):
            band = loop_range(body_text, m.start(), a[3])
        out.append((sheet_tab, col, owner, band))
    return out


POSITIONAL = frozenset(('SubString', 'SubStringBJ'))


def by_position(reason):
    return bool(reason) and 'split by position' in reason


NUMERIC = frozenset(('S2I', 'S2R'))
RX_LEADING_NUMBER = re.compile(r'^\s*[-+]?\.?\d')


def read_config(tr_dir):
    import json
    file_ = os.path.join(tr_dir, 'xlsx.json') if tr_dir else None
    if not file_ or not os.path.isfile(file_):
        return {}
    return json.load(open(file_, encoding='utf-8'))


def policy(body_text, sheet_tabs, unlocked=None):
    unlocked = {a: set(c) for a, c in (unlocked or {}).items()}
    lits = set(m.group(1) for m in re.finditer(r'"((?:\\.|[^"\\])*)"', body_text))
    uses = script_uses(body_text)
    col_tab = {}
    col_all = {}
    pos_tab = {}
    whole_tab = {}
    for sheet_tab, col, owner, band in uses:
        if owner not in KEY_NAMES:
            continue
        if sheet_tab is not None and col is not None:
            if owner in POSITIONAL:
                pos_tab.setdefault((sheet_tab, col), owner)
            else:
                col_tab.setdefault((sheet_tab, col), set()).add(owner)
        elif sheet_tab is None and col is not None:
            col_all.setdefault(col, set()).add(owner)
        elif sheet_tab is not None and owner in POSITIONAL:
            if band:
                for c in range(band[0], band[1] + 1):
                    pos_tab.setdefault((sheet_tab, c), owner)
            else:
                whole_tab.setdefault(sheet_tab, owner)

    def keep(sheet_tab, col, txt):
        if sheet_tab in whole_tab:
            return 'tab split by position (%s)' % whole_tab[sheet_tab]
        if (sheet_tab, col) in pos_tab:
            return 'column split by position (%s)' % pos_tab[(sheet_tab, col)]
        if txt in lits:
            return 'script literal'
        for owners, fname in (
            (col_tab.get((sheet_tab, col)), 'key column'),
            (col_all.get(col), 'key column in a built tab'),
        ):
            if not owners:
                continue
            if fname == 'key column' and col in unlocked.get(sheet_tab, ()):
                continue
            if owners <= NUMERIC and not RX_LEADING_NUMBER.match(txt):
                continue
            return '%s (%s)' % (fname, '/'.join(sorted(owners)))
        return None

    details = {
        'uses': len(uses),
        'key_columns': sorted('%s:%d' % k for k in col_tab if k[1] not in unlocked.get(k[0], ())),
        'key_columns_all': sorted(col_all),
        'whole_tabs': sorted(whole_tab),
        'position_columns': sorted('%s:%d' % k for k in pos_tab),
    }
    return keep, details


def build_part(
    spreadsheets,
    generator='common/kk/xlsx_tabela.py',
    translation=None,
    script=None,
    all_entries=None,
    alias_names=None,
    unlocked=None,
):
    L = [
        '// ' + '=' * 94,
        '// THE SPREADSHEETS THE MAP READS THROUGH `DzXlsxOpen` (the KK platform answered them; Reforged has no such natives).',
        '// Generated by %s -- do NOT edit here. The natives: `KKN:nat_xlsx.j`.' % generator,
        '// Cell: `DBX_ht`, parent key `DBX_chave(doc, aba)`, child `lin*DBX_COLS+col` (text); the type under the negative parent key.',
        '// ' + '=' * 94,
    ]
    info = {'documents': [], 'slk_cells': 0, 'functions': 0, 'translated': 0, 'all_entries': 0}
    translation = translation or {}
    all_entries = all_entries or {}
    alias_names = alias_names or {}
    body = []
    loads = []
    tab_decls = []
    for d, (file_path, sheet_tabs) in enumerate(spreadsheets, 1):
        keep = (
            policy(script, sheet_tabs, unlocked)[0]
            if ((translation or all_entries or alias_names) and script is not None)
            else (lambda _a, _c, _t: None)
        )
        info['documents'].append({'file_name': file_path, 'sheet_tabs': {a: len(c) for a, c in sheet_tabs.items()}})
        for i, (sheet_tab, slk_cells) in enumerate(sheet_tabs.items()):
            nl = max([p[0] for p in slk_cells] or [0])
            nc = max([p[1] for p in slk_cells] or [0])
            tab_decls.append((d, sheet_tab, i + 1, nl, nc))
            item_entries = sorted(slk_cells.items())
            for k in range(0, len(item_entries), PER_FUNCTION):
                fname = 'DBX_carga_%d' % (len(loads) + 1)
                loads.append(fname)
                body.append('function %s takes nothing returns nothing' % fname)
                body.append('    local integer a=DBX_chave(%d, %d)' % (d, i + 1))
                for (lin, col), (kind, txt) in item_entries[k:k + PER_FUNCTION]:
                    if kind == 's' and (txt in all_entries or txt in translation or txt in alias_names):
                        reason = keep(sheet_tab, col, txt)
                        if txt in all_entries and script is not None and not by_position(reason):
                            txt = all_entries[txt]
                            info['all_entries'] += 1
                        elif txt in alias_names and script is not None and not by_position(reason):
                            txt = alias_names[txt][0]
                            info['all_entries'] += 1
                        elif txt in translation and not reason:
                            txt = translation[txt]
                            info['translated'] += 1
                    body.append('    call DBX_poe(a, %d, %d, %d, %s)' % (lin, col, {'s': 1, 'n': 2, 'b': 3}[kind],
                                                                       jass_literal(txt)))
                body.append('endfunction')
                info['slk_cells'] += len(item_entries[k:k + PER_FUNCTION])
    info['functions'] = len(loads)
    L.append('globals')
    L.append('    hashtable DBX_ht=InitHashtable()')
    L.append('    boolean DBX_ok=false')
    L.append('    constant integer DBX_COLS=4096')
    L.append('    constant integer DBX_DOCS=%d' % len(spreadsheets))
    L.append('endglobals')
    L.append('')
    L.append('// the document (1..DBX_DOCS) and the tab (1..) -> the parent key of the hashtable')
    L.append('function DBX_chave takes integer doc, integer aba returns integer')
    L.append('    return doc*1024+aba')
    L.append('endfunction')
    L.append('')
    L.append('function DBX_poe takes integer a, integer lin, integer col, integer tipo, string s returns nothing')
    L.append('    call SaveStr(DBX_ht, a, lin*DBX_COLS+col, s)')
    L.append('    call SaveInteger(DBX_ht, -a, lin*DBX_COLS+col, tipo)')
    L.append('endfunction')
    L.append('')
    L.extend(body)
    L.append('')
    L.append(
        '// the document by path (the map writes `war3mapImported\\\\X.xlsx`; the slash and the case do not count)'
    )
    L.append('function DBX_documento takes string caminho returns integer')
    L.append('    local string c=StringCase(caminho, false)')
    for d, (file_path, _sheet_tabs) in enumerate(spreadsheets, 1):
        L.append(
            '    if c==%s or c==%s then'
            % (jass_literal(file_path.lower()), jass_literal(file_path.lower().replace('\\', '/')))
        )
        L.append('        return %d' % d)
        L.append('    endif')
    L.append('    return 0')
    L.append('endfunction')
    L.append('')
    L.append('// the tab by name, in the document -> 1.. (0: none)')
    L.append('function DBX_aba takes integer doc, string aba returns integer')
    for d, sheet_tab, i, _nl, _nc in tab_decls:
        name_list = [sheet_tab] + [n for n in alias_names.get(sheet_tab, ()) if n and n != sheet_tab]
        L.append('    if doc==%d and (%s) then' % (d, ' or '.join('aba==%s' % jass_literal(n) for n in name_list)))
        L.append('        return %d' % i)
        L.append('    endif')
    L.append('    return 0')
    L.append('endfunction')
    L.append('')
    L.append('// the tab dimensions: the highest row and the highest column with a value')
    L.append('function DBX_linhas takes integer doc, integer aba returns integer')
    for d, sheet_tab, i, nl, _nc in tab_decls:
        L.append('    if doc==%d and aba==%d then' % (d, i))
        L.append('        return %d' % nl)
        L.append('    endif')
    L.append('    return 0')
    L.append('endfunction')
    L.append('')
    L.append('function DBX_colunas takes integer doc, integer aba returns integer')
    for d, sheet_tab, i, _nl, nc in tab_decls:
        L.append('    if doc==%d and aba==%d then' % (d, i))
        L.append('        return %d' % nc)
        L.append('    endif')
    L.append('    return 0')
    L.append('endfunction')
    L.append('')
    L.append(
        '// the load on the first read: each function in its own thread (`ExecuteFunc` with the literal name, which the release'
    )
    L.append('// renames along): no handle is created, so the 1st read may come from local code without a desync')
    L.append('function DBX_carrega takes nothing returns nothing')
    L.append('    if DBX_ok then')
    L.append('        return')
    L.append('    endif')
    L.append('    set DBX_ok=true')
    for n in loads:
        L.append('    call ExecuteFunc("%s")' % n)
    L.append('endfunction')
    return '\n'.join(L) + '\n', info
