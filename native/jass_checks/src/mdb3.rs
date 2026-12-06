// The MDB3 models of the xmload packages back to MDX in Rust, the same bytes as xm_mdb3.py.
struct Refuse;
type R<T> = Result<T, Refuse>;

const VERSION_KEY: u32 = 0x3496_8729;
const Q16: f64 = 1.0 / 65535.0;

struct Reader<'a> {
    b: &'a [u8],
    p: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> R<&'a [u8]> {
        let e = self.p.checked_add(n).ok_or(Refuse)?;
        if e > self.b.len() {
            return Err(Refuse);
        }
        let v = &self.b[self.p..e];
        self.p = e;
        Ok(v)
    }
    fn u8(&mut self) -> R<u8> {
        Ok(self.take(1)?[0])
    }
    fn u16(&mut self) -> R<u16> {
        let t = self.take(2)?;
        Ok(u16::from_le_bytes([t[0], t[1]]))
    }
    fn u32(&mut self) -> R<u32> {
        let t = self.take(4)?;
        Ok(u32::from_le_bytes([t[0], t[1], t[2], t[3]]))
    }
    fn name(&mut self) -> R<&'a [u8]> {
        let n = self.u8()? as usize;
        self.take(n)
    }
}

fn f32_at(b: &[u8], i: usize) -> f32 {
    f32::from_le_bytes([b[4 * i], b[4 * i + 1], b[4 * i + 2], b[4 * i + 3]])
}

fn pack_f(out: &mut Vec<u8>, x: f64) -> R<()> {
    if x.is_nan() {
        return Err(Refuse);
    }
    let y = x as f32;
    if y.is_infinite() && !x.is_infinite() {
        return Err(Refuse);
    }
    out.extend_from_slice(&y.to_le_bytes());
    Ok(())
}

fn u32le(out: &mut Vec<u8>, v: usize) -> R<()> {
    let v = u32::try_from(v).map_err(|_| Refuse)?;
    out.extend_from_slice(&v.to_le_bytes());
    Ok(())
}

fn padded(out: &mut Vec<u8>, text: &[u8], n: usize) -> R<()> {
    if text.len() > n {
        return Err(Refuse);
    }
    out.extend_from_slice(text);
    out.resize(out.len() + n - text.len(), 0);
    Ok(())
}

fn unquant(out: &mut Vec<u8>, l: &[u8], low: &[f64], span: &[f64]) -> R<()> {
    for k in 0..low.len() {
        let u = u16::from_le_bytes([l[2 * k], l[2 * k + 1]]) as f64;
        pack_f(out, u * Q16 * span[k] + low[k])?;
    }
    Ok(())
}

fn track(r: &mut Reader, out: &mut Vec<u8>, fourcc: &[u8; 4], comps: usize, quantized: bool) -> R<()> {
    let n = r.u16()? as usize;
    if n == 0 {
        return Ok(());
    }
    let interp = r.u8()? as u32;
    let gseq = r.take(4)?;
    let tangents = interp > 1;
    out.extend_from_slice(fourcc);
    out.extend_from_slice(&(n as u32).to_le_bytes());
    out.extend_from_slice(&interp.to_le_bytes());
    out.extend_from_slice(gseq);
    let per = if tangents { 3 } else { 1 };
    if quantized && n >= 5 {
        let lb = r.take(4 * comps)?;
        let sb = r.take(4 * comps)?;
        let low: Vec<f64> = (0..comps).map(|i| f32_at(lb, i) as f64).collect();
        let span: Vec<f64> = (0..comps).map(|i| f32_at(sb, i) as f64).collect();
        for _ in 0..n {
            out.extend_from_slice(r.take(4)?);
            for _v in 0..per {
                let l = r.take(2 * comps)?;
                unquant(out, l, &low, &span)?;
            }
        }
    } else {
        out.extend_from_slice(r.take(n * (4 + 4 * comps * per))?);
    }
    Ok(())
}

