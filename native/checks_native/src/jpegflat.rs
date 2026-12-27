// The conservative proof that a baseline JPEG has a constant alpha component, for blp_check in Rust.
struct Bits<'a> {
    d: &'a [u8],
    pos: usize,
    acc: u64,
    n: u32,
}

impl<'a> Bits<'a> {
    fn new(d: &'a [u8], pos: usize) -> Self {
        Bits { d, pos, acc: 0, n: 0 }
    }
    fn align(&mut self) {
        self.acc = 0;
        self.n = 0;
    }
    fn bits(&mut self, k: u32) -> Option<u32> {
        if k == 0 {
            return Some(0);
        }
        while self.n < k {
            if self.pos >= self.d.len() {
                return None;
            }
            let b = self.d[self.pos];
            self.pos += 1;
            if b == 0xFF {
                if self.pos >= self.d.len() || self.d[self.pos] != 0x00 {
                    return None;
                }
                self.pos += 1;
            }
            self.acc = (self.acc << 8) | b as u64;
            self.n += 8;
        }
        self.n -= k;
        let v = ((self.acc >> self.n) & ((1u64 << k) - 1)) as u32;
        if self.n == 0 {
            self.acc = 0;
        } else {
            self.acc &= (1u64 << self.n) - 1;
        }
        Some(v)
    }
}

struct Huff {
    maxcode: [i32; 18],
    mincode: [i32; 18],
    valptr: [usize; 18],
    symbols: Vec<u8>,
}

impl Huff {
    fn build(counts: &[u8; 16], symbols: Vec<u8>) -> Option<Huff> {
        let mut h = Huff {
            maxcode: [-1; 18],
            mincode: [0; 18],
            valptr: [0; 18],
            symbols,
        };
        let mut code = 0i32;
        let mut k = 0usize;
        for n in 1..=16usize {
            let c = counts[n - 1] as i32;
            if c != 0 {
                h.valptr[n] = k;
                h.mincode[n] = code;
                code += c;
                k += c as usize;
                h.maxcode[n] = code - 1;
            }
            code <<= 1;
        }
        if k != h.symbols.len() || k > 256 {
            return None;
        }
        Some(h)
    }
    fn decode(&self, br: &mut Bits) -> Option<u8> {
        let mut code = 0i32;
        for n in 1..=16usize {
            code = (code << 1) | br.bits(1)? as i32;
            if code <= self.maxcode[n] {
                let idx = self.valptr[n] + (code - self.mincode[n]) as usize;
                return self.symbols.get(idx).copied();
            }
        }
        None
    }
}

#[inline]
fn extend(v: u32, s: u32) -> i32 {
    if s == 0 {
        0
    } else if v < (1u32 << (s - 1)) {
        v as i32 - (1i32 << s) + 1
    } else {
        v as i32
    }
}

fn u16be(b: &[u8], p: usize) -> Option<u16> {
    if p + 2 > b.len() {
        return None;
    }
    Some(((b[p] as u16) << 8) | b[p + 1] as u16)
}

