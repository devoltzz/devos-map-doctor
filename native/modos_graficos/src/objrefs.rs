// The object stage of the references scan of modos_graficos in Rust, the same as the Python.
use crate::objects;
use crate::paths;
use std::collections::HashMap;

pub const FLAG_DFIL: u8 = 1;
pub const FLAG_BFIL: u8 = 2;
pub const FLAG_UMDL: u8 = 4;

fn trim_nul(v: &[u8]) -> &[u8] {
    let mut a = 0;
    let mut b = v.len();
    while a < b && v[a] == 0 {
        a += 1;
    }
    while b > a && v[b - 1] == 0 {
        b -= 1;
    }
    &v[a..b]
}

fn is_space(c: u8) -> bool {
    matches!(c, b'\t' | b'\n' | 0x0b | 0x0c | b'\r' | 0x1c | 0x1d | 0x1e | 0x1f | b' ')
}

fn py_int(s: &[u8]) -> Result<Option<i64>, ()> {
    if !s.is_ascii() {
        return Err(());
    }
    let mut a = 0;
    let mut b = s.len();
    while a < b && is_space(s[a]) {
        a += 1;
    }
    while b > a && is_space(s[b - 1]) {
        b -= 1;
    }
    let mut t = &s[a..b];
    if t.is_empty() {
        return Ok(None);
    }
    let neg = if t[0] == b'-' {
        t = &t[1..];
        true
    } else if t[0] == b'+' {
        t = &t[1..];
        false
    } else {
        false
    };
    if t.is_empty() {
        return Ok(None);
    }
    let mut v: i128 = 0;
    let mut prev_digit = false;
    let mut any = false;
    for (i, &c) in t.iter().enumerate() {
        if c == b'_' {
            if !prev_digit || i + 1 >= t.len() || !t[i + 1].is_ascii_digit() {
                return Ok(None);
            }
            prev_digit = false;
            continue;
        }
        if !c.is_ascii_digit() {
            return Ok(None);
        }
        any = true;
        prev_digit = true;
        v = v * 10 + (c - b'0') as i128;
        if v > (i64::MAX as i128) + 1 {
            return Err(());
        }
    }
    if !any {
        return Ok(None);
    }
    if neg {
        v = -v;
    }
    if v < i64::MIN as i128 || v > i64::MAX as i128 {
        return Err(());
    }
    Ok(Some(v as i64))
}

struct OidState {
    parent: Vec<u8>,
    fields: Vec<(Vec<u8>, Vec<u8>)>,
    index: HashMap<Vec<u8>, usize>,
    flags: u8,
    nvar: Option<i64>,
    nvar_events: Vec<Vec<u8>>,
    nvar_bad: bool,
}

pub enum Nvar {
    None,
    Value(i64),
    Events(Vec<Vec<u8>>),
}

pub enum Piece {
    Paths(Vec<Vec<u8>>),
    Field(Vec<u8>, Vec<u8>),
}

pub struct OidOut {
    pub oid: Vec<u8>,
    pub parent: Vec<u8>,
    pub flags: u8,
    pub nvar: Nvar,
    pub pieces: Vec<Piece>,
}

pub fn object_refs(windows: bool, files: &[(bool, &[u8])]) -> Result<Vec<OidOut>, ()> {
    let mut order: Vec<Vec<u8>> = Vec::new();
    let mut states: HashMap<Vec<u8>, OidState> = HashMap::new();
    for &(levels, data) in files {
        let objs = objects::objects(data, levels)?;
        for o in objs {
            let oid = if o.table == 1 && !trim_nul(&o.new).is_empty() {
                o.new.clone()
            } else {
                o.parent.clone()
            };
            if !states.contains_key(&oid) {
                order.push(oid.clone());
                states.insert(oid.clone(), OidState {
                    parent: o.parent.clone(),
                    fields: Vec::new(),
                    index: HashMap::new(),
                    flags: 0,
                    nvar: None,
                    nvar_events: Vec::new(),
                    nvar_bad: false,
                });
            }
            let st = states.get_mut(&oid).unwrap();
            for (field, value) in o.vals {
                if field == b"dfil" {
                    st.flags |= FLAG_DFIL;
                } else if field == b"bfil" {
                    st.flags |= FLAG_BFIL;
                } else if field == b"umdl" {
                    st.flags |= FLAG_UMDL;
                }
                if field == b"dvar" || field == b"bvar" {
                    st.nvar_events.push(value.clone());
                    match py_int(&value) {
                        Ok(Some(v)) => st.nvar = Some(v),
                        Ok(None) => {}
                        Err(()) => st.nvar_bad = true,
                    }
                }
                if let Some(&i) = st.index.get(&field) {
                    st.fields[i].1 = value;
                } else {
                    let i = st.fields.len();
                    st.index.insert(field.clone(), i);
                    st.fields.push((field, value));
                }
            }
        }
    }
    let mut out = Vec::with_capacity(order.len());
    for oid in order {
        let st = states.remove(&oid).unwrap();
        let nvar = if st.nvar_bad {
            Nvar::Events(st.nvar_events.clone())
        } else if let Some(v) = st.nvar {
            Nvar::Value(v)
        } else {
            Nvar::None
        };
        let mut pieces: Vec<Piece> = Vec::new();
        let mut cur: Vec<Vec<u8>> = Vec::new();
        let mut seen: Vec<Vec<u8>> = Vec::new();
        for (field, value) in st.fields {
            if field.is_ascii() && value.is_ascii() {
                for p in paths::model_paths(&field, &value, st.nvar, windows) {
                    let (_, ext) = paths::split_ext(&p, windows);
                    if p.len() < 260 && !p.contains(&b':') && paths::is_art_ext(ext) && !seen.contains(&p) {
                        seen.push(p.clone());
                        cur.push(p);
                    }
                }
            } else {
                if !cur.is_empty() {
                    pieces.push(Piece::Paths(std::mem::take(&mut cur)));
                }
                pieces.push(Piece::Field(field, value));
            }
        }
        if !cur.is_empty() {
            pieces.push(Piece::Paths(cur));
        }
        out.push(OidOut { oid, parent: st.parent, flags: st.flags, nvar, pieces });
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn int_rules() {
        assert_eq!(py_int(b" 12 "), Ok(Some(12)));
        assert_eq!(py_int(b"-3"), Ok(Some(-3)));
        assert_eq!(py_int(b"+04"), Ok(Some(4)));
        assert_eq!(py_int(b"1_000"), Ok(Some(1000)));
        assert_eq!(py_int(b""), Ok(None));
        assert_eq!(py_int(b"abc"), Ok(None));
        assert_eq!(py_int(b"_1"), Ok(None));
        assert_eq!(py_int(b"1_"), Ok(None));
        assert_eq!(py_int("é".as_bytes()), Err(()));
    }
}
