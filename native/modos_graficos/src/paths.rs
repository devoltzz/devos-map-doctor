// The path norm, forms and model-path rules of modos_graficos in Rust, the same as the Python.
pub const B: u8 = b'\\';
pub const IMAGE: &[&[u8]] = &[b".dds", b".blp", b".tga", b".tif", b".png"];
pub const MODEL: &[&[u8]] = &[b".mdx", b".mdl"];
pub const SOUND: &[&[u8]] = &[b".flac", b".ogg", b".wav", b".mp3"];

pub fn is_art_ext(e: &[u8]) -> bool {
    IMAGE.iter().any(|x| *x == e) || MODEL.iter().any(|x| *x == e) || SOUND.iter().any(|x| *x == e) || e == b".pkb"
}

pub fn is_model_ext(e: &[u8]) -> bool {
    MODEL.iter().any(|x| *x == e)
}

pub fn norm(raw: &[u8]) -> Vec<u8> {
    let mut a = 0;
    let mut b = raw.len();
    while a < b && is_space(raw[a]) {
        a += 1;
    }
    while b > a && is_space(raw[b - 1]) {
        b -= 1;
    }
    while a < b && raw[a] == b'"' {
        a += 1;
    }
    while b > a && raw[b - 1] == b'"' {
        b -= 1;
    }
    let mut out = Vec::with_capacity(b - a + 4);
    let mut prev_bs = false;
    let mut leading = true;
    for &c in &raw[a..b] {
        let c = if c == b'/' { B } else { c };
        if c == B {
            if prev_bs {
                continue;
            }
            prev_bs = true;
            if leading {
                continue;
            }
        } else {
            prev_bs = false;
            leading = false;
        }
        out.push(if c >= b'A' && c <= b'Z' { c + 32 } else { c });
    }
    out
}

fn is_space(c: u8) -> bool {
    matches!(c, b'\t' | b'\n' | 0x0b | 0x0c | b'\r' | 0x1c | 0x1d | 0x1e | 0x1f | b' ')
}

fn rfind(p: &[u8], c: u8) -> isize {
    match p.iter().rposition(|&x| x == c) {
        Some(i) => i as isize,
        None => -1,
    }
}

pub fn split_ext<'a>(p: &'a [u8], windows: bool) -> (&'a [u8], &'a [u8]) {
    let mut sep_index = rfind(p, if windows { b'\\' } else { b'/' });
    if windows {
        let alt = rfind(p, b'/');
        if alt > sep_index {
            sep_index = alt;
        }
    }
    let dot = rfind(p, b'.');
    if dot > sep_index {
        let mut fi = sep_index + 1;
        while fi < dot {
            if p[fi as usize] != b'.' {
                return (&p[..dot as usize], &p[dot as usize..]);
            }
            fi += 1;
        }
    }
    (p, b"")
}

pub fn forms(raw: &[u8], windows: bool) -> Vec<Vec<u8>> {
    let p = norm(raw);
    let (stem, ext) = split_ext(&p, windows);
    let list = if IMAGE.iter().any(|x| *x == ext) {
        Some(IMAGE)
    } else if MODEL.iter().any(|x| *x == ext) {
        Some(MODEL)
    } else if SOUND.iter().any(|x| *x == ext) {
        Some(SOUND)
    } else {
        None
    };
    match list {
        Some(exts) => exts.iter().map(|e| {
            let mut v = Vec::with_capacity(stem.len() + e.len());
            v.extend_from_slice(stem);
            v.extend_from_slice(e);
            v
        }).collect(),
        None => vec![p],
    }
}

pub const FALLBACK_FIELDS: &[&[u8]] = &[
    b"umdl", b"ua1m", b"ua2m", b"uspa", b"utaa", b"umd1", b"umd2", b"ifil", b"bfil", b"dfil", b"acat",
    b"atat", b"asat", b"aeat", b"aaea", b"amat", b"ftat", b"fsat", b"feat", b"fmat",
];

pub fn model_paths(field: &[u8], value: &[u8], nvar: Option<i64>, windows: bool) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    for part in value.split(|&c| c == b',') {
        let mut p = norm(part);
        if p.is_empty() || p == b"." || p == b".mdl" || p == b".mdx" || p == b"_" || p == b"none" {
            continue;
        }
        let (_, ext) = split_ext(&p, windows);
        let mut ext_ok = is_art_ext(ext);
        if !ext_ok {
            if !FALLBACK_FIELDS.iter().any(|x| *x == field) || !ext.is_empty() {
                continue;
            }
            p.extend_from_slice(b".mdx");
            ext_ok = true;
        }
        if !ext_ok {
            continue;
        }
        let (_, ext2) = split_ext(&p, windows);
        let variation = field == b"dfil" || field == b"bfil";
        if variation && is_model_ext(ext2) {
            let (stem, _) = split_ext(&p, windows);
            let mut base = stem.to_vec();
            base.extend_from_slice(b".mdx");
            out.push(base);
            let n = match nvar {
                Some(v) if v != 0 => v,
                _ => 1,
            };
            let n = if n < 1 { 1 } else { n };
            for i in 0..n {
                let mut v = stem.to_vec();
                v.extend_from_slice(i.to_string().as_bytes());
                v.extend_from_slice(b".mdx");
                out.push(v);
            }
        } else {
            out.push(p);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn norm_forms() {
        assert_eq!(norm(b"Units/X/Y.MDL"), b"units\\x\\y.mdl");
        assert!(norm(b"  \"A//B\\\\C\"  ") == b"a\\b\\c");
        assert_eq!(forms(b"Units/X/Y.MDL", false), vec![b"units\\x\\y.mdx".to_vec(), b"units\\x\\y.mdl".to_vec()]);
        assert_eq!(forms(b"a\\b_diffuse.TIF", false)[0], b"a\\b_diffuse.dds".to_vec());
        assert_eq!(forms(b"a.mdx", false), vec![b"a.mdx".to_vec(), b"a.mdl".to_vec()]);
        assert_eq!(split_ext(b"a.b\\c", false), (&b"a"[..], &b".b\\c"[..]));
        assert_eq!(split_ext(b"a.b\\c", true), (&b"a.b\\c"[..], &b""[..]));
        assert_eq!(split_ext(b"a.b\\c.mdx", false), (&b"a.b\\c"[..], &b".mdx"[..]));
    }

    #[test]
    fn model_paths_rules() {
        let got = model_paths(b"ifil", b" Unit\\A , .mdl, none, X.TIF", None, false);
        assert_eq!(got, vec![b"unit\\a.mdx".to_vec(), b"x.tif".to_vec()]);
        let got = model_paths(b"dfil", b"RuneArt.mdl", Some(3), false);
        assert_eq!(got, vec![b"runeart.mdx".to_vec(), b"runeart0.mdx".to_vec(), b"runeart1.mdx".to_vec(),
                             b"runeart2.mdx".to_vec()]);
        let got = model_paths(b"unam", b"fan_of_knives.blp", None, false);
        assert_eq!(got, vec![b"fan_of_knives.blp".to_vec()]);
        assert!(model_paths(b"unam", b"foo.bar", None, false).is_empty());
    }
}
