// The spelled integer constants of native_loader._spelled_texts in Rust.
fn is_hex(c: u8) -> bool {
    c.is_ascii_hexdigit()
}

fn is_word(c: u8) -> bool {
    matches!(c,
        b'0'..=b'9' | b'A'..=b'Z' | b'a'..=b'z' | b'_'
        | 0xAA | 0xB2 | 0xB3 | 0xB5 | 0xB9 | 0xBA | 0xBC..=0xD6 | 0xD8..=0xF6 | 0xF8..=0xFF)
}

fn text_bytes(b: &[u8]) -> bool {
    !b.is_empty() && b.iter().all(|&c| c > 32 && c < 127)
}

fn rx_hex32_search(text: &[u8], start: usize) -> Option<usize> {
    let n = text.len();
    let mut i = start;
    while i < n {
        let c = text[i];
        if c == b'0' && i + 2 < n && (text[i + 1] == b'x' || text[i + 1] == b'X') && is_hex(text[i + 2]) {
            return Some(i);
        }
        if c == b'$' && i + 1 < n && is_hex(text[i + 1]) {
            return Some(i);
        }
        i += 1;
    }
    None
}

struct M {
    start: usize,
    end: usize,
    decimal: bool,
    value: u64,
}

fn rx_int32_match(text: &[u8], start: usize) -> Option<M> {
    let n = text.len();
    if start >= n {
        return None;
    }
    if start > 0 {
        let p = text[start - 1];
        if is_word(p) || p == b'$' || p == b'.' {
            return None;
        }
    }
    let c = text[start];
    if c == b'0' && start + 1 < n && (text[start + 1] == b'x' || text[start + 1] == b'X') {
        let mut j = start + 2;
        while j < n && j < start + 10 && is_hex(text[j]) {
            j += 1;
        }
        if j == start + 2 {
            return None;
        }
        if j < n && (is_word(text[j]) || text[j] == b'.') {
            return None;
        }
        return Some(M { start, end: j, decimal: false, value: parse_hex(&text[start + 2..j]) });
    }
    if c == b'$' {
        let mut j = start + 1;
        while j < n && j < start + 9 && is_hex(text[j]) {
            j += 1;
        }
        if j == start + 1 {
            return None;
        }
        if j < n && (is_word(text[j]) || text[j] == b'.') {
            return None;
        }
        return Some(M { start, end: j, decimal: false, value: parse_hex(&text[start + 1..j]) });
    }
    if c >= b'1' && c <= b'9' {
        let mut j = start;
        while j < n && j < start + 10 && text[j].is_ascii_digit() {
            j += 1;
        }
        if j < n && (is_word(text[j]) || text[j] == b'.') {
            return None;
        }
        let mut v: u64 = 0;
        for &d in &text[start..j] {
            v = v * 10 + (d - b'0') as u64;
        }
        return Some(M { start, end: j, decimal: true, value: v });
    }
    None
}

fn parse_hex(b: &[u8]) -> u64 {
    let mut v: u64 = 0;
    for &d in b {
        let x = if d.is_ascii_digit() { d - b'0' } else { (d | 0x20) - b'a' + 10 };
        v = (v << 4) | x as u64;
    }
    v
}

fn rx_int32_search(text: &[u8], pos: usize) -> Option<M> {
    let n = text.len();
    let mut i = pos;
    while i < n {
        let c = text[i];
        if c == b'$' || c.is_ascii_digit() {
            if let Some(m) = rx_int32_match(text, i) {
                return Some(m);
            }
        }
        i += 1;
    }
    None
}

fn rx_number_full(s: &[u8], lo: usize, hi: usize) -> bool {
    let b = &s[lo..hi];
    if b.is_empty() {
        return false;
    }
    if b.len() >= 2 && b[0] == b'0' && (b[1] == b'x' || b[1] == b'X') {
        return b.len() >= 3 && b[2..].iter().all(|&c| is_hex(c));
    }
    if b[0] == b'$' {
        return b.len() >= 2 && b[1..].iter().all(|&c| is_hex(c));
    }
    b.iter().all(|c| c.is_ascii_digit())
}

fn back(s: &[u8], lo: usize, mut i: usize, chars: &[u8]) -> usize {
    while i > lo && chars.contains(&s[i - 1]) {
        i -= 1;
    }
    i
}

