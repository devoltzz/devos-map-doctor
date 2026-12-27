// The C ABI v2 of the CASC TVFS parser and tree builder in Rust: the analysis, the refs, the full tree pickle, the compact cache entry and the index parser.
pub mod compact;
pub mod pickle;
pub mod tvfs;

use pickle::Pickle;
use std::collections::{HashMap, HashSet};
use std::panic::{catch_unwind, AssertUnwindSafe};
use tvfs::{Header, Sink, Span};

pub const VERSAO: u32 = 2;

struct Leitor<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> Leitor<'a> {
    fn novo(b: &'a [u8]) -> Leitor<'a> {
        Leitor { b, p: 0 }
    }

    fn u32(&mut self) -> Option<u32> {
        if self.p + 4 > self.b.len() {
            return None;
        }
        let v = u32::from_le_bytes([self.b[self.p], self.b[self.p + 1], self.b[self.p + 2], self.b[self.p + 3]]);
        self.p += 4;
        Some(v)
    }

    fn bytes(&mut self) -> Option<&'a [u8]> {
        let n = self.u32()? as usize;
        let fim = self.p.checked_add(n)?;
        if fim > self.b.len() {
            return None;
        }
        let v = &self.b[self.p..fim];
        self.p = fim;
        Some(v)
    }
}

fn le_vfs(b: &[u8]) -> Option<std::collections::HashSet<Vec<u8>>> {
    if b.is_empty() {
        return Some(std::collections::HashSet::new());
    }
    let mut l = Leitor::novo(b);
    let n = l.u32()? as usize;
    let mut out = std::collections::HashSet::with_capacity(n.min(4096));
    for _ in 0..n {
        out.insert(l.bytes()?.to_vec());
    }
    if l.p != b.len() {
        return None;
    }
    Some(out)
}

fn escreve_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_le_bytes());
}

struct EventosSink {
    out: Vec<u8>,
    n: u32,
}

impl Sink for EventosSink {
    fn arquivo(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        self.out.push(0);
        escreve_u32(&mut self.out, caminho.len() as u32);
        self.out.extend_from_slice(caminho);
        escreve_u32(&mut self.out, spans.len() as u32);
        for s in spans {
            escreve_u32(&mut self.out, s.off);
            escreve_u32(&mut self.out, s.tam);
            escreve_u32(&mut self.out, s.ekey.len() as u32);
            self.out.extend_from_slice(s.ekey);
        }
        self.n += 1;
        Ok(())
    }

    fn subarvore(&mut self, caminho: &[u8], ekey: &[u8]) -> Result<(), ()> {
        self.out.push(1);
        escreve_u32(&mut self.out, caminho.len() as u32);
        self.out.extend_from_slice(caminho);
        escreve_u32(&mut self.out, ekey.len() as u32);
        self.out.extend_from_slice(ekey);
        self.n += 1;
        Ok(())
    }
}

struct MontaSink<'a> {
    subs: HashMap<Vec<u8>, &'a [u8]>,
    vfs: &'a std::collections::HashSet<Vec<u8>>,
    overrides: &'a HashMap<Vec<u8>, (Vec<u8>, Vec<u8>)>,
    pk: Pickle,
    missing: Vec<Vec<u8>>,
    vistos: HashSet<Vec<u8>>,
    falhou: bool,
    prof: u32,
}

