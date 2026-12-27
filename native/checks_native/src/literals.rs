// The script model literal candidates of model_paths._script_literals in Rust.
fn joined(text: &[u8], start: usize, end: usize, lua: bool) -> bool {
    let n = text.len();
    let mut b: isize = start as isize - 1;
    while b >= 0 && (text[b as usize] == b' ' || text[b as usize] == b'\t') {
        b -= 1;
    }
    let mut e = end;
    while e < n && (text[e] == b' ' || text[e] == b'\t') {
        e += 1;
    }
    let left_plus = b >= 0 && text[b as usize] == b'+';
    let right_plus = e < n && text[e] == b'+';
    let right_dots = lua && e + 1 < n && text[e] == b'.' && text[e + 1] == b'.';
    let left_dots = lua && b >= 1 && text[(b - 1) as usize] == b'.' && text[b as usize] == b'.';
    left_plus || right_plus || right_dots || left_dots
}

fn maybe_ext(inner: &[u8]) -> bool {
    let mut end = inner.len();
    while end > 0 && (inner[end - 1].is_ascii_whitespace() || inner[end - 1] >= 0x80) {
        end -= 1;
    }
    if end < 4 {
        return false;
    }
    let tail = &inner[end - 4..end];
    if tail[0] != b'.' {
        return false;
    }
    let a = tail[1] | 0x20;
    let b = tail[2] | 0x20;
    let c = tail[3] | 0x20;
    a == b'm' && b == b'd' && (c == b'l' || c == b'x')
}

pub fn script_literals(script: &[u8], lua: bool) -> Vec<Vec<u8>> {
    let n = script.len();
    let mut out: Vec<Vec<u8>> = Vec::new();
    let mut i = 0usize;
    while i < n {
        let q = script[i];
        if q != b'"' && (q != b'\'' || !lua) {
            i += 1;
            continue;
        }
        let start = i;
        let mut j = i + 1;
        let mut ok = false;
        while j < n {
            let c = script[j];
            if c == q {
                j += 1;
                ok = true;
                break;
            }
            if c == b'\\' {
                if j + 1 < n && script[j + 1] != b'\n' {
                    j += 2;
                    continue;
                }
                break;
            }
            if c == b'\r' || c == b'\n' {
                break;
            }
            j += 1;
        }
        if ok {
            let inner = &script[start + 1..j - 1];
            if !joined(script, start, j, lua) && maybe_ext(inner) {
                out.push(inner.to_vec());
            }
            i = j;
        } else {
            i += 1;
        }
    }
    out
}
