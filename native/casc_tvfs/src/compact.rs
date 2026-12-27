// The compact game-tree cache entry (DCASC001) and local .idx parser in Rust, the same bytes as memo._casc_encode.
use crate::tvfs::{self, Header, Sink, Span};
use std::collections::{HashMap, HashSet};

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

#[inline]
fn fnv1a(b: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for &c in b {
        h ^= c as u64;
        h = h.wrapping_mul(0x100_0000_01b3);
    }
    h
}

#[inline]
fn ascii_lower_bytes(b: &[u8], out: &mut Vec<u8>) {
    out.clear();
    out.extend(b.iter().map(|&c| if c.is_ascii_uppercase() { c + 32 } else { c }));
}

fn rfind_bytes(hay: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || hay.len() < needle.len() {
        return None;
    }
    let mut i = hay.len() - needle.len();
    loop {
        if &hay[i..i + needle.len()] == needle {
            return Some(i);
        }
        if i == 0 {
            return None;
        }
        i -= 1;
    }
}

fn rx_layer_end_ascii(head: &[u8]) -> usize {
    let prefix = b"war3.w3mod:";
    if head.len() < prefix.len() || &head[..prefix.len()] != prefix {
        return 0;
    }
    let mut pos = prefix.len();
    loop {
        let mut cand = pos;
        let loc = b"_locales\\";
        if cand + loc.len() <= head.len() && &head[cand..cand + loc.len()] == loc {
            cand += loc.len();
        }
        let mut i = cand;
        while i < head.len() && head[i] != b':' && head[i] != b'\\' {
            i += 1;
        }
        if i >= head.len() || head[i] != b':' {
            break;
        }
        let seg_len = i - cand;
        if seg_len >= 7 && &head[i - 6..i] == b".w3mod" {
            pos = i + 1;
        } else {
            break;
        }
    }
    pos
}

fn rx_layer_end_chars(head: &[char]) -> usize {
    let prefix: Vec<char> = "war3.w3mod:".chars().collect();
    if head.len() < prefix.len() || head[..prefix.len()] != prefix[..] {
        return 0;
    }
    let loc: Vec<char> = "_locales\\".chars().collect();
    let dot: Vec<char> = ".w3mod".chars().collect();
    let mut pos = prefix.len();
    loop {
        let mut cand = pos;
        if cand + loc.len() <= head.len() && head[cand..cand + loc.len()] == loc[..] {
            cand += loc.len();
        }
        let mut i = cand;
        while i < head.len() && head[i] != ':' && head[i] != '\\' {
            i += 1;
        }
        if i >= head.len() || head[i] != ':' {
            break;
        }
        let seg_len = i - cand;
        if seg_len >= 7 && head[i - 6..i] == dot[..] {
            pos = i + 1;
        } else {
            break;
        }
    }
    pos
}

fn curto_inicio(key: &[u8]) -> Result<usize, ()> {
    if key.is_ascii() {
        let head_len = match rfind_bytes(key, b".w3mod:") {
            Some(i) => i + 7,
            None => 6.min(key.len()),
        };
        return Ok(rx_layer_end_ascii(&key[..head_len]));
    }
    let s = std::str::from_utf8(key).map_err(|_| ())?;
    let chars: Vec<char> = s.chars().collect();
    let pat: Vec<char> = ".w3mod:".chars().collect();
    let mut achado: Option<usize> = None;
    if chars.len() >= pat.len() {
        let mut i = chars.len() - pat.len();
        loop {
            if chars[i..i + pat.len()] == pat[..] {
                achado = Some(i);
                break;
            }
            if i == 0 {
                break;
            }
            i -= 1;
        }
    }
    let head_len = match achado {
        Some(i) => (i + 7).min(chars.len()),
        None => 6.min(chars.len()),
    };
    let end = rx_layer_end_chars(&chars[..head_len]);
    let byte = s.char_indices().nth(end).map(|(i, _)| i).unwrap_or(s.len());
    Ok(byte)
}

