#![allow(dead_code)]
// The Lua 5.3 parser and tree of single_player._lua_ir in Rust.
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

#[derive(Default)]
struct Fx(u64);

impl Hasher for Fx {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.0;
        let mut c = bytes.chunks_exact(8);
        for w in &mut c {
            h = (h.rotate_left(5) ^ u64::from_le_bytes(w.try_into().unwrap())).wrapping_mul(0x517cc1b727220a95);
        }
        for &b in c.remainder() {
            h = (h.rotate_left(5) ^ b as u64).wrapping_mul(0x517cc1b727220a95);
        }
        self.0 = h;
    }
    fn write_u32(&mut self, i: u32) {
        self.0 = (self.0.rotate_left(5) ^ i as u64).wrapping_mul(0x517cc1b727220a95);
    }
    fn write_usize(&mut self, i: usize) {
        self.0 = (self.0.rotate_left(5) ^ i as u64).wrapping_mul(0x517cc1b727220a95);
    }
}

type FxMap<K, V> = HashMap<K, V, BuildHasherDefault<Fx>>;

pub(crate) struct Strs {
    list: Vec<Vec<u8>>,
    map: FxMap<Vec<u8>, u32>,
}

impl Strs {
    pub(crate) fn new() -> Strs {
        Strs { list: Vec::new(), map: FxMap::default() }
    }
    fn intern(&mut self, s: &[u8]) -> u32 {
        if let Some(&k) = self.map.get(s) {
            return k;
        }
        let k = self.list.len() as u32;
        self.list.push(s.to_vec());
        self.map.insert(s.to_vec(), k);
        k
    }
    pub(crate) fn get(&self, k: u32) -> &[u8] {
        &self.list[k as usize]
    }
}

#[derive(Debug)]
pub(crate) enum Fail {
    Syntax,
    Refuse,
}

pub(crate) type R<T> = Result<T, Fail>;

