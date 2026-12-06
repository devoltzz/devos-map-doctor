// Inflate in Rust with the error rules of the zlib Python uses.
const K_SUB: u32 = 1;
const K_INVALID: u32 = 2;

const LBASE: [u16; 29] = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115,
                          131, 163, 195, 227, 258];
const LEXT: [u8; 29] = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DBASE: [u16; 30] = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537,
                          2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DEXT: [u8; 30] = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13,
                        13];
const ORDEM: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Fim {
    Over,
    Eof,
    Fail,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Stop {
    Para,
    Ruim,
}

struct Bits<'a> {
    d: &'a [u8],
    pos: usize,
    hold: u64,
    n: u32,
}

impl<'a> Bits<'a> {
    fn new(d: &'a [u8]) -> Self {
        Bits { d, pos: 0, hold: 0, n: 0 }
    }

    #[inline(always)]
    fn refill(&mut self) {
        if self.n > 56 {
            return;
        }
        if self.pos + 8 <= self.d.len() {
            let v = u64::from_le_bytes(self.d[self.pos..self.pos + 8].try_into().unwrap());
            self.hold |= v << self.n;
            let k = (63 - self.n) >> 3;
            self.pos += k as usize;
            self.n += k << 3;
        } else {
            while self.n <= 56 && self.pos < self.d.len() {
                self.hold |= (self.d[self.pos] as u64) << self.n;
                self.pos += 1;
                self.n += 8;
            }
        }
    }

    #[inline(always)]
    fn need(&mut self, k: u32) -> Result<(), Stop> {
        if self.n < k {
            self.refill();
            if self.n < k {
                return Err(Stop::Para);
            }
        }
        Ok(())
    }

    #[inline(always)]
    fn take(&mut self, k: u32) -> u32 {
        let v = (self.hold & ((1u64 << k) - 1)) as u32;
        self.hold >>= k;
        self.n -= k;
        v
    }

    #[inline(always)]
    fn bits(&mut self, k: u32) -> Result<u32, Stop> {
        if k == 0 {
            return Ok(0);
        }
        self.need(k)?;
        Ok(self.take(k))
    }

    fn to_bytes(&mut self) {
        let r = self.n & 7;
        self.take(r);
        self.pos -= (self.n >> 3) as usize;
        self.hold = 0;
        self.n = 0;
    }
}

struct Huff {
    t: Vec<u32>,
    raiz: u32,
}

impl Huff {
    fn empty(raiz: u32) -> Self {
        Huff { t: vec![0; 1 << raiz], raiz }
    }

    fn build(&mut self, lens: &[u8], codes: bool) -> Result<(), Stop> {
        let mut count = [0u16; 16];
        for &l in lens {
            count[l as usize] += 1;
        }
        let mut max = 15;
        while max >= 1 && count[max] == 0 {
            max -= 1;
        }
        let rsize = 1usize << self.raiz;
        self.t.truncate(rsize);
        if max == 0 {
            let e = if codes { 1 << 16 } else { (K_INVALID << 24) | (1 << 16) };
            self.t.fill(e);
            return Ok(());
        }
        let mut left: i32 = 1;
        for len in 1..16 {
            left <<= 1;
            left -= count[len] as i32;
            if left < 0 {
                return Err(Stop::Ruim);
            }
        }
        if left > 0 && (codes || max != 1) {
            return Err(Stop::Ruim);
        }
        if left > 0 {
            let s = lens.iter().position(|&l| l == 1).unwrap() as u32;
            for (i, x) in self.t.iter_mut().enumerate() {
                *x = if i & 1 == 0 { s | (1 << 16) } else { (K_INVALID << 24) | (1 << 16) };
            }
            return Ok(());
        }
        count[0] = 0;
        let mut next = [0u32; 16];
        let mut code = 0u32;
        for len in 1..16 {
            code = (code + count[len - 1] as u32) << 1;
            next[len] = code;
        }
        let raiz = self.raiz;
        let rmask = (rsize - 1) as u32;
        let mut sub_bits = [0u8; 1 << 10];
        let mut longos = false;
        if max as u32 > raiz {
            let mut nx = next;
            for &l in lens {
                if l == 0 {
                    continue;
                }
                let l = l as u32;
                let c = nx[l as usize];
                nx[l as usize] += 1;
                if l > raiz {
                    longos = true;
                    let rev = c.reverse_bits() >> (32 - l);
                    let p = (rev & rmask) as usize;
                    sub_bits[p] = sub_bits[p].max((l - raiz) as u8);
                }
            }
        }
        if longos {
            let total: usize = sub_bits[..rsize].iter().filter(|&&b| b != 0).map(|&b| 1usize << b).sum();
            self.t.resize(rsize + total, 0);
            let mut cur = rsize;
            for p in 0..rsize {
                if sub_bits[p] != 0 {
                    self.t[p] = (cur as u32) << 8 | sub_bits[p] as u32 | (K_SUB << 28);
                    cur += 1 << sub_bits[p];
                }
            }
        }
        for (s, &l) in lens.iter().enumerate() {
            if l == 0 {
                continue;
            }
            let l = l as u32;
            let c = next[l as usize];
            next[l as usize] += 1;
            let rev = c.reverse_bits() >> (32 - l);
            let e = (s as u32) | (l << 16);
            if l <= raiz {
                let mut i = rev as usize;
                while i < rsize {
                    self.t[i] = e;
                    i += 1 << l;
                }
            } else {
                let r = self.t[(rev & rmask) as usize];
                let (ini, sb) = ((r >> 8) & 0xF_FFFF, r & 0xFF);
                let mut i = (rev >> raiz) as usize;
                while i < (1usize << sb) {
                    self.t[ini as usize + i] = e;
                    i += 1 << (l - raiz);
                }
            }
        }
        Ok(())
    }