struct CompactSink<'a> {
    subs: HashMap<Vec<u8>, &'a [u8]>,
    vfs: &'a HashSet<Vec<u8>>,
    overrides: &'a HashMap<Vec<u8>, (Vec<u8>, Vec<u8>)>,
    missing: Vec<Vec<u8>>,
    vistos: HashSet<Vec<u8>>,
    falhou: bool,
    prof: u32,
    keys_blob: Vec<u8>,
    koffs: Vec<u32>,
    orig_blob: Vec<u8>,
    ooffs: Vec<u32>,
    span_starts: Vec<u32>,
    span_off: Vec<u32>,
    span_tam: Vec<u32>,
    ek_blob: Vec<u8>,
    same: bool,
    all_single: bool,
    ns: u32,
    n_keys: u32,
    vistas_chaves: HashSet<u64>,
    chave_buf: Vec<u8>,
}

impl<'a> CompactSink<'a> {
    fn adiciona(&mut self, chave: &[u8], orig: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        if chave.contains(&0) || orig.contains(&0) {
            return Err(());
        }
        let h = fnv1a(chave);
        if !self.vistas_chaves.insert(h) {
            return Err(());
        }
        let n = self.n_keys;
        if n > 0 {
            self.keys_blob.push(0);
            self.orig_blob.push(0);
        }
        self.keys_blob.extend_from_slice(chave);
        let s = self.keys_blob.len() as u64 + 1;
        if s > u32::MAX as u64 {
            return Err(());
        }
        self.koffs.push(s as u32);
        self.orig_blob.extend_from_slice(orig);
        let so = self.orig_blob.len() as u64 + 1;
        if so > u32::MAX as u64 {
            return Err(());
        }
        self.ooffs.push(so as u32);
        if chave != orig {
            self.same = false;
        }
        if spans.len() != 1 {
            self.all_single = false;
        }
        for sp in spans {
            if sp.ekey.len() != 9 {
                return Err(());
            }
            self.span_off.push(sp.off);
            self.span_tam.push(sp.tam);
            self.ek_blob.extend_from_slice(sp.ekey);
            self.ns = self.ns.checked_add(1).ok_or(())?;
        }
        self.span_starts.push(self.ns);
        self.n_keys = n.checked_add(1).ok_or(())?;
        Ok(())
    }

    fn caminho_ascii(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        if self.falhou {
            return Ok(());
        }
        let mut buf = std::mem::take(&mut self.chave_buf);
        ascii_lower_bytes(caminho, &mut buf);
        let r = self.adiciona(&buf, caminho, spans);
        self.chave_buf = buf;
        r
    }

    fn caminho_nao_ascii(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        let s = String::from_utf8_lossy(caminho);
        if s.chars().all(|c| c.is_ascii() || c == '\u{FFFD}') {
            if self.falhou {
                return Ok(());
            }
            let orig = s.as_bytes();
            if orig.iter().any(|b| b.is_ascii_uppercase()) {
                let mut buf = std::mem::take(&mut self.chave_buf);
                ascii_lower_bytes(orig, &mut buf);
                let r = self.adiciona(&buf, orig, spans);
                self.chave_buf = buf;
                r
            } else {
                self.adiciona(orig, orig, spans)
            }
        } else {
            match self.overrides.get(caminho) {
                Some((original, chave)) => {
                    if self.falhou {
                        return Ok(());
                    }
                    self.adiciona(chave, original, spans)
                }
                None => {
                    if self.vistos.insert(caminho.to_vec()) {
                        self.missing.push(caminho.to_vec());
                    }
                    self.falhou = true;
                    Ok(())
                }
            }
        }
    }

