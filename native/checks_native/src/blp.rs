// The BLP byte checks and JPEG SOF walk of blp_check in Rust, the same issues as the Python.
pub const HEADER: usize = 156;
pub const PALETTE: usize = 1024;
pub const MIP_LEVELS: usize = 16;

pub enum BlpResult {
    Fallback,
    Issues(Vec<Issue>, i64),
}

pub enum DVal {
    Int(u64),
    List(Vec<usize>),
}

pub struct Issue {
    code: &'static str,
    level: &'static str,
    text: String,
    data: Vec<(&'static str, DVal)>,
}

impl Issue {
    fn new(code: &'static str, level: &'static str, text: String, data: Vec<(&'static str, DVal)>) -> Issue {
        Issue { code, level, text, data }
    }
    pub fn to_json(&self) -> String {
        let mut s = String::from("{");
        let mut first = true;
        for (k, v) in &self.data {
            if !first {
                s.push(',');
            }
            first = false;
            jstr(&mut s, k);
            s.push(':');
            match v {
                DVal::Int(n) => s.push_str(&n.to_string()),
                DVal::List(xs) => {
                    s.push('[');
                    for (i, x) in xs.iter().enumerate() {
                        if i > 0 {
                            s.push(',');
                        }
                        s.push_str(&x.to_string());
                    }
                    s.push(']');
                }
            }
        }
        for (k, v) in [("code", self.code), ("level", self.level)] {
            if !first {
                s.push(',');
            }
            first = false;
            jstr(&mut s, k);
            s.push(':');
            jstr(&mut s, v);
        }
        if !first {
            s.push(',');
        }
        jstr(&mut s, "text");
        s.push(':');
        jstr(&mut s, &self.text);
        s.push('}');
        s
    }
}

fn jstr(out: &mut String, v: &str) {
    out.push('"');
    for c in v.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}

fn u32at(b: &[u8], p: usize) -> u32 {
    u32::from_le_bytes([b[p], b[p + 1], b[p + 2], b[p + 3]])
}

fn levels(w: u32, h: u32) -> usize {
    let mut w = w;
    let mut h = h;
    let mut n = 1usize;
    while w > 1 || h > 1 {
        w = (w >> 1).max(1);
        h = (h >> 1).max(1);
        n += 1;
    }
    n
}

pub fn sof_size(b: &[u8], top: Option<u64>) -> Option<(u32, u32)> {
    let n = b.len();
    if n < 4 || b[0] != 0xFF || b[1] != 0xD8 || b[2] != 0xFF {
        return None;
    }
    let mut pos = 3usize;
    let mut cur: u8 = 0xFF;
    let mut size: Option<(u32, u32)> = None;
    loop {
        if cur != 0xFF {
            if pos >= n {
                return None;
            }
            cur = b[pos];
            pos += 1;
            continue;
        }
        if pos >= n {
            return None;
        }
        let marker = 0xFF00u16 | b[pos] as u16;
        pos += 1;
        if is_no_segment(marker) {
        } else if is_sof(marker) || is_skip_segment(marker) || marker == 0xFFDA || marker == 0xFFDB {
            if is_pil_looks(marker) || pos + 2 > n {
                return None;
            }
            let raw_ln = ((b[pos] as i32) << 8) | b[pos + 1] as i32;
            let ln = raw_ln - 2;
            pos += 2;
            if ln < 0 || pos + ln as usize > n {
                return None;
            }
            let seg = &b[pos..pos + ln as usize];
            pos += ln as usize;
            if is_sof(marker) {
                if ln < 6 || (ln - 6) % 3 != 0 || seg[0] != 8 || ![1u8, 3, 4].contains(&seg[5]) {
                    return None;
                }
                let w = ((seg[3] as u32) << 8) | seg[4] as u32;
                let h = ((seg[1] as u32) << 8) | seg[2] as u32;
                size = Some((w, h));
            } else if marker == 0xFFDB {
                let mut k = 0usize;
                let lnu = ln as usize;
                while k < lnu {
                    let q = 1 + if seg[k] < 16 { 64 } else { 128 };
                    if lnu - k < q {
                        return None;
                    }
                    k += q;
                }
            } else if (marker == 0xFFE0 || marker == 0xFFEE)
                && (seg.starts_with(b"JFIF") || seg.starts_with(b"Adobe"))
                && ln < 7
            {
                return None;
            } else if marker == 0xFFDA {
                break;
            }
        } else if marker == 0xFFFF {
            cur = 0xFF;
            continue;
        } else if marker == 0xFF00 {
        } else {
            return None;
        }
        if pos >= n {
            return None;
        }
        cur = b[pos];
        pos += 1;
    }
    let (w, h) = size?;
    if w == 0 || h == 0 {
        return None;
    }
    if let Some(t) = top {
        if (w as u64) * (h as u64) > t {
            return None;
        }
    }
    Some((w, h))
}

fn is_no_segment(m: u16) -> bool {
    matches!(m, 0xFFC8 | 0xFFD8 | 0xFFD9 | 0xFFD0..=0xFFD7 | 0xFFF0..=0xFFFD)
}
fn is_sof(m: u16) -> bool {
    matches!(m, 0xFFC0 | 0xFFC1 | 0xFFC2 | 0xFFC3 | 0xFFC5 | 0xFFC6 | 0xFFC7 | 0xFFC9 | 0xFFCA | 0xFFCB
                | 0xFFCD | 0xFFCE | 0xFFCF | 0xFFDE)
}
fn is_skip_segment(m: u16) -> bool {
    matches!(m, 0xFFC4 | 0xFFCC | 0xFFDC | 0xFFDD | 0xFFDF | 0xFFFE | 0xFFE0..=0xFFEF)
}
fn is_pil_looks(m: u16) -> bool {
    matches!(m, 0xFFE1 | 0xFFE2 | 0xFFED)
}

fn py_slice(data: &[u8], start: usize, len: usize) -> &[u8] {
    let n = data.len();
    let a = start.min(n);
    let end = start.saturating_add(len).min(n);
    if end <= a {
        &[]
    } else {
        &data[a..end]
    }
}

fn jpeg_size(data: &[u8], jh: usize, off: u32, sz: u32, top: Option<u64>) -> Option<(u32, u32)> {
    let h0 = HEADER + 4;
    let mut jpg = Vec::with_capacity(jh + sz as usize);
    jpg.extend_from_slice(py_slice(data, h0, jh));
    jpg.extend_from_slice(py_slice(data, off as usize, sz as usize));
    sof_size(&jpg, top)
}

struct Info {
    version: u32,
    content: u32,
    alpha_bits: u32,
    width: u32,
    height: u32,
    has_mips: bool,
    offsets: [u32; MIP_LEVELS],
    sizes: [u32; MIP_LEVELS],
    jh: u32,
}

fn inspect(data: &[u8]) -> Option<Info> {
    if data.len() < HEADER + 4 {
        return None;
    }
    let magic = &data[..4];
    if magic == b"BLP2" {
        let content = u32at(data, 4);
        let alpha_bits = data[9] as u32;
        let has_mips = data[11] != 0;
        let mut offsets = [0u32; MIP_LEVELS];
        let mut sizes = [0u32; MIP_LEVELS];
        for i in 0..MIP_LEVELS {
            offsets[i] = u32at(data, 20 + i * 4);
            sizes[i] = u32at(data, 84 + i * 4);
        }
        return Some(Info {
            version: 2,
            content,
            alpha_bits,
            width: u32at(data, 12),
            height: u32at(data, 16),
            has_mips,
            offsets,
            sizes,
            jh: 0,
        });
    }
    if magic != b"BLP1" && magic != b"BLP0" {
        return None;
    }
    let version = (magic[3] - b'0') as u32;
    let content = u32at(data, 4);
    let alpha_bits = u32at(data, 8);
    let width = u32at(data, 12);
    let height = u32at(data, 16);
    let has_mips = u32at(data, 24) != 0;
    let mut offsets = [0u32; MIP_LEVELS];
    let mut sizes = [0u32; MIP_LEVELS];
    for i in 0..MIP_LEVELS {
        offsets[i] = u32at(data, 28 + i * 4);
        sizes[i] = u32at(data, 92 + i * 4);
    }
    let jh = if content == 0 { u32at(data, HEADER) } else { 0 };
    Some(Info { version, content, alpha_bits, width, height, has_mips, offsets, sizes, jh })
}

pub fn check(data: &[u8], game: Option<(u32, u32, u32)>, max_pixels: Option<u64>) -> BlpResult {
    if data.len() >= 4 && &data[..4] == b"BLX1" {
        return BlpResult::Issues(Vec::new(), -1);
    }
    let info = match inspect(data) {
        Some(i) => i,
        None => return BlpResult::Fallback,
    };
    let mut out: Vec<Issue> = Vec::new();
    let n = data.len();
    let w = info.width;
    let h = info.height;
    let content = info.content;
    let alpha_bits = info.alpha_bits;
    let jh = info.jh as usize;
    if info.version == 2 {
        for i in 0..MIP_LEVELS {
            let off = info.offsets[i] as u64;
            let sz = info.sizes[i] as u64;
            if sz != 0 && off + sz > n as u64 {
                out.push(Issue::new("blp_mip_past_eof", "warning",
                    format!("Mip level {} runs past the end of the file.", i),
                    vec![("mip", DVal::Int(i as u64))]));
                break;
            }
        }
        return BlpResult::Issues(out, -1);
    }
    if content != 0 && content != 1 {
        out.push(Issue::new("blp_alpha_bits", "warning",
            format!("Unknown content type {}: the game reads it as a JPEG.", content), vec![]));
    }
    if content == 0 && alpha_bits != 0 && alpha_bits != 8 {
        out.push(Issue::new("blp_alpha_bits", "info",
            format!("A JPEG texture with {} alpha bits (it can only have 0 or 8; the specification says to read it as 0, not measured in the game).", alpha_bits),
            vec![("alpha_bits", DVal::Int(alpha_bits as u64))]));
    } else if content == 1 && !matches!(alpha_bits, 0 | 1 | 4 | 8) {
        out.push(Issue::new("blp_alpha_bits", "warning",
            format!("A paletted texture with {} alpha bits (0, 1, 4 or 8 only).", alpha_bits),
            vec![("alpha_bits", DVal::Int(alpha_bits as u64))]));
    }
    let past = if content == 0 { HEADER + 4 + jh > n } else { HEADER + 4 + PALETTE > n };
    if past {
        out.push(Issue::new("blp_header_past_eof", "warning",
            format!("The {} runs past the end of the file: the game reads outside its buffer (Dr Super Good's BLP specification; not measured here).",
                if content == 0 { "JPEG header" } else { "palette" }), vec![]));
    }
    if content == 0 && jh > 624 {
        out.push(Issue::new("blp_jpeg_header_big", "warning",
            format!("The JPEG header is {} bytes; above 624 the game 1.27b is \"prone to image corruption and crashes\" (Dr Super Good's BLP specification; not measured here).", jh),
            vec![("size", DVal::Int(jh as u64))]));
    }
    let expect = if info.has_mips { levels(w, h).min(MIP_LEVELS) } else { 1 };
    let mut present: Vec<usize> = Vec::new();
    for i in 0..MIP_LEVELS {
        if info.sizes[i] != 0 {
            present.push(i);
        }
    }
    let mut beyond: Vec<usize> = Vec::new();
    for &i in &present {
        if info.offsets[i] as u64 + info.sizes[i] as u64 > n as u64 {
            beyond.push(i);
        }
    }
    let mut stray: Vec<usize> = Vec::new();
    for i in 0..MIP_LEVELS {
        if info.sizes[i] == 0 && info.offsets[i] as u64 > n as u64 {
            stray.push(i);
        }
    }
    if !beyond.is_empty() || !stray.is_empty() {
        let mut all = beyond.clone();
        all.extend_from_slice(&stray);
        all.sort_unstable();
        let first = all[0];
        let what = if beyond.contains(&first) { "starts or ends" } else { "is empty but its offset points" };
        out.push(Issue::new("blp_mip_past_eof", "warning",
            format!("Mip level {} {} past the end of the file: the game reads outside its buffer (Dr Super Good's BLP specification; not measured here).", first, what),
            vec![("mips", DVal::List(all))]));
    }
    let mut missing: Vec<usize> = Vec::new();
    for i in 0..expect {
        if info.sizes[i] == 0 {
            missing.push(i);
        }
    }
    if info.has_mips && !missing.is_empty() {
        out.push(Issue::new("blp_mip_chain", "warning",
            format!("The texture has mipmaps but {} of its {} levels are empty (first: {}): the game draws a missing level as transparent black (Dr Super Good's BLP specification).",
                missing.len(), expect, missing[0]),
            vec![("missing", DVal::List(missing.clone())), ("expected", DVal::Int(expect as u64))]));
    } else if !info.has_mips && present.len() > 1 {
        out.push(Issue::new("blp_mip_chain", "info",
            format!("The texture says it has no mipmaps but stores {} levels.", present.len()),
            vec![("levels", DVal::Int(present.len() as u64))]));
    }
    if info.sizes[0] == 0 {
        if !info.has_mips || missing.is_empty() {
            out.push(Issue::new("blp_mip_chain", "warning", "The full size level (0) is empty.".to_string(), vec![]));
        }
    }
    let mut seen_off: Vec<u32> = Vec::new();
    let mut fake: Vec<usize> = Vec::new();
    for &i in &present {
        let off = info.offsets[i];
        if seen_off.contains(&off) {
            fake.push(i);
        }
        seen_off.push(off);
    }
    if !fake.is_empty() {
        out.push(Issue::new("blp_mip_fake", "info",
            format!("{} mip levels share the data of another one (a \"fake\" mipmap: not valid by the specification, but the game's own icons do it; mdx-m3-viewer's BLP sanity test).", fake.len()),
            vec![("mips", DVal::List(fake.clone()))]));
    }
    let mut wrong: Vec<(usize, String)> = Vec::new();
    let mut short: Vec<(usize, String)> = Vec::new();
    for &i in &present {
        if beyond.contains(&i) || fake.contains(&i) || i >= expect {
            continue;
        }
        let lw = (w >> i).max(1);
        let lh = (h >> i).max(1);
        if content == 0 {
            let dims = match jpeg_size(data, jh, info.offsets[i], info.sizes[i], max_pixels) {
                Some(d) => d,
                None => return BlpResult::Fallback,
            };
            if dims != (lw, lh) {
                wrong.push((i, format!("the JPEG of level {} is {}x{}, the level is {}x{}", i, dims.0, dims.1, lw, lh)));
            }
        } else {
            let px = (lw as u128) * (lh as u128);
            let need = px + (px * (alpha_bits as u128) + 7) / 8;
            let sz = info.sizes[i] as u128;
            if sz < need {
                short.push((i, format!("level {} declares {} bytes, its {}x{} pixels need {}", i, sz, lw, lh, need)));
            } else if sz > need {
                wrong.push((i, format!("level {} declares {} bytes, its {}x{} pixels need {}", i, sz, lw, lh, need)));
            }
        }
    }
    if content == 0 {
        for &i in &present {
            if i >= expect && !beyond.contains(&i) && !fake.contains(&i) {
                return BlpResult::Fallback;
            }
        }
    }
    if !short.is_empty() {
        let mips: Vec<usize> = short.iter().map(|(i, _)| *i).collect();
        out.push(Issue::new("blp_mip_size", "warning",
            format!("{} mip levels cannot be read as they are ({}): the game reads the bytes the level needs, whatever it declares, so it can read outside the level (Dr Super Good's BLP specification; not measured here).",
                short.len(), short[0].1),
            vec![("mips", DVal::List(mips))]));
    }
    if !wrong.is_empty() {
        let mips: Vec<usize> = wrong.iter().map(|(i, _)| *i).collect();
        out.push(Issue::new("blp_mip_size", "info",
            format!("{} mip levels are not the size they claim ({}): the game crops or pads a JPEG level (older Mac builds stop with a fatal error); common in textures made by other tools.",
                wrong.len(), wrong[0].1),
            vec![("mips", DVal::List(mips))]));
    }
    let big = w > 512 || h > 512;
    if big {
        if let Some(g) = game {
            if g < (1, 27, 2) {
                out.push(Issue::new("blp_too_big", "warning",
                    format!("The texture is {}x{}: before patch 1.27b the game does not support a side above 512 pixels (Dr Super Good's BLP specification).", w, h),
                    vec![("width", DVal::Int(w as u64)), ("height", DVal::Int(h as u64))]));
            } else if g < (1, 29, 0) {
                out.push(Issue::new("blp_mip_over_512", "info",
                    format!("The texture is {}x{}: before patch 1.29 the largest level the game uses is 512 pixels, the rest is dead weight.", w, h),
                    vec![("width", DVal::Int(w as u64)), ("height", DVal::Int(h as u64))]));
            }
        }
    }
    let mut alpha_last: i64 = -1;
    if content == 0 && alpha_bits == 0 && !present.is_empty() && beyond.is_empty() {
        let mut last = 0usize;
        for &i in &present {
            if i < expect || i == 0 {
                last = i;
            }
        }
        alpha_last = last as i64;
    }
    BlpResult::Issues(out, alpha_last)
}