type Table = fn(u8) -> Option<(&'static [u8; 4], usize, bool)>;

fn node_tracks(t: u8) -> Option<(&'static [u8; 4], usize, bool)> {
    match t {
        1 => Some((b"KGTR", 3, true)),
        2 => Some((b"KGRT", 4, true)),
        3 => Some((b"KGSC", 3, true)),
        _ => None,
    }
}

fn txan_tracks(t: u8) -> Option<(&'static [u8; 4], usize, bool)> {
    match t {
        1 => Some((b"KTAT", 3, true)),
        2 => Some((b"KTAR", 4, true)),
        3 => Some((b"KTAS", 3, true)),
        _ => None,
    }
}

fn geoa_tracks(t: u8) -> Option<(&'static [u8; 4], usize, bool)> {
    match t {
        1 => Some((b"KGAO", 1, false)),
        2 => Some((b"KGAC", 3, false)),
        _ => None,
    }
}

fn tracks_until(r: &mut Reader, end: usize, table: Table) -> R<Vec<u8>> {
    let mut body = Vec::new();
    while r.p < end {
        let t = r.u8()?;
        let (cc, comps, q) = table(t).ok_or(Refuse)?;
        track(r, &mut body, cc, comps, q)?;
    }
    if r.p != end {
        return Err(Refuse);
    }
    Ok(body)
}

struct NodeFields<'a> {
    name: &'a [u8],
    object_id: &'a [u8],
    parent: &'a [u8],
    flags: u32,
}

fn node<'a>(r: &mut Reader<'a>, bits: u32) -> R<(NodeFields<'a>, usize)> {
    let start = r.p;
    let inclusive = r.u32()? as usize;
    let end = start + inclusive;
    let name = r.name()?;
    if name.len() > 80 {
        return Err(Refuse);
    }
    let object_id = r.take(4)?;
    let parent = r.take(4)?;
    let flags = r.u8()? as u32 | bits;
    Ok((NodeFields { name, object_id, parent, flags }, end))
}

fn build_node(out: &mut Vec<u8>, f: &NodeFields, tracks: &[u8]) -> R<()> {
    u32le(out, 96 + tracks.len())?;
    padded(out, f.name, 80)?;
    out.extend_from_slice(f.object_id);
    out.extend_from_slice(f.parent);
    out.extend_from_slice(&f.flags.to_le_bytes());
    out.extend_from_slice(tracks);
    Ok(())
}

fn sec_modl(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    let (n, m) = ((length & 0xFF) as usize, ((length >> 16) & 0xFFFF) as usize);
    let name = r.take(n)?;
    let anim = r.take(m)?;
    padded(out, name, 80)?;
    padded(out, anim, 260)?;
    out.extend_from_slice(r.take(4 + 12 + 12 + 4)?);
    Ok(())
}

fn sec_seqs(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    for _ in 0..length {
        let name = r.name()?;
        let a = r.take(24)?;
        let b = r.take(4)?;
        if name.len() > 80 {
            return Err(Refuse);
        }
        padded(out, name, 80)?;
        out.extend_from_slice(a);
        out.extend_from_slice(b);
        out.extend_from_slice(r.take(24)?);
    }
    Ok(())
}

fn sec_glbs(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    if length % 3 != 0 {
        return Err(Refuse);
    }
    for _ in 0..length / 3 {
        out.extend_from_slice(r.take(3)?);
        out.push(0);
    }
    Ok(())
}

fn sec_texs(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    for _ in 0..(length & 0xFFFF) {
        let name = r.name()?;
        out.extend_from_slice(r.take(4)?);
        padded(out, name, 260)?;
        out.extend_from_slice(r.take(4)?);
    }
    Ok(())
}

fn sec_snds(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    for _ in 0..length {
        let name = r.name()?;
        padded(out, name, 260)?;
        out.extend_from_slice(r.take(12)?);
    }
    Ok(())
}

fn sec_evts(r: &mut Reader, length: u32, out: &mut Vec<u8>) -> R<()> {
    let sec_end = r.p + length as usize;
    while r.p < sec_end {
        let (f, end) = node(r, 0x400)?;
        let t = tracks_until(r, end, node_tracks)?;
        build_node(out, &f, &t)?;
        if r.p < sec_end && r.b.get(r.p..r.p + 4) == Some(b"KEVT") {
            r.take(4)?;
            let n = r.u32()? as usize;
            out.extend_from_slice(b"KEVT");
            out.extend_from_slice(&(n as u32).to_le_bytes());
            out.extend_from_slice(r.take(4 + 4 * n)?);
        }
    }
    if r.p != sec_end {
        return Err(Refuse);
    }
    Ok(())
}

fn one_bone(r: &mut Reader, out: &mut Vec<u8>) -> R<()> {
    let (f, end) = node(r, 0x100)?;
    let t = tracks_until(r, end, node_tracks)?;
    build_node(out, &f, &t)?;
    out.extend_from_slice(r.take(8)?);
    Ok(())
}

fn one_help(r: &mut Reader, out: &mut Vec<u8>) -> R<()> {
    let (f, end) = node(r, 0)?;
    let t = tracks_until(r, end, node_tracks)?;
    build_node(out, &f, &t)
}

