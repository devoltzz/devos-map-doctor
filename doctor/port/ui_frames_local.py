# Creates on every machine, at the start, the frames a map creates lazily inside local UI code (they desync).
import re


RX_FUNCAO = re.compile(
    r'(?ms)^([ \t]*)function[ \t]+(\w+)[ \t]+takes[ \t]+([^\n]*?)[ \t]+returns[ \t]+nothing[ \t]*\n(.*?)^\1endfunction\b'
)
RX_SET_CRIA = re.compile(
    r'^[ \t]*set[ \t]+([A-Za-z_]\w*)[ \t]*=[ \t]*(?:DzCreateFrameByTagName|DzCreateFrame|DzCreateSimpleFrame|BlzCreateFrameByType|BlzCreateFrame|BlzCreateSimpleFrame)[ \t]*\('
)
RX_CHAMADA = re.compile(r'\b(?:call|return)[ \t]+([A-Za-z_]\w*)[ \t]*\(')
RX_IF = re.compile(r'^[ \t]*if\b(.*?)\bthen[ \t]*(?://.*)?$')
RX_ELSEIF = re.compile(r'^[ \t]*elseif\b.*\bthen[ \t]*(?://.*)?$')
RX_ELSE = re.compile(r'^[ \t]*else[ \t]*(?://.*)?$')
RX_ENDIF = re.compile(r'^[ \t]*endif\b')
RX_INITCT = re.compile(
    r'(?ms)^([ \t]*)function[ \t]+InitCustomTriggers[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\n(.*?)^\1endfunction\b'
)
RX_MAIN = re.compile(
    r'(?ms)^([ \t]*)function[ \t]+main[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*\n(.*?)^\1endfunction\b'
)
RX_LOCAL = re.compile(r'(?m)^[ \t]*local\b')
RX_COMENTARIO = re.compile(r'//[^\n]*')
RX_DESTROI_CHAMADA = re.compile(r'^[ \t]*call[ \t]+([A-Za-z_]\w*)[ \t]*\([ \t]*([A-Za-z_]\w*)[ \t]*\)[ \t]*$')
RX_DZSHOW = re.compile(r'^[ \t]*call[ \t]+DzFrameShow[ \t]*\([ \t]*([A-Za-z_]\w*)[ \t]*,[ \t]*true[ \t]*\)[ \t]*$')
RX_CALL_QUALQUER = re.compile(r'^[ \t]*(?:call|return|set|if|elseif|else|endif|loop|endloop|exitwhen)\b')
MARCA = '// [framework KK] local frames:'


def _destruidores(funcoes):
    out = {}
    for nome, info in funcoes.items():
        corpo = info['body']
        if 'DzDestroyFrame' not in corpo:
            continue
        limpo = RX_COMENTARIO.sub('', corpo)
        linhas = [l.strip() for l in limpo.split('\n') if l.strip()]
        if not linhas:
            continue
        def _linha_ok(l):
            if 'DzDestroyFrame' in l:
                return bool(re.match(r'^call[ \t]+DzDestroyFrame[ \t]*\(', l))
            return bool(re.match(r'^(?:if\b.*\bthen|endif|return\b|else\b|exitwhen\b.*|set\b.*|endfunction)$', l))
        ok = all(_linha_ok(l) for l in linhas)
        if ok and any('DzDestroyFrame' in l for l in linhas):
            out[nome] = True
    return set(out)


def _bloco_flag(corpo, flag):
    linhas = corpo.split('\n')
    for i, l in enumerate(linhas):
        m = RX_IF.match(l)
        if not m:
            continue
        cond = m.group(1).strip()
        if re.fullmatch(r'\(*\s*' + re.escape(flag) + r'\s*\)*', cond) is None:
            continue
        prof = 0
        ini_then = i + 1
        ini_else = fim_else = None
        for j in range(i, len(linhas)):
            lj = linhas[j].strip()
            if RX_IF.match(lj) or RX_ELSEIF.match(lj):
                prof += 1
                continue
            if RX_ENDIF.match(lj):
                prof -= 1
                if prof == 0:
                    if ini_else is None:
                        return None
                    fim_else = j
                    return ini_then, ini_else, ini_else + 1, fim_else
                continue
            if prof == 1 and ini_else is None and RX_ELSE.match(lj):
                ini_else = j
        return None
    return None


def _locais(corpo):
    out = {}
    for m in re.finditer(
        r'(?m)^[ \t]*local[ \t]+(integer|real|boolean|string|framehandle|handle|unit|effect)[ \t]+([A-Za-z_]\w*)', corpo
    ):
        out.setdefault(m.group(2), m.group(1))
    return out