    #[inline(always)]
    fn decode(&self, br: &mut Bits) -> Result<u32, Stop> {
        br.refill();
        let mut e = self.t[(br.hold & ((1u64 << self.raiz) - 1)) as usize];
        if e >> 28 == K_SUB {
            let (ini, sb) = ((e >> 8) & 0xF_FFFF, e & 0xFF);
            e = self.t[ini as usize + ((br.hold >> self.raiz) & ((1u64 << sb) - 1)) as usize];
        }
        let len = (e >> 16) & 0xFF;
        if len > br.n {
            return Err(Stop::Para);
        }
        br.take(len);
        if e >> 24 == K_INVALID {
            return Err(Stop::Ruim);
        }
        Ok(e & 0xFFFF)
    }
}

fn fixas() -> &'static (Huff, Huff) {
    use std::sync::OnceLock;
    static F: OnceLock<(Huff, Huff)> = OnceLock::new();
    F.get_or_init(|| {
        let mut l = [0u8; 288];
        for (i, x) in l.iter_mut().enumerate() {
            *x = if i < 144 { 8 } else if i < 256 { 9 } else if i < 280 { 7 } else { 8 };
        }
        let mut a = Huff::empty(10);
        a.build(&l, false).unwrap();
        let mut b = Huff::empty(8);
        b.build(&[5u8; 32], false).unwrap();
        (a, b)
    })
}

pub fn adler32(d: &[u8]) -> u32 {
    let (mut a, mut b) = (1u32, 0u32);
    for pedaco in d.chunks(5552) {
        let mut it = pedaco.chunks_exact(16);
        for c in &mut it {
            let mut s1 = 0u32;
            let mut s2 = 0u32;
            for (i, &x) in c.iter().enumerate() {
                s1 += x as u32;
                s2 += (16 - i as u32) * x as u32;
            }
            b += 16 * a + s2;
            a += s1;
        }
        for &x in it.remainder() {
            a += x as u32;
            b += a;
        }
        a %= 65521;
        b %= 65521;
    }
    (b << 16) | a
}

struct Saida<'a> {
    v: &'a mut Vec<u8>,
    o: usize,
    cap: usize,
}

impl<'a> Saida<'a> {
    #[inline(always)]
    fn cheio(&self) -> bool {
        self.o >= self.cap
    }

    #[inline(always)]
    fn garante(&mut self, n: usize) {
        if self.o + n > self.v.len() {
            let novo = (self.v.len() * 2).max(self.o + n).max(4096).min(self.cap);
            self.v.resize(novo, 0);
        }
    }

    #[inline(always)]
    fn poe(&mut self, b: u8) {
        self.garante(1);
        self.v[self.o] = b;
        self.o += 1;
    }

    #[inline(always)]
    fn copia(&mut self, dd: usize, n: usize) {
        self.garante(n);
        let o = self.o;
        let ini = o - dd;
        if dd >= n {
            self.v.copy_within(ini..ini + n, o);
        } else if dd == 1 {
            let b = self.v[ini];
            self.v[o..o + n].fill(b);
        } else {
            let mut k = 0;
            while k < n {
                let c = dd.min(n - k);
                self.v.copy_within(ini + k..ini + k + c, o + k);
                k += c;
            }
        }
        self.o += n;
    }
}

pub fn caminho(input: &[u8], zlib: bool, cap: usize, out: &mut Vec<u8>, t: &mut Tabelas) -> Fim {
    out.clear();
    out.resize(cap.min(1 << 16), 0);
    let mut s = Saida { v: out, o: 0, cap };
    let r = corre(input, zlib, &mut s, t);
    let o = s.o;
    out.truncate(o);
    match r {
        Ok(()) => {
            if o >= cap {
                Fim::Over
            } else {
                Fim::Eof
            }
        }
        Err(Stop::Para) => {
            if o >= cap {
                Fim::Over
            } else {
                Fim::Fail
            }
        }
        Err(Stop::Ruim) => Fim::Fail,
    }
}

