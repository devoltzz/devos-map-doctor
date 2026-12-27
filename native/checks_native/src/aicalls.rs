// The AI script call names of native_loader.RX_AI_CALL in Rust.
fn is_word(c: u8) -> bool {
    matches!(c,
        b'0'..=b'9' | b'A'..=b'Z' | b'a'..=b'z' | b'_'
        | 0xAA | 0xB2 | 0xB3 | 0xB5 | 0xB9 | 0xBA | 0xBC..=0xD6 | 0xD8..=0xF6 | 0xF8..=0xFF)
}

const START_A: &[u8] = b"StartCampaignAI";
const START_B: &[u8] = b"StartMeleeAI";

fn match_at(text: &[u8], s: usize) -> Option<(usize, Vec<u8>)> {
    let n = text.len();
    if s > 0 {
        let p = text[s - 1];
        if is_word(p) {
            return None;
        }
    }
    let lit = if text[s..].starts_with(START_A) {
        START_A
    } else if text[s..].starts_with(START_B) {
        START_B
    } else {
        return None;
    };
    let mut i = s + lit.len();
    while i < n && (text[i] == b' ' || text[i] == b'\t') {
        i += 1;
    }
    if i >= n || text[i] != b'(' {
        return None;
    }
    i += 1;
    while i < n && text[i] != b'\r' && text[i] != b'\n' {
        if text[i] == b',' {
            let mut j = i + 1;
            while j < n && (text[j] == b' ' || text[j] == b'\t') {
                j += 1;
            }
            if j < n && text[j] == b'"' {
                let a = j + 1;
                let mut k = a;
                while k < n && text[k] != b'"' && text[k] != b'\r' && text[k] != b'\n' {
                    k += 1;
                }
                if k > a && k < n && text[k] == b'"' {
                    let mut m = k + 1;
                    while m < n && (text[m] == b' ' || text[m] == b'\t') {
                        m += 1;
                    }
                    if m < n && text[m] == b')' {
                        return Some((m + 1, text[a..k].to_vec()));
                    }
                }
            }
        }
        i += 1;
    }
    None
}

pub fn ai_calls(text: &[u8]) -> Vec<Vec<u8>> {
    let n = text.len();
    let mut out: Vec<Vec<u8>> = Vec::new();
    let mut s = 0usize;
    while s < n {
        if text[s] != b'S' {
            s += 1;
            continue;
        }
        if let Some((end, cap)) = match_at(text, s) {
            out.push(cap);
            s = end;
        } else {
            s += 1;
        }
    }
    out
}