pub fn alpha_flat(jpg: &[u8]) -> Option<bool> {
    let d = jpg;
    if d.len() < 4 || d[0] != 0xFF || d[1] != 0xD8 {
        return None;
    }
    let mut pos = 2usize;
    let mut width = 0u16;
    let mut height = 0u16;
    let mut comps: Vec<(u8, u8, u8)> = Vec::new();
    let mut dc: Vec<Option<Huff>> = (0..4).map(|_| None).collect();
    let mut ac: Vec<Option<Huff>> = (0..4).map(|_| None).collect();
    let mut restart = 0u16;
    let mut ss_parsed = false;
    let mut scan: Vec<(u8, u8, u8, usize)> = Vec::new();
    let mut sq = 0usize;
    while pos + 2 <= d.len() {
        if d[pos] != 0xFF {
            return None;
        }
        while pos < d.len() && d[pos] == 0xFF {
            pos += 1;
        }
        if pos >= d.len() {
            return None;
        }
        let mk = d[pos];
        pos += 1;
        if mk == 0xD9 || mk == 0xD8 || mk == 0x01 || (0xD0..=0xD7).contains(&mk) {
            return None;
        }
        let len = u16be(d, pos)? as usize;
        if len < 2 || pos + len > d.len() {
            return None;
        }
        let seg = &d[pos + 2..pos + len];
        pos += len;
        match mk {
            0xC0 => {
                if seg.len() < 6 || seg[0] != 8 {
                    return None;
                }
                height = u16be(seg, 1)?;
                width = u16be(seg, 3)?;
                let nc = seg[5] as usize;
                if nc != 4 || seg.len() < 6 + 3 * nc {
                    return None;
                }
                comps.clear();
                for i in 0..nc {
                    let cid = seg[6 + 3 * i];
                    let hv = seg[7 + 3 * i];
                    let tq = seg[8 + 3 * i];
                    if hv != 0x11 {
                        return None;
                    }
                    comps.push((cid, hv, tq));
                }
            }
            0xC1..=0xCF => {
                if mk == 0xC4 {
                    let mut q = 0usize;
                    while q < seg.len() {
                        if q + 17 > seg.len() {
                            return None;
                        }
                        let tc = seg[q] >> 4;
                        let th = (seg[q] & 15) as usize;
                        if tc > 1 || th > 3 {
                            return None;
                        }
                        let mut counts = [0u8; 16];
                        counts.copy_from_slice(&seg[q + 1..q + 17]);
                        let n: usize = counts.iter().map(|&x| x as usize).sum();
                        if q + 17 + n > seg.len() {
                            return None;
                        }
                        let syms = seg[q + 17..q + 17 + n].to_vec();
                        let h = Huff::build(&counts, syms)?;
                        if tc == 0 {
                            dc[th] = Some(h);
                        } else {
                            ac[th] = Some(h);
                        }
                        q += 17 + n;
                    }
                } else if mk == 0xC8 || mk == 0xCC {
                } else {
                    return None;
                }
            }
            0xDD => {
                restart = u16be(seg, 0)?;
            }
            0xDA => {
                if comps.len() != 4 || width == 0 || height == 0 || seg.is_empty() {
                    return None;
                }
                let ns = seg[0] as usize;
                if ns != 4 || seg.len() < 1 + 2 * ns + 3 {
                    return None;
                }
                let mut vistos = [false; 4];
                scan.clear();
                for i in 0..ns {
                    let cid = seg[1 + 2 * i];
                    let td = seg[2 + 2 * i] >> 4;
                    let ta = seg[2 + 2 * i] & 15;
                    let orig = comps.iter().position(|c| c.0 == cid)?;
                    if td > 3 || ta > 3 || vistos[orig] {
                        return None;
                    }
                    vistos[orig] = true;
                    scan.push((cid, td, ta, orig));
                }
                if !vistos.iter().all(|&x| x) {
                    return None;
                }
                let ss = seg[1 + 2 * ns];
                let se = seg[2 + 2 * ns];
                let ahal = seg[3 + 2 * ns];
                if ss != 0 || se != 63 || ahal != 0 {
                    return None;
                }
                sq = pos;
                ss_parsed = true;
                break;
            }
            0xD9 => return None,
            _ => {
            }
        }
    }
    if !ss_parsed {
        return None;
    }
    let mcu_w = ((width as usize) + 7) / 8;
    let mcu_h = ((height as usize) + 7) / 8;
    let total = mcu_w.checked_mul(mcu_h)?;
    if total == 0 || total > (1 << 22) {
        return None;
    }
    for &(_cid, td, ta, _orig) in &scan {
        if dc[td as usize].is_none() || ac[ta as usize].is_none() {
            return None;
        }
    }
    let mut br = Bits::new(d, sq);
    let mut pred = [0i32; 4];
    let mut alpha_dc: Option<i32> = None;
    for mcu in 0..total {
        if restart > 0 && mcu > 0 && mcu % restart as usize == 0 {
            br.align();
            if br.pos + 1 >= d.len() || d[br.pos] != 0xFF || !(0xD0..=0xD7).contains(&d[br.pos + 1]) {
                return None;
            }
            br.pos += 2;
            pred = [0; 4];
        }
        for &(_cid, td, ta, orig) in &scan {
            let cat = dc[td as usize].as_ref()?.decode(&mut br)? as u32;
            if cat > 11 {
                return None;
            }
            let mag = br.bits(cat)?;
            pred[orig] = pred[orig].wrapping_add(extend(mag, cat));
            if orig == 3 {
                let v = pred[orig];
                match alpha_dc {
                    None => alpha_dc = Some(v),
                    Some(prev) if prev == v => {}
                    Some(_) => return None,
                }
            }
            let ach = ac[ta as usize].as_ref()?;
            let mut k = 1usize;
            while k <= 63 {
                let rs = ach.decode(&mut br)?;
                let r = (rs >> 4) as usize;
                let s = (rs & 15) as u32;
                if s == 0 {
                    if r == 15 {
                        k += 16;
                        if k > 64 {
                            return None;
                        }
                        continue;
                    }
                    if r != 0 {
                        return None;
                    }
                    break;
                }
                if s > 10 {
                    return None;
                }
                if orig == 3 {
                    return None;
                }
                let _ = br.bits(s)?;
                k += r + 1;
                if k > 64 {
                    return None;
                }
            }
        }
    }
    br.align();
    if br.pos + 1 >= d.len() || d[br.pos] != 0xFF || d[br.pos + 1] != 0xD9 {
        return None;
    }
    if alpha_dc.is_some() {
        Some(true)
    } else {
        None
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn rejects_garbage() {
        assert_eq!(super::alpha_flat(b"nope"), None);
        assert_eq!(super::alpha_flat(b"\xff\xd8\xff\xd9"), None);
    }
}
