// The byte, latin-1 and path helpers of the MDX scan in Rust.
#[inline]
pub fn rd_u16(d: &[u8], p: usize) -> Result<u16, ()> {
    match d.get(p..p.checked_add(2).ok_or(())?) {
        Some(s) => Ok(u16::from_le_bytes([s[0], s[1]])),
        None => Err(()),
    }
}

#[inline]
pub fn rd_u32(d: &[u8], p: usize) -> Result<u32, ()> {
    match d.get(p..p.checked_add(4).ok_or(())?) {
        Some(s) => Ok(u32::from_le_bytes([s[0], s[1], s[2], s[3]])),
        None => Err(()),
    }
}

#[inline]
pub fn rd_i32(d: &[u8], p: usize) -> Result<i32, ()> {
    Ok(rd_u32(d, p)? as i32)
}

#[inline]
pub fn rd_f32(d: &[u8], p: usize) -> Result<f32, ()> {
    Ok(f32::from_bits(rd_u32(d, p)?))
}

pub fn rd_f32s(d: &[u8], p: usize, n: usize) -> Result<Vec<f32>, ()> {
    let bytes = n.checked_mul(4).ok_or(())?;
    let end = p.checked_add(bytes).ok_or(())?;
    let s = d.get(p..end).ok_or(())?;
    let mut out = Vec::with_capacity(n);
    for c in s.chunks_exact(4) {
        out.push(f32::from_le_bytes([c[0], c[1], c[2], c[3]]));
    }
    Ok(out)
}

#[inline]
pub fn slice(d: &[u8], a: usize, b: usize) -> &[u8] {
    let n = d.len();
    let a = a.min(n);
    let b = b.min(n);
    if a >= b {
        &d[0..0]
    } else {
        &d[a..b]
    }
}

pub fn cstr(b: &[u8]) -> String {
    let end = b.iter().position(|&x| x == 0).unwrap_or(b.len());
    latin1(&b[..end])
}

pub fn latin1(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len());
    for &x in b {
        s.push(x as char);
    }
    s
}

pub fn tag_str(t: &[u8; 4]) -> String {
    latin1(t)
}

pub fn latin1_lower(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        let l = match c {
            'A'..='Z' => ((c as u8) + 32) as char,
            '\u{00C0}'..='\u{00D6}' | '\u{00D8}'..='\u{00DE}' => char::from_u32(c as u32 + 32).unwrap_or(c),
            _ => c,
        };
        out.push(l);
    }
    out
}

pub fn splitext_ext(path: &str) -> String {
    let chars: Vec<char> = path.chars().collect();
    if chars.is_empty() {
        return String::new();
    }
    let rfind = |x: char| -> i64 {
        let mut r = -1i64;
        for (i, &c) in chars.iter().enumerate() {
            if c == x {
                r = i as i64;
            }
        }
        r
    };
    let mut sep = rfind('/');
    if cfg!(windows) {
        let b = rfind('\\');
        if b > sep {
            sep = b;
        }
    }
    let dot = rfind('.');
    if dot > sep {
        let mut fi = sep + 1;
        while fi < dot {
            if chars[fi as usize] != '.' {
                return chars[dot as usize..].iter().collect();
            }
            fi += 1;
        }
    }
    String::new()
}

pub fn push_json_str(out: &mut String, s: &str) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c if (c as u32) >= 0x7f => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}
