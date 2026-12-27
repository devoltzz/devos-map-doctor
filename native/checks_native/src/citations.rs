// The model citation scanner of model_names.RX_CITED_ANY_B in Rust.
fn in_class(c: u8) -> bool {
    matches!(c,
        b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_' | b'-' | b'\\' | b'/' | b'.' | b' '
        | b'[' | b']' | b'(' | b')' | b'+' | b'!' | b'#' | b'$' | b'%' | b'&' | b'@' | b'^' | b'~'
        | b'{' | b'}' | b'=' | b'|' | 0x80..=0xFF)
}

fn ext_here(data: &[u8], p: usize) -> bool {
    if p + 4 > data.len() || data[p] != b'.' {
        return false;
    }
    let a = data[p + 1] | 0x20;
    let b = data[p + 2] | 0x20;
    let c = data[p + 3] | 0x20;
    a == b'm' && b == b'd' && (c == b'l' || c == b'x')
}

pub fn cited_any_matches(data: &[u8], filter_high: bool) -> Vec<Vec<u8>> {
    let n = data.len();
    let mut out: Vec<Vec<u8>> = Vec::new();
    let mut i = 0usize;
    while i < n {
        if !in_class(data[i]) {
            i += 1;
            continue;
        }
        let run_start = i;
        while i < n && in_class(data[i]) {
            i += 1;
        }
        let run_end = i;
        let mut anchors: Vec<usize> = Vec::new();
        let mut p = run_start;
        while p + 4 <= run_end {
            if ext_here(data, p) {
                anchors.push(p);
                p += 4;
            } else {
                p += 1;
            }
        }
        if anchors.is_empty() {
            continue;
        }
        let mut s = run_start;
        let mut ai = 0usize;
        while s + 7 <= run_end {
            while ai < anchors.len() && anchors[ai] < s + 3 {
                ai += 1;
            }
            if ai >= anchors.len() {
                break;
            }
            let p = anchors[ai];
            let k = p - s;
            if k > 180 {
                s = p - 180;
                continue;
            }
            let matched = &data[s..p + 4];
            if !filter_high || matched.iter().any(|&c| c >= 0x80) {
                out.push(matched.to_vec());
            }
            s = p + 4;
        }
    }
    out
}
