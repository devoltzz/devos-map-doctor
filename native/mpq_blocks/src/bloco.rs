// One block validated, read, lightly validated or masked-scanned in Rust: the same verdict, bytes and flags as mpqread.py.
use crate::crypt;
use crate::inflate::{self, Tabelas};

pub const FLAG_IMPLODE: u32 = 0x0000_0100;
pub const FLAG_COMPRESS: u32 = 0x0000_0200;
pub const FLAG_ENCRYPT: u32 = 0x0001_0000;
pub const FLAG_SINGLE: u32 = 0x0100_0000;
pub const FLAG_CRC: u32 = 0x0400_0000;
pub const FLAG_EXISTS: u32 = 0x8000_0000;
pub const TETO_ARQUIVO: i64 = 1 << 30;

pub const NAO_DECIDIDO: i32 = -1;

pub const V_SEM_FLAG: i32 = 1;
pub const V_ALEM_DO_FIM: i32 = 2;
pub const V_SO_PELO_JOGO: i32 = 3;
pub const V_VAZIO: i32 = 4;
pub const V_TETO: i32 = 5;
pub const V_CIFRADO_UNICA: i32 = 6;
pub const V_SEM_CHAVE: i32 = 7;
pub const V_SEM_FORMATO: i32 = 8;
pub const V_UNICA: i32 = 9;
pub const V_UNICA_TAMANHO: i32 = 10;
pub const V_UNICA_COMPRIMIDA: i32 = 12;
pub const V_NAO_COMP_TAMANHO: i32 = 13;
pub const V_NAO_COMP: i32 = 14;
pub const V_MENOR_QUE_TABELA: i32 = 15;
pub const V_TABELA_COMECO: i32 = 16;
pub const V_TABELA_ORDEM: i32 = 17;
pub const V_TABELA_FIM: i32 = 18;
pub const V_SETOR: i32 = 19;
pub const V_FOLGA: i32 = 20;
pub const V_SETORES: i32 = 21;

pub const S_MAIOR: i32 = 1;
pub const S_INFLATE_MAIS: i32 = 2;
pub const S_INFLATE_FALHOU: i32 = 3;
pub const S_INDICE: i32 = 4;
pub const S_VOLTA: i32 = 5;

pub const L_OK: i32 = 0;
pub const L_NADA: i32 = 1;
pub const L_MENOR_QUE_TABELA: i32 = 30;
pub const L_FORA_DE_ORDEM: i32 = 31;
pub const L_SETOR_GRANDE: i32 = 32;
pub const L_TABELA_LONGE: i32 = 33;
pub const L_SETOR_FIM: i32 = 34;
pub const L_INFLATE_MAIS: i32 = 35;
pub const L_INFLATE_FALHOU: i32 = 36;
pub const L_INDICE: i32 = 37;
pub const L_NAO_COMP_FIM: i32 = 38;
pub const L_TETO: i32 = 39;

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Pedido {
    pub off: u32,
    pub cs: u32,
    pub fs: u32,
    pub fl: u32,
    pub modo: u32,
    pub chave: u32,
    pub saida: u64,
    pub cap: u64,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Resposta {
    pub codigo: i32,
    pub sub: i32,
    pub a: i64,
    pub b: i64,
    pub c: i64,
    pub pre: [u8; 8],
    pub npre: u32,
    pub _pad: u32,
    pub nsaida: u64,
    pub ptr: u64,
    pub capsaida: u64,
}

impl Resposta {
    fn v(codigo: i32) -> Self {
        Resposta { codigo, ..Default::default() }
    }
    fn v3(codigo: i32, a: i64, b: i64, c: i64) -> Self {
        Resposta { codigo, a, b, c, ..Default::default() }
    }
}

pub struct Mpq<'a> {
    pub d: &'a [u8],
    pub hoff: u64,
    pub setor: u64,
}

pub struct Oficina {
    pub tab: Tabelas,
    pub buf: Vec<u8>,
    pub tmp: Vec<u8>,
    pub saida: Vec<u8>,
}

impl Oficina {
    pub fn new() -> Self {
        Oficina { tab: Tabelas::new(), buf: Vec::new(), tmp: Vec::new(), saida: Vec::new() }
    }
}

