// The cleaned script text and word runs of wc3_versoes.script_names in Rust, the same as the Python regexes.
fn clean_noise(text: &[u8]) -> Option<Vec<u8>> {
    let mut norm = Vec::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        let b = text[i];
        if b == b'\r' {
            norm.push(b'\n');
            if i + 1 < text.len() && text[i + 1] == b'\n' {
                i += 2;
            } else {
                i += 1;
            }
        } else {
            norm.push(b);
            i += 1;
        }
    }
    let mut out = Vec::with_capacity(norm.len() + 1);
    out.push(b'\n');
    let mut i = 0usize;
    let n = norm.len();
    while i < n {
        let b = norm[i];
        if b == b'/' && i + 1 < n && norm[i + 1] == b'/' {
            i += 2;
            while i < n && norm[i] != b'\n' {
                i += 1;
            }
            out.push(b' ');
            continue;
        }
        if b == b'"' {
            let mut j = i + 1;
            let mut closed = false;
            while j < n {
                let c = norm[j];
                if c == b'"' {
                    j += 1;
                    closed = true;
                    break;
                }
                if c == b'\n' {
                    break;
                }
                if c == b'\\' {
                    if j + 1 < n && norm[j + 1] != b'\n' {
                        j += 2;
                        continue;
                    }
                    break;
                }
                j += 1;
            }
            if closed {
                out.push(b' ');
                i = j;
            } else {
                out.push(b);
                i += 1;
            }
            continue;
        }
        if b == b'\'' {
            let mut j = i + 1;
            let mut closed = false;
            while j < n {
                let c = norm[j];
                if c == b'\'' {
                    j += 1;
                    closed = true;
                    break;
                }
                if c == b'\n' {
                    break;
                }
                j += 1;
            }
            if closed {
                out.push(b' ');
                i = j;
            } else {
                out.push(b);
                i += 1;
            }
            continue;
        }
        out.push(b);
        i += 1;
    }
    if out.iter().any(|&b| b >= 0x80) {
        return None;
    }
    Some(out)
}

pub fn script_names(text: &[u8]) -> Option<(Vec<u8>, Vec<Vec<u8>>)> {
    let clean = clean_noise(text)?;
    #[derive(Default, Clone, Copy)]
    struct Fx(u64);
    impl std::hash::Hasher for Fx {
        #[inline]
        fn write(&mut self, bytes: &[u8]) {
            let mut b = bytes;
            while b.len() >= 8 {
                let w = u64::from_le_bytes([b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]]);
                self.0 = (self.0.rotate_left(5) ^ w).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
                b = &b[8..];
            }
            for &x in b {
                self.0 = (self.0.rotate_left(5) ^ x as u64).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
            }
        }
        #[inline]
        fn finish(&self) -> u64 {
            self.0
        }
    }
    type FxSet<'a> = std::collections::HashSet<&'a [u8], std::hash::BuildHasherDefault<Fx>>;
    let mut seen: FxSet = FxSet::default();
    let mut i = 0usize;
    let n = clean.len();
    while i < n {
        let b = clean[i];
        if b.is_ascii_alphanumeric() || b == b'_' {
            let start = i;
            i += 1;
            while i < n && (clean[i].is_ascii_alphanumeric() || clean[i] == b'_') {
                i += 1;
            }
            let w = &clean[start..i];
            let first = w[0];
            if first == b'_' || first.is_ascii_alphabetic() {
                seen.insert(w);
            }
        } else {
            i += 1;
        }
    }
    let mut words: Vec<Vec<u8>> = seen.into_iter().map(|w| w.to_vec()).collect();
    words.sort();
    Some((clean, words))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cleans_comments_and_strings_and_keeps_words() {
        let text = b"function A takes nothing returns nothing\r\n// c \"x\"\ncall X(\"a // b\", 'q')\nendfunction\n";
        let (clean, words) = script_names(text).unwrap();
        assert!(clean.starts_with(b"\nfunction A takes nothing returns nothing\n "));
        assert!(clean.windows(6).any(|w| w == b"\ncall "));
        let words: Vec<&[u8]> = words.iter().map(|w| w.as_slice()).collect();
        assert!(words.contains(&b"function".as_slice()));
        assert!(words.contains(&b"A".as_slice()));
        assert!(!words.contains(&b"a".as_slice()));
        assert!(!words.contains(&b"1abc".as_slice()));
    }

    #[test]
    fn refuses_non_ascii_clean_text() {
        assert!(script_names("function A takes nothing returns nothing\ncall X(\"中文\")\nendfunction\n".as_bytes()).is_some());
        assert!(script_names("function A takes nothing returns nothing\n// 中文\nendfunction\n".as_bytes()).is_some());
        assert!(script_names("function A takes nothing returns nothing\nset é = 1\nendfunction\n".as_bytes()).is_none());
    }
}