pub struct Tabelas {
    lit: Huff,
    dist: Huff,
    cl: Huff,
}

impl Tabelas {
    pub fn new() -> Self {
        Tabelas { lit: Huff::empty(10), dist: Huff::empty(8), cl: Huff::empty(7) }
    }
}

impl Default for Tabelas {
    fn default() -> Self {
        Self::new()
    }
}

fn corre(input: &[u8], zlib: bool, out: &mut Saida, t: &mut Tabelas) -> Result<(), Stop> {
    let mut br = Bits::new(input);
    if zlib {
        let h = br.bits(16)?;
        let (b0, b1) = (h & 0xFF, h >> 8);
        if ((b0 << 8) | b1) % 31 != 0 || b0 & 0x0F != 8 || (b0 >> 4) + 8 > 15 {
            return Err(Stop::Ruim);
        }
        if b1 & 0x20 != 0 {
            br.bits(16)?;
            br.bits(16)?;
            return Err(Stop::Ruim);
        }
    }
    let fixed = fixas();
    loop {
        let hdr = br.bits(3)?;
        let last = hdr & 1 != 0;
        match hdr >> 1 {
            0 => {
                br.to_bytes();
                br.need(32)?;
                let v = br.take(32);
                if v & 0xFFFF != (v >> 16) ^ 0xFFFF {
                    return Err(Stop::Ruim);
                }
                let len = (v & 0xFFFF) as usize;
                br.to_bytes();
                let tem = br.d.len() - br.pos;
                let room = out.cap - out.o;
                let n = len.min(tem).min(room);
                out.garante(n);
                out.v[out.o..out.o + n].copy_from_slice(&br.d[br.pos..br.pos + n]);
                out.o += n;
                br.pos += n;
                if n < len {
                    return Err(Stop::Para);
                }
            }
            1 => bloco(&mut br, &fixed.0, &fixed.1, out)?,
            2 => {
                let v = br.bits(14)?;
                let nlen = 257 + (v & 0x1F) as usize;
                let ndist = 1 + ((v >> 5) & 0x1F) as usize;
                let ncode = 4 + (v >> 10) as usize;
                if nlen > 286 || ndist > 30 {
                    return Err(Stop::Ruim);
                }
                let mut cl = [0u8; 19];
                for &o in ORDEM.iter().take(ncode) {
                    cl[o] = br.bits(3)? as u8;
                }
                t.cl.build(&cl, true)?;
                let mut lens = [0u8; 316];
                let total = nlen + ndist;
                let mut have = 0usize;
                while have < total {
                    let s = t.cl.decode(&mut br)?;
                    if s < 16 {
                        lens[have] = s as u8;
                        have += 1;
                        continue;
                    }
                    let (val, copy) = match s {
                        16 => {
                            let x = br.bits(2)?;
                            if have == 0 {
                                return Err(Stop::Ruim);
                            }
                            (lens[have - 1], 3 + x as usize)
                        }
                        17 => (0, 3 + br.bits(3)? as usize),
                        _ => (0, 11 + br.bits(7)? as usize),
                    };
                    if have + copy > total {
                        return Err(Stop::Ruim);
                    }
                    for x in lens[have..have + copy].iter_mut() {
                        *x = val;
                    }
                    have += copy;
                }
                if lens[256] == 0 {
                    return Err(Stop::Ruim);
                }
                t.lit.build(&lens[..nlen], false)?;
                t.dist.build(&lens[nlen..total], false)?;
                bloco(&mut br, &t.lit, &t.dist, out)?;
            }
            _ => return Err(Stop::Ruim),
        }
        if last {
            break;
        }
    }
    if zlib {
        let r = br.n & 7;
        br.take(r);
        br.need(32)?;
        let v = br.take(32).swap_bytes();
        if v != adler32(&out.v[..out.o]) {
            return Err(Stop::Ruim);
        }
    }
    Ok(())
}

const FOLGA: usize = 258 + 8;