impl Default for Oficina {
    fn default() -> Self {
        Self::new()
    }
}

#[inline]
fn fatia(d: &[u8], i: i64, j: i64) -> &[u8] {
    let n = d.len() as i64;
    let i = i.clamp(0, n);
    let j = j.clamp(0, n);
    if i >= j {
        &d[0..0]
    } else {
        &d[i as usize..j as usize]
    }
}

fn eh_implode(s: &[u8]) -> bool {
    (s.len() > 2 && s[0] == 0x08 && s[1] <= 1) || (s.len() > 3 && s[0] <= 1 && (4..=6).contains(&s[1]))
}

enum Desc {
    Ok,
    Erro(i32, i64, [u8; 8], u32),
    Nao,
}

fn descomprime(sector: &[u8], expected: usize, out: &mut Vec<u8>, t: &mut Tabelas) -> Desc {
    if sector.len() == expected {
        out.clear();
        out.extend_from_slice(sector);
        return Desc::Ok;
    }
    if eh_implode(sector) {
        return Desc::Nao;
    }
    if sector.is_empty() {
        return Desc::Erro(S_INDICE, 0, [0; 8], 0);
    }
    let mask = sector[0];
    let body = &sector[1..];
    match mask {
        0x02 => match inflate::inflate(body, expected, out, t) {
            Ok(()) => Desc::Ok,
            Err(true) => Desc::Erro(S_INFLATE_MAIS, expected as i64, [0; 8], 0),
            Err(false) => {
                let mut pre = [0u8; 8];
                let n = body.len().min(8);
                pre[..n].copy_from_slice(&body[..n]);
                Desc::Erro(S_INFLATE_FALHOU, 0, pre, n as u32)
            }
        },
        0x08 => Desc::Nao,
        0x00 => {
            out.clear();
            out.extend_from_slice(body);
            Desc::Ok
        }
        0x10 | 0x20 | 0x22 | 0x30 | 0x01 | 0x40 | 0x80 | 0x41 | 0x81 | 0x12 => Desc::Nao,
        _ => match inflate::inflate(sector, expected, out, t) {
            Ok(()) => Desc::Ok,
            Err(_) => Desc::Nao,
        },
    }
}

pub fn descomprime_pub(sector: &[u8], expected: usize, out: &mut Vec<u8>, t: &mut Tabelas) -> Result<(), i32> {
    match descomprime(sector, expected, out, t) {
        Desc::Ok => Ok(()),
        Desc::Nao => Err(NAO_DECIDIDO),
        Desc::Erro(sub, _, _, _) => Err(sub),
    }
}

#[inline]
fn u32le(b: &[u8], i: usize) -> u32 {
    u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]])
}

pub fn valida(m: &Mpq, p0: &Pedido, of: &mut Oficina) -> Resposta {
    valida_com(m, p0, of, p0.modo & 1 != 0, if p0.modo & 2 != 0 { Some(p0.chave) } else { None })
}

