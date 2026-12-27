// The war3map.wts table walk of object_names.strings in Rust, the same entries and unclosed rule as the Python.
struct Entry<'a> {
    key: &'a [u8],
    body: &'a [u8],
}

fn match_string(line: &[u8]) -> Option<&[u8]> {
    let mut i = 0;
    if line.len() >= 3 && &line[..3] == b"\xef\xbb\xbf" {
        i = 3;
    }
    if line.len() < i + 6 || !line[i..i + 6].eq_ignore_ascii_case(b"STRING") {
        return None;
    }
    i += 6;
    if i >= line.len() || (line[i] != b' ' && line[i] != b'\t') {
        return None;
    }
    while i < line.len() && (line[i] == b' ' || line[i] == b'\t') {
        i += 1;
    }
    let start = i;
    while i < line.len() && line[i].is_ascii_digit() {
        i += 1;
    }
    if i == start {
        None
    } else {
        Some(&line[start..i])
    }
}

fn is_skip(line: &[u8]) -> bool {
    let mut i = 0;
    while i < line.len() && (line[i] == b' ' || line[i] == b'\t') {
        i += 1;
    }
    if i + 1 < line.len() && line[i] == b'/' && line[i + 1] == b'/' {
        i += 2;
        while i < line.len() && line[i] != b'\r' && line[i] != b'\n' {
            i += 1;
        }
    }
    if i < line.len() && line[i] == b'\r' {
        i += 1;
    }
    i == line.len()
}

fn is_open(line: &[u8]) -> bool {
    let mut i = 0;
    while i < line.len() && (line[i] == b' ' || line[i] == b'\t') {
        i += 1;
    }
    i < line.len() && line[i] == b'{'
}

fn is_close(line: &[u8]) -> bool {
    if line.first() != Some(&b'}') {
        return false;
    }
    let mut i = 1;
    while i < line.len() && (line[i] == b' ' || line[i] == b'\t') {
        i += 1;
    }
    if i < line.len() && line[i] == b'\r' {
        i += 1;
    }
    i == line.len()
}

fn walk(data: &[u8]) -> Vec<Entry<'_>> {
    let mut lines: Vec<(usize, usize)> = Vec::new();
    let mut offs: Vec<usize> = Vec::new();
    let mut start = 0usize;
    for (i, &b) in data.iter().enumerate() {
        if b == b'\n' {
            lines.push((start, i));
            offs.push(start);
            start = i + 1;
        }
    }
    lines.push((start, data.len()));
    offs.push(start);
    let line_of = |idx: usize| -> &[u8] { &data[lines[idx].0..lines[idx].1] };
    let n = lines.len();
    let mut out = Vec::new();
    let mut i = 0usize;
    while i < n {
        let key = match match_string(line_of(i)) {
            Some(k) => k,
            None => {
                i += 1;
                continue;
            }
        };
        let mut j = i + 1;
        while j < n && is_skip(line_of(j)) {
            j += 1;
        }
        if j >= n || !is_open(line_of(j)) {
            i += 1;
            continue;
        }
        let body_start = offs[j] + (lines[j].1 - lines[j].0) + 1;
        let mut k = j + 1;
        while k < n && !is_close(line_of(k)) {
            k += 1;
        }
        if k >= n {
            return out;
        }
        let close_start = offs[k];
        let mut body_end = if close_start == 0 {
            body_start
        } else {
            body_start.max(close_start - 1)
        };
        if body_end > data.len() {
            body_end = data.len();
        }
        if body_end > body_start && data[body_end - 1] == b'\r' {
            body_end -= 1;
        }
        if body_start <= body_end && body_end <= data.len() {
            out.push(Entry { key, body: &data[body_start..body_end] });
        }
        i = k + 1;
    }
    out
}

pub(crate) fn parse(data: &[u8]) -> Option<Vec<(Vec<u8>, Vec<u8>)>> {
    let entries = walk(data);
    Some(entries.into_iter().map(|e| (e.key.to_vec(), e.body.to_vec())).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn words(entries: Vec<(Vec<u8>, Vec<u8>)>) -> Vec<(String, String)> {
        entries
            .into_iter()
            .map(|(k, v)| (String::from_utf8(k).unwrap(), String::from_utf8(v).unwrap()))
            .collect()
    }

    #[test]
    fn parses_the_wts_cases() {
        let data = b"\xef\xbb\xbfstring 1\r\n// comment\r\n{ \r\nHello\r\n}\r\nSTRING\t02\n\n{\nWorld\r\n}\nSTRING 3\n{\nCut\n";
        let got = words(parse(data).unwrap());
        assert_eq!(
            got,
            vec![
                ("1".to_string(), "Hello".to_string()),
                ("02".to_string(), "World".to_string()),
            ]
        );
    }

    #[test]
    fn duplicates_stay_in_order_and_empty_body_is_an_entry() {
        let data = b"STRING 1\n{\n}\nSTRING 1\n{\nsecond\n}\n";
        let got = words(parse(data).unwrap());
        assert_eq!(
            got,
            vec![
                ("1".to_string(), "".to_string()),
                ("1".to_string(), "second".to_string()),
            ]
        );
    }

    #[test]
    fn string_without_open_is_skipped() {
        let data = b"STRING 1\nnot an open\nSTRING 2\n{\nx\n}\n";
        let got = words(parse(data).unwrap());
        assert_eq!(got, vec![("2".to_string(), "x".to_string())]);
    }
}
