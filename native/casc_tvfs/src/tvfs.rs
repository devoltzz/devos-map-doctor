// The TVFS header, tree walk, spans and refs walk in Rust, the same as casc_wc3.py.
#[derive(Clone, Copy)]
pub struct Header {
    pub t_ek: usize,
    pub off_path: usize,
    pub tam_path: usize,
    pub off_vfs: usize,
    pub off_cft: usize,
    pub larg_cft: usize,
}

#[derive(Clone, Copy)]
pub struct Span<'a> {
    pub off: u32,
    pub tam: u32,
    pub ekey: &'a [u8],
}

pub trait Sink {
    fn arquivo(&mut self, caminho: &[u8], spans: &[Span<'_>]) -> Result<(), ()>;
    fn subarvore(&mut self, caminho: &[u8], ekey: &[u8]) -> Result<(), ()>;
}

#[inline]
fn be32(d: &[u8], o: usize) -> u32 {
    u32::from_be_bytes([d[o], d[o + 1], d[o + 2], d[o + 3]])
}

pub fn cabecalho(d: &[u8]) -> Option<Header> {
    if d.len() < 38 || &d[0..4] != b"TVFS" {
        return None;
    }
    let t_ek = d[6] as usize;
    let off_path = be32(d, 12) as usize;
    let tam_path = be32(d, 16) as usize;
    let off_vfs = be32(d, 20) as usize;
    let off_cft = be32(d, 28) as usize;
    let tam_cft = be32(d, 32) as usize;
    let larg_cft = if tam_cft > 0xFF_FFFF {
        4
    } else if tam_cft > 0xFFFF {
        3
    } else if tam_cft > 0xFF {
        2
    } else {
        1
    };
    Some(Header { t_ek, off_path, tam_path, off_vfs, off_cft, larg_cft })
}

#[inline]
pub fn e_subarvore(ekey: &[u8], vfs: &std::collections::HashSet<Vec<u8>>) -> bool {
    let n = ekey.len().min(9);
    vfs.contains(&ekey[..n])
}

pub fn tabela<'a>(
    d: &'a [u8],
    h: &Header,
    mut p: usize,
    fim: usize,
    buf: &mut Vec<u8>,
    base_len: usize,
    vfs: &std::collections::HashSet<Vec<u8>>,
    sink: &mut dyn Sink,
    depth: u32,
) -> Result<(), ()> {
    if depth > 256 || fim > d.len() || p > d.len() {
        return Err(());
    }
    let mut spans: Vec<Span<'a>> = Vec::new();
    while p < fim {
        if d[p] == 0 {
            buf.push(b'\\');
            p += 1;
        }
        if p < fim && d[p] != 0xFF {
            let n = d[p] as usize;
            let ini = p + 1;
            let fim_nome = ini.checked_add(n).ok_or(())?;
            if fim_nome > d.len() {
                return Err(());
            }
            buf.extend_from_slice(&d[ini..fim_nome]);
            p = fim_nome;
        }
        if p < fim && d[p] == 0 {
            buf.push(b'\\');
            p += 1;
        } else if p < fim && d[p] != 0xFF {
            buf.push(b'\\');
        }
        if p < fim && d[p] == 0xFF {
            if p + 5 > d.len() {
                return Err(());
            }
            let valor = be32(d, p + 1);
            p += 5;
            if valor & 0x8000_0000 != 0 {
                let tam = (valor & 0x7FFF_FFFF) as usize;
                if tam < 4 {
                    return Err(());
                }
                let fim_dir = p.checked_add(tam - 4).ok_or(())?;
                if fim_dir > d.len() {
                    return Err(());
                }
                let filho_base = buf.len();
                tabela(d, h, p, fim_dir, buf, filho_base, vfs, sink, depth + 1)?;
                buf.truncate(filho_base);
                p = fim_dir;
            } else {
                let off = h.off_vfs.checked_add(valor as usize).ok_or(())?;
                if off >= d.len() {
                    return Err(());
                }
                let n = d[off] as usize;
                if n == 0 || n > 224 {
                    return Err(());
                }
                let mut q = off + 1;
                spans.clear();
                for _ in 0..n {
                    let passo = 8 + h.larg_cft;
                    let fim_sp = q.checked_add(passo).ok_or(())?;
                    if fim_sp > d.len() {
                        return Err(());
                    }
                    let c_off = be32(d, q);
                    let c_tam = be32(d, q + 4);
                    let mut o_cft: usize = 0;
                    for k in 0..h.larg_cft {
                        o_cft = (o_cft << 8) | d[q + 8 + k] as usize;
                    }
                    q = fim_sp;
                    let pos = h.off_cft.checked_add(o_cft).ok_or(())?;
                    let fim_ek = pos.checked_add(h.t_ek).ok_or(())?;
                    if pos > d.len() || fim_ek > d.len() {
                        return Err(());
                    }
                    spans.push(Span { off: c_off, tam: c_tam, ekey: &d[pos..fim_ek] });
                }
                if spans.len() == 1 && e_subarvore(spans[0].ekey, vfs) {
                    sink.subarvore(&buf, spans[0].ekey)?;
                } else {
                    sink.arquivo(&buf, &spans)?;
                }
            }
            buf.truncate(base_len);
        }
    }
    Ok(())
}

pub fn percorre(
    d: &[u8],
    prefixo: &[u8],
    vfs: &std::collections::HashSet<Vec<u8>>,
    sink: &mut dyn Sink,
) -> Result<(), ()> {
    let h = cabecalho(d).ok_or(())?;
    let fim = h.off_path.checked_add(h.tam_path).ok_or(())?;
    if fim > d.len() {
        return Err(());
    }
    let mut buf = prefixo.to_vec();
    let base = buf.len();
    tabela(d, &h, h.off_path, fim, &mut buf, base, vfs, sink, 0)
}

pub fn refs_blob(
    d: &[u8],
    h: &Header,
    mut p: usize,
    fim: usize,
    buf: &mut Vec<u8>,
    base_len: usize,
    vfs: &std::collections::HashSet<Vec<u8>>,
    out: &mut Vec<Vec<u8>>,
    depth: u32,
) -> Result<(), ()> {
    if depth > 256 || fim > d.len() || p > d.len() {
        return Err(());
    }
    while p < fim {
        if d[p] == 0 {
            buf.push(b'\\');
            p += 1;
        }
        if p < fim && d[p] != 0xFF {
            let n = d[p] as usize;
            let ini = p + 1;
            let fim_nome = ini.checked_add(n).ok_or(())?;
            if fim_nome > d.len() {
                return Err(());
            }
            buf.extend_from_slice(&d[ini..fim_nome]);
            p = fim_nome;
        }
        if p < fim && d[p] == 0 {
            buf.push(b'\\');
            p += 1;
        } else if p < fim && d[p] != 0xFF {
            buf.push(b'\\');
        }
        if p < fim && d[p] == 0xFF {
            if p + 5 > d.len() {
                return Err(());
            }
            let valor = be32(d, p + 1);
            p += 5;
            if valor & 0x8000_0000 != 0 {
                let tam = (valor & 0x7FFF_FFFF) as usize;
                if tam < 4 {
                    return Err(());
                }
                let fim_dir = p.checked_add(tam - 4).ok_or(())?;
                if fim_dir > d.len() {
                    return Err(());
                }
                let filho_base = buf.len();
                refs_blob(d, h, p, fim_dir, buf, filho_base, vfs, out, depth + 1)?;
                buf.truncate(filho_base);
                p = fim_dir;
            } else {
                let off = h.off_vfs.checked_add(valor as usize).ok_or(())?;
                if off >= d.len() {
                    return Err(());
                }
                let n = d[off] as usize;
                if n == 0 || n > 224 {
                    return Err(());
                }
                if n == 1 {
                    let passo = 8 + h.larg_cft;
                    let fim_sp = (off + 1).checked_add(passo).ok_or(())?;
                    if fim_sp > d.len() {
                        return Err(());
                    }
                    let q = off + 1;
                    let mut o_cft: usize = 0;
                    for k in 0..h.larg_cft {
                        o_cft = (o_cft << 8) | d[q + 8 + k] as usize;
                    }
                    let pos = h.off_cft.checked_add(o_cft).ok_or(())?;
                    let fim_ek = pos.checked_add(h.t_ek).ok_or(())?;
                    if pos > d.len() || fim_ek > d.len() {
                        return Err(());
                    }
                    let ekey = &d[pos..fim_ek];
                    if e_subarvore(ekey, vfs) {
                        out.push(ekey.to_vec());
                    }
                }
            }
            buf.truncate(base_len);
        }
    }
    Ok(())
}

pub fn refs_do_blob(d: &[u8], vfs: &std::collections::HashSet<Vec<u8>>, out: &mut Vec<Vec<u8>>) -> Result<(), ()> {
    let h = cabecalho(d).ok_or(())?;
    let fim = h.off_path.checked_add(h.tam_path).ok_or(())?;
    if fim > d.len() {
        return Err(());
    }
    let mut buf = Vec::new();
    refs_blob(d, &h, h.off_path, fim, &mut buf, 0, vfs, out, 0)
}