fn valida_com(m: &Mpq, ped: &Pedido, of: &mut Oficina, nome: bool, dada: Option<u32>) -> Resposta {
    let (off, fs, fl) = (ped.off as i64, ped.fs as i64, ped.fl);
    let mut cs = ped.cs as i64;
    if fl & FLAG_EXISTS == 0 {
        return Resposta::v(V_SEM_FLAG);
    }
    let len = m.d.len() as i64;
    let p = ((m.hoff as i64).wrapping_add(off)) & 0xFFFF_FFFF;
    let cs_sabido = !(cs == 0xFFFF_FFFF || p + cs > len);
    if !cs_sabido {
        cs = len - p;
    }
    let comp = fl & (FLAG_IMPLODE | FLAG_COMPRESS) != 0;
    if nome && !comp && fl & FLAG_SINGLE == 0 && cs != fs && fs != 0 {
        if p + fs > len {
            return Resposta::v(V_ALEM_DO_FIM);
        }
        return Resposta::v(V_SO_PELO_JOGO);
    }
    if p + cs > len {
        return Resposta::v(V_ALEM_DO_FIM);
    }
    if fs == 0 {
        return Resposta::v(V_VAZIO);
    }
    if fs > TETO_ARQUIVO {
        return Resposta::v3(V_TETO, fs, TETO_ARQUIVO >> 20, 0);
    }
    let sec = m.setor as i64;
    let nsec = (fs + sec - 1) / sec;
    let ntab = nsec + 1 + if fl & FLAG_CRC != 0 { 1 } else { 0 };
    let mut key: Option<u32> = None;
    if fl & FLAG_ENCRYPT != 0 {
        if nome {
            key = dada;
        } else if fl & FLAG_SINGLE != 0 {
            return Resposta::v(V_CIFRADO_UNICA);
        } else if comp && dada.is_some() {
            key = dada;
        } else if comp {
            let r8 = fatia(m.d, p, p + 8.min(cs));
            let r8 = if 0 < 8.min(cs) { r8 } else { &m.d[0..0] };
            let chaves = crypt::chaves_setores(r8, sec as u64, (ntab * 4) as u64);
            if chaves.is_empty() {
                return Resposta::v(V_SEM_CHAVE);
            }
            if chaves.len() > 1 {
                let mut primeiro: Option<Resposta> = None;
                for &k in &chaves {
                    let r = valida_com(m, ped, of, false, Some(k));
                    if r.codigo == NAO_DECIDIDO {
                        return r;
                    }
                    if eh_ok(r.codigo) {
                        return r;
                    }
                    if primeiro.is_none() {
                        primeiro = Some(r);
                    }
                }
                return primeiro.unwrap();
            }
            key = Some(chaves[0]);
        } else {
            let r8 = if 0 < 8.min(cs) { fatia(m.d, p, p + 8.min(cs)) } else { &m.d[0..0] };
            match crypt::chave_conteudo(r8, fs as u64) {
                None => return Resposta::v(V_SEM_FORMATO),
                Some(k) => key = Some(k),
            }
        }
        if key.is_none() {
            return Resposta::v(NAO_DECIDIDO);
        }
    }
    let raw = |cs: i64, i: i64, j: Option<i64>| -> &[u8] {
        let fim = match j {
            None => cs,
            Some(j) => j.min(cs),
        };
        if i < fim {
            fatia(m.d, p + i, p + fim)
        } else {
            &m.d[0..0]
        }
    };
    if fl & FLAG_SINGLE != 0 {
        let dados = raw(cs, 0, None);
        if !comp || cs == fs {
            return if cs == fs { Resposta::v(V_UNICA) } else { Resposta::v3(V_UNICA_TAMANHO, cs, fs, 0) };
        }
        of.tmp.clear();
        of.tmp.extend_from_slice(dados);
        if let Some(k) = key {
            crypt::decifra(&mut of.tmp, k);
        }
        let chunk = std::mem::take(&mut of.tmp);
        let r = setor(&chunk, fs, 0, comp, of);
        of.tmp = chunk;
        return match r {
            Ok(None) => Resposta::v(V_UNICA_COMPRIMIDA),
            Ok(Some(x)) => x,
            Err(()) => Resposta::v(NAO_DECIDIDO),
        };
    }
    if !comp {
        if cs != fs {
            return Resposta::v3(V_NAO_COMP_TAMANHO, cs, fs, 0);
        }
        return Resposta::v(V_NAO_COMP);
    }
    let tb0 = raw(cs, 0, Some(ntab * 4));
    if (tb0.len() as i64) < ntab * 4 {
        return Resposta::v(V_MENOR_QUE_TABELA);
    }
    let mut tb = tb0.to_vec();
    if let Some(k) = key {
        crypt::decifra(&mut tb, k.wrapping_sub(1));
    }
    let nt = ntab as usize;
    let offs: Vec<i64> = (0..nt).map(|i| u32le(&tb, 4 * i) as i64).collect();
    if offs[0] != ntab * 4 {
        return Resposta::v3(V_TABELA_COMECO, offs[0], ntab * 4, 0);
    }
    if (0..nt - 1).any(|s| offs[s] > offs[s + 1]) {
        return Resposta::v(V_TABELA_ORDEM);
    }
    let mut folga = false;
    let ultimo = offs[nt - 1];
    if ultimo != cs && (cs_sabido || ultimo > cs) {
        if !nome || p + ultimo > len {
            return Resposta::v3(V_TABELA_FIM, ultimo, cs, 0);
        }
        folga = true;
        if ultimo > cs {
            cs = ultimo;
        }
    }
    let ns = nsec as usize;
    let ordem = std::iter::once(ns - 1).chain(0..ns - 1);
    for s in ordem {
        let c0 = raw(cs, offs[s], Some(offs[s + 1]));
        let esp = sec.min(fs - s as i64 * sec);
        let r = if let Some(k) = key {
            of.tmp.clear();
            of.tmp.extend_from_slice(c0);
            crypt::decifra(&mut of.tmp, k.wrapping_add(s as u32));
            let chunk = std::mem::take(&mut of.tmp);
            let r = setor(&chunk, esp, s as i64, comp, of);
            of.tmp = chunk;
            r
        } else {
            setor(c0, esp, s as i64, comp, of)
        };
        match r {
            Ok(None) => {}
            Ok(Some(x)) => return x,
            Err(()) => return Resposta::v(NAO_DECIDIDO),
        }
    }
    if folga {
        Resposta::v(V_FOLGA)
    } else {
        Resposta::v3(V_SETORES, nsec, 0, 0)
    }
}