fn push_cp(out: &mut Vec<u8>, cp: u32) {
    if cp < 0x80 {
        out.push(cp as u8);
    } else if cp < 0x800 {
        out.push(0xC0 | (cp >> 6) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    } else if cp < 0x10000 {
        out.push(0xE0 | (cp >> 12) as u8);
        out.push(0x80 | ((cp >> 6) & 0x3F) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    } else {
        out.push(0xF0 | (cp >> 18) as u8);
        out.push(0x80 | ((cp >> 12) & 0x3F) as u8);
        out.push(0x80 | ((cp >> 6) & 0x3F) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    }
}

fn raw_to_wtf(raw: &[u8], out: &mut Vec<u8>) {
    let mut rest = raw;
    loop {
        match std::str::from_utf8(rest) {
            Ok(s) => {
                out.extend_from_slice(s.as_bytes());
                return;
            }
            Err(e) => {
                let v = e.valid_up_to();
                out.extend_from_slice(&rest[..v]);
                let bad = e.error_len().unwrap_or(rest.len() - v);
                for &b in &rest[v..v + bad] {
                    push_cp(out, 0xDC00 + b as u32);
                }
                rest = &rest[v + bad..];
            }
        }
    }
}

fn wtf_to_raw(w: &[u8], out: &mut Vec<u8>) -> R<()> {
    let mut i = 0;
    let n = w.len();
    while i < n {
        let b = w[i];
        if b == 0xED && i + 2 < n && w[i + 1] >= 0xA0 {
            let cp = 0xD000 | ((w[i + 1] as u32 & 0x3F) << 6) | (w[i + 2] as u32 & 0x3F);
            if !(0xDC80..=0xDCFF).contains(&cp) {
                return Err(Fail::Refuse);
            }
            out.push((cp - 0xDC00) as u8);
            i += 3;
        } else {
            out.push(b);
            i += 1;
        }
    }
    Ok(())
}

fn char_len(s: &[u8]) -> u32 {
    s.iter().filter(|&&b| b & 0xC0 != 0x80).count() as u32
}

pub(crate) const NAME: u8 = 0;
pub(crate) const NUMBER: u8 = 1;
pub(crate) const STRING: u8 = 2;
pub(crate) const EOF: u8 = 3;
pub(crate) const K_AND: u8 = 4;
const K_BREAK: u8 = 5;
const K_DO: u8 = 6;
const K_ELSE: u8 = 7;
const K_ELSEIF: u8 = 8;
const K_END: u8 = 9;
const K_FALSE: u8 = 10;
const K_FOR: u8 = 11;
const K_FUNCTION: u8 = 12;
const K_GOTO: u8 = 13;
const K_IF: u8 = 14;
const K_IN: u8 = 15;
const K_LOCAL: u8 = 16;
const K_NIL: u8 = 17;
const K_NOT: u8 = 18;
const K_OR: u8 = 19;
const K_REPEAT: u8 = 20;
const K_RETURN: u8 = 21;
const K_THEN: u8 = 22;
const K_TRUE: u8 = 23;
const K_UNTIL: u8 = 24;
const K_WHILE: u8 = 25;
const O_ADD: u8 = 26;
const O_SUB: u8 = 27;
const O_MUL: u8 = 28;
const O_DIV: u8 = 29;
const O_IDIV: u8 = 30;
const O_MOD: u8 = 31;
const O_POW: u8 = 32;
const O_LEN: u8 = 33;
const O_BAND: u8 = 34;
const O_BXOR: u8 = 35;
const O_BOR: u8 = 36;
const O_SHL: u8 = 37;
const O_SHR: u8 = 38;
const O_EQ: u8 = 39;
const O_NE: u8 = 40;
const O_LE: u8 = 41;
const O_GE: u8 = 42;
const O_LT: u8 = 43;
const O_GT: u8 = 44;
const O_ASSIGN: u8 = 45;
const O_LPAREN: u8 = 46;
const O_RPAREN: u8 = 47;
const O_LBRACE: u8 = 48;
const O_RBRACE: u8 = 49;
const O_LBRACKET: u8 = 50;
const O_RBRACKET: u8 = 51;
const O_DBCOLON: u8 = 52;
const O_SEMI: u8 = 53;
const O_COLON: u8 = 54;
const O_COMMA: u8 = 55;
const O_DOT: u8 = 56;
const O_CONCAT: u8 = 57;
const O_DOTS: u8 = 58;

const KIND_TEXT: [&str; 55] = [
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local", "nil",
    "not", "or", "repeat", "return", "then", "true", "until", "while", "+", "-", "*", "/", "//", "%", "^", "#", "&",
    "~", "|", "<<", ">>", "==", "~=", "<=", ">=", "<", ">", "=", "(", ")", "{", "}", "[", "]", "::", ";", ":", ",",
    ".", "..", "...",
];

pub(crate) fn kind_text(k: u8) -> &'static str {
    KIND_TEXT[(k - K_AND) as usize]
}

fn keyword(s: &[u8]) -> u8 {
    match s {
        b"and" => K_AND,
        b"break" => K_BREAK,
        b"do" => K_DO,
        b"else" => K_ELSE,
        b"elseif" => K_ELSEIF,
        b"end" => K_END,
        b"false" => K_FALSE,
        b"for" => K_FOR,
        b"function" => K_FUNCTION,
        b"goto" => K_GOTO,
        b"if" => K_IF,
        b"in" => K_IN,
        b"local" => K_LOCAL,
        b"nil" => K_NIL,
        b"not" => K_NOT,
        b"or" => K_OR,
        b"repeat" => K_REPEAT,
        b"return" => K_RETURN,
        b"then" => K_THEN,
        b"true" => K_TRUE,
        b"until" => K_UNTIL,
        b"while" => K_WHILE,
        _ => NAME,
    }
}

fn binary_priority(k: u8) -> Option<(u8, u8)> {
    Some(match k {
        O_ADD | O_SUB => (10, 10),
        O_MUL | O_MOD | O_DIV | O_IDIV => (11, 11),
        O_POW => (14, 13),
        O_BAND => (6, 6),
        O_BOR => (4, 4),
        O_BXOR => (5, 5),
        O_SHL | O_SHR => (7, 7),
        O_CONCAT => (9, 8),
        O_EQ | O_LT | O_LE | O_NE | O_GT | O_GE => (3, 3),
        K_AND => (2, 2),
        K_OR => (1, 1),
        _ => return None,
    })
}

const UNARY_PRIORITY: u8 = 12;
const LEVEL_LIMIT: u32 = 200;
const MAX_LOCALS: usize = 200;
const MAX_UPVALUES: usize = 255;

#[derive(Clone, Copy)]
pub(crate) struct Tok {
    pub(crate) kind: u8,
    pub(crate) line: u32,
    pub(crate) cpos: u32,
    pub(crate) sym: u32,
    val: u32,
}

#[inline]
fn is_blank(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)
}

#[inline]
fn is_word(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'_'
}

fn nl_count(s: &[u8]) -> u32 {
    let mut n = 0;
    let mut i = 0;
    while i < s.len() {
        let c = s[i];
        if c == b'\n' || c == b'\r' {
            n += 1;
            if i + 1 < s.len() && (s[i + 1] == b'\n' || s[i + 1] == b'\r') && s[i + 1] != c {
                i += 1;
            }
        }
        i += 1;
    }
    n
}

fn opener(src: &[u8], pos: usize) -> Option<usize> {
    let mut j = pos + 1;
    while j < src.len() && src[j] == b'=' {
        j += 1;
    }
    if j < src.len() && src[j] == b'[' {
        Some(j - pos - 1)
    } else {
        None
    }
}

fn long_close(src: &[u8], from: usize, level: usize) -> Option<usize> {
    let mut q = from;
    let n = src.len();
    while q < n {
        let rel = src[q..].iter().position(|&c| c == b']')?;
        q += rel;
        let mut j = q + 1;
        while j < n && j - q - 1 < level && src[j] == b'=' {
            j += 1;
        }
        if j - q - 1 == level && j < n && src[j] == b']' {
            return Some(j + 1);
        }
        q += 1;
    }
    None
}

#[inline]
fn is_hex(c: u8) -> bool {
    c.is_ascii_hexdigit()
}

fn number_ok(s: &[u8]) -> bool {
    let n = s.len();
    let at = |j: usize| if j < n { s[j] } else { 0 };
    if n >= 2 && s[0] == b'0' && (s[1] == b'x' || s[1] == b'X') {
        let mut j = 2;
        let d0 = j;
        while is_hex(at(j)) {
            j += 1;
        }
        if j > d0 {
            if at(j) == b'.' {
                j += 1;
                while is_hex(at(j)) {
                    j += 1;
                }
            }
        } else {
            if at(j) != b'.' {
                return false;
            }
            j += 1;
            let d1 = j;
            while is_hex(at(j)) {
                j += 1;
            }
            if j == d1 {
                return false;
            }
        }
        if at(j) == b'p' || at(j) == b'P' {
            let save = j;
            j += 1;
            if at(j) == b'+' || at(j) == b'-' {
                j += 1;
            }
            let d = j;
            while at(j).is_ascii_digit() {
                j += 1;
            }
            if j == d {
                j = save;
            }
        }
        return j == n;
    }
    let mut j = 0;
    if at(0).is_ascii_digit() {
        while at(j).is_ascii_digit() {
            j += 1;
        }
        if at(j) == b'.' {
            j += 1;
            while at(j).is_ascii_digit() {
                j += 1;
            }
        }
    } else if at(0) == b'.' && at(1).is_ascii_digit() {
        j = 1;
        while at(j).is_ascii_digit() {
            j += 1;
        }
    } else {
        return false;
    }
    if at(j) == b'e' || at(j) == b'E' {
        let save = j;
        j += 1;
        if at(j) == b'+' || at(j) == b'-' {
            j += 1;
        }
        let d = j;
        while at(j).is_ascii_digit() {
            j += 1;
        }
        if j == d {
            j = save;
        }
    }
    j == n
}

fn utf8esc(mut x: u32, out: &mut Vec<u8>) {
    if x < 0x80 {
        out.push(x as u8);
        return;
    }
    let mut buf = Vec::new();
    let mut mfb: u32 = 0x3f;
    loop {
        buf.push((0x80 | (x & 0x3f)) as u8);
        x >>= 6;
        mfb >>= 1;
        if x <= mfb {
            break;
        }
    }
    buf.push(((!mfb << 1) | x) as u8);
    buf.reverse();
    out.extend_from_slice(&buf);
}

fn unescape(body: &[u8]) -> R<Vec<u8>> {
    let mut raw = Vec::with_capacity(body.len());
    let n = body.len();
    let mut pos = 0;
    loop {
        let i = match body[pos..].iter().position(|&c| c == b'\\') {
            Some(r) => pos + r,
            None => break,
        };
        if i + 1 >= n {
            break;
        }
        wtf_to_raw(&body[pos..i], &mut raw)?;
        let c = body[i + 1];
        let mut j = i + 2;
        match c {
            b'a' => raw.push(7),
            b'b' => raw.push(8),
            b'f' => raw.push(12),
            b'n' => raw.push(10),
            b'r' => raw.push(13),
            b't' => raw.push(9),
            b'v' => raw.push(11),
            b'\\' => raw.push(92),
            b'"' => raw.push(34),
            b'\'' => raw.push(39),
            b'\n' | b'\r' => {
                raw.push(10);
                if j < n && (body[j] == b'\n' || body[j] == b'\r') && body[j] != c {
                    j += 1;
                }
            }
            b'x' => {
                for k in [i + 2, i + 3] {
                    if k >= n || !is_hex(body[k]) {
                        return Err(Fail::Syntax);
                    }
                }
                let h = |c: u8| (c as char).to_digit(16).unwrap() as u8;
                raw.push(h(body[i + 2]) * 16 + h(body[i + 3]));
                j = i + 4;
            }
            b'z' => {
                while j < n && is_blank(body[j]) {
                    j += 1;
                }
            }
            b'0'..=b'9' => {
                j = i + 1;
                let mut v: u32 = 0;
                while j < i + 4 && j < n && body[j].is_ascii_digit() {
                    v = v * 10 + (body[j] - b'0') as u32;
                    j += 1;
                }
                if v > 255 {
                    return Err(Fail::Syntax);
                }
                raw.push(v as u8);
            }
            b'u' => {
                if j >= n || body[j] != b'{' {
                    return Err(Fail::Syntax);
                }
                j += 1;
                if j >= n || !is_hex(body[j]) {
                    return Err(Fail::Syntax);
                }
                let mut v: u32 = 0;
                while j < n && is_hex(body[j]) {
                    v = v * 16 + (body[j] as char).to_digit(16).unwrap();
                    if v > 0x10FFFF {
                        return Err(Fail::Syntax);
                    }
                    j += 1;
                }
                if j >= n || body[j] != b'}' {
                    return Err(Fail::Syntax);
                }
                utf8esc(v, &mut raw);
                j += 1;
            }
            _ => return Err(Fail::Syntax),
        }
        pos = j;
    }
    wtf_to_raw(&body[pos..], &mut raw)?;
    let mut out = Vec::with_capacity(raw.len());
    raw_to_wtf(&raw, &mut out);
    Ok(out)
}

fn long_value(text: &[u8]) -> Vec<u8> {
    let level = text[1..].iter().position(|&c| c == b'[').unwrap();
    let mut body = &text[level + 2..text.len() - level - 2];
    if !body.is_empty() && (body[0] == b'\n' || body[0] == b'\r') {
        let c = body[0];
        body = if body.len() > 1 && (body[1] == b'\n' || body[1] == b'\r') && body[1] != c { &body[2..] } else { &body[1..] };
    }
    if !body.contains(&b'\r') {
        return body.to_vec();
    }
    let mut out = Vec::with_capacity(body.len());
    let mut i = 0;
    while i < body.len() {
        let c = body[i];
        if c == b'\n' || c == b'\r' {
            out.push(b'\n');
            if i + 1 < body.len() && (body[i + 1] == b'\n' || body[i + 1] == b'\r') && body[i + 1] != c {
                i += 1;
            }
        } else {
            out.push(c);
        }
        i += 1;
    }
    out
}

pub(crate) struct Lexed {
    pub(crate) toks: Vec<Tok>,
    pub(crate) comments: Vec<(u32, u32)>,
    pub(crate) ctok: Vec<u32>,
}

pub(crate) fn lex(src: &[u8], st: &mut Strs) -> R<Lexed> {
    let n = src.len();
    let mut toks: Vec<Tok> = Vec::with_capacity(n / 5 + 8);
    let mut comments = Vec::new();
    let mut ctok = Vec::new();
    let mut line: u32 = 1;
    let mut pos = 0usize;
    let mut cpos: u32 = 0;
    let ascii = src.is_ascii();
    let clen = |s: &[u8]| if ascii { s.len() as u32 } else { char_len(s) };
    while pos < n {
        let c = src[pos];
        let start = pos;
        if is_blank(c) {
            let mut j = pos + 1;
            while j < n && is_blank(src[j]) {
                j += 1;
            }
            let s = &src[pos..j];
            if s.iter().any(|&b| b == b'\n' || b == b'\r') {
                line += nl_count(s);
            }
            cpos += (j - pos) as u32;
            pos = j;
            continue;
        }
        let kind;
        let mut val = 0u32;
        let end;
        if c.is_ascii_alphabetic() || c == b'_' {
            let mut j = pos + 1;
            while j < n && is_word(src[j]) {
                j += 1;
            }
            kind = keyword(&src[pos..j]);
            end = j;
        } else if c == b'-' && pos + 1 < n && src[pos + 1] == b'-' {
            let mut j = pos + 2;
            let long = if j < n && src[j] == b'[' { opener(src, j) } else { None };
            if let Some(level) = long {
                match long_close(src, j + level + 2, level) {
                    Some(e) => j = e,
                    None => return Err(Fail::Syntax),
                }
            } else {
                while j < n && src[j] != b'\n' && src[j] != b'\r' {
                    j += 1;
                }
            }
            let s = &src[pos..j];
            comments.push((st.intern(s), line));
            ctok.push(toks.len() as u32);
            if long.is_some() {
                line += nl_count(s);
            }
            cpos += clen(s);
            pos = j;
            continue;
        } else if c == b'[' {
            if let Some(level) = opener(src, pos) {
                match long_close(src, pos + level + 2, level) {
                    Some(e) => end = e,
                    None => return Err(Fail::Syntax),
                }
                kind = STRING;
                val = st.intern(&long_value(&src[pos..end]));
            } else {
                if pos + 1 < n && src[pos + 1] == b'=' {
                    return Err(Fail::Syntax);
                }
                kind = O_LBRACKET;
                end = pos + 1;
            }
        } else if c.is_ascii_digit() || (c == b'.' && pos + 1 < n && src[pos + 1].is_ascii_digit()) {
            let mut j;
            if c == b'0' && pos + 1 < n && (src[pos + 1] == b'x' || src[pos + 1] == b'X') {
                j = pos + 2;
                while j < n {
                    let d = src[j];
                    if d == b'p' || d == b'P' {
                        j += 1;
                        if j < n && (src[j] == b'+' || src[j] == b'-') {
                            j += 1;
                        }
                    } else if is_hex(d) || d == b'.' {
                        j += 1;
                    } else {
                        break;
                    }
                }
            } else {
                j = if c == b'.' { pos + 2 } else { pos + 1 };
                while j < n {
                    let d = src[j];
                    if d == b'e' || d == b'E' {
                        j += 1;
                        if j < n && (src[j] == b'+' || src[j] == b'-') {
                            j += 1;
                        }
                    } else if is_hex(d) || d == b'.' {
                        j += 1;
                    } else {
                        break;
                    }
                }
            }
            if !number_ok(&src[pos..j]) {
                return Err(Fail::Syntax);
            }
            kind = NUMBER;
            end = j;
        } else if c == b'"' || c == b'\'' {
            let mut j = pos + 1;
            let mut escapes = false;
            loop {
                if j >= n {
                    return Err(Fail::Syntax);
                }
                let d = src[j];
                if d == c {
                    j += 1;
                    break;
                }
                if d == b'\n' || d == b'\r' {
                    return Err(Fail::Syntax);
                }
                if d == b'\\' {
                    escapes = true;
                    j += 1;
                    if j >= n {
                        return Err(Fail::Syntax);
                    }
                    let e = src[j];
                    if e == b'z' {
                        j += 1;
                        while j < n && is_blank(src[j]) {
                            j += 1;
                        }
                    } else if e == b'\r' || e == b'\n' {
                        j += 1;
                        if j < n && (src[j] == b'\r' || src[j] == b'\n') && src[j] != e {
                            j += 1;
                        }
                    } else {
                        j += 1;
                    }
                    continue;
                }
                j += 1;
            }
            end = j;
            kind = STRING;
            let body = &src[pos + 1..end - 1];
            val = if escapes { st.intern(&unescape(body)?) } else { st.intern(body) };
        } else {
            let at = |k: usize| if k < n { src[k] } else { 0 };
            let (k, l) = match (c, at(pos + 1), at(pos + 2)) {
                (b'.', b'.', b'.') => (O_DOTS, 3),
                (b'.', b'.', _) => (O_CONCAT, 2),
                (b'=', b'=', _) => (O_EQ, 2),
                (b'~', b'=', _) => (O_NE, 2),
                (b'<', b'=', _) => (O_LE, 2),
                (b'>', b'=', _) => (O_GE, 2),
                (b'<', b'<', _) => (O_SHL, 2),
                (b'>', b'>', _) => (O_SHR, 2),
                (b'/', b'/', _) => (O_IDIV, 2),
                (b':', b':', _) => (O_DBCOLON, 2),
                (b'+', _, _) => (O_ADD, 1),
                (b'-', _, _) => (O_SUB, 1),
                (b'*', _, _) => (O_MUL, 1),
                (b'/', _, _) => (O_DIV, 1),
                (b'%', _, _) => (O_MOD, 1),
                (b'^', _, _) => (O_POW, 1),
                (b'#', _, _) => (O_LEN, 1),
                (b'&', _, _) => (O_BAND, 1),
                (b'~', _, _) => (O_BXOR, 1),
                (b'|', _, _) => (O_BOR, 1),
                (b'<', _, _) => (O_LT, 1),
                (b'>', _, _) => (O_GT, 1),
                (b'=', _, _) => (O_ASSIGN, 1),
                (b'(', _, _) => (O_LPAREN, 1),
                (b')', _, _) => (O_RPAREN, 1),
                (b'{', _, _) => (O_LBRACE, 1),
                (b'}', _, _) => (O_RBRACE, 1),
                (b']', _, _) => (O_RBRACKET, 1),
                (b';', _, _) => (O_SEMI, 1),
                (b':', _, _) => (O_COLON, 1),
                (b',', _, _) => (O_COMMA, 1),
                (b'.', _, _) => (O_DOT, 1),
                (0xED, b1, b2) if b1 >= 0xA0 && !(0xDC80..=0xDCFF).contains(&(0xD000 | ((b1 as u32 & 0x3F) << 6) | (b2 as u32 & 0x3F))) => {
                    return Err(Fail::Refuse)
                }
                _ => return Err(Fail::Syntax),
            };
            kind = k;
            end = pos + l;
        }
        let s = &src[start..end];
        let sym = if kind <= STRING { st.intern(s) } else { 0 };
        toks.push(Tok { kind, line, cpos, sym, val });
        cpos += if kind == STRING { clen(s) } else { s.len() as u32 };
        if kind == STRING && s.iter().any(|&b| b == b'\n' || b == b'\r') {
            line += nl_count(s);
        }
        pos = end;
    }
    for _ in 0..3 {
        toks.push(Tok { kind: EOF, line, cpos, sym: 0, val: 0 });
    }
    Ok(Lexed { toks, comments, ctok })
}

enum Key {
    Pos,
    Name(u32),
    Expr(E),
}

struct FuncBody {
    params: Vec<u32>,
    vararg: bool,
    body: Block,
}

enum E {
    Name(u32, u32),
    Str { text: Option<u32>, value: u32, line: u32 },
    Num(u32, u32),
    Nil(u32),
    Bool(bool, u32),
    Vararg(u32),
    Index { base: Box<E>, key: Box<E>, dot: bool, line: u32 },
    Call { func: Box<E>, args: Vec<E>, method: Option<u32>, line: u32 },
    Func(Box<FuncBody>, u32),
    Unary { op: u8, operand: Box<E>, line: u32 },
    Binary { op: u8, left: Box<E>, right: Box<E>, line: u32 },
    Paren(Box<E>, u32),
    Table(Vec<(Key, E)>, u32),
}

impl E {
    fn line(&self) -> u32 {
        match self {
            E::Name(_, l) | E::Num(_, l) | E::Nil(l) | E::Bool(_, l) | E::Vararg(l) | E::Func(_, l) => *l,
            E::Paren(_, l) | E::Table(_, l) => *l,
            E::Str { line, .. } | E::Index { line, .. } | E::Call { line, .. } => *line,
            E::Unary { line, .. } | E::Binary { line, .. } => *line,
        }
    }
}

enum S {
    Local { names: Vec<u32>, attribs: Vec<Option<u32>>, values: Vec<E> },
    Assign { targets: Vec<E>, values: Vec<E> },
    Call(E),
    Function { name: u32, is_local: bool, f: Box<FuncBody> },
    If(Vec<(Option<E>, Block)>),
    While(E, Block),
    NumFor { var: u32, start: E, stop: E, step: Option<E>, body: Block },
    GenFor { names: Vec<u32>, exprs: Vec<E>, body: Block },
    Repeat(Block, E),
    Do(Block),
    Return(Vec<E>),
    Break,
    Goto(u32),
    Label(u32),
}

struct Stmt {
    k: S,
    line: u32,
    span: (u32, u32),
    lead: (u32, u32),
    inner: Vec<u32>,
    comment: Option<u32>,
}

struct Block {
    stmts: Vec<Stmt>,
    end: (u32, u32),
}

fn dismantle(mut es: Vec<E>, mut bs: Vec<Block>) {
    loop {
        if let Some(e) = es.pop() {
            match e {
                E::Index { base, key, .. } => {
                    es.push(*base);
                    es.push(*key);
                }
                E::Call { func, args, .. } => {
                    es.push(*func);
                    es.extend(args);
                }
                E::Func(f, _) => bs.push(f.body),
                E::Unary { operand, .. } => es.push(*operand),
                E::Binary { left, right, .. } => {
                    es.push(*left);
                    es.push(*right);
                }
                E::Paren(i, _) => es.push(*i),
                E::Table(fields, _) => {
                    for (k, v) in fields {
                        if let Key::Expr(x) = k {
                            es.push(x);
                        }
                        es.push(v);
                    }
                }
                _ => {}
            }
            continue;
        }
        if let Some(b) = bs.pop() {
            for s in b.stmts {
                match s.k {
                    S::Local { values, .. } | S::Return(values) => es.extend(values),
                    S::Assign { targets, values } => {
                        es.extend(targets);
                        es.extend(values);
                    }
                    S::Call(e) => es.push(e),
                    S::Function { f, .. } => bs.push(f.body),
                    S::If(br) => {
                        for (c, b) in br {
                            if let Some(c) = c {
                                es.push(c);
                            }
                            bs.push(b);
                        }
                    }
                    S::While(c, b) | S::Repeat(b, c) => {
                        es.push(c);
                        bs.push(b);
                    }
                    S::NumFor { start, stop, step, body, .. } => {
                        es.push(start);
                        es.push(stop);
                        if let Some(x) = step {
                            es.push(x);
                        }
                        bs.push(body);
                    }
                    S::GenFor { exprs, body, .. } => {
                        es.extend(exprs);
                        bs.push(body);
                    }
                    S::Do(b) => bs.push(b),
                    _ => {}
                }
            }
            continue;
        }
        break;
    }
}

fn depth(root: &Block) -> usize {
    enum N<'a> {
        E(&'a E),
        B(&'a Block),
    }
    let mut stack: Vec<(N, usize)> = vec![(N::B(root), 1)];
    let mut max = 0;
    while let Some((n, d)) = stack.pop() {
        max = max.max(d);
        let d = d + 1;
        match n {
            N::E(e) => match e {
                E::Index { base, key, .. } => {
                    stack.push((N::E(base), d));
                    stack.push((N::E(key), d));
                }
                E::Call { func, args, .. } => {
                    stack.push((N::E(func), d));
                    stack.extend(args.iter().map(|a| (N::E(a), d)));
                }
                E::Func(f, _) => stack.push((N::B(&f.body), d)),
                E::Unary { operand, .. } => stack.push((N::E(operand), d)),
                E::Binary { left, right, .. } => {
                    stack.push((N::E(left), d));
                    stack.push((N::E(right), d));
                }
                E::Paren(i, _) => stack.push((N::E(i), d)),
                E::Table(fields, _) => {
                    for (k, v) in fields {
                        if let Key::Expr(x) = k {
                            stack.push((N::E(x), d));
                        }
                        stack.push((N::E(v), d));
                    }
                }
                _ => {}
            },
            N::B(b) => {
                for s in &b.stmts {
                    let d2 = d + 1;
                    max = max.max(d);
                    match &s.k {
                        S::Local { values, .. } | S::Return(values) => {
                            stack.extend(values.iter().map(|x| (N::E(x), d2)))
                        }
                        S::Assign { targets, values } => {
                            stack.extend(targets.iter().map(|x| (N::E(x), d2)));
                            stack.extend(values.iter().map(|x| (N::E(x), d2)));
                        }
                        S::Call(e) => stack.push((N::E(e), d2)),
                        S::Function { f, .. } => stack.push((N::B(&f.body), d2)),
                        S::If(br) => {
                            for (c, b) in br {
                                if let Some(c) = c {
                                    stack.push((N::E(c), d2));
                                }
                                stack.push((N::B(b), d2));
                            }
                        }
                        S::While(c, b) | S::Repeat(b, c) => {
                            stack.push((N::E(c), d2));
                            stack.push((N::B(b), d2));
                        }
                        S::NumFor { start, stop, step, body, .. } => {
                            stack.push((N::E(start), d2));
                            stack.push((N::E(stop), d2));
                            if let Some(x) = step {
                                stack.push((N::E(x), d2));
                            }
                            stack.push((N::B(body), d2));
                        }
                        S::GenFor { exprs, body, .. } => {
                            stack.extend(exprs.iter().map(|x| (N::E(x), d2)));
                            stack.push((N::B(body), d2));
                        }
                        S::Do(b) => stack.push((N::B(b), d2)),
                        _ => {}
                    }
                }
            }
        }
    }
    max
}

#[derive(Clone, Copy, PartialEq)]
enum Var {
    Global,
    Local(Option<u32>),
}

struct FS {
    vararg: bool,
    actvar: Vec<(u32, Option<u32>)>,
    nactive: usize,
    vars: FxMap<u32, Vec<u32>>,
    upvals: FxMap<u32, Option<u32>>,
    blocks: Vec<(usize, bool, usize, usize)>,
    labels: Vec<(u32, u32, usize)>,
    gotos: Vec<(u32, u32, usize)>,
}

impl FS {
    fn new(vararg: bool) -> FS {
        FS {
            vararg,
            actvar: Vec::new(),
            nactive: 0,
            vars: FxMap::default(),
            upvals: FxMap::default(),
            blocks: Vec::new(),
            labels: Vec::new(),
            gotos: Vec::new(),
        }
    }
}

const BREAK_NAME: u32 = u32::MAX;

struct Parser<'a> {
    t: Vec<Tok>,
    i: usize,
    st: &'a mut Strs,
    ncomments: usize,
    ctok: Vec<u32>,
    ci: usize,
    level: u32,
    fss: Vec<FS>,
    inner: Vec<Vec<u32>>,
    pending: Vec<usize>,
    env: u32,
    s_const: u32,
    s_close: u32,
    s_self: u32,
    comment_lines: Vec<u32>,
}

#[inline]
fn block_end(k: u8) -> bool {
    matches!(k, K_ELSE | K_ELSEIF | K_END | K_UNTIL | EOF)
}

impl<'a> Parser<'a> {
    #[inline]
    fn k(&self) -> u8 {
        self.t[self.i].kind
    }
    #[inline]
    fn kat(&self, j: usize) -> u8 {
        self.t[j].kind
    }
    #[inline]
    fn line(&self) -> u32 {
        self.t[self.i].line
    }
    fn fs(&mut self) -> &mut FS {
        self.fss.last_mut().unwrap()
    }

    fn end_line(&self, i: usize) -> u32 {
        let t = &self.t[i];
        if t.kind == STRING {
            let s = self.st.get(t.sym);
            if s.iter().any(|&b| b == b'\n' || b == b'\r') {
                return t.line + nl_count(s);
            }
        }
        t.line
    }

    fn checknext(&mut self, k: u8) -> R<()> {
        if self.k() != k {
            return Err(Fail::Syntax);
        }
        self.i += 1;
        Ok(())
    }

    fn checkname(&mut self) -> R<u32> {
        let t = self.t[self.i];
        if t.kind != NAME {
            return Err(Fail::Syntax);
        }
        self.i += 1;
        Ok(t.sym)
    }

    fn take(&mut self, j: usize) -> (u32, u32) {
        let start = self.ci;
        while self.ci < self.ncomments && self.ctok[self.ci] as usize <= j {
            self.ci += 1;
        }
        (start as u32, (self.ci - start) as u32)
    }

    fn chunk(&mut self) -> R<Block> {
        let mut fs = FS::new(true);
        fs.upvals.insert(self.env, None);
        self.fss.push(fs);
        self.inner.push(Vec::new());
        self.enterblock(false);
        let body = self.statlist()?;
        if self.k() != EOF {
            dismantle(vec![], vec![body]);
            return Err(Fail::Syntax);
        }
        if let Err(e) = self.leaveblock() {
            dismantle(vec![], vec![body]);
            return Err(e);
        }
        Ok(body)
    }

    fn statlist(&mut self) -> R<Block> {
        let mut body = Block { stmts: Vec::new(), end: (0, 0) };
        let r = self.statlist_into(&mut body);
        match r {
            Ok(()) => Ok(body),
            Err(e) => {
                dismantle(vec![], vec![body]);
                Err(e)
            }
        }
    }

    fn statlist_into(&mut self, body: &mut Block) -> R<()> {
        if self.ci < self.ncomments && (self.ctok[self.ci] as usize) < self.i {
            let (a, n) = self.take(self.i - 1);
            self.inner.last_mut().unwrap().extend(a..a + n);
        }
        loop {
            let i = self.i;
            let kind = self.kat(i);
            if !self.pending.is_empty() && kind != O_SEMI && kind != O_DBCOLON {
                self.close_labels(kind)?;
            }
            if block_end(kind) {
                break;
            }
            let depth = 1 + self.pending.len() as u32;
            if kind == O_SEMI {
                if self.level + depth > LEVEL_LIMIT {
                    return Err(Fail::Syntax);
                }
                self.i = i + 1;
                continue;
            }
            let lead = if self.ci < self.ncomments && self.ctok[self.ci] as usize <= i { self.take(i) } else { (0, 0) };
            self.inner.push(Vec::new());
            self.level += depth;
            if self.level > LEVEL_LIMIT {
                return Err(Fail::Syntax);
            }
            let k = self.statement(kind)?;
            self.level -= depth;
            let mut inner = self.inner.pop().unwrap();
            let last = self.i - 1;
            let mut comment = None;
            if self.ci < self.ncomments {
                if self.ctok[self.ci] as usize <= last {
                    let (a, n) = self.take(last);
                    inner.extend(a..a + n);
                }
                if self.ci < self.ncomments {
                    let mut j = self.i;
                    while self.kat(j) == O_SEMI {
                        j += 1;
                    }
                    if self.ctok[self.ci] as usize <= j && self.comment_lines[self.ci] == self.end_line(last) {
                        comment = Some(self.ci as u32);
                        self.ci += 1;
                    }
                }
            }
            let lt = &self.t[last];
            let lend =
                lt.cpos + if lt.kind <= STRING { char_len(self.st.get(lt.sym)) } else { kind_text(lt.kind).len() as u32 };
            body.stmts.push(Stmt { k, line: self.t[i].line, span: (self.t[i].cpos, lend), lead, inner, comment });
            if kind == K_RETURN {
                break;
            }
        }
        if self.ci < self.ncomments && self.ctok[self.ci] as usize <= self.i {
            body.end = self.take(self.i);
        }
        Ok(())
    }

    fn statement(&mut self, kind: u8) -> R<S> {
        match kind {
            K_IF => self.if_stat(),
            K_WHILE => self.while_stat(),
            K_DO => {
                self.i += 1;
                let body = self.block()?;
                if self.k() != K_END {
                    dismantle(vec![], vec![body]);
                    return Err(Fail::Syntax);
                }
                self.i += 1;
                Ok(S::Do(body))
            }
            K_FOR => self.for_stat(),
            K_REPEAT => self.repeat_stat(),
            K_FUNCTION => self.function_stat(),
            K_LOCAL => self.local_stat(),
            O_DBCOLON => self.label_stat(),
            K_RETURN => self.return_stat(),
            K_BREAK => {
                let line = self.line();
                self.i += 1;
                let fs = self.fs();
                let n = fs.nactive;
                fs.gotos.push((BREAK_NAME, line, n));
                Ok(S::Break)
            }
            K_GOTO => {
                let line = self.line();
                self.i += 1;
                let name = self.checkname()?;
                let fs = self.fs();
                let n = fs.nactive;
                fs.gotos.push((name, line, n));
                let gi = fs.gotos.len() - 1;
                self.findlabel(gi)?;
                Ok(S::Goto(name))
            }
            _ => self.exprstat(),
        }
    }

    fn block(&mut self) -> R<Block> {
        self.enterblock(false);
        let body = self.statlist()?;
        if let Err(e) = self.leaveblock() {
            dismantle(vec![], vec![body]);
            return Err(e);
        }
        Ok(body)
    }

    fn enterblock(&mut self, isloop: bool) {
        let fs = self.fs();
        let e = (fs.nactive, isloop, fs.labels.len(), fs.gotos.len());
        fs.blocks.push(e);
    }

    fn leaveblock(&mut self) -> R<()> {
        let (nact, isloop, firstlabel, firstgoto) = *self.fs().blocks.last().unwrap();
        if isloop {
            let n = self.fs().nactive;
            self.findgotos(BREAK_NAME, n)?;
        }
        let fs = self.fs();
        fs.blocks.pop();
        if fs.nactive > nact {
            for idx in (nact..fs.nactive).rev() {
                let name = fs.actvar[idx].0;
                let stack = fs.vars.get_mut(&name).unwrap();
                stack.pop();
                if stack.is_empty() {
                    fs.vars.remove(&name);
                }
            }
            fs.actvar.truncate(nact);
            fs.nactive = nact;
        }
        fs.labels.truncate(firstlabel);
        if fs.gotos.len() > firstgoto {
            if fs.blocks.is_empty() {
                return Err(Fail::Syntax);
            }
            let mut i = firstgoto;
            while i < self.fs().gotos.len() {
                let fs = self.fs();
                if fs.gotos[i].2 > nact {
                    fs.gotos[i].2 = nact;
                }
                if !self.findlabel(i)? {
                    i += 1;
                }
            }
        }
        Ok(())
    }

    fn findlabel(&mut self, gi: usize) -> R<bool> {
        let fs = self.fs();
        let name = fs.gotos[gi].0;
        let first = fs.blocks.last().unwrap().2;
        for k in first..fs.labels.len() {
            if fs.labels[k].0 == name {
                if fs.gotos[gi].2 < fs.labels[k].2 {
                    return Err(Fail::Syntax);
                }
                fs.gotos.remove(gi);
                return Ok(true);
            }
        }
        Ok(false)
    }

    fn findgotos(&mut self, name: u32, nact: usize) -> R<()> {
        let fs = self.fs();
        let mut i = fs.blocks.last().unwrap().3;
        while i < fs.gotos.len() {
            if fs.gotos[i].0 == name {
                if fs.gotos[i].2 < nact {
                    return Err(Fail::Syntax);
                }
                fs.gotos.remove(i);
            } else {
                i += 1;
            }
        }
        Ok(())
    }

    fn new_localvar(&mut self, name: u32) -> R<()> {
        let fs = self.fs();
        if fs.actvar.len() >= MAX_LOCALS {
            return Err(Fail::Syntax);
        }
        fs.actvar.push((name, None));
        Ok(())
    }

    fn adjustlocalvars(&mut self, n: usize) {
        let fs = self.fs();
        for idx in fs.nactive..fs.nactive + n {
            let name = fs.actvar[idx].0;
            fs.vars.entry(name).or_default().push(idx as u32);
        }
        fs.nactive += n;
    }

    fn resolve(&mut self, f: usize, name: u32) -> R<Var> {
        let fs = &self.fss[f];
        if let Some(stack) = fs.vars.get(&name) {
            if let Some(&top) = stack.last() {
                return Ok(Var::Local(fs.actvar[top as usize].1));
            }
        }
        if let Some(&v) = fs.upvals.get(&name) {
            return Ok(Var::Local(v));
        }
        if f == 0 {
            return Ok(Var::Global);
        }
        let v = self.resolve(f - 1, name)?;
        let a = match v {
            Var::Global => return Ok(Var::Global),
            Var::Local(a) => a,
        };
        let fs = &mut self.fss[f];
        if fs.upvals.len() >= MAX_UPVALUES {
            return Err(Fail::Syntax);
        }
        fs.upvals.insert(name, a);
        Ok(v)
    }

    fn singlevar(&mut self, name: u32) -> R<()> {
        let f = self.fss.len() - 1;
        if !self.fss[f].vars.contains_key(&name) && self.resolve(f, name)? == Var::Global {
            self.resolve(f, self.env)?;
        }
        Ok(())
    }

    fn check_assignable(&mut self, name: u32) -> R<()> {
        let fs = self.fss.last().unwrap();
        let var = match fs.vars.get(&name) {
            Some(stack) if !stack.is_empty() => Some(fs.actvar[*stack.last().unwrap() as usize].1),
            _ => fs.upvals.get(&name).copied(),
        };
        if let Some(Some(_)) = var {
            return Err(Fail::Syntax);
        }
        Ok(())
    }

    fn if_stat(&mut self) -> R<S> {
        let mut branches: Vec<(Option<E>, Block)> = Vec::new();
        let r = self.if_branches(&mut branches);
        if let Err(e) = r {
            let mut es = vec![];
            let mut bs = vec![];
            for (c, b) in branches {
                if let Some(c) = c {
                    es.push(c);
                }
                bs.push(b);
            }
            dismantle(es, bs);
            return Err(e);
        }
        Ok(S::If(branches))
    }

    fn if_branches(&mut self, branches: &mut Vec<(Option<E>, Block)>) -> R<()> {
        loop {
            self.i += 1;
            let cond = self.subexpr(0)?;
            if self.k() != K_THEN {
                dismantle(vec![cond], vec![]);
                return Err(Fail::Syntax);
            }
            self.i += 1;
            let b = match self.block() {
                Ok(b) => b,
                Err(e) => {
                    dismantle(vec![cond], vec![]);
                    return Err(e);
                }
            };
            branches.push((Some(cond), b));
            if self.k() != K_ELSEIF {
                break;
            }
        }
        if self.k() == K_ELSE {
            self.i += 1;
            let b = self.block()?;
            branches.push((None, b));
        }
        self.checknext(K_END)
    }

    fn while_stat(&mut self) -> R<S> {
        self.i += 1;
        let cond = self.subexpr(0)?;
        self.enterblock(true);
        if self.k() != K_DO {
            dismantle(vec![cond], vec![]);
            return Err(Fail::Syntax);
        }
        self.i += 1;
        let body = match self.block() {
            Ok(b) => b,
            Err(e) => {
                dismantle(vec![cond], vec![]);
                return Err(e);
            }
        };
        if self.k() != K_END {
            dismantle(vec![cond], vec![body]);
            return Err(Fail::Syntax);
        }
        self.i += 1;
        if let Err(e) = self.leaveblock() {
            dismantle(vec![cond], vec![body]);
            return Err(e);
        }
        Ok(S::While(cond, body))
    }

    fn repeat_stat(&mut self) -> R<S> {
        self.i += 1;
        self.enterblock(true);
        self.enterblock(false);
        let body = self.statlist()?;
        if self.k() != K_UNTIL {
            dismantle(vec![], vec![body]);
            return Err(Fail::Syntax);
        }
        self.i += 1;
        let cond = match self.subexpr(0) {
            Ok(c) => c,
            Err(e) => {
                dismantle(vec![], vec![body]);
                return Err(e);
            }
        };
        let r = self.leaveblock().and_then(|_| self.leaveblock());
        if let Err(e) = r {
            dismantle(vec![cond], vec![body]);
            return Err(e);
        }
        Ok(S::Repeat(body, cond))
    }

    fn for_stat(&mut self) -> R<S> {
        self.i += 1;
        self.enterblock(true);
        let name = self.checkname()?;
        let kind = self.k();
        let mut es: Vec<E> = Vec::new();
        let r = if kind == O_ASSIGN {
            self.for_num(name, &mut es)
        } else if kind == O_COMMA || kind == K_IN {
            self.for_gen(name, &mut es)
        } else {
            Err(Fail::Syntax)
        };
        let stmt = match r {
            Ok(s) => s,
            Err(e) => {
                dismantle(es, vec![]);
                return Err(e);
            }
        };
        let r = self.checknext(K_END).and_then(|_| self.leaveblock());
        if let Err(e) = r {
            dismantle_stmt(stmt);
            return Err(e);
        }
        Ok(stmt)
    }

    fn hidden(&mut self, names: [&[u8]; 3]) -> R<()> {
        for h in names {
            let s = self.st.intern(h);
            self.new_localvar(s)?;
        }
        Ok(())
    }

    fn for_num(&mut self, name: u32, es: &mut Vec<E>) -> R<S> {
        self.hidden([b"(for index)", b"(for limit)", b"(for step)"])?;
        self.new_localvar(name)?;
        self.i += 1;
        es.push(self.subexpr(0)?);
        self.checknext(O_COMMA)?;
        es.push(self.subexpr(0)?);
        let mut has_step = false;
        if self.k() == O_COMMA {
            self.i += 1;
            es.push(self.subexpr(0)?);
            has_step = true;
        }
        let body = self.forbody(1)?;
        let step = if has_step { es.pop() } else { None };
        let stop = es.pop().unwrap();
        let start = es.pop().unwrap();
        Ok(S::NumFor { var: name, start, stop, step, body })
    }

    fn for_gen(&mut self, name: u32, es: &mut Vec<E>) -> R<S> {
        self.hidden([b"(for generator)", b"(for state)", b"(for control)"])?;
        self.new_localvar(name)?;
        let mut names = vec![name];
        while self.k() == O_COMMA {
            self.i += 1;
            let n = self.checkname()?;
            names.push(n);
            self.new_localvar(n)?;
        }
        self.checknext(K_IN)?;
        self.explist_into(es)?;
        let body = self.forbody(names.len())?;
        let exprs = std::mem::take(es);
        Ok(S::GenFor { names, exprs, body })
    }

    fn forbody(&mut self, nvars: usize) -> R<Block> {
        self.adjustlocalvars(3);
        self.checknext(K_DO)?;
        self.enterblock(false);
        self.adjustlocalvars(nvars);
        let body = self.block()?;
        if let Err(e) = self.leaveblock() {
            dismantle(vec![], vec![body]);
            return Err(e);
        }
        Ok(body)
    }

    fn function_stat(&mut self) -> R<S> {
        self.i += 1;
        let name = self.checkname()?;
        self.singlevar(name)?;
        let mut full = self.st.get(name).to_vec();
        let mut is_method = false;
        while self.k() == O_DOT {
            self.i += 1;
            let n = self.checkname()?;
            full.push(b'.');
            full.extend_from_slice(self.st.get(n));
        }
        if self.k() == O_COLON {
            self.i += 1;
            let n = self.checkname()?;
            full.push(b':');
            full.extend_from_slice(self.st.get(n));
            is_method = true;
        }
        let f = self.funcbody(is_method)?;
        let full = self.st.intern(&full);
        if full == name {
            if let Err(e) = self.check_assignable(name) {
                dismantle(vec![], vec![f.body]);
                return Err(e);
            }
        }
        Ok(S::Function { name: full, is_local: false, f: Box::new(f) })
    }

    fn local_stat(&mut self) -> R<S> {
        self.i += 1;
        if self.k() == K_FUNCTION {
            self.i += 1;
            let name = self.checkname()?;
            self.new_localvar(name)?;
            self.adjustlocalvars(1);
            let f = self.funcbody(false)?;
            return Ok(S::Function { name, is_local: true, f: Box::new(f) });
        }
        let mut names = Vec::new();
        let mut attribs = Vec::new();
        let mut close = false;
        loop {
            let name = self.checkname()?;
            self.new_localvar(name)?;
            let mut attrib = None;
            if self.k() == O_LT {
                self.i += 1;
                let a = self.checkname()?;
                self.checknext(O_GT)?;
                if a != self.s_const && a != self.s_close {
                    return Err(Fail::Syntax);
                }
                if a == self.s_close {
                    if close {
                        return Err(Fail::Syntax);
                    }
                    close = true;
                }
                self.fs().actvar.last_mut().unwrap().1 = Some(a);
                attrib = Some(a);
            }
            names.push(name);
            attribs.push(attrib);
            if self.k() != O_COMMA {
                break;
            }
            self.i += 1;
        }
        let mut values = Vec::new();
        if self.k() == O_ASSIGN {
            self.i += 1;
            if let Err(e) = self.explist_into(&mut values) {
                dismantle(values, vec![]);
                return Err(e);
            }
        }
        self.adjustlocalvars(names.len());
        Ok(S::Local { names, attribs, values })
    }

    fn label_stat(&mut self) -> R<S> {
        let line = self.line();
        self.i += 1;
        let name = self.checkname()?;
        let fs = self.fs();
        let first = fs.blocks.last().unwrap().2;
        if fs.labels[first..].iter().any(|lb| lb.0 == name) {
            return Err(Fail::Syntax);
        }
        self.checknext(O_DBCOLON)?;
        let fs = self.fs();
        let n = fs.nactive;
        fs.labels.push((name, line, n));
        let idx = fs.labels.len() - 1;
        self.pending.push(idx);
        Ok(S::Label(name))
    }

    fn close_labels(&mut self, kind: u8) -> R<()> {
        while let Some(idx) = self.pending.pop() {
            let fs = self.fs();
            if matches!(kind, K_ELSE | K_ELSEIF | K_END | EOF) {
                fs.labels[idx].2 = fs.blocks.last().unwrap().0;
            }
            let (name, _, nact) = fs.labels[idx];
            self.findgotos(name, nact)?;
        }
        Ok(())
    }

    fn return_stat(&mut self) -> R<S> {
        self.i += 1;
        let kind = self.k();
        let mut values = Vec::new();
        if !(block_end(kind) || kind == O_SEMI) {
            if let Err(e) = self.explist_into(&mut values) {
                dismantle(values, vec![]);
                return Err(e);
            }
        }
        if self.k() == O_SEMI {
            self.i += 1;
        }
        Ok(S::Return(values))
    }

    fn exprstat(&mut self) -> R<S> {
        let e = self.suffixedexp()?;
        let kind = self.k();
        if kind == O_ASSIGN || kind == O_COMMA {
            let mut targets = vec![e];
            let r = self.assignment(&mut targets);
            match r {
                Ok(values) => Ok(S::Assign { targets, values }),
                Err(x) => {
                    dismantle(targets, vec![]);
                    Err(x)
                }
            }
        } else if matches!(e, E::Call { .. }) {
            Ok(S::Call(e))
        } else {
            dismantle(vec![e], vec![]);
            Err(Fail::Syntax)
        }
    }

    fn assignment(&mut self, targets: &mut Vec<E>) -> R<Vec<E>> {
        self.check_target(0, targets)?;
        while self.k() == O_COMMA {
            self.i += 1;
            let e = self.suffixedexp()?;
            let over = targets.len() as u32 + self.level > LEVEL_LIMIT;
            targets.push(e);
            if over {
                return Err(Fail::Syntax);
            }
            self.check_target(targets.len() - 1, targets)?;
        }
        self.checknext(O_ASSIGN)?;
        let mut values = Vec::new();
        if let Err(x) = self.explist_into(&mut values) {
            dismantle(values, vec![]);
            return Err(x);
        }
        Ok(values)
    }

    fn check_target(&mut self, k: usize, targets: &[E]) -> R<()> {
        match &targets[k] {
            E::Name(n, _) => {
                let n = *n;
                self.check_assignable(n)
            }
            E::Index { .. } => Ok(()),
            _ => Err(Fail::Syntax),
        }
    }

    fn explist_into(&mut self, out: &mut Vec<E>) -> R<()> {
        out.push(self.subexpr(0)?);
        while self.k() == O_COMMA {
            self.i += 1;
            out.push(self.subexpr(0)?);
        }
        Ok(())
    }

    fn subexpr(&mut self, limit: u8) -> R<E> {
        self.level += 1;
        if self.level > LEVEL_LIMIT {
            return Err(Fail::Syntax);
        }
        let i = self.i;
        let kind = self.kat(i);
        let mut e = if matches!(kind, K_NOT | O_SUB | O_LEN | O_BXOR) {
            self.i = i + 1;
            let operand = self.subexpr(UNARY_PRIORITY)?;
            E::Unary { op: kind, operand: Box::new(operand), line: self.t[i].line }
        } else {
            self.simpleexp()?
        };
        loop {
            let op = self.k();
            let p = match binary_priority(op) {
                Some(p) if p.0 > limit => p,
                _ => break,
            };
            self.i += 1;
            let right = match self.subexpr(p.1) {
                Ok(r) => r,
                Err(x) => {
                    dismantle(vec![e], vec![]);
                    return Err(x);
                }
            };
            let line = e.line();
            e = E::Binary { op, left: Box::new(e), right: Box::new(right), line };
        }
        self.level -= 1;
        Ok(e)
    }

    fn simpleexp(&mut self) -> R<E> {
        let i = self.i;
        let t = self.t[i];
        match t.kind {
            NAME | O_LPAREN => self.suffixedexp(),
            NUMBER => {
                self.i = i + 1;
                Ok(E::Num(t.sym, t.line))
            }
            STRING => {
                self.i = i + 1;
                Ok(E::Str { text: Some(t.sym), value: t.val, line: t.line })
            }
            K_NIL => {
                self.i = i + 1;
                Ok(E::Nil(t.line))
            }
            K_TRUE | K_FALSE => {
                self.i = i + 1;
                Ok(E::Bool(t.kind == K_TRUE, t.line))
            }
            O_DOTS => {
                if !self.fss.last().unwrap().vararg {
                    return Err(Fail::Syntax);
                }
                self.i = i + 1;
                Ok(E::Vararg(t.line))
            }
            O_LBRACE => self.table(),
            K_FUNCTION => {
                self.i = i + 1;
                let f = self.funcbody(false)?;
                Ok(E::Func(Box::new(f), t.line))
            }
            _ => self.suffixedexp(),
        }
    }

    fn suffixedexp(&mut self) -> R<E> {
        let i = self.i;
        let t = self.t[i];
        let line = t.line;
        let mut e = match t.kind {
            NAME => {
                self.i = i + 1;
                self.singlevar(t.sym)?;
                E::Name(t.sym, line)
            }
            O_LPAREN => {
                self.i = i + 1;
                let inner = self.subexpr(0)?;
                if self.k() != O_RPAREN {
                    dismantle(vec![inner], vec![]);
                    return Err(Fail::Syntax);
                }
                self.i += 1;
                E::Paren(Box::new(inner), line)
            }
            _ => return Err(Fail::Syntax),
        };
        loop {
            let (x, more) = self.suffix(e, line)?;
            e = x;
            if !more {
                return Ok(e);
            }
        }
    }

    fn suffix(&mut self, e: E, line: u32) -> R<(E, bool)> {
        match self.k() {
            O_DOT => {
                self.i += 1;
                let j = self.i;
                let name = match self.checkname() {
                    Ok(n) => n,
                    Err(x) => {
                        dismantle(vec![e], vec![]);
                        return Err(x);
                    }
                };
                let mut q = Vec::with_capacity(self.st.get(name).len() + 2);
                q.push(b'"');
                q.extend_from_slice(self.st.get(name));
                q.push(b'"');
                let text = self.st.intern(&q);
                let key = E::Str { text: Some(text), value: name, line: self.t[j].line };
                Ok((E::Index { base: Box::new(e), key: Box::new(key), dot: true, line }, true))
            }
            O_LBRACKET => {
                self.i += 1;
                let key = match self.subexpr(0) {
                    Ok(k) => k,
                    Err(x) => {
                        dismantle(vec![e], vec![]);
                        return Err(x);
                    }
                };
                if self.k() != O_RBRACKET {
                    dismantle(vec![e, key], vec![]);
                    return Err(Fail::Syntax);
                }
                self.i += 1;
                Ok((E::Index { base: Box::new(e), key: Box::new(key), dot: false, line }, true))
            }
            O_COLON => {
                self.i += 1;
                let name = match self.checkname() {
                    Ok(n) => n,
                    Err(x) => {
                        dismantle(vec![e], vec![]);
                        return Err(x);
                    }
                };
                let mut args = Vec::new();
                if let Err(x) = self.funcargs(&mut args) {
                    args.push(e);
                    dismantle(args, vec![]);
                    return Err(x);
                }
                Ok((E::Call { func: Box::new(e), args, method: Some(name), line }, true))
            }
            O_LPAREN | STRING | O_LBRACE => {
                let mut args = Vec::new();
                if let Err(x) = self.funcargs(&mut args) {
                    args.push(e);
                    dismantle(args, vec![]);
                    return Err(x);
                }
                Ok((E::Call { func: Box::new(e), args, method: None, line }, true))
            }
            _ => Ok((e, false)),
        }
    }

    fn funcargs(&mut self, args: &mut Vec<E>) -> R<()> {
        let i = self.i;
        let t = self.t[i];
        match t.kind {
            O_LPAREN => {
                self.i = i + 1;
                if self.kat(i + 1) != O_RPAREN {
                    self.explist_into(args)?;
                }
                self.checknext(O_RPAREN)
            }
            STRING => {
                self.i = i + 1;
                args.push(E::Str { text: Some(t.sym), value: t.val, line: t.line });
                Ok(())
            }
            O_LBRACE => {
                args.push(self.table()?);
                Ok(())
            }
            _ => Err(Fail::Syntax),
        }
    }

    fn table(&mut self) -> R<E> {
        let line = self.line();
        self.i += 1;
        let mut fields: Vec<(Key, E)> = Vec::new();
        let r = self.fields(&mut fields);
        if let Err(x) = r {
            dismantle(vec![E::Table(fields, 0)], vec![]);
            return Err(x);
        }
        Ok(E::Table(fields, line))
    }

    fn fields(&mut self, fields: &mut Vec<(Key, E)>) -> R<()> {
        while self.k() != O_RBRACE {
            let kind = self.k();
            if kind == NAME && self.kat(self.i + 1) == O_ASSIGN {
                let name = self.t[self.i].sym;
                self.i += 2;
                let v = self.subexpr(0)?;
                fields.push((Key::Name(name), v));
            } else if kind == O_LBRACKET {
                self.i += 1;
                let key = self.subexpr(0)?;
                if self.k() != O_RBRACKET || self.kat(self.i + 1) != O_ASSIGN {
                    dismantle(vec![key], vec![]);
                    return Err(Fail::Syntax);
                }
                self.i += 2;
                let v = match self.subexpr(0) {
                    Ok(v) => v,
                    Err(x) => {
                        dismantle(vec![key], vec![]);
                        return Err(x);
                    }
                };
                fields.push((Key::Expr(key), v));
            } else {
                let v = self.subexpr(0)?;
                fields.push((Key::Pos, v));
            }
            let kind = self.k();
            if kind != O_COMMA && kind != O_SEMI {
                break;
            }
            self.i += 1;
        }
        self.checknext(O_RBRACE)
    }

    fn funcbody(&mut self, is_method: bool) -> R<FuncBody> {
        self.fss.push(FS::new(false));
        self.enterblock(false);
        if is_method {
            self.new_localvar(self.s_self)?;
            self.adjustlocalvars(1);
        }
        self.checknext(O_LPAREN)?;
        let mut params = Vec::new();
        let mut vararg = false;
        if self.k() != O_RPAREN {
            loop {
                let t = self.t[self.i];
                if t.kind == NAME {
                    params.push(t.sym);
                    self.i += 1;
                    self.new_localvar(t.sym)?;
                } else if t.kind == O_DOTS {
                    self.i += 1;
                    vararg = true;
                } else {
                    return Err(Fail::Syntax);
                }
                if vararg || self.k() != O_COMMA {
                    break;
                }
                self.i += 1;
            }
        }
        self.adjustlocalvars(params.len());
        self.fs().vararg = vararg;
        self.checknext(O_RPAREN)?;
        let body = self.statlist()?;
        let r = self.checknext(K_END).and_then(|_| self.leaveblock());
        if let Err(x) = r {
            dismantle(vec![], vec![body]);
            return Err(x);
        }
        self.fss.pop();
        Ok(FuncBody { params, vararg, body })
    }
}

fn dismantle_stmt(s: S) {
    let st = Stmt { k: s, line: 0, span: (0, 0), lead: (0, 0), inner: vec![], comment: None };
    dismantle(vec![], vec![Block { stmts: vec![st], end: (0, 0) }]);
}

struct Tree {
    body: Block,
    comments: Vec<(u32, u32)>,
}

fn parse(src: &[u8], st: &mut Strs) -> R<Tree> {
    let lx = lex(src, st)?;
    let env = st.intern(b"_ENV");
    let s_const = st.intern(b"const");
    let s_close = st.intern(b"close");
    let s_self = st.intern(b"self");
    let comment_lines: Vec<u32> = lx.comments.iter().map(|c| c.1).collect();
    let mut p = Parser {
        t: lx.toks,
        i: 0,
        st,
        ncomments: lx.comments.len(),
        ctok: lx.ctok,
        ci: 0,
        level: 1,
        fss: Vec::new(),
        inner: Vec::new(),
        pending: Vec::new(),
        env,
        s_const,
        s_close,
        s_self,
        comment_lines,
    };
    let body = p.chunk()?;
    Ok(Tree { body, comments: lx.comments })
}


use crate::ir::{BlockId, EOp, ExprId, Ir, SOp, Stmt as IrStmt, StmtId, StrId, Unit, Val};
use std::collections::HashSet;

fn lnum(txt: &[u8]) -> Option<i64> {
    if txt.len() >= 2 && txt[0] == b'0' && (txt[1] == b'x' || txt[1] == b'X') {
        if txt.iter().any(|&b| b == b'.' || b == b'p' || b == b'P') {
            return None;
        }
        let mut v: u64 = 0;
        for &b in &txt[2..] {
            let d = (b as char).to_digit(16)? as u64;
            v = v.wrapping_mul(16).wrapping_add(d);
        }
        return Some(v as i64);
    }
    if !txt.is_empty() && txt.iter().all(|b| b.is_ascii_digit()) {
        let mut i = 0;
        while i + 1 < txt.len() && txt[i] == b'0' {
            i += 1;
        }
        let digits = &txt[i..];
        if digits.len() <= 19 {
            let mut v: u128 = 0;
            for &b in digits {
                v = v * 10 + (b - b'0') as u128;
            }
            if v < (1u128 << 63) {
                return Some(v as i64);
            }
        }
    }
    None
}

fn lx(ir: &mut Ir, st: &Strs, e: &E) -> Result<ExprId, ()> {
    match e {
        E::Name(sym, _) => {
            let s = ir.intern(st.get(*sym));
            Ok(ir.add_expr(EOp::Name, Vec::new(), Some(s), Val::None, None))
        }
        E::Str { value, .. } => {
            let s = ir.intern(st.get(*value));
            Ok(ir.add_expr(EOp::Str, Vec::new(), None, Val::Str(s), None))
        }
        E::Num(t, _) => match lnum(st.get(*t)) {
            Some(v) => Ok(ir.add_expr(EOp::Int, Vec::new(), None, Val::Int(v), None)),
            None => Ok(ir.add_expr(EOp::Other, Vec::new(), None, Val::None, None)),
        },
        E::Nil(_) | E::Vararg(_) => Ok(ir.add_expr(EOp::Other, Vec::new(), None, Val::None, None)),
        E::Bool(b, _) => Ok(ir.add_expr(EOp::Bool, Vec::new(), None, Val::Bool(*b), None)),
        E::Index { base, key, .. } => {
            let b = lx(ir, st, base)?;
            let k = lx(ir, st, key)?;
            Ok(ir.add_expr(EOp::Other, vec![b, k], None, Val::None, None))
        }
        E::Call { func, args, method, .. } => {
            if method.is_none() {
                if let E::Name(sym, _) = &**func {
                    let mut kids = Vec::with_capacity(args.len());
                    for a in args {
                        kids.push(lx(ir, st, a)?);
                    }
                    let n = ir.intern(st.get(*sym));
                    return Ok(ir.add_expr(EOp::Call, kids, Some(n), Val::None, None));
                }
            }
            let mut kids = Vec::with_capacity(args.len() + 1);
            kids.push(lx(ir, st, func)?);
            for a in args {
                kids.push(lx(ir, st, a)?);
            }
            Ok(ir.add_expr(EOp::Other, kids, None, Val::None, None))
        }
        E::Func(f, _) => {
            let body = lblock(ir, st, &f.body)?;
            Ok(ir.add_expr(EOp::Func, Vec::new(), None, Val::None, Some(body)))
        }
        E::Unary { op, operand, .. } => {
            let k = lx(ir, st, operand)?;
            let (eop, txt): (EOp, &'static [u8]) = match *op {
                K_NOT => (EOp::Not, b"not"),
                O_SUB => (EOp::Other, b"-"),
                O_LEN => (EOp::Other, b"#"),
                O_BXOR => (EOp::Other, b"~"),
                _ => return Err(()),
            };
            let n = ir.intern(txt);
            Ok(ir.add_expr(eop, vec![k], Some(n), Val::None, None))
        }
        E::Binary { op, left, right, .. } => {
            let l = lx(ir, st, left)?;
            let r = lx(ir, st, right)?;
            let (eop, txt): (EOp, &'static str) = match *op {
                K_AND => (EOp::And, "and"),
                K_OR => (EOp::Or, "or"),
                O_EQ => (EOp::Eq, "=="),
                O_NE => (EOp::Ne, "!="),
                O_LT => (EOp::Lt, "<"),
                O_LE => (EOp::Le, "<="),
                O_GT => (EOp::Gt, ">"),
                O_GE => (EOp::Ge, ">="),
                other => (EOp::Other, kind_text(other)),
            };
            let n = ir.intern(txt.as_bytes());
            Ok(ir.add_expr(eop, vec![l, r], Some(n), Val::None, None))
        }
        E::Paren(inner, _) => lx(ir, st, inner),
        E::Table(fields, _) => {
            let mut kids = Vec::new();
            for (k, v) in fields {
                if let Key::Expr(x) = k {
                    kids.push(lx(ir, st, x)?);
                }
                kids.push(lx(ir, st, v)?);
            }
            Ok(ir.add_expr(EOp::Other, kids, None, Val::None, None))
        }
    }
}

fn lblock(ir: &mut Ir, st: &Strs, block: &Block) -> Result<BlockId, ()> {
    let mut ids = Vec::with_capacity(block.stmts.len());
    for s in &block.stmts {
        ids.push(ls(ir, st, s)?);
    }
    Ok(ir.add_block(ids))
}

fn ls(ir: &mut Ir, st: &Strs, s: &Stmt) -> Result<StmtId, ()> {
    let line = s.line;
    let sid = match &s.k {
        S::Local { names, values, .. } => {
            if names.len() == 1 && values.len() == 1 {
                let v = lx(ir, st, &values[0])?;
                let name = ir.intern(st.get(names[0]));
                ir.add_stmt(IrStmt {
                    op: SOp::Local,
                    exprs: vec![v],
                    branches: Vec::new(),
                    body: None,
                    name: Some(name),
                    line,
                    flat: Vec::new(),
                })
            } else {
                let mut exprs = Vec::with_capacity(values.len());
                for v in values {
                    exprs.push(lx(ir, st, v)?);
                }
                ir.add_stmt(IrStmt {
                    op: SOp::Other,
                    exprs,
                    branches: Vec::new(),
                    body: None,
                    name: None,
                    line,
                    flat: Vec::new(),
                })
            }
        }
        S::Assign { targets, values } => {
            if targets.len() == 1 && values.len() == 1 {
                if let E::Name(sym, _) = &targets[0] {
                    let v = lx(ir, st, &values[0])?;
                    let name = ir.intern(st.get(*sym));
                    ir.add_stmt(IrStmt {
                        op: SOp::Set,
                        exprs: vec![v],
                        branches: Vec::new(),
                        body: None,
                        name: Some(name),
                        line,
                        flat: Vec::new(),
                    })
                } else {
                    let mut exprs = Vec::with_capacity(2);
                    exprs.push(lx(ir, st, &targets[0])?);
                    exprs.push(lx(ir, st, &values[0])?);
                    ir.add_stmt(IrStmt {
                        op: SOp::Other,
                        exprs,
                        branches: Vec::new(),
                        body: None,
                        name: None,
                        line,
                        flat: Vec::new(),
                    })
                }
            } else {
                let mut exprs = Vec::with_capacity(targets.len() + values.len());
                for t in targets {
                    exprs.push(lx(ir, st, t)?);
                }
                for v in values {
                    exprs.push(lx(ir, st, v)?);
                }
                ir.add_stmt(IrStmt {
                    op: SOp::Other,
                    exprs,
                    branches: Vec::new(),
                    body: None,
                    name: None,
                    line,
                    flat: Vec::new(),
                })
            }
        }
        S::Call(e) => {
            let c = lx(ir, st, e)?;
            ir.add_stmt(IrStmt {
                op: SOp::Call,
                exprs: vec![c],
                branches: Vec::new(),
                body: None,
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::Function { .. } => ir.add_stmt(IrStmt {
            op: SOp::Def,
            exprs: Vec::new(),
            branches: Vec::new(),
            body: None,
            name: None,
            line,
            flat: Vec::new(),
        }),
        S::If(br) => {
            let mut branches = Vec::with_capacity(br.len());
            for (cond, block) in br {
                let c = match cond {
                    Some(e) => Some(lx(ir, st, e)?),
                    None => None,
                };
                let b = lblock(ir, st, block)?;
                branches.push((c, b));
            }
            ir.add_stmt(IrStmt {
                op: SOp::If,
                exprs: Vec::new(),
                branches,
                body: None,
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::While(c, b) => {
            let c = lx(ir, st, c)?;
            let b = lblock(ir, st, b)?;
            ir.add_stmt(IrStmt {
                op: SOp::Loop,
                exprs: vec![c],
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::NumFor { start, stop, step, body, .. } => {
            let mut exprs = Vec::new();
            exprs.push(lx(ir, st, start)?);
            exprs.push(lx(ir, st, stop)?);
            if let Some(x) = step {
                exprs.push(lx(ir, st, x)?);
            }
            let b = lblock(ir, st, body)?;
            ir.add_stmt(IrStmt {
                op: SOp::Loop,
                exprs,
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::GenFor { exprs, body, .. } => {
            let mut es = Vec::with_capacity(exprs.len());
            for e in exprs {
                es.push(lx(ir, st, e)?);
            }
            let b = lblock(ir, st, body)?;
            ir.add_stmt(IrStmt {
                op: SOp::Loop,
                exprs: es,
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::Repeat(b, c) => {
            let c = lx(ir, st, c)?;
            let b = lblock(ir, st, b)?;
            ir.add_stmt(IrStmt {
                op: SOp::Loop,
                exprs: vec![c],
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::Do(b) => {
            let b = lblock(ir, st, b)?;
            ir.add_stmt(IrStmt {
                op: SOp::Loop,
                exprs: Vec::new(),
                branches: Vec::new(),
                body: Some(b),
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::Return(values) => {
            let mut exprs = Vec::with_capacity(values.len());
            for v in values {
                exprs.push(lx(ir, st, v)?);
            }
            ir.add_stmt(IrStmt {
                op: SOp::Return,
                exprs,
                branches: Vec::new(),
                body: None,
                name: None,
                line,
                flat: Vec::new(),
            })
        }
        S::Break | S::Goto(_) | S::Label(_) => ir.add_stmt(IrStmt {
            op: SOp::Other,
            exprs: Vec::new(),
            branches: Vec::new(),
            body: None,
            name: None,
            line,
            flat: Vec::new(),
        }),
    };
    Ok(sid)
}

fn decl_block(block: &Block, out: &mut HashSet<u32>) {
    for s in &block.stmts {
        decl_stmt(s, out);
    }
}

fn decl_stmt(s: &Stmt, out: &mut HashSet<u32>) {
    match &s.k {
        S::Local { names, values, .. } => {
            for &n in names {
                out.insert(n);
            }
            for v in values {
                decl_expr(v, out);
            }
        }
        S::Assign { targets, values } => {
            for e in targets {
                decl_expr(e, out);
            }
            for e in values {
                decl_expr(e, out);
            }
        }
        S::Call(e) => decl_expr(e, out),
        S::Function { name, is_local, f } => {
            for &p in &f.params {
                out.insert(p);
            }
            if *is_local {
                out.insert(*name);
            }
            decl_block(&f.body, out);
        }
        S::If(br) => {
            for (c, b) in br {
                if let Some(e) = c {
                    decl_expr(e, out);
                }
                decl_block(b, out);
            }
        }
        S::While(c, b) => {
            decl_expr(c, out);
            decl_block(b, out);
        }
        S::NumFor { var, start, stop, step, body } => {
            out.insert(*var);
            decl_expr(start, out);
            decl_expr(stop, out);
            if let Some(x) = step {
                decl_expr(x, out);
            }
            decl_block(body, out);
        }
        S::GenFor { names, exprs, body } => {
            for &n in names {
                out.insert(n);
            }
            for e in exprs {
                decl_expr(e, out);
            }
            decl_block(body, out);
        }
        S::Repeat(b, c) => {
            decl_block(b, out);
            decl_expr(c, out);
        }
        S::Do(b) => decl_block(b, out),
        S::Return(vals) => {
            for e in vals {
                decl_expr(e, out);
            }
        }
        S::Break | S::Goto(_) | S::Label(_) => {}
    }
}

fn decl_expr(e: &E, out: &mut HashSet<u32>) {
    match e {
        E::Func(f, _) => {
            for &p in &f.params {
                out.insert(p);
            }
            decl_block(&f.body, out);
        }
        E::Name(..) | E::Str { .. } | E::Num(..) | E::Nil(..) | E::Bool(..) | E::Vararg(..) => {}
        E::Index { base, key, .. } => {
            decl_expr(base, out);
            decl_expr(key, out);
        }
        E::Call { func, args, .. } => {
            decl_expr(func, out);
            for a in args {
                decl_expr(a, out);
            }
        }
        E::Unary { operand, .. } => decl_expr(operand, out),
        E::Binary { left, right, .. } => {
            decl_expr(left, out);
            decl_expr(right, out);
        }
        E::Paren(inner, _) => decl_expr(inner, out),
        E::Table(fields, _) => {
            for (k, v) in fields {
                if let Key::Expr(x) = k {
                    decl_expr(x, out);
                }
                decl_expr(v, out);
            }
        }
    }
}

fn globals_block(block: &Block, declared: &HashSet<u32>, out: &mut Vec<u32>) {
    for s in &block.stmts {
        match &s.k {
            S::Assign { targets, values } => {
                for tg in targets {
                    if let E::Name(sym, _) = tg {
                        if !declared.contains(sym) {
                            out.push(*sym);
                        }
                    } else {
                        globals_expr(tg, declared, out);
                    }
                }
                for e in values {
                    globals_expr(e, declared, out);
                }
            }
            S::Local { values, .. } => {
                for e in values {
                    globals_expr(e, declared, out);
                }
            }
            S::Call(e) => globals_expr(e, declared, out),
            S::Function { f, .. } => globals_block(&f.body, declared, out),
            S::If(br) => {
                for (c, b) in br {
                    if let Some(e) = c {
                        globals_expr(e, declared, out);
                    }
                    globals_block(b, declared, out);
                }
            }
            S::While(c, b) => {
                globals_expr(c, declared, out);
                globals_block(b, declared, out);
            }
            S::NumFor { start, stop, step, body, .. } => {
                globals_expr(start, declared, out);
                globals_expr(stop, declared, out);
                if let Some(x) = step {
                    globals_expr(x, declared, out);
                }
                globals_block(body, declared, out);
            }
            S::GenFor { exprs, body, .. } => {
                for e in exprs {
                    globals_expr(e, declared, out);
                }
                globals_block(body, declared, out);
            }
            S::Repeat(b, c) => {
                globals_block(b, declared, out);
                globals_expr(c, declared, out);
            }
            S::Do(b) => globals_block(b, declared, out),
            S::Return(vals) => {
                for e in vals {
                    globals_expr(e, declared, out);
                }
            }
            S::Break | S::Goto(_) | S::Label(_) => {}
        }
    }
}

fn globals_expr(e: &E, declared: &HashSet<u32>, out: &mut Vec<u32>) {
    match e {
        E::Func(f, _) => globals_block(&f.body, declared, out),
        E::Index { base, key, .. } => {
            globals_expr(base, declared, out);
            globals_expr(key, declared, out);
        }
        E::Call { func, args, .. } => {
            globals_expr(func, declared, out);
            for a in args {
                globals_expr(a, declared, out);
            }
        }
        E::Unary { operand, .. } => globals_expr(operand, declared, out),
        E::Binary { left, right, .. } => {
            globals_expr(left, declared, out);
            globals_expr(right, declared, out);
        }
        E::Paren(inner, _) => globals_expr(inner, declared, out),
        E::Table(fields, _) => {
            for (k, v) in fields {
                if let Key::Expr(x) = k {
                    globals_expr(x, declared, out);
                }
                globals_expr(v, declared, out);
            }
        }
        _ => {}
    }
}

fn simple_fn_name(name: &[u8]) -> bool {
    if name.is_empty() {
        return false;
    }
    let b0 = name[0];
    if !(b0.is_ascii_alphabetic() || b0 == b'_') {
        return false;
    }
    name[1..].iter().all(|&b| b.is_ascii_alphanumeric() || b == b'_')
}

pub(crate) fn to_ir(src: &[u8], ir: &mut Ir) -> Result<(), ()> {
    let mut st = Strs::new();
    let tree = match parse(src, &mut st) {
        Ok(t) => t,
        Err(_) => return Err(()),
    };
    let mut declared = HashSet::new();
    decl_block(&tree.body, &mut declared);
    let mut globs = Vec::new();
    globals_block(&tree.body, &declared, &mut globs);
    for stmt in &tree.body.stmts {
        if let S::Function { name, is_local, f } = &stmt.k {
            if *is_local {
                continue;
            }
            let nb = st.get(*name);
            if !simple_fn_name(nb) {
                continue;
            }
            let name_id = ir.intern(nb);
            let mut params = Vec::with_capacity(f.params.len());
            for &p in &f.params {
                params.push(ir.intern(st.get(p)));
            }
            let mut decl_f = HashSet::new();
            decl_block(&f.body, &mut decl_f);
            let mut locals: crate::ir::HashSet<StrId> = crate::ir::HashSet::default();
            for &p in &f.params {
                locals.insert(ir.intern(st.get(p)));
            }
            for sym in decl_f {
                locals.insert(ir.intern(st.get(sym)));
            }
            let body = lblock(ir, &st, &f.body)?;
            let unit = Unit {
                name: name_id,
                params,
                locals,
                body,
                boolean: true,
                line: stmt.line,
                deep_block: 0,
                deep_plain: 0,
            };
            if let Some(&idx) = ir.func_index.get(&name_id) {
                ir.units[idx as usize] = unit;
            } else {
                let idx = ir.units.len() as u32;
                ir.func_index.insert(name_id, idx);
                ir.add_unit(unit);
            }
        }
    }
    for sym in globs {
        let id = ir.intern(st.get(sym));
        ir.globals.insert(id, None);
    }
    let top_name = ir.intern(b"(main chunk)");
    let mut top_stmts = Vec::with_capacity(tree.body.stmts.len());
    for s in &tree.body.stmts {
        top_stmts.push(ls(ir, &st, s)?);
    }
    let top_body = ir.add_block(top_stmts);
    let mut top_locals: crate::ir::HashSet<StrId> = crate::ir::HashSet::default();
    for s in &tree.body.stmts {
        if let S::Local { names, .. } = &s.k {
            for &n in names {
                top_locals.insert(ir.intern(st.get(n)));
            }
        }
    }
    ir.add_unit(Unit {
        name: top_name,
        params: Vec::new(),
        locals: top_locals,
        body: top_body,
        boolean: false,
        line: 1,
        deep_block: 0,
        deep_plain: 0,
    });
    Ok(())
}
