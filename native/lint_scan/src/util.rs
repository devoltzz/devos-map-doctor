// The byte and text helpers of the lint scan kernels in Rust.
pub fn put_u8(out: &mut Vec<u8>, v: u8) {
    out.push(v);
}

pub fn put_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_le_bytes());
}

pub fn put_i64(out: &mut Vec<u8>, v: i64) {
    out.extend_from_slice(&v.to_le_bytes());
}

pub fn put_blob(out: &mut Vec<u8>, b: &[u8]) {
    put_u32(out, b.len() as u32);
    out.extend_from_slice(b);
}

pub fn put_opt_blob(out: &mut Vec<u8>, b: Option<&[u8]>) {
    match b {
        Some(x) => {
            out.push(1);
            put_blob(out, x);
        }
        None => out.push(0),
    }
}

pub fn put_opt_i64(out: &mut Vec<u8>, v: Option<i64>) {
    match v {
        Some(x) => {
            out.push(1);
            put_i64(out, x);
        }
        None => out.push(0),
    }
}

pub fn ascii_lower(b: &[u8]) -> Result<Vec<u8>, ()> {
    if b.iter().any(|&c| c >= 128) {
        return Err(());
    }
    Ok(b.iter().map(|&c| c.to_ascii_lowercase()).collect())
}

pub fn ascii_upper(b: &[u8]) -> Result<Vec<u8>, ()> {
    if b.iter().any(|&c| c >= 128) {
        return Err(());
    }
    Ok(b.iter().map(|&c| c.to_ascii_uppercase()).collect())
}

pub fn is_word(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'_'
}

pub fn is_ws(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c | 0x1c | 0x1d | 0x1e | 0x1f)
}

pub fn trim_ws(s: &[u8]) -> &[u8] {
    let mut a = 0;
    let mut b = s.len();
    while a < b && is_ws(s[a]) {
        a += 1;
    }
    while b > a && is_ws(s[b - 1]) {
        b -= 1;
    }
    &s[a..b]
}

pub fn contains_sub(hay: &[u8], needle: &[u8]) -> bool {
    if needle.is_empty() {
        return true;
    }
    if needle.len() > hay.len() {
        return false;
    }
    hay.windows(needle.len()).any(|w| w == needle)
}

pub fn write_usize(out: &mut Vec<u8>, v: usize) {
    out.extend_from_slice(v.to_string().as_bytes());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn blobs_and_ascii() {
        let mut o = Vec::new();
        put_blob(&mut o, b"ab");
        put_opt_blob(&mut o, None);
        put_opt_i64(&mut o, Some(-2));
        assert_eq!(o, [2, 0, 0, 0, b'a', b'b', 0, 1, 0xfe, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff]);
        assert_eq!(ascii_lower(b"AbC_1").unwrap(), b"abc_1");
        assert!(ascii_lower(b"a\x80").is_err());
        assert_eq!(trim_ws(b" \t x \r"), b"x");
    }
}