fn eh_ok(c: i32) -> bool {
    matches!(c, V_SO_PELO_JOGO | V_VAZIO | V_UNICA | V_UNICA_COMPRIMIDA | V_NAO_COMP | V_FOLGA | V_SETORES)
}

fn setor(chunk: &[u8], esp: i64, s: i64, comp: bool, of: &mut Oficina) -> Result<Option<Resposta>, ()> {
    let n = chunk.len() as i64;
    if n > esp {
        return Ok(Some(Resposta { codigo: V_SETOR, sub: S_MAIOR, a: s, b: n, c: esp, ..Default::default() }));
    }
    if comp && n < esp {
        let mut buf = std::mem::take(&mut of.buf);
        let r = descomprime(chunk, esp as usize, &mut buf, &mut of.tab);
        let volta = buf.len() as i64;
        of.buf = buf;
        match r {
            Desc::Nao => return Err(()),
            Desc::Erro(sub, x, pre, npre) => {
                return Ok(Some(Resposta { codigo: V_SETOR, sub, a: s, b: x, pre, npre, ..Default::default() }));
            }
            Desc::Ok => {
                if volta != esp {
                    return Ok(Some(Resposta { codigo: V_SETOR, sub: S_VOLTA, a: s, b: volta, c: esp,
                                              ..Default::default() }));
                }
            }
        }
    }
    Ok(None)
}