    fn finaliza(&self, indice_packed: &[u8]) -> Result<Vec<u8>, ()> {
        let mut l = Leitor::novo(indice_packed);
        let n_ind = l.u32().ok_or(())?;
        let ne = l.u32().ok_or(())?;
        let mut ind_secs: Vec<&[u8]> = Vec::with_capacity(6);
        for _ in 0..6 {
            ind_secs.push(l.bytes().ok_or(())?);
        }
        if l.p != indice_packed.len() {
            return Err(());
        }
        let esperado: [(usize, u64); 6] = [
            (9, n_ind as u64),
            (4, n_ind as u64 + 1),
            (4, ne as u64),
            (8, ne as u64),
            (8, ne as u64),
            (4, n_ind as u64),
        ];
        for (i, &(un, cnt)) in esperado.iter().enumerate() {
            if ind_secs[i].len() as u64 != un as u64 * cnt {
                return Err(());
            }
        }

        let n_keys = self.n_keys as usize;
        let n_shorts_est = n_keys;
        let mut koffs_b: Vec<u8> = Vec::with_capacity((n_keys + 1) * 4);
        for &o in &self.koffs {
            koffs_b.extend_from_slice(&o.to_le_bytes());
        }
        let (orig_blob_b, ooffs_b): (Vec<u8>, Vec<u8>) = if self.same {
            (Vec::new(), 0u32.to_le_bytes().to_vec())
        } else {
            let mut oo: Vec<u8> = Vec::with_capacity((n_keys + 1) * 4);
            for &o in &self.ooffs {
                oo.extend_from_slice(&o.to_le_bytes());
            }
            (self.orig_blob.clone(), oo)
        };

        let mut ordem: Vec<u32> = (0..self.n_keys).collect();
        ordem.sort_by(|&a, &b| {
            let ia = a as usize;
            let ib = b as usize;
            let ka0 = self.koffs[ia] as usize;
            let ka1 = self.koffs[ia + 1] as usize - 1;
            let kb0 = self.koffs[ib] as usize;
            let kb1 = self.koffs[ib + 1] as usize - 1;
            self.keys_blob[ka0..ka1].cmp(&self.keys_blob[kb0..kb1])
        });
        let mut sorted_to_orig: Vec<u8> = Vec::with_capacity(n_keys * 4);
        for i in ordem {
            sorted_to_orig.extend_from_slice(&i.to_le_bytes());
        }

        let mut span_starts_b: Vec<u8> = Vec::with_capacity((n_keys + 1) * 4);
        span_starts_b.extend_from_slice(&0u32.to_le_bytes());
        for &v in &self.span_starts {
            span_starts_b.extend_from_slice(&v.to_le_bytes());
        }
        let mut span_off_b: Vec<u8> = Vec::with_capacity(self.span_off.len() * 4);
        for &v in &self.span_off {
            span_off_b.extend_from_slice(&v.to_le_bytes());
        }
        let mut span_tam_b: Vec<u8> = Vec::with_capacity(self.span_tam.len() * 4);
        for &v in &self.span_tam {
            span_tam_b.extend_from_slice(&v.to_le_bytes());
        }

        let key_range = |i: usize| -> (usize, usize) {
            let a = self.koffs[i] as usize;
            let b = self.koffs[i + 1] as usize - 1;
            (a, b)
        };
        let mut shorts: Vec<Vec<u8>> = Vec::with_capacity(n_shorts_est.min(256));
        let mut seen: HashMap<Vec<u8>, u32> = HashMap::new();
        let mut sidx: Vec<u32> = Vec::with_capacity(n_keys);
        for i in 0..n_keys {
            let (a, b) = key_range(i);
            let key = &self.keys_blob[a..b];
            let off = curto_inicio(key)?;
            let sh = &key[off..];
            let idx = match seen.get(sh) {
                Some(&v) => v,
                None => {
                    let v = shorts.len() as u32;
                    seen.insert(sh.to_vec(), v);
                    shorts.push(sh.to_vec());
                    v
                }
            };
            sidx.push(idx);
        }
        if shorts.len() > u32::MAX as usize {
            return Err(());
        }
        let n_shorts = shorts.len();
        let mut shorts_blob: Vec<u8> = Vec::new();
        for (i, sh) in shorts.iter().enumerate() {
            if i > 0 {
                shorts_blob.push(0);
            }
            shorts_blob.extend_from_slice(sh);
        }
        let mut scounts: Vec<u32> = vec![0; n_shorts];
        for &i in &sidx {
            scounts[i as usize] += 1;
        }
        let mut shorts_starts: Vec<u8> = Vec::with_capacity((n_shorts + 1) * 4);
        shorts_starts.extend_from_slice(&0u32.to_le_bytes());
        let mut starts_u32: Vec<u32> = Vec::with_capacity(n_shorts);
        let mut tot: u32 = 0;
        for &c in &scounts {
            starts_u32.push(tot);
            tot = tot.checked_add(c).ok_or(())?;
            shorts_starts.extend_from_slice(&tot.to_le_bytes());
        }
        let mut shorts_keys: Vec<u8> = vec![0u8; n_keys * 4];
        let mut pos = starts_u32;
        for (ki, &si) in sidx.iter().enumerate() {
            let p = pos[si as usize] as usize;
            let dst = &mut shorts_keys[p * 4..p * 4 + 4];
            dst.copy_from_slice(&(ki as u32).to_le_bytes());
            pos[si as usize] += 1;
        }

        let secs: [&[u8]; 18] = [
            &self.keys_blob,
            &koffs_b,
            &orig_blob_b,
            &ooffs_b,
            &sorted_to_orig,
            &span_starts_b,
            &span_off_b,
            &span_tam_b,
            &self.ek_blob,
            &shorts_blob,
            &shorts_starts,
            &shorts_keys,
            ind_secs[0],
            ind_secs[1],
            ind_secs[2],
            ind_secs[3],
            ind_secs[4],
            ind_secs[5],
        ];
        let flags: u32 = (if self.same { 1 } else { 0 }) | (if self.all_single { 2 } else { 0 });
        let mut out: Vec<u8> = Vec::with_capacity(328 + keys_blob_len(&secs));
        out.extend_from_slice(b"DCASC001");
        out.extend_from_slice(&1u32.to_le_bytes());
        out.extend_from_slice(&flags.to_le_bytes());
        out.extend_from_slice(&self.n_keys.to_le_bytes());
        out.extend_from_slice(&self.ns.to_le_bytes());
        out.extend_from_slice(&n_ind.to_le_bytes());
        out.extend_from_slice(&ne.to_le_bytes());
        out.extend_from_slice(&(n_shorts as u32).to_le_bytes());
        out.extend_from_slice(&18u32.to_le_bytes());
        let mut off: u64 = 328;
        for sec in secs.iter() {
            out.extend_from_slice(&off.to_le_bytes());
            out.extend_from_slice(&(sec.len() as u64).to_le_bytes());
            off += sec.len() as u64;
        }
        for sec in secs.iter() {
            out.extend_from_slice(sec);
        }
        Ok(out)
    }
}