impl<'a> MontaSink<'a> {
    fn caminho_ascii(&mut self, caminho: &[u8], spans: &[Span<'_>]) {
        if self.falhou {
            return;
        }
        if caminho.iter().any(|b| b.is_ascii_uppercase()) {
            let chave: Vec<u8> = caminho
                .iter()
                .map(|b| if b.is_ascii_uppercase() { b + 32 } else { *b })
                .collect();
            self.pk.entrada(&chave, caminho, spans);
        } else {
            self.pk.entrada(caminho, caminho, spans);
        }
    }

    fn caminho_nao_ascii(&mut self, caminho: &[u8], spans: &[Span<'_>]) {
        let s = String::from_utf8_lossy(caminho);
        if s.chars().all(|c| c.is_ascii() || c == '\u{FFFD}') {
            if self.falhou {
                return;
            }
            let orig = s.as_bytes();
            if orig.iter().any(|b| b.is_ascii_uppercase()) {
                let chave: Vec<u8> = orig
                    .iter()
                    .map(|b| if b.is_ascii_uppercase() { b + 32 } else { *b })
                    .collect();
                self.pk.entrada(&chave, orig, spans);
            } else {
                self.pk.entrada(orig, orig, spans);
            }
            return;
        }
        match self.overrides.get(caminho) {
            Some((original, chave)) => {
                if !self.falhou {
                    self.pk.entrada(chave, original, spans);
                }
            }
            None => {
                if self.vistos.insert(caminho.to_vec()) {
                    self.missing.push(caminho.to_vec());
                }
                self.falhou = true;
            }
        }
    }
}

impl<'a> Sink for MontaSink<'a> {
    fn arquivo(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        if caminho.iter().all(|b| *b < 0x80) {
            self.caminho_ascii(caminho, spans);
        } else {
            self.caminho_nao_ascii(caminho, spans);
        }
        Ok(())
    }

    fn subarvore(&mut self, caminho: &[u8], ekey: &[u8]) -> Result<(), ()> {
        let blob = *self.subs.get(ekey).ok_or(())?;
        let h: Header = tvfs::cabecalho(blob).ok_or(())?;
        let fim = h.off_path.checked_add(h.tam_path).ok_or(())?;
        if fim > blob.len() {
            return Err(());
        }
        let vfs = self.vfs;
        let mut buf = Vec::with_capacity(caminho.len() + 1);
        buf.extend_from_slice(caminho);
        buf.push(b':');
        let base = buf.len();
        if self.prof >= 256 {
            return Err(());
        }
        self.prof += 1;
        let r = tvfs::tabela(blob, &h, h.off_path, fim, &mut buf, base, vfs, self, 0);
        self.prof -= 1;
        r
    }
}

unsafe fn fatia<'a>(p: *const u8, n: usize) -> Option<&'a [u8]> {
    if n == 0 {
        Some(&[])
    } else if p.is_null() {
        None
    } else {
        Some(std::slice::from_raw_parts(p, n))
    }
}

fn devolve(v: Vec<u8>, out: *mut *mut u8, out_n: *mut usize) -> i32 {
    if out.is_null() || out_n.is_null() {
        return 1;
    }
    unsafe {
        if v.is_empty() {
            *out = std::ptr::null_mut();
            *out_n = 0;
            return 0;
        }
        let mut boxed = v.into_boxed_slice();
        let n = boxed.len();
        let ptr = boxed.as_mut_ptr();
        std::mem::forget(boxed);
        *out = ptr;
        *out_n = n;
        0
    }
}

#[no_mangle]
pub extern "C" fn casc_tvfs_versao() -> u32 {
    VERSAO
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_libera(p: *mut u8, n: usize) {
    if !p.is_null() {
        let _ = Vec::from_raw_parts(p, n, n);
    }
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_analisa(
    blob: *const u8,
    blob_n: usize,
    prefixo: *const u8,
    prefixo_n: usize,
    vfs: *const u8,
    vfs_n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> i32 {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<Vec<u8>, ()> {
        let d = fatia(blob, blob_n).ok_or(())?;
        let pre = fatia(prefixo, prefixo_n).ok_or(())?;
        let v = le_vfs(fatia(vfs, vfs_n).ok_or(())?).ok_or(())?;
        let mut sink = EventosSink { out: vec![0, 0, 0, 0], n: 0 };
        tvfs::percorre(d, pre, &v, &mut sink)?;
        let n = sink.n.to_le_bytes();
        sink.out[0..4].copy_from_slice(&n);
        Ok(sink.out)
    }));
    match r {
        Ok(Ok(v)) => devolve(v, out, out_n),
        _ => {
            if !out.is_null() && !out_n.is_null() {
                *out = std::ptr::null_mut();
                *out_n = 0;
            }
            1
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_refs(
    blob: *const u8,
    blob_n: usize,
    vfs: *const u8,
    vfs_n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> i32 {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<Vec<u8>, ()> {
        let d = fatia(blob, blob_n).ok_or(())?;
        let v = le_vfs(fatia(vfs, vfs_n).ok_or(())?).ok_or(())?;
        let mut refs: Vec<Vec<u8>> = Vec::new();
        tvfs::refs_do_blob(d, &v, &mut refs)?;
        let mut outbuf = Vec::with_capacity(4 + refs.len() * 12);
        escreve_u32(&mut outbuf, refs.len() as u32);
        for r in &refs {
            escreve_u32(&mut outbuf, r.len() as u32);
            outbuf.extend_from_slice(r);
        }
        Ok(outbuf)
    }));
    match r {
        Ok(Ok(v)) => devolve(v, out, out_n),
        _ => {
            if !out.is_null() && !out_n.is_null() {
                *out = std::ptr::null_mut();
                *out_n = 0;
            }
            1
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_monta(
    raiz: *const u8,
    raiz_n: usize,
    subs: *const u8,
    subs_n: usize,
    vfs: *const u8,
    vfs_n: usize,
    overrides: *const u8,
    overrides_n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> i32 {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<(i32, Vec<u8>), ()> {
        let d = fatia(raiz, raiz_n).ok_or(())?;
        let v = le_vfs(fatia(vfs, vfs_n).ok_or(())?).ok_or(())?;
        let mut mapa: HashMap<Vec<u8>, &[u8]> = HashMap::new();
        let subs_b = fatia(subs, subs_n).ok_or(())?;
        if !subs_b.is_empty() {
            let mut l = Leitor::novo(subs_b);
            let n = l.u32().ok_or(())? as usize;
            for _ in 0..n {
                let ek = l.bytes().ok_or(())?.to_vec();
                let bl = l.bytes().ok_or(())?;
                mapa.insert(ek, bl);
            }
            if l.p != subs_b.len() {
                return Err(());
            }
        }
        let mut over: HashMap<Vec<u8>, (Vec<u8>, Vec<u8>)> = HashMap::new();
        let over_b = fatia(overrides, overrides_n).ok_or(())?;
        if !over_b.is_empty() {
            let mut l = Leitor::novo(over_b);
            let n = l.u32().ok_or(())? as usize;
            for _ in 0..n {
                let raw = l.bytes().ok_or(())?.to_vec();
                let orig = l.bytes().ok_or(())?.to_vec();
                let low = l.bytes().ok_or(())?.to_vec();
                over.insert(raw, (orig, low));
            }
            if l.p != over_b.len() {
                return Err(());
            }
        }
        let mut sink = MontaSink {
            subs: mapa,
            vfs: &v,
            overrides: &over,
            pk: Pickle::dicionario(),
            missing: Vec::new(),
            vistos: HashSet::new(),
            falhou: false,
            prof: 0,
        };
        tvfs::percorre(d, b"", &v, &mut sink)?;
        if !sink.missing.is_empty() {
            let mut saida = Vec::new();
            escreve_u32(&mut saida, sink.missing.len() as u32);
            for m in &sink.missing {
                escreve_u32(&mut saida, m.len() as u32);
                saida.extend_from_slice(m);
            }
            return Ok((2, saida));
        }
        Ok((0, sink.pk.fim()))
    }));
    match r {
        Ok(Ok((cod, v))) => {
            let rc = devolve(v, out, out_n);
            if rc != 0 {
                1
            } else {
                cod
            }
        }
        _ => {
            if !out.is_null() && !out_n.is_null() {
                *out = std::ptr::null_mut();
                *out_n = 0;
            }
            1
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_indices(
    blobs: *const u8,
    blobs_n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> i32 {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<Vec<u8>, ()> {
        let b = fatia(blobs, blobs_n).ok_or(())?;
        let mut l = Leitor::novo(b);
        let n = l.u32().ok_or(())? as usize;
        let mut lista: Vec<&[u8]> = Vec::with_capacity(n.min(1024));
        for _ in 0..n {
            lista.push(l.bytes().ok_or(())?);
        }
        if l.p != b.len() {
            return Err(());
        }
        compact::indices(&lista)
    }));
    match r {
        Ok(Ok(v)) => devolve(v, out, out_n),
        _ => {
            if !out.is_null() && !out_n.is_null() {
                *out = std::ptr::null_mut();
                *out_n = 0;
            }
            1
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn casc_tvfs_compact(
    raiz: *const u8,
    raiz_n: usize,
    subs: *const u8,
    subs_n: usize,
    vfs: *const u8,
    vfs_n: usize,
    overrides: *const u8,
    overrides_n: usize,
    indice: *const u8,
    indice_n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> i32 {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<(i32, Vec<u8>), ()> {
        let d = fatia(raiz, raiz_n).ok_or(())?;
        let v = le_vfs(fatia(vfs, vfs_n).ok_or(())?).ok_or(())?;
        let ind_b = fatia(indice, indice_n).ok_or(())?;
        let mut mapa: HashMap<Vec<u8>, &[u8]> = HashMap::new();
        let subs_b = fatia(subs, subs_n).ok_or(())?;
        if !subs_b.is_empty() {
            let mut l = Leitor::novo(subs_b);
            let n = l.u32().ok_or(())? as usize;
            for _ in 0..n {
                let ek = l.bytes().ok_or(())?.to_vec();
                let bl = l.bytes().ok_or(())?;
                mapa.insert(ek, bl);
            }
            if l.p != subs_b.len() {
                return Err(());
            }
        }
        let mut over: HashMap<Vec<u8>, (Vec<u8>, Vec<u8>)> = HashMap::new();
        let over_b = fatia(overrides, overrides_n).ok_or(())?;
        if !over_b.is_empty() {
            let mut l = Leitor::novo(over_b);
            let n = l.u32().ok_or(())? as usize;
            for _ in 0..n {
                let raw = l.bytes().ok_or(())?.to_vec();
                let orig = l.bytes().ok_or(())?.to_vec();
                let low = l.bytes().ok_or(())?.to_vec();
                over.insert(raw, (orig, low));
            }
            if l.p != over_b.len() {
                return Err(());
            }
        }
        compact::monta(d, &mapa, &v, &over, ind_b)
    }));
    match r {
        Ok(Ok((cod, v))) => {
            let rc = devolve(v, out, out_n);
            if rc != 0 {
                1
            } else {
                cod
            }
        }
        _ => {
            if !out.is_null() && !out_n.is_null() {
                *out = std::ptr::null_mut();
                *out_n = 0;
            }
            1
        }
    }
}