enum Destino<'a> {
    Vec(&'a mut Vec<u8>),
    Resumo(&'a mut Resumo),
}

impl<'a> Destino<'a> {
    fn clear(&mut self) {
        match self {
            Destino::Vec(v) => v.clear(),
            Destino::Resumo(r) => r.clear(),
        }
    }
    fn reserve(&mut self, n: usize) {
        if let Destino::Vec(v) = self {
            v.reserve(n);
        }
    }
    fn push(&mut self, s: &[u8]) {
        match self {
            Destino::Vec(v) => v.extend_from_slice(s),
            Destino::Resumo(r) => r.push(s),
        }
    }
    fn zeros(&mut self, n: usize) {
        match self {
            Destino::Vec(v) => {
                let k = v.len() + n;
                v.resize(k, 0);
            }
            Destino::Resumo(r) => r.zeros(n),
        }
    }
}

const RESUMO_CAP: usize = 4096;

pub struct Resumo {
    pub total: u64,
    pub head: Vec<u8>,
    pub tail: Vec<u8>,
}

impl Resumo {
    pub fn new() -> Self {
        Resumo { total: 0, head: Vec::new(), tail: Vec::new() }
    }
    fn clear(&mut self) {
        self.total = 0;
        self.head.clear();
        self.tail.clear();
    }
    pub fn push(&mut self, s: &[u8]) {
        if s.is_empty() {
            return;
        }
        self.total += s.len() as u64;
        if self.head.len() < RESUMO_CAP {
            let falta = RESUMO_CAP - self.head.len();
            let k = falta.min(s.len());
            self.head.extend_from_slice(&s[..k]);
        }
        if s.len() >= RESUMO_CAP {
            self.tail.clear();
            self.tail.extend_from_slice(&s[s.len() - RESUMO_CAP..]);
        } else {
            let excesso = (self.tail.len() + s.len()).saturating_sub(RESUMO_CAP);
            if excesso > 0 {
                self.tail.drain(..excesso);
            }
            self.tail.extend_from_slice(s);
        }
    }
    pub fn zeros(&mut self, n: usize) {
        if n == 0 {
            return;
        }
        self.total += n as u64;
        if self.head.len() < RESUMO_CAP {
            let k = (RESUMO_CAP - self.head.len()).min(n);
            self.head.resize(self.head.len() + k, 0);
        }
        if n >= RESUMO_CAP {
            self.tail.clear();
            self.tail.resize(RESUMO_CAP, 0);
        } else {
            let excesso = (self.tail.len() + n).saturating_sub(RESUMO_CAP);
            if excesso > 0 {
                self.tail.drain(..excesso);
            }
            let k = self.tail.len() + n;
            self.tail.resize(k, 0);
        }
    }
}

pub fn le(m: &Mpq, ped: &Pedido, of: &mut Oficina, saida: &mut Vec<u8>) -> Resposta {
    le_para(m, ped, of, Destino::Vec(saida))
}

fn le_para(m: &Mpq, ped: &Pedido, of: &mut Oficina, mut saida: Destino) -> Resposta {
    saida.clear();
    let (off, cs, fs, fl) = (ped.off as i64, ped.cs as i64, ped.fs as i64, ped.fl);
    if fl & FLAG_EXISTS == 0 {
        return Resposta::v(L_NADA);
    }
    if fs == 0 {
        return Resposta { codigo: L_OK, nsaida: 0, ..Default::default() };
    }
    let len = m.d.len() as i64;
    let p = ((m.hoff as i64).wrapping_add(off)) & 0xFFFF_FFFF;
    let key = if fl & FLAG_ENCRYPT != 0 {
        if ped.modo & 2 == 0 {
            return Resposta::v(NAO_DECIDIDO);
        }
        Some(ped.chave)
    } else {
        None
    };
    let sec = m.setor as i64;
    let nsec = (fs + sec - 1) / sec;
    let compressed = fl & (FLAG_IMPLODE | FLAG_COMPRESS) != 0;
    if fs > TETO_ARQUIVO {
        return Resposta::v3(L_TETO, fs, TETO_ARQUIVO >> 20, 0);
    }
    if fl & FLAG_SINGLE != 0 {
        let mut data = fatia(m.d, p, p + cs).to_vec();
        if let Some(k) = key {
            crypt::decifra(&mut data, k);
        }
        if compressed {
            let mut buf = std::mem::take(&mut of.buf);
            let r = descomprime(&data, fs as usize, &mut buf, &mut of.tab);
            let r = match r {
                Desc::Nao => Resposta::v(NAO_DECIDIDO),
                Desc::Erro(sub, x, pre, npre) => erro_le(sub, x, pre, npre),
                Desc::Ok => {
                    let n = buf.len().min(fs as usize);
                    saida.push(&buf[..n]);
                    Resposta { codigo: L_OK, nsaida: n as u64, ..Default::default() }
                }
            };
            of.buf = buf;
            return r;
        }
        let n = data.len().min(fs as usize);
        saida.push(&data[..n]);
        return Resposta { codigo: L_OK, nsaida: n as u64, ..Default::default() };
    }
    if !compressed {
        if p + fs > len {
            return Resposta::v3(L_NAO_COMP_FIM, fs, 0, 0);
        }
        let dados = &m.d[p as usize..(p + fs) as usize];
        if let Some(k) = key {
            let mut s = 0u32;
            let mut ini = 0usize;
            while ini < dados.len() {
                let fim = (ini + sec as usize).min(dados.len());
                let mut tmp = std::mem::take(&mut of.tmp);
                tmp.clear();
                tmp.extend_from_slice(&dados[ini..fim]);
                crypt::decifra(&mut tmp, k.wrapping_add(s));
                saida.push(&tmp);
                of.tmp = tmp;
                ini = fim;
                s += 1;
            }
        } else {
            saida.push(dados);
        }
        return Resposta { codigo: L_OK, nsaida: fs as u64, ..Default::default() };
    }
    let ntab = nsec + 1 + if fl & FLAG_CRC != 0 { 1 } else { 0 };
    let tb0 = fatia(m.d, p, p + ntab * 4);
    if (tb0.len() as i64) < ntab * 4 {
        return Resposta::v3(L_MENOR_QUE_TABELA, tb0.len() as i64, 0, 0);
    }
    let mut tb = tb0[..((nsec + 1) * 4) as usize].to_vec();
    if let Some(k) = key {
        crypt::decifra(&mut tb, k.wrapping_sub(1));
    }
    let ns = nsec as usize;
    let offs: Vec<i64> = (0..=ns).map(|i| u32le(&tb, 4 * i) as i64).collect();
    for i in 0..ns {
        if offs[i + 1] < offs[i] {
            return Resposta::v3(L_FORA_DE_ORDEM, i as i64, offs[i], offs[i + 1]);
        }
        if offs[i + 1] - offs[i] > sec {
            return Resposta::v3(L_SETOR_GRANDE, i as i64, offs[i + 1] - offs[i], sec);
        }
    }
    let tam_tabela = ntab * 4;
    if (offs[0] & 0xFFFF_FFFC) > tam_tabela && offs[0] > tam_tabela + 0x400 {
        return Resposta::v3(L_TABELA_LONGE, offs[0], tam_tabela, 0);
    }
    saida.reserve((fs as usize).min(64 << 20));
    let mut w = 0usize;
    for s in 0..ns {
        let ini = (p + offs[s]) & 0xFFFF_FFFF;
        let n = offs[s + 1] - offs[s];
        let c0 = fatia(m.d, ini, ini + n);
        if (c0.len() as i64) < n {
            return Resposta::v3(L_SETOR_FIM, s as i64, 0, 0);
        }
        let expected = sec.min(fs - s as i64 * sec) as usize;
        let mut tmp = std::mem::take(&mut of.tmp);
        let chunk: &[u8] = if let Some(k) = key {
            tmp.clear();
            tmp.extend_from_slice(c0);
            crypt::decifra(&mut tmp, k.wrapping_add(s as u32));
            &tmp
        } else {
            c0
        };
        let nn = n as usize;
        let mut erro = None;
        if nn >= expected {
            saida.push(&chunk[..expected]);
        } else if nn == 0 {
            saida.zeros(expected);
        } else if fl & FLAG_COMPRESS == 0 {
            erro = Some(Resposta::v(NAO_DECIDIDO));
        } else {
            let mut buf = std::mem::take(&mut of.buf);
            match descomprime(chunk, expected, &mut buf, &mut of.tab) {
                Desc::Nao => erro = Some(Resposta::v(NAO_DECIDIDO)),
                Desc::Erro(sub, x, pre, npre) => erro = Some(erro_le(sub, x, pre, npre)),
                Desc::Ok => {
                    let k = buf.len().min(expected);
                    saida.push(&buf[..k]);
                    if k < expected {
                        saida.zeros(expected - k);
                    }
                }
            }
            of.buf = buf;
        }
        of.tmp = tmp;
        if let Some(e) = erro {
            return e;
        }
        w += expected;
    }
    Resposta { codigo: L_OK, nsaida: w as u64, ..Default::default() }
}

fn erro_le(sub: i32, x: i64, pre: [u8; 8], npre: u32) -> Resposta {
    let codigo = match sub {
        S_INFLATE_MAIS => L_INFLATE_MAIS,
        S_INFLATE_FALHOU => L_INFLATE_FALHOU,
        _ => L_INDICE,
    };
    Resposta { codigo, a: x, pre, npre, ..Default::default() }
}

pub const VL_FIM: i32 = 1;
pub const VL_MENOR_TABELA: i32 = 2;
pub const VL_TABELA_COMECO: i32 = 3;
pub const VL_SETOR_FIM: i32 = 4;
pub const VL_SETOR_NAO: i32 = 5;
pub const VL_UNIDADE: i32 = 6;
pub const VL_TABELA_ORDEM: i32 = 20;
pub const VL_SETOR_GRANDE: i32 = 21;
pub const VL_TABELA_LONGE: i32 = 22;

fn vl_ok(head: &[u8]) -> Resposta {
    let mut r = Resposta::v(0);
    if !head.is_empty() {
        let mut v = std::mem::ManuallyDrop::new(head.to_vec());
        r.nsaida = v.len() as u64;
        r.capsaida = v.capacity() as u64;
        r.ptr = v.as_mut_ptr() as u64;
    }
    r
}

fn vl_ruim(codigo: i32, a: i64, b: i64, c: i64) -> Resposta {
    Resposta { codigo, a, b, c, ..Default::default() }
}

pub fn valida_leve(m: &Mpq, ped: &Pedido, of: &mut Oficina, chave: Option<u32>) -> Resposta {
    let (off, fs, fl) = (ped.off as i64, ped.fs as i64, ped.fl);
    if fs == 0 {
        return vl_ok(&[]);
    }
    let len = m.d.len() as i64;
    let p = ((m.hoff as i64).wrapping_add(off)) & 0xFFFF_FFFF;
    let sec = m.setor as i64;
    let key = if fl & FLAG_ENCRYPT != 0 {
        match chave {
            Some(k) => Some(k),
            None => return Resposta::v(NAO_DECIDIDO),
        }
    } else {
        None
    };
    let comp = fl & (FLAG_IMPLODE | FLAG_COMPRESS) != 0;
    if fl & FLAG_SINGLE != 0 || !comp {
        if p + fs.min(sec) > len {
            return vl_ruim(VL_FIM, 0, 0, 0);
        }
        if fl & FLAG_SINGLE != 0 && comp {
            return Resposta::v(NAO_DECIDIDO);
        }
        let n = fs.min(sec) as usize;
        let mut primeiro = m.d[p as usize..p as usize + n].to_vec();
        if let Some(k) = key {
            crypt::decifra(&mut primeiro, k);
        }
        let h = primeiro.len().min(4096);
        return vl_ok(&primeiro[..h]);
    }
    let nsec = (fs + sec - 1) / sec;
    let ntab = nsec + 1 + if fl & FLAG_CRC != 0 { 1 } else { 0 };
    if p + ntab * 4 > len {
        return vl_ruim(VL_MENOR_TABELA, 0, 0, 0);
    }
    let mut peek = [0u8; 4];
    peek.copy_from_slice(&m.d[p as usize..p as usize + 4]);
    if let Some(k) = key {
        crypt::decifra(&mut peek, k.wrapping_sub(1));
    }
    let v0 = u32::from_le_bytes(peek) as i64;
    if !(ntab * 4 <= v0 && v0 <= ntab * 4 + 0x400) {
        return vl_ruim(VL_TABELA_COMECO, 0, 0, 0);
    }
    let mut tb = m.d[p as usize..(p + ntab * 4) as usize].to_vec();
    if let Some(k) = key {
        crypt::decifra(&mut tb, k.wrapping_sub(1));
    }
    let ns = nsec as usize;
    let offs: Vec<i64> = (0..=ns).map(|i| u32le(&tb, 4 * i) as i64).collect();
    let tam_tabela = ntab * 4;
    for i in 0..ns {
        if offs[i + 1] < offs[i] {
            return vl_ruim(VL_TABELA_ORDEM, i as i64, offs[i], offs[i + 1]);
        }
        if offs[i + 1] - offs[i] > sec {
            return vl_ruim(VL_SETOR_GRANDE, i as i64, offs[i + 1] - offs[i], sec);
        }
    }
    if (offs[0] & 0xFFFF_FFFC) > tam_tabela && offs[0] > tam_tabela + 0x400 {
        return vl_ruim(VL_TABELA_LONGE, offs[0], tam_tabela, 0);
    }
    let ini = ((p + offs[0]) & 0xFFFF_FFFF) as i64;
    let n = offs[1] - offs[0];
    if ini + n > len {
        return vl_ruim(VL_SETOR_FIM, 0, 0, 0);
    }
    let esp = sec.min(fs);
    let chunk_n = n.min(65536) as usize;
    let mut chunk = m.d[ini as usize..ini as usize + chunk_n].to_vec();
    if let Some(k) = key {
        crypt::decifra(&mut chunk, k);
    }
    if n >= esp {
        let h = chunk.len().min(4096);
        return vl_ok(&chunk[..h]);
    }
    let quer = esp.min(4096) as usize;
    if chunk.is_empty() {
        return vl_ruim(VL_SETOR_NAO, 0, 0, 0);
    }
    let mask = chunk[0];
    if fl & FLAG_COMPRESS != 0 && mask == 0x02 {
        let mut out = std::mem::take(&mut of.buf);
        let fim = inflate::caminho(&chunk[1..], true, quer, &mut out, &mut of.tab);
        let r = if fim == inflate::Fim::Over && out.len() >= quer {
            let h = out.len().min(4096);
            vl_ok(&out[..h])
        } else {
            vl_ruim(VL_SETOR_NAO, 0, 0, 0)
        };
        of.buf = out;
        return r;
    }
    Resposta::v(NAO_DECIDIDO)
}

fn b64(c: u8) -> bool {
    c.is_ascii_alphanumeric() || matches!(c, b'+' | b'/' | b'=' | b'\r' | b'\n')
}

fn is_ws(c: u8) -> bool {
    matches!(c, 9 | 10 | 11 | 12 | 13 | 32)
}

fn parece_candidato(d: &[u8]) -> bool {
    let mut a = 0usize;
    let mut b = d.len();
    while a < b && is_ws(d[a]) {
        a += 1;
    }
    while b > a && is_ws(d[b - 1]) {
        b -= 1;
    }
    let t = &d[a..b];
    if t.len() < 24 {
        return false;
    }
    let h = &t[..t.len().min(512)];
    if !h.iter().all(|&c| b64(c)) {
        return false;
    }
    let tl = &t[t.len() - t.len().min(64)..];
    if !tl.iter().all(|&c| b64(c)) {
        return false;
    }
    true
}

fn tipo_resumo(r: &Resumo) -> u8 {
    if r.total < 16 || r.tail.len() < 5 || r.head.len() < 4 {
        return 0;
    }
    let n = r.tail.len();
    if &r.tail[n - 5..n - 1] != b"Qimp" {
        return 0;
    }
    if &r.head[1..4] == b"DLX" && r.head[0] != b'M' {
        return 1;
    }
    if &r.head[1..4] == b"LP1" && r.head[0] != b'B' {
        return 2;
    }
    3
}

fn candidato_resumo(r: &Resumo) -> bool {
    if r.total < 24 {
        return false;
    }
    if r.total <= RESUMO_CAP as u64 {
        let d = &r.head[..r.total as usize];
        return parece_candidato(d);
    }
    let mut a = 0usize;
    while a < r.head.len() && is_ws(r.head[a]) {
        a += 1;
    }
    if r.head.len() - a < 512 {
        return true;
    }
    if !r.head[a..a + 512].iter().all(|&c| b64(c)) {
        return false;
    }
    let mut b = r.tail.len();
    while b > 0 && is_ws(r.tail[b - 1]) {
        b -= 1;
    }
    if b < 64 {
        return true;
    }
    r.tail[b - 64..b].iter().all(|&c| b64(c))
}

fn resp_bytes(tipo: i32, sub: i32, v: &[u8]) -> Resposta {
    let mut r = Resposta::v(tipo);
    r.sub = sub;
    if !v.is_empty() {
        let mut v = std::mem::ManuallyDrop::new(v.to_vec());
        r.nsaida = v.len() as u64;
        r.capsaida = v.capacity() as u64;
        r.ptr = v.as_mut_ptr() as u64;
    }
    r
}

pub fn xor4_scan(m: &Mpq, ped: &Pedido, of: &mut Oficina, sonda: bool) -> Resposta {
    let mut res = Resumo::new();
    let r = le_para(m, ped, of, Destino::Resumo(&mut res));
    if r.codigo == NAO_DECIDIDO {
        return Resposta::v(NAO_DECIDIDO);
    }
    if r.codigo != L_OK {
        return Resposta::v(0);
    }
    let tipo = tipo_resumo(&res);
    if tipo != 0 {
        return Resposta::v(tipo as i32);
    }
    if sonda && res.total != 0 && res.head[0] != 0x1b && candidato_resumo(&res) {
        if res.total <= RESUMO_CAP as u64 {
            let d = &res.head[..res.total as usize];
            return resp_bytes(0, 1, d);
        }
        let mut v = Vec::with_capacity(res.total as usize);
        let r2 = le(m, ped, of, &mut v);
        if r2.codigo == L_OK {
            return resp_bytes(0, 1, &v);
        }
    }
    Resposta::v(0)
}