fn keys_blob_len(secs: &[&[u8]; 18]) -> usize {
    secs.iter().map(|s| s.len()).sum()
}

impl<'a> Sink for CompactSink<'a> {
    fn arquivo(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()> {
        if caminho.iter().all(|b| *b < 0x80) {
            self.caminho_ascii(caminho, spans)
        } else {
            self.caminho_nao_ascii(caminho, spans)
        }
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

pub fn monta(
    raiz: &[u8],
    subs: &HashMap<Vec<u8>, &[u8]>,
    vfs: &HashSet<Vec<u8>>,
    overrides: &HashMap<Vec<u8>, (Vec<u8>, Vec<u8>)>,
    indice_packed: &[u8],
) -> Result<(i32, Vec<u8>), ()> {
    let mut sink = CompactSink {
        subs: subs.clone(),
        vfs,
        overrides,
        missing: Vec::new(),
        vistos: HashSet::new(),
        falhou: false,
        prof: 0,
        keys_blob: Vec::with_capacity(1 << 20),
        koffs: vec![0],
        orig_blob: Vec::with_capacity(1 << 20),
        ooffs: vec![0],
        span_starts: Vec::with_capacity(1 << 12),
        span_off: Vec::with_capacity(1 << 12),
        span_tam: Vec::with_capacity(1 << 12),
        ek_blob: Vec::with_capacity(1 << 16),
        same: true,
        all_single: true,
        ns: 0,
        n_keys: 0,
        vistas_chaves: HashSet::new(),
        chave_buf: Vec::new(),
    };
    tvfs::percorre(raiz, b"", vfs, &mut sink)?;
    if !sink.missing.is_empty() {
        let mut saida = Vec::new();
        saida.extend_from_slice(&(sink.missing.len() as u32).to_le_bytes());
        for m in &sink.missing {
            saida.extend_from_slice(&(m.len() as u32).to_le_bytes());
            saida.extend_from_slice(m);
        }
        return Ok((2, saida));
    }
    Ok((0, sink.finaliza(indice_packed)?))
}

pub fn indices(blobs: &[&[u8]]) -> Result<Vec<u8>, ()> {
    if blobs.is_empty() {
        return Err(());
    }
    struct Chave {
        key: [u8; 9],
        vals: Vec<(u32, u64, u64)>,
    }
    let mut ordem: Vec<Chave> = Vec::new();
    let mut mapa: HashMap<[u8; 9], usize> = HashMap::new();
    for d in blobs {
        if d.len() < 0x24 {
            return Err(());
        }
        let tam_hash = u32::from_le_bytes([d[0], d[1], d[2], d[3]]);
        let versao = u16::from_le_bytes([d[8], d[9]]);
        let (b_tam, b_off, b_chave, bits) = (d[12], d[13], d[14], d[15]);
        if tam_hash != 0x10 || versao != 7 || (b_tam, b_off, b_chave) != (4, 5, 9) || bits >= 64 {
            return Err(());
        }
        let tam_ent = u32::from_le_bytes([d[0x20], d[0x21], d[0x22], d[0x23]]) as u64;
        let p = 0x28usize;
        let fim = (p as u64 + tam_ent).min(d.len() as u64);
        let n = if fim > p as u64 { ((fim - p as u64) / 18) as usize } else { 0 };
        let mask: u64 = if bits == 0 { 0 } else { (1u64 << bits) - 1 };
        let mut q = p;
        for _ in 0..n {
            let mut key = [0u8; 9];
            key.copy_from_slice(&d[q..q + 9]);
            let alto = d[q + 9] as u64;
            let baixo = u32::from_be_bytes([d[q + 10], d[q + 11], d[q + 12], d[q + 13]]) as u64;
            let tam = u32::from_le_bytes([d[q + 14], d[q + 15], d[q + 16], d[q + 17]]) as u64;
            let v = (alto << 32) | baixo;
            let arq = v >> bits;
            if arq > u32::MAX as u64 {
                return Err(());
            }
            let off = v & mask;
            let idx = match mapa.get(&key) {
                Some(&i) => i,
                None => {
                    let i = ordem.len();
                    mapa.insert(key, i);
                    ordem.push(Chave { key, vals: Vec::new() });
                    i
                }
            };
            ordem[idx].vals.push((arq as u32, off, tam));
            q += 18;
        }
    }
    let n_ind = ordem.len();
    if n_ind > u32::MAX as usize {
        return Err(());
    }
    let mut keys: Vec<u8> = Vec::with_capacity(n_ind * 9);
    let mut starts: Vec<u8> = Vec::with_capacity((n_ind + 1) * 4);
    starts.extend_from_slice(&0u32.to_le_bytes());
    let mut arq: Vec<u8> = Vec::new();
    let mut offs: Vec<u8> = Vec::new();
    let mut tams: Vec<u8> = Vec::new();
    let mut total: u64 = 0;
    for c in &ordem {
        keys.extend_from_slice(&c.key);
        for (a, o, t) in &c.vals {
            arq.extend_from_slice(&a.to_le_bytes());
            offs.extend_from_slice(&o.to_le_bytes());
            tams.extend_from_slice(&t.to_le_bytes());
        }
        total += c.vals.len() as u64;
        if total > u32::MAX as u64 {
            return Err(());
        }
        starts.extend_from_slice(&(total as u32).to_le_bytes());
    }
    let ne = total as u32;
    let mut ord_idx: Vec<u32> = (0..n_ind as u32).collect();
    ord_idx.sort_by(|&a, &b| ordem[a as usize].key.cmp(&ordem[b as usize].key));
    let mut sorted: Vec<u8> = Vec::with_capacity(n_ind * 4);
    for i in ord_idx {
        sorted.extend_from_slice(&i.to_le_bytes());
    }
    let secs: [&[u8]; 6] = [&keys, &starts, &arq, &offs, &tams, &sorted];
    let mut out: Vec<u8> = Vec::new();
    out.extend_from_slice(&(n_ind as u32).to_le_bytes());
    out.extend_from_slice(&ne.to_le_bytes());
    for s in secs.iter() {
        if s.len() > u32::MAX as usize {
            return Err(());
        }
        out.extend_from_slice(&(s.len() as u32).to_le_bytes());
        out.extend_from_slice(s);
    }
    Ok(out)
}