def _e_frame_nativo(nome):
    return nome.startswith('DzFrame') or nome.startswith('BlzFrame') or \
        nome in ('DzCreateFrame', 'DzCreateFrameByTagName', 'DzCreateSimpleFrame',
                 'BlzCreateFrame', 'BlzCreateFrameByType', 'BlzCreateSimpleFrame')


def aplica(texto):
    info = {'functions': [], 'outside': []}
    nl = '\r\n' if '\r\n' in texto[:4096] else '\n'
    norm = texto.replace('\r\n', '\n')
    funcoes = {}
    for m in RX_FUNCAO.finditer(norm):
        indent, nome, params, corpo = m.group(1), m.group(2), m.group(3), m.group(4)
        if nome in funcoes:
            continue
        funcoes[nome] = {'indent': indent, 'params': params, 'body': corpo,
                         'begin': m.start(), 'end_pos': m.end()}
    if not funcoes:
        return texto, info
    destruidores = _destruidores(funcoes)
    if not destruidores:
        return texto, info
    initct = RX_INITCT.search(norm)
    if not initct:
        info['outside'].append('sem InitCustomTriggers')
        return texto, info
    achados = []
    for nome, f in funcoes.items():
        params = f['params'].strip()
        mp = re.fullmatch(r'boolean[ \t]+([A-Za-z_]\w*)', params)
        if not mp:
            continue
        if ('function ' + 'KK_ui_ini_' + nome) in norm or (MARCA + ' ' + nome) in norm:
            continue
        if 'DzCreateFrame' not in f['body'] and 'BlzCreateFrame' not in f['body']:
            continue
        flag = mp.group(1)
        bloco = _bloco_flag(f['body'], flag)
        if not bloco:
            continue
        ini_then, ini_else, ini_else2, fim_else = bloco
        linhas = f['body'].split('\n')
        then_linhas = linhas[ini_then:ini_else]
        else_linhas = linhas[ini_else2:fim_else]
        locais = _locais(f['body'])
        globais = []
        for l in then_linhas:
            ls = l.strip()
            if not ls or ls.startswith('//'):
                continue
            mc = RX_SET_CRIA.match(ls)
            if mc:
                if mc.group(1) not in globais:
                    globais.append(mc.group(1))
                continue
            for ch in RX_CHAMADA.finditer(ls):
                if not _e_frame_nativo(ch.group(1)):
                    info['outside'].append('%s: chamada %s no ramo then' % (nome, ch.group(1)))
                    globais = []
                    break
            if globais == []:
                break
            if len(globais) == 0 and 'DzCreateFrame' not in ls:
                if not RX_CALL_QUALQUER.match(ls) and not re.match(r'^[ \t]*(?:call|set)\b', ls):
                    info['outside'].append('%s: linha inesperada no ramo then' % nome)
                    globais = []
                    break
        if not globais:
            if not any(x.startswith(nome + ':') for x in info['outside']):
                info['outside'].append('%s: ramo then sem criacao de quadro em global' % nome)
            continue
        novos_globais = {}
        for g in globais:
            if g in locais:
                if locais[g] != 'integer':
                    info['outside'].append('%s: quadro em local de tipo %s' % (nome, locais[g]))
                    globais = []
                    break
                novos_globais[g] = 'KK_ui_fr_%s_%s' % (nome, g)
        if not globais:
            continue
        alvo = dict((g, novos_globais.get(g, g)) for g in globais)
        else_ok = True
        destroi = []
        for l in else_linhas:
            ls = l.strip()
            if not ls or ls.startswith('//'):
                continue
            md = RX_DESTROI_CHAMADA.match(ls)
            if md and (md.group(1) in destruidores or md.group(1) == 'DzDestroyFrame') and md.group(2) in globais:
                destroi.append((md.group(1), md.group(2)))
            else:
                else_ok = False
                break
        if not else_ok or not destroi:
            info['outside'].append('%s: ramo else nao e\' so\' destruicao dos quadros' % nome)
            continue
        def _troca_local(linha, mapa):
            out, i, n = [], 0, len(linha)
            while i < n:
                c = linha[i]
                if c == '"':
                    j = i + 1
                    while j < n:
                        if linha[j] == '\\':
                            j += 2
                            continue
                        if linha[j] == '"':
                            j += 1
                            break
                        j += 1
                    out.append(linha[i:j])
                    i = j
                    continue
                if c == "'":
                    j = i + 1
                    while j < n:
                        if linha[j] == '\\':
                            j += 2
                            continue
                        if linha[j] == "'":
                            j += 1
                            break
                        j += 1
                    out.append(linha[i:j])
                    i = j
                    continue
                if c == '/' and i + 1 < n and linha[i + 1] == '/':
                    out.append(linha[i:])
                    break
                if c.isalpha() or c == '_':
                    j = i + 1
                    while j < n and (linha[j].isalnum() or linha[j] == '_'):
                        j += 1
                    w = linha[i:j]
                    out.append(mapa.get(w, w))
                    i = j
                    continue
                out.append(c)
                i += 1
            return ''.join(out)
        corpo_ren = [l if re.match(r'^[ \t]*local\b', l) else _troca_local(l, alvo) for l in linhas]
        then_ren = corpo_ren[ini_then:ini_else]
        else_ren = corpo_ren[ini_else2:fim_else]
        ini_linhas = []
        for l in then_ren:
            if RX_DZSHOW.match(l):
                continue
            ini_linhas.append(l)
        esconde = []
        for g in globais:
            g = alvo[g]
            esconde.append('if %s!=0 then' % g)
            esconde.append('call DzFrameShow(%s,false)' % g)
            esconde.append('endif')
        ini_linhas = ['if %s==0 then' % alvo[globais[0]]] + ini_linhas + esconde + ['endif']
        ini_nome = 'KK_ui_ini_' + nome
        novo_then = []
        for l in then_ren:
            mc = RX_SET_CRIA.match(l)
            if mc:
                g = mc.group(1)
                novo_then.append('if %s==0 then' % g)
                novo_then.append(l)
                novo_then.append('endif')
            else:
                novo_then.append(l)
        novo_else, vistos = [], []
        for _fn, old in destroi:
            dg = alvo[old]
            if dg in vistos:
                continue
            vistos.append(dg)
            novo_else.extend(('if %s!=0 then' % dg, 'call DzFrameShow(%s,false)' % dg, 'endif'))
        novo_corpo = '\n'.join(corpo_ren[:ini_then] + novo_then + corpo_ren[ini_else:ini_else2] + novo_else +
                               corpo_ren[fim_else:])
        achados.append((f, nome, ini_nome, globais, novos_globais, ini_linhas, novo_corpo))

    if not achados:
        return texto, info
    globais_novos = []
    for f, nome, ini_nome, globais, novos_globais, ini_linhas, novo_corpo in sorted(
        achados, key=lambda x: -x[0]['begin']
    ):
        ind = f['indent']
        for g in sorted(novos_globais):
            globais_novos.append('%s %s=0' % ('integer', novos_globais[g]))
        helper = [ind + MARCA + ' ' + nome + ' nasce em toda maquina (fim do main)',
                  ind + 'function ' + ini_nome + ' takes nothing returns nothing'] + ini_linhas + \
                 [ind + 'endfunction', '']
        novo = (
            ind + 'function ' + nome + ' takes ' + f['params'] + ' returns nothing\n' + novo_corpo + ind + 'endfunction'
        )
        norm = norm[:f['begin']] + '\n'.join(helper) + '\n' + novo + norm[f['end_pos']:]
        info['functions'].append(
            {'fname': nome, 'begin': ini_nome, 'globals_block': globais, 'replacements': len(globais)}
        )
    ordem = [x[1] for x in achados]
    info['functions'].sort(key=lambda x: ordem.index(x['fname']))
    if globais_novos:
        mg = re.search(r'(?m)^[ \t]*endglobals\b', norm)
        if mg:
            norm = norm[:mg.start()] + '\n'.join(globais_novos) + '\n' + norm[mg.start():]
    m = RX_MAIN.search(norm)
    if m:
        ind = m.group(1)
        chamadas = [ind + '    call ' + x['begin'] + '()' for x in info['functions']]
        pos = m.end() - len('endfunction') - len(ind)
        norm = norm[:pos] + '\n'.join(chamadas) + '\n' + norm[pos:]
    else:
        m = RX_INITCT.search(norm)
        if m:
            ind = m.group(1)
            chamadas = [ind + '    call ' + x['begin'] + '()' for x in info['functions']]
            pos = m.end() - len('endfunction') - len(ind)
            norm = norm[:pos] + '\n'.join(chamadas) + '\n' + norm[pos:]
        else:
            for x in info['functions']:
                norm = norm.replace(x['begin'] + ' takes nothing returns nothing\n',
                                    x['begin'] + ' takes nothing returns nothing\n', 1)
    return norm.replace('\n', nl), info


def relata(info):
    if info['functions']:
        print(
            '8d local frames: %d function(s) that created frames on one machine only are born at the start on every machine: %s'
            % (
                len(info['functions']),
                ', '.join('%s (%s)' % (x['fname'], ', '.join(x['globals_block'])) for x in info['functions'][:6]),
            )
        )
    if info['outside']:
        print('WARNING 8d local frames: %d function(s) outside the pattern stay as they were: %s'
              % (len(info['outside']), '; '.join(info['outside'][:4])))