fn one_geoa(r: &mut Reader, out: &mut Vec<u8>) -> R<()> {
    let start = r.p;
    let inclusive = r.u32()? as usize;
    let head = r.take(24)?;
    let t = tracks_until(r, start + inclusive, geoa_tracks)?;
    u32le(out, 28 + t.len())?;
    out.extend_from_slice(head);
    out.extend_from_slice(&t);
    Ok(())
}

fn one_txan(r: &mut Reader, out: &mut Vec<u8>) -> R<()> {
    let start = r.p;
    let inclusive = r.u32()? as usize;
    let t = tracks_until(r, start + inclusive, txan_tracks)?;
    u32le(out, 4 + t.len())?;
    out.extend_from_slice(&t);
    Ok(())
}

fn id(r: &mut Reader, expected: u8) -> R<()> {
    if r.u8()? != expected {
        return Err(Refuse);
    }
    Ok(())
}

fn octahedron(out: &mut Vec<u8>, u: u32) -> R<()> {
    let y0 = (u & 0xFFFF) as f64 / 65535.0 * 2.0 - 1.0;
    let x0 = (u >> 16) as f64 / 65535.0 * 2.0 - 1.0;
    let (ax, ay) = (x0.abs(), y0.abs());
    let z = 1.0 - ax - ay;
    let (mut x, mut y) = (x0, y0);
    if z < 0.0 {
        x = (1.0 - ay) * (if x0 >= 0.0 { 1.0 } else { -1.0 });
        y = (1.0 - ax) * (if y0 >= 0.0 { 1.0 } else { -1.0 });
    }
    let mut d = (x * x + y * y + z * z).sqrt();
    if d == 0.0 {
        d = 1.0;
    }
    pack_f(out, x / d)?;
    pack_f(out, y / d)?;
    pack_f(out, z / d)
}

fn list16(r: &mut Reader, out: &mut Vec<u8>, number: u8, fourcc: &[u8; 4]) -> R<()> {
    id(r, number)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(fourcc);
    out.extend_from_slice(&(n as u32).to_le_bytes());
    let b = r.take(2 * n)?;
    for k in 0..n {
        out.extend_from_slice(&(u16::from_le_bytes([b[2 * k], b[2 * k + 1]]) as u32).to_le_bytes());
    }
    Ok(())
}

fn one_geos(r: &mut Reader, res: &mut Vec<u8>) -> R<()> {
    let start = r.p;
    let inclusive = r.u32()? as usize;
    let end = start + inclusive;
    let mut out: Vec<u8> = Vec::new();
    id(r, 1)?;
    let n = r.u16()? as usize;
    let lb = r.take(12)?;
    let sb = r.take(12)?;
    let low: Vec<f64> = (0..3).map(|i| f32_at(lb, i) as f64).collect();
    let span: Vec<f64> = (0..3).map(|i| f32_at(sb, i) as f64).collect();
    out.extend_from_slice(b"VRTX");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    for _ in 0..n {
        let l = r.take(6)?;
        unquant(&mut out, l, &low, &span)?;
    }
    id(r, 2)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(b"NRMS");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    let b = r.take(4 * n)?;
    for k in 0..n {
        octahedron(&mut out, u32::from_le_bytes([b[4 * k], b[4 * k + 1], b[4 * k + 2], b[4 * k + 3]]))?;
    }
    id(r, 3)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(b"PTYP");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    for _ in 0..n {
        out.extend_from_slice(&4u32.to_le_bytes());
    }
    id(r, 4)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(b"PCNT");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    out.extend_from_slice(r.take(4 * n)?);
    id(r, 5)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(b"PVTX");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    out.extend_from_slice(r.take(2 * n)?);
    id(r, 6)?;
    let n = r.u16()? as usize;
    out.extend_from_slice(b"GNDX");
    out.extend_from_slice(&(n as u32).to_le_bytes());
    out.extend_from_slice(r.take(n)?);
    list16(r, &mut out, 7, b"MTGC")?;
    list16(r, &mut out, 8, b"MATS")?;
    out.extend_from_slice(r.take(4 + 4 + 4 + 4 + 12 + 12)?);
    let extents = r.u32()? as usize;
    out.extend_from_slice(&(extents as u32).to_le_bytes());
    out.extend_from_slice(r.take(extents.checked_mul(28).ok_or(Refuse)?)?);
    while r.p < end {
        if r.u8()? != 9 {
            return Err(Refuse);
        }
        let sets = r.u16()? as usize;
        out.extend_from_slice(b"UVAS");
        out.extend_from_slice(&(sets as u32).to_le_bytes());
        for _ in 0..sets {
            if r.u8()? != 10 {
                return Err(Refuse);
            }
            let n = r.u16()? as usize;
            out.extend_from_slice(b"UVBS");
            out.extend_from_slice(&(n as u32).to_le_bytes());
            let b = r.take(4 * n)?;
            for k in 0..n {
                let u = u16::from_le_bytes([b[4 * k], b[4 * k + 1]]) as f64;
                let v = u16::from_le_bytes([b[4 * k + 2], b[4 * k + 3]]) as f64;
                pack_f(&mut out, u * Q16 * 4.0 - 2.0)?;
                pack_f(&mut out, v * Q16 * 4.0 - 2.0)?;
            }
        }
    }
    if r.p != end {
        return Err(Refuse);
    }
    u32le(res, 4 + out.len())?;
    res.extend_from_slice(&out);
    Ok(())
}

