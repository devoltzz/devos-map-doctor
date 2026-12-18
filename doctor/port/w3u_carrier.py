# Gives the unit types of war3map.w3u that have an empty model an invisible model with an origin point, so an effect the script hangs on them shows.
import os
import shutil

from doctor.fix import model_paths
from doctor.data import objbin

HERE = os.path.dirname(os.path.abspath(__file__))

MDX = os.path.join(HERE, 'compat', 'kk_portador.mdx')
NOME = 'KK_Portador'


def applies(data):
    _ver, tables, _stop = objbin.read_data(data, False)
    tgt, ids = set(), []
    for ti, tab in enumerate(tables):
        for oi, (orig, new, mods) in enumerate(tab):
            for mi, (field_id, kind, _n, _d, field_value) in enumerate(mods):
                if field_id == 'umdl' and kind == 3 and model_paths.is_placeholder(field_value.decode('latin-1')):
                    tgt.add((ti, oi, mi))
                    ids.append(new if ti == 1 else orig)
    output, n = objbin.rewrite(data, False, lambda ti, oi, mi, _c, _v: (NOME + '.mdl').encode('latin-1')
                               if (ti, oi, mi) in tgt else None)
    if n != len(tgt):
        raise SystemExit('ABORT: %d field(s) marked and %d replaced' % (len(tgt), n))
    return output, ids


def copy_mdx(folder):
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, NOME + '.mdx')
    shutil.copyfile(MDX, dest)
    return dest
