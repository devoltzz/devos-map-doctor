// The object-data string modifications of modos_graficos in Rust, the same as the Python.
const MAX_NAME_LEN: usize = 4;

struct R<'a> {
    d: &'a [u8],
    p: usize,
}

impl<'a> R<'a> {
    fn u32(&mut self) -> Result<u32, ()> {
        if self.p + 4 > self.d.len() {
            return Err(());
        }
        let v = u32::from_le_bytes([self.d[self.p], self.d[self.p + 1], self.d[self.p + 2], self.d[self.p + 3]]);
        self.p += 4;
        Ok(v)
    }
    fn take(&mut self, n: usize) -> Result<&'a [u8], ()> {
        if self.p + n > self.d.len() {
            return Err(());
        }
        let s = &self.d[self.p..self.p + n];
        self.p += n;
        Ok(s)
    }
}

fn latin1(b: &[u8]) -> Vec<u8> {
    let mut out = String::with_capacity(b.len());
    for &c in b {
        out.push(c as char);
    }
    out.into_bytes()
}

pub struct Out {
    pub table: u32,
    pub parent: Vec<u8>,
    pub new: Vec<u8>,
    pub vals: Vec<(Vec<u8>, Vec<u8>)>,
}

fn parse_mods(d: &[u8], p: &mut usize, n: usize, levels: bool,
              out: &mut Vec<(Vec<u8>, Vec<u8>)>) -> Result<(), ()> {
    let header = if levels { 16 } else { 8 };
    for _ in 0..n {
        let start = *p;
        if start + header > d.len() {
            return Err(());
        }
        let field = latin1(&d[start..start + 4]);
        let kind = u32::from_le_bytes([d[start + 4], d[start + 5], d[start + 6], d[start + 7]]);
        let mut q = start + header;
        if kind == 3 {
            let mut e = q;
            while e < d.len() && d[e] != 0 {
                e += 1;
            }
            if e >= d.len() {
                return Err(());
            }
            q = e + 1;
        } else if kind == 0 || kind == 1 || kind == 2 {
            q += 4;
            if q > d.len() {
                return Err(());
            }
        } else {
            return Err(());
        }
        if q + 4 > d.len() {
            return Err(());
        }
        let end = q + 4;
        if kind == 3 {
            let raw = &d[start + header..end - 4];
            let raw = match raw.iter().position(|&c| c == 0) {
                Some(i) => &raw[..i],
                None => raw,
            };
            if std::str::from_utf8(raw).is_err() {
                return Err(());
            }
            out.push((field, raw.to_vec()));
        }
        *p = end;
    }
    Ok(())
}

pub fn objects(d: &[u8], levels: bool) -> Result<Vec<Out>, ()> {
    let mut r = R { d, p: 0 };
    let version = r.u32()?;
    let mut out = Vec::new();
    for table in 0..2u32 {
        let count = r.u32()? as usize;
        for _ in 0..count {
            let ids = r.take(8)?;
            let parent = latin1(&ids[..MAX_NAME_LEN]);
            let new = latin1(&ids[MAX_NAME_LEN..8]);
            let mut vals: Vec<(Vec<u8>, Vec<u8>)> = Vec::new();
            if version >= 3 {
                let n_sets = r.u32()? as usize;
                for _ in 0..n_sets {
                    let _flag = r.u32()?;
                    let n = r.u32()? as usize;
                    parse_mods(d, &mut r.p, n, levels, &mut vals)?;
                }
            } else {
                let n = r.u32()? as usize;
                parse_mods(d, &mut r.p, n, levels, &mut vals)?;
            }
            out.push(Out { table, parent, new, vals });
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn u32b(v: u32) -> [u8; 4] {
        v.to_le_bytes()
    }

    #[test]
    fn parse_v2() {
        let mut d = Vec::new();
        d.extend_from_slice(&u32b(2));
        d.extend_from_slice(&u32b(1));
        d.extend_from_slice(b"ratc\0\0\0\0");
        d.extend_from_slice(&u32b(2));
        d.extend_from_slice(b"unam");
        d.extend_from_slice(&u32b(3));
        d.extend_from_slice(b"World\0");
        d.extend_from_slice(&[0, 0, 0, 0]);
        d.extend_from_slice(b"upor");
        d.extend_from_slice(&u32b(0));
        d.extend_from_slice(&u32b(7));
        d.extend_from_slice(&u32b(0));
        d.extend_from_slice(&u32b(0));
        let got = objects(&d, false).unwrap();
        assert_eq!(got.len(), 1);
        assert_eq!(got[0].table, 0);
        assert_eq!(got[0].parent, b"ratc");
        assert_eq!(got[0].new, b"\0\0\0\0");
        assert_eq!(got[0].vals, vec![(b"unam".to_vec(), b"World".to_vec())]);
    }
}