#[inline(always)]
fn rapido(br: &mut Bits, lit: &Huff, dist: &Huff, out: &mut Saida) -> Option<Result<(), Stop>> {
    let (lt, lr) = (&lit.t[..], lit.raiz);
    let (dt, dr) = (&dist.t[..], dist.raiz);
    let lm = (1u64 << lr) - 1;
    let dm = (1u64 << dr) - 1;
    let dlen = br.d.len();
    let vlen = out.v.len();
    let p = out.v.as_mut_ptr();
    let mut o = out.o;
    let r = loop {
        if br.pos + 8 > dlen || o + FOLGA > vlen {
            break None;
        }
        br.refill();
        unsafe {
            let mut e = *lt.get_unchecked((br.hold & lm) as usize);
            if e >> 28 == K_SUB {
                e = *lt.get_unchecked(((e >> 8) & 0xF_FFFF) as usize
                                      + ((br.hold >> lr) & ((1u64 << (e & 0xFF)) - 1)) as usize);
            }
            br.take((e >> 16) & 0xFF);
            if e >> 24 == K_INVALID {
                break Some(Err(Stop::Ruim));
            }
            let mut s = e & 0xFFFF;
            if s < 256 {
                *p.add(o) = s as u8;
                o += 1;
                let mut e = *lt.get_unchecked((br.hold & lm) as usize);
                if e >> 28 == K_SUB {
                    e = *lt.get_unchecked(((e >> 8) & 0xF_FFFF) as usize
                                          + ((br.hold >> lr) & ((1u64 << (e & 0xFF)) - 1)) as usize);
                }
                if e >> 24 == K_INVALID || e & 0xFFFF >= 256 {
                    continue;
                }
                br.take((e >> 16) & 0xFF);
                *p.add(o) = e as u8;
                o += 1;
                continue;
            }
            if s == 256 {
                break Some(Ok(()));
            }
            s -= 257;
            if s >= 29 {
                break Some(Err(Stop::Ruim));
            }
            let len = *LBASE.get_unchecked(s as usize) as usize + br.take(*LEXT.get_unchecked(s as usize) as u32) as usize;
            br.refill();
            let mut e = *dt.get_unchecked((br.hold & dm) as usize);
            if e >> 28 == K_SUB {
                e = *dt.get_unchecked(((e >> 8) & 0xF_FFFF) as usize
                                      + ((br.hold >> dr) & ((1u64 << (e & 0xFF)) - 1)) as usize);
            }
            br.take((e >> 16) & 0xFF);
            if e >> 24 == K_INVALID {
                break Some(Err(Stop::Ruim));
            }
            let d = (e & 0xFFFF) as usize;
            if d >= 30 {
                break Some(Err(Stop::Ruim));
            }
            let dd = *DBASE.get_unchecked(d) as usize + br.take(*DEXT.get_unchecked(d) as u32) as usize;
            if dd > o {
                break Some(Err(Stop::Ruim));
            }
            let src = o - dd;
            if dd >= 8 {
                let mut k = 0;
                while k < len {
                    std::ptr::copy_nonoverlapping(p.add(src + k), p.add(o + k), 8);
                    k += 8;
                }
            } else if dd == 1 {
                std::ptr::write_bytes(p.add(o), *p.add(src), len);
            } else {
                for k in 0..len {
                    *p.add(o + k) = *p.add(src + k);
                }
            }
            o += len;
        }
    };
    out.o = o;
    r
}

#[inline(always)]
fn bloco(br: &mut Bits, lit: &Huff, dist: &Huff, out: &mut Saida) -> Result<(), Stop> {
    loop {
        if let Some(r) = rapido(br, lit, dist, out) {
            return r;
        }
        if out.o + 258 > out.v.len() && out.v.len() < out.cap {
            let n = 258.min(out.cap - out.o);
            out.garante(n);
            if out.o + 258 <= out.v.len() {
                continue;
            }
        }
        let s = lit.decode(br)?;
        if s < 256 {
            if out.cheio() {
                return Err(Stop::Para);
            }
            out.poe(s as u8);
            continue;
        }
        if s == 256 {
            return Ok(());
        }
        let i = (s - 257) as usize;
        if i >= 29 {
            return Err(Stop::Ruim);
        }
        let len = LBASE[i] as usize + br.bits(LEXT[i] as u32)? as usize;
        let d = dist.decode(br)? as usize;
        if d >= 30 {
            return Err(Stop::Ruim);
        }
        let dd = DBASE[d] as usize + br.bits(DEXT[d] as u32)? as usize;
        if out.cheio() {
            return Err(Stop::Para);
        }
        if dd > out.o {
            return Err(Stop::Ruim);
        }
        let n = len.min(out.cap - out.o);
        out.copia(dd, n);
        if n < len {
            return Err(Stop::Para);
        }
    }
}

pub fn inflate(body: &[u8], expected: usize, out: &mut Vec<u8>, t: &mut Tabelas) -> Result<(), bool> {
    let cap = expected + 1;
    match caminho(body, true, cap, out, t) {
        Fim::Over => return Err(true),
        Fim::Eof => return Ok(()),
        Fim::Fail => {}
    }
    let raw = if body.len() >= 2 { &body[2..] } else { &body[..0] };
    match caminho(raw, false, cap, out, t) {
        Fim::Over => Err(true),
        Fim::Eof => Ok(()),
        Fim::Fail => Err(false),
    }
}
