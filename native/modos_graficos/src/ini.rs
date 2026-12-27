// The ASCII profile text parser of modos_graficos in Rust, the same files as the Python.
pub fn ini_files(data: &[u8]) -> Result<Vec<(Vec<u8>, Vec<u8>, Vec<u8>)>, ()> {
    if !data.is_ascii() {
        return Err(());
    }
    let whitespace = |c: u8| {
        matches!(c, b'\t' | b'\n' | 0x0b | 0x0c | b'\r' | 0x1c | 0x1d | 0x1e | 0x1f | b' ')
    };
    let mut lines: Vec<&[u8]> = Vec::new();
    let mut start = 0;
    let mut i = 0;
    while i < data.len() {
        let c = data[i];
        let bound = matches!(c, b'\n' | 0x0b | 0x0c | b'\r' | 0x1c | 0x1d | 0x1e);
        if bound {
            lines.push(&data[start..i]);
            if c == b'\r' && i + 1 < data.len() && data[i + 1] == b'\n' {
                i += 2;
            } else {
                i += 1;
            }
            start = i;
        } else {
            i += 1;
        }
    }
    if start < data.len() {
        lines.push(&data[start..]);
    }
    let mut out = Vec::new();
    let mut sec: Option<Vec<u8>> = None;
    for line in lines {
        let mut a = 0;
        let mut b = line.len();
        while a < b && whitespace(line[a]) {
            a += 1;
        }
        while b > a && whitespace(line[b - 1]) {
            b -= 1;
        }
        let s = &line[a..b];
        if s.starts_with(b"[") {
            if let Some(pos) = s.iter().position(|&c| c == b']') {
                sec = Some(s[1..pos].to_vec());
                continue;
            }
        }
        let secv = match &sec {
            Some(v) if !v.is_empty() => v,
            _ => continue,
        };
        if s.len() < 4 || !s[..4].eq_ignore_ascii_case(b"file") {
            continue;
        }
        let mut rest = &s[4..];
        let mut mode: Vec<u8> = Vec::new();
        if rest.starts_with(b":") {
            if rest.len() >= 3 && (rest[1..3].eq_ignore_ascii_case(b"sd") || rest[1..3].eq_ignore_ascii_case(b"hd")
                || rest[1..3].eq_ignore_ascii_case(b"de")) {
                mode = rest[1..3].to_ascii_lowercase();
                rest = &rest[3..];
            } else {
                continue;
            }
        }
        while !rest.is_empty() && whitespace(rest[0]) {
            rest = &rest[1..];
        }
        if !rest.starts_with(b"=") {
            continue;
        }
        rest = &rest[1..];
        while !rest.is_empty() && whitespace(rest[0]) {
            rest = &rest[1..];
        }
        let mut v = rest.to_vec();
        let mut x = 0;
        let mut y = v.len();
        while x < y && whitespace(v[x]) {
            x += 1;
        }
        while y > x && whitespace(v[y - 1]) {
            y -= 1;
        }
        v = v[x..y].to_vec();
        let mut x = 0;
        let mut y = v.len();
        while x < y && v[x] == b'"' {
            x += 1;
        }
        while y > x && v[y - 1] == b'"' {
            y -= 1;
        }
        out.push((secv.clone(), mode, v[x..y].to_vec()));
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_profiles() {
        let d = b"[Uaaa]\nfile=Units\\A\n[Ubbb]\nfile:sd=S\nfile:hd=H\nfile:de=D\n";
        let g = ini_files(d).unwrap();
        assert_eq!(g, vec![
            (b"Uaaa".to_vec(), b"".to_vec(), b"Units\\A".to_vec()),
            (b"Ubbb".to_vec(), b"sd".to_vec(), b"S".to_vec()),
            (b"Ubbb".to_vec(), b"hd".to_vec(), b"H".to_vec()),
            (b"Ubbb".to_vec(), b"de".to_vec(), b"D".to_vec()),
        ]);
        assert!(ini_files("é".as_bytes()).is_err());
    }
}