fn cut(s: &[u8], lo: usize, hi: usize) -> usize {
    const NUM_CHARS: &[u8] = b"$0123456789abcdefABCDEFxX";
    let mut starts: Vec<usize> = Vec::with_capacity(2);
    let s2 = back(s, lo, hi, b" \t,");
    if s2 < hi {
        starts.push(s2);
    }
    let mut i = back(s, lo, hi, b" \t");
    if i > lo && s[i - 1] == b',' {
        i = back(s, lo, i - 1, b" \t");
    }
    let mut j = i;
    while j > lo && (NUM_CHARS.contains(&s[j - 1]) || s[j - 1].is_ascii_digit()) {
        j -= 1;
    }
    if j == i || rx_number_full(s, j, i) {
        let k = back(s, lo, j, b" \t");
        if k > lo && s[k - 1] == b'+' {
            starts.push(back(s, lo, k - 1, b" \t"));
        }
    }
    starts.into_iter().min().unwrap_or(hi)
}

fn same_place(text: &[u8], a: (usize, usize), b: (usize, usize)) -> bool {
    if a.0 == b.0 {
        return a.1 == b.1;
    }
    a.1 - a.0 == b.1 - b.0 && text[a.0..a.1] == text[b.0..b.1]
}

fn split_nul(packed: &[u8; 4]) -> Vec<&[u8]> {
    let mut out = Vec::with_capacity(4);
    let mut st = 0usize;
    for i in 0..4 {
        if packed[i] == 0 {
            out.push(&packed[st..i]);
            st = i + 1;
        }
    }
    out.push(&packed[st..4]);
    out
}

pub fn spelled_texts(text: &[u8]) -> Vec<Vec<u8>> {
    let mut out: Vec<Vec<u8>> = Vec::new();
    let mut run: Vec<Vec<u8>> = Vec::new();
    let mut last: i64 = -1;
    let mut last_target: Option<(usize, usize)> = None;
    let mut seen = 0usize;
    let mut line_start = 0usize;
    let mut here = 0usize;

    fn flush(run: &mut Vec<Vec<u8>>, out: &mut Vec<Vec<u8>>) {
        if run.len() >= 2 {
            let mut v = Vec::new();
            for p in run.iter() {
                v.extend_from_slice(p);
            }
            out.push(v);
        }
        run.clear();
    }

    loop {
        let m = if run.is_empty() {
            match rx_hex32_search(text, here) {
                Some(hs) => {
                    here = hs;
                    match rx_int32_match(text, here) {
                        Some(m) => m,
                        None => {
                            here += 1;
                            continue;
                        }
                    }
                }
                None => break,
            }
        } else {
            match rx_int32_search(text, here) {
                Some(m) => m,
                None => break,
            }
        };
        here = m.end;
        if m.decimal {
            if run.is_empty() || m.value > 0xFFFFFFFF || (m.start as i64 - last) >= 400 {
                continue;
            }
            let packed = (m.value as u32).to_le_bytes();
            let mut end = 4usize;
            while end > 0 && packed[end - 1] == 0 {
                end -= 1;
            }
            if !text_bytes(&packed[..end]) {
                continue;
            }
        }
        let slice = &text[seen..m.start];
        if let Some(k) = slice.iter().rposition(|&c| c == b'\n') {
            line_start = seen + k + 1;
        }
        seen = m.start;
        let target = (line_start, cut(text, line_start, m.start));
        if last >= 0 {
            if (m.start as i64 - last) >= 400 || !same_place(text, target, last_target.unwrap()) {
                flush(&mut run, &mut out);
            }
        }
        last = m.end as i64;
        last_target = Some(target);
        let packed = (m.value as u32).to_le_bytes();
        let parts = split_nul(&packed);
        if !text_bytes(parts[0]) && !parts[0].is_empty() {
            flush(&mut run, &mut out);
            continue;
        }
        if !parts[0].is_empty() {
            run.push(parts[0].to_vec());
        }
        if parts.len() > 1 {
            flush(&mut run, &mut out);
            for rest in &parts[1..] {
                if text_bytes(rest) {
                    flush(&mut run, &mut out);
                    run.push(rest.to_vec());
                }
            }
        }
    }
    flush(&mut run, &mut out);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ascii_pair() {
        let t = b"0x676e4551\n0x5f656e69";
        assert_eq!(spelled_texts(t), vec![b"QEngine_".to_vec()]);
    }
}