fn items_until(r: &mut Reader, length: u32, out: &mut Vec<u8>, f: fn(&mut Reader, &mut Vec<u8>) -> R<()>) -> R<()> {
    let end = r.p + length as usize;
    while r.p < end {
        f(r, out)?;
    }
    if r.p != end {
        return Err(Refuse);
    }
    Ok(())
}

fn fourcc(t: u8) -> Option<&'static [u8; 4]> {
    Some(match t {
        1 => b"ATCH",
        2 => b"BONE",
        3 => b"CAMS",
        4 => b"CLID",
        5 => b"EVTS",
        6 => b"GEOA",
        7 => b"GEOS",
        8 => b"GLBS",
        9 => b"HELP",
        0x0A => b"LITE",
        0x0B => b"MODL",
        0x0C => b"MTLS",
        0x0D => b"PIVT",
        0x0E => b"PRE2",
        0x0F => b"PREM",
        0x10 => b"RIBB",
        0x11 => b"SEQS",
        0x12 => b"SNDS",
        0x14 => b"TEXS",
        0x15 => b"TXAN",
        0x16 => b"VERS",
        _ => return None,
    })
}

fn convert(b: &[u8]) -> R<Vec<u8>> {
    if b.get(..4) != Some(b"MDB3") {
        return Err(Refuse);
    }
    let mut r = Reader { b, p: 4 };
    let mut out: Vec<u8> = Vec::with_capacity(b.len() * 2);
    out.extend_from_slice(b"MDLX");
    while r.p < b.len() {
        let t = r.u8()?;
        if t == 0x16 {
            let version = r.u32()? ^ VERSION_KEY;
            out.extend_from_slice(b"VERS");
            out.extend_from_slice(&4u32.to_le_bytes());
            out.extend_from_slice(&version.to_le_bytes());
            continue;
        }
        let cc = fourcc(t).ok_or(Refuse)?;
        let length = r.u32()?;
        let mut body: Vec<u8> = Vec::new();
        match cc {
            b"MODL" => sec_modl(&mut r, length, &mut body)?,
            b"SEQS" => sec_seqs(&mut r, length, &mut body)?,
            b"GLBS" => sec_glbs(&mut r, length, &mut body)?,
            b"TEXS" => sec_texs(&mut r, length, &mut body)?,
            b"SNDS" => sec_snds(&mut r, length, &mut body)?,
            b"EVTS" => sec_evts(&mut r, length, &mut body)?,
            b"BONE" => items_until(&mut r, length, &mut body, one_bone)?,
            b"HELP" => items_until(&mut r, length, &mut body, one_help)?,
            b"GEOA" => items_until(&mut r, length, &mut body, one_geoa)?,
            b"TXAN" => items_until(&mut r, length, &mut body, one_txan)?,
            b"GEOS" => items_until(&mut r, length, &mut body, one_geos)?,
            _ => body.extend_from_slice(r.take(length as usize)?),
        }
        out.extend_from_slice(cc);
        u32le(&mut out, body.len())?;
        out.extend_from_slice(&body);
    }
    Ok(out)
}

#[no_mangle]
pub extern "C" fn mdb3_convert(data: *const u8, len: usize, out: *mut *mut u8, out_len: *mut usize) -> i32 {
    if data.is_null() || out.is_null() || out_len.is_null() {
        return 1;
    }
    let r = std::panic::catch_unwind(|| convert(unsafe { std::slice::from_raw_parts(data, len) }));
    match r {
        Ok(Ok(v)) => {
            let mut b = v.into_boxed_slice();
            unsafe {
                *out_len = b.len();
                *out = b.as_mut_ptr();
            }
            std::mem::forget(b);
            0
        }
        _ => 1,
    }
}
