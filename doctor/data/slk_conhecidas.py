# Removes the AbilityData.slk columns that Warcraft III 3.0 does not know.
import io
import sys

from doctor.data import slk_cols as C


CONHECIDAS = (
    'alias', 'code', 'comments', 'version', 'useInEditor', 'hero', 'item', 'sort', 'race', 'checkDep',
    'levels', 'reqLevel', 'levelSkip', 'priority', 'targs1', 'Cast1', 'Dur1', 'HeroDur1', 'Cool1',
    'Cost1', 'Area1', 'Rng1', 'DataA1', 'DataB1', 'DataC1', 'DataD1', 'DataE1', 'DataF1', 'DataG1',
    'DataH1', 'DataI1', 'DataJ1', 'DataK1', 'DataL1', 'DataM1', 'DataN1', 'DataO1', 'DataP1', 'DataQ1',
    'DataR1', 'DataS1', 'DataT1', 'UnitID1', 'BuffID1', 'EfctID1', 'targs2', 'Cast2', 'Dur2',
    'HeroDur2', 'Cool2', 'Cost2', 'Area2', 'Rng2', 'DataA2', 'DataB2', 'DataC2', 'DataD2', 'DataE2',
    'DataF2', 'DataG2', 'DataH2', 'DataI2', 'DataJ2', 'DataK2', 'DataL2', 'DataM2', 'DataN2', 'DataO2',
    'DataP2', 'DataQ2', 'DataR2', 'DataS2', 'DataT2', 'UnitID2', 'BuffID2', 'EfctID2', 'targs3',
    'Cast3', 'Dur3', 'HeroDur3', 'Cool3', 'Cost3', 'Area3', 'Rng3', 'DataA3', 'DataB3', 'DataC3',
    'DataD3', 'DataE3', 'DataF3', 'DataG3', 'DataH3', 'DataI3', 'DataJ3', 'DataK3', 'DataL3', 'DataM3',
    'DataN3', 'DataO3', 'DataP3', 'DataQ3', 'DataR3', 'DataS3', 'DataT3', 'UnitID3', 'BuffID3',
    'EfctID3', 'targs4', 'Cast4', 'Dur4', 'HeroDur4', 'Cool4', 'Cost4', 'Area4', 'Rng4', 'DataA4',
    'DataB4', 'DataC4', 'DataD4', 'DataE4', 'DataF4', 'DataG4', 'DataH4', 'DataI4', 'DataJ4', 'DataK4',
    'DataL4', 'DataM4', 'DataN4', 'DataO4', 'DataP4', 'DataQ4', 'DataR4', 'DataS4', 'DataT4', 'UnitID4',
    'BuffID4', 'EfctID4', 'targs5', 'Cast5', 'Dur5', 'HeroDur5', 'Cool5', 'Cost5', 'Area5', 'Rng5',
    'DataA5', 'DataB5', 'DataC5', 'DataD5', 'DataE5', 'DataF5', 'DataG5', 'DataH5', 'DataI5', 'DataJ5',
    'DataK5', 'DataL5', 'DataM5', 'DataN5', 'DataO5', 'DataP5', 'DataQ5', 'DataR5', 'DataS5', 'DataT5',
    'UnitID5', 'BuffID5', 'EfctID5', 'targs6', 'Cast6', 'Dur6', 'HeroDur6', 'Cool6', 'Cost6', 'Area6',
    'Rng6', 'DataA6', 'DataB6', 'DataC6', 'DataD6', 'DataE6', 'DataF6', 'DataG6', 'DataH6', 'DataI6',
    'DataJ6', 'DataK6', 'DataL6', 'DataM6', 'DataN6', 'DataO6', 'DataP6', 'DataQ6', 'DataR6', 'DataS6',
    'DataT6', 'UnitID6', 'BuffID6', 'EfctID6', 'InBeta', 'UseNewDefaultLevelCap',
)
_LOW = frozenset(c.lower() for c in CONHECIDAS)
def desconhecidas(linhas):
    col, _vazias = C.slk_columns(linhas)
    out = []
    for x in sorted(col):
        nome = col[x]
        if nome and nome.lower() not in _LOW and nome not in out:
            out.append(nome)
    return out


def tira(linhas):
    ruins = desconhecidas(linhas)
    if not ruins:
        return linhas, []
    col, _vazias = C.slk_columns(linhas)
    manter = set(nome for x, nome in col.items() if nome and nome.lower() in _LOW)
    novas, _n = C.filter_lines(linhas, manter)
    return novas, ruins


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    p = sys.argv[1]
    linhas, crlf = C.read_data(p)
    novas, ruins = tira(linhas)
    if ruins:
        io.open(p, 'wb').write(C.join_lines(novas, crlf))
        print('%s: %d coluna(s) desconhecida(s) do 3.0 removida(s): %s'
              % (p, len(ruins), ', '.join(ruins[:20]) + (' ...' if len(ruins) > 20 else '')))
    else:
        print('%s: nenhuma coluna desconhecida' % p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
